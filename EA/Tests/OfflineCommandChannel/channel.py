"""The signed local command channel: schema, scope, authentication, expiry, sequence and limits.

This is the Stage 6 control path reduced to a fixture. An operator request becomes a signed mailbox
command; the reducer validates it in a fixed order and answers with a receipt (`applied`, `rejected`
or `pending`) plus the state it is willing to acknowledge. The point of the slice is the asymmetry:
anything that would *re-enable* trading needs a current signature, an in-order sequence, an open
channel, a fresh heartbeat and fresh manual authorisation, while anything that *stops* trading is
accepted on the loosest terms available. A replay, an out-of-order command, a restart or an
unreconciled switch can never turn trading back on.

Everything is supplied fiction over a local mailbox. There is no terminal, no broker, no network and
no order path here, and no result is evidence about a real control channel.
"""

from dataclasses import asdict, dataclass
from hashlib import sha256
import hmac

from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, canonical_json, whole

SCHEMA = 'tickframe-mailbox'
VERSIONS = (1,)
KEY_ID = 'fixture-command-key-1'
SECRET = b'offline-fixture-command-key-not-a-secret'
MAX_COMMAND_AGE_S = 5
MAX_HEARTBEAT_AGE_S = 10
MAX_PENDING = 4
CHANNELS = ('open', 'closed', 'degraded')
SINKS = ('dashboard', 'telegram', 'mt5_push')
ENVIRONMENTS = ('demo', 'real', 'shadow')
ACCOUNT = 'fixture-demo-0001'

# Restrictiveness: a command may always move up this list, and only ever down it with fresh
# manual authorisation plus every other proof.
STATES = ('armed', 'shadow', 'managing_only', 'disarmed', 'recovery', 'emergency')
RANK = {state: i for i, state in enumerate(STATES)}

# kind -> (target state or None, needs_fresh_authorisation, may_run_in_emergency)
KINDS = {
    'arm': ('armed', True, False),
    'shadow': ('shadow', False, False),
    'manage_only': ('managing_only', False, False),
    'disarm': ('disarmed', False, True),
    'emergency_stop': ('emergency', False, True),
    'clear_emergency': ('disarmed', True, True),
    'switch_symbol': ('switch_pending', True, False),
    'amend_stop': (None, False, True),
    'close_position': (None, False, True),
    'config_update': (None, False, True),
    'heartbeat_ack': (None, False, True),
}
SYMBOLS = ('FXGOLD', 'BTCUSD', 'ETHUSD')


class Event:
    """One supplied observation: a whole second and the fact that arrived at it."""

    __slots__ = ('at_s', 'data')

    def __init__(self, at_s: int, data):
        self.at_s = at_s
        self.data = data


@dataclass(frozen=True, slots=True)
class Channel:
    at_s: int
    state: str                            # 'open' | 'closed' | 'degraded'


@dataclass(frozen=True, slots=True)
class Sink:
    at_s: int
    name: str
    state: str                            # 'up' | 'down'


@dataclass(frozen=True, slots=True)
class Restart:
    at_s: int


@dataclass(frozen=True, slots=True)
class Heartbeat:
    at_s: int
    age_s: int


@dataclass(frozen=True, slots=True)
class Request:
    """An operator request at the dashboard, before it becomes a mailbox command."""
    at_s: int
    kind: str
    symbol: str = ''
    level: int = 0
    reauth: bool = False


@dataclass(frozen=True, slots=True)
class Command:
    """A signed mailbox command. `mac` covers every other field plus the schema and key id."""
    at_s: int
    seq: int
    kind: str
    issued_s: int
    account: str
    environment: str
    schema: str
    version: int
    nonce: str
    symbol: str
    level: int
    reauth: bool
    context: int
    mac: str


@dataclass(frozen=True, slots=True)
class Reconcile:
    at_s: int
    confirmed: bool


@dataclass(frozen=True, slots=True)
class Receipt:
    at_s: int
    seq: int
    kind: str
    state: str                            # 'applied' | 'rejected' | 'pending'
    reason: str
    acknowledged: str


def command_bytes(seq, kind, issued_s, account, environment, schema, version, nonce, symbol,
                  level, reauth, context) -> bytes:
    """The exact bytes a signature covers. Field order is part of the contract."""
    return canonical_json(dict(schema=schema, version=version, key_id=KEY_ID, seq=seq, kind=kind,
                               issued_s=issued_s, account=account, environment=environment,
                               nonce=nonce, symbol=symbol, level=level, reauth=bool(reauth),
                               context=context))


