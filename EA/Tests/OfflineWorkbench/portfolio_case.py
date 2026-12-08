"""Read-only cross-symbol exposure review over two independent fictional checkpoints."""

from dataclasses import asdict, dataclass, replace
from pathlib import Path
from tempfile import TemporaryDirectory

from EA.Tests.OfflineEntryControl.entry_control_fixture import AccountMark, EntryControl, SCOPE as DAY_SCOPE
from EA.Tests.OfflinePartialClose.close_cases import FIRST, POSITION, SECOND, SEED, proof_for
from EA.Tests.OfflinePartialClose.close_ledger import PartialCloseSession, save_checkpoint
from EA.Tests.OfflineRecoveryLab.recovery_ledger import (
    BookProof, Exposure, IntentProof, Ledger, RecoverySession, Reservation, whole, write_checkpoint,
)
from EA.Tests.OfflineWeekendEligibility.weekend_fixture import CANONICAL

CAPS = {'single': 10, 'loss': 40, 'margin': 70}
MAX_SLOTS = 5  # Occupancy limit for this fixture, not a proposed live rule.
SCOPE = 'fixture-workbench-usd'


@dataclass(frozen=True, slots=True)
class RiskRow:
    kind: str
    key: int
    symbol: str
    side: str
    volume_e6: int
    loss_cents: int
    margin_cents: int


@dataclass(frozen=True, slots=True)
class Candidate:
    symbol: str
    volume_e6: int
    loss_cents: int
    margin_cents: int


CANDIDATE = Candidate('EURUSD', 20_000, 1_000, 2_000)


