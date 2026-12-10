"""Append-only journal of the synthetic micro-account sizing week, with tamper-evident re-open proof.

The row reader validates *shapes and types*; the reducer validates *vocabularies and rules*. That
split is deliberate, so a malformed amount is refused by the reader while an unknown symbol,
currency or correlation group still reaches the reducer and is refused there under its own name.
"""

from datetime import datetime, timezone
from hashlib import sha256
import json
import os

from EA.Tests.OfflineMicroAccountSizing import sizing as S
from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, canonical_json, whole

MAX_AGE_S = 3
KIND = 'tickframe-micro-account-sizing-week-v1'
EVENT_NAMES = ('mark', 'deposit', 'withdrawal', 'carried', 'released', 'close', 'open')
FIELDS = {
    'mark': ('at_s', 'equity_minor'),
    'deposit': ('at_s', 'currency', 'minor'),
    'withdrawal': ('at_s', 'minor'),
    'carried': ('at_s', 'group', 'risk_minor', 'margin_minor'),
    'released': ('at_s', 'group', 'risk_minor', 'margin_minor'),
    'close': ('at_s', 'symbol'),
    'open': ('at_s', 'symbol', 'wanted_e6', 'new_loss_minor', 'margin_minor'),
}
INTEGER_FIELDS = {
    'mark': ('at_s', 'equity_minor'),
    'deposit': ('at_s', 'minor'),
    'withdrawal': ('at_s', 'minor'),
    'carried': ('at_s', 'risk_minor', 'margin_minor'),
    'released': ('at_s', 'risk_minor', 'margin_minor'),
    'close': ('at_s',),
    'open': ('at_s', 'wanted_e6', 'new_loss_minor', 'margin_minor'),
}
STRING_FIELDS = {'deposit': ('currency',), 'carried': ('group',), 'released': ('group',),
                 'close': ('symbol',), 'open': ('symbol',)}


def _digest(payload: bytes) -> str:
    return sha256(payload).hexdigest()


def _integer(value) -> bool:
    """A whole number, and never a bool: `True` is not a fixture amount."""
    return type(value) is int


def event(row: dict, opened_s: int):
    """Validate and type one supplied journal row."""
    if not isinstance(row, dict) or set(row) != {'name', 'data'}:
        raise InvalidCheckpoint('Every journal event names its kind and its supplied facts.')
    name = row['name']
    if name not in EVENT_NAMES:
        raise InvalidCheckpoint('Not a recorded sizing event.')
    d = row['data']
    if not isinstance(d, dict) or set(d) != set(FIELDS[name]):
        raise InvalidCheckpoint('A recorded event supplies exactly the facts its kind names.')
    for key in INTEGER_FIELDS[name]:
        if not _integer(d[key]):
            raise InvalidCheckpoint('Every supplied amount, volume and second is a whole number.')
    for key in STRING_FIELDS.get(name, ()):
        if not isinstance(d[key], str):
            raise InvalidCheckpoint('Every supplied name is a string.')
    if not whole(d['at_s'], 0):
        raise InvalidCheckpoint('An observation needs a whole non-negative second.')
    if d['at_s'] < opened_s:
        raise InvalidCheckpoint('An event cannot precede the week opening.')
    if name == 'mark':
        return S.Event(d['at_s'], S.Mark(d['at_s'], d['equity_minor']))
    if name == 'deposit':
        return S.Event(d['at_s'], S.Deposit(d['at_s'], d['currency'], d['minor']))
    if name == 'withdrawal':
        return S.Event(d['at_s'], S.Withdrawal(d['at_s'], d['minor']))
    if name in ('carried', 'released'):
        fact = S.Carried if name == 'carried' else S.Released
        return S.Event(d['at_s'], fact(d['at_s'], d['group'], d['risk_minor'], d['margin_minor']))
    if name == 'close':
        return S.Event(d['at_s'], S.Close(d['at_s'], d['symbol']))
    return S.Event(d['at_s'], S.Open(d['at_s'], d['symbol'], d['wanted_e6'], d['new_loss_minor'],
                                     d['margin_minor']))


