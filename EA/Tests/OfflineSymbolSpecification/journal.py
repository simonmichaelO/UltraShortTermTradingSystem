"""Append-only journal of the synthetic symbol-specification week, with tamper-evident re-open proof.

The row reader validates *shapes and types*; the reducer validates *vocabularies and rules*. That
split is deliberate, so a malformed second is refused by the reader while an unknown instrument
name, an unknown weekday or an unknown trade mode still reaches the reducer and is refused there
under its own name.

One rule is asserted at every step: **a reading is always recorded as read, and only a shape or an
age failure records nothing.** An advertised specification value, an absent field, a netting
account, an unverified entity and a disputed offset all change the book — to the value that was
read — and then block. A malformed, stale or future-dated reading changes nothing at all.
"""

from datetime import datetime, timezone
from hashlib import sha256
import json
import os

from EA.Tests.OfflineSymbolSpecification import specification as S
from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, canonical_json, whole

MAX_AGE_S = 3
KIND = 'tickframe-symbol-specification-week-v1'
EVENT_NAMES = ('entity', 'account', 'offset', 'calendar', 'field', 'session', 'maintenance',
               'midnight', 'swap', 'query')
FIELDS = {
    'entity': ('at_s', 'name', 'terms'),
    'account': ('at_s', 'mode', 'opposite_position'),
    'offset': ('at_s', 'observed_s', 'local_s', 'server_s', 'advertised_s'),
    'calendar': ('at_s', 'observed_s', 'day'),
    'field': ('at_s', 'observed_s', 'symbol', 'field', 'availability', 'source', 'value'),
    'session': ('at_s', 'observed_s', 'symbol', 'day', 'kind', 'source', 'open_minute',
                'close_minute'),
    'maintenance': ('at_s', 'observed_s', 'symbol', 'day'),
    'midnight': ('at_s', 'observed_s', 'day', 'source'),
    'swap': ('at_s', 'symbol', 'day', 'long_cents', 'short_cents'),
    'query': ('at_s', 'symbol'),
}
INTEGER_FIELDS = {
    'entity': ('at_s',),
    'account': ('at_s',),
    'offset': ('at_s', 'observed_s', 'local_s', 'server_s'),
    'calendar': ('at_s', 'observed_s'),
    'field': ('at_s', 'observed_s'),
    'session': ('at_s', 'observed_s', 'open_minute', 'close_minute'),
    'maintenance': ('at_s', 'observed_s'),
    'midnight': ('at_s', 'observed_s'),
    'swap': ('at_s', 'long_cents', 'short_cents'),
    'query': ('at_s',),
}
STRING_FIELDS = {
    'entity': ('name', 'terms'),
    'account': ('mode', 'opposite_position'),
    'calendar': ('day',),
    'field': ('symbol', 'field', 'availability', 'source'),
    'session': ('symbol', 'day', 'kind', 'source'),
    'maintenance': ('symbol', 'day'),
    'midnight': ('day', 'source'),
    'swap': ('symbol', 'day'),
    'query': ('symbol',),
}
# Outcomes that record nothing: a shape failure, an age failure, or a claim the reducer refuses to
# treat as evidence at all. Everything else moves the book to exactly the value that was read.
UNCHANGED = frozenset((
    'entity_invalid', 'account_mode_invalid', 'offset_invalid', 'offset_stale',
    'offset_from_the_future', 'calendar_invalid', 'calendar_before_offset_proved',
    'calendar_stale', 'calendar_from_the_future', 'field_invalid', 'field_stale',
    'field_from_the_future', 'session_invalid', 'session_stale', 'session_from_the_future',
    'maintenance_invalid', 'maintenance_stale', 'maintenance_from_the_future', 'midnight_invalid',
    'midnight_before_offset_proved', 'midnight_stale', 'midnight_from_the_future',
    'midnight_day_out_of_order', 'midnight_outside_the_window', 'swap_invalid', 'symbol_unknown',
    'swap_rollover_is_not_a_midnight', 'reopening_is_not_a_daily_reset',
    'advertised_midnight_is_not_observed',
))
ANCHOR_KEYS = {'instruments', 'families', 'fields', 'trade_modes', 'availability', 'sources',
               'session_kinds', 'days', 'account_modes', 'permissions', 'terms',
               'midnight_sources', 'reasons', 'lot_e6', 'day_s', 'minutes_of_day', 'day_zero_s',
               'offset_s', 'spec_max_age_s', 'calendar_max_age_s', 'offset_max_age_s',
               'midnight_max_age_s', 'midnight_window_s', 'opened_at_s', 'midnight_at_s'}


