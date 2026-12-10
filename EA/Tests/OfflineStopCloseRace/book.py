"""Offline close/stop interleaving review on one verified residual; consumes facts, sends nothing."""

from dataclasses import asdict, dataclass, replace

from app.replay.risk import DayGuard
from EA.Tests.OfflineEntryHistory.model import Cue, Key, MAX_CLOCK
from EA.Tests.OfflineExecutionLab.lifecycle import FEE_PER_SIDE, MAX_STEPS, MIN_STOP, MARGIN_PER_STEP, SLIP_BUFFER, STEP_E6
from EA.Tests.OfflinePairedOrders.book import Mark, _key
from EA.Tests.OfflinePartialClose.close_ledger import (
    Book as CloseBook, ClosePlan, CloseProof, MAX_DEALS, Position, _can_follow, _matches, _valid_join, close_fits,
    validate,
)
from EA.Tests.OfflinePositionContinuity.book import CloseFacts, CloseObserved, TicketFacts, close_scope
from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, MAX_AGE_S, MAX_VALUE, canonical_json, whole
from EA.Tests.OfflineStopRecovery.book import (
    Basis, Event as StopEvent, Market, Origin, Proposal, Receipt, StopBook, StopRead, _price,
)
from EA.Tests.OfflineWorkbench.portfolio_case import RiskRow


@dataclass(frozen=True, slots=True)
class AccountRead:
    scope: str
    revision: int
    captured_s: int
    complete: bool
    tickets: tuple[TicketFacts, TicketFacts]
    closes: tuple[CloseFacts, CloseFacts]
    carry: tuple[RiskRow, ...]


@dataclass(frozen=True, slots=True)
class Event:
    at_s: int
    data: Cue | Market | Proposal | Receipt | StopRead | Mark | CloseObserved | CloseProof | AccountRead


