"""The supplied symbol-specification week: ten configured instruments, one fictional Friday night.

Every name, specification value, session window, offset, calendar day, entity, permission and swap
charge below is supplied fiction. This builder never inspects a symbol, reads a terminal, opens the
Calendar, measures a clock, converts a currency or sends anything.
"""

from EA.Tests.OfflineSymbolSpecification import specification as S
from EA.Tests.OfflineSymbolSpecification.specification import (
    DAYS, FIELDS, INSTRUMENTS, LOT_E6, MINUTES_OF_DAY, MODE_FIELD, Event, SpecificationBook,
)

TITLE = 'Offline symbol specification: ten instruments on one fictional Friday night'
SUBTITLE = ('What has actually been proved about each configured instrument and the account it '
            'lives on: an advertised specification value proves nothing, a reading older than its '
            'own window proves nothing, a server offset is measured from a paired timestamp rather '
            'than copied, a commercial swap rollover is not a broker-server midnight, a maintenance '
            'reopening is not a daily reset, a quote session is not a trade session, and an unproved '
            'account mode keeps every instrument out of scope. Refusals only: no terminal, no '
            'broker, no symbol inspection, no order and no send path exists here.')

# The fixture clock opens at 23:45:00 on a fictional server Friday, 900 seconds before the one
# broker-server midnight this week observes. `DAY_ZERO_S` is a fixture convention restated by the
# anchor: server second zero was the start of `DAYS[0]`, so the derived weekday is reproducible.
DAY_ZERO_S = 0
OFFSET_S = 10_800                            # server time is three hours ahead of the fixture clock
OPENED_AT_S = 1_025_100
MIDNIGHT_AT_S = OPENED_AT_S + 900            # server second 1_036_800, exactly 00:00:00 Saturday
ENTITY = 'fixture-entity-alpha'

# Supplied specification values. Volumes are in 1e-6 lots, prices in 1e-6 units, sizes in whole
# contract units. None of them came from a broker; they exist so the boundaries have something to
# be walked against.
SPECS = {
    'EURUSD': dict(contract_size=100_000, volume_min_e6=1_000, volume_step_e6=1_000,
                   volume_max_e6=200_000_000, digits=5, point_e6=10, trade_mode='full'),
    'XAUUSD': dict(contract_size=100, volume_min_e6=1_000, volume_step_e6=1_000,
                   volume_max_e6=20_000_000, digits=2, point_e6=10_000, trade_mode='full'),
    'BTCUSD': dict(contract_size=1, volume_min_e6=1_000, volume_step_e6=1_000,
                   volume_max_e6=1_000_000, digits=2, point_e6=10_000, trade_mode='full'),
    'ETHUSD': dict(contract_size=1, volume_min_e6=10_000, volume_step_e6=1_000,
                   volume_max_e6=1_000_000, digits=2, point_e6=10_000, trade_mode='full'),
}
# The week only observes four instruments in full; the other six exist so a test can prove any
# canonical instrument without inventing a second set of values.
SPECS.update({symbol: dict(contract_size=100_000, volume_min_e6=1_000, volume_step_e6=1_000,
                           volume_max_e6=200_000_000, digits=5, point_e6=10, trade_mode='full')
              for symbol in S.FAMILIES['fx'] if symbol not in SPECS})
SPECS.update({symbol: dict(SPECS[symbol], digits=3, point_e6=1_000)
              for symbol in ('USDJPY',)})
# Friday and Saturday session windows in minutes of the server day. A window whose open equals its
# close is an observed closure, which is evidence; an absent window is not.
FX_HOURS = (0, 1_320)          # 00:00-22:00
METAL_HOURS = (0, 1_290)       # 00:00-21:30
CRYPTO_HOURS = (0, MINUTES_OF_DAY)
CLOSED = (0, 0)