def review_risk(rows: tuple[RiskRow, ...], candidate: Candidate, equity: int, selected: str):
    """Exact integer projection, never an entry decision or a broker margin calculator."""
    if (type(rows) is not tuple or len(rows) > 9 or type(candidate) is not Candidate
            or candidate.symbol not in CANONICAL or selected not in CANONICAL or not whole(equity, 1)
            or not whole(candidate.volume_e6, 1) or not whole(candidate.loss_cents, 1)
            or not whole(candidate.margin_cents)):
        raise ValueError('Unusable fictional account or candidate.')
    keys = set()
    for row in rows:
        if (type(row) is not RiskRow or row.kind not in ('position', 'reservation')
                or not whole(row.key, 1) or (row.kind, row.key) in keys or row.symbol not in CANONICAL
                or row.side not in (('buy', 'sell') if row.kind == 'position' else ('unresolved',))
                or not whole(row.volume_e6, 1) or not whole(row.loss_cents) or not whole(row.margin_cents)):
            raise ValueError('Missing or duplicated exposure facts.')
        keys.add((row.kind, row.key))
    # An opposite ticket still contributes its full modeled exposure. Reserve each outstanding intent once.
    loss = sum(r.loss_cents for r in rows)
    margin = sum(r.margin_cents for r in rows)
    projected = {'single': candidate.loss_cents, 'loss': loss + candidate.loss_cents,
                 'margin': margin + candidate.margin_cents}
    vetoes = []
    if candidate.symbol != selected:
        vetoes.append('symbol_not_selected')
    if len(rows) + 1 > MAX_SLOTS:
        vetoes.append('slots_occupied')
    for code, limit_pct in CAPS.items():
        if projected[code] * 100 > equity * limit_pct:
            vetoes.append(f'{code}_cap')
    return {'loss': loss, 'margin': margin, 'projected': projected,
            'caps': {key: equity * limit // 100 for key, limit in CAPS.items()}, 'vetoes': vetoes}


def _expect(actual, expected):
    if actual != expected:
        raise RuntimeError(f'Fictional walkthrough: expected {expected!r}, got {actual!r}.')


def portfolio_frames():
    """Simulate only supplied proofs, with a separate account-day mark, never from paper P/L."""
    frames = []
    # Two opposite EURUSD tickets plus one BTCUSD exposure; XAUUSD is an unresolved intent.
    other = (Exposure(41, 402, 'EURUSD', 20_000, 700, 1700, True),
             Exposure(42, 403, 'BTCUSD', 10_000, 1000, 900, True))
    sides = {402: 'sell', 403: 'buy'}
    pending = Reservation(43, 'XAUUSD', 20_000, 700, 1000)
    seed = replace(SEED, position=replace(POSITION, starting_cents=10_000,
                                         modeled_loss_cents=900, projected_margin_cents=2100))
    start = seed.as_of_s
    day = EntryControl()
    _expect(day.observe(AccountMark(DAY_SCOPE, 0, 10_000, True, True, True)), True)

    def advance(at):
        _expect(entry.advance(at), True)
        _expect(close.advance(at), True)

    def mark(equity):
        _expect(entry.observe_day(AccountMark(SCOPE, entry.now_s, equity, True, True)), 'day_verified')

    def capture(key, title, description):
        known, book = entry.ledger, close.book
        if known is None or book is None or entry.day is None or entry.fault or close.fault:
            raise RuntimeError('Fixture exposure missing; not a zero book.')
        a = book.accounting()
        rows = tuple(RiskRow('position', o.position_id, o.instrument, sides[o.position_id],
                             o.volume_e6, o.loss_cents, o.margin_cents) for o in known.exposures)
        if a.remaining_e6:
            rows = (RiskRow('position', book.position.position_id, book.position.symbol, book.position.side,
                            a.remaining_e6, a.modeled_loss_cents, a.projected_margin_cents), *rows)
        rows += tuple(RiskRow('reservation', r.intent_id, r.instrument, 'unresolved',
                              r.volume_e6, r.loss_cents, r.margin_cents) for r in known.reservations)
        equity = entry.day.last_equity_cents
        report = review_risk(rows, CANDIDATE, equity, 'EURUSD')
        gates = [code for code in (entry.daily_veto(), close.close_veto) if code is not None]
        if known.reservations:
            gates.append('unresolved_entry')
        elif entry.candidate_veto(44):
            gates.append('fresh_book_or_arm_required')
        frames.append(dict(key=key, title=title, description=description, at=entry.now_s,
                           equity=equity, rows=[asdict(r) for r in rows], totals=report, gates=gates,
                           closed=a.closed_e6, open=a.remaining_e6, close_realized=a.realized_cents,
                           assessment='blocked' if gates or report['vetoes'] else 'fits_fixture'))

    with TemporaryDirectory(prefix='tickframe-workbench-') as tmp:
        entry_path, close_path = (Path(tmp) / name for name in ('entry.json', 'close.json'))
        head = write_checkpoint(entry_path, Ledger(SCOPE, 0, start, 0, 43, day.checkpoint().decode('ascii'),
                                                   (pending,), other))
        entry = RecoverySession(entry_path, SCOPE, head, start)
        close = PartialCloseSession(close_path, POSITION.scope, save_checkpoint(close_path, seed), start)
        capture('restored', 'Both sides still count',
                'The opposite EURUSD tickets are not netted. A BTCUSD position and an unresolved XAUUSD entry also consume account-wide budget.')

        advance(11)
        mark(10_000)
        ack = replace(proof_for(seed, 1, 11), complete=False)
        _expect(close.reconcile(ack), 'receipt_not_accounting')
        _expect(entry.intent_proof(IntentProof(SCOPE, 1, 11, 43, False, 0, 0, pending.volume_e6, True)),
                'receipt_not_final')
        capture('receipt', 'Receipts change nothing',
                'A close receipt is not a deal and an entry cancellation receipt is not a confirmed withdrawal. All reservations stay.')

        advance(13)
        mark(10_000)
        _expect(close.reconcile(proof_for(seed, 2, 13, (FIRST,))), 'partial_evidence_booked')
        capture('partial', 'First close leg is booked',
                'The candidate now lands exactly on both account caps, but the close is still working and the other entry is unresolved.')

        entry = RecoverySession(entry_path, SCOPE, entry.head, 16)
        close = PartialCloseSession(close_path, POSITION.scope, close.digest, 16)
        capture('restart', 'Restart retains the book',
                'The first leg, remaining lots and all other risk survive these closed-file reloads. Proof freshness and arming do not.')

        advance(17)
        mark(10_000)
        zero = replace(proof_for(seed, 3, 17, (FIRST,)), remaining_e6=0, stop_confirmed=False, stop_points=None)
        _expect(close.reconcile(zero), 'inconsistent_close_proof')
        capture('mismatch', 'Unexplained zero refused',
                'The position snapshot says flat, but the deal history does not balance. No lots, P/L or reservations change.')

        advance(18)
        mark(10_000)
        _expect(close.reconcile(proof_for(seed, 4, 18, (FIRST, SECOND), terminal=True)), 'close_reconciled')
        capture('terminal', 'Close complete, position open',
                'The second leg counts once. The original buy ticket still holds 0.02 lots. The sell ticket and BTCUSD position are unchanged.')

        advance(19)
        mark(10_000)
        _expect(entry.intent_proof(IntentProof(SCOPE, 2, 19, 43, True, 0, 0, pending.volume_e6, True)),
                'intent_reconciled')
        _expect(entry.book_proof(BookProof(SCOPE, 3, 19, (), other, True)), 'book_verified')
        capture('withdrawn', 'Other intent withdrawn',
                'Only a definitive withdrawal releases the XAUUSD reservation. The arithmetic fits; there is still no fresh fixture arm.')

        advance(20)
        mark(10_000)
        _expect(entry.arm(), 'auto_simulated_only')
        capture('cleared', 'Fits the fixture only',
                'A fresh mock arm and matching evidence clear the modeled checks. This workbench cannot arm MT5, place an order or manage a position.')

        advance(21)
        mark(6000)
        capture('latched', 'Drawdown hits the exact limit',
                'The independent $100 account mark falls to $60. The 40% day latch blocks entries regardless of the close results.')

        advance(22)
        mark(10_000)
        _expect(close.reconcile(proof_for(seed, 5, 22, (FIRST, SECOND), terminal=True)), 'close_reconciled')
        _expect(entry.book_proof(BookProof(SCOPE, 4, 22, (), other, True)), 'book_verified')
        _expect(entry.arm(), 'arm_blocked_daily_drawdown')
        capture('rebound', 'Caps fit again; lock stays',
                'Equity returns to $100. Repeated close evidence books nothing, and a fresh mock arm still cannot clear the day latch.')

    return frames
