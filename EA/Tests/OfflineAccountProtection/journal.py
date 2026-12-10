"""Append-only journal of the synthetic protection week, with tamper-evident re-open proof."""

from datetime import datetime, timezone
from hashlib import sha256
import json
import os

from EA.Tests.OfflineAccountProtection.protection import (
    AccountMode, Capital, Dependency, ProtectionBook, Snapshot, Startup,
)
from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, canonical_json, whole
from EA.Tests.OfflineSafetyGates.gates import Event, Feed, Intent, Quote
from EA.Tests.OfflineSafetyGates.journal import (
    _event as base_event, _week, consolidated as base_consolidated,
)

MAX_AGE_S = 3
KIND = 'tickframe-account-protection-week-v1'
BASE_NAMES = ('clock', 'resync', 'feed', 'quote', 'mark', 'permission', 'config', 'audit',
              'backup', 'restore', 'new_day', 'intensity', 'intent')
NEW_NAMES = ('startup', 'capital', 'account_mode', 'dependency', 'snapshot')
EVENT_NAMES = BASE_NAMES + NEW_NAMES
NEW_FIELDS = {
    'startup': ('at_s', 'kind'), 'capital': ('at_s', 'kind', 'cents'),
    'account_mode': ('at_s', 'account', 'opposite'),
    'dependency': ('at_s', 'name', 'state'), 'snapshot': ('at_s', 'cents', 'source'),
}
NEW_INT_FIELDS = {'startup': ('at_s',), 'capital': ('at_s', 'cents'),
                  'account_mode': ('at_s',), 'dependency': ('at_s',), 'snapshot': ('at_s', 'cents')}
STARTUP_KINDS = ('install', 'restart')
CAPITAL_KINDS = ('deposit', 'withdrawal')
ACCOUNT_MODES = ('hedging', 'netting', 'unknown')
OPPOSITE = ('granted', 'denied', 'unknown')
DEPENDENCIES = ('api', 'ui', 'telegram', 'calendar', 'disk', 'network')
DEPENDENCY_STATES = ('ok', 'impaired', 'unknown')
SNAPSHOT_SOURCES = ('proved', 'derived')


def _digest(payload: bytes) -> str:
    return sha256(payload).hexdigest()


def keys_hash_of(keys) -> str:
    from EA.Tests.OfflineSafetyGates.gates import keys_hash_of as base
    return base(tuple(keys))


def event(row: dict, opened_s: int) -> Event:
    """Validate and type one supplied journal row, inherited or new."""
    if not isinstance(row, dict) or set(row) != {'name', 'data'}:
        raise InvalidCheckpoint('Every journal event names its kind and its supplied facts.')
    name = row['name']
    if name in BASE_NAMES:
        return base_event(row, opened_s)
    if name not in NEW_NAMES:
        raise InvalidCheckpoint('Not a recorded protection event.')
    d = row['data']
    if not isinstance(d, dict) or set(d) != set(NEW_FIELDS[name]):
        raise InvalidCheckpoint('A recorded event supplies exactly the facts its kind names.')
    for key in NEW_INT_FIELDS[name]:
        if not whole(d[key], 1 if key == 'cents' else 0):
            raise InvalidCheckpoint('Every supplied second and amount is a whole number.')
    if d['at_s'] < opened_s:
        raise InvalidCheckpoint('An event cannot precede the week opening.')
    if name == 'startup':
        if d['kind'] not in STARTUP_KINDS:
            raise InvalidCheckpoint('A startup names an install or a restart.')
        return Event(int(d['at_s']), Startup(int(d['at_s']), str(d['kind'])))
    if name == 'capital':
        if d['kind'] not in CAPITAL_KINDS:
            raise InvalidCheckpoint('A capital movement names a deposit or a withdrawal.')
        return Event(int(d['at_s']), Capital(int(d['at_s']), str(d['kind']), int(d['cents'])))
    if name == 'account_mode':
        if d['account'] not in ACCOUNT_MODES or d['opposite'] not in OPPOSITE:
            raise InvalidCheckpoint('An account-mode reading names a known mode and permission.')
        return Event(int(d['at_s']), AccountMode(int(d['at_s']), str(d['account']),
                                                 str(d['opposite'])))
    if name == 'dependency':
        if d['name'] not in DEPENDENCIES or d['state'] not in DEPENDENCY_STATES:
            raise InvalidCheckpoint('A dependency reading names a known dependency and state.')
        return Event(int(d['at_s']), Dependency(int(d['at_s']), str(d['name']), str(d['state'])))
    if d['source'] not in SNAPSHOT_SOURCES:
        raise InvalidCheckpoint('A snapshot says whether the day start was proved or derived.')
    return Event(int(d['at_s']), Snapshot(int(d['at_s']), int(d['cents']), str(d['source'])))