class Week:
    """Builds the supplied observation rows and the section map for the review file."""

    def __init__(self):
        self.rows: list[dict] = [dict(
            name='anchor',
            data=dict(instruments=list(INSTRUMENTS),
                      families={k: list(v) for k, v in S.FAMILIES.items()},
                      fields=list(FIELDS), trade_modes=list(S.TRADE_MODES),
                      availability=list(S.AVAILABILITY), sources=list(S.SOURCES),
                      session_kinds=list(S.SESSION_KINDS), days=list(DAYS),
                      account_modes=list(S.ACCOUNT_MODES), permissions=list(S.PERMISSIONS),
                      terms=list(S.TERMS), midnight_sources=list(S.MIDNIGHT_SOURCES),
                      reasons=list(S.REASONS), lot_e6=LOT_E6, day_s=S.DAY_S,
                      minutes_of_day=MINUTES_OF_DAY, day_zero_s=DAY_ZERO_S, offset_s=OFFSET_S,
                      spec_max_age_s=S.SPEC_MAX_AGE_S,
                      calendar_max_age_s=S.CALENDAR_MAX_AGE_S,
                      offset_max_age_s=S.OFFSET_MAX_AGE_S,
                      midnight_max_age_s=S.MIDNIGHT_MAX_AGE_S,
                      midnight_window_s=S.MIDNIGHT_WINDOW_S,
                      opened_at_s=OPENED_AT_S, midnight_at_s=MIDNIGHT_AT_S))]
        self.sections: list[dict] = []
        self.at = OPENED_AT_S
        self.book = S.SpecificationBook(day_zero_s=DAY_ZERO_S)

    def section(self, title: str, note: str) -> None:
        if self.sections:
            self.sections[-1]['last'] = len(self.rows) - 1
        # `rows` holds the anchor plus the observations so far, so its length is the number of the
        # observation this section will start with, and the last one already written is one less.
        self.sections.append(dict(title=title, note=note, first=len(self.rows),
                                  last=len(self.rows) - 1))

    def goto(self, at_s: int) -> None:
        """Move the fixture clock forward to an exact second. It never runs backwards."""
        if at_s < self.at:
            raise AssertionError('the fixture specification clock never runs backwards')
        self.at = at_s

    def observe(self, row_name, /, at=None, **data) -> str:
        if at is not None and at < self.at:
            raise AssertionError('the fixture specification clock never runs backwards')
        self.at = self.at + 1 if at is None else at
        row = dict(name=row_name, data=dict(at_s=self.at, **data))
        self.rows.append(row)
        return self.book.observe(Event(self.at, row_event(row_name, row['data'])))

    # --- fact helpers -------------------------------------------------------------------------------
    def entity(self, name=ENTITY, terms='verified'):
        return self.observe('entity', name=name, terms=terms)

    def account(self, mode='hedging', opposite_position='granted'):
        return self.observe('account', mode=mode, opposite_position=opposite_position)

    def offset(self, offset_s=OFFSET_S, advertised=None, age_s=0, zero=False):
        """Measure the offset from a paired timestamp. `zero` supplies a pair that derives zero."""
        local = self.at + 1
        server = local + (0 if zero else offset_s)
        return self.observe('offset', observed_s=local - age_s, local_s=local, server_s=server,
                            advertised_s=advertised, at=local)

    def calendar(self, day, age_s=0):
        return self.observe('calendar', observed_s=self.at - age_s + 1, day=day)

    def field(self, symbol, field, value=None, availability='present', source='observed',
              age_s=0):
        return self.observe('field', observed_s=self.at - age_s + 1, symbol=symbol, field=field,
                            availability=availability, source=source, value=value)

    def spec(self, symbol, **overrides):
        """Observe all seven specification fields for one instrument, in the anchor's order."""
        values = dict(SPECS[symbol], **overrides)
        return [self.field(symbol, name, values[name]) for name in FIELDS]

    def session(self, symbol, day, kind, window, source='observed', age_s=0):
        return self.observe('session', observed_s=self.at - age_s + 1, symbol=symbol, day=day,
                            kind=kind, source=source, open_minute=window[0],
                            close_minute=window[1])

    def maintenance(self, symbol, day, age_s=0):
        return self.observe('maintenance', observed_s=self.at - age_s + 1, symbol=symbol, day=day)

    def midnight(self, day, source='broker_server', age_s=0, at=None):
        return self.observe('midnight', observed_s=(at or self.at + 1) - age_s, day=day,
                            source=source, at=at)

    def swap(self, symbol, day, long_cents, short_cents):
        return self.observe('swap', symbol=symbol, day=day, long_cents=long_cents,
                            short_cents=short_cents)

    def query(self, symbol):
        return self.observe('query', symbol=symbol)


