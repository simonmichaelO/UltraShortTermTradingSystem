"""The synthetic floating-P/L, stressed-cost and daily-target week (D-043).

One fictional account day walked from a proved $100.00 day-start equity to a latched $160.00 daily
target and then across three more day rolls, over supplied marks, supplied costs and supplied swap
charges. Every number below is fiction; the reducer derives the floating profit, the marked equity,
the latch and the realised equity from them and nothing else.
"""

from dataclasses import asdict

from EA.Tests.OfflineFloatingTarget.floating import (
    COST_PERCENT, DAY_S, EVIDENCE_OUTCOMES, LOT_E6, MARK_MAX_AGE_S, MAX_STRESS, OPEN_REASONS,
    OUTCOMES, REASONS, REFUSAL_OUTCOMES, SILENT_OUTCOMES, STATUSES, STATUS_READY, SYMBOLS,
    TARGET_PERCENT, Close, DayRoll, DayStart, Event, FloatingBook, Mark, Open, Stress, Target,
)

# The one-line human summary the timeline and the jump list show for each supplied fact.
ROW_NAMES = {'day_start': 'day-start equity', 'target': 'daily target',
             'stress': 'stress multiplier', 'open': 'entry candidate', 'mark': 'price mark',
             'close': 'close', 'roll': 'day roll'}

DAY_ZERO_S = 0
OPENED_AT_S = 2_000_100
DAY_START_MINOR = 10_000          # $100.00 in cents
TARGET_MINOR = 16_000             # $160.00: the only figure equivalent to 160% of the day start


class Week:
    """Collects journal rows in order and refuses to run the fixture clock backwards."""

    def __init__(self) -> None:
        self.rows: list[dict] = []
        self.sections: list[dict] = []
        self.at = 0

    def section(self, title: str, note: str) -> None:
        if self.sections:
            self.sections[-1]['last'] = len(self.rows) - 1
        self.sections.append(dict(title=title, note=note, first=len(self.rows),
                                  last=len(self.rows) - 1))

    def observe(self, name: str, data, /) -> None:
        at = data.at_s
        assert at > self.at, f'the fixture clock never runs backwards: {at} after {self.at}'
        self.at = at
        self.rows.append(dict(name=name, data=asdict(data)))


