"""A synthetic symbol-specification reducer: ten configured instruments, observed evidence only.

This models the Stage 1 exit checklist's evidence questions as a set of refusals over supplied
fictional facts. It answers one question per step: **what has actually been proved about this
instrument and the account it lives on?** A specification field that was advertised rather than
observed proves nothing, a reading older than its own window proves nothing, a server offset that
was copied rather than measured proves nothing, a commercial swap rollover is not a broker-server
midnight, a maintenance reopening is not a daily reset, a quote session is not a trade session, and
an unproved account mode or opposite-position permission keeps every instrument out of scope.

Nothing here connects to a terminal, reads a broker, inspects a symbol, opens the Calendar, places
an order or sends anything. Every instrument name, specification value, session window, offset,
calendar day, entity, permission and charge is supplied fiction.
"""

from dataclasses import dataclass

from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, whole

LOT_E6 = 1_000_000
DAY_S = 86_400
MINUTES_OF_DAY = 1_440
MAX_CENTS = 1_000_000

# The ten canonical instruments of the approved exact-name binding set (`OfflineSymbolMapV2.mqh`).
# Names are compared exactly: no case folding, no trimming, no prefix or suffix guessing.
INSTRUMENTS = ('AUDUSD', 'EURUSD', 'GBPUSD', 'NZDUSD', 'USDCAD', 'USDCHF', 'USDJPY', 'XAUUSD',
               'BTCUSD', 'ETHUSD')
FAMILIES = {
    'fx': ('AUDUSD', 'EURUSD', 'GBPUSD', 'NZDUSD', 'USDCAD', 'USDCHF', 'USDJPY'),
    'metal': ('XAUUSD',),
    'crypto': ('BTCUSD', 'ETHUSD'),
}
FAMILY_OF = {symbol: name for name, members in FAMILIES.items() for symbol in members}
CRYPTO = FAMILIES['crypto']

# The specification fields every instrument must have *observed* before it can be in scope.
INTEGER_FIELDS = ('contract_size', 'volume_min_e6', 'volume_step_e6', 'volume_max_e6', 'digits',
                  'point_e6')
MODE_FIELD = 'trade_mode'
FIELDS = INTEGER_FIELDS + (MODE_FIELD,)
TRADE_MODES = ('disabled', 'close_only', 'long_only', 'short_only', 'full')
AVAILABILITY = ('present', 'absent', 'unavailable')
SOURCES = ('observed', 'advertised')

SESSION_KINDS = ('quote', 'trade')
DAYS = ('monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday')
WEEKEND = ('saturday', 'sunday')
DAY_OF = {name: index for index, name in enumerate(DAYS)}

ACCOUNT_MODES = ('hedging', 'netting', 'unproved')
PERMISSIONS = ('granted', 'denied', 'unproved')
TERMS = ('verified', 'unverified', 'ambiguous')
MIDNIGHT_SOURCES = ('broker_server', 'swap_rollover', 'maintenance_reopen', 'advertised')

# Fictional freshness windows, in seconds of evidence age (`at_s - observed_s`). Each is inclusive
# at its own edge: an age equal to the window is still fresh, one second more is stale.
SPEC_MAX_AGE_S = DAY_S       # a specification field, a weekly session window or a notice
CALENDAR_MAX_AGE_S = 30      # a Calendar tab reading, which the design treats as short-lived
OFFSET_MAX_AGE_S = 3         # a paired local/server timestamp measurement
MIDNIGHT_MAX_AGE_S = 60      # a broker-server midnight observation, which must be reported promptly
# A proved midnight must land inside this many seconds of the start of the server day it names.
MIDNIGHT_WINDOW_S = 60

REASONS = (
    'entity_unconfirmed', 'terms_unverified', 'hedging_mode_unproved',
    'opposite_position_unproved', 'server_offset_unproved', 'server_offset_disputed',
    'calendar_unread', 'field_missing', 'field_unavailable', 'field_advertised_only',
    'field_stale', 'trade_mode_blocks', 'session_unobserved', 'session_advertised_only',
    'session_stale', 'session_closed', 'maintenance_window',
)
SESSION_STATES = ('open', 'closed', 'maintenance', 'unknown')
STATUS_READY = 'specification_review_ready_no_send_path'
STATUS_BLOCKED = 'blocked'


