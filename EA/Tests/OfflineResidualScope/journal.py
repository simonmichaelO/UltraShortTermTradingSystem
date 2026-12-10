"""Append-only journal of the synthetic residual-scope week, with tamper-evident re-open proof.

The row reader validates *shapes and types*; the reducer validates *vocabularies and rules*. A
fractional second or a boolean offered as a whole number is refused by the reader, while a skew
beyond tolerance, a paper reading offered against an off, a disputed reconciliation, a lost
acknowledgement, a residual below the observed minimum, a regressing high-water or a non-zero hedge
credit still reaches the reducer and is refused there under its own name.

One rule is asserted at every step: **a refusal records nothing, and an adopted fact moves the book
by exactly the supplied amount.** A partial close books exactly its supplied realised figure and
pays exactly its supplied cost; a fill converts a pending into a position carrying the pending's own
side, volume and price and no stop; an authorised restart advances the arming context by exactly one
and leaves the master switch unproved; and a reconciliation can only ever agree with the book, never
overwrite it.
"""

from datetime import datetime, timezone
from hashlib import sha256
import json

from EA.Tests.OfflineResidualScope import residual as F
from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, canonical_json, whole

MAX_AGE_S = 3
KIND = 'tickframe-residual-scope-week-v1'
EVENT_NAMES = ('clock', 'mode', 'authorise', 'restart', 'reconcile', 'pending', 'pending_outcome',
               'ack', 'reach', 'position', 'stop', 'partial', 'trail', 'hedge', 'size', 'entry')
FIELDS = {
    'clock': ('at_s', 'local_s', 'server_s'),
    'mode': ('at_s', 'mode'),
    'authorise': ('at_s', 'scope', 'authorised'),
    'restart': ('at_s', 'reason', 'authorised'),
    'reconcile': ('at_s', 'positions_n', 'pendings_n', 'ticket_sum'),
    'pending': ('at_s', 'ticket', 'symbol', 'side', 'volume_e6', 'price_minor', 'kind'),
    'pending_outcome': ('at_s', 'ticket', 'outcome'),
    'ack': ('at_s', 'request_id', 'state'),
    'reach': ('at_s', 'state'),
    'position': ('at_s', 'ticket', 'symbol', 'side', 'volume_e6', 'entry_minor', 'sl_minor'),
    'stop': ('at_s', 'ticket', 'sl_minor'),
    'partial': ('at_s', 'ticket', 'volume_e6', 'cost_minor', 'realized_minor'),
    'trail': ('at_s', 'ticket', 'high_water_minor', 'suggestion_minor'),
    'hedge': ('at_s', 'ticket', 'volume_e6', 'credit_minor'),
    'size': ('at_s', 'symbol', 'min_e6', 'step_e6', 'max_e6'),
    'entry': ('at_s', 'symbol', 'side', 'volume_e6', 'cost_minor'),
}
INTEGER_FIELDS = {
    'clock': ('at_s', 'local_s', 'server_s'),
    'mode': ('at_s',),
    'authorise': ('at_s',),
    'restart': ('at_s',),
    'reconcile': ('at_s', 'positions_n', 'pendings_n', 'ticket_sum'),
    'pending': ('at_s', 'ticket', 'volume_e6', 'price_minor'),
    'pending_outcome': ('at_s', 'ticket'),
    'ack': ('at_s', 'request_id'),
    'reach': ('at_s',),
    'position': ('at_s', 'ticket', 'volume_e6', 'entry_minor', 'sl_minor'),
    'stop': ('at_s', 'ticket', 'sl_minor'),
    'partial': ('at_s', 'ticket', 'volume_e6', 'cost_minor', 'realized_minor'),
    'trail': ('at_s', 'ticket', 'high_water_minor', 'suggestion_minor'),
    'hedge': ('at_s', 'ticket', 'volume_e6', 'credit_minor'),
    'size': ('at_s', 'min_e6', 'step_e6', 'max_e6'),
    'entry': ('at_s', 'volume_e6', 'cost_minor'),
}
STRING_FIELDS = {
    'mode': ('mode',), 'authorise': ('scope',), 'restart': ('reason',),
    'pending': ('symbol', 'side', 'kind'), 'pending_outcome': ('outcome',), 'ack': ('state',),
    'reach': ('state',), 'position': ('symbol', 'side'), 'size': ('symbol',),
    'entry': ('symbol', 'side'),
}
BOOL_FIELDS = {'authorise': ('authorised',), 'restart': ('authorised',)}
# A position's stop may legitimately be absent: that is the unprotected case this slice exists to
# model, so `sl_minor` is the one nullable integer the reader accepts.
NULLABLE_INTEGER_FIELDS = {'position': ('sl_minor',)}
# The ledger facts a refusal may never move. A refusal can legitimately move a *gate flag* — an
# unsound clock disarms, an unreachable broker disarms, a disputed reconciliation clears the arming
# — but it can never touch a position, a pending, an acknowledgement, a trail or a size grid.
LEDGER_INDICES = (10, 11, 12, 13, 14)
# Two refusals move exactly one named ledger, on purpose, and the anchor asserts that they move
# nothing else: a lost ack *is* the recorded state of its request (it is unresolved, not received),
# and a frozen trail still adopts a higher high-water because the confirmed high-water never
# regresses even once the allowance is spent.
LEDGER_MOVING_REFUSALS = {'ack_lost': (12,), 'trail_frozen': (13,)}
ANCHOR_KEYS = {'kind', 'version', 'symbols', 'skew_max_s', 'trail_allowance', 'lot_e6',
               'day_zero_s', 'opened_at_s'}