def build(week: 'Week | None' = None) -> list[dict]:
    """Build the supplied rows. `week` is filled in place so its section map can be reused."""
    w = Week() if week is None else week

    w.section('1 Ten exact names, and nothing proved yet',
              'The binding set is ten canonical instruments compared exactly: no case folding, no '
              'trimming, no prefix or suffix guessing. Before the entity, the account mode and a '
              'measured server offset exist, no instrument can be in scope and no weekday can be '
              'derived, so a Calendar reading and a broker midnight are both refused as premature '
              'and an advertised offset is refused as a dispute.')
    w.query('BTCUSD')
    w.entity(terms='unverified')
    w.entity(terms='ambiguous')
    w.entity(name='   ')
    w.account(mode='unproved', opposite_position='unproved')
    w.account(mode='netting')
    w.offset(advertised=OFFSET_S, zero=True)          # a document offset with no measured pair
    w.calendar('friday')
    w.midnight('saturday')
    w.offset(age_s=S.OFFSET_MAX_AGE_S + 1)
    w.observe('offset', observed_s=w.at + 2, local_s=w.at + 1, server_s=w.at + 1 + OFFSET_S,
              advertised_s=None, at=w.at + 1)
    w.field('eurusd', 'digits', 5)
    w.field('EURUSD.a', 'digits', 5)
    w.field('EURUSD', 'spread', 12)
    w.query('BTCUSD')

    w.section('2 The server offset is measured from a pair, never copied',
              'A paired local and server timestamp derives the offset; an advertised figure that '
              'agrees with the measurement is recorded and one that disagrees is refused as a '
              'dispute, which drops the derived weekday and every answer that depends on it. The '
              'Calendar is then read against the proved clock, and a reading that names the wrong '
              'weekday, arrives stale or arrives from the future proves nothing.')
    w.offset()
    w.calendar('saturday')
    w.calendar('friday')
    w.calendar('friday', age_s=S.CALENDAR_MAX_AGE_S + 1)
    w.observe('calendar', observed_s=w.at + 2, day='friday')
    w.calendar('funday')
    w.observe('offset', observed_s=w.at + 1, local_s=-1, server_s=w.at + 1 + OFFSET_S,
              advertised_s=None, at=w.at + 1)
    w.offset(advertised=OFFSET_S)
    w.offset(advertised=OFFSET_S - 3_600)
    w.calendar('friday')
    w.offset()
    w.calendar('friday')
    w.query('EURUSD')

    w.section('3 The broker entity, the collection terms and the account mode',
              'Retail hedging mode and opposite-position permission come from authoritative '
              'account evidence only. An unverified or ambiguous entity is recorded and refused '
              'rather than adopted, a netting reading blocks every instrument, and a denied or '
              'unproved opposite-position permission is named separately from the mode itself.')
    w.entity(terms='unverified')
    w.query('EURUSD')
    w.entity()
    w.account(opposite_position='unproved')
    w.account(opposite_position='denied')
    w.query('EURUSD')
    w.account()
    w.account(mode='retail_hedging')
    w.query('EURUSD')
    w.query('NOPE')

    w.section('4 Seven specification fields per instrument, observed rather than advertised',
              'Each instrument needs contract size, minimum volume, volume step, maximum volume, '
              'digits, point and trade mode. An advertised value is recorded and refused: it proves '
              'nothing until the same field is observed. A field the account reports as absent or '
              'unavailable is noted by name and never defaulted, a stale reading is refused, and a '
              'reading dated after its own arrival is refused as evidence from the future.')
    w.field('EURUSD', 'digits', 5, source='advertised')
    w.field('EURUSD', 'contract_size', 100_000)
    w.spec('EURUSD', digits=5)
    w.field('XAUUSD', 'contract_size', None, availability='absent')
    w.field('XAUUSD', 'contract_size', 100)
    w.field('BTCUSD', 'volume_step_e6', None, availability='unavailable')
    w.field('BTCUSD', 'volume_step_e6', 1_000)
    w.field('ETHUSD', MODE_FIELD, 'close_only')
    w.field('EURUSD', 'point_e6', 10, age_s=S.SPEC_MAX_AGE_S + 1)
    w.field('EURUSD', 'point_e6', 10)
    w.observe('field', observed_s=w.at + 2, symbol='XAUUSD', field='digits',
              availability='present', source='observed', value=2)
    w.field('BTCUSD', 'digits', -1)
    w.field('BTCUSD', 'digits', 10 ** 12)
    w.spec('XAUUSD')
    w.spec('BTCUSD')
    w.field('ETHUSD', MODE_FIELD, 'full')
    w.spec('ETHUSD', trade_mode='full')
    w.query('EURUSD')

    w.section('5 Sessions belong to one symbol, one weekday and one kind',
              'A quote session is never a trade session, and a session belongs to the symbol and '
              'weekday it was observed for: there is no global weekday switch. An advertised '
              'window, a stale window and an out-of-range window each prove nothing, and an '
              'observed maintenance window is recorded against its own weekday. At 23:45 server '
              'time on this fictional Friday the FX and gold windows have already closed while the '
              'two crypto windows run to midnight.')
    w.session('EURUSD', 'friday', 'quote', FX_HOURS)
    w.session('EURUSD', 'friday', 'trade', FX_HOURS)
    w.session('XAUUSD', 'friday', 'quote', METAL_HOURS)
    w.session('XAUUSD', 'friday', 'trade', METAL_HOURS)
    w.session('BTCUSD', 'friday', 'quote', CRYPTO_HOURS)
    w.session('BTCUSD', 'friday', 'trade', CRYPTO_HOURS)
    w.session('ETHUSD', 'friday', 'quote', CRYPTO_HOURS)
    w.session('ETHUSD', 'friday', 'trade', CRYPTO_HOURS, source='advertised')
    w.session('ETHUSD', 'friday', 'trade', CRYPTO_HOURS)
    w.session('AUDUSD', 'friday', 'quote', FX_HOURS)
    w.maintenance('NZDUSD', 'friday')
    w.maintenance('GBPUSD', 'friday', age_s=S.SPEC_MAX_AGE_S + 1)
    w.observe('maintenance', observed_s=w.at + 2, symbol='GBPUSD', day='friday')
    w.maintenance('GBPUSD', 'someday')
    w.observe('session', observed_s=w.at + 2, symbol='USDJPY', day='friday', kind='quote',
              source='observed', open_minute=0, close_minute=1_320)
    w.session('USDJPY', 'friday', 'trade', FX_HOURS, age_s=S.SPEC_MAX_AGE_S + 1)
    w.session('USDCAD', 'friday', 'trade', (0, MINUTES_OF_DAY + 1))
    w.session('USDCHF', 'friday', 'trade', FX_HOURS)
    w.session('USDCHF', 'friday', 'quote', FX_HOURS)
    w.query('AUDUSD')
    w.query('NZDUSD')
    w.query('BTCUSD')

    w.section('6 A broker-server midnight, and the Saturday it proves',
              'Only a broker-server midnight advances the day. A commercial swap rollover is '
              'recorded as its own evidence and refused as a reset, a maintenance reopening is '
              'refused as a reset, an advertised midnight is refused as unobserved, a midnight '
              'naming the wrong weekday or landing outside the first minute of the day it names is '
              'refused, and a proved midnight makes the Calendar stale until it is re-read. On the '
              'Saturday this proves, the FX and gold windows are observed closed while both crypto '
              'windows are observed open — and being closed is not being unproved.')
    w.swap('EURUSD', 'friday', -3, 1)
    w.swap('BTCUSD', 'friday', 0, 0)
    w.observe('swap', symbol='ETHUSD', day='friday', long_cents=10 ** 9, short_cents=0)
    w.midnight('saturday', source='exchange_clock')
    w.midnight('saturday', source='swap_rollover')
    w.midnight('saturday', source='maintenance_reopen')
    w.midnight('saturday', source='advertised')
    w.midnight('sunday')
    w.midnight('saturday', age_s=S.MIDNIGHT_MAX_AGE_S + 1)
    w.observe('midnight', observed_s=w.at + 2, day='saturday', source='broker_server')
    w.midnight('saturday', at=MIDNIGHT_AT_S - 10)
    w.goto(MIDNIGHT_AT_S)
    w.midnight('saturday', at=MIDNIGHT_AT_S)
    w.calendar('friday')
    w.calendar('saturday')
    w.session('EURUSD', 'saturday', 'quote', CLOSED)
    w.session('EURUSD', 'saturday', 'trade', CLOSED)
    w.session('XAUUSD', 'saturday', 'quote', CLOSED)
    w.session('XAUUSD', 'saturday', 'trade', CLOSED)
    w.session('BTCUSD', 'saturday', 'quote', CRYPTO_HOURS)
    w.session('BTCUSD', 'saturday', 'trade', CRYPTO_HOURS)
    w.session('ETHUSD', 'saturday', 'quote', CRYPTO_HOURS)
    w.session('ETHUSD', 'saturday', 'trade', CRYPTO_HOURS)
    w.session('AUDUSD', 'saturday', 'quote', CLOSED)
    w.session('USDJPY', 'saturday', 'trade', CLOSED)
    w.session('USDJPY', 'saturday', 'quote', CLOSED, age_s=S.SPEC_MAX_AGE_S - 8)
    w.field('USDCAD', 'digits', 5, age_s=S.SPEC_MAX_AGE_S - 8)
    for symbol in INSTRUMENTS:
        w.query(symbol)
    if w.sections:
        w.sections[-1]['last'] = len(w.rows) - 1
    return w.rows