class StopCloseBook:
    """Join a second close to a stop proposal without rebinding either to a different residual."""

    def __init__(self, origin: Origin, stop_events: tuple[StopEvent, ...], starting_cash_cents: int):
        self.origin = origin
        self.starting_cash_cents = starting_cash_cents
        self._base = StopBook(origin)
        for event in stop_events:
            self._base.observe(event)
        base = self._base.review()
        if not (base['stop_fresh'] and base['account_fresh'] and base['pending'] is None):
            raise InvalidCheckpoint('Race review requires a current, fully joined stop anchor.')

        self.now_s = self._base.now_s
        self.opened_s = self._base.opened_s
        self.confirmed = self._base.confirmed
        self.confirmed_id = self._base.confirmed_id
        self.pending = self._base.pending
        self.pending_s = self._base.pending_s
        self.receipt_s = self._base.receipt_s
        self.reported = self._base.reported
        self._quote = self._base._quote
        self._market_s = self._base._market_s
        self._stop_s = self._base._stop_s
        self._book_s = self._base._book_s
        self._equity_s = self._base._equity_s
        self._stop_rev = self._base._stop_rev
        self._mark_rev = self._base._mark_rev
        self._request_rev = self._base._request_rev
        self._account_rev = 0
        self._problem = None
        self._close: CloseBook | None = None
        self._close_link_s: int | None = None
        self._close_s: int | None = None
        self._close_revision = 0
        self._identity = self.origin.tickets[0].key
        self._entry_ids = set(self.origin.tickets[0].entry_deals)
        self._old_exit_ids = set(self.origin.close.exit_deals)
        self._fallback = self.origin.risk[0].loss_cents
        self._day = DayGuard(self.origin.day[0])
        self._day.peak, self._day.max_drawdown_bps, self._day.drawdown, self._day.target = self.origin.day[1:]
        self._fault = False

        base_unallocated = starting_cash_cents + self.origin.realized_cents - self.origin.cash_cents
        if base_unallocated < 0:
            raise InvalidCheckpoint('Origin cash does not conserve its realized and open fees.')
        self._origin_unallocated = base_unallocated

    def _fresh(self, captured):
        return captured is not None and self.opened_s < captured <= self.now_s <= captured + MAX_AGE_S

    def _current(self, captured):
        return whole(captured, self.now_s, self.now_s) and self._fresh(captured)

    def _scope(self, scope):
        return type(scope) is str and scope == self._identity.scope

    def _active_close(self):
        return self._close is not None

    def _close_proof(self):
        return None if self._close is None else self._close.proof

    def _close_fresh(self):
        if self._close is None:
            return True  # The immutable D-034 anchor already joined its stop, book, and equity.
        proof = self._close_proof()
        return self._fresh(self._close_s) and proof is not None and proof.terminal and proof.working_e6 == 0

    def _accounting(self):
        return None if self._close is None else self._close.accounting()

    def _remaining(self):
        a = self._accounting()
        return self.origin.basis.open_e6 if a is None else a.remaining_e6

    def _basis(self):
        a = self._accounting()
        if a is None:
            return self.origin.basis
        if a.remaining_e6 == 0:
            return None
        return Basis(self.origin.basis.side, self.origin.basis.entry_points, a.remaining_e6,
                     a.unallocated_entry_fee_cents)

    def _close_facts(self):
        if self._close is None:
            return (self.origin.close,)
        a = self._close.accounting()
        if a.closed_e6 + a.working_e6 + a.withdrawn_e6 != self._close.plan.volume_e6:
            raise InvalidCheckpoint('Follow-on close amounts do not conserve.')
        return (self.origin.close,
                CloseFacts(self._close.plan.close_id, self._close.plan.volume_e6, a.working_e6, a.withdrawn_e6,
                           tuple(d.deal_id for d in a.deals)))

    def _tickets(self, stop_points):
        old = self.origin.tickets[0]
        closed = old.closed_e6
        if self._close is not None:
            closed += self._close.accounting().closed_e6
        first = replace(old, open_e6=self._remaining(), closed_e6=closed, stop_points=stop_points)
        return (first, self.origin.tickets[1])

    def _basis_fallback(self):
        b = self._basis()
        if b is None:
            return 0
        estimates = [self._fallback, b.loss_at(self.origin.tickets[0].stop_points)]
        if self.reported is not None and b.improves(self.confirmed, self.reported):
            estimates.append(b.loss_at(self.reported))
        return max(estimates)

    def _risk_rows(self, current_stop):
        b = self._basis()
        old = self.origin.risk[0]
        if b is None:
            loss = margin = 0
        else:
            pending_is_tightening = (self.pending is not None and self.pending.open_e6 == b.open_e6
                                     and b.improves(self.pending.target_stop, self.confirmed))
            trustworthy = self._fresh(self._stop_s) and self._close_fresh() and (self.pending is None or pending_is_tightening)
            loss = b.loss_at(self.confirmed) if trustworthy else self._basis_fallback()
            margin = (old.margin_cents * b.open_e6 + self.origin.basis.open_e6 - 1) // self.origin.basis.open_e6
        rows = (replace(old, volume_e6=self._remaining(), loss_cents=loss, margin_cents=margin),
                self.origin.risk[1], *self.origin.carry)
        return rows

    def _current_stop(self):
        b = self._basis()
        return (self.confirmed if b is not None and self._fresh(self._stop_s) and self._close_fresh()
                else None)

    def observe(self, event: Event):
        if type(event) is not Event or not whole(event.at_s, self.now_s, MAX_CLOCK):
            raise InvalidCheckpoint('Race observations must use one shared monotone clock.')
        self.now_s = event.at_s
        d = event.data
        if type(d) is Cue:
            if d.name == 'clock':
                return 'clock_only'
            if d.name == 'restart':
                self.opened_s = self.now_s
                self._quote = self._stop_s = self._book_s = self._equity_s = self._close_s = None
                self._problem = 'reopened_without_fresh_proof'
                return 'race_reopened_without_fresh_proof'
            raise InvalidCheckpoint('Unknown race fixture cue.')
        if type(d) is Market:
            return self._market(d)
        if type(d) is Proposal:
            return self._proposal(d)
        if type(d) is Receipt:
            return self._receipt(d)
        if type(d) is StopRead:
            return self._stop(d)
        if type(d) is Mark:
            return self._mark(d)
        if type(d) is CloseObserved:
            return self._attach_close(d)
        if type(d) is CloseProof:
            return self._close_proof_read(d)
        if type(d) is AccountRead:
            return self._account(d)
        raise InvalidCheckpoint('Unknown stop/close race observation.')

    def _market(self, d):
        if (not self._scope(d.scope) or type(d.symbol) is not str or d.symbol != self._identity.symbol
                or not self._current(d.captured_s) or (self._market_s is not None and d.captured_s <= self._market_s)):
            return 'quote_not_current_or_matched'
        self._market_s = d.captured_s
        if not _price(d.bid) or not _price(d.ask) or d.bid >= d.ask:
            self._quote = self._stop_s = self._book_s = None
            self._problem = 'matched_quote_unusable'
            return self._problem
        self._quote = d
        b = self._basis()
        if b is not None and b.distance(self.confirmed, d.bid, d.ask) <= 0:
            self._stop_s = self._book_s = None
            self._problem = 'quote_reached_last_stop'
            return self._problem
        return 'executable_quote_observed'

    def _proposal(self, d):
        if not _key(d.key) or d.key != self._identity or not whole(d.request_id, 1):
            return 'proposal_not_matched'
        if d.request_id <= self._request_rev:
            return 'proposal_id_seen'
        self._request_rev = d.request_id
        if self.pending is not None:
            return 'prior_proposal_unresolved'
        b = self._basis()
        if b is None or not whole(d.from_stop, self.confirmed, self.confirmed) or not whole(d.open_e6, b.open_e6, b.open_e6):
            return 'proposal_basis_mismatch'
        if self._close is not None and not self._close_fresh():
            return 'current_terminal_close_needed'
        if not self._fresh(self._stop_s) or not self._quote or not self._fresh(self._quote.captured_s):
            return 'current_stop_and_quote_needed'
        if not b.improves(d.target_stop, self.confirmed):
            return 'proposal_does_not_tighten'
        if b.distance(d.target_stop, self._quote.bid, self._quote.ask) < MIN_STOP:
            return 'proposal_inside_executable_buffer'
        self.pending, self.pending_s, self.receipt_s = d, self.now_s, None
        self._book_s = None
        return 'proposal_not_applied'

    def _receipt(self, d):
        p = self.pending
        if (not _key(d.key) or d.key != self._identity or p is None
                or not whole(d.request_id, p.request_id, p.request_id)
                or not whole(d.target_stop, p.target_stop, p.target_stop)):
            return 'receipt_not_matched'
        if self.receipt_s is not None:
            return 'receipt_already_seen'
        self.receipt_s = self.now_s
        return 'receipt_not_applied'

    def _stop(self, d):
        if not _key(d.key) or d.key != self._identity or not whole(d.revision, 1):
            return 'stop_read_not_matched'
        if d.revision <= self._stop_rev:
            return 'stop_revision_seen'
        self._stop_rev, self._stop_s, self._book_s = d.revision, None, None
        if not self._current(d.captured_s) or d.complete is not True:
            code = 'stop_read_not_current_complete'
        elif self._close is not None and not self._close_fresh():
            code = 'current_terminal_close_needed'
        elif not whole(d.open_e6, self._remaining(), self._remaining()):
            code = 'residual_quantity_disputed'
        elif not _price(d.stop_points):
            self.reported = None
            code = 'residual_stop_unconfirmed'
        else:
            b, p = self._basis(), self.pending
            self.reported = d.stop_points
            if b is None:
                return 'flat_stop_not_applicable'
            same = d.stop_points == self.confirmed and whole(d.applied_id, self.confirmed_id, self.confirmed_id)
            changed_size = p is not None and p.open_e6 != b.open_e6
            change = (p is not None and not changed_size and whole(d.applied_id, p.request_id, p.request_id)
                      and d.stop_points == p.target_stop and d.captured_s > self.pending_s
                      and b.improves(d.stop_points, self.confirmed))
            if b.improves(self.confirmed, d.stop_points):
                self._fallback = max(self._fallback, b.loss_at(d.stop_points))
                self._problem = 'reported_stop_moved_back'
                code = self._problem
            elif changed_size and d.applied_id == p.request_id:
                self._problem = 'proposal_residual_changed'
                code = self._problem
            elif not (same or change):
                self._problem = 'reported_stop_not_joined'
                code = self._problem
            elif self._quote is None or self._quote.captured_s != d.captured_s:
                self._problem = 'stop_read_needs_same_second_quote'
                code = self._problem
            elif b.distance(d.stop_points, self._quote.bid, self._quote.ask) < (MIN_STOP if change else 1):
                self._problem = 'stop_at_or_inside_quote_buffer'
                code = self._problem
            else:
                if change:
                    self.confirmed, self.confirmed_id = d.stop_points, d.applied_id
                    self.pending = self.pending_s = self.receipt_s = None
                self._stop_s, self._problem = d.captured_s, None
                return 'tightened_stop_verified' if change else 'known_stop_verified'
        self._problem = code
        return code

    def _mark(self, m):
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
        self._equity_s = self.now_s
        self._equity_cents = m.equity_cents
        return 'equity_mark_observed'

    def _attach_close(self, d):
        if (not _key(d.key) or d.key != self._identity or not whole(d.entry_deal_id, 1)
                or d.entry_deal_id not in self._entry_ids or not whole(d.close_id, self.origin.close.close_id + 1)
                or not whole(d.volume_e6, 1)):
            return 'close_origin_not_matched'
        if self._close is not None:
            return 'close_already_linked'
        if not close_fits(self._remaining(), d.volume_e6, 2 * STEP_E6, STEP_E6):
            return 'close_plan_outside_fixture_grid'
        b = self._basis()
        if b is None:
            return 'close_origin_not_matched'
        old = self.origin.risk[0]
        position = Position(
            scope=close_scope(self._identity),
            symbol=self._identity.symbol, position_id=self._identity.ticket_id, side=b.side,
            volume_e6=b.open_e6, min_e6=2 * STEP_E6, step_e6=STEP_E6,
            entry_points=b.entry_points, stop_points=self.origin.tickets[0].stop_points, cents_per_point_per_step=1,
            starting_cents=self.origin.cash_cents + b.entry_fee_cents, entry_fee_cents=b.entry_fee_cents,
            modeled_loss_cents=old.loss_cents, projected_margin_cents=old.margin_cents,
        )
        book = CloseBook(position, ClosePlan(d.close_id, self.now_s, d.volume_e6), 0, self.now_s)
        try:
            validate(book)
        except InvalidCheckpoint:
            return 'close_plan_outside_fixture_grid'
        self._close = book
        self._close_link_s = self.now_s
        self._close_s = None
        self._stop_s = self._book_s = self._equity_s = None
        self._quote = None
        self._problem = 'close_outcome_needed'
        return 'observed_close_linked'

    def _close_proof_read(self, proof: CloseProof):
        close = self._close
        if (close is None or type(proof.scope) is not str or type(proof.symbol) is not str
                or not _matches(close, proof) or not whole(proof.revision, 1)):
            return 'close_proof_not_matched'
        if proof.revision <= self._close_revision:
            return 'close_revision_seen'
        self._close_revision = proof.revision
        old_open = self._remaining()
        self._close_s = self._stop_s = self._book_s = self._equity_s = None
        self._quote = None
        accepted = close.proof
        if not self._current(proof.at_s):
            code = 'close_proof_not_current'
        elif proof.complete is not True:
            code = 'close_receipt_only'
        elif (not _valid_join(close, proof)
              or any(not _price(deal.exit_points) or deal.exit_fee_cents != deal.volume_e6 // STEP_E6 * FEE_PER_SIDE
                     for deal in proof.deals)):
            code = 'close_proof_does_not_balance'
        elif ({deal.deal_id for deal in proof.deals} & (self._entry_ids | self._old_exit_ids)
              or len({deal.deal_id for deal in proof.deals}) != len(proof.deals)):
            self._problem = 'entry_close_id_conflict'
            code = self._problem
        elif not _can_follow(accepted, proof):
            code = 'close_history_disputed'
        else:
            accepted = proof
            code = 'close_outcome_joined' if proof.terminal else 'partial_close_joined'
        self._close = replace(close, proof=accepted, revision=proof.revision, as_of_s=self.now_s)
        if code in ('close_outcome_joined', 'partial_close_joined'):
            self._close_s = proof.at_s
            self._problem = 'residual_stop_unverified'
            # A changed or even unchanged close snapshot invalidates stop, account and equity freshness.
            new_open = self._remaining()
            self._fallback = 0 if not old_open else (self._fallback * new_open + old_open - 1) // old_open
            b = self._basis()
            if b is not None:
                self._fallback = max(self._fallback, b.loss_at(self.origin.tickets[0].stop_points))
                if self.reported is not None and b.improves(self.confirmed, self.reported):
                    self._fallback = max(self._fallback, b.loss_at(self.reported))
        else:
            self._problem = code
        return code

    def _expected_account(self, revision, captured):
        stop_points = self.confirmed if self._fresh(self._stop_s) and self.pending is None else None
        return AccountRead(self._identity.scope, revision, captured, True, self._tickets(stop_points),
                           self._close_facts(), self.origin.carry)

    def _account(self, read: AccountRead):
        if not self._scope(read.scope) or not whole(read.revision, 1):
            return 'account_read_not_matched'
        if read.revision <= self._account_rev:
            return 'account_revision_seen'
        self._account_rev = read.revision
        self._book_s = None
        if not self._current(read.captured_s) or read.complete is not True:
            return 'account_read_not_current_complete'
        if self._close is None or not self._close_fresh():
            return 'account_read_waits_for_close'
        if self._remaining() and (not self._fresh(self._stop_s) or self.pending is not None):
            return 'account_read_waits_for_stop'
        expected = self._expected_account(read.revision, self.now_s)
        if canonical_json(asdict(read)) != canonical_json(asdict(expected)):
            return 'account_read_does_not_match_residuals'
        self._book_s = self.now_s
        return 'account_read_joined'

    def _totals(self):
        if self._close is None:
            return self.origin.cash_cents, self.origin.realized_cents, self.origin.entry_fees_cents, self.origin.exit_fees_cents, self._origin_unallocated
        a = self._close.accounting()
        allocated = sum(deal.entry_fee_share_cents for deal in a.deals)
        unallocated = self._origin_unallocated - allocated
        realized = self.origin.realized_cents + a.realized_cents
        cash = self.starting_cash_cents + realized - unallocated
        direct = self.origin.cash_cents + sum(deal.gross_cents - deal.exit_fee_cents for deal in a.deals)
        if unallocated < 0 or cash != direct:
            raise InvalidCheckpoint('Follow-on close cash, realized P/L and entry-fee shares do not conserve.')
        return (cash, realized, self.origin.entry_fees_cents,
                self.origin.exit_fees_cents + sum(deal.exit_fee_cents for deal in a.deals), unallocated)

    def review(self, *, fault=False):
        if fault:
            self._fault = True
        b = self._basis()
        close_fresh = bool(self._close is not None and self._close_fresh())
        stop_fresh = bool(b is not None and self._fresh(self._stop_s) and self._close_fresh())
        account_fresh = bool(self._fresh(self._book_s) and not fault and
                             (self._close is None or (close_fresh and (b is None or stop_fresh) and self.pending is None)))
        equity_fresh = self._fresh(self._equity_s) and not fault
        current_stop = self._current_stop()
        rows = self._risk_rows(current_stop)
        totals = self._totals()
        tickets = self._tickets(current_stop)
        a = self._accounting()
        pending = asdict(self.pending) if self.pending else None
        gates = []
        if fault or self._fault:
            gates.append('race_checkpoint_unavailable')
        if self._close is None:
            gates.append('follow_on_close_not_observed')
        elif not close_fresh:
            p = self._close_proof()
            if p is None or not p.terminal or p.working_e6:
                gates.append('close_in_flight')
            else:
                gates.append('current_close_proof_needed')
        if b is not None and not stop_fresh:
            gates.append(self._problem or 'current_stop_read_needed')
        if pending is not None:
            gates.append('proposal_still_unresolved')
        if self._close is not None and self._remaining() and self._remaining() < 2 * STEP_E6:
            gates.append('residual_grid_review')
        if not account_fresh:
            gates.append('current_account_read_needed')
        if not equity_fresh:
            gates.append('current_equity_mark_needed')
        if self._day.drawdown:
            gates.append('daily_drawdown')
        if self._day.target:
            gates.append('daily_target')
        unique = list(dict.fromkeys(gates))
        return dict(
            at_s=self.now_s, opened_s=self.opened_s, position_id=self._identity.ticket_id,
            symbol=self._identity.symbol, side=self.origin.basis.side,
            original_stop=self.origin.tickets[0].stop_points,
            last_confirmed=self.confirmed, confirmed_id=self.confirmed_id,
            last_reported=self.reported, current_stop=current_stop, stop_fresh=stop_fresh,
            pending=pending, pending_s=self.pending_s, receipt_s=self.receipt_s,
            quote=asdict(self._quote) if self._quote and self._fresh(self._quote.captured_s) else None,
            close_linked=self._close is not None, close_observed_s=self._close_link_s,
            close_plan=asdict(self._close.plan) if self._close else None,
            close_fresh=close_fresh,
            close_terminal=bool(self._close_proof() and self._close_proof().terminal),
            close_facts=[asdict(v) for v in self._close_facts()],
            close_proof=asdict(self._close_proof()) if self._close_proof() else None,
            open_e6=self._remaining(), closed_e6=self.origin.tickets[0].closed_e6 + (a.closed_e6 if a else 0),
            close_working_e6=0 if a is None else a.working_e6,
            close_withdrawn_e6=0 if a is None else a.withdrawn_e6,
            basis=asdict(b) if b else None,
            entry_points=self.origin.basis.entry_points,
            break_even=b.break_even if b else None,
            entry_fee_open_cents=0 if b is None else b.entry_fee_cents,
            exit_fee_model_cents=0 if b is None else b.steps * FEE_PER_SIDE,
            buffer_cents=0 if b is None else b.steps * SLIP_BUFFER,
            nominal_net_cents=0 if b is None else b.net_at(b.entry_points),
            net_at_last_confirmed_cents=0 if b is None else b.net_at(self.confirmed),
            risk_rows=[asdict(r) for r in rows], total_loss_cents=sum(r.loss_cents for r in rows),
            total_margin_cents=sum(r.margin_cents for r in rows),
            tickets=[asdict(t) for t in tickets],
            cash_cents=totals[0], realized_cents=totals[1], entry_fees_cents=totals[2],
            exit_fees_cents=totals[3], unallocated_entry_fees_cents=totals[4],
            equity_cents=getattr(self, '_equity_cents', self.origin.equity_cents),
            account_fresh=account_fresh, equity_fresh=equity_fresh,
            current_account_revision=self._account_rev, close_revision=self._close_revision,
            gates=unique, day_locked=self._day.drawdown or self._day.target,
            status='blocked · no entry evaluated' if unique else 'position evidence joined · no entry evaluated',
            problem=self._problem,
        )