def _digest(payload: bytes) -> str:
    return sha256(payload).hexdigest()


def _integer(value) -> bool:
    return type(value) is int and not isinstance(value, bool)


def _state(book: F.ResidualBook) -> tuple:
    return (book.mode, book.armed, book.arming_context, book.reconciled, book.reachable,
            book.skew_s, book.clock_sound, book.realized_minor, book.costs_paid,
            tuple(sorted(book.authorised_scopes)),
            tuple(sorted((k, v['symbol'], v['side'], v['volume_e6'], v['entry_minor'],
                          v['sl_minor']) for k, v in book.positions.items())),
            tuple(sorted((k, v['symbol'], v['kind']) for k, v in book.pendings.items())),
            tuple(sorted(book.acks.items())),
            tuple(sorted((k, v['high_water_minor'], v['suggestions'])
                         for k, v in book.trails.items())),
            tuple(sorted((k, v['min_e6'], v['step_e6'], v['max_e6'])
                         for k, v in book.sizes.items())))


def event(row: dict, opened_s: int):
    """Validate and type one supplied journal row."""
    if not isinstance(row, dict) or set(row) != {'name', 'data'}:
        raise InvalidCheckpoint('Every journal event names its kind and its supplied facts.')
    name = row['name']
    if name not in EVENT_NAMES:
        raise InvalidCheckpoint('Not a recorded residual-scope event.')
    d = row['data']
    if not isinstance(d, dict) or set(d) != set(FIELDS[name]):
        raise InvalidCheckpoint('A recorded event supplies exactly the facts its kind names.')
    for key in INTEGER_FIELDS[name]:
        if key in NULLABLE_INTEGER_FIELDS.get(name, ()) and d[key] is None:
            continue
        if not _integer(d[key]):
            raise InvalidCheckpoint('Every supplied second, ticket, volume and cent is a whole '
                                    'number.')
    for key in STRING_FIELDS.get(name, ()):
        if not isinstance(d[key], str):
            raise InvalidCheckpoint('Every supplied name is a string.')
    for key in BOOL_FIELDS.get(name, ()):
        if type(d[key]) is not bool:
            raise InvalidCheckpoint('An authorisation is a boolean, never a truthy value.')
    if not whole(d['at_s'], 1):
        raise InvalidCheckpoint('An observation needs a whole positive second.')
    if d['at_s'] < opened_s:
        raise InvalidCheckpoint('An event cannot precede the week opening.')
    from EA.Tests.OfflineResidualScope import cases as C
    return F.Event(d['at_s'], C.row_event(name, d))


