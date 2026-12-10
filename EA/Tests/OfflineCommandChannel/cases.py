"""The synthetic command-channel week: signing, scope, expiry, sequence, switches and restarts.

Every command here is signed with a fixture key over a fixed field order and replayed through one
reducer. The week is arranged so that each refusal is isolated: the honest sequence only advances
when a command is accepted, which is itself the property under test. Nothing is sent anywhere.
"""

from EA.Tests.OfflineCommandChannel.channel import (
    ACCOUNT, Event, KEY_ID, MAX_COMMAND_AGE_S, MAX_HEARTBEAT_AGE_S, SCHEMA, STATES,
)
from EA.Tests.OfflineCommandChannel import channel as C

TITLE = 'Offline command channel: one synthetic mailbox week'
SUBTITLE = ('Signed control commands over a bounded local mailbox: schema and version, account and '
            'environment scope, authentication, expiry, sequence and idempotency, hard limits, '
            'switch reconciliation and a restart that creates a new arming context. Refusals only: '
            'no terminal, no broker, no order and no send path exists here.')


class Week:
    """Builds the supplied observation rows and the section map for the review file."""

    def __init__(self):
        self.rows: list[dict] = []
        self.sections: list[dict] = []
        self.at = 1_000
        self.seq = 0
        self.context = 1
        self.book = C.ChannelBook()

    # --- row helpers ----------------------------------------------------------------------------
    def section(self, title: str, note: str) -> None:
        if self.sections:
            self.sections[-1]['last'] = len(self.rows) - 1
        # `rows` holds the anchor plus the observations so far, so its length is the number of the
        # observation this section will start with, and the last one already written is one less.
        self.sections.append(dict(title=title, note=note, first=len(self.rows),
                                  last=len(self.rows)))

    def add(self, name: str, **data) -> int:
        data['at_s'] = self.at
        self.at += 1
        self.rows.append(dict(name=name, data=data))
        return len(self.rows) - 1

    def observe(self, row_name, /, **data) -> str:
        """Record a row and replay it, so the builder can assert its own preconditions.

        The row name is positional-only: the supplied facts may legitimately include fields called
        `name`, `kind` or `state`, and none of them may collide with the helper's own parameters.
        """
        data['at_s'] = self.at
        self.at += 1
        self.rows.append(dict(name=row_name, data=data))
        return self.book.observe(Event(data['at_s'], row_event(row_name, data)))

    def channel(self, state: str) -> str:
        return self.observe('channel', state=state)

    def sink(self, name: str, state: str) -> str:
        return self.observe('sink', name=name, state=state)

    def beat(self, age_s: int = 0) -> str:
        return self.observe('heartbeat', age_s=age_s)

    def request(self, kind, /, symbol: str = '', level: int = 0, reauth: bool = False) -> str:
        return self.observe('request', kind=kind, symbol=symbol, level=level, reauth=reauth)

    def restart(self) -> str:
        out = self.observe('restart')
        self.context += 1
        self.channel('closed')
        return out

    def reconcile(self, confirmed: bool) -> str:
        return self.observe('reconcile', confirmed=confirmed)

    def cmd(self, kind, /, *, seq: int | None = None, issued_lag: int = 0,
            symbol: str = '', level: int = 0, reauth: bool = False, account: str = ACCOUNT,
            environment: str = 'demo', schema: str = SCHEMA, version: int = 1, nonce: str | None = None,
            context: int | None = None, mac: str | None = None, **override) -> str:
        """Sign and send one mailbox command.

        The sequence number only advances when the reducer accepts the command, which is itself the
        property under test: a refused command can never wedge the next honest one. `override`
        corrupts a signed field after the signature was computed, so the mac no longer matches.
        """
        n = self.seq + 1 if seq is None else seq
        fields = C.command_fields(n, kind, self.at - issued_lag, account=account,
                                  environment=environment, schema=schema, version=version,
                                  nonce=nonce, symbol=symbol, level=level, reauth=reauth,
                                  context=self.context if context is None else context)
        good = C.sign(**fields)
        fields.update(override)
        at = self.at
        self.at += 1
        self.rows.append(dict(name='command', data=dict(at_s=at, mac=good if mac is None else mac,
                                                        **fields)))
        out = self.book.observe(Event(at, C.Command(at_s=at, mac=good if mac is None else mac,
                                                    **fields)))
        if out in ('command_applied', 'command_pending'):
            self.seq = n
        return out

    def build(self) -> list[dict]:
        w = self
        head = dict(name='anchor', data=dict(schema=SCHEMA, key_id=KEY_ID, account=ACCOUNT,
                                             environment='demo', states=list(STATES),
                                             max_command_age_s=MAX_COMMAND_AGE_S,
                                             max_heartbeat_age_s=MAX_HEARTBEAT_AGE_S,
                                             opened_at_s=w.at))
        w.rows.append(head)

        w.section('1 Opening the mailbox and leaving recovery',
                  'A fresh arming context starts in recovery, so nothing that would re-enable '
                  'trading is accepted until the channel is open, the heartbeat is current and a '
                  'disarm has been acknowledged. An operator click changes what is requested, never '
                  'what is acknowledged: the two are shown separately the whole way through.')
        w.request('arm', reauth=True)                       # Not delivered: the channel is closed.
        w.channel('open')
        w.beat(0)
        w.cmd('arm', reauth=True)                           # Refused: recovery needs reconciliation.
        w.cmd('disarm')
        w.cmd('arm', reauth=True)
        w.request('shadow')
        w.cmd('shadow')

        w.section('2 Sequence, replay and expiry',
                  'A replayed sequence number and a late out-of-order one are refused separately, '
                  'and neither advances the channel: the next honest command still uses the number '
                  'it was given. A command issued too long ago, or issued in the future, is refused '
                  'on expiry. A deliberately lost command leaves a gap that is counted but does not '
                  'wedge the channel, and its number can never be honoured afterwards.')
        w.beat(0)
        w.cmd('manage_only')                                # Honest and contiguous.
        w.cmd('manage_only', seq=w.seq)                     # The same number again: replayed.
        w.cmd('disarm', issued_lag=MAX_COMMAND_AGE_S + 1)   # Issued too long ago.
        w.cmd('disarm', issued_lag=-2)                      # Issued in the future.
        w.cmd('shadow')                                     # Still the next honest number.
        w.seq += 1                                          # One command lost in transit.
        w.cmd('arm', reauth=True)                           # Gap counted, still accepted.
        w.cmd('disarm', seq=w.seq - 1)                      # The lost number arrives late.

        w.section('3 Authentication, scope and hard limits',
                  'A wrong signature, a reused nonce, another account, another environment, an '
                  'unknown schema or version, and a superseded arming context are each refused '
                  'under their own name. So are the hard limits: a symbol outside the scope, a '
                  'switch with no symbol, and any attempt to move the caps.')
        w.beat(0)
        w.cmd('disarm', mac='0' * 64)
        w.cmd('disarm', symbol='XAUUSD')
        w.cmd('switch_symbol', reauth=True)
        w.cmd('config_update', level=2)
        w.cmd('arm', level=2, reauth=True)
        w.cmd('disarm', account='fixture-real-0002')
        w.cmd('disarm', environment='real')
        w.cmd('disarm', schema='tickframe-mailbox-v0')
        w.cmd('disarm', version=2)
        w.cmd('disarm', context=w.context + 7)
        w.cmd('manage_only')

        w.section('4 Sinks down, channel down, protection unaffected',
                  'Every alert sink can go down at once and a command still applies: sinks are '
                  'outputs, not preconditions. Closing the mailbox itself refuses new commands and '
                  'leaves the request undelivered, and the last acknowledged state is kept rather '
                  'than guessed. A degraded channel is named separately from a closed one.')
        w.sink('dashboard', 'down')
        w.sink('telegram', 'down')
        w.sink('mt5_push', 'down')
        w.beat(0)
        w.cmd('manage_only')
        w.channel('closed')
        w.request('arm', reauth=True)
        w.cmd('disarm')
        w.channel('degraded')
        w.beat(0)
        w.cmd('arm', reauth=True)                           # Refused: degraded is not open.
        w.cmd('disarm')
        w.channel('open')
        w.sink('dashboard', 'up')
        w.sink('telegram', 'up')
        w.sink('mt5_push', 'up')
        w.beat(MAX_HEARTBEAT_AGE_S + 1)
        w.cmd('arm', reauth=True)                           # Refused: the heartbeat went stale.
        w.beat(0)
        w.cmd('arm', reauth=True)

        w.section('5 Emergency, and the switch that is never reported as applied',
                  'An emergency stop needs no fresh authorisation and is acknowledged immediately, '
                  'but it latches: arming is refused until it is explicitly cleared, and clearing '
                  'it does need fresh authorisation. A symbol switch is acknowledged only as '
                  'pending, refuses everything else until reconciliation, and a confirmed '
                  'reconciliation still arms nothing.')
        w.beat(0)
        w.cmd('emergency_stop')
        w.cmd('arm', reauth=True)
        w.cmd('clear_emergency')                            # Refused: needs fresh authorisation.
        w.cmd('clear_emergency', reauth=True)
        w.cmd('switch_symbol', symbol='BTCUSD', reauth=True)
        w.cmd('arm', reauth=True)                           # Refused: reconcile first.
        w.cmd('close_position', symbol='BTCUSD')            # Refused: reconcile first.
        w.reconcile(True)
        w.cmd('arm', reauth=True)
        w.cmd('switch_symbol', symbol='ETHUSD', reauth=True)
        w.reconcile(False)
        w.beat(0)

        w.section('6 A restart creates a new arming context',
                  'A restart drops authorisation, closes the mailbox, clears the heartbeat and '
                  'returns the week to recovery. Commands signed for the old context are refused as '
                  'superseded even with a valid signature, and a fresh context still has to leave '
                  'recovery before it can arm. Nothing is carried across silently.')
        w.restart()
        w.beat(0)
        w.cmd('arm', reauth=True, context=1)                # Superseded arming context.
        w.cmd('disarm', context=1)
        w.channel('open')
        w.cmd('arm', reauth=True)                           # Refused: recovery.
        w.cmd('disarm')
        w.cmd('arm', reauth=True)
        w.request('disarm')
        w.cmd('heartbeat_ack')
        if w.sections:
            w.sections[-1]['last'] = len(w.rows) - 1
        return w.rows


