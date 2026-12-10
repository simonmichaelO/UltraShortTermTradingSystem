"""Append-only journal of the synthetic command-channel week, with tamper-evident re-open proof."""

from datetime import datetime, timezone
from hashlib import sha256
import json
import os

from EA.Tests.OfflineCommandChannel import channel as C
from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, canonical_json, whole

MAX_AGE_S = 3
KIND = 'tickframe-command-channel-week-v1'
EVENT_NAMES = ('channel', 'sink', 'restart', 'heartbeat', 'request', 'command', 'reconcile')
FIELDS = {
    'channel': ('at_s', 'state'),
    'sink': ('at_s', 'name', 'state'),
    'restart': ('at_s',),
    'heartbeat': ('at_s', 'age_s'),
    'request': ('at_s', 'kind', 'symbol', 'level', 'reauth'),
    'reconcile': ('at_s', 'confirmed'),
    'command': ('at_s', 'seq', 'kind', 'issued_s', 'account', 'environment', 'schema', 'version',
                'nonce', 'symbol', 'level', 'reauth', 'context', 'mac'),
}
INT_FIELDS = {'channel': ('at_s',), 'sink': ('at_s',), 'restart': ('at_s',),
              'heartbeat': ('at_s', 'age_s'), 'request': ('at_s', 'level'),
              'reconcile': ('at_s',),
              'command': ('at_s', 'seq', 'issued_s', 'version', 'level', 'context')}
SINK_STATES = ('up', 'down')


def _digest(payload: bytes) -> str:
    return sha256(payload).hexdigest()


def event(row: dict, opened_s: int):
    """Validate and type one supplied journal row."""
    if not isinstance(row, dict) or set(row) != {'name', 'data'}:
        raise InvalidCheckpoint('Every journal event names its kind and its supplied facts.')
    name = row['name']
    if name not in EVENT_NAMES:
        raise InvalidCheckpoint('Not a recorded command-channel event.')
    d = row['data']
    if not isinstance(d, dict) or set(d) != set(FIELDS[name]):
        raise InvalidCheckpoint('A recorded event supplies exactly the facts its kind names.')
    for key in INT_FIELDS[name]:
        if not whole(d[key], 1 if key in ('seq',) else 0):
            raise InvalidCheckpoint('Every supplied second, sequence and level is a whole number.')
    if d['at_s'] < opened_s:
        raise InvalidCheckpoint('An event cannot precede the week opening.')
    if name == 'channel':
        if d['state'] not in C.CHANNELS:
            raise InvalidCheckpoint('A channel reading names an open, closed or degraded mailbox.')
        return C.Event(d['at_s'], C.Channel(d['at_s'], d['state']))
    if name == 'sink':
        if d['name'] not in C.SINKS or d['state'] not in SINK_STATES:
            raise InvalidCheckpoint('A sink reading names a known alert sink and state.')
        return C.Event(d['at_s'], C.Sink(d['at_s'], d['name'], d['state']))
    if name == 'restart':
        return C.Event(d['at_s'], C.Restart(d['at_s']))
    if name == 'heartbeat':
        return C.Event(d['at_s'], C.Heartbeat(d['at_s'], d['age_s']))
    if name == 'request':
        if d['kind'] not in C.KINDS:
            raise InvalidCheckpoint('An operator request names a known command kind.')
        if not isinstance(d['symbol'], str) or not isinstance(d['reauth'], bool):
            raise InvalidCheckpoint('A request carries a string symbol and a boolean re-auth flag.')
        return C.Event(d['at_s'], C.Request(d['at_s'], d['kind'], d['symbol'], d['level'],
                                            d['reauth']))
    if name == 'reconcile':
        if not isinstance(d['confirmed'], bool):
            raise InvalidCheckpoint('A reconciliation says whether the switch was confirmed.')
        return C.Event(d['at_s'], C.Reconcile(d['at_s'], d['confirmed']))
    if d['kind'] not in C.KINDS:
        raise InvalidCheckpoint('A command names a known command kind.')
    if not isinstance(d['nonce'], str) or not d['nonce']:
        raise InvalidCheckpoint('A command carries a non-empty nonce.')
    if not isinstance(d['mac'], str) or len(d['mac']) != 64:
        raise InvalidCheckpoint('A command carries a 64-character signature.')
    if not isinstance(d['reauth'], bool):
        raise InvalidCheckpoint('A command says whether it carries fresh authorisation.')
    for key in ('account', 'environment', 'schema', 'symbol'):
        if not isinstance(d[key], str):
            raise InvalidCheckpoint('A command scope field is a string.')
    return C.Event(d['at_s'], C.Command(**d))