def row_event(name: str, data: dict):
    """Type one supplied row. The journal validates shapes; this only constructs."""
    at = data['at_s']
    if name == 'entity':
        return S.Entity(at, data['name'], data['terms'])
    if name == 'account':
        return S.AccountMode(at, data['mode'], data['opposite_position'])
    if name == 'offset':
        return S.ServerOffset(at, data['observed_s'], data['local_s'], data['server_s'],
                              data['advertised_s'])
    if name == 'calendar':
        return S.CalendarRead(at, data['observed_s'], data['day'])
    if name == 'field':
        return S.SpecField(at, data['observed_s'], data['symbol'], data['field'],
                           data['availability'], data['source'], data['value'])
    if name == 'session':
        return S.Session(at, data['observed_s'], data['symbol'], data['day'], data['kind'],
                         data['source'], data['open_minute'], data['close_minute'])
    if name == 'maintenance':
        return S.Maintenance(at, data['observed_s'], data['symbol'], data['day'])
    if name == 'midnight':
        return S.Midnight(at, data['observed_s'], data['day'], data['source'])
    if name == 'swap':
        return S.SwapRollover(at, data['symbol'], data['day'], data['long_cents'],
                              data['short_cents'])
    return S.ScopeQuery(at, data['symbol'])


def rows() -> list[dict]:
    return build()


