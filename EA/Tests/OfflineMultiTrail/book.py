"""Offline multi-position trailing review: two residuals, one account, one shared proof clock.

This slice generalises the D-034 stop rules to two trailed residuals on one quoted symbol. It is
deliberately *stricter* than running two independent single-position books, in three ways that
only exist once a second position is trailed:

  * request IDs are account-wide, so a suggestion on one leg can never reuse or shadow the other's;
  * the whole-account join must name BOTH confirmed stops, so a read that proves one leg while the
    other has moved is refused rather than partially accepted;
  * each leg's modeled loss is floored at zero and summed, so profit locked on one leg is never a
    credit against the other leg's risk.

Every value is synthetic fixture arithmetic on integer points. Nothing is sent, armed, scheduled or
executed, and no output of this module is evidence that a stop exists.
"""

from dataclasses import asdict, dataclass, replace

from app.replay.risk import DayGuard
from EA.Tests.OfflineEntryHistory.model import Cue, MAX_CLOCK
from EA.Tests.OfflineExecutionLab.lifecycle import FEE_PER_SIDE, MIN_STOP, SLIP_BUFFER
from EA.Tests.OfflineMultiTrail.pair import Leg, Pair
from EA.Tests.OfflinePairedOrders.book import Mark, _key
from EA.Tests.OfflinePositionContinuity.book import WholeRead
from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, MAX_AGE_S, MAX_VALUE, canonical_json, whole
from EA.Tests.OfflineStopRecovery.book import CANDIDATE, Event, Market, Proposal, Receipt, StopRead, _price
from EA.Tests.OfflineTrailingStop.book import TrailCounts
from EA.Tests.OfflineTrailingStop.policy import (
    Decision, HOLD, MAX_HISTORY, MAX_SIGNALS, PROPOSE, TrailPolicy, decide, trail_points,
)
from EA.Tests.OfflineWorkbench.portfolio_case import review_risk

REOPENED = 'pair_reopened_without_fresh_proof'
FORWARDED = (Receipt, StopRead, WholeRead, Mark)
DAY_GATES = ('daily_drawdown', 'daily_target')
FAULT_GATE = 'pair_checkpoint_unavailable'
# Leg 0 is the D-034 residual (a sell); leg 1 is the separate protected ticket (a buy).
SELL, BUY = 0, 1


class LegState:
    """Per-residual stop proof and derived trailing state. Freshness is never shared."""

    def __init__(self, leg: Leg, origin_loss_cents: int):
        self.leg = leg
        self.confirmed = self.reported = leg.original_stop
        self.confirmed_id = 0
        self.pending: Proposal | None = None
        self.pending_s = self.receipt_s = None
        self.stop_s = None
        self.stop_rev = 0
        self.fallback = origin_loss_cents
        self.problem = None
        self.history: tuple[int, ...] = ()
        self.signals: tuple[dict, ...] = ()
        self.counts = TrailCounts(0, 0, 0, 0)
        self.last: dict | None = None
        self.code = None  # What this leg did with the most recent observation.

    @property
    def ticket_id(self):
        return self.leg.key.ticket_id

    def distance(self, price, quote: Market):
        return self.leg.basis.distance(price, quote.bid, quote.ask)

    def executable(self, quote: Market | None):
        if quote is None:
            return None
        return quote.bid if self.leg.side == 'buy' else quote.ask

    def push(self, price: int):
        self.history = (*self.history, price)[-MAX_HISTORY:]

    def record(self, decision: Decision, outcome: str | None):
        row = dict(decision.as_row(), outcome=outcome, ticket_id=self.ticket_id)
        self.last = row
        self.signals = (*self.signals, row)[-MAX_SIGNALS:]
        refused = self.counts.refused_widen + (1 if decision.reason == 'would_widen' else 0)
        self.counts = TrailCounts(self.counts.signals + 1, self.counts.proposals,
                                  self.counts.verified, refused)