def anchor(rows: list[dict]) -> F.ResidualBook:
    """Replay the week under the control facts its first row restates."""
    if not rows:
        raise InvalidCheckpoint('The residual-scope week opens with its supplied anchor facts.')
    head = rows[0]['data'] if rows[0]['name'] == 'anchor' else None
    if head is None or set(head) != ANCHOR_KEYS:
        raise InvalidCheckpoint('The anchor names every control fact exactly once.')
    if tuple(head['symbols']) != F.SYMBOLS:
        raise InvalidCheckpoint('The anchor restates the binding set exactly.')
    if (head['skew_max_s'], head['trail_allowance'], head['lot_e6']) != \
            (F.SKEW_MAX_S, F.TRAIL_ALLOWANCE, F.LOT_E6):
        raise InvalidCheckpoint('The anchor restates every control figure exactly.')
    if not whole(head['opened_at_s'], 1) or not whole(head['day_zero_s'], 0):
        raise InvalidCheckpoint('The anchor supplies whole positive fixture seconds.')
    if head['kind'] != KIND or not whole(head['version'], 1):
        raise InvalidCheckpoint('The anchor names this journal kind and version.')
    book = F.ResidualBook()
    opened_s = head['opened_at_s']
    for row in rows[1:]:
        ev = event(row, opened_s)
        name, data = row['name'], row['data']
        before = _state(book)
        realized_before, costs_before, context_before = before[7], before[8], before[2]
        outcome = book.observe(ev)
        # R1 a refusal or a malformed reading moves only the ledger its own name allows.
        if outcome in F.REFUSAL_OUTCOMES or outcome in F.SILENT_OUTCOMES:
            after = _state(book)
            allowed = LEDGER_MOVING_REFUSALS.get(outcome, ())
            moved = tuple(i for i in LEDGER_INDICES if before[i] != after[i])
            if moved != tuple(i for i in moved if i in allowed):
                raise InvalidCheckpoint('A refusal records nothing.')
        # R2 a fill becomes a position carrying the pending's own facts and no stop.
        if outcome == 'pending_filled':
            position = book.positions.get(data['ticket'])
            if position is None or position['sl_minor'] is not None:
                raise InvalidCheckpoint('A fill becomes an unprotected position.')
            if data['ticket'] in book.pendings:
                raise InvalidCheckpoint('A filled pending is no longer outstanding.')
        # R3 a partial close books exactly its supplied figure and pays exactly its supplied cost.
        if outcome in ('partial_close_applied', 'partial_close_full'):
            if book.realized_minor != realized_before + data['realized_minor']:
                raise InvalidCheckpoint('A close books exactly its supplied realised figure.')
            if book.costs_paid != costs_before + data['cost_minor']:
                raise InvalidCheckpoint('A close pays exactly its supplied cost.')
        # R4 an authorised restart advances the arming context by exactly one and proves nothing.
        if outcome == 'restart_authorised':
            if book.arming_context != context_before + 1 or book.armed or book.reconciled is not None:
                raise InvalidCheckpoint('An authorised restart advances the context by exactly one.')
            if book.mode != 'unproved':
                raise InvalidCheckpoint('An authorised restart leaves the master switch unproved.')
        # R5 an unwind never leaves a non-positive leg and never nets a credit.
        if outcome == 'hedge_leg_unwound':
            position = book.positions.get(data['ticket'])
            if position is not None and position['volume_e6'] <= 0:
                raise InvalidCheckpoint('An unwind never leaves a non-positive leg.')
            if book.realized_minor != realized_before:
                raise InvalidCheckpoint('An unwind books no credit against the opposite leg.')
        # R6 a confirmed high-water never regresses, whatever the outcome was.
        previous_trails = {ticket: high for ticket, high, _ in before[13]}
        for ticket, trail in book.trails.items():
            if ticket in previous_trails and trail['high_water_minor'] < previous_trails[ticket]:
                raise InvalidCheckpoint('The confirmed high-water never regresses.')
        # R7 an agreed reconciliation only ever re-arms when every gate still holds.
        if outcome == 'reconcile_agreed' and book.armed:
            if book.mode != 'paper' or book.clock_sound is not True or book.reachable is not True:
                raise InvalidCheckpoint('Re-arming needs every gate at once.')
        # R8 an adopted size grid is exactly the grid that was read.
        if outcome == 'size_observed':
            grid = book.sizes[data['symbol']]
            if (grid['min_e6'], grid['step_e6'], grid['max_e6']) != \
                    (data['min_e6'], data['step_e6'], data['max_e6']):
                raise InvalidCheckpoint('An adopted size grid holds exactly what was read.')
    if len(rows) < 2:
        raise InvalidCheckpoint('The residual-scope week records more than its anchor.')
    return book


def proof_rows(book: F.ResidualBook) -> list[dict]:
    """The review rows a separate process must reproduce exactly, tagged by `row`."""
    view = book.review()
    rows = [dict(row='account', at_s=view['at_s'], skew=view['skew_s'], sound=view['clock_sound'],
                 mode=view['mode'], armed=view['armed'], context=view['arming_context'],
                 reconciled=view['reconciled'], reachable=view['reachable'],
                 authorized=view['authorized_scopes'], realized=view['realized_minor'],
                 costs=view['costs_paid'], status=view['status']),
            dict(row='counts', counts=view['counts'])]
    for ticket in sorted(book.sizes):
        rows.append(dict(row='size', symbol=ticket, **book.sizes[ticket]))
    for position in view['positions']:
        rows.append(dict(row='position', **position))
    for index, entry in enumerate(view['evidence']):
        rows.append(dict(row='evidence', seq=index, **entry))
    for index, refusal in enumerate(view['refusals']):
        rows.append(dict(row='refusal', seq=index, **refusal))
    return rows


