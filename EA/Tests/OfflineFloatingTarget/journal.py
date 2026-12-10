"""Append-only journal of the synthetic floating-target week, with tamper-evident re-open proof.

The row reader validates *shapes and types*; the reducer validates *vocabularies and rules*. A
fractional cent is refused by the reader, while a target that is not equivalent to 160% of the day
start, a mark older than its window or a candidate whose stressed cost breaches the cross-product
ceiling still reaches the reducer and is refused there under its own name.

One rule is asserted at every step: **a refusal records nothing, and an adopted fact moves the book
by exactly the supplied amount.** A realised close books exactly the position's last floating
profit and pays exactly its supplied close cost; a day roll charges exactly the supplied swap of
every open position and advances the day by exactly one; a latch only ever appears when marked
equity has reached the equivalent target.
"""

from datetime import datetime, timezone
from hashlib import sha256
import json
import os

from EA.Tests.OfflineFloatingTarget import floating as F
from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, canonical_json, whole

MAX_AGE_S = 3
KIND = 'tickframe-floating-target-week-v1'
EVENT_NAMES = ('day_start', 'target', 'stress', 'open', 'mark', 'close', 'roll')
FIELDS = {
    'day_start': ('at_s', 'minor'),
    'target': ('at_s', 'minor'),
    'stress': ('at_s', 'multiplier'),
    'open': ('at_s', 'symbol', 'side', 'volume_e6', 'entry_minor', 'cost_minor', 'swap_minor'),
    'mark': ('at_s', 'observed_s', 'symbol', 'minor'),
    'close': ('at_s', 'symbol', 'cost_minor'),
    'roll': ('at_s',),
}
INTEGER_FIELDS = {
    'day_start': ('at_s', 'minor'),
    'target': ('at_s', 'minor'),
    'stress': ('at_s', 'multiplier'),
    'open': ('at_s', 'volume_e6', 'entry_minor', 'cost_minor', 'swap_minor'),
    'mark': ('at_s', 'observed_s', 'minor'),
    'close': ('at_s', 'cost_minor'),
    'roll': ('at_s',),
}
STRING_FIELDS = {
    'open': ('symbol', 'side'),
    'mark': ('symbol',),
    'close': ('symbol',),
}
# Outcomes that record nothing: a shape failure, an age failure, a repeated proof, or a refusal the
# reducer answers without moving the book. Everything else moves the book by exactly what it read.
UNCHANGED = frozenset((
    'day_start_invalid', 'day_start_already_proved', 'target_before_day_start', 'target_mismatch',
    'target_already_proved', 'stress_invalid', 'open_before_day_start', 'open_before_target',
    'open_refused_stressed_cost', 'open_refused_target_reached', 'open_refused_already_open',
    'open_invalid', 'mark_invalid', 'mark_stale', 'mark_from_the_future', 'mark_without_position',
    'mark_float_not_whole', 'close_invalid', 'close_without_position', 'roll_before_day_start',
))
ANCHOR_KEYS = {'kind', 'version', 'symbols', 'cost_percent', 'target_percent', 'max_stress',
               'mark_max_age_s', 'lot_e6', 'day_s', 'day_zero_s', 'opened_at_s'}


def _digest(payload: bytes) -> str:
    return sha256(payload).hexdigest()


def _integer(value) -> bool:
    return type(value) is int and not isinstance(value, bool)


def _state(book: F.FloatingBook) -> tuple:
    return (book.day, book.day_start_minor, book.target_minor, book.stress, book.latched_day,
            book.realized_minor, book.costs_paid, book.swaps_paid,
            tuple(sorted((k, v['side'], v['volume_e6'], v['entry_minor'], v['swap_minor'])
                         for k, v in book.positions.items())),
            tuple(sorted((k, v['minor']) for k, v in book.marks.items())))