def _digest(payload: bytes) -> str:
    return sha256(payload).hexdigest()


def _integer(value) -> bool:
    """A whole number, and never a bool: `True` is not a fixture second or amount."""
    return type(value) is int


def _state(book: S.SpecificationBook) -> str:
    """One digest over everything a refused reading must leave untouched.

    Counters and refusal rows are deliberately outside it: counting a refusal is the whole point of
    refusing it. What must not move is any evidence the reducer would later rely on.
    """
    return _digest(canonical_json(dict(
        entity=book.entity, account=book.account, offset=book.offset, calendar=book.calendar,
        day=book.day,
        fields={k: v for k, v in sorted(book.fields.items())},
        sessions={k: {f'{d}:{n}': e for (d, n), e in sorted(v.items())}
                  for k, v in sorted(book.sessions.items())},
        maintenance={k: sorted(v) for k, v in sorted(book.maintenance.items())},
        swaps=book.swaps, evidence=book.evidence)))


def event(row: dict, opened_s: int):
    """Validate and type one supplied journal row."""
    if not isinstance(row, dict) or set(row) != {'name', 'data'}:
        raise InvalidCheckpoint('Every journal event names its kind and its supplied facts.')
    name = row['name']
    if name not in EVENT_NAMES:
        raise InvalidCheckpoint('Not a recorded specification event.')
    d = row['data']
    if not isinstance(d, dict) or set(d) != set(FIELDS[name]):
        raise InvalidCheckpoint('A recorded event supplies exactly the facts its kind names.')
    for key in INTEGER_FIELDS[name]:
        if not _integer(d[key]):
            raise InvalidCheckpoint('Every supplied second, minute and charge is a whole number.')
    for key in STRING_FIELDS.get(name, ()):
        if not isinstance(d[key], str):
            raise InvalidCheckpoint('Every supplied name is a string.')
    if name == 'offset' and d['advertised_s'] is not None and not _integer(d['advertised_s']):
        raise InvalidCheckpoint('An advertised offset is a whole number of seconds or absent.')
    if not whole(d['at_s'], 1):
        raise InvalidCheckpoint('An observation needs a whole positive second.')
    if d['at_s'] < opened_s:
        raise InvalidCheckpoint('An event cannot precede the week opening.')
    if name == 'entity':
        return S.Event(d['at_s'], S.Entity(d['at_s'], d['name'], d['terms']))
    if name == 'account':
        return S.Event(d['at_s'], S.AccountMode(d['at_s'], d['mode'], d['opposite_position']))
    if name == 'offset':
        return S.Event(d['at_s'], S.ServerOffset(d['at_s'], d['observed_s'], d['local_s'],
                                                 d['server_s'], d['advertised_s']))
    if name == 'calendar':
        return S.Event(d['at_s'], S.CalendarRead(d['at_s'], d['observed_s'], d['day']))
    if name == 'field':
        return S.Event(d['at_s'], S.SpecField(d['at_s'], d['observed_s'], d['symbol'], d['field'],
                                              d['availability'], d['source'], d['value']))
    if name == 'session':
        return S.Event(d['at_s'], S.Session(d['at_s'], d['observed_s'], d['symbol'], d['day'],
                                            d['kind'], d['source'], d['open_minute'],
                                            d['close_minute']))
    if name == 'maintenance':
        return S.Event(d['at_s'], S.Maintenance(d['at_s'], d['observed_s'], d['symbol'], d['day']))
    if name == 'midnight':
        return S.Event(d['at_s'], S.Midnight(d['at_s'], d['observed_s'], d['day'], d['source']))
    if name == 'swap':
        return S.Event(d['at_s'], S.SwapRollover(d['at_s'], d['symbol'], d['day'],
                                                 d['long_cents'], d['short_cents']))
    return S.Event(d['at_s'], S.ScopeQuery(d['at_s'], d['symbol']))