def anchor(rows: list[dict]) -> ProtectionBook:
    """Replay the supplied facts once through the protection reducer, verifying every step."""
    specs, opened_s, opened_server_s, day_start, target = _week(rows)
    book = ProtectionBook(specs, opened_s, opened_server_s, day_start, target)
    names = {s.symbol for s in specs}
    if len(rows) < 2:
        raise InvalidCheckpoint('The protection week records at least one observation.')
    for row in rows[1:]:
        ev = event(row, opened_s)
        data = ev.data
        if type(data) in (Feed, Quote, Intent) and data.symbol not in names:
            raise InvalidCheckpoint('Every observation names a symbol from the session table.')
        before = (book.day_start, book.target, book.equity, book.peak, book.drawdown)
        outcome = book.observe(ev)
        if outcome == 'capital_movement_rebased' or outcome == 'capital_applied_drawdown_latched':
            moved = (book.day_start, book.target, book.equity, book.peak, book.drawdown)
            if moved == before:
                raise InvalidCheckpoint('An applied capital movement must re-base the day.')
            if book.day_start <= 0 or book.target <= book.day_start:
                raise InvalidCheckpoint('A re-based day must stay positive and keep its target above it.')
            if outcome.endswith('latched') and not book.drawdown:
                raise InvalidCheckpoint('A latched drawdown must be recorded as latched.')
        elif outcome.startswith('capital_') and outcome != 'capital_kind_unknown' \
                and outcome != 'capital_amount_invalid':
            if (book.day_start, book.target, book.equity, book.peak) != before[:4]:
                raise InvalidCheckpoint('A refused capital movement must change nothing.')
            if book.protection_counts['movements_refused'] < 1:
                raise InvalidCheckpoint('A refused capital movement must be counted.')
        elif outcome.startswith('startup_') and book.rearmed:
            raise InvalidCheckpoint('A startup must drop any previous arming.')
        elif outcome == 'startup_across_unproved_day' and book.day_start_proved:
            raise InvalidCheckpoint('A startup across an unproved day must leave the day unproved.')
        elif outcome == 'startup_recovered_same_day' and not book.day_start_proved:
            raise InvalidCheckpoint('A same-day startup keeps the proved day start it recovered.')
        elif outcome == 'account_mode_refused' and book.armed:
            raise InvalidCheckpoint('An unapproved account mode must disarm the week.')
        elif outcome == 'account_mode_approved' and not book.mode_approved_now():
            raise InvalidCheckpoint('An approved mode must clear both mode gates.')
        elif outcome == 'dependency_impaired' and book.armed:
            raise InvalidCheckpoint('An impaired dependency must disarm the week.')
        elif outcome == 'dependency_impaired' and not book.impaired():
            raise InvalidCheckpoint('An impaired dependency must be listed as impaired.')
        elif outcome == 'day_start_snapshot_proved' and not book.day_start_proved:
            raise InvalidCheckpoint('A proved snapshot must prove the day start.')
        elif outcome == 'day_start_derived_not_proved' and book.day_start_proved:
            raise InvalidCheckpoint('A derived snapshot must leave the day start unproved.')
        elif outcome == 'day_rolled_latches_reset' and book.day_start_proved:
            raise InvalidCheckpoint('A new day must wait for its own proved snapshot.')
        elif outcome == 'intent_armed' and not book.rearmed:
            raise InvalidCheckpoint('An accepted arming must clear the startup suppression.')
    return book


