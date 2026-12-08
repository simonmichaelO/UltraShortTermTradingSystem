"""Recovery of one fictional partial close. This fixture consumes facts; it sends nothing."""

from dataclasses import asdict, dataclass, replace
from hashlib import sha256
import json
from pathlib import Path
import re

from EA.Tests.OfflineRecoveryLab.recovery_ledger import (
    InvalidCheckpoint, MAX_AGE_S, canonical_json, replace_scratch_file, unique_fields, whole,
)
from EA.Tests.OfflineWeekendEligibility.weekend_fixture import CANONICAL

FORMAT = 'tickframe-offline-partial-close-v1'
MAX_BYTES = 12_288
MAX_DEALS = 16


@dataclass(frozen=True, slots=True)
class Position:
    scope: str
    symbol: str
    position_id: int
    side: str
    volume_e6: int
    min_e6: int
    step_e6: int
    entry_points: int
    stop_points: int
    cents_per_point_per_step: int
    starting_cents: int
    entry_fee_cents: int
    modeled_loss_cents: int
    projected_margin_cents: int


@dataclass(frozen=True, slots=True)
class ClosePlan:
    close_id: int
    at_s: int
    volume_e6: int


@dataclass(frozen=True, slots=True)
class Deal:
    deal_id: int
    close_id: int
    position_id: int
    at_s: int
    volume_e6: int
    exit_points: int
    exit_fee_cents: int


@dataclass(frozen=True, slots=True)
class CloseProof:
    scope: str
    symbol: str
    position_id: int
    close_id: int
    revision: int
    at_s: int
    complete: bool
    terminal: bool
    working_e6: int
    withdrawn_e6: int
    remaining_e6: int
    stop_confirmed: bool
    stop_points: int | None
    deals: tuple[Deal, ...]  # Full cumulative history for this one fixture close, not a delta.


@dataclass(frozen=True, slots=True)
class BookedDeal:
    deal_id: int
    volume_e6: int
    gross_cents: int
    entry_fee_share_cents: int
    exit_fee_cents: int
    net_cents: int


@dataclass(frozen=True, slots=True)
class Accounting:
    closed_e6: int
    remaining_e6: int
    working_e6: int
    withdrawn_e6: int
    modeled_loss_cents: int
    projected_margin_cents: int
    realized_cents: int
    cash_cents: int  # Not equity; no floating mark is inferred here.
    unallocated_entry_fee_cents: int
    deals: tuple[BookedDeal, ...]