# Column orders for the compact per-frame rows. The review file is standalone, so the rendered
# snapshot of 138 steps cannot repeat the whole cumulative ledger 138 times: `evidence` and
# `refusals` are append-only, so a frame carries only how many of the final rows it had reached.
INVENTORY_COLUMNS = ('symbol', 'family', 'observed', 'quote', 'trade', 'state', 'scope',
                     'blocked')
CLOCK_COLUMNS = ('offset_state', 'offset_seconds', 'offset_advertised', 'offset_local',
                 'offset_server', 'day', 'derived_day', 'minute_of_day', 'calendar_day',
                 'entity_name', 'entity_terms', 'mode', 'permission')
COUNTER_ORDER = tuple(SpecificationBook().counts)


def inventory_row(row: dict, day) -> list:
    """One compact inventory line: what the page shows for one instrument on the proved weekday."""
    def cell(kind):
        entry = row['sessions'].get(f'{day}:{kind}') if day else None
        if entry is None:
            return 'never read'
        if entry['source'] != 'observed':
            return 'advertised only'
        if entry['state'] == 'stale':
            return 'stale'
        return window(entry['open_minute'], entry['close_minute'])
    return [row['symbol'], row['family'],
            sum(1 for value in row['fields'].values() if value == 'observed'),
            cell('quote'), cell('trade'), row['session_state'], 1 if row['in_scope'] else 0,
            len(row['blocking'])]


def clock_row(view: dict) -> list:
    offset, entity, account = view['offset'], view['entity'], view['account']
    return [offset['state'], offset['seconds'], offset['advertised_s'], offset['local_s'],
            offset['server_s'], view['day'], view['derived_day'], view['minute_of_day'],
            view['calendar']['day'], entity['name'], entity['terms'], account['mode'],
            account['opposite_position']]


def frames() -> list[dict]:
    """One rendered snapshot per supplied observation, replayed in order."""
    events = build()
    assert events
    book = S.SpecificationBook(day_zero_s=DAY_ZERO_S)
    out = []
    for index, row in enumerate(events[1:], start=1):
        outcome = book.observe(Event(row['data']['at_s'], row_event(row['name'], row['data'])))
        view = book.review()
        query = row['name'] == 'query' and row['data']['symbol'] in INSTRUMENTS
        subject = view['instruments'][INSTRUMENTS.index(row['data']['symbol'])] if query else None
        counts = view['counts']
        out.append(dict(index=index, at_s=row['data']['at_s'], name=row['name'],
                        outcome=outcome, summary=summary(row), facts=dict(row['data']),
                        subject=subject, clock=clock_row(view),
                        inventory=[inventory_row(r, view['day']) for r in view['instruments']],
                        swaps=len(view['swaps']), evidence_n=len(view['evidence']),
                        refusals_n=len(view['refusals']),
                        counts=[counts[key] for key in COUNTER_ORDER],
                        status=view['status']))
    return out


NAMES = {'EURUSD': 'euro', 'XAUUSD': 'gold', 'BTCUSD': 'bitcoin', 'ETHUSD': 'ether',
         'AUDUSD': 'aussie', 'GBPUSD': 'sterling', 'NZDUSD': 'kiwi', 'USDCAD': 'loonie',
         'USDCHF': 'swissie', 'USDJPY': 'yen'}


def LABELS_SYMBOL(symbol: str) -> str:
    return NAMES.get(symbol, symbol)


def lots(volume_e6) -> str:
    return repr(volume_e6) if type(volume_e6) is not int else f'{volume_e6 / LOT_E6:.6f}'