def anchor(rows: list[dict]) -> C.ChannelBook:
    """Replay the supplied facts once through the channel reducer, verifying every step."""
    if not rows or rows[0]['name'] != 'anchor':
        raise InvalidCheckpoint('The channel week opens with its supplied anchor facts.')
    head = rows[0]['data']
    if set(head) != {'schema', 'key_id', 'account', 'environment', 'states', 'max_command_age_s',
                     'max_heartbeat_age_s', 'opened_at_s'}:
        raise InvalidCheckpoint('The anchor names every control fact exactly once.')
    if head['schema'] != C.SCHEMA or head['key_id'] != C.KEY_ID:
        raise InvalidCheckpoint('Not a tickframe mailbox anchor.')
    if head['account'] != C.ACCOUNT or head['environment'] not in C.ENVIRONMENTS:
        raise InvalidCheckpoint('The anchor names the fixture account and environment.')
    if tuple(head['states']) != C.STATES:
        raise InvalidCheckpoint('The anchor restates the state ladder in order.')
    if head['max_command_age_s'] != C.MAX_COMMAND_AGE_S or \
            head['max_heartbeat_age_s'] != C.MAX_HEARTBEAT_AGE_S:
        raise InvalidCheckpoint('The anchor restates the expiry windows it is replayed under.')
    opened_s = head['opened_at_s']
    if not whole(opened_s, 1):
        raise InvalidCheckpoint('The week opens at a whole positive second.')
    if len(rows) < 2:
        raise InvalidCheckpoint('The channel week records at least one observation.')
    book = C.ChannelBook(account=head['account'], environment=head['environment'])
    for row in rows[1:]:
        ev = event(row, opened_s)
        before = (book.state, book.acknowledged, book.last_seq, len(book.seen), len(book.nonces))
        outcome = book.observe(ev)
        if outcome == 'command_applied' or outcome == 'command_pending':
            if book.last_seq <= before[2]:
                raise InvalidCheckpoint('An accepted command must advance the sequence.')
            if len(book.seen) <= before[3] or len(book.nonces) <= before[4]:
                raise InvalidCheckpoint('An accepted command must consume its number and nonce.')
            if outcome == 'command_pending' and book.switch_pending is None:
                raise InvalidCheckpoint('A pending switch must be recorded as pending.')
        elif outcome == 'command_rejected':
            if (book.last_seq, len(book.seen), len(book.nonces)) != before[2:]:
                raise InvalidCheckpoint('A refused command must never advance the channel.')
            if book.state != before[0] and row['data']['kind'] != 'switch_symbol':
                raise InvalidCheckpoint('A refused command must not change the acknowledged state.')
        elif outcome == 'restart_new_arming_context':
            if book.state != 'recovery' or book.acknowledged != 'recovery':
                raise InvalidCheckpoint('A restart must return the week to recovery.')
            if book.channel != 'closed' or book.switch_pending is not None:
                raise InvalidCheckpoint('A restart must close the mailbox and drop a pending switch.')
        elif outcome == 'switch_confirmed_not_armed' or outcome == 'switch_denied_still_pending_cancelled':
            if book.state != 'disarmed' or book.switch_pending is not None:
                raise InvalidCheckpoint('A reconciled switch clears to disarmed, never to armed.')
    return book


def proof_rows(book: C.ChannelBook) -> list[dict]:
    """The review rows a separate process must reproduce exactly, tagged by `row`.

    The tag is `row` rather than `kind` because a receipt already carries the command's own `kind`.
    """
    view = book.review()
    rows = [dict(row='context', account=view['account'], environment=view['environment'],
                 context=view['context'], schema=view['limits']['schema'],
                 key_id=view['limits']['key_id'], versions=view['limits']['versions']),
            dict(row='transport', channel=view['channel'], sinks=view['sinks'],
                 heartbeat_age_s=view['heartbeat_age_s'], heartbeat_fresh=view['heartbeat_fresh'],
                 limits=view['limits']),
            dict(row='state', state=view['state'], requested=view['requested'],
                 acknowledged=view['acknowledged'], requested_state=view['requested_state'],
                 matches=view['requested_matches_acknowledged'], last_seq=view['last_seq'],
                 switch_pending=view['switch_pending'], pending=view['pending'],
                 status=view['status']),
            dict(row='sequence', last_seq=view['last_seq'], seen=view['seen'],
                 nonces=view['nonces']),
            dict(row='counts', counts=view['counts'])]
    for receipt in view['receipts']:
        rows.append(dict(row='receipt', **receipt))
    return rows