def anchor(rows: list[dict]) -> S.SizingBook:
    """Replay the supplied facts once through the sizing reducer, verifying every step."""
    if not rows or rows[0]['name'] != 'anchor':
        raise InvalidCheckpoint('The sizing week opens with its supplied anchor facts.')
    head = rows[0]['data']
    if set(head) != {'currency', 'equity_minor', 'symbols', 'grids', 'lot_e6', 'caps', 'groups',
                     'opened_at_s'}:
        raise InvalidCheckpoint('The anchor names every control fact exactly once.')
    if head['currency'] != S.ACCOUNT_CURRENCY or head['lot_e6'] != S.LOT_E6:
        raise InvalidCheckpoint('Not a tickframe micro-account anchor.')
    if head['equity_minor'] != S.EQUITY_MINOR:
        raise InvalidCheckpoint('The anchor restates the equity the week is replayed under.')
    if tuple(head['symbols']) != S.SYMBOLS:
        raise InvalidCheckpoint('The anchor restates the supported symbols in order.')
    if head['grids'] != {k: dict(v) for k, v in S.GRIDS.items()}:
        raise InvalidCheckpoint('The anchor restates the volume grids it is replayed under.')
    if head['caps'] != dict(per_position_percent=S.NEW_RISK_PERCENT,
                            aggregate_percent=S.AGGREGATE_RISK_PERCENT,
                            projected_margin_percent=S.PROJECTED_MARGIN_PERCENT,
                            correlated_percent=S.CORRELATED_RISK_PERCENT):
        raise InvalidCheckpoint('The anchor restates the four cap percentages.')
    if head['groups'] != {k: list(v) for k, v in S.CORRELATION_GROUPS.items()}:
        raise InvalidCheckpoint('The anchor restates the correlation groups.')
    opened_s = head['opened_at_s']
    if not whole(opened_s, 1):
        raise InvalidCheckpoint('The week opens at a whole positive second.')
    if len(rows) < 2:
        raise InvalidCheckpoint('The sizing week records at least one observation.')
    book = S.SizingBook()
    for row in rows[1:]:
        ev = event(row, opened_s)
        d = row['data']
        before = (book.equity_minor, dict(book.positions),
                  {g: dict(c) for g, c in book.carried.items()}, book.counts['candidates'],
                  book.counts['fits'], book.counts['refused'])
        outcome = book.observe(ev)
        if outcome == 'candidate_fits':
            position = book.positions.get(d['symbol'])
            if position is None:
                raise InvalidCheckpoint('An accepted candidate must open exactly one position.')
            grid = S.GRIDS[d['symbol']]
            if position['volume_e6'] != S.floor_volume(d['wanted_e6'], grid):
                raise InvalidCheckpoint('An accepted candidate must book the floored volume.')
            if position['volume_e6'] > d['wanted_e6'] or position['volume_e6'] < grid['min_e6']:
                raise InvalidCheckpoint('A volume is only ever rounded down, never up.')
            if position['risk_minor'] != d['new_loss_minor']:
                raise InvalidCheckpoint('A booked risk is the supplied risk, never a re-scaled one.')
            if book.counts['fits'] != before[4] + 1:
                raise InvalidCheckpoint('An accepted candidate must be counted once.')
        elif outcome == 'candidate_refused':
            if book.positions != before[1]:
                raise InvalidCheckpoint('A refused candidate must open no position.')
            if book.counts['refused'] != before[5] + 1:
                raise InvalidCheckpoint('A refused candidate must be counted once.')
        elif outcome == 'position_closed':
            if d['symbol'] in book.positions or d['symbol'] not in before[1]:
                raise InvalidCheckpoint('A close must remove exactly the position it names.')
        elif outcome == 'deposit_applied':
            if book.equity_minor != before[0] + d['minor']:
                raise InvalidCheckpoint('An applied deposit moves equity by exactly its amount.')
        elif outcome == 'withdrawal_applied':
            if book.equity_minor != before[0] - d['minor']:
                raise InvalidCheckpoint('An applied withdrawal moves equity by exactly its amount.')
        elif outcome in ('deposit_currency_not_converted', 'deposit_currency_unknown',
                         'deposit_amount_invalid', 'withdrawal_would_empty_the_account',
                         'withdrawal_amount_invalid', 'mark_invalid', 'symbol_unknown',
                         'invalid_requested_volume', 'invalid_candidate_costs',
                         'close_without_position', 'carry_group_unknown', 'carry_amount_invalid',
                         'release_without_carry'):
            if (book.equity_minor, book.positions, book.carried) != before[:3]:
                raise InvalidCheckpoint('A refused fact must change nothing at all.')
        if book.counts['candidates'] != book.counts['fits'] + book.counts['refused']:
            raise InvalidCheckpoint('Every judged candidate is either accepted or refused.')
        if book.equity_minor <= 0:
            raise InvalidCheckpoint('The fixture account is never empty.')
        if not set(book.over_cap) <= set(book.positions):
            raise InvalidCheckpoint('Only an open position can be over its cap.')
    return book


