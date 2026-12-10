"""Append-only journal of the synthetic gate week, with tamper-evident re-open proof."""

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
import os

from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, canonical_json, whole
from EA.Tests.OfflineSafetyGates.gates import (
    Audit, Backup, Clock, Config, Event, Feed, GateBook, Intent, Intensity, Mark, NewDay,
    Permission, Quote, Resync, Restore, SessionSpec, Window,
)
from EA.Tests.OfflineWeekendEligibility.weekend_fixture import Mode

MAX_AGE_S = 3


def _digest(payload: bytes) -> str:
    return sha256(payload).hexdigest()


KIND = 'tickframe-safety-gate-week-v1'
SPECS, OPENED, EQUITY, TARGET = 'specs', 'week_opened', 'day_start_equity', 'target_equity'
HEAD_KEYS = {SPECS, OPENED, EQUITY, TARGET}
EVENT_NAMES = ('clock', 'resync', 'feed', 'quote', 'mark', 'permission', 'config', 'audit',
               'backup', 'restore', 'new_day', 'intensity', 'intent')
TYPES = dict(clock=Clock, resync=Resync, feed=Feed, quote=Quote, mark=Mark, permission=Permission,
             config=Config, audit=Audit, backup=Backup, restore=Restore, new_day=NewDay,
             intensity=Intensity, intent=Intent)
MODES = tuple(m.value for m in Mode)
INTENT_KINDS = ('entry_eval', 'close_eval', 'stop_amend_eval', 'arm', 'send')
FIELDS = {
    'clock': ('at_s', 'server_s'), 'resync': ('at_s', 'server_s'),
    'feed': ('at_s', 'symbol', 'mode'), 'quote': ('at_s', 'symbol', 'bid', 'ask'),
    'mark': ('at_s', 'equity_cents'), 'permission': ('at_s', 'state'),
    'config': ('at_s', 'keys', 'keys_hash'), 'audit': ('at_s', 'day', 'digest'),
    'backup': ('at_s',), 'restore': ('at_s', 'day', 'digest'), 'new_day': ('at_s', 'day'),
    'intensity': ('at_s', 'level'), 'intent': ('at_s', 'kind', 'symbol'),
}
INT_FIELDS = {
    'clock': ('at_s', 'server_s'), 'resync': ('at_s', 'server_s'),
    'feed': ('at_s',), 'quote': ('at_s', 'bid', 'ask'), 'mark': ('at_s', 'equity_cents'),
    'permission': ('at_s',), 'config': ('at_s',), 'audit': ('at_s', 'day'),
    'backup': ('at_s',), 'restore': ('at_s', 'day'), 'new_day': ('at_s', 'day'),
    'intensity': ('at_s', 'level'), 'intent': ('at_s',),
}


def _rows_are(rows: object) -> bool:
    return isinstance(rows, list) and all(isinstance(r, dict) for r in rows)