def proof_rows(book: ProtectionBook) -> list[dict]:
    view = book.review()
    rows = [dict(kind='account_mode', account=view['account_mode'], opposite=view['opposite'],
                 approved=view['mode_approved']),
            dict(kind='startup', startup=view['startup'], rearmed=view['rearmed'],
                 day_start_proved=view['day_start_proved'], source=view['day_start_source'],
                 suppressed=view['protection_counts']['entries_suppressed']),
            dict(kind='dependencies', states=view['dependencies'], impaired=view['impaired'],
                 faults=view['protection_counts']['dependency_faults']),
            dict(kind='capital', day_start_cents=view['day_start_cents'],
                 target_cents=view['target_cents'], equity_cents=view['equity_cents'],
                 peak_cents=view['peak_cents'], movements=view['movements'],
                 applied=view['protection_counts']['movements_applied'],
                 refused=view['protection_counts']['movements_refused']),
            dict(kind='latches', day=view['day'], latched_day=view['latched_day'],
                 drawdown=view['drawdown'], target_hit=view['target_hit']),
            dict(kind='gates', codes=view['gates'], status=view['status'],
                 counts=view['counts'], protection_counts=view['protection_counts'])]
    for name in sorted(view['symbols']):
        s = view['symbols'][name]
        rows.append(dict(kind='session', symbol=name, table=s['table_mode'], feed=s['feed_mode'],
                         effective=s['effective_mode'], source=s['session_source'],
                         fresh=s['session_fresh'], quote_fresh=s['quote_fresh'],
                         bid=s['bid'], ask=s['ask'], problem=s['problem']))
    return rows


def consolidated(book: ProtectionBook, rows: list[dict]) -> tuple[dict, list[dict]]:
    facts, _ = base_consolidated(book, rows)
    facts['account_mode'] = book.account_mode
    facts['opposite'] = book.opposite
    return facts, proof_rows(book)


def load(path: str) -> tuple[ProtectionBook, dict, list[dict]]:
    """Re-open the journal in a fresh process, refusing tampered, stale or unknown facts."""
    try:
        with open(path, encoding='utf-8') as f:
            payload = json.load(f)
    except OSError as exc:
        raise InvalidCheckpoint(f'Cannot read protection journal {path!r}.') from exc
    except ValueError as exc:
        raise InvalidCheckpoint('The protection journal is not valid JSON.') from exc
    if not isinstance(payload, dict) or set(payload) != {'meta', 'rows'}:
        raise InvalidCheckpoint('A protection journal holds its meta line and its rows.')
    meta = payload['meta']
    if not isinstance(meta, dict):
        raise InvalidCheckpoint('The protection meta line must be an object.')
    if set(meta) != {'kind', 'version', 'events', 'rows', 'tail', 'head', 'parent', 'written_s'}:
        raise InvalidCheckpoint('The protection meta line names every control field.')
    if meta['kind'] != KIND:
        raise InvalidCheckpoint('Not an account-protection week journal.')
    if not whole(meta['version'], 1):
        raise InvalidCheckpoint('The journal version is a positive integer.')
    if not whole(meta['events'], 2):
        raise InvalidCheckpoint('The protection week records its opening facts and an observation.')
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
        raise InvalidCheckpoint('The protection journal is stale; re-run the fixture in one sitting.')
    events, review = rows[:meta['events']], rows[meta['events']:]
    if not all(isinstance(r, dict) for r in events + review):
        raise InvalidCheckpoint('Every journal row must be an object.')
    if _digest(canonical_json(events)) != meta['head']:
        raise InvalidCheckpoint('The protection week digest does not match its events.')
    if not review or _digest(canonical_json(review)) != meta['tail']:
        raise InvalidCheckpoint('The protection review digest does not match its rows.')
    if _digest(canonical_json(dict(head=meta['head'], tail=meta['tail'], events=meta['events'],
                                   rows=meta['rows']))) != meta['parent']:
        raise InvalidCheckpoint('The journal parent does not match its own contents.')
    try:
        book = anchor(events)
    except InvalidCheckpoint:
        raise
    except (TypeError, ValueError, KeyError, AttributeError) as exc:
        raise InvalidCheckpoint('The protection week cannot be re-opened from its journal.') from exc
    facts, rows_out = consolidated(book, events)
    if rows_out != review:
        raise InvalidCheckpoint('Replaying the journal gives a different protection review.')
    return book, facts, rows_out


def write(path: str, rows: list[dict]) -> tuple[ProtectionBook, dict, list[dict]]:
    """Run the supplied protection week once, then save its events, facts and review rows."""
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
                account_mode=view['account_mode'], mode_approved=view['mode_approved'],
                startup=view['startup'], rearmed=view['rearmed'],
                day_start_proved=view['day_start_proved'], impaired=view['impaired'],
                latched_day=view['latched_day'], drawdown=view['drawdown'],
                target_hit=view['target_hit'], equity_cents=view['equity_cents'],
                gates=view['gates'], status=view['status'],
                protection_counts=view['protection_counts'])
