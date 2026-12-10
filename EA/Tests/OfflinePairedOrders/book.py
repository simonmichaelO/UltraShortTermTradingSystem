"""Read two scoped mock orders together. No adapter, submit path or entry authorisation."""

from copy import deepcopy
from dataclasses import asdict, dataclass, replace

from app.replay.risk import DayGuard
from EA.Tests.OfflineEntryHistory.model import Cue, Event, History, Key, Ledger, Leg, MAX_CLOCK, Notice, Seed
from EA.Tests.OfflineExecutionLab.lifecycle import Deal, Quote, STEP_E6, _valid_quote
from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, MAX_AGE_S, MAX_VALUE, canonical_json, whole
from EA.Tests.OfflineWorkbench.portfolio_case import Candidate, RiskRow, review_risk


@dataclass(frozen=True, slots=True)
class PairSeed:
    scope: str
    orders: tuple[Seed, Seed]
    carry: tuple[RiskRow, ...]
    starting_equity_cents: int
    starting_cash_cents: int


@dataclass(frozen=True, slots=True)
class OnOrder:
    key: Key
    data: Cue | Leg | Notice | History


@dataclass(frozen=True, slots=True)
class Mark:
    scope: str
    revision: int
    captured_s: int
    equity_cents: int


@dataclass(frozen=True, slots=True)
class OrderFacts:
    key: Key
    filled_steps: int
    working_steps: int
    withdrawn_steps: int
    deal_ids: tuple[int, ...]
    stop: int | None


@dataclass(frozen=True, slots=True)
class AccountRead:
    scope: str
    revision: int
    captured_s: int
    complete: bool
    orders: tuple[OrderFacts, ...]
    carry: tuple[RiskRow, ...]


@dataclass(frozen=True, slots=True)
class Observation:
    at_s: int
    data: Cue | Quote | OnOrder | Mark | AccountRead


def _key(key) -> bool:
    return (type(key) is Key and type(key.scope) is str and type(key.symbol) is str
            and whole(key.order_id, 1) and whole(key.ticket_id, 1))