class MultiTrailBook:
    """Consume supplied facts and derived suggestions for two residuals. Neither is a command."""

    def __init__(self, pair: Pair, policy: TrailPolicy = TrailPolicy()):
        if type(pair) is not Pair or type(policy) is not TrailPolicy:
            raise InvalidCheckpoint('Multi-position trailing needs one verified pair and one fixed policy.')
        if (len(pair.legs) != 2 or tuple(leg.index for leg in pair.legs) != (0, 1)
                or pair.legs[0].key == pair.legs[1].key
                or len({leg.symbol for leg in pair.legs}) != 1):
            raise InvalidCheckpoint('This slice trails two distinct residuals quoted on one symbol.')
        self.pair, self.policy = pair, policy
        o = pair.origin
        self.now_s = self.opened_s = o.at_s
        self.legs = tuple(LegState(leg, o.risk[leg.index].loss_cents) for leg in pair.legs)
        self._quote: Market | None = None
        self._market_s = self._book_s = self._equity_s = None
        self._whole_rev = self._mark_rev = 0
        self._request_rev = 0          # Account-wide: one request-ID namespace for both legs.
        self._equity = o.equity_cents
        self._problem = None
        self._fault = False
        # Trailing is derived only once both residuals are proved and the account has joined, so
        # replaying the inherited proof history cannot consume request IDs or emit refusals.
        self._sealed = False
        start, peak, max_drop, drawdown, target = o.day
        self._day = DayGuard(start)
        self._day.peak, self._day.max_drawdown_bps, self._day.drawdown, self._day.target = peak, max_drop, drawdown, target

    # --- shared freshness -------------------------------------------------------------------
    def _fresh(self, capture):
        return capture is not None and self.opened_s < capture <= self.now_s <= capture + MAX_AGE_S

    def _current(self, capture):
        return whole(capture, self.now_s, self.now_s) and self._fresh(capture)

    def _scope(self, scope):
        return type(scope) is str and scope == self.pair.legs[0].key.scope

    def _leg_for(self, key):
        if not _key(key):
            return None
        return next((st for st in self.legs if st.leg.key == key), None)

    def _proposals_made(self):
        return sum(st.counts.proposals for st in self.legs)

    def seal(self):
        """Require the complete two-residual anchor before any suggestion may be derived.

        Both legs must hold a fresh confirmed stop with nothing pending, and the consolidated
        whole-account read and the independent equity mark must both be current. A restart does
        not unseal: it drops freshness, which the proof rules then enforce on their own.
        """
        if self._sealed:
            raise InvalidCheckpoint('This multi-position pair is already sealed.')
        v = self.review()
        if any(not leg['stop_fresh'] or leg['pending'] is not None for leg in v['legs']) or not (
                v['account_fresh'] and v['equity_fresh'] and not v['all_gates']):
            raise InvalidCheckpoint('D-037 requires both residuals proved and the account joined before trailing.')
        self._sealed = True
        return self.review()

    # --- observation ------------------------------------------------------------------------
    def observe(self, event: Event):
        if type(event) is not Event or not whole(event.at_s, self.now_s, MAX_CLOCK):
            raise InvalidCheckpoint('Multi-position observations must use the shared monotone fixture clock.')
        self.now_s = event.at_s
        d = event.data
        for st in self.legs:
            st.code = None
        if type(d) is Cue:
            if d.name == 'clock':
                return 'clock_only'
            if d.name == 'restart':
                return self._restart()
            raise InvalidCheckpoint('Unknown multi-trail fixture cue.')
        if type(d) is Market:
            return self._market(d)
        if type(d) is Proposal:
            # Before the seal we are replaying the inherited, attested D-034 history. After it,
            # proposals in this slice are derived from recorded quotes and can never be injected.
            if self._sealed:
                return 'pair_proposal_must_be_derived'
            st = self._leg_for(d.key)
            if st is None:
                return 'proposal_not_matched'
            st.code = self._proposal(st, d)
            return st.code
        if type(d) in FORWARDED:
            return self._forward(event, d)
        raise InvalidCheckpoint('Not a multi-position trailing observation.')

    def _restart(self):
        # Both confirmed stops and both pending proposals survive as records; no freshness does.
        self.opened_s = self.now_s
        self._quote = self._book_s = self._equity_s = None
        self._problem = 'reopened_without_fresh_proof'
        for st in self.legs:
            st.stop_s, st.last, st.code = None, None, REOPENED
        return REOPENED

    def _forward(self, event, d):
        """Route one supplied fact to its own leg, or to the shared account/equity state."""
        if type(d) is Mark:
            return self._mark(d)
        if type(d) is WholeRead:
            return self._whole(d)
        st = self._leg_for(d.key)
        if st is None:
            return 'receipt_not_matched' if type(d) is Receipt else 'stop_read_not_matched'
        if type(d) is Receipt:
            st.code = self._receipt(st, d)
            return st.code
        st.code = code = self._stop(st, d)
        if code == 'tightened_stop_verified':
            st.counts = TrailCounts(st.counts.signals, st.counts.proposals,
                                    st.counts.verified + 1, st.counts.refused_widen)
            st.problem = None
        elif code in ('reported_stop_moved_back', 'residual_quantity_disputed', 'reported_stop_not_joined',
                      'stop_read_needs_same_second_quote', 'stop_at_or_inside_quote_buffer',
                      'residual_stop_unconfirmed', 'stop_read_not_current_complete'):
            st.problem = code
        return code

    # --- market: one quote, two executable sides ---------------------------------------------
    def _market(self, d: Market):
        symbol = self.pair.legs[0].symbol
        if (not self._scope(d.scope) or type(d.symbol) is not str or d.symbol != symbol
                or not self._current(d.captured_s) or (self._market_s is not None and d.captured_s <= self._market_s)):
            return 'quote_not_current_or_matched'
        self._market_s = d.captured_s
        if not _price(d.bid) or not _price(d.ask) or d.bid >= d.ask:
            self._quote = self._book_s = None
            self._problem = 'matched_quote_unusable'
            for st in self.legs:
                st.stop_s, st.problem, st.last, st.code = None, self._problem, None, self._problem
            return self._problem
        self._quote = d
        crossed = []
        for st in self.legs:
            if st.distance(st.confirmed, d) <= 0:
                # Price through one leg's stop infers no fill, no release and no P/L -- on either leg.
                st.stop_s, st.problem, st.last, st.code = None, 'quote_reached_last_stop', None, 'quote_reached_last_stop'
                self._book_s = None
                crossed.append(st)
            else:
                st.code = 'executable_quote_observed'
        if crossed:
            self._problem = 'quote_reached_last_stop'
            return 'quote_reached_last_stop'
        if not self._sealed:
            return 'executable_quote_observed'
        outcomes = [self._trail(st) for st in self.legs]
        failed = next((o for o in outcomes if o not in (None, 'proposal_not_applied')), None)
        if failed is not None:
            self._problem = failed
            return f'trail_{failed}'
        if any(o == 'proposal_not_applied' for o in outcomes):
            self._problem = 'trailing_proposal_unverified'
            return 'trail_proposed'
        return 'executable_quote_observed'

    def _trail(self, st: LegState):
        """Derive this leg's single suggestion for the current quote. Returns the emit outcome."""
        price = st.executable(self._quote)
        if price is None or not self._fresh(self._quote.captured_s):
            return None
        st.push(price)
        decision = decide(self.policy, st.leg.basis, st.confirmed, st.pending, self._quote,
                          self._fresh(self._quote.captured_s), st.history, self.now_s)
        if decision.kind == PROPOSE and self._proposals_made() >= MAX_SIGNALS:
            # A bounded fixture stops suggesting; it never starts sending. The account-wide budget
            # is shared, so one leg cannot spend the other leg's allowance.
            decision = replace(decision, kind=HOLD, reason='signal_budget_exhausted')
        if decision.kind != PROPOSE:
            st.record(decision, None)
            if decision.reason == 'would_widen':
                st.problem = 'trail_refused_to_widen'
            return None
        outcome = self._emit(st, decision)
        st.record(decision, outcome)
        return outcome

    def _emit(self, st: LegState, decision: Decision):
        """Turn one derived suggestion into a proposal on this leg, with an account-wide ID."""
        if not _price(decision.target) or decision.target == decision.confirmed:
            return 'proposal_basis_mismatch'
        proposal = Proposal(st.leg.key, self._request_rev + 1, st.confirmed, decision.target, st.leg.open_e6)
        code = self._proposal(st, proposal)
        if code == 'proposal_not_applied':
            st.counts = TrailCounts(st.counts.signals, st.counts.proposals + 1,
                                    st.counts.verified, st.counts.refused_widen)
        return code

    # --- per-leg stop proof (mirrors the D-034 rules) -----------------------------------------
    def _proposal(self, st: LegState, d: Proposal):
        b = st.leg.basis
        if not whole(d.request_id, 1):
            return 'proposal_not_matched'
        if d.request_id <= self._request_rev:
            return 'proposal_id_seen'
        self._request_rev = d.request_id
        if st.pending is not None:
            return 'prior_proposal_unresolved'
        if not whole(d.from_stop, st.confirmed, st.confirmed) or not whole(d.open_e6, b.open_e6, b.open_e6):
            return 'proposal_basis_mismatch'
        if not self._fresh(st.stop_s) or not self._quote or not self._fresh(self._quote.captured_s):
            return 'current_stop_and_quote_needed'
        if not b.improves(d.target_stop, st.confirmed):
            return 'proposal_does_not_tighten'
        if st.distance(d.target_stop, self._quote) < MIN_STOP:
            return 'proposal_inside_executable_buffer'
        st.pending, st.pending_s, st.receipt_s = d, self.now_s, None
        self._book_s = None
        return 'proposal_not_applied'

    def _receipt(self, st: LegState, d: Receipt):
        p = st.pending
        if (p is None or not whole(d.request_id, p.request_id, p.request_id)
                or not whole(d.target_stop, p.target_stop, p.target_stop)):
            return 'receipt_not_matched'
        if st.receipt_s is not None:
            return 'receipt_already_seen'
        st.receipt_s = self.now_s
        return 'receipt_not_applied'

    def _stop(self, st: LegState, d: StopRead):
        b, p = st.leg.basis, st.pending
        if not whole(d.revision, 1):
            return 'stop_read_not_matched'
        if d.revision <= st.stop_rev:
            return 'stop_revision_seen'
        st.stop_rev, st.stop_s = d.revision, None
        self._book_s = None
        if not self._current(d.captured_s) or d.complete is not True:
            code = 'stop_read_not_current_complete'
        elif not whole(d.open_e6, b.open_e6, b.open_e6):
            code = 'residual_quantity_disputed'
        elif not _price(d.stop_points):
            st.reported = None
            code = 'residual_stop_unconfirmed'
        else:
            st.reported = d.stop_points
            same = d.stop_points == st.confirmed and whole(d.applied_id, st.confirmed_id, st.confirmed_id)
            change = (p is not None and whole(d.applied_id, p.request_id, p.request_id)
                      and d.stop_points == p.target_stop and d.captured_s > st.pending_s
                      and b.improves(d.stop_points, st.confirmed))
            if b.improves(st.confirmed, d.stop_points):
                st.fallback = max(st.fallback, b.loss_at(d.stop_points))
                code = 'reported_stop_moved_back'
            elif not (same or change):
                code = 'reported_stop_not_joined'
            elif self._quote is None or self._quote.captured_s != d.captured_s:
                code = 'stop_read_needs_same_second_quote'
            elif st.distance(d.stop_points, self._quote) < (MIN_STOP if change else 1):
                code = 'stop_at_or_inside_quote_buffer'
            else:
                if change:
                    st.confirmed, st.confirmed_id = d.stop_points, d.applied_id
                    st.pending = st.pending_s = st.receipt_s = None
                st.stop_s, st.problem = d.captured_s, None
                st.fallback = self.pair.origin.risk[st.leg.index].loss_cents
                return 'tightened_stop_verified' if change else 'known_stop_verified'
        st.problem = code
        return code

    # --- shared account and equity ------------------------------------------------------------
    def _whole(self, read: WholeRead):
        if not self._scope(read.scope) or not whole(read.revision, 1):
            return 'account_read_not_matched'
        if read.revision <= self._whole_rev:
            return 'account_revision_seen'
        self._whole_rev, self._book_s = read.revision, None
        if not self._current(read.captured_s) or read.complete is not True:
            return 'account_read_not_current_complete'
        o = self.pair.origin
        # Both confirmed stops must be named: proving one leg while the other has moved is refused.
        want = WholeRead(read.scope, read.revision, self.now_s, True,
                         tuple(replace(t, stop_points=st.confirmed) for t, st in zip(o.tickets, self.legs)),
                         o.close, o.carry)
        if canonical_json(asdict(read)) != canonical_json(asdict(want)):
            return 'account_read_does_not_match_residuals'
        if any(not self._fresh(st.stop_s) or st.pending is not None for st in self.legs):
            return 'account_read_waits_for_stop'
        self._book_s = self.now_s
        return 'account_read_joined'

    def _mark(self, m: Mark):
        if not self._scope(m.scope) or not whole(m.revision, 1):
            return 'equity_mark_not_matched'
        if m.revision <= self._mark_rev:
            return 'equity_revision_seen'
        self._mark_rev, self._equity_s = m.revision, None
        if not self._current(m.captured_s) or not whole(m.equity_cents, -MAX_VALUE):
            return 'equity_mark_not_current'
        self._day.observe(m.equity_cents)
        if m.equity_cents <= 0:
            return 'equity_mark_nonpositive'
        self._equity, self._equity_s = m.equity_cents, self.now_s
        return 'equity_mark_observed'

    # --- review -------------------------------------------------------------------------------
    def _estimate(self, st: LegState, fresh: bool):
        return st.leg.basis.loss_at(st.confirmed) if fresh else st.fallback

    def review(self, candidate=CANDIDATE, *, fault=False):
        if fault:
            self._fault = True
        faulted = fault or self._fault
        o = self.pair.origin
        quote_fresh = not faulted and self._quote is not None and self._fresh(self._quote.captured_s)
        quote = asdict(self._quote) if quote_fresh else None
        legs, risk = [], []
        for st in self.legs:
            fresh = not faulted and self._fresh(st.stop_s)
            estimate = self._estimate(st, fresh)
            risk.append(replace(o.risk[st.leg.index], loss_cents=estimate))
            locked = st.leg.basis.net_at(st.confirmed)
            gates = []
            if not fresh:
                gates.append(st.problem or 'current_stop_read_needed')
            if st.pending is not None:
                gates.append('proposal_still_unresolved')
                gates.append('trailing_proposal_unverified')
            legs.append(dict(
                ticket_id=st.ticket_id, symbol=st.leg.symbol, side=st.leg.side, index=st.leg.index,
                entry_points=st.leg.basis.entry_points, break_even=st.leg.break_even, open_e6=st.leg.open_e6,
                original_stop=st.leg.original_stop, confirmed=st.confirmed, confirmed_id=st.confirmed_id,
                high_water=st.confirmed, last_reported=st.reported, current_stop=st.confirmed if fresh else None,
                stop_fresh=fresh, pending=asdict(st.pending) if st.pending else None, receipt_s=st.receipt_s,
                nominal_net_cents=st.leg.basis.net_at(st.leg.basis.entry_points),
                last_stop_net_cents=locked, modeled_lock_cents=max(0, locked),
                net_at_confirmed_cents=locked, trailed_into_profit=locked > 0,
                at_or_inside_break_even=st.confirmed == st.leg.break_even
                or st.leg.basis.improves(st.confirmed, st.leg.break_even),
                buffer_cents=st.leg.basis.steps * SLIP_BUFFER,
                open_entry_fee_cents=st.leg.basis.entry_fee_cents,
                model_exit_fee_cents=st.leg.basis.steps * FEE_PER_SIDE,
                managed_loss_cents=estimate, fallback_cents=st.fallback,
                trail_points=trail_points(self.policy, st.history) if st.history else self.policy.base_trail,
                executable=st.executable(self._quote) if quote_fresh else None,
                history=list(st.history), last_decision=st.last, signals=list(st.signals),
                counts=asdict(st.counts), problem=st.problem, code=st.code, gates=gates))
        risk = tuple(risk) + tuple(o.carry)
        report = review_risk(risk, candidate, self._equity, self.pair.legs[0].symbol)
        book_fresh = not faulted and self._fresh(self._book_s)
        mark_fresh = not faulted and book_fresh and self._fresh(self._equity_s)
        gates = []
        if faulted:
            gates.append(FAULT_GATE)
        if not book_fresh:
            gates.append('current_account_read_needed')
        if not mark_fresh:
            gates.append('current_equity_mark_needed')
        if self._day.drawdown:
            gates.append('daily_drawdown')
        if self._day.target:
            gates.append('daily_target')
        all_gates = gates + [g for leg in legs for g in leg['gates']]
        return dict(at_s=self.now_s, opened_s=self.opened_s, symbol=self.pair.legs[0].symbol,
                    policy=asdict(self.policy), legs=legs, quote=quote, quote_fresh=quote_fresh,
                    account_fresh=book_fresh, equity_fresh=mark_fresh, equity_cents=self._equity,
                    cash_cents=o.cash_cents, realized_cents=o.realized_cents,
                    entry_fees_cents=o.entry_fees_cents, exit_fees_cents=o.exit_fees_cents,
                    origin_tickets=[asdict(t) for t in o.tickets], risk=[asdict(r) for r in risk],
                    projection=report, request_rev=self._request_rev, problem=self._problem,
                    # Locked profit is summed only after each leg is floored at zero, so a gain on
                    # one leg can never reduce the risk reported for the other.
                    trailed_loss_cents=sum(leg['managed_loss_cents'] for leg in legs),
                    modeled_lock_cents=sum(leg['modeled_lock_cents'] for leg in legs),
                    netted_lock_credits_cents=0, sealed=self._sealed,
                    gates=gates, all_gates=all_gates,
                    status='blocked' if all_gates or report['vetoes'] else 'fits_offline_review')
