"""A synthetic floating-P/L, stressed-cost and daily-target reducer: supplied cents only.

This models the Stage 1 exit checklist's remaining risk cases as refusals over supplied fictional
facts: a day-start equity, a daily target that must be *equivalent* to 160% of that day start
rather than merely supplied, positions whose floating profit or loss is derived from a supplied
entry, a supplied mark and a supplied side, candidate costs judged at a supplied stress multiplier
against a cross-product ceiling, and a target latch that turns new entries off for the day while
leaving management alone. A mark older than its window proves nothing, a mark whose floating
profit is not a whole number of cents is refused, a day roll charges the supplied swap per open
position and clears the latch, and nothing here is ever priced, converted, sent or closed by the
review itself.

Nothing here connects to a terminal, reads a broker, prices an instrument, converts a currency,
places an order or sends anything. Every equity, mark, cost, swap and target is supplied fiction.
"""

from dataclasses import dataclass

from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, whole

LOT_E6 = 1_000_000
DAY_S = 86_400

# The three instruments the fixture prices in whole cents per lot. Names are compared exactly.
SYMBOLS = ('FXGOLD', 'BTCUSD', 'ETHUSD')
SIDES = ('buy', 'sell')

# A candidate's cost is judged at the supplied stress multiplier, and the stressed figure must stay
# inside this percentage of marked equity, compared as a cross-product rather than a rounded budget.
COST_PERCENT = 5
# The daily target is accepted only when `target * 100 == day_start * TARGET_PERCENT`, so a target
# can never be a number somebody felt like: it is an equivalence, checked as a cross-product.
TARGET_PERCENT = 160
MAX_STRESS = 3
MARK_MAX_AGE_S = 3

STATUS_READY = 'floating_review_ready_no_send_path'
STATUS_BLOCKED = 'blocked'

OPEN_REASONS = ('no_day_start', 'no_target', 'target_reached', 'stressed_cost',
                'symbol_already_open', 'shape')

