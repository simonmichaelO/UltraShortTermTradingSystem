"""Reduce one fictional order's observations. No transport, order calls or retries."""

from dataclasses import dataclass, replace
import re

from EA.Tests.OfflineExecutionLab.lifecycle import (
    Deal, FEE_PER_SIDE, Lifecycle, MARGIN_PER_STEP, MAX_SECOND, MAX_STEPS, Offer, Plan, Quote, Risk, _loss_unit,
)
from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, MAX_AGE_S, whole

MAX_CLOCK = 240
MAX_RECORDS = 192


@dataclass(frozen=True, slots=True)
class Key:
    scope: str
    order_id: int
    ticket_id: int
    symbol: str


@dataclass(frozen=True, slots=True)
class Seed:
    scope: str
    plan: Plan
    starting_quote: Quote
    risk: Risk = Risk()

    @property
    def key(self) -> Key:
        return Key(self.scope, self.plan.order_id, self.plan.ticket_id, self.plan.symbol)


@dataclass(frozen=True, slots=True)
class Cue:
    name: str  # Describes an observation, not a request to a terminal.


@dataclass(frozen=True, slots=True)
class Leg:
    scope: str
    deal: Deal  # at_s is the reported execution second, not when this record reached us.


@dataclass(frozen=True, slots=True)
class Notice:
    key: Key
    revision: int
    cutoff_s: int  # Exclusive last possible execution boundary, as claimed by the notice.
    reason: str
    deal_ids: tuple[int, ...]
    filled_steps: int
    withdrawn_steps: int


@dataclass(frozen=True, slots=True)
class History:
    key: Key
    revision: int
    notice_revision: int
    captured_s: int  # Independent snapshot time; an arrival/resume must not refresh it.
    covered_through_s: int
    complete: bool
    working_steps: int
    position_steps: int
    position_stop: int | None
    deals: tuple[Deal, ...]


@dataclass(frozen=True, slots=True)
class Event:
    arrived_s: int
    data: Cue | Quote | Leg | Notice | History


@dataclass(frozen=True, slots=True)
class RecordedLeg:
    deal: Deal
    first_seen_s: int
    confirmed_s: int | None


@dataclass(frozen=True, slots=True)
class View:
    at_s: int
    opened_s: int
    phase: str
    requested_steps: int
    confirmed_steps: int
    unproved_steps: int
    reserved_steps: int
    withdrawn_steps: int
    reserved_loss_cents: int
    held_loss_cents: int
    projected_margin_cents: int
    fees_paid_cents: int
    cash_cents: int
    verified_stop: int | None
    cancel_receipt_s: int | None
    notice_revision: int | None
    history_revision: int
    fresh_history: bool
    hold: str | None


def _deal_shape(d) -> bool:
    # A stop must be verified separately; an absent or wrong stop does not erase priced facts.
    return (type(d) is Deal and whole(d.order_id, 1) and whole(d.ticket_id, 1)
            and type(d.symbol) is str and whole(d.deal_id, 1) and whole(d.at_s, 1, MAX_SECOND)
            and whole(d.steps, 1, MAX_STEPS) and whole(d.price, 1_000, 1_000_000) and whole(d.fee_cents))