def window(open_minute, close_minute) -> str:
    if open_minute == close_minute:
        return 'closed all day'
    def hhmm(minute):
        return f'{minute // 60:02d}:{minute % 60:02d}'
    return f'{hhmm(open_minute)}-{hhmm(close_minute)}'


def money(cents) -> str:
    # A malformed row still has to be described, so a value that is not a whole number of cents is
    # shown as it arrived rather than being coerced into an amount the fixture refuses.
    if type(cents) is not int:
        return repr(cents)
    sign = '-' if cents < 0 else ''
    return f'{sign}${abs(cents) // 100}.{abs(cents) % 100:02d}'


LABELS = {
    'entity': lambda d: f'broker entity {d["name"].strip() or "(blank)"} · terms {d["terms"]}',
    'account': lambda d: f'account mode {d["mode"]} · opposite position {d["opposite_position"]}',
    'offset': lambda d: f'server offset pair {d["local_s"]} → {d["server_s"]}'
                        + (f' · advertised {d["advertised_s"]}s'
                           if d['advertised_s'] is not None else ' · no advertised figure'),
    'calendar': lambda d: f'Calendar reads {d["day"]}',
    'field': lambda d: f'{LABELS_SYMBOL(d["symbol"])} {d["field"]} '
                       + ('is ' + str(d['availability']) if d['availability'] != 'present'
                          else f'= {d["value"]!r} ({d["source"]})'),
    'session': lambda d: f'{LABELS_SYMBOL(d["symbol"])} {d["day"]} {d["kind"]} session '
                         f'{window(d["open_minute"], d["close_minute"])} ({d["source"]})',
    'maintenance': lambda d: f'{LABELS_SYMBOL(d["symbol"])} maintenance on {d["day"]}',
    'midnight': lambda d: f'{d["source"]} midnight naming {d["day"]}',
    'swap': lambda d: f'{LABELS_SYMBOL(d["symbol"])} swap rollover on {d["day"]}: long '
                      f'{money(d["long_cents"])}, short {money(d["short_cents"])}',
    'query': lambda d: f'is {LABELS_SYMBOL(d["symbol"])} in scope right now?',
}


def summary(row: dict) -> str:
    return LABELS[row['name']](row['data'])