# Human titles and one-line notes for every outcome, in the reducer's own words. The page renders
# these and never invents a title of its own, so a wording change is a reducer change.
OUTCOMES = {
    'day_start_proved': (
        'The day-start equity is proved',
        'A whole positive number of cents, supplied once. Every realised and marked figure below '
        'is derived from it, and it is never restated.'),
    'day_start_already_proved': (
        'The day start was already proved',
        'A second day-start reading is refused even when it agrees: one day has one opening '
        'balance, and a restatement is not new evidence.'),
    'day_start_invalid': (
        'The day-start reading is malformed',
        'Zero, a negative figure, a fraction of a cent or a non-number proves nothing. It is '
        'counted and discarded, and it records no refusal.'),
    'target_proved': (
        'The daily target is equivalent to the day start',
        'Accepted only because target times one hundred equals the day start times one hundred '
        'and sixty. The target is an equivalence, not a number somebody supplied.'),
    'target_mismatch': (
        'The supplied target is not equivalent',
        'One cent away from the equivalence is a different target and is refused under its own '
        'name. Nothing is rounded, tolerated or snapped to the nearest figure.'),
    'target_before_day_start': (
        'A target arrived before the day start',
        'Premature rather than wrong: without an opening balance there is nothing for a daily '
        'target to be equivalent to.'),
    'target_already_proved': (
        'The target was already proved',
        'A second target is refused even when it agrees, so the day keeps the one equivalence it '
        'proved first.'),
    'stress_applied': (
        'The stress multiplier is applied',
        'Every candidate cost is judged at this multiplier until another reading replaces it. It '
        'changes the judgement, never the book.'),
    'stress_invalid': (
        'The stress reading is out of range',
        'Below one, above the greatest multiplier, fractional or a non-number: the previous '
        'multiplier stands and nothing is recorded.'),
    'position_opened': (
        'The entry is accepted',
        'The stressed cost stayed inside the ceiling, the symbol was free and the day was not '
        'latched, so the position holds exactly the supplied side, volume, entry and swap.'),
    'open_refused_stressed_cost': (
        'The stressed cost breaches the ceiling',
        'Cost times multiplier against five percent of marked equity, compared as a cross-product '
        'so no budget is rounded first. The boundary is inclusive: the cent that fits, fits.'),
    'open_refused_target_reached': (
        'The daily target is reached, so new entries are off',
        'Management is not off: closes, marks and rolls keep applying. Only new entries stop for '
        'the rest of the day.'),
    'open_refused_already_open': (
        'This symbol already has a position',
        'One position per symbol, so a second candidate is refused before its cost is judged.'),
    'open_before_day_start': (
        'An entry arrived before the day start',
        'Premature rather than wrong: with no opening balance there is no marked equity and no '
        'ceiling to judge a cost against.'),
    'open_before_target': (
        'An entry arrived before the target was proved',
        'The daily target is proved from the day start before any entry is judged, so an entry '
        'cannot be assessed against a target that does not exist yet.'),
    'open_invalid': (
        'The entry is malformed',
        'A name outside the binding set, a side that is not buy or sell, a non-positive or '
        'fractional volume, or a negative price, cost or swap. Nothing is opened and nothing is '
        'recorded as a refusal.'),
    'mark_applied': (
        'The mark is adopted and the floating figure moves',
        'A whole number of cents, observed inside its window, on an open position, whose floating '
        'profit is itself a whole number of cents.'),
    'mark_stale': (
        'The mark is older than its window',
        'A reading older than three seconds proves nothing about the price now, so it is counted '
        'and discarded rather than adopted.'),
    'mark_from_the_future': (
        'The mark is dated after its arrival',
        'An observation cannot be newer than the second it arrived at. It is counted and '
        'discarded, and it records no refusal.'),
    'mark_without_position': (
        'A mark arrived for a symbol with no position',
        'There is no entry, side or volume to derive a floating figure from, so the price is '
        'refused rather than stored.'),
    'mark_float_not_whole': (
        'The floating figure is not a whole number of cents',
        'The derived profit would need a fraction of a cent, so the mark is refused instead of '
        'rounded. Nothing is truncated in the account\'s favour.'),
    'mark_invalid': (
        'The mark is malformed',
        'A negative or fractional price, a non-number, an unobserved second or a name outside the '
        'binding set. It is counted and discarded.'),
    'position_closed': (
        'The position is closed and booked',
        'The close books exactly the last floating figure and pays exactly its supplied cost, '
        'then the position and its mark are both gone.'),
    'close_without_position': (
        'A close arrived for a symbol with no position',
        'There is nothing to close, so nothing is booked and the refusal is named.'),
    'close_invalid': (
        'The close cost is malformed',
        'A negative, fractional or non-numeric cost is refused. Management is never a way to '
        'smuggle a figure into the book.'),
    'roll_applied': (
        'The day rolls over',
        'Every open position is charged exactly its supplied swap, the day advances by one and '
        'the latch is cleared. A roll carries no price evidence, so it cannot latch the day it '
        'opens.'),
    'roll_before_day_start': (
        'A roll arrived before the day start',
        'Premature rather than wrong: with no opening balance there is no day to roll and no swap '
        'to charge.'),
}

# The blocking reasons an entry candidate can carry, in the one fixed order `open_reasons` reports.
REASONS = {
    'no_day_start': ('No proved day start',
                     'Without an opening balance there is no equity and no ceiling to judge '
                     'against.'),
    'no_target': ('No proved daily target',
                  'The target must be proved equivalent to the day start before an entry is '
                  'judged.'),
    'target_reached': ('The daily target is reached',
                       'New entries are off for this day; management stays on.'),
    'stressed_cost': ('The stressed cost breaches the ceiling',
                      'Cost times multiplier must stay inside five percent of marked equity.'),
    'symbol_already_open': ('This symbol already has a position',
                            'One position per symbol at a time.'),
    'shape': ('The supplied facts are malformed',
              'A name, side, volume, entry, cost or swap that is not a whole acceptable figure.'),
}