def anchor(rows: list[dict]) -> S.SpecificationBook:
    """Replay the supplied facts once through the specification reducer, verifying every step."""
    if not rows or rows[0]['name'] != 'anchor':
        raise InvalidCheckpoint('The specification week opens with its supplied anchor facts.')
    head = rows[0]['data']
    if not isinstance(head, dict) or set(head) != ANCHOR_KEYS:
        raise InvalidCheckpoint('The anchor names every control fact exactly once.')
    if tuple(head['instruments']) != S.INSTRUMENTS:
        raise InvalidCheckpoint('The anchor restates the ten canonical instruments in order.')
    if head['families'] != {k: list(v) for k, v in S.FAMILIES.items()}:
        raise InvalidCheckpoint('The anchor restates the instrument families.')
    if tuple(head['fields']) != S.FIELDS:
        raise InvalidCheckpoint('The anchor restates the specification fields it is replayed under.')
    if tuple(head['days']) != S.DAYS or tuple(head['reasons']) != S.REASONS:
        raise InvalidCheckpoint('The anchor restates the weekdays and the blocking reasons.')
    if (tuple(head['trade_modes']) != S.TRADE_MODES
            or tuple(head['availability']) != S.AVAILABILITY
            or tuple(head['sources']) != S.SOURCES
            or tuple(head['session_kinds']) != S.SESSION_KINDS
            or tuple(head['account_modes']) != S.ACCOUNT_MODES
            or tuple(head['permissions']) != S.PERMISSIONS
            or tuple(head['terms']) != S.TERMS
            or tuple(head['midnight_sources']) != S.MIDNIGHT_SOURCES):
        raise InvalidCheckpoint('The anchor restates every vocabulary the reducer accepts.')
    if head['lot_e6'] != S.LOT_E6 or head['day_s'] != S.DAY_S \
            or head['minutes_of_day'] != S.MINUTES_OF_DAY:
        raise InvalidCheckpoint('Not a tickframe symbol-specification anchor.')
    if head['day_zero_s'] != 0:
        raise InvalidCheckpoint('The anchor restates the weekday convention the week derives from.')
    if (head['spec_max_age_s'] != S.SPEC_MAX_AGE_S
            or head['calendar_max_age_s'] != S.CALENDAR_MAX_AGE_S
            or head['offset_max_age_s'] != S.OFFSET_MAX_AGE_S
            or head['midnight_max_age_s'] != S.MIDNIGHT_MAX_AGE_S
            or head['midnight_window_s'] != S.MIDNIGHT_WINDOW_S):
        raise InvalidCheckpoint('The anchor restates the four freshness windows it is replayed '
                                'under.')
    opened_s = head['opened_at_s']
    if not whole(opened_s, 1):
        raise InvalidCheckpoint('The week opens at a whole positive second.')
    if head['midnight_at_s'] != opened_s + 900:
        raise InvalidCheckpoint('The anchor restates the one broker midnight the week observes.')
    if len(rows) < 2:
        raise InvalidCheckpoint('The specification week records at least one observation.')
    book = S.SpecificationBook(day_zero_s=head['day_zero_s'])
    for row in rows[1:]:
        ev = event(row, opened_s)
        d = row['data']
        before = _state(book)
        day_before = book.day
        outcome = book.observe(ev)
        if outcome in UNCHANGED:
            if _state(book) != before:
                raise InvalidCheckpoint('A refused reading must record nothing at all.')
        if outcome == 'offset_proved':
            if book.offset['state'] != 'proved' or book.day is None:
                raise InvalidCheckpoint('A proved offset must also prove a weekday.')
            if book.offset['seconds'] != d['server_s'] - d['local_s']:
                raise InvalidCheckpoint('A proved offset is the measured pair, never the '
                                        'advertised figure.')
        elif outcome == 'offset_disputed':
            if book.offset['state'] != 'disputed' or book.day is not None:
                raise InvalidCheckpoint('A disputed offset must withdraw the derived weekday.')
        elif outcome == 'midnight_proved':
            if book.day != d['day'] or book.day == day_before:
                raise InvalidCheckpoint('A proved midnight advances the day by exactly one.')
            if S.DAY_OF[book.day] != (S.DAY_OF[day_before] + 1) % 7:
                raise InvalidCheckpoint('A proved midnight names the next weekday.')
        elif outcome == 'swap_recorded' and book.day != day_before:
            raise InvalidCheckpoint('A swap rollover must never advance the server day.')
        elif outcome == 'field_recorded':
            entry = book.fields[d['symbol']][d['field']]
            if entry['value'] != d['value'] or entry['source'] != 'observed':
                raise InvalidCheckpoint('A recorded field holds the supplied value as observed.')
        elif outcome == 'field_advertised_only':
            entry = book.fields[d['symbol']][d['field']]
            if entry['source'] != 'advertised':
                raise InvalidCheckpoint('An advertised field is recorded as advertised.')
        elif outcome == 'session_recorded':
            entry = book.sessions[d['symbol']][(d['day'], d['kind'])]
            if entry['source'] != 'observed':
                raise InvalidCheckpoint('A recorded session is recorded as observed.')
        elif outcome == 'symbol_in_scope':
            if book.blocking(d['symbol'], d['at_s']) \
                    or book.session_state(d['symbol'], d['at_s']) != 'open':
                raise InvalidCheckpoint('An in-scope instrument has no blocking reason and an open '
                                        'session.')
        elif outcome == 'symbol_out_of_scope':
            if not book.blocking(d['symbol'], d['at_s']):
                raise InvalidCheckpoint('An out-of-scope instrument names at least one reason.')
        if book.counts['in_scope'] + book.counts['out_of_scope'] != book.counts['queries']:
            raise InvalidCheckpoint('Every judged instrument is either in scope or out of it.')
        if book.day is not None and book.day not in S.DAYS:
            raise InvalidCheckpoint('The proved day is always one of the seven weekdays.')
        if book.offset['state'] != 'proved' and book.day is not None:
            raise InvalidCheckpoint('A weekday is only ever derived from a proved offset.')
        if set(book.fields) != set(S.INSTRUMENTS) or set(book.sessions) != set(S.INSTRUMENTS):
            raise InvalidCheckpoint('Only a canonical instrument can hold evidence.')
    if book.offset['state'] == 'proved' and book.offset['seconds'] != head['offset_s']:
        raise InvalidCheckpoint('The anchor restates the server offset the week proves.')
    return book


