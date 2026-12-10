"""Offline adaptive-trailing review on one verified residual; suggests prices, sends nothing.

The trailing rule is derived state. It is recomputed from recorded quotes on every replay, so a
fixture cannot supply an "already trailed" stop. A suggestion becomes a proposal, and only the
independently verified D-034 evidence pipeline can move the confirmed stop.
"""

from dataclasses import asdict, dataclass, replace

from app.replay.risk import DayGuard
from EA.Tests.OfflineEntryHistory.model import Cue, MAX_CLOCK
from EA.Tests.OfflineExecutionLab.lifecycle import FEE_PER_SIDE, MIN_STOP, SLIP_BUFFER, STEP_E6
from EA.Tests.OfflinePairedOrders.book import Mark
from EA.Tests.OfflinePositionContinuity.book import WholeRead
from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, MAX_AGE_S, whole
from EA.Tests.OfflineStopRecovery.book import (
    CANDIDATE, Basis, Event, Market, Origin, Proposal, Receipt, StopBook, StopRead, _price,
)
from EA.Tests.OfflineTrailingStop.policy import (
    Decision, HOLD, MAX_HISTORY, MAX_SIGNALS, PROPOSE, TrailPolicy, decide, trail_points,
)

REOPENED = 'trail_reopened_without_fresh_proof'
FORWARDED = (Receipt, StopRead, WholeRead, Mark)
DAY_GATES = ('daily_drawdown', 'daily_target')


@dataclass(frozen=True, slots=True)
class TrailCounts:
    signals: int
    proposals: int
    verified: int
    refused_widen: int