class Ledger:
    """Keep execution time and arrival time separate. Reconstruct from ordered local observations."""

    def __init__(self, seed: Seed):
        if type(seed) is not Seed or type(seed.scope) is not str or re.fullmatch(r'fixture-[a-z0-9-]{1,32}', seed.scope) is None:
            raise InvalidCheckpoint('Invalid fixture scope.')
        self.seed = seed
        self._pricing = Lifecycle(seed.plan, seed.starting_quote, seed.risk)
        self.now_s = self.opened_s = 0
        self.cancel_request_s = self.cancel_receipt_s = None
        self.notice: Notice | None = None
        self._sealed: Notice | None = None
        self._offers: dict[int, Offer] = {}
        self._legs: dict[int, RecordedLeg] = {}
        self._history_revision = 0
        self._proof_s: int | None = None
        self.hold: str | None = None

    @property
    def offers(self) -> tuple[Offer, ...]:
        return tuple(self._offers.values())

    @property
    def legs(self) -> tuple[RecordedLeg, ...]:
        return tuple(self._legs[k] for k in sorted(self._legs))

    def _key_matches(self, key) -> bool:
        return (type(key) is Key and whole(key.order_id, 1) and whole(key.ticket_id, 1)
                and type(key.scope) is str and type(key.symbol) is str and key == self.seed.key)

    def view(self, *, storage_fault=False) -> View:
        p = self.seed.plan
        known = tuple(row.deal for row in self.legs if row.confirmed_s is not None)
        confirmed = sum(d.steps for d in known)
        unproved = sum(row.deal.steps for row in self.legs if row.confirmed_s is None)
        hold = 'checkpoint_unavailable' if storage_fault else self.hold
        withdrawn = self._sealed.withdrawn_steps if self._sealed is not None and hold is None else 0
        reserved = p.steps - confirmed - withdrawn
        if not 0 <= unproved <= reserved:
            raise InvalidCheckpoint('Fixture quantity conservation failed.')
        phase = ('review_hold' if hold else 'terminal_verified' if self._sealed is not None else
                 'stop_unproved' if unproved else 'terminal_claim_unverified' if self.notice is not None else
                 'position_confirmed' if not reserved else 'expiry_unverified' if self.now_s >= p.expires_s else
                 'cancel_unverified' if self.cancel_request_s is not None else 'reserved')
        fees = sum(d.fee_cents for d in known)
        fresh = (hold is None and self._proof_s is not None
                 and self.opened_s < self._proof_s <= self.now_s <= self._proof_s + MAX_AGE_S)
        return View(self.now_s, self.opened_s, phase, p.steps, confirmed, unproved, reserved, withdrawn,
                    reserved * _loss_unit(p, p.bound), sum(d.steps * _loss_unit(p, d.price) for d in known),
                    (reserved + confirmed) * MARGIN_PER_STEP, fees, self.seed.risk.starting_cash_cents - fees,
                    p.stop if confirmed else None, self.cancel_receipt_s,
                    self.notice.revision if self.notice else None, self._history_revision, fresh, hold)

    def observe(self, event: Event) -> str:
        if type(event) is not Event or not whole(event.arrived_s, self.now_s, MAX_CLOCK):
            raise InvalidCheckpoint('Fixture observation time went backwards or out of range.')
        at, data = event.arrived_s, event.data
        if type(data) is Quote:
            if at <= self.now_s or not whole(at, 1, MAX_SECOND) or not whole(data.second, at, at):
                raise InvalidCheckpoint('Quotes must be observed in their own second, before other events in that second.')
            self.now_s = at
            if self.hold is not None or self._sealed is not None:
                return 'pricing_blocked'
            result = self._pricing.observe_second(at, data)
            if self._pricing.offer is not None:
                self._offers[at] = self._pricing.offer
                return 'pricing_evidence_saved_only'
            return result
        self.now_s = at
        if type(data) is Cue:
            if data.name == 'restart':
                self.opened_s, self._proof_s = at, None
                return 'reopened_without_fresh_history'
            if data.name == 'clock':
                return 'clock_only'
            if data.name == 'entry_receipt':
                return 'entry_receipt_only'
            if data.name == 'cancel_request':
                if self.cancel_request_s is None:
                    self.cancel_request_s = at
                return 'cancel_request_recorded'
            if data.name == 'cancel_receipt':
                if self.cancel_request_s is None:
                    return 'receipt_not_matched'
                if self.cancel_receipt_s is None:
                    self.cancel_receipt_s = at
                return 'cancel_receipt_only'
        if type(data) is Leg:
            return self._observe_leg(data)
        if type(data) is Notice:
            return self._observe_notice(data)
        if type(data) is History:
            return self._observe_history(data)
        raise InvalidCheckpoint('Unknown fixture observation.')

    def _dispute(self, reason: str) -> str:
        self.hold = self.hold or reason
        self._proof_s = None
        return reason

    def _owns_deal(self, d) -> bool:
        p = self.seed.plan
        return _deal_shape(d) and (d.order_id, d.ticket_id, d.symbol) == (p.order_id, p.ticket_id, p.symbol)

    def _observe_leg(self, evidence: Leg) -> str:
        p, d = self.seed.plan, evidence.deal
        if type(evidence.scope) is not str or evidence.scope != self.seed.scope or not self._owns_deal(d):
            return 'leg_not_matched'
        old = self._legs.get(d.deal_id)
        facts = replace(d, verified_stop=None)
        verified = whole(d.verified_stop, p.stop, p.stop)
        if old is not None:
            if facts != replace(old.deal, verified_stop=None):
                return self._dispute('deal_id_disputed')
            if old.confirmed_s is not None:
                if verified or d.verified_stop is None:
                    return 'deal_already_booked'
                return self._dispute('confirmed_stop_disputed')
        if self.hold is not None:
            return 'review_hold'
        if self._sealed is not None:
            return self._dispute('new_deal_after_verified_withdrawal')
        q = self._offers.get(d.at_s)
        if q is None or d.at_s > self.now_s:
            return self._dispute('execution_without_saved_quote')
        if d.price != q.price or d.steps > q.max_steps or d.fee_cents != d.steps * FEE_PER_SIDE:
            return self._dispute('execution_outside_saved_terms')
        if (any(row.deal.at_s == d.at_s and row.deal.deal_id != d.deal_id for row in self.legs)
                or sum(row.deal.steps for row in self.legs if row.deal.deal_id != d.deal_id) + d.steps > p.steps):
            return self._dispute('quantity_or_liquidity_conflict')
        first_seen = old.first_seen_s if old else self.now_s
        if not verified:
            self._legs[d.deal_id] = RecordedLeg(facts, first_seen, None)
            return 'priced_leg_needs_original_stop'
        self._legs[d.deal_id] = RecordedLeg(d, first_seen, self.now_s)
        return 'deal_booked_once'

    def _observe_notice(self, record: Notice) -> str:
        p = self.seed.plan
        if not self._key_matches(record.key) or not whole(record.revision, 1):
            return 'notice_not_matched'
        if self.notice is not None and record.revision <= self.notice.revision:
            return 'notice_revision_seen'
        if (not whole(record.cutoff_s, 1, min(self.now_s, p.expires_s)) or type(record.deal_ids) is not tuple
                or not whole(record.filled_steps, 0, p.steps) or not whole(record.withdrawn_steps, 0, p.steps)
                or record.filled_steps + record.withdrawn_steps != p.steps
                or len(record.deal_ids) > record.filled_steps or bool(record.deal_ids) != bool(record.filled_steps)
                or any(not whole(i, 1) for i in record.deal_ids)
                or tuple(sorted(set(record.deal_ids))) != record.deal_ids):
            return 'notice_does_not_balance'
        if not ((record.reason == 'expired' and record.cutoff_s == p.expires_s)
                or (record.reason == 'withdrawn' and self.cancel_request_s is not None
                    and self.cancel_request_s < record.cutoff_s)):
            return 'notice_cutoff_not_supported'
        if self._sealed is not None and replace(record, revision=self._sealed.revision) != self._sealed:
            return self._dispute('terminal_notice_disputed')
        self.notice, self._proof_s = record, None
        return 'terminal_claim_only'

    def _observe_history(self, record: History) -> str:
        p = self.seed.plan
        if not self._key_matches(record.key) or not whole(record.revision, 1):
            return 'history_not_matched'
        if record.revision <= self._history_revision:
            return 'history_revision_seen'
        self._history_revision = record.revision  # Known sequence numbers cannot be relabelled as fresh later.
        if (not whole(record.captured_s, self.now_s, self.now_s) or record.captured_s <= self.opened_s
                or not whole(record.covered_through_s, 0, record.captured_s)):
            return 'history_not_current_after_open'
        self._proof_s = None
        if self.hold is not None:
            return 'review_hold'
        if self.notice is None or not whole(record.notice_revision, self.notice.revision, self.notice.revision):
            return 'current_terminal_notice_needed'
        n = self.notice
        if record.complete is not True or record.covered_through_s < n.cutoff_s:
            return 'history_incomplete_through_cutoff'
        # A complete read can surface a previously unknown execution, but cannot book it.
        # Preserve any identifiable priced facts even if a later snapshot tries to omit them.
        history_rows = type(record.deals) is tuple and len(record.deals) <= MAX_STEPS
        if history_rows:
            for d in record.deals:
                if not self._owns_deal(d):
                    continue
                self._observe_leg(Leg(self.seed.scope, replace(d, verified_stop=None)))
                if self.hold is not None:
                    return self.hold
        if whole(record.position_steps, 1) and record.position_steps > sum(row.deal.steps for row in self.legs):
            # An unexplained positive position is not evidence of a price or permission to release.
            reason = 'verified_history_disputed' if self._sealed is not None else 'unjoined_position_reported'
            return self._dispute(reason)
        if any(row.confirmed_s is None for row in self.legs):
            return 'unproved_leg_holds_reserve'
        known = tuple(row.deal for row in self.legs)
        filled = sum(d.steps for d in known)
        stop_matches = whole(record.position_stop, p.stop, p.stop) if filled else record.position_stop is None
        joined = (n.deal_ids == tuple(d.deal_id for d in known) and n.filled_steps == filled
                  and all(d.at_s < n.cutoff_s for d in known)
                  and whole(record.working_steps, 0, 0) and whole(record.position_steps, filled, filled)
                  and stop_matches and history_rows and len(record.deals) == len(known)
                  and all(self._owns_deal(d) and whole(d.verified_stop, p.stop, p.stop) for d in record.deals)
                  and tuple(sorted(record.deals, key=lambda d: d.deal_id)) == known)
        if not joined:
            return self._dispute('verified_history_disputed') if self._sealed is not None else 'history_does_not_join_book'
        first = self._sealed is None
        self._sealed, self._proof_s = n, record.captured_s
        return 'terminal_verified' if first else 'verified_history_refreshed'
