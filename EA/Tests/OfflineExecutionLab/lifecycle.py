"""One order lifecycle on a fictional EURUSD clock. No I/O, adapter, submit, cancel or retry."""

from dataclasses import dataclass, replace

from app.replay.risk import AGGREGATE_BPS, BASIS, MARGIN_BPS, SINGLE_BPS
from EA.Tests.OfflineRecoveryLab.recovery_ledger import whole

STEP_E6 = 10_000  # 0.01 lot, invented here; the request minimum is 2 steps.
MIN_STEPS = 2
MAX_STEPS = 12
MAX_SECOND = 120
MAX_SPREAD = 8
MIN_STOP = 3
SLIP_BUFFER = 4
FEE_PER_SIDE = 3
MARGIN_PER_STEP = 92


class PlanRefused(ValueError):
    """An unusable fixture plan never gets a reservation."""


@dataclass(frozen=True, slots=True)
class Quote:
    second: int
    bid: int
    ask: int
    slip: int
    depth_steps: int  # Supplied hypothetical liquidity, not market depth.


@dataclass(frozen=True, slots=True)
class Plan:
    order_id: int
    ticket_id: int
    symbol: str
    kind: str
    side: str
    steps: int
    eligible_s: int
    expires_s: int
    bound: int  # Buy price ceiling or sell price floor; for a limit this is the limit price.
    stop: int  # Original protective stop; not the price that activates a stop entry.
    trigger: int | None = None


@dataclass(frozen=True, slots=True)
class Risk:
    equity_cents: int = 10_000
    other_loss_cents: int = 0
    other_margin_cents: int = 0
    starting_cash_cents: int = 10_000  # Independently supplied; not computed from an equity mark.


@dataclass(frozen=True, slots=True)
class Offer:
    quote: Quote
    price: int
    max_steps: int


@dataclass(frozen=True, slots=True)
class Deal:
    order_id: int
    ticket_id: int
    symbol: str
    deal_id: int
    at_s: int  # Execution second in the fixture, validated against the saved quote.
    steps: int
    price: int
    fee_cents: int
    verified_stop: int | None


@dataclass(frozen=True, slots=True)
class Terminal:
    order_id: int
    ticket_id: int
    symbol: str
    at_s: int
    reason: str
    complete: bool
    deal_ids: tuple[int, ...]
    filled_steps: int
    withdrawn_steps: int


@dataclass(frozen=True, slots=True)
class State:
    phase: str
    requested_steps: int
    known_filled_steps: int
    working_steps: int
    withdrawn_steps: int
    working_loss_cents: int
    held_loss_cents: int
    projected_margin_cents: int
    fees_paid_cents: int
    cash_after_entry_fees_cents: int  # Never equity, no floating marks or closes in this lab.
    stop: int | None  # A planned stop doesn't count as a verified position stop.
    triggered_s: int | None
    closure_ack_seen: bool
    proof_needed: bool


def _valid_quote(q, second):
    return (type(q) is Quote and whole(q.second, second, second) and whole(q.bid, 1_000, 999_999)
            and whole(q.ask, q.bid + 1, 1_000_000) and whole(q.slip, 0, 3)
            and whole(q.depth_steps, 0, MAX_STEPS))


def _price(q: Quote, side: str) -> int:
    return q.ask + q.slip if side == 'buy' else q.bid - q.slip


def _on_safe_side(plan: Plan, q: Quote) -> bool:
    return q.bid - plan.stop >= MIN_STOP if plan.side == 'buy' else plan.stop - q.ask >= MIN_STOP


def _loss_unit(plan: Plan, price: int) -> int:
    # One point per step is one fictional cent. Entry price already includes its side and slip.
    distance = price - plan.stop if plan.side == 'buy' else plan.stop - price
    return distance + SLIP_BUFFER + 2 * FEE_PER_SIDE


def _fits_bound(plan: Plan, price: int) -> bool:
    return price <= plan.bound if plan.side == 'buy' else price >= plan.bound