def shape(event):
    """Strictly validate scalar/tuple shapes before a journal replays any observation."""
    from EA.Tests.OfflineEntryHistory.journal import _scalar, _scalars
    from EA.Tests.OfflinePositionContinuity.book import Event as ContinuityEvent
    from EA.Tests.OfflinePositionContinuity.journal import shape as continuity_shape
    from EA.Tests.OfflineStopRecovery.journal import shape as stop_shape

    if type(event) is not Event or not _scalar(event.at_s):
        return False
    data = event.data
    if type(data) in (Cue, Market, Proposal, Receipt, StopRead, Mark):
        return stop_shape(StopEvent(event.at_s, data))
    if type(data) in (CloseObserved, CloseProof):
        return continuity_shape(ContinuityEvent(event.at_s, data))
    if type(data) is AccountRead:
        return (
            _scalars(data, 'tickets', 'closes', 'carry') and type(data.tickets) is tuple and len(data.tickets) == 2
            and all(type(t) is TicketFacts and type(t.key) is Key and _scalars(t, 'key', 'entry_deals')
                    and _scalars(t.key) and type(t.entry_deals) is tuple and len(t.entry_deals) <= MAX_STEPS
                    and all(_scalar(i) for i in t.entry_deals) for t in data.tickets)
            and type(data.closes) is tuple and len(data.closes) == 2
            and all(type(c) is CloseFacts and _scalars(c, 'exit_deals') and type(c.exit_deals) is tuple
                    and len(c.exit_deals) <= MAX_DEALS and all(_scalar(i) for i in c.exit_deals) for c in data.closes)
            and type(data.carry) is tuple and len(data.carry) <= 3
            and all(type(r) is RiskRow and _scalars(r) for r in data.carry)
        )
    return False