def proof_rows(book: S.SizingBook) -> list[dict]:
    """The review rows a separate process must reproduce exactly, tagged by `row`."""
    view = book.review()
    rows = [dict(row='account', currency=view['currency'], equity_minor=view['equity_minor'],
                 position_risk_minor=view['position_risk_minor'],
                 carried_risk_minor=view['carried_risk_minor'],
                 existing_risk_minor=view['existing_risk_minor'],
                 used_margin_minor=view['used_margin_minor'],
                 free_risk_minor=view['free_risk_minor'], status=view['status']),
            dict(row='caps', **view['caps']),
            dict(row='over_cap', symbols=view['over_cap']),
            dict(row='counts', counts=view['counts'])]
    for symbol, position in enumerate(view['positions']):
        rows.append(dict(row='position', seq=symbol, **position))
    for group, carried in view['carried'].items():
        rows.append(dict(row='carried', group=group, **carried))
    for entry in view['ledger']:
        rows.append(dict(row='ledger', **entry))
    for index, refusal in enumerate(view['refusals']):
        rows.append(dict(row='refusal', seq=index, **refusal))
    return rows


def consolidated(book: S.SizingBook, rows: list[dict]) -> tuple[dict, list[dict]]:
    facts = dict(kind=KIND, version=1, currency=S.ACCOUNT_CURRENCY, events=len(rows),
                 symbols=list(S.SYMBOLS), groups=list(S.GROUPS),
                 grids={k: dict(v) for k, v in S.GRIDS.items()}, lot_e6=S.LOT_E6,
                 caps=dict(per_position_percent=S.NEW_RISK_PERCENT,
                           aggregate_percent=S.AGGREGATE_RISK_PERCENT,
                           projected_margin_percent=S.PROJECTED_MARGIN_PERCENT,
                           correlated_percent=S.CORRELATED_RISK_PERCENT))
    return facts, proof_rows(book)


def load(path: str) -> tuple[S.SizingBook, dict, list[dict]]:
    """Re-open the journal in a fresh process, refusing tampered, stale or unknown facts."""
    try:
        with open(path, encoding='utf-8') as f:
            payload = json.load(f)
    except OSError as exc:
        raise InvalidCheckpoint(f'Cannot read sizing journal {path!r}.') from exc
    except ValueError as exc:
        raise InvalidCheckpoint('The sizing journal is not valid JSON.') from exc
    if not isinstance(payload, dict) or set(payload) != {'meta', 'rows'}:
        raise InvalidCheckpoint('A sizing journal holds its meta line and its rows.')
    meta = payload['meta']
    if not isinstance(meta, dict):
        raise InvalidCheckpoint('The sizing meta line must be an object.')
    if set(meta) != {'kind', 'version', 'events', 'rows', 'tail', 'head', 'parent', 'written_s'}:
        raise InvalidCheckpoint('The sizing meta line names every control field.')
    if meta['kind'] != KIND:
        raise InvalidCheckpoint('Not a micro-account sizing week journal.')
    if not whole(meta['version'], 1):
        raise InvalidCheckpoint('The journal version is a positive integer.')
    if not whole(meta['events'], 2):
        raise InvalidCheckpoint('The sizing week records its anchor facts and an observation.')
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
        raise InvalidCheckpoint('The sizing journal is stale; re-run the fixture in one sitting.')
    events, review = rows[:meta['events']], rows[meta['events']:]
    if not all(isinstance(r, dict) for r in events + review):
        raise InvalidCheckpoint('Every journal row must be an object.')
    if _digest(canonical_json(events)) != meta['head']:
        raise InvalidCheckpoint('The sizing week digest does not match its events.')
    if not review or _digest(canonical_json(review)) != meta['tail']:
        raise InvalidCheckpoint('The sizing review digest does not match its rows.')
    if _digest(canonical_json(dict(head=meta['head'], tail=meta['tail'], events=meta['events'],
                                   rows=meta['rows']))) != meta['parent']:
        raise InvalidCheckpoint('The journal parent does not match its own contents.')
    try:
        book = anchor(events)
    except InvalidCheckpoint:
        raise
    except (TypeError, ValueError, KeyError, AttributeError) as exc:
        raise InvalidCheckpoint('The sizing week cannot be re-opened from its journal.') from exc
    facts, rows_out = consolidated(book, events)
    if rows_out != review:
        raise InvalidCheckpoint('Replaying the journal gives a different sizing review.')
    return book, facts, rows_out


def write(path: str, rows: list[dict]) -> tuple[S.SizingBook, dict, list[dict]]:
    """Run the supplied sizing week once, then save its events, facts and review rows."""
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
                currency=view['currency'], equity_minor=view['equity_minor'],
                caps=view['caps'], existing_risk_minor=view['existing_risk_minor'],
                used_margin_minor=view['used_margin_minor'],
                free_risk_minor=view['free_risk_minor'], positions=view['positions'],
                over_cap=view['over_cap'], counts=view['counts'], status=view['status'])