def _week(rows: list[dict]) -> tuple[list[SessionSpec], int, int, int, int]:
    """Session table, opening fixture/server second, day-start equity and the day target."""
    if not _rows_are(rows) or not rows:
        raise InvalidCheckpoint('A gate week needs its opening facts first.')
    head = rows[0]
    if set(head) != {'name', 'data'} or head['name'] != 'anchor':
        raise InvalidCheckpoint('The gate journal must open with its supplied week facts.')
    facts = head['data']
    if not isinstance(facts, dict) or set(facts) != HEAD_KEYS:
        raise InvalidCheckpoint('The opening facts must supply the table, the week, equity and the target.')
    specs = []
    for row in facts[SPECS]:
        if not isinstance(row, dict) or set(row) != {'symbol', 'weekdays', 'windows', 'offset_min'}:
            raise InvalidCheckpoint('Every session row names a symbol, its weekdays, windows and offset.')
        weekdays = tuple(row['weekdays'])
        if (not isinstance(row['weekdays'], list) or not weekdays
                or not all(whole(w, 0, 6) for w in weekdays) or len(set(weekdays)) != len(weekdays)):
            raise InvalidCheckpoint('Session weekdays must be distinct supplied days 0..6.')
        windows = []
        for w in row['windows']:
            if not isinstance(w, dict) or set(w) != {'start_s', 'end_s'}:
                raise InvalidCheckpoint('Every session window gives its start and end seconds.')
            if not (whole(w['start_s'], 0) and whole(w['end_s'], 1, 86_400)):
                raise InvalidCheckpoint('Session window bounds must be whole seconds inside a day.')
            windows.append(Window(int(w['start_s']), int(w['end_s'])))
        if not windows:
            raise InvalidCheckpoint('A symbol with no window can never be evaluated.')
        if any(w.end_s <= w.start_s for w in windows):
            raise InvalidCheckpoint('A session window must end after it starts.')
        if not whole(row['offset_min'], -840, 840):
            raise InvalidCheckpoint('A server offset is whole minutes inside +/-14 hours.')
        specs.append(SessionSpec(str(row['symbol']), weekdays, tuple(windows), int(row['offset_min'])))
    if not specs or len({s.symbol for s in specs}) != len(specs):
        raise InvalidCheckpoint('The session table names at least one symbol, each once.')
    opened = facts[OPENED]
    if not isinstance(opened, dict) or set(opened) != {'at_s', 'server_s'}:
        raise InvalidCheckpoint('The week opening states the fixture second and the server second.')
    if not (whole(opened['at_s']) and whole(opened['server_s'])):
        raise InvalidCheckpoint('The week opening times must be whole seconds.')
    if not whole(facts[EQUITY], 1) or not whole(facts[TARGET], 1):
        raise InvalidCheckpoint('Equity and the day target must be positive whole cents.')
    if facts[TARGET] <= facts[EQUITY]:
        raise InvalidCheckpoint('The day target must sit above day-start equity.')
    return (specs, int(opened['at_s']), int(opened['server_s']),
            int(facts[EQUITY]), int(facts[TARGET]))


def _event(row: dict, opened_s: int) -> Event:
    """Validate and type one supplied journal row."""
    if not isinstance(row, dict) or set(row) != {'name', 'data'}:
        raise InvalidCheckpoint('Every journal event names its kind and its supplied facts.')
    name = row['name']
    if name not in EVENT_NAMES:
        raise InvalidCheckpoint('Not a recorded gate event.')
    d = row['data']
    if not isinstance(d, dict) or set(d) != set(FIELDS[name]):
        raise InvalidCheckpoint('A recorded event supplies exactly the facts its kind names.')
    for key in INT_FIELDS[name]:
        if not whole(d[key]):
            raise InvalidCheckpoint('Every supplied second and amount is a whole number.')
    if d['at_s'] < opened_s:
        raise InvalidCheckpoint('An event cannot precede the week opening.')
    for key in ('bid', 'ask', 'equity_cents', 'server_s'):
        if key in d and not whole(d[key], 1 if key != 'server_s' else 0):
            raise InvalidCheckpoint('Supplied prices and equity are positive whole cents.')
    if name == 'quote' and d['bid'] >= d['ask']:
        raise InvalidCheckpoint('A quote must ask more than it bids.')
    if name == 'feed' and d['mode'] not in MODES:
        raise InvalidCheckpoint('A feed observation names a known session mode.')
    if name == 'permission' and d['state'] not in ('present', 'absent', 'revoked'):
        raise InvalidCheckpoint('A permission observation names present, absent or revoked.')
    if name == 'config':
        if not isinstance(d['keys'], list) or not all(isinstance(k, str) for k in d['keys']):
            raise InvalidCheckpoint('Config keys are supplied as distinct strings.')
        if not isinstance(d['keys_hash'], str):
            raise InvalidCheckpoint('A config check supplies the key hash it claims.')
    if name in ('audit', 'restore') and not isinstance(d['digest'], str):
        raise InvalidCheckpoint('An audit or restore row supplies a digest string.')
    if name == 'audit' and len(d['digest']) != 16:
        raise InvalidCheckpoint('An audit digest is sixteen characters.')
    if name == 'intensity' and not whole(d['level'], 0):
        raise InvalidCheckpoint('An intensity level is a whole number from zero.')
    if name == 'intent' and d['kind'] not in INTENT_KINDS:
        raise InvalidCheckpoint('An intent names a known hypothetical kind.')
    typed = TYPES[name]
    fields = {key: d[key] for key in FIELDS[name] if key != 'at_s'}
    if name == 'feed':
        fields['mode'] = Mode(fields['mode'])
    if name == 'config':
        fields['keys'] = tuple(fields['keys'])
    return Event(int(d['at_s']), typed(at_s=int(d['at_s']), **fields))