def proof_rows(book: S.SpecificationBook) -> list[dict]:
    """The review rows a separate process must reproduce exactly, tagged by `row`."""
    view = book.review()
    rows = [dict(row='account', at_s=view['at_s'], day=view['day'],
                 derived_day=view['derived_day'], minute_of_day=view['minute_of_day'],
                 entity=view['entity'], account=view['account'], offset=view['offset'],
                 calendar=view['calendar'], status=view['status']),
            dict(row='counts', counts=view['counts'])]
    for instrument in view['instruments']:
        rows.append(dict(row='instrument', **instrument))
    for index, entry in enumerate(view['swaps']):
        rows.append(dict(row='swap', seq=index, **entry))
    for entry in view['evidence']:
        rows.append(dict(row='evidence', **entry))
    for index, refusal in enumerate(view['refusals']):
        rows.append(dict(row='refusal', seq=index, **refusal))
    return rows


def consolidated(book: S.SpecificationBook, rows: list[dict]) -> tuple[dict, list[dict]]:
    facts = dict(kind=KIND, version=1, events=len(rows), instruments=list(S.INSTRUMENTS),
                 families={k: list(v) for k, v in S.FAMILIES.items()}, fields=list(S.FIELDS),
                 days=list(S.DAYS), reasons=list(S.REASONS), lot_e6=S.LOT_E6, day_s=S.DAY_S,
                 day_zero_s=book.day_zero_s,
                 windows=dict(spec=S.SPEC_MAX_AGE_S, calendar=S.CALENDAR_MAX_AGE_S,
                              offset=S.OFFSET_MAX_AGE_S, midnight=S.MIDNIGHT_MAX_AGE_S))
    return facts, proof_rows(book)


