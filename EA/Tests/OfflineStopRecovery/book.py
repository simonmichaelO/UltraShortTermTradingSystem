"""Offline stop-evidence overlay on an independently verified, immutable position book."""

from dataclasses import asdict, dataclass, replace

from app.replay.risk import DayGuard
from EA.Tests.OfflineEntryHistory.model import Cue, Key, MAX_CLOCK
from EA.Tests.OfflineExecutionLab.lifecycle import FEE_PER_SIDE, MIN_STOP, SLIP_BUFFER, STEP_E6
from EA.Tests.OfflinePairedOrders.book import Mark, _key
from EA.Tests.OfflinePartialClose.close_ledger import on_grid
from EA.Tests.OfflinePositionContinuity.book import CloseFacts, TicketFacts, WholeRead
from EA.Tests.OfflinePositionContinuity.journal import load as load_positions
from EA.Tests.OfflineRecoveryLab.recovery_ledger import Head, InvalidCheckpoint, MAX_AGE_S, MAX_VALUE, canonical_json, whole
from EA.Tests.OfflineWorkbench.portfolio_case import CANDIDATE as BASE_CANDIDATE, RiskRow, review_risk

CANDIDATE = replace(BASE_CANDIDATE, margin_cents=1900)
DAY_GATES = ('daily_drawdown', 'daily_target')


def _price(n):
    return whole(n, 1000, 1_000_000)


@dataclass(frozen=True, slots=True)
class Basis:
    side: str
    entry_points: int
    open_e6: int
    entry_fee_cents: int  # Paid earlier and attributed to these still-open lots.

    def __post_init__(self):
        if (self.side not in ('buy', 'sell') or not _price(self.entry_points)
                or not on_grid(self.open_e6, STEP_E6, STEP_E6) or not whole(self.entry_fee_cents)):
            raise InvalidCheckpoint('Invalid residual cost basis.')

    @property
    def direction(self):
        return 1 if self.side == 'buy' else -1

    @property
    def steps(self):
        return self.open_e6 // STEP_E6

    @property
    def break_even(self):
        fee_per_step = (self.entry_fee_cents + self.steps - 1) // self.steps
        return self.entry_points + self.direction * (fee_per_step + FEE_PER_SIDE + SLIP_BUFFER)

    def net_at(self, stop):
        if not _price(stop):
            raise InvalidCheckpoint('Not a fixture stop price.')
        # Stop is compared to the executable side; do not charge the spread a second time.
        return self.steps * (self.direction * (stop - self.entry_points) - SLIP_BUFFER - FEE_PER_SIDE) - self.entry_fee_cents

    def loss_at(self, stop):
        return max(0, -self.net_at(stop))  # A locked-in modeled profit is not a credit against other risk.

    def improves(self, new, old):
        return _price(old) and _price(new) and self.direction * (new - old) > 0

    def distance(self, stop, bid, ask):
        executable = bid if self.side == 'buy' else ask
        return self.direction * (executable - stop)


@dataclass(frozen=True, slots=True)
class Origin:
    head: Head
    at_s: int
    tickets: tuple[TicketFacts, TicketFacts]
    close: CloseFacts
    carry: tuple[RiskRow, ...]
    risk: tuple[RiskRow, RiskRow]
    basis: Basis
    equity_cents: int
    cash_cents: int
    realized_cents: int
    entry_fees_cents: int
    exit_fees_cents: int
    day: tuple[int, int, int, bool, bool]  # start, peak, max drawdown bps, drawdown latch, target latch