def row_event(name: str, data: dict):
    """Type one supplied row. The journal validates shapes; this only constructs."""
    at = data['at_s']
    if name == 'channel':
        return C.Channel(at, data['state'])
    if name == 'sink':
        return C.Sink(at, data['name'], data['state'])
    if name == 'restart':
        return C.Restart(at)
    if name == 'heartbeat':
        return C.Heartbeat(at, data['age_s'])
    if name == 'request':
        return C.Request(at, data['kind'], data.get('symbol', ''), data.get('level', 0),
                         bool(data.get('reauth', False)))
    if name == 'reconcile':
        return C.Reconcile(at, bool(data['confirmed']))
    if name == 'command':
        return C.Command(at_s=at, seq=data['seq'], kind=data['kind'], issued_s=data['issued_s'],
                         account=data['account'], environment=data['environment'],
                         schema=data['schema'], version=data['version'], nonce=data['nonce'],
                         symbol=data['symbol'], level=data['level'], reauth=bool(data['reauth']),
                         context=data['context'], mac=data['mac'])
    raise ValueError(name)


def rows() -> list[dict]:
    return Week().build()


def frames() -> list[dict]:
    """One rendered snapshot per supplied observation, replayed in order."""
    week = Week()
    events = week.build()
    book = C.ChannelBook()
    out = []
    for index, row in enumerate(events[1:], start=1):
        outcome = book.observe(Event(row['data']['at_s'], row_event(row['name'], row['data'])))
        view = book.review()
        receipt = book.receipts[-1] if book.receipts and row['name'] == 'command' else None
        out.append(dict(index=index, at_s=row['data']['at_s'], name=row['name'],
                        outcome=outcome, summary=summary(row), receipt=receipt,
                        context=view['context'], channel=view['channel'], sinks=view['sinks'],
                        heartbeat_age_s=view['heartbeat_age_s'],
                        heartbeat_fresh=view['heartbeat_fresh'], state=view['state'],
                        requested=view['requested'], acknowledged=view['acknowledged'],
                        requested_state=view['requested_state'],
                        requested_matches_acknowledged=view['requested_matches_acknowledged'],
                        last_seq=view['last_seq'], seen=view['seen'], nonces=view['nonces'],
                        switch_pending=view['switch_pending'],
                        pending=view['pending'], counts=view['counts'], status=view['status']))
    return out