def consolidated(book: C.ChannelBook, rows: list[dict]) -> tuple[dict, list[dict]]:
    facts = dict(kind=KIND, version=1, schema=C.SCHEMA, key_id=C.KEY_ID, account=C.ACCOUNT,
                 events=len(rows), states=list(C.STATES), sinks=list(C.SINKS),
                 command_kinds=sorted(C.KINDS),
                 limits=dict(max_command_age_s=C.MAX_COMMAND_AGE_S,
                             max_heartbeat_age_s=C.MAX_HEARTBEAT_AGE_S,
                             max_pending=C.MAX_PENDING))
    return facts, proof_rows(book)


def load(path: str) -> tuple[C.ChannelBook, dict, list[dict]]:
    """Re-open the journal in a fresh process, refusing tampered, stale or unknown facts."""
    try:
        with open(path, encoding='utf-8') as f:
            payload = json.load(f)
    except OSError as exc:
        raise InvalidCheckpoint(f'Cannot read channel journal {path!r}.') from exc
    except ValueError as exc:
        raise InvalidCheckpoint('The channel journal is not valid JSON.') from exc
    if not isinstance(payload, dict) or set(payload) != {'meta', 'rows'}:
        raise InvalidCheckpoint('A channel journal holds its meta line and its rows.')
    meta = payload['meta']
    if not isinstance(meta, dict):
        raise InvalidCheckpoint('The channel meta line must be an object.')
    if set(meta) != {'kind', 'version', 'events', 'rows', 'tail', 'head', 'parent', 'written_s'}:
        raise InvalidCheckpoint('The channel meta line names every control field.')
    if meta['kind'] != KIND:
        raise InvalidCheckpoint('Not a command-channel week journal.')
    if not whole(meta['version'], 1):
        raise InvalidCheckpoint('The journal version is a positive integer.')
    if not whole(meta['events'], 2):
        raise InvalidCheckpoint('The channel week records its anchor facts and an observation.')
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
        raise InvalidCheckpoint('The channel journal is stale; re-run the fixture in one sitting.')
    events, review = rows[:meta['events']], rows[meta['events']:]
    if not all(isinstance(r, dict) for r in events + review):
        raise InvalidCheckpoint('Every journal row must be an object.')
    if _digest(canonical_json(events)) != meta['head']:
        raise InvalidCheckpoint('The channel week digest does not match its events.')
    if not review or _digest(canonical_json(review)) != meta['tail']:
        raise InvalidCheckpoint('The channel review digest does not match its rows.')
    if _digest(canonical_json(dict(head=meta['head'], tail=meta['tail'], events=meta['events'],
                                   rows=meta['rows']))) != meta['parent']:
        raise InvalidCheckpoint('The journal parent does not match its own contents.')
    try:
        book = anchor(events)
    except InvalidCheckpoint:
        raise
    except (TypeError, ValueError, KeyError, AttributeError) as exc:
        raise InvalidCheckpoint('The channel week cannot be re-opened from its journal.') from exc
    facts, rows_out = consolidated(book, events)
    if rows_out != review:
        raise InvalidCheckpoint('Replaying the journal gives a different channel review.')
    return book, facts, rows_out


def write(path: str, rows: list[dict]) -> tuple[C.ChannelBook, dict, list[dict]]:
    """Run the supplied channel week once, then save its events, facts and review rows."""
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
                context=view['context'], channel=view['channel'], state=view['state'],
                acknowledged=view['acknowledged'], requested=view['requested'],
                requested_matches_acknowledged=view['requested_matches_acknowledged'],
                last_seq=view['last_seq'], switch_pending=view['switch_pending'],
                counts=view['counts'], status=view['status'])