STATUSES = {
    STATUS_READY: ('Review ready · no send path',
                   'Every figure on this page is derived from supplied fiction and is only read.'),
    STATUS_BLOCKED: ('Blocked by a fault injection',
                     'The derived answers are emptied on purpose; the book itself is untouched.'),
}


# Every outcome `observe` can return, split by what it records. A refusal appends one row to the
# blocking ledger, evidence appends one row to the adopted ledger, and a silent outcome only moves
# its counter: nothing about it is claimed as proof, and nothing about it is claimed as a refusal.
REFUSAL_OUTCOMES = frozenset((
    'day_start_already_proved', 'target_before_day_start', 'target_mismatch',
    'target_already_proved', 'open_before_day_start', 'open_before_target',
    'open_refused_target_reached', 'open_refused_stressed_cost', 'open_refused_already_open',
    'open_invalid', 'mark_without_position', 'mark_float_not_whole', 'close_without_position',
    'roll_before_day_start',
))
EVIDENCE_OUTCOMES = frozenset((
    'day_start_proved', 'target_proved', 'stress_applied', 'position_opened', 'mark_applied',
    'position_closed', 'roll_applied',
))
SILENT_OUTCOMES = frozenset((
    'day_start_invalid', 'stress_invalid', 'mark_invalid', 'mark_from_the_future', 'mark_stale',
    'close_invalid',
))


@dataclass(frozen=True, slots=True)
class DayStart:
    at_s: int
    minor: int


@dataclass(frozen=True, slots=True)
class Target:
    at_s: int
    minor: int


@dataclass(frozen=True, slots=True)
class Stress:
    at_s: int
    multiplier: int


@dataclass(frozen=True, slots=True)
class Open:
    at_s: int
    symbol: str
    side: str
    volume_e6: int
    entry_minor: int
    cost_minor: int
    swap_minor: int


@dataclass(frozen=True, slots=True)
class Mark:
    at_s: int
    observed_s: int
    symbol: str
    minor: int


@dataclass(frozen=True, slots=True)
class Close:
    at_s: int
    symbol: str
    cost_minor: int


@dataclass(frozen=True, slots=True)
class DayRoll:
    at_s: int


class Event:
    """One supplied observation: a whole second and the fact that arrived at it."""

    __slots__ = ('at_s', 'data')

    def __init__(self, at_s: int, data):
        self.at_s = at_s
        self.data = data


def _named(value, vocab) -> bool:
    return type(value) is str and value in vocab