def event(row: dict, opened_s: int):
    """Validate and type one supplied journal row."""
    if not isinstance(row, dict) or set(row) != {'name', 'data'}:
        raise InvalidCheckpoint('Every journal event names its kind and its supplied facts.')
    name = row['name']
    if name not in EVENT_NAMES:
        raise InvalidCheckpoint('Not a recorded floating-target event.')
    d = row['data']
    if not isinstance(d, dict) or set(d) != set(FIELDS[name]):
        raise InvalidCheckpoint('A recorded event supplies exactly the facts its kind names.')
    for key in INTEGER_FIELDS[name]:
        if not _integer(d[key]):
            raise InvalidCheckpoint('Every supplied cent, volume and multiplier is a whole number.')
    for key in STRING_FIELDS.get(name, ()):
        if not isinstance(d[key], str):
            raise InvalidCheckpoint('Every supplied name is a string.')
    if not whole(d['at_s'], 1):
        raise InvalidCheckpoint('An observation needs a whole positive second.')
    if d['at_s'] < opened_s:
        raise InvalidCheckpoint('An event cannot precede the week opening.')
    if name == 'day_start':
        return F.Event(d['at_s'], F.DayStart(d['at_s'], d['minor']))
    if name == 'target':
        return F.Event(d['at_s'], F.Target(d['at_s'], d['minor']))
    if name == 'stress':
        return F.Event(d['at_s'], F.Stress(d['at_s'], d['multiplier']))
    if name == 'open':
        return F.Event(d['at_s'], F.Open(d['at_s'], d['symbol'], d['side'], d['volume_e6'],
                                         d['entry_minor'], d['cost_minor'], d['swap_minor']))
    if name == 'mark':
        return F.Event(d['at_s'], F.Mark(d['at_s'], d['observed_s'], d['symbol'], d['minor']))
    if name == 'close':
        return F.Event(d['at_s'], F.Close(d['at_s'], d['symbol'], d['cost_minor']))
    return F.Event(d['at_s'], F.DayRoll(d['at_s']))


def anchor(rows: list[dict]) -> F.FloatingBook:
    """Replay the week under the control facts its first row restates."""
    if not rows:
        raise InvalidCheckpoint('The floating-target week opens with its supplied anchor facts.')
    head = rows[0]['data'] if rows[0]['name'] == 'anchor' else None
    if head is None or set(head) != ANCHOR_KEYS:
        raise InvalidCheckpoint('The anchor names every control fact exactly once.')
    if head['kind'] != KIND or head['version'] != 1:
        raise InvalidCheckpoint('Not a tickframe floating-target anchor.')
    if tuple(head['symbols']) != F.SYMBOLS:
        raise InvalidCheckpoint('The anchor restates the instruments the week prices.')
    if (head['cost_percent'], head['target_percent'], head['max_stress']) != \
            (F.COST_PERCENT, F.TARGET_PERCENT, F.MAX_STRESS):
        raise InvalidCheckpoint('The anchor restates the ceiling, the target equivalence and the '
                                'greatest stress multiplier.')
    if (head['mark_max_age_s'], head['lot_e6'], head['day_s']) != \
            (F.MARK_MAX_AGE_S, F.LOT_E6, F.DAY_S):
        raise InvalidCheckpoint('The anchor restates the mark window, the lot unit and the day.')
    if not whole(head['opened_at_s'], 1) or not whole(head['day_zero_s'], 0):
        raise InvalidCheckpoint('The week opens at a whole positive second.')
    if len(rows) < 2:
        raise InvalidCheckpoint('The floating-target week records at least one observation.')
    book = F.FloatingBook()
    for row in rows[1:]:
        ev = event(row, head['opened_at_s'])
        d = row['data']
        before = _state(book)
        floating_before = book.floating_minor(d['symbol']) if row['name'] in ('close', 'mark') \
            and d['symbol'] in book.positions else None
        positions_before = dict(book.positions)
        latches_before = book.counts['target_latches']
        outcome = book.observe(ev)
        if outcome in UNCHANGED:
            if _state(book) != before:
                raise InvalidCheckpoint('A refused reading must record nothing at all.')
        if outcome == 'position_opened':
            position = book.positions.get(d['symbol'])
            if position is None or position['entry_minor'] != d['entry_minor'] \
                    or position['side'] != d['side'] or position['volume_e6'] != d['volume_e6']:
                raise InvalidCheckpoint('An opened position holds exactly the supplied facts.')
            if book.costs_paid != before[6] + d['cost_minor']:
                raise InvalidCheckpoint('An open pays exactly its supplied cost.')
            if d['symbol'] in positions_before:
                raise InvalidCheckpoint('An open never adds a second position to a symbol.')
        elif outcome == 'position_closed':
            if d['symbol'] in book.positions:
                raise InvalidCheckpoint('A close removes exactly the position it names.')
            if book.realized_minor != before[5] + (floating_before or 0):
                raise InvalidCheckpoint('A close books exactly the last floating profit.')
            if book.costs_paid != before[6] + d['cost_minor']:
                raise InvalidCheckpoint('A close pays exactly its supplied cost.')
        elif outcome == 'roll_applied':
            owed = sum(p['swap_minor'] for p in positions_before.values())
            if book.day != before[0] + 1:
                raise InvalidCheckpoint('A roll advances the day by exactly one.')
            if book.swaps_paid != before[7] + owed:
                raise InvalidCheckpoint('A roll charges exactly the supplied swaps.')
            if book.latched_day == book.day:
                raise InvalidCheckpoint('A roll clears the latch it rolls past.')
        if book.counts['target_latches'] != latches_before:
            marked = book.marked_equity_minor
            if book.latched_day != book.day or marked is None or book.target_minor is None \
                    or marked < book.target_minor:
                raise InvalidCheckpoint('A latch needs marked equity at or above the target.')
        if book.equity_minor is not None and book.equity_minor != \
                book.day_start_minor + book.realized_minor - book.costs_paid - book.swaps_paid:
            raise InvalidCheckpoint('Equity is the day start plus realised profit minus paid costs.')
        if book.marked_equity_minor is not None and book.marked_equity_minor != \
                book.equity_minor + sum(book.floating_minor(s) or 0 for s in book.positions):
            raise InvalidCheckpoint('Marked equity is equity plus every open floating profit.')
        if book.target_minor is not None and \
                book.target_minor * 100 != book.day_start_minor * F.TARGET_PERCENT:
            raise InvalidCheckpoint('The target stays equivalent to the day start.')
        if not 1 <= book.stress <= F.MAX_STRESS:
            raise InvalidCheckpoint('The stress multiplier stays inside its bounds.')
    return book