def _check_plan(p: Plan, q: Quote, risk: Risk):
    if (type(p) is not Plan or type(risk) is not Risk or p.symbol != 'EURUSD' or p.side not in ('buy', 'sell')
            or p.kind not in ('market', 'limit', 'stop') or not whole(p.order_id, 1) or not whole(p.ticket_id, 1)
            or not whole(p.steps, MIN_STEPS, MAX_STEPS) or not whole(p.eligible_s, 1, MAX_SECOND - 1)
            or not whole(p.expires_s, p.eligible_s + 1, MAX_SECOND)
            or not whole(p.bound, 1_000, 1_000_000) or not whole(p.stop, 1_000, 1_000_000)
            or not _valid_quote(q, 0) or not whole(risk.equity_cents, 1) or not whole(risk.starting_cash_cents)
            or not whole(risk.other_loss_cents) or not whole(risk.other_margin_cents)):
        raise PlanRefused('invalid_plan_or_book')
    direction = 1 if p.side == 'buy' else -1
    entry_quote = q.ask if p.side == 'buy' else q.bid
    if p.kind == 'market' and p.expires_s != p.eligible_s + 1:
        raise PlanRefused('market_has_one_eligible_second')
    if p.kind == 'stop':
        if (not whole(p.trigger, 1_000, 1_000_000) or direction * (p.trigger - entry_quote) <= 0
                or not _fits_bound(p, p.trigger)):
            raise PlanRefused('invalid_stop_entry_trigger_or_bound')
    elif p.trigger is not None:
        raise PlanRefused('trigger_not_used_for_non_stop_entry')
    if p.kind == 'limit' and direction * (p.bound - entry_quote) >= 0:
        raise PlanRefused('limit_not_passive_at_plan')
    if p.kind == 'market' and not _fits_bound(p, _price(q, p.side)):
        raise PlanRefused('market_bound_not_met_at_plan')
    if direction * (p.bound - p.stop) < MIN_STOP or not _on_safe_side(p, q):
        raise PlanRefused('initial_stop_invalid_at_plan')
    if q.ask - q.bid > MAX_SPREAD:
        raise PlanRefused('wide_spread_at_plan')
    loss = _loss_unit(p, p.bound) * p.steps
    for check, cap, reason in (
        (loss, SINGLE_BPS, 'single_risk'),
        (risk.other_loss_cents + loss, AGGREGATE_BPS, 'aggregate_risk'),
        (risk.other_margin_cents + MARGIN_PER_STEP * p.steps, MARGIN_BPS, 'margin_cap'),
    ):
        if check * BASIS > risk.equity_cents * cap:
            raise PlanRefused(reason)