class Event:
    """One supplied observation: a whole second and the fact that arrived at it."""

    __slots__ = ('at_s', 'data')

    def __init__(self, at_s: int, data):
        self.at_s = at_s
        self.data = data


@dataclass(frozen=True, slots=True)
class Entity:
    at_s: int
    name: str
    terms: str


@dataclass(frozen=True, slots=True)
class AccountMode:
    at_s: int
    mode: str
    opposite_position: str


@dataclass(frozen=True, slots=True)
class ServerOffset:
    at_s: int
    observed_s: int
    local_s: int
    server_s: int
    advertised_s: object = None


@dataclass(frozen=True, slots=True)
class CalendarRead:
    at_s: int
    observed_s: int
    day: str


@dataclass(frozen=True, slots=True)
class SpecField:
    at_s: int
    observed_s: int
    symbol: str
    field: str
    availability: str
    source: str
    value: object = None


@dataclass(frozen=True, slots=True)
class Session:
    at_s: int
    observed_s: int
    symbol: str
    day: str
    kind: str
    source: str
    open_minute: int = 0
    close_minute: int = 0


@dataclass(frozen=True, slots=True)
class Maintenance:
    at_s: int
    observed_s: int
    symbol: str
    day: str


@dataclass(frozen=True, slots=True)
class Midnight:
    at_s: int
    observed_s: int
    day: str
    source: str


@dataclass(frozen=True, slots=True)
class SwapRollover:
    at_s: int
    symbol: str
    day: str
    long_cents: int
    short_cents: int


@dataclass(frozen=True, slots=True)
class ScopeQuery:
    at_s: int
    symbol: str


def _named(value, vocabulary) -> bool:
    return type(value) is str and value in vocabulary