def sign(**fields) -> str:
    return hmac.new(SECRET, command_bytes(**fields), sha256).hexdigest()


def command_fields(seq, kind, issued_s, *, account=ACCOUNT, environment='demo', schema=SCHEMA,
                   version=1, nonce=None, symbol='', level=0, reauth=False, context=1) -> dict:
    return dict(seq=seq, kind=kind, issued_s=issued_s, account=account, environment=environment,
                schema=schema, version=version,
                nonce=nonce if nonce is not None else 'n%08d' % seq,
                symbol=symbol, level=level, reauth=reauth, context=context)


def sealed(at_s, mac=None, **fields) -> Command:
    """Build a correctly signed command, or one with a supplied (possibly wrong) mac."""
    return Command(at_s=at_s, mac=mac if mac is not None else sign(**fields), **fields)


class ChannelBook:
    """Reducer over the signed command channel. Fail-closed, and stricter going down than up."""

    def __init__(self, *, account=ACCOUNT, environment='demo', context=1):
        self.account = account
        self.environment = environment
        self.context = context
        self.now_s = 0
        self.channel = 'closed'                       # Nothing is accepted until the mailbox opens.
        self.sinks = {name: 'down' for name in SINKS}
        self.heartbeat_s = None
        self.heartbeat_age_s = None
        self.state = 'recovery'                       # A fresh context starts unreconciled.
        self.requested = 'recovery'
        self.acknowledged = 'recovery'
        self.last_seq = 0
        self.seen: set[int] = set()
        self.nonces: set[str] = set()
        self.switch_pending: str | None = None
        self.pending: list[dict] = []
        self.receipts: list[dict] = []
        self.requested_state = None
        self.counts = dict(requests=0, commands=0, applied=0, rejected=0, pending=0,
                           replays=0, out_of_order=0, unauthenticated=0, expired=0,
                           scope_refused=0, limits_refused=0, restarts=0, gaps=0,
                           emergency_stops=0, switches_confirmed=0, switches_denied=0,
                           sink_faults=0, channel_faults=0)

    # --- helpers ----------------------------------------------------------------------------------
    def heartbeat_fresh(self) -> bool:
        if self.heartbeat_age_s is None:
            return False
        return self.heartbeat_age_s <= MAX_HEARTBEAT_AGE_S

    def _record(self, receipt: Receipt) -> str:
        row = asdict(receipt)
        self.receipts.append(row)
        if len(self.pending) > MAX_PENDING:
            raise InvalidCheckpoint('The pending list is bounded.')
        return 'command_' + receipt.state

    def _receipt(self, d, state, reason, acknowledged=None) -> str:
        self.counts[state if state in ('applied', 'rejected', 'pending') else 'rejected'] += 1
        ack = self.state if acknowledged is None else acknowledged
        return self._record(Receipt(d.at_s, getattr(d, 'seq', 0), getattr(d, 'kind', ''),
                                    state, reason, ack))

    # --- observation ------------------------------------------------------------------------------
    def observe(self, event) -> str:
        data = event.data if hasattr(event, 'data') else event
        if not hasattr(data, 'at_s'):
            raise InvalidCheckpoint('Not a command-channel observation.')
        at_s = data.at_s
        if not whole(at_s, 0):
            raise InvalidCheckpoint('Every observation needs a whole non-negative second.')
        if at_s < self.now_s:
            raise InvalidCheckpoint('The fixture channel clock never runs backwards.')
        self.now_s = at_s
        kind = type(data)
        if kind is Channel:
            return self._channel(data)
        if kind is Sink:
            return self._sink(data)
        if kind is Restart:
            return self._restart(data)
        if kind is Heartbeat:
            return self._heartbeat(data)
        if kind is Request:
            return self._request(data)
        if kind is Command:
            return self._command(data)
        if kind is Reconcile:
            return self._reconcile(data)
        raise InvalidCheckpoint('Not a command-channel observation.')

    def _channel(self, d: Channel) -> str:
        if d.state not in CHANNELS:
            return 'channel_state_unknown'
        self.channel = d.state
        if d.state != 'open':
            self.counts['channel_faults'] += 1
            return 'channel_unavailable' if d.state == 'closed' else 'channel_degraded'
        return 'channel_open'

    def _sink(self, d: Sink) -> str:
        if d.name not in SINKS or d.state not in ('up', 'down'):
            return 'sink_unknown'
        self.sinks[d.name] = d.state
        if d.state == 'down':
            self.counts['sink_faults'] += 1
            return 'sink_unavailable'
        return 'sink_restored'

    def _restart(self, d: Restart) -> str:
        # A restart creates a new arming context and never carries authorisation across it.
        self.context += 1
        self.counts['restarts'] += 1
        self.state = 'recovery'
        self.requested = 'recovery'
        self.acknowledged = 'recovery'
        self.switch_pending = None
        self.pending = []
        self.heartbeat_s = None
        self.heartbeat_age_s = None
        self.channel = 'closed'
        return 'restart_new_arming_context'

    def _heartbeat(self, d: Heartbeat) -> str:
        if not whole(d.age_s, 0):
            return 'heartbeat_invalid'
        self.heartbeat_s = d.at_s
        self.heartbeat_age_s = d.age_s
        if d.age_s > MAX_HEARTBEAT_AGE_S:
            return 'heartbeat_stale'
        return 'heartbeat_current'

    def _request(self, d: Request) -> str:
        """An operator click changes what is *requested*, never what is acknowledged."""
        if d.kind not in KINDS:
            return 'request_kind_unknown'
        self.counts['requests'] += 1
        self.requested_state = d.kind
        self.requested = KINDS[d.kind][0] or self.requested
        if self.channel != 'open':
            # Keep the last known safe local configuration; the request is recorded, not delivered.
            return 'request_not_delivered_channel_closed'
        return 'request_queued_for_signing'

    def _reconcile(self, d: Reconcile) -> str:
        if self.switch_pending is None:
            return 'reconcile_without_pending_switch'
        symbol = self.switch_pending
        self.switch_pending = None
        self.pending = [p for p in self.pending if p['symbol'] != symbol]
        # Either way the switch clears to disarmed: a confirmed switch still arms nothing, and a
        # denied one must not leave the week claiming a symbol it never got. What was requested is
        # left alone, so a denied switch shows the operator's ask next to the state the EA attests.
        self.state = 'disarmed'
        self.acknowledged = 'disarmed'
        if not d.confirmed:
            self.counts['switches_denied'] += 1
            return 'switch_denied_still_pending_cancelled'
        self.counts['switches_confirmed'] += 1
        return 'switch_confirmed_not_armed'

    # --- the signed command ------------------------------------------------------------------------
    def _command(self, d: Command) -> str:
        """Validate in a fixed order. Every refusal names exactly one reason."""
        self.counts['commands'] += 1
        if d.schema != SCHEMA or d.version not in VERSIONS:
            self.counts['scope_refused'] += 1
            return self._receipt(d, 'rejected', 'schema_unsupported')
        if d.kind not in KINDS:
            return self._receipt(d, 'rejected', 'command_kind_unknown')
        if not whole(d.seq, 1) or not whole(d.issued_s, 0) or not whole(d.level, 0):
            return self._receipt(d, 'rejected', 'command_malformed')
        if d.account != self.account:
            self.counts['scope_refused'] += 1
            return self._receipt(d, 'rejected', 'account_scope_mismatch')
        if d.environment != self.environment:
            self.counts['scope_refused'] += 1
            return self._receipt(d, 'rejected', 'environment_scope_mismatch')
        if d.context != self.context:
            self.counts['scope_refused'] += 1
            return self._receipt(d, 'rejected', 'arming_context_superseded')
        expected = sign(**{k: getattr(d, k) for k in
                           ('seq', 'kind', 'issued_s', 'account', 'environment', 'schema',
                            'version', 'nonce', 'symbol', 'level', 'reauth', 'context')})
        if not hmac.compare_digest(expected, d.mac or ''):
            self.counts['unauthenticated'] += 1
            return self._receipt(d, 'rejected', 'command_unauthenticated')
        if d.issued_s > d.at_s:
            self.counts['expired'] += 1
            return self._receipt(d, 'rejected', 'command_not_yet_valid')
        if d.at_s - d.issued_s > MAX_COMMAND_AGE_S:
            self.counts['expired'] += 1
            return self._receipt(d, 'rejected', 'command_expired')
        if d.seq in self.seen:
            self.counts['replays'] += 1
            return self._receipt(d, 'rejected', 'sequence_replayed')
        if d.seq <= self.last_seq:
            self.counts['out_of_order'] += 1
            return self._receipt(d, 'rejected', 'sequence_out_of_order')
        if d.nonce in self.nonces:
            self.counts['replays'] += 1
            return self._receipt(d, 'rejected', 'nonce_reused')
        # The sequence is only consumed once the command is authentic and in window; a refused
        # command must not be able to advance the channel and wedge the next honest one.
        refusal = self._limits(d)
        if refusal:
            self.counts['limits_refused'] += 1
            return self._receipt(d, 'rejected', refusal)
        self.seen.add(d.seq)
        self.nonces.add(d.nonce)
        if d.seq > self.last_seq + 1:
            self.counts['gaps'] += 1
        self.last_seq = d.seq
        return self._apply(d)

    def _limits(self, d: Command) -> str:
        """Hard limits, checked before the sequence is consumed."""
        target, needs_reauth, in_emergency = KINDS[d.kind]
        if d.symbol and d.symbol not in SYMBOLS:
            return 'symbol_not_in_scope'
        if d.kind == 'switch_symbol' and not d.symbol:
            return 'switch_needs_a_symbol'
        if d.kind in ('config_update', 'arm') and d.level > 1:
            return 'caps_cannot_move'
        if self.state == 'emergency' and not in_emergency:
            return 'emergency_latched'
        if self.state == 'recovery' and d.kind not in ('disarm', 'emergency_stop', 'heartbeat_ack',
                                                       'manage_only', 'close_position'):
            return 'recovery_needs_reconciliation'
        if self.channel == 'closed':
            return 'channel_closed'
        if needs_reauth or target == 'armed':
            # Leaving a latch, arming, or switching instrument needs every proof at once. A
            # replay, an out-of-order command or a stale heartbeat can never re-enable trading.
            if not d.reauth:
                return 'fresh_authorisation_required'
            if not self.heartbeat_fresh():
                return 'heartbeat_stale'
            if self.channel != 'open':
                return 'channel_degraded'
        if self.switch_pending is not None and d.kind != 'heartbeat_ack':
            return 'switch_pending_reconcile_first'
        return ''

    def _apply(self, d: Command) -> str:
        target, _, _ = KINDS[d.kind]
        if d.kind == 'emergency_stop':
            self.counts['emergency_stops'] += 1
        if d.kind == 'switch_symbol':
            # Never represent an unconfirmed switch as applied. What is acknowledged becomes
            # 'switch_pending'; what was requested is left alone, so the two visibly diverge until
            # the switch is reconciled instead of agreeing by construction.
            self.switch_pending = d.symbol
            self.pending.append(dict(seq=d.seq, symbol=d.symbol, at_s=d.at_s))
            self.acknowledged = 'switch_pending'
            return self._receipt(d, 'pending', 'switch_awaiting_reconciliation',
                                 acknowledged='switch_pending')
        if target is None:
            return self._receipt(d, 'applied', 'no_state_change')
        previous = self.state
        self.state = target
        self.requested = target
        self.acknowledged = target
        if RANK[target] < RANK[previous]:
            return self._receipt(d, 'applied', 'state_relaxed_to_' + target)
        return self._receipt(d, 'applied', 'state_tightened_to_' + target)

    # --- review -------------------------------------------------------------------------------------
    def review(self, *, fault=False) -> dict:
        return dict(at_s=self.now_s, account=self.account, environment=self.environment,
                    context=self.context, channel='closed' if fault else self.channel,
                    sinks=dict(self.sinks), heartbeat_age_s=self.heartbeat_age_s,
                    heartbeat_fresh=self.heartbeat_fresh() and not fault,
                    state=self.state, requested=self.requested,
                    acknowledged='recovery' if fault else self.acknowledged,
                    requested_state=self.requested_state,
                    requested_matches_acknowledged=(self.requested == self.acknowledged
                                                    and not fault),
                    last_seq=self.last_seq, seen=sorted(self.seen), nonces=sorted(self.nonces),
                    switch_pending=self.switch_pending, pending=list(self.pending),
                    receipts=list(self.receipts[-12:]), counts=dict(self.counts),
                    limits=dict(max_command_age_s=MAX_COMMAND_AGE_S,
                                max_heartbeat_age_s=MAX_HEARTBEAT_AGE_S,
                                max_pending=MAX_PENDING, schema=SCHEMA,
                                versions=list(VERSIONS), key_id=KEY_ID),
                    states=list(STATES), rank=dict(RANK),
                    status='blocked' if (self.state in ('recovery', 'emergency') or fault)
                           else 'channel_ready_no_send_path')