SINK_LABELS = {'dashboard': 'dashboard', 'telegram': 'telegram', 'mt5_push': 'terminal push'}
CHANNEL_LABELS = {'open': 'open', 'closed': 'closed', 'degraded': 'degraded'}


LABELS = {
    'channel': lambda d: 'mailbox ' + CHANNEL_LABELS[d['state']],
    'sink': lambda d: SINK_LABELS[d['name']] + ' ' + d['state'],
    'restart': lambda d: 'process restart',
    'heartbeat': lambda d: 'heartbeat age ' + str(d['age_s']) + 's',
    'request': lambda d: 'operator asks ' + d['kind'].replace('_', ' ')
                         + (' with re-auth' if d.get('reauth') else ''),
    'reconcile': lambda d: 'switch ' + ('confirmed' if d['confirmed'] else 'denied'),
    'command': lambda d: 'signed ' + d['kind'].replace('_', ' ') + ' #' + str(d['seq'])
                         + (d['symbol'] and ' ' + d['symbol'] or ''),
}


def summary(row: dict) -> str:
    return LABELS[row['name']](row['data'])


def payload() -> dict:
    week = Week()
    events = week.build()
    book = C.ChannelBook()
    for row in events[1:]:
        book.observe(Event(row['data']['at_s'], row_event(row['name'], row['data'])))
    view = book.review()
    return dict(title=TITLE, subtitle=SUBTITLE, view=view, frames=frames(), sections=week.sections,
                events=events[1:], anchor=events[0]['data'], receipts=book.receipts,
                states=list(STATES), sinks=list(C.SINKS), kinds=C.KINDS,
        symbols=list(C.SYMBOLS), environments=list(C.ENVIRONMENTS),
        channels=list(C.CHANNELS), account=C.ACCOUNT, environment='demo',
                limits=dict(max_command_age_s=MAX_COMMAND_AGE_S,
                            max_heartbeat_age_s=MAX_HEARTBEAT_AGE_S, schema=SCHEMA,
                            key_id=KEY_ID, versions=list(C.VERSIONS)))