class SpecificationBook:
    """Reducer over one synthetic instrument inventory. Fail-closed: nothing is ever defaulted."""

    def __init__(self, *, day_zero_s: int = 0):
        # `day_zero_s` is the server second at which DAYS[0] began. It is a fixture convention, not
        # a broker fact, and the anchor restates it so a replay cannot derive a different weekday.
        self.day_zero_s = day_zero_s
        self.now_s = 0
        self.entity = dict(name=None, terms=None, at_s=None)
        self.account = dict(mode='unproved', opposite_position='unproved', at_s=None)
        self.offset = dict(seconds=None, state='unproved', at_s=None, observed_s=None,
                           local_s=None, server_s=None, advertised_s=None)
        self.calendar = dict(day=None, at_s=None, observed_s=None)
        self.day = None
        self.fields = {symbol: {} for symbol in INSTRUMENTS}
        self.sessions = {symbol: {} for symbol in INSTRUMENTS}
        self.maintenance = {symbol: set() for symbol in INSTRUMENTS}
        self.swaps: list[dict] = []
        self.evidence: list[dict] = []
        self.refusals: list[dict] = []
        self.counts = dict(
            entities=0, entities_confirmed=0, terms_unverified=0, terms_ambiguous=0,
            account_modes=0, hedging_confirmed=0, netting_readings=0, mode_unproved=0,
            permission_denied=0, permission_unproved=0,
            offsets=0, offsets_proved=0, offsets_disputed=0, offsets_stale=0,
            calendars=0, calendars_read=0, calendars_disputed=0, calendars_stale=0,
            fields=0, fields_observed=0, fields_advertised=0, fields_absent=0,
            fields_unavailable=0, fields_stale=0,
            sessions=0, sessions_observed=0, sessions_advertised=0, sessions_stale=0,
            maintenance_windows=0, maintenances_stale=0,
            midnights=0, midnights_proved=0, midnights_refused=0, midnights_stale=0,
            swaps=0, swaps_recorded=0,
            queries=0, in_scope=0, out_of_scope=0, unknown_symbols=0,
            evidence_from_the_future=0, evidence_stale=0, evidence_invalid=0)

    # --- derived facts ----------------------------------------------------------------------------
    def server_s(self, at_s: int):
        """The server second for a fixture second, or `None` while the offset is unproved."""
        if self.offset['state'] != 'proved':
            return None
        return at_s + self.offset['seconds']

    def day_name(self, at_s: int):
        """The server weekday the proved clock implies, or `None` without a proved offset."""
        server = self.server_s(at_s)
        if server is None:
            return None
        return DAYS[((server - self.day_zero_s) // DAY_S) % 7]

    def minute_of_day(self, at_s: int):
        server = self.server_s(at_s)
        if server is None:
            return None
        return (server - self.day_zero_s) % DAY_S // 60

    def age(self, at_s: int, observed_s: int, window: int) -> str:
        """Classify a reading's age: `future`, `stale` or `fresh`. Inclusive at the window edge."""
        gap = at_s - observed_s
        if gap < 0:
            return 'future'
        if gap > window:
            return 'stale'
        return 'fresh'

    def session_state(self, symbol: str, at_s: int) -> str:
        """Whether this instrument's market is open right now, on proved evidence only."""
        day = self.day
        if day is None:
            return 'unknown'
        if day in self.maintenance[symbol]:
            return 'maintenance'
        entry = self.sessions[symbol].get((day, 'trade'))
        if entry is None or entry['source'] != 'observed':
            return 'unknown'
        if self.age(at_s, entry['observed_s'], SPEC_MAX_AGE_S) != 'fresh':
            return 'unknown'
        if entry['open_minute'] == entry['close_minute']:
            return 'closed'
        minute = self.minute_of_day(at_s)
        if entry['open_minute'] < entry['close_minute']:
            return 'open' if entry['open_minute'] <= minute < entry['close_minute'] else 'closed'
        # An overnight window wraps past server midnight.
        return 'open' if minute >= entry['open_minute'] or minute < entry['close_minute'] else 'closed'

    def field_state(self, symbol: str, field: str, at_s: int) -> str:
        entry = self.fields[symbol].get(field)
        if entry is None:
            return 'unread'
        if entry['availability'] != 'present':
            return entry['availability']
        if entry['source'] != 'observed':
            return 'advertised'
        if at_s - entry['observed_s'] > SPEC_MAX_AGE_S:
            return 'stale'
        return 'observed'

    def blocking(self, symbol: str, at_s: int) -> list:
        """Every reason this instrument is out of scope, in one fixed order, account facts first.

        A reason is `dict(code=..., subject=...)`; `code` always comes from `REASONS`. The account,
        entity and clock facts are shared, so a query reports them once rather than per field.
        """
        reasons = []
        if self.entity['name'] is None:
            reasons.append(dict(code='entity_unconfirmed', subject='none'))
        elif self.entity['terms'] != 'verified':
            reasons.append(dict(code='terms_unverified', subject=self.entity['terms']))
        if self.account['mode'] != 'hedging':
            reasons.append(dict(code='hedging_mode_unproved', subject=self.account['mode']))
        if self.account['opposite_position'] != 'granted':
            reasons.append(dict(code='opposite_position_unproved',
                                subject=self.account['opposite_position']))
        if self.offset['state'] != 'proved':
            reasons.append(dict(code='server_offset_' + self.offset['state'],
                                subject='none' if self.offset['advertised_s'] is None
                                else str(self.offset['advertised_s'])))
            # Without a proved offset no weekday, no minute and no session answer can be derived,
            # so the calendar and both session kinds are unproved rather than separately enumerated.
            reasons.append(dict(code='calendar_unread', subject='none'))
            for kind in SESSION_KINDS:
                reasons.append(dict(code='session_unobserved', subject=f'unproved-day:{kind}'))
            return reasons
        day = self.day
        if self.calendar['day'] is None:
            reasons.append(dict(code='calendar_unread', subject='none'))
        elif self.calendar['day'] != day:
            reasons.append(dict(code='calendar_unread', subject=self.calendar['day']))
        elif self.age(at_s, self.calendar['observed_s'], CALENDAR_MAX_AGE_S) != 'fresh':
            reasons.append(dict(code='calendar_unread', subject='stale'))
        for field in FIELDS:
            state = self.field_state(symbol, field, at_s)
            if state in ('unread', 'absent'):
                reasons.append(dict(code='field_missing', subject=field))
            elif state == 'unavailable':
                reasons.append(dict(code='field_unavailable', subject=field))
            elif state == 'advertised':
                reasons.append(dict(code='field_advertised_only', subject=field))
            elif state == 'stale':
                reasons.append(dict(code='field_stale', subject=field))
        mode = self.fields[symbol].get(MODE_FIELD)
        if (mode is not None and mode['availability'] == 'present'
                and mode['source'] == 'observed'
                and self.age(at_s, mode['observed_s'], SPEC_MAX_AGE_S) == 'fresh'
                and mode['value'] != 'full'):
            reasons.append(dict(code='trade_mode_blocks', subject=mode['value']))
        for kind in SESSION_KINDS:
            entry = self.sessions[symbol].get((day, kind))
            if entry is None:
                reasons.append(dict(code='session_unobserved', subject=f'{day}:{kind}'))
            elif entry['source'] != 'observed':
                reasons.append(dict(code='session_advertised_only', subject=f'{day}:{kind}'))
            elif self.age(at_s, entry['observed_s'], SPEC_MAX_AGE_S) != 'fresh':
                reasons.append(dict(code='session_stale', subject=f'{day}:{kind}'))
        state = self.session_state(symbol, at_s)
        if state == 'maintenance':
            reasons.append(dict(code='maintenance_window', subject=day))
        elif state == 'closed':
            reasons.append(dict(code='session_closed', subject=day))
        return reasons

    # --- observation ------------------------------------------------------------------------------
    def observe(self, event) -> str:
        """Accept an `Event` envelope or the bare fact it carries, and nothing else."""
        data = event.data if isinstance(event, Event) else event
        if not hasattr(data, 'at_s'):
            raise InvalidCheckpoint('Not a symbol-specification observation.')
        at_s = data.at_s
        if not whole(at_s, 1):
            raise InvalidCheckpoint('Every observation needs a whole positive second.')
        if isinstance(event, Event):
            # The envelope second is part of the supplied row, so it must agree with the fact's.
            if not whole(event.at_s, 1):
                raise InvalidCheckpoint('Every observation needs a whole positive second.')
            if event.at_s != at_s:
                raise InvalidCheckpoint('An envelope must carry the same second as its fact.')
        if at_s < self.now_s:
            raise InvalidCheckpoint('The fixture specification clock never runs backwards.')
        # Resolve the handler before the clock moves, so an unrecognised fact cannot advance time.
        handlers = {Entity: self._entity, AccountMode: self._account_mode,
                    ServerOffset: self._offset, CalendarRead: self._calendar,
                    SpecField: self._field, Session: self._session,
                    Maintenance: self._maintenance, Midnight: self._midnight,
                    SwapRollover: self._swap, ScopeQuery: self._query}
        if type(data) not in handlers:
            raise InvalidCheckpoint('Not a symbol-specification observation.')
        handler = handlers[type(data)]
        self.now_s = at_s
        return handler(data)

    def _record(self, at_s: int, kind: str, detail: dict) -> None:
        self.evidence.append(dict(at_s=at_s, kind=kind, **detail))

    def _aged_out(self, at_s: int, observed_s: int, window: int, family: str) -> str:
        """The two age refusals every dated reading shares, named per family."""
        state = self.age(at_s, observed_s, window)
        if state == 'future':
            self.counts['evidence_from_the_future'] += 1
            return family + '_from_the_future'
        if state == 'stale':
            self.counts['evidence_stale'] += 1
            self.counts[family + 's_stale'] += 1
            return family + '_stale'
        return 'fresh'

    def _entity(self, d: Entity) -> str:
        self.counts['entities'] += 1
        if not _named(d.terms, TERMS) or type(d.name) is not str or not d.name.strip():
            self.counts['evidence_invalid'] += 1
            return 'entity_invalid'
        self.entity = dict(name=d.name, terms=d.terms, at_s=d.at_s)
        self._record(d.at_s, 'entity', dict(name=d.name, terms=d.terms))
        if d.terms != 'verified':
            self.counts['terms_unverified' if d.terms == 'unverified' else 'terms_ambiguous'] += 1
            self.refusals.append(dict(at_s=d.at_s, kind='entity', reason=d.terms, symbol=None,
                                      subject=d.name))
            return 'entity_' + d.terms
        self.counts['entities_confirmed'] += 1
        return 'entity_confirmed'

    def _account_mode(self, d: AccountMode) -> str:
        self.counts['account_modes'] += 1
        if not _named(d.mode, ACCOUNT_MODES) or not _named(d.opposite_position, PERMISSIONS):
            self.counts['evidence_invalid'] += 1
            return 'account_mode_invalid'
        self.account = dict(mode=d.mode, opposite_position=d.opposite_position, at_s=d.at_s)
        self._record(d.at_s, 'account', dict(mode=d.mode, opposite_position=d.opposite_position))
        if d.mode == 'netting':
            self.counts['netting_readings'] += 1
            self.refusals.append(dict(at_s=d.at_s, kind='account', reason='netting', symbol=None,
                                      subject=d.mode))
            return 'netting_refuses_scope'
        if d.mode == 'unproved':
            self.counts['mode_unproved'] += 1
            self.refusals.append(dict(at_s=d.at_s, kind='account', reason='mode_unproved',
                                      symbol=None, subject=d.mode))
            return 'mode_unproved'
        if d.opposite_position != 'granted':
            self.counts['permission_denied' if d.opposite_position == 'denied'
                        else 'permission_unproved'] += 1
            self.refusals.append(dict(at_s=d.at_s, kind='account', reason='opposite_position',
                                      symbol=None, subject=d.opposite_position))
            return 'opposite_position_' + d.opposite_position
        self.counts['hedging_confirmed'] += 1
        return 'hedging_confirmed'

    def _offset(self, d: ServerOffset) -> str:
        """A server offset is measured from a paired timestamp, never copied from a document."""
        self.counts['offsets'] += 1
        if not (whole(d.local_s, 0) and whole(d.server_s, 0) and whole(d.observed_s, 0)):
            self.counts['evidence_invalid'] += 1
            return 'offset_invalid'
        if d.advertised_s is not None and not whole(d.advertised_s, -DAY_S, DAY_S):
            self.counts['evidence_invalid'] += 1
            return 'offset_invalid'
        derived = d.server_s - d.local_s
        if not whole(derived, -DAY_S, DAY_S):
            self.counts['evidence_invalid'] += 1
            return 'offset_invalid'
        aged = self._aged_out(d.at_s, d.observed_s, OFFSET_MAX_AGE_S, 'offset')
        if aged != 'fresh':
            return aged
        if d.advertised_s is not None and d.advertised_s != derived:
            # The advertised offset disagrees with the measured one. Keep the measurement, refuse to
            # adopt the advertisement, and block every answer that depends on the server clock.
            self.counts['offsets_disputed'] += 1
            self.offset = dict(seconds=None, state='disputed', at_s=d.at_s, observed_s=d.observed_s,
                               local_s=d.local_s, server_s=d.server_s, advertised_s=d.advertised_s)
            self.day = None
            self.refusals.append(dict(at_s=d.at_s, kind='offset', reason='disputed', symbol=None,
                                      subject=f'advertised {d.advertised_s}s, measured {derived}s'))
            self._record(d.at_s, 'offset', dict(seconds=derived, state='disputed',
                                                advertised_s=d.advertised_s))
            return 'offset_disputed'
        self.counts['offsets_proved'] += 1
        self.offset = dict(seconds=derived, state='proved', at_s=d.at_s, observed_s=d.observed_s,
                           local_s=d.local_s, server_s=d.server_s, advertised_s=d.advertised_s)
        self.day = self.day_name(d.at_s)
        self._record(d.at_s, 'offset', dict(seconds=derived, state='proved',
                                            advertised_s=d.advertised_s))
        return 'offset_proved'

    def _calendar(self, d: CalendarRead) -> str:
        self.counts['calendars'] += 1
        if not _named(d.day, DAYS) or not whole(d.observed_s, 0):
            self.counts['evidence_invalid'] += 1
            return 'calendar_invalid'
        if self.offset['state'] != 'proved':
            self.refusals.append(dict(at_s=d.at_s, kind='calendar', reason='offset_unproved',
                                      symbol=None, subject=d.day))
            return 'calendar_before_offset_proved'
        aged = self._aged_out(d.at_s, d.observed_s, CALENDAR_MAX_AGE_S, 'calendar')
        if aged != 'fresh':
            return aged
        if d.day != self.day_name(d.at_s):
            self.counts['calendars_disputed'] += 1
            self.calendar = dict(day=None, at_s=d.at_s, observed_s=d.observed_s)
            self.refusals.append(dict(at_s=d.at_s, kind='calendar', reason='disputes_offset',
                                      symbol=None,
                                      subject=f'{d.day} versus {self.day_name(d.at_s)}'))
            return 'calendar_disputes_offset'
        self.counts['calendars_read'] += 1
        self.calendar = dict(day=d.day, at_s=d.at_s, observed_s=d.observed_s)
        self._record(d.at_s, 'calendar', dict(day=d.day))
        return 'calendar_read'

    def _symbol(self, symbol, at_s: int, kind: str):
        if type(symbol) is not str or symbol not in INSTRUMENTS:
            self.counts['unknown_symbols'] += 1
            self.refusals.append(dict(at_s=at_s, kind=kind, reason='symbol_unknown',
                                      symbol=symbol if type(symbol) is str else None,
                                      subject='exact name required'))
            return None
        return symbol

    def _field(self, d: SpecField) -> str:
        self.counts['fields'] += 1
        symbol = self._symbol(d.symbol, d.at_s, 'field')
        if symbol is None:
            return 'symbol_unknown'
        if (type(d.field) is not str or d.field not in FIELDS
                or not _named(d.availability, AVAILABILITY) or not _named(d.source, SOURCES)
                or not whole(d.observed_s, 0)):
            self.counts['evidence_invalid'] += 1
            return 'field_invalid'
        if d.availability != 'present' and d.value is not None:
            self.counts['evidence_invalid'] += 1
            return 'field_invalid'
        if d.availability == 'present':
            if d.field == MODE_FIELD:
                if not _named(d.value, TRADE_MODES):
                    self.counts['evidence_invalid'] += 1
                    return 'field_invalid'
            elif not whole(d.value, 0):
                self.counts['evidence_invalid'] += 1
                return 'field_invalid'
        aged = self._aged_out(d.at_s, d.observed_s, SPEC_MAX_AGE_S, 'field')
        if aged != 'fresh':
            return aged
        entry = dict(value=d.value, availability=d.availability, source=d.source,
                     observed_s=d.observed_s, at_s=d.at_s)
        self.fields[symbol][d.field] = entry
        detail = dict(symbol=symbol, field=d.field, availability=d.availability, source=d.source)
        if d.availability == 'present':
            detail['value'] = d.value
        if d.availability == 'absent':
            self.counts['fields_absent'] += 1
            self._record(d.at_s, 'field_absent', detail)
            return 'field_absent'
        if d.availability == 'unavailable':
            self.counts['fields_unavailable'] += 1
            self.refusals.append(dict(at_s=d.at_s, kind='field', reason='unavailable',
                                      symbol=symbol, subject=d.field))
            self._record(d.at_s, 'field_unavailable', detail)
            return 'field_unavailable'
        if d.source != 'observed':
            self.counts['fields_advertised'] += 1
            self.refusals.append(dict(at_s=d.at_s, kind='field', reason='advertised_only',
                                      symbol=symbol, subject=d.field))
            self._record(d.at_s, 'field_advertised', detail)
            return 'field_advertised_only'
        self.counts['fields_observed'] += 1
        self._record(d.at_s, 'field_observed', detail)
        return 'field_recorded'

    def _session(self, d: Session) -> str:
        self.counts['sessions'] += 1
        symbol = self._symbol(d.symbol, d.at_s, 'session')
        if symbol is None:
            return 'symbol_unknown'
        if (not _named(d.day, DAYS) or not _named(d.kind, SESSION_KINDS)
                or not _named(d.source, SOURCES) or not whole(d.observed_s, 0)
                or not whole(d.open_minute, 0, MINUTES_OF_DAY)
                or not whole(d.close_minute, 0, MINUTES_OF_DAY)):
            self.counts['evidence_invalid'] += 1
            return 'session_invalid'
        aged = self._aged_out(d.at_s, d.observed_s, SPEC_MAX_AGE_S, 'session')
        if aged != 'fresh':
            return aged
        self.sessions[symbol][(d.day, d.kind)] = dict(
            day=d.day, kind=d.kind, source=d.source, open_minute=d.open_minute,
            close_minute=d.close_minute, observed_s=d.observed_s, at_s=d.at_s)
        detail = dict(symbol=symbol, day=d.day, session_kind=d.kind, source=d.source,
                      open_minute=d.open_minute, close_minute=d.close_minute)
        if d.source != 'observed':
            self.counts['sessions_advertised'] += 1
            self.refusals.append(dict(at_s=d.at_s, kind='session', reason='advertised_only',
                                      symbol=symbol, subject=f'{d.day}:{d.kind}'))
            self._record(d.at_s, 'session_advertised', detail)
            return 'session_advertised_only'
        self.counts['sessions_observed'] += 1
        self._record(d.at_s, 'session_observed', detail)
        return 'session_recorded'

    def _maintenance(self, d: Maintenance) -> str:
        symbol = self._symbol(d.symbol, d.at_s, 'maintenance')
        if symbol is None:
            return 'symbol_unknown'
        if not _named(d.day, DAYS) or not whole(d.observed_s, 0):
            self.counts['evidence_invalid'] += 1
            return 'maintenance_invalid'
        aged = self._aged_out(d.at_s, d.observed_s, SPEC_MAX_AGE_S, 'maintenance')
        if aged != 'fresh':
            return aged
        self.counts['maintenance_windows'] += 1
        self.maintenance[symbol].add(d.day)
        self._record(d.at_s, 'maintenance', dict(symbol=symbol, day=d.day))
        return 'maintenance_recorded'

    def _midnight(self, d: Midnight) -> str:
        """Only a broker-server midnight advances the day. Nothing else is a daily reset."""
        self.counts['midnights'] += 1
        if (not _named(d.day, DAYS) or not _named(d.source, MIDNIGHT_SOURCES)
                or not whole(d.observed_s, 0)):
            self.counts['evidence_invalid'] += 1
            return 'midnight_invalid'
        if d.source != 'broker_server':
            self.counts['midnights_refused'] += 1
            self.refusals.append(dict(at_s=d.at_s, kind='midnight', reason=d.source, symbol=None,
                                      subject=d.day))
            return {'swap_rollover': 'swap_rollover_is_not_a_midnight',
                    'maintenance_reopen': 'reopening_is_not_a_daily_reset',
                    'advertised': 'advertised_midnight_is_not_observed'}[d.source]
        if self.offset['state'] != 'proved':
            self.counts['midnights_refused'] += 1
            self.refusals.append(dict(at_s=d.at_s, kind='midnight', reason='offset_unproved',
                                      symbol=None, subject=d.day))
            return 'midnight_before_offset_proved'
        aged = self._aged_out(d.at_s, d.observed_s, MIDNIGHT_MAX_AGE_S, 'midnight')
        if aged != 'fresh':
            if aged == 'midnight_stale':
                self.counts['midnights_refused'] += 1
            return aged
        current = self.day
        expected = DAYS[(DAY_OF[current] + 1) % 7]
        if d.day != expected:
            self.counts['midnights_refused'] += 1
            self.refusals.append(dict(at_s=d.at_s, kind='midnight', reason='day_out_of_order',
                                      symbol=None, subject=f'{d.day} after {current}'))
            return 'midnight_day_out_of_order'
        # The observation must land at the start of the server day it names, not somewhere in it.
        server = self.server_s(d.at_s)
        start_of_day = self.day_zero_s + ((server - self.day_zero_s) // DAY_S) * DAY_S
        into_day = server - start_of_day
        if into_day > MIDNIGHT_WINDOW_S:
            self.counts['midnights_refused'] += 1
            self.refusals.append(dict(at_s=d.at_s, kind='midnight', reason='outside_the_window',
                                      symbol=None, subject=f'{into_day}s into the day'))
            return 'midnight_outside_the_window'
        self.counts['midnights_proved'] += 1
        self.day = d.day
        self._record(d.at_s, 'midnight', dict(day=d.day, source=d.source))
        return 'midnight_proved'

    def _swap(self, d: SwapRollover) -> str:
        """A commercial swap charge is its own evidence and never advances the server day."""
        self.counts['swaps'] += 1
        symbol = self._symbol(d.symbol, d.at_s, 'swap')
        if symbol is None:
            return 'symbol_unknown'
        if (not _named(d.day, DAYS) or not whole(d.long_cents, -MAX_CENTS, MAX_CENTS)
                or not whole(d.short_cents, -MAX_CENTS, MAX_CENTS)):
            self.counts['evidence_invalid'] += 1
            return 'swap_invalid'
        before = self.day
        self.counts['swaps_recorded'] += 1
        self.swaps.append(dict(at_s=d.at_s, symbol=symbol, day=d.day, long_cents=d.long_cents,
                               short_cents=d.short_cents))
        self._record(d.at_s, 'swap', dict(symbol=symbol, day=d.day, long_cents=d.long_cents,
                                          short_cents=d.short_cents))
        if self.day != before:
            raise InvalidCheckpoint('A swap rollover must never advance the server day.')
        return 'swap_recorded'

    def _query(self, d: ScopeQuery) -> str:
        symbol = self._symbol(d.symbol, d.at_s, 'scope')
        if symbol is None:
            # A query about a name outside the binding set is not a judged instrument, so it is
            # counted in neither verdict and `in_scope + out_of_scope == queries` still reconciles.
            return 'symbol_unknown'
        self.counts['queries'] += 1
        reasons = self.blocking(symbol, d.at_s)
        state = self.session_state(symbol, d.at_s)
        if reasons:
            self.counts['out_of_scope'] += 1
            self.refusals.append(dict(at_s=d.at_s, kind='scope', reason=reasons[0]['code'],
                                      symbol=symbol, subject=state))
            self._record(d.at_s, 'out_of_scope',
                         dict(symbol=symbol, reasons=[r['code'] for r in reasons], state=state))
            return 'symbol_out_of_scope'
        self.counts['in_scope'] += 1
        self._record(d.at_s, 'in_scope', dict(symbol=symbol, reasons=[], state=state))
        return 'symbol_in_scope'

    # --- review -------------------------------------------------------------------------------------
    def review(self, *, fault: bool = False) -> dict:
        at_s = self.now_s
        rows = []
        for symbol in INSTRUMENTS:
            reasons = [] if fault else self.blocking(symbol, at_s)
            state = 'unknown' if fault else self.session_state(symbol, at_s)
            fields = {field: 'unread' if fault else self.field_state(symbol, field, at_s)
                      for field in FIELDS}
            sessions = {}
            for (day, kind), entry in sorted(self.sessions[symbol].items()):
                stale = self.age(at_s, entry['observed_s'], SPEC_MAX_AGE_S) != 'fresh'
                sessions[f'{day}:{kind}'] = dict(
                    source='none' if fault else entry['source'],
                    open_minute=0 if fault else entry['open_minute'],
                    close_minute=0 if fault else entry['close_minute'],
                    state='unread' if fault else ('stale' if stale else entry['source']))
            rows.append(dict(symbol=symbol, family=FAMILY_OF[symbol], fields=fields,
                             sessions=sessions, maintenance=sorted(self.maintenance[symbol]),
                             session_state=state, blocking=reasons,
                             in_scope=not fault and not reasons and state == 'open'))
        return dict(at_s=at_s, day_zero_s=self.day_zero_s,
                    day=None if fault else self.day,
                    derived_day=None if fault else self.day_name(at_s),
                    minute_of_day=None if fault else self.minute_of_day(at_s),
                    entity=dict(self.entity), account=dict(self.account),
                    offset=dict(self.offset), calendar=dict(self.calendar),
                    instruments=list(rows), swaps=list(self.swaps),
                    reasons=list(REASONS), session_states=list(SESSION_STATES),
                    evidence=list(self.evidence), refusals=list(self.refusals),
                    counts=dict(self.counts),
                    status=STATUS_BLOCKED if fault else STATUS_READY)