def _week() -> Week:
    w = Week()
    at = OPENED_AT_S

    # --- 1: the day start, and a target that must be an equivalence ------------------------------
    w.section('A day start, and a target that must be equivalent to it',
              'The daily target is accepted only when target * 100 equals day_start * 160, checked '
              'as a cross-product, so a target that merely feels right is a mismatch. A roll, a '
              'target or an entry before the day start is premature rather than wrong, and a proved '
              'day start is never restated.')
    w.observe('roll', DayRoll(at)); at += 1
    w.observe('target', Target(at, TARGET_MINOR)); at += 1
    w.observe('open', Open(at, 'FXGOLD', 'buy', LOT_E6, 200_000, 10, 30)); at += 1
    w.observe('day_start', DayStart(at, -100)); at += 1
    w.observe('day_start', DayStart(at, DAY_START_MINOR)); at += 1
    w.observe('open', Open(at, 'FXGOLD', 'buy', LOT_E6, 200_000, 10, 30)); at += 1
    w.observe('target', Target(at, TARGET_MINOR - 100)); at += 1
    w.observe('target', Target(at, TARGET_MINOR + 100)); at += 1
    w.observe('target', Target(at, TARGET_MINOR)); at += 1
    w.observe('day_start', DayStart(at, DAY_START_MINOR)); at += 1
    w.observe('target', Target(at, TARGET_MINOR)); at += 1
    w.observe('stress', Stress(at, 0)); at += 1
    w.observe('stress', Stress(at, 2)); at += 1

    # --- 2: candidate costs judged at the stress multiplier --------------------------------------
    w.section('A candidate cost is judged at the stress multiplier, as a cross-product',
              'The stressed cost is cost * multiplier and must stay inside 5% of marked equity, '
              'compared as judged * 100 > marked * 5 so no budget is ever rounded first. The '
              'boundary is inclusive at its own edge: at multiplier two against $100.00 marked '
              'equity, a judged cost of 250 fits and 251 is refused.')
    w.observe('open', Open(at, 'FXGOLD', 'buy', LOT_E6, 200_000, 166, 30)); at += 1
    w.observe('open', Open(at, 'BTCUSD', 'sell', LOT_E6, 300_000, 246, 40)); at += 1
    w.observe('open', Open(at, 'BTCUSD', 'sell', LOT_E6, 300_000, 245, 40)); at += 1
    w.observe('open', Open(at, 'FXGOLD', 'buy', LOT_E6, 200_000, 10, 30)); at += 1
    w.observe('open', Open(at, 'NOPE', 'buy', LOT_E6, 200_000, 10, 30)); at += 1
    w.observe('open', Open(at, 'ETHUSD', 'buy', 0, 400_000, 10, 50)); at += 1
    w.observe('stress', Stress(at, 1)); at += 1
    w.observe('open', Open(at, 'ETHUSD', 'buy', 10_000, 400_000, 479, 50)); at += 1
    w.observe('stress', Stress(at, MAX_STRESS)); at += 1
    w.observe('stress', Stress(at, MAX_STRESS + 2)); at += 1

    # --- 3: marks, floating profit and the inclusive latch ---------------------------------------
    w.section('Marks move floating profit, and the target latch is inclusive at its edge',
              'A mark is a supplied whole number of cents with its own observed second; the '
              'floating profit is derived from the supplied entry, side and volume, and a mark '
              'whose floating profit is not a whole number of cents is refused. Marked equity that '
              'reaches the equivalent target latches the day on the exact cent: $160.00 and not '
              '$159.99.')
    w.observe('mark', Mark(at, at, 'FXGOLD', 204_000)); at += 1
    w.observe('mark', Mark(at, at, 'BTCUSD', 302_000)); at += 1
    w.observe('mark', Mark(at, at, 'BTCUSD', 297_111)); at += 1
    w.observe('mark', Mark(at, at - MARK_MAX_AGE_S - 1, 'FXGOLD', 205_000)); at += 1
    w.observe('mark', Mark(at, at + 1, 'FXGOLD', 205_000)); at += 1
    w.observe('mark', Mark(at, at, 'ETHUSD', 400_050)); at += 1
    w.observe('mark', Mark(at, at, 'ETHUSD', 400_100)); at += 1

    # --- 4: after the latch, management keeps working and a dip never unlatches -------------------
    w.section('After the latch, new entries are off and management is not',
              'A latched day refuses every new entry, including one whose stressed cost is tiny, '
              'while closes keep applying. Realising a gain spends the floating profit and pays the '
              'close cost, so marked equity can dip back below the target; the latch holds until '
              'the day rolls.')
    w.observe('close', Close(at, 'FXGOLD', 20)); at += 1
    w.observe('open', Open(at, 'FXGOLD', 'buy', LOT_E6, 200_000, 10, 30)); at += 1
    w.observe('close', Close(at, 'BTCUSD', 20)); at += 1
    w.observe('open', Open(at, 'BTCUSD', 'sell', LOT_E6, 300_000, 10, 40)); at += 1
    w.observe('close', Close(at, 'FXGOLD', 0)); at += 1
    w.observe('close', Close(at, 'FXGOLD', -5)); at += 1
    w.observe('mark', Mark(at, at, 'FXGOLD', 204_000)); at += 1
    w.observe('mark', Mark(at, at, 'ETHUSD', 400_200)); at += 1

    # --- 5: a day roll charges the supplied swap and clears the latch -----------------------------
    w.section('A day roll charges the supplied swap per open position and clears the latch',
              'The roll is its own fact: it charges each open position\'s supplied swap in cents, '
              'advances the fixture day by exactly one and clears the latch without re-arming it, '
              'so the next day has to reach the equivalent target again on its own marks. The '
              'stressed ceiling is re-read at the new marked equity, and the multiplier bites '
              'exactly where the cross-product says.')
    w.observe('roll', DayRoll(at)); at += 1
    w.observe('open', Open(at, 'FXGOLD', 'buy', LOT_E6, 200_000, 400, 30)); at += 1
    w.observe('stress', Stress(at, 1)); at += 1
    w.observe('open', Open(at, 'FXGOLD', 'buy', LOT_E6, 200_000, 700, 30)); at += 1
    w.observe('open', Open(at, 'BTCUSD', 'sell', LOT_E6, 300_000, 761, 40)); at += 1
    w.observe('open', Open(at, 'BTCUSD', 'sell', LOT_E6, 300_000, 760, 40)); at += 1
    w.observe('mark', Mark(at, at, 'FXGOLD', 201_000)); at += 1
    w.observe('mark', Mark(at, at, 'BTCUSD', 299_443)); at += 1
    w.observe('open', Open(at, 'ETHUSD', 'buy', 10_000, 400_000, 5, 50)); at += 1
    w.observe('roll', DayRoll(at)); at += 1
    w.observe('mark', Mark(at, at, 'FXGOLD', 201_700)); at += 1
    w.observe('roll', DayRoll(at)); at += 1

    # --- 6: malformed rows keep their own names, and the counters reconcile -----------------------
    w.section('Malformed rows keep their own names, and every counter reconciles',
              'A negative day start, a repeated target, an out-of-range stress multiplier, a mark '
              'without a position, a negative mark and a negative close cost are each refused or '
              'discounted under their own name and counted in their own bucket; none of them moves '
              'the book. An entry offered after the latch is refused by the latch before its shape '
              'is ever read, because the blocking reasons arrive in one fixed order. The week ends '
              'flat, with every position closed, one realised loss booked at exactly the last '
              'floating figure, and every latch recorded.')
    w.observe('day_start', DayStart(at, -100)); at += 1
    w.observe('target', Target(at, TARGET_MINOR)); at += 1
    w.observe('stress', Stress(at, -1)); at += 1
    w.observe('close', Close(at, 'FXGOLD', 0)); at += 1
    w.observe('open', Open(at, 'FXGOLD', 'buy', LOT_E6, -5, 5, 30)); at += 1
    w.observe('mark', Mark(at, at, 'FXGOLD', 201_700)); at += 1
    w.observe('mark', Mark(at, at, 'BTCUSD', -1)); at += 1
    w.observe('close', Close(at, 'BTCUSD', -5)); at += 1
    w.observe('close', Close(at, 'BTCUSD', 0)); at += 1
    w.observe('mark', Mark(at, at, 'ETHUSD', 399_700)); at += 1
    w.observe('close', Close(at, 'ETHUSD', 1)); at += 1
    w.observe('close', Close(at, 'ETHUSD', 0)); at += 1
    if w.sections:
        w.sections[-1]['last'] = len(w.rows) - 1
    return w