def _anchor(rows: list[dict]) -> GateBook:
    """Replay the supplied facts once, verifying every step as it goes."""
    specs, opened_s, opened_server_s, day_start, target = _week(rows)
    book = GateBook(tuple(specs), opened_s, opened_server_s, day_start, target)
    names = {s.symbol for s in specs}
    if len(rows) < 2:
        raise InvalidCheckpoint('The gate week records at least one observation.')
    for row in rows[1:]:
        event = _event(row, opened_s)
        data = event.data
        if type(data) in (Feed, Quote, Intent) and data.symbol not in names:
            raise InvalidCheckpoint('Every observation names a symbol from the session table.')
        outcome = book.observe(event)
        if outcome == 'clock_unsound' and book.clock_sound:
            raise InvalidCheckpoint('An unsound clock reading must mark the week unsound.')
        elif outcome == 'clock_observed' and book.server_s != data.server_s:
            raise InvalidCheckpoint('An accepted clock observation must set the server second.')
        elif outcome == 'clock_reobserved' and book.server_s != data.server_s:
            raise InvalidCheckpoint('A repeated server second must leave the clock where it was.')
        elif outcome == 'clock_resynced' and not book.clock_sound:
            raise InvalidCheckpoint('An accepted resync must make the clock sound again.')
        elif outcome == 'resync_not_needed' and not book.clock_sound:
            raise InvalidCheckpoint('A resync is only unnecessary while the clock is sound.')
        elif outcome == 'feed_observed' and book.symbols[data.symbol].feed_s != data.at_s:
            raise InvalidCheckpoint('An accepted feed observation must name the symbol and second.')
        elif outcome == 'feed_not_matched' and data.symbol in names:
            raise InvalidCheckpoint('A matched symbol cannot be refused as unmatched.')
        elif outcome == 'quote_observed' and not book.quote_fresh(data.symbol):
            raise InvalidCheckpoint('An accepted quote must be current for its symbol.')
        elif outcome in ('quote_refused_session', 'quote_refused_clock') \
                and book.symbols[data.symbol].quote_s == data.at_s:
            raise InvalidCheckpoint('A refused quote must not become current evidence.')
        elif outcome == 'quote_refused_clock' and book.clock_sound:
            raise InvalidCheckpoint('A quote is only refused for the clock while it is unsound.')
        elif outcome == 'equity_mark_before_day_roll' and book.latched_day == book._day(book.server_s):
            raise InvalidCheckpoint('A mark is only refused before the latched day catches up.')
        elif outcome == 'daily_drawdown_latched' and not book.drawdown:
            raise InvalidCheckpoint('A latched drawdown must be recorded as latched.')
        elif outcome == 'daily_target_latched' and not book.target_hit:
            raise InvalidCheckpoint('A latched target must be recorded as latched.')
        elif outcome == 'permission_revoked_disarmed' and book.armed:
            raise InvalidCheckpoint('Revoking the arming permission must disarm the week.')
        elif outcome == 'config_verified' and not book.config_ok:
            raise InvalidCheckpoint('A verified config bundle must leave the config gate clear.')
        elif outcome.startswith('config_') and outcome != 'config_verified' and book.config_ok:
            raise InvalidCheckpoint('An invalid config bundle must keep the config gate closed.')
        elif outcome.startswith('config_') and book.config_problem != (
                None if outcome == 'config_verified' else outcome):
            raise InvalidCheckpoint('A config answer must name the problem it recorded.')
        elif outcome == 'audit_observed' and book.audit_days.get(data.day) != data.digest:
            raise InvalidCheckpoint('An audit row must be filed under the day it names.')
        elif outcome == 'backup_refused_clock' and book.clock_sound:
            raise InvalidCheckpoint('A backup is only refused for the clock while it is unsound.')
        elif outcome == 'daily_state_backed_up' and book.latched_day not in book.backups:
            raise InvalidCheckpoint('A backup must be filed under the latched day.')
        elif outcome == 'daily_state_restored' and book.latched_day not in book.backups:
            raise InvalidCheckpoint('A restore needs the backup it claims.')
        elif outcome == 'restore_digest_mismatch' and book.counts.restores_refused < 1:
            raise InvalidCheckpoint('A refused restore must be counted.')
        elif outcome == 'day_rolled_latches_reset' and book.latched_day != data.day:
            raise InvalidCheckpoint('A day roll must adopt the day it names.')
        elif outcome == 'day_boundary_not_reached' and book._day(book.server_s) == data.day:
            raise InvalidCheckpoint('A refused day roll must not have been reached yet.')
        elif outcome == 'cap_override_refused' and book.counts.cap_overrides_refused < 1:
            raise InvalidCheckpoint('A refused cap override must be counted.')
        elif outcome.startswith('intent_') and book.last_intent is None:
            raise InvalidCheckpoint('An intent answer must be recorded for review.')
        elif outcome == 'intent_armed' and not book.armed:
            raise InvalidCheckpoint('An accepted arming intent must leave the week armed.')
        elif outcome == 'intent_refused' and not book.last_intent['gates']:
            raise InvalidCheckpoint('A refused intent must name at least one gate.')
        elif outcome == 'intent_fits_offline_review' and book.last_intent['gates']:
            raise InvalidCheckpoint('A fitting intent must name no gate.')
    return book