def consolidated(book: F.ResidualBook, rows: list[dict]) -> tuple[dict, list[dict]]:
    facts = dict(kind=KIND, version=1, events=len(rows), symbols=list(F.SYMBOLS),
                 skew_max_s=F.SKEW_MAX_S, trail_allowance=F.TRAIL_ALLOWANCE, lot_e6=F.LOT_E6,
                 day_zero_s=0)
    return facts, proof_rows(book)


def _anchor_row() -> dict:
    from EA.Tests.OfflineResidualScope import cases as C
    return dict(name='anchor', data=dict(
        kind=KIND, version=1, symbols=list(F.SYMBOLS), skew_max_s=F.SKEW_MAX_S,
        trail_allowance=F.TRAIL_ALLOWANCE, lot_e6=F.LOT_E6, day_zero_s=C.DAY_ZERO_S,
        opened_at_s=C.OPENED_AT_S))


def load(path: str) -> tuple[F.ResidualBook, dict, list[dict]]:
    """Re-open the journal in a fresh process, refusing tampered, stale or unknown facts."""
    try:
        with open(path, encoding='utf-8') as f:
            payload = json.load(f)
    except OSError as exc:
        raise InvalidCheckpoint(f'Cannot read residual-scope journal {path!r}.') from exc
    except ValueError as exc:
        raise InvalidCheckpoint('The residual-scope journal is not valid JSON.') from exc
    if not isinstance(payload, dict) or set(payload) != {'meta', 'rows'}:
        raise InvalidCheckpoint('A residual-scope journal holds its meta line and its rows.')
    meta = payload['meta']
    if not isinstance(meta, dict):
        raise InvalidCheckpoint('The residual-scope meta line must be an object.')
    if set(meta) != {'kind', 'version', 'events', 'rows', 'tail', 'head', 'parent', 'written_s'}:
        raise InvalidCheckpoint('The residual-scope meta line names every control field.')
    if meta['kind'] != KIND:
        raise InvalidCheckpoint('Not a residual-scope week journal.')
    if not whole(meta['version'], 1):
        raise InvalidCheckpoint('The journal version is a positive integer.')
    if not whole(meta['events'], 2):
        raise InvalidCheckpoint('The residual-scope week records its anchor facts and an '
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
        raise InvalidCheckpoint('The residual-scope journal is stale; re-run the fixture in one '
                                'sitting.')
    events, review = rows[:meta['events']], rows[meta['events']:]
    if not all(isinstance(r, dict) for r in events + review):
        raise InvalidCheckpoint('Every journal row must be an object.')
    if _digest(canonical_json(events)) != meta['head']:
        raise InvalidCheckpoint('The residual-scope week digest does not match its events.')
    if not review or _digest(canonical_json(review)) != meta['tail']:
        raise InvalidCheckpoint('The residual-scope review digest does not match its rows.')
    if _digest(canonical_json(dict(head=meta['head'], tail=meta['tail'], events=meta['events'],
                                   rows=meta['rows']))) != meta['parent']:
        raise InvalidCheckpoint('The residual-scope parent digest does not match its children.')
    book = anchor(events)
    if proof_rows(book) != review:
        raise InvalidCheckpoint('The re-opened review differs from the stored proof rows.')
    return book, meta, review


def reopen(path: str) -> dict:
    """The review a separate process sees, rebuilt from the journal alone."""
    book, _, _ = load(path)
    view = book.review()
    return dict(mode=view['mode'], armed=view['armed'], context=view['arming_context'],
                skew=view['skew_s'], reachable=view['reachable'],
                positions=[p['ticket'] for p in view['positions']],
                unprotected=view['unprotected'], outstanding=view['outstanding'],
                unresolved=view['unresolved'], status=view['status'],
                fresh=datetime.now(timezone.utc).timestamp() - _written(path) <= MAX_AGE_S)


def _written(path: str) -> float:
    with open(path, encoding='utf-8') as f:
        return json.load(f)['meta']['written_s']


def write(path: str, rows: list[dict]) -> tuple[F.ResidualBook, dict, list[dict]]:
    """Seal the week: anchor row first, then events, then the proof rows, then three digests."""
    events = [_anchor_row()] + rows
    book = anchor(events)
    review = proof_rows(book)
    head = _digest(canonical_json(events))
    tail = _digest(canonical_json(review))
    meta = dict(kind=KIND, version=1, events=len(events), rows=len(review), head=head, tail=tail,
                parent=_digest(canonical_json(dict(head=head, tail=tail, events=len(events),
                                                   rows=len(review)))),
                written_s=datetime.now(timezone.utc).timestamp())
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(dict(meta=meta, rows=events + review), f, ensure_ascii=True, sort_keys=True,
                  separators=(',', ':'))
    return book, meta, review