@dataclass(frozen=True, slots=True)
class Book:
    position: Position
    plan: ClosePlan
    revision: int
    as_of_s: int
    proof: CloseProof | None = None

    def accounting(self) -> Accounting:
        p = self.position
        direction = 1 if p.side == 'buy' else -1
        closed = allocated = realized = 0
        cash = p.starting_cents - p.entry_fee_cents  # Paid in full once when the position was opened.
        booked = []
        history = () if self.proof is None else self.proof.deals
        for deal in history:
            closed += deal.volume_e6
            cumulative_fee = p.entry_fee_cents * closed // p.volume_e6
            share = cumulative_fee - allocated  # Cumulative integer allocation; all cents telescope.
            allocated = cumulative_fee
            gross = direction * (deal.exit_points - p.entry_points) * (deal.volume_e6 // p.step_e6) * p.cents_per_point_per_step
            net = gross - deal.exit_fee_cents - share
            realized += net
            cash += gross - deal.exit_fee_cents  # Entry fee share is not another cash debit.
            booked.append(BookedDeal(deal.deal_id, deal.volume_e6, gross, share, deal.exit_fee_cents, net))
        remaining = p.volume_e6 - closed
        unallocated = p.entry_fee_cents - allocated
        if cash != p.starting_cents + realized - unallocated:
            raise RuntimeError('Fictional cash and realized P/L do not reconcile.')
        # Round the original model's remaining share outward in cents, not in volume.
        loss = (p.modeled_loss_cents * remaining + p.volume_e6 - 1) // p.volume_e6
        margin = (p.projected_margin_cents * remaining + p.volume_e6 - 1) // p.volume_e6
        return Accounting(
            closed_e6=closed, remaining_e6=remaining,
            working_e6=self.plan.volume_e6 if self.proof is None else self.proof.working_e6,
            withdrawn_e6=0 if self.proof is None else self.proof.withdrawn_e6,
            modeled_loss_cents=loss, projected_margin_cents=margin, realized_cents=realized,
            cash_cents=cash, unallocated_entry_fee_cents=unallocated, deals=tuple(booked),
        )


def on_grid(volume, minimum, step):
    return (whole(step, 1) and whole(minimum, step) and minimum % step == 0
            and whole(volume, minimum) and volume % step == 0)


def close_fits(held, close, minimum, step):
    return (on_grid(held, minimum, step) and on_grid(close, minimum, step) and close <= held
            and (close == held or on_grid(held - close, minimum, step)))


def _matches(book, proof):
    p = book.position
    return (type(proof) is CloseProof and proof.scope == p.scope and proof.symbol == p.symbol
            and whole(proof.position_id, 1) and proof.position_id == p.position_id
            and whole(proof.close_id, 1) and proof.close_id == book.plan.close_id)


def _valid_join(book, proof):
    p = book.position
    if (not _matches(book, proof) or not whole(proof.revision, 1) or not whole(proof.at_s, book.plan.at_s + 1)
            or proof.complete is not True or type(proof.terminal) is not bool
            or not all(whole(n) for n in (proof.working_e6, proof.withdrawn_e6, proof.remaining_e6))
            or any(n % p.step_e6 for n in (proof.working_e6, proof.withdrawn_e6, proof.remaining_e6))
            or (proof.terminal and proof.working_e6 != 0) or type(proof.stop_confirmed) is not bool
            or (proof.stop_confirmed and proof.stop_points is None)
            or (proof.stop_points is not None and not whole(proof.stop_points, 1))
            or (proof.remaining_e6 == 0 and proof.stop_points is not None)
            or type(proof.deals) is not tuple or len(proof.deals) > MAX_DEALS):
        return False
    closed = previous_id = 0
    previous_s = book.plan.at_s
    for row in proof.deals:
        # A deal fragment can be below the request minimum, but it must be an exact step.
        if (type(row) is not Deal or not whole(row.deal_id, previous_id + 1)
                or not whole(row.close_id, 1) or row.close_id != book.plan.close_id
                or not whole(row.position_id, 1) or row.position_id != p.position_id
                or not whole(row.at_s, previous_s, proof.at_s) or not whole(row.volume_e6, 1)
                or row.volume_e6 % p.step_e6 or not whole(row.exit_points, 1) or not whole(row.exit_fee_cents)):
            return False
        closed += row.volume_e6
        previous_id, previous_s = row.deal_id, row.at_s
    return (closed + proof.working_e6 + proof.withdrawn_e6 == book.plan.volume_e6
            and closed + proof.remaining_e6 == p.volume_e6)


def _can_follow(previous, proof):
    if previous is None:
        return True
    booked = len(previous.deals)
    return (previous.at_s <= proof.at_s
            and previous.deals == proof.deals[:booked]
            # A complete fixture snapshot already includes every deal through its second.
            and all(row.at_s > previous.at_s for row in proof.deals[booked:])
            and previous.withdrawn_e6 <= proof.withdrawn_e6
            and (not previous.terminal or (proof.terminal and previous.deals == proof.deals
                                           and previous.withdrawn_e6 == proof.withdrawn_e6)))


def validate(book):
    if type(book) is not Book or type(book.position) is not Position or type(book.plan) is not ClosePlan:
        raise InvalidCheckpoint('Wrong partial close format.')
    p, plan = book.position, book.plan
    if (type(p.scope) is not str or re.fullmatch(r'fixture-partial-[a-z0-9-]{1,24}', p.scope) is None
            or p.symbol not in CANONICAL or p.side not in ('buy', 'sell')
            or not all(whole(n, 1) for n in (p.position_id, p.entry_points, p.stop_points, p.cents_per_point_per_step,
                                            p.starting_cents, p.modeled_loss_cents, plan.close_id))
            or (p.entry_points <= p.stop_points if p.side == 'buy' else p.entry_points >= p.stop_points)
            or not whole(p.entry_fee_cents, maximum=p.starting_cents) or not whole(p.projected_margin_cents)
            or not whole(book.as_of_s) or not whole(plan.at_s, maximum=book.as_of_s) or not whole(book.revision)
            or not close_fits(p.volume_e6, plan.volume_e6, p.min_e6, p.step_e6)):
        raise InvalidCheckpoint('Invalid fictional position or close plan.')
    if book.proof is not None and (not _valid_join(book, book.proof) or book.proof.revision > book.revision
                                   or book.proof.at_s > book.as_of_s):
        raise InvalidCheckpoint('Unreconciled partial close snapshot.')


def save_checkpoint(path: Path, book: Book) -> str:
    validate(book)
    payload = canonical_json({'format': FORMAT, 'book': asdict(book)})
    if len(payload) > MAX_BYTES:
        raise InvalidCheckpoint('Partial close checkpoint too large.')
    replace_scratch_file(path, payload)
    return sha256(payload).hexdigest()


def load_checkpoint(path: Path, scope: str, expected: str | None) -> Book:
    if type(expected) is not str or re.fullmatch(r'[0-9a-f]{64}', expected) is None:
        raise InvalidCheckpoint('Missing independent fixture digest.')
    with path.open('rb') as handle:
        payload = handle.read(MAX_BYTES + 1)
    if len(payload) > MAX_BYTES or sha256(payload).hexdigest() != expected:
        raise InvalidCheckpoint('Unexpected fixture checkpoint.')
    try:
        envelope = json.loads(payload.decode('ascii'), object_pairs_hook=unique_fields)
        if type(envelope) is not dict or set(envelope) != {'format', 'book'} or envelope['format'] != FORMAT:
            raise InvalidCheckpoint('Wrong fixture version.')
        data = envelope['book']
        if type(data) is not dict or set(data) != {'position', 'plan', 'proof', 'revision', 'as_of_s'}:
            raise InvalidCheckpoint('Wrong book fields.')
        p, plan = Position(**data['position']), ClosePlan(**data['plan'])
        if p.scope != scope:
            raise InvalidCheckpoint('Different fixture scope.')
        proof = data['proof']
        if proof is not None:
            if type(proof) is not dict or type(proof.get('deals')) is not list or len(proof['deals']) > MAX_DEALS:
                raise InvalidCheckpoint('Invalid deal list.')
            proof['deals'] = tuple(Deal(**row) for row in proof['deals'])
            proof = CloseProof(**proof)
        book = Book(p, plan, data['revision'], data['as_of_s'], proof)
        validate(book)
        return book
    except (ValueError, TypeError, RecursionError) as exc:
        raise InvalidCheckpoint('Invalid partial close checkpoint.') from exc


class PartialCloseSession:
    """One scratch writer. No submit, cancel, retry, stop amendment, or arming method."""

    def __init__(self, path: Path, scope: str, expected: str | None, at_s: int):
        self.path = path
        self.digest = expected
        self.opened_s = self.now_s = at_s
        self.book: Book | None = None
        self.fault: str | None = None
        self._confirmed_s: int | None = None
        try:
            book = load_checkpoint(path, scope, expected)
            if not whole(at_s, book.as_of_s):
                raise InvalidCheckpoint('Not a current fixture time.')
            self.book = book
        except (InvalidCheckpoint, OSError):
            self.fault = 'checkpoint_unavailable'

    def advance(self, at_s):
        if self.fault:
            return False
        if not whole(at_s, self.now_s):
            self.fault = 'fixture_clock_unverified'
            self._confirmed_s = None
            return False
        self.now_s = at_s
        return True

    @property
    def close_veto(self):
        """Readout of this close check only. None conveys no entry permission."""
        if self.fault or self.book is None:
            return 'restore_blocked'
        proof = self.book.proof
        if self._confirmed_s is None or self.now_s - self._confirmed_s > MAX_AGE_S or proof is None:
            return 'fresh_close_proof_required'
        if not proof.terminal:
            return 'close_in_flight'
        p = self.book.position
        if proof.remaining_e6:
            if not on_grid(proof.remaining_e6, p.min_e6, p.step_e6):
                return 'residual_grid_review'
            if not proof.stop_confirmed or proof.stop_points != p.stop_points:
                return 'residual_protection_unconfirmed'
        return None

    def reconcile(self, proof: CloseProof):
        """Join supplied fresh history/position facts; never infer a fill from an acknowledgement."""
        self._confirmed_s = None
        if self.fault or self.book is None:
            return 'restore_blocked'
        if not _matches(self.book, proof) or not whole(proof.revision, 1):
            return 'foreign_or_invalid_proof'
        if proof.revision <= self.book.revision:
            return 'stale_revision'
        accepted = self.book.proof
        if (not whole(proof.at_s, self.opened_s + 1, self.now_s)
                or self.now_s - proof.at_s > MAX_AGE_S or (accepted is not None and proof.at_s < accepted.at_s)):
            code = 'stale_or_future_proof'
        elif proof.complete is not True:
            code = 'receipt_not_accounting'
        elif not _valid_join(self.book, proof):
            code = 'inconsistent_close_proof'
        elif not _can_follow(accepted, proof):
            code = 'contradictory_close_history'
        else:
            accepted = proof
            code = 'close_reconciled' if proof.terminal else 'partial_evidence_booked'
        # Record the high-water revision even if new evidence was ambiguous; never resurrect an older proof.
        candidate = replace(self.book, proof=accepted, revision=proof.revision, as_of_s=self.now_s)
        try:
            digest = save_checkpoint(self.path, candidate)
        except (InvalidCheckpoint, OSError):
            self.fault = 'checkpoint_write_failed'
            return self.fault
        self.book, self.digest = candidate, digest
        if code in ('close_reconciled', 'partial_evidence_booked'):
            self._confirmed_s = proof.at_s
        return code
