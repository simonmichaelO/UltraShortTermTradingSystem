"""Read-only handoff from one protected mock entry to one observed close on the paired book."""

from copy import deepcopy
from dataclasses import asdict, dataclass, replace
from hashlib import sha256

from EA.Tests.OfflineEntryHistory.model import Cue, History, Key
from EA.Tests.OfflineExecutionLab.lifecycle import FEE_PER_SIDE, MARGIN_PER_STEP, Quote, STEP_E6
from EA.Tests.OfflinePairedOrders.book import Mark, Observation, OnOrder, PairBook, PairSeed, _key
from EA.Tests.OfflinePartialClose.close_ledger import (
    Book, ClosePlan, CloseProof, Position, _can_follow, _matches, _valid_join, on_grid, validate,
)
from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, MAX_AGE_S, canonical_json, whole
from EA.Tests.OfflineWorkbench.portfolio_case import RiskRow, review_risk

MIN_E6 = 2 * STEP_E6  # Fictional request minimum. Confirmed fragments may be one step.


@dataclass(frozen=True, slots=True)
class CloseObserved:
    key: Key
    entry_deal_id: int
    close_id: int
    volume_e6: int


@dataclass(frozen=True, slots=True)
class TicketFacts:
    key: Key
    filled_e6: int  # Cumulative entry fills, NEVER rewritten by a close.
    reserved_e6: int
    entry_withdrawn_e6: int
    entry_deals: tuple[int, ...]
    open_e6: int
    closed_e6: int
    stop_points: int | None


@dataclass(frozen=True, slots=True)
class CloseFacts:
    close_id: int
    planned_e6: int
    working_e6: int
    withdrawn_e6: int
    exit_deals: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class WholeRead:
    scope: str
    revision: int
    captured_s: int
    complete: bool
    tickets: tuple[TicketFacts, ...]
    close: CloseFacts | None
    carry: tuple[RiskRow, ...]


@dataclass(frozen=True, slots=True)
class Event:
    at_s: int
    data: Cue | Quote | OnOrder | Mark | CloseObserved | CloseProof | WholeRead


def close_scope(key: Key) -> str:
    # Keep the inherited close format while binding it to the complete original entry identity.
    return 'fixture-partial-' + sha256(canonical_json(asdict(key))).hexdigest()[:20]