# Every outcome the reducer can name, as the words the review file shows. The codes stay in the
# reducer and the journal; nothing rendered to a reader repeats a snake_case outcome verbatim.
OUTCOMES = {
    'entity_confirmed': ('Entity confirmed', 'A named broker entity with verified collection terms.'),
    'entity_unverified': ('Entity terms unverified',
                          'The entity is named but its terms for automated collection are not '
                          'verified, so it is recorded and refused rather than adopted.'),
    'entity_ambiguous': ('Entity terms ambiguous',
                         'Ambiguous terms are refused; the checklist requires broker clarification '
                         'rather than an assumption.'),
    'entity_invalid': ('Entity reading refused',
                       'An entity name must be a non-blank string and its terms must come from the '
                       'anchor vocabulary.'),
    'hedging_confirmed': ('Retail hedging confirmed',
                          'Hedging mode with opposite-position permission granted, from '
                          'authoritative account evidence.'),
    'netting_refuses_scope': ('Netting refuses the requirement',
                              'The design requires retail hedging mode, so a netting reading keeps '
                              'every instrument out of scope.'),
    'mode_unproved': ('Account mode unproved',
                      'An unproved mode is not a mode: nothing is assumed about hedging or netting.'),
    'opposite_position_denied': ('Opposite-position permission denied',
                                 'Permission was read and denied, which is different from never '
                                 'having been proved.'),
    'opposite_position_unproved': ('Opposite-position permission unproved',
                                   'Hedging mode alone is not permission; both are required.'),
    'account_mode_invalid': ('Account reading refused',
                             'Mode and permission must each come from the anchor vocabulary.'),
    'offset_proved': ('Server offset proved',
                      'A paired local and server timestamp derived the offset, and any advertised '
                      'figure agreed with the measurement.'),
    'offset_disputed': ('Advertised offset disputes the measurement',
                        'The copied figure disagrees with the measured pair, so the offset is '
                        'refused, the derived weekday is dropped and every answer that depends on '
                        'the server clock is blocked.'),
    'offset_stale': ('Offset measurement too old',
                     'A paired timestamp older than its own window proves nothing about the clock '
                     'now.'),
    'offset_from_the_future': ('Offset measurement dated after its arrival',
                               'A reading cannot be observed after the second it arrived.'),
    'offset_invalid': ('Offset measurement refused',
                       'Both timestamps must be whole seconds and the derived offset must fall '
                       'inside one server day.'),
    'calendar_read': ('Calendar read agrees with the proved clock',
                      'The Calendar tab named the weekday the proved offset derives.'),
    'calendar_disputes_offset': ('Calendar disputes the proved offset',
                                 'A Calendar weekday that disagrees with the derived one proves '
                                 'nothing, and the previous agreement is dropped rather than kept.'),
    'calendar_stale': ('Calendar reading too old',
                       'Calendar freshness is short-lived, so a stale reading must be re-read.'),
    'calendar_from_the_future': ('Calendar reading dated after its arrival',
                                 'A reading cannot be observed after the second it arrived.'),
    'calendar_before_offset_proved': ('Calendar read before the offset was proved',
                                      'Without a measured offset there is no weekday to agree '
                                      'with, so the reading is refused rather than adopted.'),
    'calendar_invalid': ('Calendar reading refused',
                         'A Calendar reading must name one of the seven weekdays.'),
    'field_recorded': ('Specification field observed',
                       'The field was read from the account rather than copied, so it counts.'),
    'field_advertised_only': ('Specification field only advertised',
                              'An advertised value is recorded and refused: it proves nothing until '
                              'the same field is observed.'),
    'field_absent': ('Specification field absent',
                     'The account reports no value for this field. It is noted, never defaulted.'),
    'field_unavailable': ('Specification field unavailable',
                          'The account reports the field as unavailable, which is a different '
                          'answer from absent and from never having been read.'),
    'field_stale': ('Specification reading too old',
                    'A specification is slow-moving inventory, but it still ages out over one '
                    'server day.'),
    'field_from_the_future': ('Specification reading dated after its arrival',
                              'A reading cannot be observed after the second it arrived.'),
    'field_invalid': ('Specification reading refused',
                      'The field must be one the anchor names, its availability and source must '
                      'come from the anchor vocabulary, and a present value must be a whole '
                      'non-negative number or a named trade mode.'),
    'session_recorded': ('Session window observed',
                         'One symbol, one weekday and one kind, read from the account.'),
    'session_advertised_only': ('Session window only advertised',
                                'An advertised window proves nothing; a presumed 24/7 feed is not '
                                'a session.'),
    'session_stale': ('Session reading too old',
                      'A session window still ages out over one server day.'),
    'session_from_the_future': ('Session reading dated after its arrival',
                                'A reading cannot be observed after the second it arrived.'),
    'session_invalid': ('Session reading refused',
                        'The weekday, kind and source must come from the anchor vocabulary and both '
                        'minutes must fall inside one server day.'),
    'maintenance_recorded': ('Maintenance window recorded',
                             'A maintenance notice is recorded against its own symbol and weekday.'),
    'maintenance_stale': ('Maintenance notice too old',
                          'A stale notice proves nothing about the current weekday.'),
    'maintenance_from_the_future': ('Maintenance notice dated after its arrival',
                                    'A notice cannot be observed after the second it arrived.'),
    'maintenance_invalid': ('Maintenance notice refused',
                            'The notice must name one of the seven weekdays.'),
    'midnight_proved': ('Broker-server midnight proved',
                        'A broker-server observation at the start of the weekday it names advanced '
                        'the proved day.'),
    'swap_rollover_is_not_a_midnight': ('A swap rollover is not a midnight',
                                        'Commercial swap is recorded as its own evidence and refused '
                                        'as a daily reset.'),
    'reopening_is_not_a_daily_reset': ('A maintenance reopening is not a daily reset',
                                       'Maintenance or reopening never advances daily state; only a '
                                       'verified broker-server midnight does.'),
    'advertised_midnight_is_not_observed': ('An advertised midnight is not observed',
                                            'A published reset time is not an observation of one.'),
    'midnight_before_offset_proved': ('Midnight claimed before the offset was proved',
                                      'Without a measured offset there is no server day to '
                                      'advance.'),
    'midnight_day_out_of_order': ('Midnight names the wrong weekday',
                                  'A proved midnight must name the weekday after the current proved '
                                  'one; it cannot skip or repeat a day.'),
    'midnight_outside_the_window': ('Midnight observation lands inside the day',
                                    'The observation must arrive at the start of the server day it '
                                    'names, not somewhere in the middle of it.'),
    'midnight_stale': ('Midnight observation too old',
                       'A midnight must be reported promptly or it proves nothing about the day.'),
    'midnight_from_the_future': ('Midnight observation dated after its arrival',
                                 'A midnight cannot be observed after the second it arrived.'),
    'midnight_invalid': ('Midnight observation refused',
                         'The weekday and the source must each come from the anchor vocabulary.'),
    'swap_recorded': ('Swap rollover recorded',
                      'A commercial swap charge is its own evidence and never advances the day.'),
    'swap_invalid': ('Swap rollover refused',
                     'The weekday must be named and both charges must be whole cents inside one '
                     'server day of value.'),
    'symbol_in_scope': ('Instrument in scope',
                        'Every specification field was observed and is fresh, both of today\'s '
                        'sessions were observed, the market is open right now, and the entity, the '
                        'terms, the account mode, the permission, the offset and the Calendar all '
                        'agree.'),
    'symbol_out_of_scope': ('Instrument out of scope',
                            'At least one named reason blocks it. Being closed is a reason; being '
                            'unproved is a different one, and the review keeps them apart.'),
    'symbol_unknown': ('Name outside the binding set',
                       'Only the ten canonical instruments, compared exactly, are judged. A '
                       'lower-case name, a suffixed variant or a ninth code is refused before any '
                       'evidence is looked at.'),
}