def load(path: str) -> tuple[S.SpecificationBook, dict, list[dict]]:
    """Re-open the journal in a fresh process, refusing tampered, stale or unknown facts."""
    try:
        with open(path, encoding='utf-8') as f:
            payload = json.load(f)
    except OSError as exc:
        raise InvalidCheckpoint(f'Cannot read specification journal {path!r}.') from exc
    except ValueError as exc:
        raise InvalidCheckpoint('The specification journal is not valid JSON.') from exc
    if not isinstance(payload, dict) or set(payload) != {'meta', 'rows'}:
        raise InvalidCheckpoint('A specification journal holds its meta line and its rows.')
    meta = payload['meta']
    if not isinstance(meta, dict):
        raise InvalidCheckpoint('The specification meta line must be an object.')
    if set(meta) != {'kind', 'version', 'events', 'rows', 'tail', 'head', 'parent', 'written_s'}:
        raise InvalidCheckpoint('The specification meta line names every control field.')
    if meta['kind'] != KIND:
        raise InvalidCheckpoint('Not a symbol-specification week journal.')
    if not whole(meta['version'], 1):
        raise InvalidCheckpoint('The journal version is a positive integer.')
    if not whole(meta['events'], 2):
        raise InvalidCheckpoint('The specification week records its anchor facts and an '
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
        raise InvalidCheckpoint('The specification journal is stale; re-run the fixture in one '
                                'sitting.')
    events, review = rows[:meta['events']], rows[meta['events']:]
    if not all(isinstance(r, dict) for r in events + review):
        raise InvalidCheckpoint('Every journal row must be an object.')
    if _digest(canonical_json(events)) != meta['head']:
        raise InvalidCheckpoint('The specification week digest does not match its events.')
    if not review or _digest(canonical_json(review)) != meta['tail']:
        raise InvalidCheckpoint('The specification review digest does not match its rows.')
    if _digest(canonical_json(dict(head=meta['head'], tail=meta['tail'], events=meta['events'],
                                   rows=meta['rows']))) != meta['parent']:
        raise InvalidCheckpoint('The journal parent does not match its own contents.')
    try:
        book = anchor(events)
    except InvalidCheckpoint:
        raise
    except (TypeError, ValueError, KeyError, AttributeError) as exc:
        raise InvalidCheckpoint('The specification week cannot be re-opened from its journal.') from exc
    facts, rows_out = consolidated(book, events)
    if rows_out != review:
        raise InvalidCheckpoint('Replaying the journal gives a different specification review.')
    return book, facts, rows_out


def write(path: str, rows: list[dict]) -> tuple[S.SpecificationBook, dict, list[dict]]:
    """Run the supplied specification week once, then save its events, facts and review rows."""
    book = anchor(rows)
    facts, review = consolidated(book, rows)
    events = list(rows)
    head, tail = _digest(canonical_json(events)), _digest(canonical_json(review))
    payload = dict(meta=dict(kind=KIND, version=1, events=len(events), rows=len(review),
                             head=head, tail=tail,
                             parent=_digest(canonical_json(dict(head=head, tail=tail,
                                                                events=len(events),
                                                                rows=len(review)))),
                             written_s=datetime.now(timezone.utc).timestamp()),
                   rows=events + list(review))
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(payload, f, indent=2, sort_keys=True)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    return book, facts, review


def reopen(path: str, *, fault: bool = False) -> dict:
    """Reload a written journal as a separate process would, proving no silent change."""
    book, _, rows = load(path)
    view = book.review(fault=fault)
    if rows != proof_rows(book):
        raise InvalidCheckpoint('The re-opened review differs from the stored proof rows.')
    return dict(kind='separate-process-reopen',
                reopened_at_s=datetime.now(timezone.utc).timestamp(), fresh=True,
                day=view['day'], derived_day=view['derived_day'],
                minute_of_day=view['minute_of_day'], entity=view['entity'],
                account=view['account'], offset=view['offset'], calendar=view['calendar'],
                in_scope=[i['symbol'] for i in view['instruments'] if i['in_scope']],
                counts=view['counts'], status=view['status'])