def read_origin(path, seed, expected: Head) -> Origin:
    """Re-read the D-033 replay, not its HTML or an independently supplied position size."""
    _, source = load_positions(path, seed, expected)
    v = source.review(BASE_CANDIDATE)
    if any(g not in DAY_GATES for g in v['gates']):
        raise InvalidCheckpoint('Stop overlay requires a joined terminal residual book and equity.')
    positions = source._positions()
    rows = tuple(row[0] for row in positions)
    if (source._close is None or not all(r.open_e6 and not r.reserved_e6 and _price(r.stop_points) for r in rows)
            or not rows[0].closed_e6):
        raise InvalidCheckpoint('This fixture needs a partial-close residual and a separate protected ticket.')
    p = source._close.position
    a = source._close.accounting()
    b = Basis(p.side, p.entry_points, a.remaining_e6, a.unallocated_entry_fee_cents)
    risk = tuple(RiskRow('position', f.key.ticket_id, f.key.symbol, side, f.open_e6, loss, margin)
                 for f, _, side, loss, margin in positions)
    if (p.position_id != rows[0].key.ticket_id or p.symbol != rows[0].key.symbol or a.remaining_e6 != rows[0].open_e6
            or p.stop_points != rows[0].stop_points or b.loss_at(p.stop_points) != risk[0].loss_cents):
        raise InvalidCheckpoint('Residual, binding and original cost model disagree.')
    day = source._pair._day
    return Origin(expected, source._pair.now_s, rows, source._close_facts(), seed.carry, risk, b,
                  v['equity_cents'], v['cash_cents'], v['realized_cents'], v['entry_fee_cents'], v['exit_fee_cents'],
                  (day.start, day.peak, day.max_drawdown_bps, day.drawdown, day.target))


@dataclass(frozen=True, slots=True)
class Market:
    scope: str
    symbol: str
    captured_s: int
    bid: int
    ask: int


@dataclass(frozen=True, slots=True)
class Proposal:
    key: Key
    request_id: int
    from_stop: int
    target_stop: int
    open_e6: int


@dataclass(frozen=True, slots=True)
class Receipt:
    key: Key
    request_id: int
    target_stop: int


@dataclass(frozen=True, slots=True)
class StopRead:
    key: Key
    revision: int
    captured_s: int
    complete: bool
    open_e6: int
    stop_points: int | None
    applied_id: int


@dataclass(frozen=True, slots=True)
class Event:
    at_s: int
    data: Cue | Market | Proposal | Receipt | StopRead | WholeRead | Mark