def proof_rows(book: GateBook) -> list[dict]:
    v = book.review()
    rows = [dict(kind='clock', sound=v['clock']['sound'], problem=v['clock']['problem'],
                 server_s=v['server_s'], day=v['day'], weekday=v['weekday'],
                 faults=book.counts.clock_faults),
            dict(kind='permission', state=v['permission'], armed=v['armed']),
            dict(kind='config', ok=v['config_ok'], problem=v['config_problem']),
            dict(kind='audit', ok=v['audit_ok'], day=v['latched_day'],
                 days=sorted(book.audit_days), backups=sorted(book.backups)),
            dict(kind='latches', day=v['day'], latched_day=v['latched_day'],
                 drawdown=v['drawdown'], target=v['target_hit'],
                 equity_cents=v['equity_cents'], peak_cents=v['peak_cents'],
                 day_start_cents=v['day_start_cents'], target_cents=v['target_cents'],
                 caps=v['caps']),
            dict(kind='gates', codes=v['gates'], status=v['status'])]
    for name in sorted(v['symbols']):
        s = v['symbols'][name]
        rows.append(dict(kind='session', symbol=name, table=s['table_mode'], feed=s['feed_mode'],
                         effective=s['effective_mode'], source=s['session_source'],
                         fresh=s['session_fresh'], quote_fresh=s['quote_fresh'],
                         bid=s['bid'], ask=s['ask'], problem=s['problem']))
    rows.append(dict(kind='counts', **v['counts']))
    return rows