class FloatingBook:
    """One synthetic day, walked from a proved day-start equity to a latched daily target."""

    def __init__(self) -> None:
        self.now_s = 0
        self.day = 1
        self.day_start_minor: int | None = None
        self.target_minor: int | None = None
        self.stress = 1
        self.positions: dict[str, dict] = {}
        self.marks: dict[str, dict] = {}
        self.latched_day: int | None = None
        self.realized_minor = 0
        self.costs_paid = 0
        self.swaps_paid = 0
        self.evidence: list[dict] = []
        self.refusals: list[dict] = []
        self.counts = dict(
            day_starts=0, day_starts_proved=0, day_starts_invalid=0, day_starts_repeat=0,
            targets=0, targets_proved=0, targets_mismatched=0, targets_premature=0,
            targets_repeat=0,
            stress_readings=0, stress_applied=0, stress_invalid=0,
            opens=0, opens_placed=0, opens_premature=0, opens_stressed=0, opens_target=0,
            opens_duplicate=0, opens_invalid=0,
            marks=0, marks_applied=0, marks_stale=0, marks_future=0, marks_unpositioned=0,
            marks_invalid=0, marks_fractional=0,
            closes=0, closes_applied=0, closes_unpositioned=0, closes_invalid=0,
            rolls=0, rolls_applied=0, rolls_premature=0, swaps_charged=0,
            target_latches=0, realised_positive=0, realised_negative=0)

    # --- derived facts ----------------------------------------------------------------------------
    @property
    def equity_minor(self):
        """Realised equity: the day start plus what closes actually booked, minus what they paid."""
        if self.day_start_minor is None:
            return None
        return self.day_start_minor + self.realized_minor - self.costs_paid - self.swaps_paid

    def floating_minor(self, symbol: str):
        """The open position's floating profit or loss in whole cents, or None without a mark."""
        position = self.positions.get(symbol)
        mark = self.marks.get(symbol)
        if position is None or mark is None:
            return None
        delta = mark['minor'] - position['entry_minor']
        if position['side'] == 'sell':
            delta = -delta
        return delta * position['volume_e6'] // LOT_E6

    @property
    def marked_equity_minor(self):
        equity = self.equity_minor
        if equity is None:
            return None
        return equity + sum(self.floating_minor(symbol) or 0 for symbol in self.positions)

    def stressed_cost(self, cost_minor: int) -> int:
        return cost_minor * self.stress

    def cost_judgement(self, d) -> dict:
        """The stressed-cost arithmetic for one candidate, exactly as the reducer compares it.

        Both sides of the comparison are cross-products of whole cents, so nothing is ever divided,
        rounded or turned into a budget before it is judged.
        """
        marked = self.marked_equity_minor
        judged = self.stressed_cost(d.cost_minor) if whole(d.cost_minor, 0) else None
        both = judged is not None and marked is not None
        return dict(cost_minor=d.cost_minor if whole(d.cost_minor, 0) else None,
                    multiplier=self.stress, judged_minor=judged, marked_minor=marked,
                    cost_percent=COST_PERCENT,
                    lhs=None if not both else judged * 100,
                    rhs=None if marked is None else marked * COST_PERCENT,
                    fits=None if not both else judged * 100 <= marked * COST_PERCENT)

    def open_reasons(self, d: Open) -> list:
        """Every reason this candidate cannot open, in one fixed order."""
        reasons = []
        shaped = (_named(d.symbol, SYMBOLS) and _named(d.side, SIDES)
                  and whole(d.volume_e6, 1) and whole(d.entry_minor, 0)
                  and whole(d.cost_minor, 0) and whole(d.swap_minor, 0))
        if self.day_start_minor is None:
            reasons.append(dict(code='no_day_start', subject='no opening balance proved'))
        if self.target_minor is None:
            reasons.append(dict(code='no_target', subject='no equivalent target proved'))
        if self.latched_day == self.day:
            reasons.append(dict(code='target_reached', subject=f'day {self.day} is latched'))
        if shaped and self.marked_equity_minor is not None:
            judged = self.stressed_cost(d.cost_minor)
            if judged * 100 > self.marked_equity_minor * COST_PERCENT:
                reasons.append(dict(code='stressed_cost',
                                    subject=f'{judged} cents stressed against '
                                            f'{self.marked_equity_minor} cents marked'))
        if d.symbol in self.positions:
            reasons.append(dict(code='symbol_already_open',
                                subject=f'{d.symbol} is already open'))
        if not shaped:
            reasons.append(dict(code='shape', subject='the supplied facts are malformed'))
        return reasons

    # --- observation ------------------------------------------------------------------------------
    def observe(self, event) -> str:
        """Accept an `Event` envelope or the bare fact it carries, and nothing else."""
        data = event.data if isinstance(event, Event) else event
        if not hasattr(data, 'at_s'):
            raise InvalidCheckpoint('Not a floating-target observation.')
        at_s = data.at_s
        if not whole(at_s, 1):
            raise InvalidCheckpoint('Every observation needs a whole positive second.')
        if isinstance(event, Event):
            if not whole(event.at_s, 1):
                raise InvalidCheckpoint('Every observation needs a whole positive second.')
            if event.at_s != at_s:
                raise InvalidCheckpoint('An envelope must carry the same second as its fact.')
        if at_s < self.now_s:
            raise InvalidCheckpoint('The fixture floating clock never runs backwards.')
        # Resolve the handler before the clock moves, so an unrecognised fact cannot advance time.
        handlers = {DayStart: self._day_start, Target: self._target, Stress: self._stress,
                    Open: self._open, Mark: self._mark, Close: self._close, DayRoll: self._roll}
        if type(data) not in handlers:
            raise InvalidCheckpoint('Not a floating-target observation.')
        handler = handlers[type(data)]
        self.now_s = at_s
        return handler(data)

    def _record(self, at_s: int, kind: str, detail: dict) -> None:
        self.evidence.append(dict(at_s=at_s, kind=kind, **detail))

    def _refuse(self, at_s: int, kind: str, reason: str, symbol, subject: str) -> None:
        self.refusals.append(dict(at_s=at_s, kind=kind, reason=reason, symbol=symbol,
                                  subject=subject))

    def _age(self, at_s: int, observed_s: int) -> str:
        gap = at_s - observed_s
        if gap < 0:
            return 'future'
        if gap > MARK_MAX_AGE_S:
            return 'stale'
        return 'fresh'

    def _day_start(self, d: DayStart) -> str:
        self.counts['day_starts'] += 1
        if not whole(d.minor, 1):
            self.counts['day_starts_invalid'] += 1
            return 'day_start_invalid'
        if self.day_start_minor is not None:
            self.counts['day_starts_repeat'] += 1
            self._refuse(d.at_s, 'day_start', 'already_proved', None,
                         f'{d.minor} cents after {self.day_start_minor} cents was proved')
            return 'day_start_already_proved'
        self.day_start_minor = d.minor
        self.counts['day_starts_proved'] += 1
        self._record(d.at_s, 'day_start', dict(minor=d.minor))
        return 'day_start_proved'

    def _target(self, d: Target) -> str:
        self.counts['targets'] += 1
        if self.day_start_minor is None:
            self.counts['targets_premature'] += 1
            self._refuse(d.at_s, 'target', 'before_day_start', None,
                         f'{d.minor} cents with no opening balance')
            return 'target_before_day_start'
        if self.target_minor is not None:
            self.counts['targets_repeat'] += 1
            self._refuse(d.at_s, 'target', 'already_proved', None,
                         f'{d.minor} cents after {self.target_minor} cents was proved')
            return 'target_already_proved'
        if not whole(d.minor, 1) or d.minor * 100 != self.day_start_minor * TARGET_PERCENT:
            self.counts['targets_mismatched'] += 1
            self._refuse(d.at_s, 'target', 'not_equivalent', None,
                         f'{d.minor} cents against an equivalence of '
                         f'{self.day_start_minor * TARGET_PERCENT // 100} cents')
            return 'target_mismatch'
        self.target_minor = d.minor
        self.counts['targets_proved'] += 1
        self._record(d.at_s, 'target', dict(minor=d.minor))
        self._latch(d.at_s)
        return 'target_proved'

    def _stress(self, d: Stress) -> str:
        self.counts['stress_readings'] += 1
        if not whole(d.multiplier, 1) or d.multiplier > MAX_STRESS:
            self.counts['stress_invalid'] += 1
            return 'stress_invalid'
        self.stress = d.multiplier
        self.counts['stress_applied'] += 1
        self._record(d.at_s, 'stress', dict(multiplier=d.multiplier))
        return 'stress_applied'

    def _open(self, d: Open) -> str:
        self.counts['opens'] += 1
        reasons = self.open_reasons(d)
        if reasons:
            first = reasons[0]['code']
            if first == 'no_day_start' or first == 'no_target':
                self.counts['opens_premature'] += 1
                self._refuse(d.at_s, 'open', first, d.symbol if _named(d.symbol, SYMBOLS) else None,
                              reasons[0]['subject'])
                if first == 'no_day_start':
                    return 'open_before_day_start'
                return 'open_before_target'
            if first == 'target_reached':
                self.counts['opens_target'] += 1
                self._refuse(d.at_s, 'open', 'target_reached', d.symbol,
                             f'day {self.day} is latched')
                return 'open_refused_target_reached'
            if first == 'stressed_cost':
                self.counts['opens_stressed'] += 1
                self._refuse(d.at_s, 'open', 'stressed_cost', d.symbol, reasons[0]['subject'])
                return 'open_refused_stressed_cost'
            if first == 'symbol_already_open':
                self.counts['opens_duplicate'] += 1
                self._refuse(d.at_s, 'open', 'symbol_already_open', d.symbol,
                             f'{d.symbol} is already open')
                return 'open_refused_already_open'
            self.counts['opens_invalid'] += 1
            self._refuse(d.at_s, 'open', 'shape', d.symbol if _named(d.symbol, SYMBOLS) else None,
                         'the supplied facts are malformed')
            return 'open_invalid'
        self.positions[d.symbol] = dict(side=d.side, volume_e6=d.volume_e6,
                                        entry_minor=d.entry_minor, swap_minor=d.swap_minor,
                                        cost_minor=d.cost_minor, opened_s=d.at_s)
        self.marks.pop(d.symbol, None)
        self.costs_paid += d.cost_minor
        self.counts['opens_placed'] += 1
        self._record(d.at_s, 'open', dict(symbol=d.symbol, side=d.side, volume_e6=d.volume_e6,
                                          entry_minor=d.entry_minor, cost_minor=d.cost_minor,
                                          swap_minor=d.swap_minor,
                                          stressed=self.stressed_cost(d.cost_minor)))
        return 'position_opened'

    def _mark(self, d: Mark) -> str:
        self.counts['marks'] += 1
        if not _named(d.symbol, SYMBOLS) or not whole(d.minor, 0) or not whole(d.observed_s, 0):
            self.counts['marks_invalid'] += 1
            return 'mark_invalid'
        if d.symbol not in self.positions:
            self.counts['marks_unpositioned'] += 1
            self._refuse(d.at_s, 'mark', 'without_position', d.symbol,
                         f'{d.minor} cents with no position')
            return 'mark_without_position'
        aged = self._age(d.at_s, d.observed_s)
        if aged == 'future':
            self.counts['marks_future'] += 1
            return 'mark_from_the_future'
        if aged == 'stale':
            self.counts['marks_stale'] += 1
            return 'mark_stale'
        position = self.positions[d.symbol]
        delta = d.minor - position['entry_minor']
        if position['side'] == 'sell':
            delta = -delta
        if (delta * position['volume_e6']) % LOT_E6:
            self.counts['marks_fractional'] += 1
            self._refuse(d.at_s, 'mark', 'float_not_whole_cents', d.symbol,
                         f'{delta} cents by {position["volume_e6"]} is not whole cents')
            return 'mark_float_not_whole'
        self.marks[d.symbol] = dict(minor=d.minor, observed_s=d.observed_s, at_s=d.at_s)
        self.counts['marks_applied'] += 1
        self._record(d.at_s, 'mark', dict(symbol=d.symbol, minor=d.minor,
                                          floating=self.floating_minor(d.symbol)))
        self._latch(d.at_s)
        return 'mark_applied'

    def _close(self, d: Close) -> str:
        self.counts['closes'] += 1
        if not whole(d.cost_minor, 0):
            self.counts['closes_invalid'] += 1
            return 'close_invalid'
        if not _named(d.symbol, SYMBOLS) or d.symbol not in self.positions:
            self.counts['closes_unpositioned'] += 1
            self._refuse(d.at_s, 'close', 'without_position',
                         d.symbol if _named(d.symbol, SYMBOLS) else None,
                         f'{d.cost_minor} cents with no position')
            return 'close_without_position'
        floating = self.floating_minor(d.symbol) or 0
        self.realized_minor += floating
        self.costs_paid += d.cost_minor
        if floating > 0:
            self.counts['realised_positive'] += 1
        elif floating < 0:
            self.counts['realised_negative'] += 1
        del self.positions[d.symbol]
        self.marks.pop(d.symbol, None)
        self.counts['closes_applied'] += 1
        self._record(d.at_s, 'close', dict(symbol=d.symbol, floating=floating,
                                           cost_minor=d.cost_minor))
        self._latch(d.at_s)
        return 'position_closed'

    def _roll(self, d: DayRoll) -> str:
        self.counts['rolls'] += 1
        if self.day_start_minor is None:
            self.counts['rolls_premature'] += 1
            self._refuse(d.at_s, 'roll', 'before_day_start', None,
                         f'day {self.day} with no opening balance')
            return 'roll_before_day_start'
        charged = 0
        for symbol in sorted(self.positions):
            charged += self.positions[symbol]['swap_minor']
        self.swaps_paid += charged
        self.counts['swaps_charged'] += charged
        self.day += 1
        self.latched_day = None
        self.counts['rolls_applied'] += 1
        self._record(d.at_s, 'roll', dict(day=self.day, swaps=charged))
        # A roll never latches the day it opens: the new day has to reach the equivalent target
        # again on its own supplied marks or closes.
        return 'roll_applied'

    def _latch(self, at_s: int) -> None:
        """Once marked equity reaches the target, new entries are off for the day. Management is
        not: closes keep working, and a later dip below the target never unlatches the day.

        The comparison is `marked >= target` on whole cents, so the latch is inclusive at its own
        edge: one cent below the equivalent target leaves entries on."""
        if self.latched_day == self.day or self.target_minor is None:
            return
        marked = self.marked_equity_minor
        if marked is not None and marked >= self.target_minor:
            self.latched_day = self.day
            self.counts['target_latches'] += 1
            self._record(at_s, 'target_latch', dict(day=self.day, marked=marked,
                                                    target=self.target_minor))

    # --- review -------------------------------------------------------------------------------------
    def review(self, *, fault: bool = False) -> dict:
        positions = []
        for symbol in SYMBOLS:
            position = self.positions.get(symbol)
            if position is None:
                continue
            positions.append(dict(symbol=symbol, side=position['side'],
                                  volume_e6=position['volume_e6'],
                                  entry_minor=position['entry_minor'],
                                  swap_minor=position['swap_minor'],
                                  mark_minor=None if fault or symbol not in self.marks
                                  else self.marks[symbol]['minor'],
                                  floating_minor=None if fault else self.floating_minor(symbol)))
        marked = None if fault else self.marked_equity_minor
        return dict(at_s=self.now_s, day=self.day, day_start_minor=self.day_start_minor,
                    target_minor=self.target_minor, stress=self.stress,
                    equity_minor=None if fault else self.equity_minor,
                    marked_equity_minor=marked,
                    latched=False if fault else self.latched_day == self.day,
                    positions=positions, realised_minor=None if fault else self.realized_minor,
                    costs_paid=None if fault else self.costs_paid,
                    swaps_paid=None if fault else self.swaps_paid,
                    cost_percent=COST_PERCENT, target_percent=TARGET_PERCENT,
                    max_stress=MAX_STRESS, mark_max_age_s=MARK_MAX_AGE_S,
                    evidence=list(self.evidence), refusals=list(self.refusals),
                    counts=dict(self.counts),
                    status=STATUS_BLOCKED if fault else STATUS_READY)