class TrailBook:
    """Consume supplied facts and derived suggestions only. Neither is a command."""

    def __init__(self, origin: Origin, stop_events: tuple[Event, ...], policy: TrailPolicy = TrailPolicy()):
        if type(origin) is not Origin or type(policy) is not TrailPolicy:
            raise InvalidCheckpoint('Trailing review needs one verified origin and one fixed policy.')
        self.origin = origin
        self.policy = policy
        self._stop = StopBook(origin)
        for event in stop_events:
            self._stop.observe(event)
        anchor = self._stop.review()
        if not (anchor['stop_fresh'] and anchor['account_fresh'] and anchor['equity_fresh']
                and anchor['pending'] is None):
            raise InvalidCheckpoint('D-036 requires the complete, current D-034 stop anchor.')

        self.now_s = self._stop.now_s
        self.opened_s = self._stop.opened_s
        self._identity = self._stop.key
        self._basis: Basis = origin.basis
        self._request_rev = self._stop._request_rev
        self._history: tuple[int, ...] = ()
        self._signals: tuple[dict, ...] = ()
        self._counts = TrailCounts(0, 0, 0, 0)
        self._last: dict | None = None  # The last recorded ledger row, including its outcome.
        self._problem = None
        self._fault = False

    # --- bounded derived state -------------------------------------------------------------
    def _fresh(self, captured):
        return captured is not None and self.opened_s < captured <= self.now_s <= captured + MAX_AGE_S

    def _executable(self, quote: Market | None):
        if quote is None or not self._fresh(quote.captured_s):
            return None
        return quote.bid if self._basis.side == 'buy' else quote.ask

    def _push(self, quote: Market):
        price = self._executable(quote)
        if price is None:
            return
        self._history = (*self._history, price)[-MAX_HISTORY:]

    def _record(self, decision: Decision, outcome: str | None):
        row = dict(decision.as_row(), outcome=outcome)
        self._last = row
        self._signals = (*self._signals, row)[-MAX_SIGNALS:]
        refused = self._counts.refused_widen + (1 if decision.reason == 'would_widen' else 0)
        self._counts = TrailCounts(self._counts.signals + 1, self._counts.proposals,
                                   self._counts.verified, refused)

    # --- observation -----------------------------------------------------------------------
    def observe(self, event: Event):
        if type(event) is not Event or not whole(event.at_s, self.now_s, MAX_CLOCK):
            raise InvalidCheckpoint('Trailing observations must use the shared monotone fixture clock.')
        self.now_s = event.at_s
        d = event.data
        if type(d) is Cue:
            if d.name == 'clock':
                return 'clock_only'
            if d.name == 'restart':
                code = self._stop.observe(event)
                self.opened_s = self._stop.opened_s
                # The recorded trail path survives as history; no proof freshness survives with it.
                self._problem = 'reopened_without_fresh_proof'
                self._last = None
                return REOPENED if code == 'reopened_with_historical_stop' else code
            raise InvalidCheckpoint('Unknown trailing fixture cue.')
        if type(d) is Market:
            return self._market(event, d)
        if type(d) is Proposal:
            # A supplied proposal is refused: in this slice proposals are derived, never injected.
            return 'trail_proposal_must_be_derived'
        if type(d) in FORWARDED:
            return self._forward(event, d)
        raise InvalidCheckpoint('Not a trailing fixture observation.')

    def _forward(self, event, d):
        code = self._stop.observe(event)
        if type(d) is StopRead:
            if code == 'tightened_stop_verified':
                self._counts = TrailCounts(self._counts.signals, self._counts.proposals,
                                           self._counts.verified + 1, self._counts.refused_widen)
                self._problem = None
            elif code in ('reported_stop_moved_back', 'residual_quantity_disputed', 'reported_stop_not_joined',
                          'stop_read_needs_same_second_quote', 'stop_at_or_inside_quote_buffer',
                          'residual_stop_unconfirmed', 'stop_read_not_current_complete'):
                self._problem = code
        elif code in ('receipt_not_applied', 'receipt_not_matched', 'receipt_already_seen'):
            # A receipt for a derived trail proposal still proves nothing.
            self._problem = self._problem
        return code

    def _market(self, event, d: Market):
        code = self._stop.observe(event)
        if code != 'executable_quote_observed':
            if code == 'quote_reached_last_stop':
                # Price through the trailed stop infers no fill, no release and no P/L.
                self._problem = code
                self._last = None
            return code
        self._push(d)
        decision = decide(self.policy, self._basis, self._stop.confirmed, self._stop.pending,
                          self._stop._quote, self._fresh(self._stop._quote.captured_s),
                          self._history, self.now_s)
        if decision.kind == PROPOSE and self._counts.proposals >= MAX_SIGNALS:
            # A bounded fixture stops suggesting; it never starts sending.
            decision = replace(decision, kind=HOLD, reason='signal_budget_exhausted')
        if decision.kind != PROPOSE:
            self._record(decision, None)
            if decision.reason == 'would_widen':
                self._problem = 'trail_refused_to_widen'
            return code
        outcome = self._emit(decision)
        self._record(decision, outcome)
        if outcome != 'proposal_not_applied':
            self._problem = outcome
            return f'trail_{outcome}'
        self._problem = 'trailing_proposal_unverified'
        return 'trail_proposed'

    def _emit(self, decision: Decision):
        """Turn one derived suggestion into a proposal and let the verified pipeline gate it."""
        if not _price(decision.target) or decision.target == decision.confirmed:
            return 'proposal_basis_mismatch'
        self._request_rev += 1
        proposal = Proposal(self._identity, self._request_rev, self._stop.confirmed,
                            decision.target, self._basis.open_e6)
        code = self._stop.observe(Event(self.now_s, proposal))
        self._counts = TrailCounts(self._counts.signals, self._counts.proposals + 1,
                                   self._counts.verified, self._counts.refused_widen)
        return code

    # --- review ----------------------------------------------------------------------------
    def review(self, candidate=CANDIDATE, *, fault=False):
        if fault:
            self._fault = True
        inner = self._stop.review(candidate, fault=fault or self._fault)
        quote = inner['quote']
        executable = None if quote is None else (quote['bid'] if self._basis.side == 'buy' else quote['ask'])
        trail = trail_points(self.policy, self._history) if self._history else self.policy.base_trail
        pending = inner['pending']
        gates = list(inner['gates'])
        if fault or self._fault:
            # Report this slice's own checkpoint, not the parent reducer's.
            gates = ['trail_checkpoint_unavailable'] + [g for g in gates if g != 'stop_checkpoint_unavailable']
        if pending is not None and 'trailing_proposal_unverified' not in gates:
            gates.insert(gates.index('proposal_still_unresolved') + 1
                         if 'proposal_still_unresolved' in gates else len(gates), 'trailing_proposal_unverified')
        locked = self._basis.net_at(self._stop.confirmed)
        return dict(inner,
                    symbol=self._identity.symbol, side=self._basis.side, position_id=self._identity.ticket_id,
                    policy=asdict(self.policy),
                    trail_points=trail,
                    executable=executable,
                    history=list(self._history),
                    last_decision=self._last,
                    signals=list(self._signals),
                    counts=asdict(self._counts),
                    # The confirmed stop is itself the high-water record: a wider or mismatched
                    # read is refused, so nothing here can ever regress it.
                    high_water=self._stop.confirmed,
                    confirmed=self._stop.confirmed,
                    trailed_into_profit=locked > 0,
                    modeled_lock_cents=max(0, locked),
                    net_at_confirmed_cents=locked,
                    break_even=self._basis.break_even,
                    # True only once the confirmed stop is at or better than after-cost break-even.
                    at_or_inside_break_even=self._stop.confirmed == self._basis.break_even
                    or self._basis.improves(self._stop.confirmed, self._basis.break_even),
                    open_e6=self._basis.open_e6,
                    steps=self._basis.steps,
                    problem=self._problem,
                    gates=gates,
                    status=inner['status'])