def consolidated(book: GateBook, rows: list[dict]) -> tuple[dict, list[dict]]:
    """The replayed gate facts plus the review rows they prove."""
    specs, opened_s, opened_server_s, day_start, target = _week(rows)
    return (dict(week_opened=dict(at_s=opened_s, server_s=opened_server_s),
                 day_start_equity_cents=day_start, target_equity_cents=target,
                 symbols=sorted(book.symbols),
                 session_rows=[dict(symbol=s.symbol, weekdays=list(s.weekdays),
                                    windows=[dict(start_s=w.start_s, end_s=w.end_s)
                                             for w in s.windows], offset_min=s.offset_min)
                               for s in specs]),
            proof_rows(book))


def load(path: str) -> tuple[GateBook, dict, list[dict]]:
    """Re-open the journal in a fresh process, refusing tampered, stale or unknown facts."""
    try:
        with open(path, encoding='utf-8') as f:
            payload = json.load(f)
    except OSError as exc:
        raise InvalidCheckpoint(f'Cannot read gate journal {path!r}.') from exc
    except ValueError as exc:
        raise InvalidCheckpoint('The gate journal is not valid JSON.') from exc
    if not isinstance(payload, dict):
        raise InvalidCheckpoint('The gate journal must contain an object.')
    if set(payload) != {'meta', 'rows'}:
        raise InvalidCheckpoint('A gate journal holds its meta line and its rows.')
    meta = payload['meta']
    if not isinstance(meta, dict):
        raise InvalidCheckpoint('The gate meta line must be an object.')
    if set(meta) != {'kind', 'version', 'events', 'rows', 'tail', 'head', 'parent', 'written_s'}:
        raise InvalidCheckpoint('The gate meta line names every control field.')
    if meta['kind'] != KIND:
        raise InvalidCheckpoint('Not a safety-gate week journal.')
    if not whole(meta['version'], 1):
        raise InvalidCheckpoint('The journal version is a positive integer.')
    if not whole(meta['events'], 2):
        raise InvalidCheckpoint('The gate week records its opening facts and an observation.')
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
        raise InvalidCheckpoint('The gate journal is stale; re-run the fixture in one sitting.')
    events = rows[:meta['events']]
    review = rows[meta['events']:]
    if not _rows_are(events) or not _rows_are(review):
        raise InvalidCheckpoint('Every journal row must be an object.')
    if _digest(canonical_json(events)) != meta['head']:
        raise InvalidCheckpoint('The gate week digest does not match its events.')
    if not review or _digest(canonical_json(review)) != meta['tail']:
        raise InvalidCheckpoint('The gate review digest does not match its rows.')
    if _digest(canonical_json(dict(head=meta['head'], tail=meta['tail'], events=meta['events'],
                                   rows=meta['rows']))) != meta['parent']:
        raise InvalidCheckpoint('The journal parent does not match its own contents.')
    try:
        book = _anchor(events)
    except InvalidCheckpoint:
        raise
    except (TypeError, ValueError, KeyError, AttributeError) as exc:
        raise InvalidCheckpoint('The gate week cannot be re-opened from its journal.') from exc
    facts, rows_out = consolidated(book, events)
    if rows_out != review:
        raise InvalidCheckpoint('Replaying the journal gives a different gate review.')
    if facts['symbols'] != sorted(book.symbols):
        raise InvalidCheckpoint('The journal and the replay name different symbols.')
    return book, facts, rows_out


def write(path: str, rows: list[dict]) -> tuple[GateBook, dict, list[dict]]:
    """Run the supplied gate week once, then save its events, facts and review rows."""
    book = _anchor(rows)
    facts, review = consolidated(book, rows)
    events = list(rows)
    head = _digest(canonical_json(events))
    tail = _digest(canonical_json(review))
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
                reopened_at_s=datetime.now(timezone.utc).timestamp(),
                fresh=True, clock_sound=view['clock']['sound'],
                permission=view['permission'], armed=view['armed'],
                latched_day=view['latched_day'], drawdown=view['drawdown'],
                target_hit=view['target_hit'], equity_cents=view['equity_cents'],
                gates=view['gates'], status=view['status'], counts=view['counts'],
                symbols=sorted(view['symbols']))