def proof_rows(book: F.FloatingBook) -> list[dict]:
    """The review rows a separate process must reproduce exactly, tagged by `row`."""
    view = book.review()
    rows = [dict(row='account', at_s=view['at_s'], day=view['day'], stress=view['stress'],
                 day_start=view['day_start_minor'], target=view['target_minor'],
                 equity=view['equity_minor'], marked=view['marked_equity_minor'],
                 latched=view['latched'], status=view['status']),
            dict(row='counts', counts=view['counts'])]
    for position in view['positions']:
        rows.append(dict(row='position', **position))
    for index, entry in enumerate(view['evidence']):
        rows.append(dict(row='evidence', seq=index, **entry))
    for index, refusal in enumerate(view['refusals']):
        rows.append(dict(row='refusal', seq=index, **refusal))
    return rows


def consolidated(book: F.FloatingBook, rows: list[dict]) -> tuple[dict, list[dict]]:
    facts = dict(kind=KIND, version=1, events=len(rows), symbols=list(F.SYMBOLS),
                 cost_percent=F.COST_PERCENT, target_percent=F.TARGET_PERCENT,
                 max_stress=F.MAX_STRESS, mark_max_age_s=F.MARK_MAX_AGE_S, lot_e6=F.LOT_E6,
                 day_s=F.DAY_S, day_zero_s=0)
    return facts, proof_rows(book)