REASONS = {
    'entity_unconfirmed': ('Broker entity unconfirmed',
                           'No entity has been read, so nothing may be treated as account evidence.'),
    'terms_unverified': ('Collection terms unverified',
                         'Unverified or ambiguous terms block every instrument until clarified.'),
    'hedging_mode_unproved': ('Retail hedging mode unproved',
                              'The design requires retail hedging mode; netting or an unproved mode '
                              'blocks scope.'),
    'opposite_position_unproved': ('Opposite-position permission unproved',
                                   'Hedging mode without the permission is not enough.'),
    'server_offset_unproved': ('Server offset unproved',
                               'No paired timestamp has derived the offset, so no weekday, no '
                               'minute and no session answer exists.'),
    'server_offset_disputed': ('Server offset disputed',
                               'An advertised figure disagreed with the measurement, so the clock '
                               'is refused rather than guessed at.'),
    'calendar_unread': ('Calendar unread for this day',
                        'The Calendar tab has not been read for the proved weekday, or its reading '
                        'is stale or disputes the offset.'),
    'field_missing': ('Specification field missing',
                      'Never read, or read as absent. Noted, never defaulted.'),
    'field_unavailable': ('Specification field unavailable',
                          'The account reports it as unavailable, which is its own answer.'),
    'field_advertised_only': ('Specification field only advertised',
                              'A copied value proves nothing until the same field is observed.'),
    'field_stale': ('Specification field stale',
                    'The reading is older than one server day.'),
    'trade_mode_blocks': ('Trade mode blocks new entries',
                          'Anything other than full trading — disabled, close-only, long-only or '
                          'short-only — blocks scope.'),
    'session_unobserved': ('Session window unobserved',
                           'One weekday and one kind has never been read for this symbol.'),
    'session_advertised_only': ('Session window only advertised',
                                'A published window is not an observed one.'),
    'session_stale': ('Session window stale', 'The window reading is older than one server day.'),
    'session_closed': ('Market closed on the proved weekday',
                       'An observed closure. This is a session state, not missing evidence.'),
    'maintenance_window': ('Maintenance window on the proved weekday',
                           'A recorded maintenance notice blocks new entries on that weekday.'),
}

STATUSES = {
    'specification_review_ready_no_send_path': ('Specification review ready — no send path',
                                                'The week was replayed and reviewed. Nothing here '
                                                'inspects a symbol, reads a terminal, opens the '
                                                'Calendar, measures a clock or places an order.'),
    'blocked': ('Blocked by a fault injection',
                'A dependency fault empties every derived answer, so no instrument can be in '
                'scope and no reason is reported.'),
}


def payload() -> dict:
    week = Week()
    events = build(week)
    book = week.book                      # `build` already replayed every row through it.
    view = book.review()
    return dict(title=TITLE, subtitle=SUBTITLE, view=view, frames=frames(),
                sections=week.sections, events=events[1:], anchor=events[0]['data'],
                refusals=book.refusals, evidence=view['evidence'],
                instruments=list(INSTRUMENTS),
                families={k: list(v) for k, v in S.FAMILIES.items()},
                fields=list(FIELDS), days=list(DAYS), specs={k: dict(v) for k, v in SPECS.items()},
                outcomes={k: list(v) for k, v in OUTCOMES.items()},
                reasons={k: list(v) for k, v in REASONS.items()},
                statuses={k: list(v) for k, v in STATUSES.items()},
                counter_order=list(COUNTER_ORDER),
                inventory_columns=list(INVENTORY_COLUMNS), clock_columns=list(CLOCK_COLUMNS),
                lot_e6=LOT_E6, offset_s=OFFSET_S, day_zero_s=DAY_ZERO_S)