class Lifecycle:
    """Observe one predeclared fixture. Price eligibility, receipts and joined fills are separate."""

    def __init__(self, plan: Plan, start_quote: Quote, risk: Risk = Risk()):
        _check_plan(plan, start_quote, risk)
        self.plan, self.risk = plan, risk
        self.second = 0
        self.quote: Quote | None = start_quote
        self.offer: Offer | None = None
        self._deals: tuple[Deal, ...] = ()
        self._unverified: Deal | None = None  # Identified priced leg, but no matching stop evidence.
        self._terminal: Terminal | None = None
        self._triggered_s: int | None = None
        self._cancel_seen = False
        self._cancel_ack_seen = False

    @property
    def deals(self):
        return self._deals

    def state(self) -> State:
        p = self.plan
        filled = sum(d.steps for d in self._deals)
        withdrawn = 0 if self._terminal is None else self._terminal.withdrawn_steps
        working = p.steps - filled - withdrawn
        if not 0 <= filled <= p.steps or working < 0 or (self._terminal is not None and working != 0):
            raise RuntimeError('Fixture quantity conservation failed.')
        working_loss = working * _loss_unit(p, p.bound)
        held_loss = sum(d.steps * _loss_unit(p, d.price) for d in self._deals)
        fees = sum(d.fee_cents for d in self._deals)
        phase = ('resolved' if working == 0 else 'proof_needed' if self._unverified is not None else
                 'expired_unconfirmed' if self.second >= p.expires_s else
                 'withdrawal_unconfirmed' if self._cancel_seen else 'working')
        return State(phase, p.steps, filled, working, withdrawn, working_loss, held_loss,
                     (working + filled) * MARGIN_PER_STEP, fees, self.risk.starting_cash_cents - fees,
                     p.stop if filled else None, self._triggered_s, self._cancel_ack_seen,
                     self._unverified is not None)

    def observe_receipt(self, kind: str) -> str:
        """The names describe supplied events, not methods that request broker actions."""
        if self.state().working_steps == 0:
            return 'late_receipt_no_change'
        if kind == 'entry_received':
            return 'entry_receipt_only'
        if kind == 'cancel_requested':
            self._cancel_seen = True
            return 'cancel_request_observed'
        if kind == 'cancel_received' and self._cancel_seen:
            self._cancel_ack_seen = True
            return 'cancel_receipt_only'
        return 'receipt_not_matched'

    def observe_second(self, second: int, quote: Quote | None = None) -> str:
        """At most one offer per observed second. No quote reuse or backdating."""
        self.quote, self.offer = None, None
        if not whole(second, self.second + 1, MAX_SECOND):
            raise ValueError('Invalid fixture second.')
        self.second = second
        if quote is not None and not _valid_quote(quote, second):
            raise ValueError('Invalid fixture quote.')
        self.quote = quote
        p = self.plan
        remaining = self.state().working_steps
        if not remaining:
            return 'intent_resolved'
        if self._unverified is not None:
            return 'unconfirmed_protection_hold'
        if second >= p.expires_s:
            return 'window_ended_evidence_required'
        if second < p.eligible_s:
            return 'too_early'
        if quote is None:
            return 'no_quote'
        if p.kind == 'stop' and self._triggered_s is None:
            hit = quote.ask >= p.trigger if p.side == 'buy' else quote.bid <= p.trigger
            if not hit:
                return 'waiting_for_trigger'
            self._triggered_s = second  # The observed trigger is not a price or a deal.
        px = _price(quote, p.side)
        if not _fits_bound(p, px):
            return 'outside_price_bound'
        if quote.ask - quote.bid > MAX_SPREAD:
            return 'spread_veto'
        if not _on_safe_side(p, quote):
            return 'protective_stop_invalid_now'
        if not quote.depth_steps:
            return 'no_modeled_liquidity'
        self.offer = Offer(quote, px, min(remaining, quote.depth_steps))
        return 'price_eligible_not_filled'

    def _owner(self, evidence) -> bool:
        p = self.plan
        return (whole(evidence.order_id, 1) and evidence.order_id == p.order_id
                and whole(evidence.ticket_id, 1) and evidence.ticket_id == p.ticket_id
                and evidence.symbol == p.symbol)

    def observe_deal(self, evidence: Deal) -> str:
        """Book only once when the exact local offer, ticket, costs and protection join."""
        if (type(evidence) is not Deal or not self._owner(evidence) or not whole(evidence.deal_id, 1)
                or not whole(evidence.at_s, 1, MAX_SECOND) or not whole(evidence.steps, 1, MAX_STEPS)
                or not whole(evidence.price, 1_000, 1_000_000) or not whole(evidence.fee_cents)):
            return 'deal_not_matched'
        previous = next((d for d in self._deals if d.deal_id == evidence.deal_id), None)
        p = self.plan
        stop_verified = whole(evidence.verified_stop, p.stop, p.stop)
        if previous is not None:
            return 'deal_already_booked' if stop_verified and evidence == previous else 'deal_id_conflict'
        if self.offer is None or evidence.at_s != self.second:
            return 'no_matching_offer'
        if (evidence.steps > self.offer.max_steps or evidence.price != self.offer.price
                or evidence.fee_cents != FEE_PER_SIDE * evidence.steps):
            return 'deal_does_not_join_quote_or_fee'
        execution_facts = replace(evidence, verified_stop=None)
        if self._unverified is not None and execution_facts != self._unverified:
            return 'unverified_deal_conflict'
        if not stop_verified:
            self._unverified = execution_facts  # Can't declare this quantity withdrawn while evidence conflicts.
            return 'initial_protection_unconfirmed'
        self._unverified = None
        self._deals += (evidence,)
        self.offer = None  # Do not spend the same modeled liquidity twice.
        return 'deal_booked'

    def observe_terminal(self, evidence: Terminal) -> str:
        """A clock limit or cancel receipt never removes the working reserve by itself."""
        if type(evidence) is not Terminal or not self._owner(evidence):
            return 'terminal_not_matched'
        if self._unverified is not None:
            return 'unconfirmed_protection_hold'
        if evidence.complete is not True or not whole(evidence.at_s, 0, MAX_SECOND):
            return 'terminal_not_current_and_complete'
        if (type(evidence.deal_ids) is not tuple or len(evidence.deal_ids) > MAX_STEPS
                or any(not whole(d, 1) for d in evidence.deal_ids) or not whole(evidence.filled_steps, 0, MAX_STEPS)
                or not whole(evidence.withdrawn_steps, 1, MAX_STEPS)):
            return 'terminal_does_not_join_book'
        if self._terminal is not None:
            return 'terminal_replayed' if self._terminal == evidence else 'terminal_conflict'
        if evidence.at_s != self.second:
            return 'terminal_not_current_and_complete'
        s = self.state()
        expected = tuple(d.deal_id for d in self._deals)
        if (not s.working_steps or evidence.deal_ids != expected
                or evidence.filled_steps != s.known_filled_steps or evidence.withdrawn_steps != s.working_steps):
            return 'terminal_does_not_join_book'
        if not ((evidence.reason == 'withdrawn' and self._cancel_seen)
                or (evidence.reason == 'expired' and self.second >= self.plan.expires_s)):
            return 'terminal_reason_not_supported'
        self._terminal = evidence
        self.offer = None
        return 'terminal_verified'