def build() -> list[dict]:
    """The week's supplied rows, in order: `{'name': kind, 'data': supplied facts}`."""
    return _week().rows


def row_event(name: str, d: dict):
    """Rebuild the typed fact a stored row carries."""
    if name == 'day_start':
        return DayStart(d['at_s'], d['minor'])
    if name == 'target':
        return Target(d['at_s'], d['minor'])
    if name == 'stress':
        return Stress(d['at_s'], d['multiplier'])
    if name == 'open':
        return Open(d['at_s'], d['symbol'], d['side'], d['volume_e6'], d['entry_minor'],
                    d['cost_minor'], d['swap_minor'])
    if name == 'mark':
        return Mark(d['at_s'], d['observed_s'], d['symbol'], d['minor'])
    if name == 'close':
        return Close(d['at_s'], d['symbol'], d['cost_minor'])
    return DayRoll(d['at_s'])


def rows() -> list[dict]:
    return build()


def sections() -> list[dict]:
    """The six parts of the day, with one-based inclusive frame numbers the page can use as-is."""
    return [dict(title=section['title'], note=section['note'], first=section['first'] + 1,
                 last=section['last'] + 1) for section in _week().sections]


POSITION_COLUMNS = ('symbol', 'side', 'volume_e6', 'entry_minor', 'swap_minor', 'mark_minor',
                    'floating_minor')
COUNTER_ORDER = tuple(FloatingBook().counts)