class PairBook:
    """One clock, two independent reducers, and a read-only account projection."""

    def __init__(self, seed: PairSeed):
        if (type(seed) is not PairSeed or type(seed.scope) is not str
                or type(seed.orders) is not tuple or len(seed.orders) != 2
                or any(type(order) is not Seed or order.scope != seed.scope for order in seed.orders)
                or type(seed.carry) is not tuple or len(seed.carry) > 3
                or not whole(seed.starting_equity_cents, 1) or not whole(seed.starting_cash_cents)):
            raise InvalidCheckpoint('Invalid paired fixture binding.')
        # Both legs share a fictional quote; side depth is independent only for this opposite-side fixture.
        a, b = seed.orders
        ledgers = (Ledger(a), Ledger(b))
        if ({a.plan.side, b.plan.side} != {'buy', 'sell'} or a.starting_quote != b.starting_quote
                or a.plan.order_id == b.plan.order_id or a.plan.ticket_id == b.plan.ticket_id
                or any(type(row) is not RiskRow or row.kind != 'position'
                       or row.key in (a.plan.ticket_id, b.plan.ticket_id) for row in seed.carry)):
            raise InvalidCheckpoint('Each order and position must have a distinct fixture identity.')
        review_risk(seed.carry, Candidate('EURUSD', STEP_E6 * 2, 1, 1), seed.starting_equity_cents, 'EURUSD')
        self.seed = seed
        self._orders = {a.key: ledgers[0], b.key: ledgers[1]}
        self.now_s = self.opened_s = 0
        self.identity_hold = False
        self._day = DayGuard(seed.starting_equity_cents)
        self._equity = seed.starting_equity_cents
        self._mark_revision = self._read_revision = 0
        self._mark_s: int | None = None
        self._read_s: int | None = None

    def _current(self, captured_s):
        return whole(captured_s, self.now_s, self.now_s) and self.opened_s < captured_s

    def _fresh(self, observed_s):
        return observed_s is not None and self.opened_s < observed_s <= self.now_s <= observed_s + MAX_AGE_S

    def _views(self, storage_fault=False):
        result = []
        for order in self._orders.values():
            view = order.view(storage_fault=storage_fault or self.identity_hold)
            if self.identity_hold and not storage_fault:
                view = replace(view, hold='deal_id_scope_conflict')
            result.append((order, view))
        return tuple(result)

    def rows_for_check(self) -> tuple[OrderFacts, ...]:
        return tuple(OrderFacts(order.seed.key, view.confirmed_steps, view.reserved_steps, view.withdrawn_steps,
                                tuple(row.deal.deal_id for row in order.legs if row.confirmed_s is not None),
                                view.verified_stop) for order, view in self._views())

    def review(self, candidate: Candidate, *, storage_fault=False):
        views = self._views(storage_fault)
        risk_rows = list(self.seed.carry)
        orders = []
        for order, view in views:
            p = order.seed.plan
            active = view.confirmed_steps + view.reserved_steps
            if active:
                # One potential or held position slot per linked ticket, never one per deal fragment.
                risk_rows.append(RiskRow('reservation' if view.reserved_steps else 'position',
                                         p.order_id if view.reserved_steps else p.ticket_id,
                                         p.symbol, 'unresolved' if view.reserved_steps else p.side,
                                         active * STEP_E6, view.held_loss_cents + view.reserved_loss_cents,
                                         view.projected_margin_cents))
            quantity = asdict(view)
            del quantity['cash_cents']  # Cash belongs to the account, not either order.
            orders.append(dict(key=asdict(order.seed.key), side=p.side, expires_s=p.expires_s,
                               quantity=quantity, legs=[asdict(row) for row in order.legs]))
        report = review_risk(tuple(risk_rows), candidate, self._equity, 'EURUSD')
        marks_fresh = not storage_fault and self._fresh(self._mark_s)
        paired_fresh = not storage_fault and not self.identity_hold and self._fresh(self._read_s)
        fees = sum(v.fees_paid_cents for _, v in views)
        gates = tuple(code for blocked, code in (
            (storage_fault, 'checkpoint_unavailable'),
            (self.identity_hold, 'account_deal_id_conflict'),
            (any(v.hold is not None for _, v in views), 'order_review_hold'),
            (any(v.reserved_steps for _, v in views), 'unresolved_orders'),
            (any(not v.fresh_history for _, v in views), 'order_history_not_fresh'),
            (not paired_fresh, 'complete_account_read_needed'),
            (not marks_fresh, 'fresh_equity_needed'),
            (self._day.drawdown, 'daily_drawdown'),
            (self._day.target, 'daily_target'),
        ) if blocked)
        return dict(at_s=self.now_s, opened_s=self.opened_s, orders=orders, equity_cents=self._equity,
                    cash_cents=self.seed.starting_cash_cents - fees, fees_cents=fees, peak_cents=self._day.peak,
                    equity_fresh=marks_fresh, account_read_fresh=paired_fresh, slots=len(risk_rows),
                    report=report, gates=gates, status='blocked' if gates or report['vetoes'] else 'fits_offline_review')

    def observe(self, event: Observation) -> str:
        if type(event) is not Observation or not whole(event.at_s, self.now_s, MAX_CLOCK):
            raise InvalidCheckpoint('Paired observation clock is not monotone.')
        at, data = event.at_s, event.data
        if type(data) is Quote:
            if at <= self.now_s or not _valid_quote(data, at):
                raise InvalidCheckpoint('A shared quote must precede other observations in its own second.')
            self.now_s = at
            outcomes = tuple(order.observe(Event(at, data)) for order in self._orders.values())
            return 'shared_quote_saved' if 'pricing_evidence_saved_only' in outcomes else 'shared_quote_without_offer'
        if type(data) is Cue:
            if data.name not in ('clock', 'restart'):
                raise InvalidCheckpoint('Account cue cannot target a single order.')
            self.now_s = at
            for order in self._orders.values():
                order.observe(Event(at, data))
            if data.name == 'restart':
                self.opened_s, self._mark_s, self._read_s = at, None, None
                return 'pair_reopened_without_fresh_proof'
            return 'clock_only'
        self.now_s = at
        for order in self._orders.values():
            order.observe(Event(at, Cue('clock')))
        if type(data) is OnOrder:
            return self._on_order(data)
        if type(data) is Mark:
            return self._mark(data)
        if type(data) is AccountRead:
            return self._account_read(data)
        raise InvalidCheckpoint('Unknown paired observation.')

    def _on_order(self, envelope: OnOrder):
        key, data = envelope.key, envelope.data
        if not _key(key) or key not in self._orders:
            return 'order_not_matched'
        if type(data) in (Notice, History):
            if not _key(data.key) or data.key != key:
                return 'order_evidence_not_matched'
        elif type(data) is Leg:
            d = data.deal
            if type(d) is not Deal:
                return 'order_evidence_not_matched'
            binding = Key(data.scope, d.order_id, d.ticket_id, d.symbol)
            if not _key(binding) or binding != key:
                return 'order_evidence_not_matched'
        elif type(data) is not Cue or data.name not in ('cancel_request', 'entry_receipt', 'cancel_receipt'):
            raise InvalidCheckpoint('This observation is not a scoped order fact.')
        if self.identity_hold:
            return 'account_identity_review_hold'
        active = self._orders[key]
        trial = deepcopy(active)
        result = trial.observe(Event(self.now_s, data))
        trial_ids = {row.deal.deal_id for row in trial.legs}
        other_ids = {row.deal.deal_id for other_key, other in self._orders.items() if other_key != key for row in other.legs}
        if trial_ids & other_ids:
            # Neither assignment of the disputed extra leg is trusted. Keep prior booked facts.
            self.identity_hold, self._read_s = True, None
            return 'account_deal_id_conflict'
        if trial.view() != active.view():
            self._read_s = None
        self._orders[key] = trial
        return result

    def _mark(self, mark: Mark):
        if type(mark.scope) is not str or mark.scope != self.seed.scope or not whole(mark.revision, 1):
            return 'equity_not_matched'
        if mark.revision <= self._mark_revision:
            return 'equity_revision_seen'
        self._mark_revision, self._mark_s = mark.revision, None
        if not self._current(mark.captured_s) or not whole(mark.equity_cents, -MAX_VALUE):
            return 'equity_not_current'
        self._day.observe(mark.equity_cents)
        if mark.equity_cents <= 0:
            # Keep the last usable projection strictly historical. A current zero/negative mark still latches loss.
            return 'equity_nonpositive'
        self._equity = mark.equity_cents
        self._mark_s = self.now_s
        return 'equity_observed'

    def _account_read(self, proof: AccountRead):
        if type(proof.scope) is not str or proof.scope != self.seed.scope or not whole(proof.revision, 1):
            return 'account_read_not_matched'
        if proof.revision <= self._read_revision:
            return 'account_read_revision_seen'
        self._read_revision, self._read_s = proof.revision, None
        if not self._current(proof.captured_s) or proof.complete is not True:
            return 'account_read_not_current_and_complete'
        wanted = self.rows_for_check()
        # JSON comparison distinguishes integer quantities from Boolean/float lookalikes.
        if (type(proof.orders) is not tuple or len(proof.orders) != len(wanted)
                or canonical_json([asdict(row) for row in proof.orders]) != canonical_json([asdict(row) for row in wanted])
                or type(proof.carry) is not tuple
                or canonical_json([asdict(row) for row in proof.carry]) != canonical_json([asdict(row) for row in self.seed.carry])):
            return 'account_read_does_not_join_both'
        if self.identity_hold or any(v.phase != 'terminal_verified' or v.reserved_steps or not v.fresh_history for _, v in self._views()):
            return 'account_read_waits_for_orders'
        self._read_s = self.now_s
        return 'paired_account_read_verified'