class StopBook:
    """Consume supplied facts only. Neither proposals nor receipts represent commands."""

    def __init__(self, origin: Origin):
        self.origin = origin
        self.key = origin.tickets[0].key
        self.now_s = self.opened_s = origin.at_s
        self.confirmed = self.reported = origin.tickets[0].stop_points
        self.confirmed_id = 0
        self.pending: Proposal | None = None
        self.pending_s = self.receipt_s = None
        self._quote: Market | None = None
        self._market_s = self._stop_s = self._book_s = self._equity_s = None
        self._stop_rev = self._whole_rev = self._mark_rev = self._request_rev = 0
        self._problem = None
        self._fallback = origin.risk[0].loss_cents
        self._equity = origin.equity_cents
        start, peak, max_drop, drawdown, target = origin.day
        self._day = DayGuard(start)
        self._day.peak, self._day.max_drawdown_bps, self._day.drawdown, self._day.target = peak, max_drop, drawdown, target

    def _fresh(self, capture):
        return capture is not None and self.opened_s < capture <= self.now_s <= capture + MAX_AGE_S

    def _current(self, capture):
        return whole(capture, self.now_s, self.now_s) and self._fresh(capture)

    def _mine(self, key):
        return _key(key) and key == self.key

    def _scope(self, scope):
        return type(scope) is str and scope == self.key.scope

    def _distance(self, price):
        return self.origin.basis.distance(price, self._quote.bid, self._quote.ask)

    def observe(self, event: Event):
        if type(event) is not Event or not whole(event.at_s, self.now_s, MAX_CLOCK):
            raise InvalidCheckpoint('Stop observations must use the shared monotone fixture clock.')
        d = event.data
        self.now_s = event.at_s
        if type(d) is Cue:
            if d.name == 'clock':
                return 'clock_only'
            if d.name == 'restart':
                self.opened_s = self.now_s
                self._quote = self._stop_s = self._book_s = self._equity_s = None
                return 'reopened_with_historical_stop'
            raise InvalidCheckpoint('Unknown stop fixture cue.')
        if type(d) is Market:
            return self._market(d)
        if type(d) is Proposal:
            return self._proposal(d)
        if type(d) is Receipt:
            return self._receipt(d)
        if type(d) is StopRead:
            return self._stop(d)
        if type(d) is WholeRead:
            return self._whole(d)
        if type(d) is Mark:
            return self._mark(d)
        raise InvalidCheckpoint('Not a stop fixture observation.')

    def _market(self, d):
        if (not self._scope(d.scope) or type(d.symbol) is not str or d.symbol != self.key.symbol
                or not self._current(d.captured_s) or (self._market_s is not None and d.captured_s <= self._market_s)):
            return 'quote_not_current_or_matched'
        self._market_s = d.captured_s
        if not _price(d.bid) or not _price(d.ask) or d.bid >= d.ask:
            self._quote = self._stop_s = self._book_s = None
            self._problem = 'matched_quote_unusable'
            return self._problem
        self._quote = d
        if self._distance(self.confirmed) <= 0:
            self._stop_s = self._book_s = None
            self._problem = 'quote_reached_last_stop'
            return self._problem  # No close, fill, or recovery is inferred from crossing a stop.
        return 'executable_quote_observed'

    def _proposal(self, d):
        if not self._mine(d.key) or not whole(d.request_id, 1):
            return 'proposal_not_matched'
        if d.request_id <= self._request_rev:
            return 'proposal_id_seen'
        self._request_rev = d.request_id
        if self.pending is not None:
            return 'prior_proposal_unresolved'
        if not whole(d.from_stop, self.confirmed, self.confirmed) or not whole(d.open_e6, self.origin.basis.open_e6, self.origin.basis.open_e6):
            return 'proposal_basis_mismatch'
        if not self._fresh(self._stop_s) or not self._quote or not self._fresh(self._quote.captured_s):
            return 'current_stop_and_quote_needed'
        if not self.origin.basis.improves(d.target_stop, self.confirmed):
            return 'proposal_does_not_tighten'
        if self._distance(d.target_stop) < MIN_STOP:
            return 'proposal_inside_executable_buffer'
        self.pending, self.pending_s, self.receipt_s = d, self.now_s, None
        self._book_s = None
        return 'proposal_not_applied'

    def _receipt(self, d):
        p = self.pending
        if (not self._mine(d.key) or p is None or not whole(d.request_id, p.request_id, p.request_id)
                or not whole(d.target_stop, p.target_stop, p.target_stop)):
            return 'receipt_not_matched'
        if self.receipt_s is not None:
            return 'receipt_already_seen'
        self.receipt_s = self.now_s
        return 'receipt_not_applied'

    def _stop(self, d):
        if not self._mine(d.key) or not whole(d.revision, 1):
            return 'stop_read_not_matched'
        if d.revision <= self._stop_rev:
            return 'stop_revision_seen'
        self._stop_rev, self._stop_s, self._book_s = d.revision, None, None
        b, p = self.origin.basis, self.pending
        if not self._current(d.captured_s) or d.complete is not True:
            code = 'stop_read_not_current_complete'
        elif not whole(d.open_e6, b.open_e6, b.open_e6):
            code = 'residual_quantity_disputed'
        elif not _price(d.stop_points):
            self.reported = None
            code = 'residual_stop_unconfirmed'
        else:
            self.reported = d.stop_points
            same = d.stop_points == self.confirmed and whole(d.applied_id, self.confirmed_id, self.confirmed_id)
            change = (p is not None and whole(d.applied_id, p.request_id, p.request_id) and d.stop_points == p.target_stop
                      and d.captured_s > self.pending_s and b.improves(d.stop_points, self.confirmed))
            if b.improves(self.confirmed, d.stop_points):
                self._fallback = max(self._fallback, b.loss_at(d.stop_points))
                code = 'reported_stop_moved_back'
            elif not (same or change):
                code = 'reported_stop_not_joined'
            elif self._quote is None or self._quote.captured_s != d.captured_s:
                code = 'stop_read_needs_same_second_quote'
            elif self._distance(d.stop_points) < (MIN_STOP if change else 1):
                code = 'stop_at_or_inside_quote_buffer'
            else:
                if change:
                    self.confirmed, self.confirmed_id = d.stop_points, d.applied_id
                    self.pending = self.pending_s = self.receipt_s = None
                self._stop_s, self._problem = d.captured_s, None
                self._fallback = self.origin.risk[0].loss_cents
                return 'tightened_stop_verified' if change else 'known_stop_verified'
        self._problem = code
        return code

    def _whole(self, read):
        if not self._scope(read.scope) or not whole(read.revision, 1):
            return 'account_read_not_matched'
        if read.revision <= self._whole_rev:
            return 'account_revision_seen'
        self._whole_rev, self._book_s = read.revision, None
        if not self._current(read.captured_s) or read.complete is not True:
            return 'account_read_not_current_complete'
        o = self.origin
        want = WholeRead(read.scope, read.revision, self.now_s, True,
                         (replace(o.tickets[0], stop_points=self.confirmed), o.tickets[1]), o.close, o.carry)
        if canonical_json(asdict(read)) != canonical_json(asdict(want)):
            return 'account_read_does_not_match_residuals'
        if not self._fresh(self._stop_s) or self.pending is not None:
            return 'account_read_waits_for_stop'
        self._book_s = self.now_s
        return 'account_read_joined'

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
        self._equity, self._equity_s = m.equity_cents, self.now_s
        return 'equity_mark_observed'

    def review(self, candidate=CANDIDATE, *, fault=False):
        o, p = self.origin, self.pending
        fresh = not fault and self._fresh(self._stop_s)
        book_fresh, mark_fresh = not fault and self._fresh(self._book_s) and fresh, not fault and self._fresh(self._equity_s)
        estimate = o.basis.loss_at(self.confirmed) if fresh else self._fallback
        risk = (replace(o.risk[0], loss_cents=estimate), o.risk[1], *o.carry)
        report = review_risk(risk, candidate, self._equity, self.key.symbol)
        gates = []
        if fault:
            gates.append('stop_checkpoint_unavailable')
        if not fresh:
            gates.append(self._problem or 'current_stop_read_needed')
        if p is not None:
            gates.append('proposal_still_unresolved')
        if not book_fresh:
            gates.append('current_account_read_needed')
        if not mark_fresh:
            gates.append('current_equity_mark_needed')
        if self._day.drawdown:
            gates.append('daily_drawdown')
        if self._day.target:
            gates.append('daily_target')
        return dict(at_s=self.now_s, opened_s=self.opened_s, original_stop=o.tickets[0].stop_points,
                    last_confirmed=self.confirmed, confirmed_id=self.confirmed_id, last_reported=self.reported,
                    current_stop=self.confirmed if fresh else None, stop_fresh=fresh, account_fresh=book_fresh,
                    pending=asdict(p) if p else None, receipt_s=self.receipt_s, equity_fresh=mark_fresh,
                    quote=asdict(self._quote) if self._quote and self._fresh(self._quote.captured_s) else None,
                    entry_points=o.basis.entry_points, break_even=o.basis.break_even,
                    nominal_net_cents=o.basis.net_at(o.basis.entry_points), last_stop_net_cents=o.basis.net_at(self.confirmed),
                    buffer_cents=o.basis.steps * SLIP_BUFFER, open_entry_fee_cents=o.basis.entry_fee_cents,
                    model_exit_fee_cents=o.basis.steps * FEE_PER_SIDE,
                    origin_tickets=[asdict(t) for t in o.tickets], risk=[asdict(r) for r in risk], projection=report,
                    cash_cents=o.cash_cents, realized_cents=o.realized_cents, equity_cents=self._equity,
                    entry_fees_cents=o.entry_fees_cents, exit_fees_cents=o.exit_fees_cents, gates=gates,
                    status='blocked' if gates or report['vetoes'] else 'fits_offline_review')