def position_row(row: dict) -> list:
    return [row['symbol'], row['side'], row['volume_e6'], row['entry_minor'], row['swap_minor'],
            row['mark_minor'], row['floating_minor']]


def frame_view(view: dict) -> dict:
    """The review this frame was rendered from, in fixed column order and never cumulative."""
    return dict(day=view['day'], start=view['day_start_minor'], stress=view['stress'],
                equity=view['equity_minor'], marked=view['marked_equity_minor'],
                target=view['target_minor'], latched=1 if view['latched'] else 0,
                realised=view['realised_minor'], costs=view['costs_paid'],
                swaps=view['swaps_paid'],
                positions=[position_row(r) for r in view['positions']],
                counts=[view['counts'][key] for key in COUNTER_ORDER],
                evidence_n=len(view['evidence']), refusals_n=len(view['refusals']))


def money(cents) -> str:
    """Whole cents as a dollar figure, with a true minus sign for a loss."""
    if type(cents) is not int:
        return repr(cents)
    sign = '\u2212' if cents < 0 else ''
    absolute = abs(cents)
    return f'{sign}${absolute // 100}.{absolute % 100:02d}'


def summary(name: str, outcome: str, facts: dict) -> str:
    """One line for the timeline: what arrived, and what the reducer made of it."""
    if name == 'open':
        head = ('entry ' + str(facts['symbol']) + ' ' + str(facts['side']) + ' · cost '
                + money(facts['cost_minor']))
    elif name == 'mark':
        head = 'mark ' + str(facts['symbol']) + ' at ' + money(facts['minor'])
    elif name == 'close':
        head = 'close ' + str(facts['symbol']) + ' · cost ' + money(facts['cost_minor'])
    elif name == 'target':
        head = 'target ' + money(facts['minor'])
    elif name == 'day_start':
        head = 'day start ' + money(facts['minor'])
    elif name == 'stress':
        head = 'stress multiplier ' + str(facts['multiplier'])
    else:
        head = 'day roll'
    return head + ' · ' + OUTCOMES[outcome][0].lower()


def frames() -> list[dict]:
    events = build()
    assert events
    book = FloatingBook()
    out = []
    for index, row in enumerate(events, start=1):
        data = row['data']
        fact = row_event(row['name'], data)
        # The judgement and the reason order are read at arrival, before the fact moves the book.
        judgement = book.cost_judgement(fact) if row['name'] == 'open' else None
        reasons = book.open_reasons(fact) if row['name'] == 'open' else None
        outcome = book.observe(Event(data['at_s'], fact))
        view = book.review()
        out.append(dict(index=index, at_s=data['at_s'], name=row['name'], outcome=outcome,
                        status=STATUS_READY, facts=dict(data),
                        summary=summary(row['name'], outcome, data),
                        judgement=judgement, reasons=reasons, view=frame_view(view)))
    return out


def payload() -> dict:
    events = build()
    book = FloatingBook()
    for row in events:
        book.observe(Event(row['data']['at_s'], row_event(row['name'], row['data'])))
    view = book.review()
    return dict(frames=frames(), sections=sections(), evidence=view['evidence'],
                refusals=view['refusals'],
                outcomes={key: list(value) for key, value in OUTCOMES.items()},
                reasons={key: list(value) for key, value in REASONS.items()},
                statuses={key: list(value) for key, value in STATUSES.items()},
                reason_order=list(OPEN_REASONS),
                refusal_outcomes=sorted(REFUSAL_OUTCOMES),
                evidence_outcomes=sorted(EVIDENCE_OUTCOMES),
                silent_outcomes=sorted(SILENT_OUTCOMES),
                counter_order=list(COUNTER_ORDER),
                position_columns=list(POSITION_COLUMNS), symbols=list(SYMBOLS),
                cost_percent=COST_PERCENT, target_percent=TARGET_PERCENT, max_stress=MAX_STRESS,
                mark_max_age_s=MARK_MAX_AGE_S, lot_e6=LOT_E6, day_s=DAY_S,
                day_zero_s=DAY_ZERO_S, opened_at_s=OPENED_AT_S,
                day_start_minor=DAY_START_MINOR, target_minor=TARGET_MINOR)