def load(path: str) -> tuple[F.FloatingBook, dict, list[dict]]:
    """Re-open the journal in a fresh process, refusing tampered, stale or unknown facts."""
    try:
        with open(path, encoding='utf-8') as f:
            payload = json.load(f)
    except OSError as exc:
        raise InvalidCheckpoint(f'Cannot read floating-target journal {path!r}.') from exc
    except ValueError as exc:
        raise InvalidCheckpoint('The floating-target journal is not valid JSON.') from exc
    if not isinstance(payload, dict) or set(payload) != {'meta', 'rows'}:
        raise InvalidCheckpoint('A floating-target journal holds its meta line and its rows.')
    meta = payload['meta']
    if not isinstance(meta, dict):
        raise InvalidCheckpoint('The floating-target meta line must be an object.')
    if set(meta) != {'kind', 'version', 'events', 'rows', 'tail', 'head', 'parent', 'written_s'}:
        raise InvalidCheckpoint('The floating-target meta line names every control field.')
    if meta['kind'] != KIND:
        raise InvalidCheckpoint('Not a floating-target week journal.')
    if not whole(meta['version'], 1):
        raise InvalidCheckpoint('The journal version is a positive integer.')
    if not whole(meta['events'], 2):
        raise InvalidCheckpoint('The floating-target week records its anchor facts and an '
                                'observation.')
    rows = payload['rows']
    if not isinstance(rows, list) or len(rows) != meta['rows'] + meta['events']:
        raise InvalidCheckpoint('The journal row count must match its events and review rows.')
    for key in ('head', 'tail', 'parent'):
        if not isinstance(meta[key], str) or len(meta[key]) != 64:
            raise InvalidCheckpoint(f'The journal {key} must be a 64-character digest.')
    if not isinstance(meta['written_s'], (int, float)):
        raise InvalidCheckpoint('The journal must record when it was written.')
    if meta['written_s'] > datetime.now(timezone.utc).timestamp() + 1:
        raise InvalidCheckpoint('The journal claims a future write time.')
    if datetime.now(timezone.utc).timestamp() - meta['written_s'] > MAX_AGE_S:
        raise InvalidCheckpoint('The floating-target journal is stale; re-run the fixture in one '
                                'sitting.')
    events, review = rows[:meta['events']], rows[meta['events']:]
    if not all(isinstance(r, dict) for r in events + review):
        raise InvalidCheckpoint('Every journal row must be an object.')
    if _digest(canonical_json(events)) != meta['head']:
        raise InvalidCheckpoint('The floating-target week digest does not match its events.')
    if not review or _digest(canonical_json(review)) != meta['tail']:
        raise InvalidCheckpoint('The floating-target review digest does not match its rows.')
    if _digest(canonical_json(dict(head=meta['head'], tail=meta['tail'], events=meta['events'],
                                   rows=meta['rows']))) != meta['parent']:
        raise InvalidCheckpoint('The floating-target parent digest does not match its children.')
    book = anchor(events)
    if proof_rows(book) != review:
        raise InvalidCheckpoint('The re-opened review differs from the stored proof rows.')
    return book, meta, review


def reopen(path: str) -> dict:
    """The review a separate process sees, rebuilt from the journal alone."""
    book, _, _ = load(path)
    view = book.review()
    return dict(day=view['day'], equity=view['equity_minor'], marked=view['marked_equity_minor'],
                target=view['target_minor'], latched=view['latched'],
                positions=[p['symbol'] for p in view['positions']],
                latches=view['counts']['target_latches'], status=view['status'],
                fresh=datetime.now(timezone.utc).timestamp() - _written(path) <= MAX_AGE_S)


def _written(path: str) -> float:
    with open(path, encoding='utf-8') as f:
        return json.load(f)['meta']['written_s']


def write(path: str, rows: list[dict]) -> tuple[F.FloatingBook, dict, list[dict]]:
    """Seal the week: anchor row first, then events, then the proof rows, then three digests."""
    from EA.Tests.OfflineFloatingTarget import cases as C
    book = anchor([dict(name='anchor', data=dict(
        kind=KIND, version=1, symbols=list(F.SYMBOLS), cost_percent=F.COST_PERCENT,
        target_percent=F.TARGET_PERCENT, max_stress=F.MAX_STRESS,
        mark_max_age_s=F.MARK_MAX_AGE_S, lot_e6=F.LOT_E6, day_s=F.DAY_S, day_zero_s=C.DAY_ZERO_S,
        opened_at_s=C.OPENED_AT_S))] + rows)
    review = proof_rows(book)
    events = [dict(name='anchor', data=dict(
        kind=KIND, version=1, symbols=list(F.SYMBOLS), cost_percent=F.COST_PERCENT,
        target_percent=F.TARGET_PERCENT, max_stress=F.MAX_STRESS,
        mark_max_age_s=F.MARK_MAX_AGE_S, lot_e6=F.LOT_E6, day_s=F.DAY_S, day_zero_s=C.DAY_ZERO_S,
        opened_at_s=C.OPENED_AT_S))] + rows
    head = _digest(canonical_json(events))
    tail = _digest(canonical_json(review))
    parent = _digest(canonical_json(dict(head=head, tail=tail, events=len(events),
                                         rows=len(review))))
    meta = dict(kind=KIND, version=1, events=len(events), rows=len(review), head=head, tail=tail,
                parent=parent, written_s=datetime.now(timezone.utc).timestamp())
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(dict(meta=meta, rows=events + review), f, separators=(',', ':'))
    facts, _ = consolidated(book, events)
    return book, facts, review