class ContinuityBook:
    """One terminal handoff, one cumulative close, and a separate account/equity readout."""

    def __init__(self, seed: PairSeed):
        self.seed = seed
        self._pair = PairBook(seed)
        self._managed = seed.orders[0].key
        self._close: Book | None = None
        self._identity_hold = False
        self._close_s: int | None = None
        self._whole_s: int | None = None
        self._whole_revision = 0

    def _entry_ids(self, pair):
        return {leg.deal.deal_id for entry, _ in pair._views() for leg in entry.legs}

    def _exit_ids(self):
        return {d.deal_id for d in self._close.proof.deals} if self._close and self._close.proof else set()

    def _fresh(self, at):
        return at is not None and self._pair.opened_s < at <= self._pair.now_s <= at + MAX_AGE_S

    def _close_veto(self):
        if self._close is None:
            return 'close_not_linked'
        proof = self._close.proof
        if not self._fresh(self._close_s) or proof is None:
            return 'current_close_proof_needed'
        if not proof.terminal:
            return 'close_in_flight'
        p = self._close.position
        # Account joined quantities even when the estimate is not backed by verified protection.
        if proof.remaining_e6 and not on_grid(proof.remaining_e6, p.min_e6, p.step_e6):
            return 'residual_grid_review'
        if proof.remaining_e6 and (not proof.stop_confirmed or proof.stop_points != p.stop_points):
            return 'residual_protection_unconfirmed'
        return None

    def _positions(self, fault=False):
        rows = []
        for entry, q in self._pair._views(storage_fault=fault):
            close = self._close if entry.seed.key == self._managed else None
            filled = q.confirmed_steps * STEP_E6
            risk, margin = q.held_loss_cents, q.confirmed_steps * MARGIN_PER_STEP
            held, closed, stop = filled, 0, q.verified_stop
            if close is not None:
                a, p, proof = close.accounting(), close.position, close.proof
                if p.volume_e6 != filled:
                    raise InvalidCheckpoint('Close origin no longer conserves the booked entry.')
                held, closed = a.remaining_e6, a.closed_e6
                risk, margin = a.modeled_loss_cents, a.projected_margin_cents
                if proof is not None and (not proof.stop_confirmed or proof.stop_points != p.stop_points):
                    stop = None
            f = TicketFacts(entry.seed.key, filled, q.reserved_steps * STEP_E6, q.withdrawn_steps * STEP_E6,
                            tuple(r.deal.deal_id for r in entry.legs if r.confirmed_s is not None),
                            held, closed, stop)
            if f.open_e6 + f.closed_e6 != f.filled_e6 or f.filled_e6 + f.reserved_e6 + f.entry_withdrawn_e6 != q.requested_steps * STEP_E6:
                raise InvalidCheckpoint('Entry and position quantities do not conserve.')
            rows.append((f, q, entry.seed.plan.side, risk, margin))
        return rows

    def _close_facts(self):
        if self._close is None:
            return None
        a = self._close.accounting()
        if a.closed_e6 + a.working_e6 + a.withdrawn_e6 != self._close.plan.volume_e6:
            raise InvalidCheckpoint('Close quantities do not conserve.')
        return CloseFacts(self._close.plan.close_id, self._close.plan.volume_e6, a.working_e6, a.withdrawn_e6,
                          tuple(d.deal_id for d in a.deals))

    def _entries_current(self):
        return all(q.phase == 'terminal_verified' and (q.fresh_history or (self._close and entry.seed.key == self._managed))
                   for entry, q in self._pair._views())

    def review(self, candidate, *, fault=False):
        base = self._pair.review(candidate, storage_fault=fault)
        risk_rows = list(self.seed.carry)
        tickets = []
        for f, q, side, risk, margin in self._positions(fault):
            reserved_margin = q.reserved_steps * MARGIN_PER_STEP
            if f.open_e6 or f.reserved_e6:
                risk_rows.append(RiskRow('reservation' if f.reserved_e6 else 'position',
                                         f.key.order_id if f.reserved_e6 else f.key.ticket_id, f.key.symbol,
                                         'unresolved' if f.reserved_e6 else side, f.open_e6 + f.reserved_e6,
                                         risk + q.reserved_loss_cents, margin + reserved_margin))
            tickets.append(dict(**asdict(f), side=side, open_loss_cents=risk, open_margin_cents=margin,
                                reserved_loss_cents=q.reserved_loss_cents, reserved_margin_cents=reserved_margin,
                                hold=q.hold))
        close_facts = self._close_facts()
        close = self._close.accounting() if self._close else None
        gross = sum(d.gross_cents for d in close.deals) if close else 0
        exit_fees = sum(d.exit_fee_cents for d in close.deals) if close else 0
        attributed = sum(d.entry_fee_share_cents for d in close.deals) if close else 0
        realized = close.realized_cents if close else 0
        unallocated = base['fees_cents'] - attributed
        cash = base['cash_cents'] + gross - exit_fees
        if unallocated < 0 or cash != self.seed.starting_cash_cents + realized - unallocated:
            raise InvalidCheckpoint('Entry and close fees do not conserve.')
        report = review_risk(tuple(risk_rows), candidate, base['equity_cents'], 'EURUSD')
        close_veto = self._close_veto()
        if fault and self._close is not None:
            close_veto = 'current_close_proof_needed'
        whole_fresh = not fault and self._fresh(self._whole_s)
        gates = [g for g in base['gates'] if g not in ('order_history_not_fresh', 'complete_account_read_needed')]
        if self._identity_hold:
            gates.append('entry_close_id_conflict')
        if fault or not self._entries_current():
            gates.append('entry_outcomes_not_current')
        if close_veto is not None:
            gates.append(close_veto)
        if not whole_fresh:
            gates.append('current_residual_book_needed')
        return dict(at_s=base['at_s'], tickets=tickets, close=asdict(close_facts) if close_facts else None,
                    exit_deals=[asdict(d) for d in close.deals] if close else [], close_veto=close_veto,
                    entry_fee_cents=base['fees_cents'], exit_fee_cents=exit_fees, realized_cents=realized,
                    unallocated_entry_fee_cents=unallocated, cash_cents=cash, equity_cents=base['equity_cents'],
                    equity_fresh=base['equity_fresh'], whole_fresh=whole_fresh, slots=len(risk_rows),
                    report=report, gates=gates, status='blocked' if gates or report['vetoes'] else 'fits_offline_review')

    def observe(self, event: Event) -> str:
        if type(event) is not Event:
            raise InvalidCheckpoint('Not a continuity observation.')
        at, d = event.at_s, event.data
        if type(d) in (Cue, Quote, Mark):
            code = self._pair.observe(Observation(at, d))
            if code == 'pair_reopened_without_fresh_proof':
                self._close_s = self._whole_s = None
                return 'continuity_reopened_without_fresh_proof'
            return code
        self._pair.observe(Observation(at, Cue('clock')))
        if type(d) is OnOrder:
            return self._order(at, d)
        if type(d) is CloseObserved:
            return self._attach(at, d)
        if type(d) is CloseProof:
            return self._on_close(at, d)
        if type(d) is WholeRead:
            return self._whole(at, d)
        raise InvalidCheckpoint('Unknown continuity observation.')

    def _order(self, at, d):
        if self._identity_hold:
            return 'entry_close_identity_held'
        if (self._close and type(d.data) is History and _key(d.key) and d.key == self._managed
                and _key(d.data.key) and d.data.key == d.key):
            # The entry-only model's current position join is no longer meaningful after handoff.
            self._whole_s = None
            return 'use_residual_account_read'
        before = self._pair._views()
        trial = deepcopy(self._pair)
        code = trial.observe(Observation(at, d))
        if self._entry_ids(trial) & self._exit_ids():
            self._identity_hold, self._whole_s = True, None
            return 'entry_close_id_conflict'
        if trial.identity_hold or tuple(q for _, q in before) != tuple(q for _, q in trial._views()):
            self._whole_s = None
        self._pair = trial
        return code

    def _attach(self, at, d: CloseObserved):
        if not _key(d.key) or d.key != self._managed or not whole(d.entry_deal_id, 1) or not whole(d.close_id, 1):
            return 'close_origin_not_matched'
        if self._close is not None:
            return 'close_already_linked'
        entry, q = self._pair._views()[0]
        if q.phase != 'terminal_verified' or not q.fresh_history or self._identity_hold:
            return 'current_protected_entry_needed'
        legs = tuple(r.deal for r in entry.legs if r.confirmed_s is not None)
        if len(legs) != 1 or legs[0].deal_id != d.entry_deal_id or q.verified_stop is None:
            return 'close_origin_not_matched'
        leg = legs[0]
        p = Position(close_scope(d.key), d.key.symbol, d.key.ticket_id, entry.seed.plan.side,
                     q.confirmed_steps * STEP_E6, MIN_E6, STEP_E6, leg.price, q.verified_stop, 1,
                     self.seed.starting_cash_cents, q.fees_paid_cents, q.held_loss_cents, q.projected_margin_cents)
        close = Book(p, ClosePlan(d.close_id, at, d.volume_e6), 0, at)
        try:
            validate(close)
        except InvalidCheckpoint:
            return 'close_plan_outside_fixture_grid'
        self._close, self._whole_s = close, None
        return 'observed_close_linked'

    def _on_close(self, at, proof: CloseProof):
        close = self._close
        if (close is None or type(proof.scope) is not str or type(proof.symbol) is not str
                or not _matches(close, proof) or not whole(proof.revision, 1)):
            return 'close_proof_not_matched'
        if self._identity_hold or self._pair.identity_hold:
            return 'entry_close_identity_held'
        if proof.revision <= close.revision:
            return 'close_revision_seen'
        self._close_s = self._whole_s = None
        accepted = close.proof
        if not whole(proof.at_s, self._pair.opened_s + 1, at) or at - proof.at_s > MAX_AGE_S:
            code = 'close_proof_not_current'
        elif proof.complete is not True:
            code = 'close_receipt_only'
        elif not _valid_join(close, proof) or any(not whole(d.exit_points, 1_000, 1_000_000)
                or d.exit_fee_cents != d.volume_e6 // STEP_E6 * FEE_PER_SIDE for d in proof.deals):
            code = 'close_proof_does_not_balance'
        elif {d.deal_id for d in proof.deals} & self._entry_ids(self._pair):
            self._identity_hold = True
            code = 'entry_close_id_conflict'
        elif not _can_follow(accepted, proof):
            code = 'close_history_disputed'
        else:
            accepted = proof
            self._close_s = proof.at_s
            code = 'close_outcome_joined' if proof.terminal else 'partial_close_joined'
        self._close = replace(close, revision=proof.revision, as_of_s=at, proof=accepted)
        return code

    def _whole(self, at, read: WholeRead):
        if type(read.scope) is not str or read.scope != self.seed.scope or not whole(read.revision, 1):
            return 'residual_book_not_matched'
        if read.revision <= self._whole_revision:
            return 'residual_book_revision_seen'
        self._whole_revision, self._whole_s = read.revision, None
        if read.complete is not True or not whole(read.captured_s, at, at) or at <= self._pair.opened_s:
            return 'residual_book_not_current_complete'
        expected = WholeRead(self.seed.scope, read.revision, at, True, tuple(f for f, *_ in self._positions()),
                             self._close_facts(), self.seed.carry)
        if canonical_json(asdict(read)) != canonical_json(asdict(expected)):
            return 'residual_book_does_not_join'
        if (self._identity_hold or self._pair.identity_hold or not self._entries_current() or self._close_veto() is not None):
            return 'residual_book_waits_for_proof'
        self._whole_s = at
        return 'residual_book_joined'
