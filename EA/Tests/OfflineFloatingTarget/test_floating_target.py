"""Fixture tests for the D-043 offline floating-target week.

These tests never price an instrument, read a terminal, convert a currency or send anything. They
replay supplied fictional facts through the reducer and pin the answer it gives, then re-open the
sealed journal in a fresh process and pin the answer again.
"""

from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import re
import unittest

from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, canonical_json
from EA.Tests.OfflineFloatingTarget import cases as C
from EA.Tests.OfflineFloatingTarget import floating as F
from EA.Tests.OfflineFloatingTarget import journal as J
from EA.Tests.OfflineFloatingTarget.floating import (
    LOT_E6, SYMBOLS, Close, DayRoll, DayStart, Event, FloatingBook, Mark, Open, Stress, Target,
)

# The first blocking reason each refused entry outcome must name, in the reducer's fixed order.
FIRST_REASON = {'open_before_day_start': 'no_day_start', 'open_before_target': 'no_target',
                'open_refused_target_reached': 'target_reached',
                'open_refused_stressed_cost': 'stressed_cost',
                'open_refused_already_open': 'symbol_already_open', 'open_invalid': 'shape'}

OPEN = C.OPENED_AT_S
START = C.DAY_START_MINOR
TARGET = C.TARGET_MINOR
ROWS = C.rows()
PAYLOAD = C.payload()
FRAMES = C.frames()
FINAL = FRAMES[-1]['view']
COUNTS = dict(zip(C.COUNTER_ORDER, FINAL['counts']))
HERE = Path(__file__).resolve().parent


def book():
    return FloatingBook()


def proved(at=OPEN):
    b = book()
    b.observe(DayStart(at, START))
    b.observe(Target(at + 1, TARGET))
    return b


def with_position(at=OPEN, symbol='FXGOLD', side='buy', volume=LOT_E6, entry=200_000, cost=100,
                  swap=30):
    b = proved(at)
    b.observe(Open(at + 2, symbol, side, volume, entry, cost, swap))
    return b


class TestTheControlFacts(unittest.TestCase):
    def test_the_percentages_windows_and_units_are_the_ones_the_design_names(self):
        self.assertEqual(F.COST_PERCENT, 5)
        self.assertEqual(F.TARGET_PERCENT, 160)
        self.assertEqual(F.MAX_STRESS, 3)
        self.assertEqual(F.MARK_MAX_AGE_S, 3)
        self.assertEqual(F.LOT_E6, 1_000_000)
        self.assertEqual(F.DAY_S, 86_400)
        self.assertEqual(F.SYMBOLS, ('FXGOLD', 'BTCUSD', 'ETHUSD'))
        self.assertEqual(F.SIDES, ('buy', 'sell'))
        self.assertEqual(C.DAY_START_MINOR, 10_000)
        self.assertEqual(C.TARGET_MINOR, 16_000)

    def test_the_status_vocabulary_is_pinned_word_for_word(self):
        self.assertEqual(F.STATUS_READY, 'floating_review_ready_no_send_path')
        self.assertEqual(F.STATUS_BLOCKED, 'blocked')
        self.assertEqual(set(F.STATUSES), {F.STATUS_READY, F.STATUS_BLOCKED})
        self.assertEqual(proved(OPEN).review()['status'], 'floating_review_ready_no_send_path')
        self.assertEqual(proved(OPEN).review(fault=True)['status'], 'blocked')

    def test_the_outcome_vocabulary_is_partitioned_by_what_it_records(self):
        source = (HERE / 'floating.py').read_text(encoding='utf-8')
        handlers = source[source.index('    def _day_start('):source.index('    def _latch(')]
        returned = set(re.findall(r"return '([a-z_]+)'", handlers))
        self.assertEqual(returned, F.REFUSAL_OUTCOMES | F.EVIDENCE_OUTCOMES | F.SILENT_OUTCOMES)
        self.assertEqual(len(returned), 27)
        for pair in ((F.REFUSAL_OUTCOMES, F.EVIDENCE_OUTCOMES),
                     (F.REFUSAL_OUTCOMES, F.SILENT_OUTCOMES),
                     (F.EVIDENCE_OUTCOMES, F.SILENT_OUTCOMES)):
            self.assertEqual(pair[0] & pair[1], frozenset())

    def test_every_outcome_the_week_produces_is_a_named_one(self):
        produced = {frame['outcome'] for frame in FRAMES}
        self.assertTrue(produced <= F.REFUSAL_OUTCOMES | F.EVIDENCE_OUTCOMES | F.SILENT_OUTCOMES)
        self.assertEqual(len(produced), 27)

    def test_the_blocking_reasons_arrive_in_one_fixed_order(self):
        self.assertEqual(F.OPEN_REASONS, ('no_day_start', 'no_target', 'target_reached',
                                          'stressed_cost', 'symbol_already_open', 'shape'))
        fresh = book()
        self.assertEqual([r['code'] for r in fresh.open_reasons(
            Open(OPEN, 'FXGOLD', 'buy', LOT_E6, 200_000, 10, 30))],
            ['no_day_start', 'no_target'])
        latched = proved(OPEN)
        latched.observe(Open(OPEN + 2, 'FXGOLD', 'buy', LOT_E6, 200_000, 10, 30))
        latched.observe(Mark(OPEN + 3, OPEN + 3, 'FXGOLD', 216_000))
        self.assertEqual(latched.latched_day, latched.day)
        # The latch answers before the duplicate symbol and before the shape are ever read.
        self.assertEqual([r['code'] for r in latched.open_reasons(
            Open(OPEN + 4, 'FXGOLD', 'buy', -5, -1, -1, -1))],
            ['target_reached', 'symbol_already_open', 'shape'])

    def test_a_latched_day_refuses_a_malformed_entry_under_the_latch_name(self):
        latched = proved(OPEN)
        latched.observe(Open(OPEN + 2, 'FXGOLD', 'buy', LOT_E6, 200_000, 0, 30))
        latched.observe(Mark(OPEN + 3, OPEN + 3, 'FXGOLD', 216_000))
        self.assertEqual(latched.observe(Open(OPEN + 4, 'FXGOLD', 'buy', -5, -1, -1, -1)),
                         'open_refused_target_reached')
        self.assertEqual(latched.counts['opens_target'], 1)
        self.assertEqual(latched.counts['opens_invalid'], 0)


class TestTheDayStartAndTheTarget(unittest.TestCase):
    def test_a_day_start_is_proved_once_and_never_restated(self):
        b = book()
        self.assertEqual(b.observe(DayStart(OPEN, START)), 'day_start_proved')
        self.assertEqual(b.day_start_minor, START)
        self.assertEqual(b.equity_minor, START)
        self.assertEqual(b.observe(DayStart(OPEN + 1, START)), 'day_start_already_proved')
        self.assertEqual(b.counts['day_starts_proved'], 1)
        self.assertEqual(b.counts['day_starts_repeat'], 1)
        self.assertEqual(len(b.refusals), 1)
        self.assertEqual(b.refusals[0]['reason'], 'already_proved')

    def test_a_day_start_must_be_a_whole_positive_number_of_cents(self):
        b = book()
        for minor in (0, -100, 1.5, True, '100', None):
            with self.subTest(minor=minor):
                self.assertEqual(b.observe(DayStart(OPEN, minor)), 'day_start_invalid')
        self.assertIsNone(b.day_start_minor)
        self.assertIsNone(b.equity_minor)
        self.assertIsNone(b.marked_equity_minor)
        self.assertEqual(b.counts['day_starts_invalid'], 6)
        self.assertEqual(b.refusals, [])

    def test_the_target_is_an_equivalence_at_every_scale(self):
        for start, target in ((10_000, 16_000), (1_000, 1_600), (100, 160), (5_000, 8_000),
                              (12_345, 19_752)):
            with self.subTest(start=start):
                b = book()
                b.observe(DayStart(OPEN, start))
                self.assertEqual(b.observe(Target(OPEN + 1, target)), 'target_proved')
                self.assertEqual(b.target_minor, target)
                self.assertEqual(target * 100, start * F.TARGET_PERCENT)

    def test_a_target_that_merely_feels_right_is_a_mismatch(self):
        fresh = book()
        fresh.observe(DayStart(OPEN, START))
        for minor in (TARGET - 100, TARGET + 100, TARGET - 1, TARGET + 1, 0, -TARGET, 1.5):
            with self.subTest(minor=minor):
                self.assertEqual(fresh.observe(Target(OPEN + 1, minor)), 'target_mismatch')
        self.assertIsNone(fresh.target_minor)
        self.assertEqual(fresh.counts['targets_mismatched'], 7)
        self.assertEqual(len(fresh.refusals), 7)
        self.assertEqual({r['reason'] for r in fresh.refusals}, {'not_equivalent'})

    def test_a_target_or_an_entry_before_the_day_start_is_premature_rather_than_wrong(self):
        b = book()
        self.assertEqual(b.observe(Target(OPEN, TARGET)), 'target_before_day_start')
        self.assertEqual(b.observe(Open(OPEN + 1, 'FXGOLD', 'buy', LOT_E6, 200_000, 10, 30)),
                         'open_before_day_start')
        self.assertEqual(b.observe(DayStart(OPEN + 2, START)), 'day_start_proved')
        self.assertEqual(b.observe(Open(OPEN + 3, 'FXGOLD', 'buy', LOT_E6, 200_000, 10, 30)),
                         'open_before_target')
        self.assertEqual(b.counts['opens_premature'], 2)
        self.assertEqual(b.counts['opens_placed'], 0)
        self.assertEqual(b.observe(Target(OPEN + 4, TARGET)), 'target_proved')
        self.assertEqual(b.observe(Open(OPEN + 5, 'FXGOLD', 'buy', LOT_E6, 200_000, 10, 30)),
                         'position_opened')

    def test_a_second_target_is_refused_even_when_it_agrees(self):
        b = proved(OPEN)
        self.assertEqual(b.observe(Target(OPEN + 2, TARGET)), 'target_already_proved')
        self.assertEqual(b.counts['targets_repeat'], 1)
        self.assertEqual(b.counts['targets_proved'], 1)


class TestTheStressedCostCeiling(unittest.TestCase):
    def test_the_ceiling_is_inclusive_at_its_own_edge_at_every_multiplier(self):
        for stress, fits, over in ((1, 500, 501), (2, 250, 251), (3, 166, 167)):
            with self.subTest(stress=stress):
                for cost, outcome in ((fits, 'position_opened'),
                                      (over, 'open_refused_stressed_cost')):
                    b = proved(OPEN)
                    b.observe(Stress(OPEN + 2, stress))
                    self.assertEqual(
                        b.observe(Open(OPEN + 3, 'FXGOLD', 'buy', LOT_E6, 200_000, cost, 30)),
                        outcome)
                    self.assertEqual(len(b.positions), 1 if outcome == 'position_opened' else 0)

    def test_the_ceiling_is_re_read_after_every_paid_cost(self):
        b = proved(OPEN)
        b.observe(Stress(OPEN + 2, 2))
        b.observe(Open(OPEN + 3, 'FXGOLD', 'buy', LOT_E6, 200_000, 166, 30))
        # Marked equity is now 9834 cents, so a judged cost of 491 fits and 492 does not.
        self.assertEqual(b.marked_equity_minor, 9_834)
        self.assertEqual(b.observe(Open(OPEN + 4, 'BTCUSD', 'sell', LOT_E6, 300_000, 245, 40)),
                         'position_opened')
        self.assertEqual(b.observe(Open(OPEN + 5, 'ETHUSD', 'buy', LOT_E6, 400_000, 246, 50)),
                         'open_refused_stressed_cost')
        self.assertEqual(b.counts['opens_stressed'], 1)

    def test_the_stressed_cost_is_the_supplied_cost_times_the_multiplier(self):
        b = proved(OPEN)
        self.assertEqual(b.stressed_cost(166), 166)
        b.observe(Stress(OPEN + 2, 3))
        self.assertEqual(b.stressed_cost(166), 498)
        self.assertEqual(b.stress, 3)

    def test_the_stress_multiplier_stays_inside_its_bounds(self):
        b = proved(OPEN)
        for multiplier in (0, -1, F.MAX_STRESS + 1, 1.5, True, '2', None):
            with self.subTest(multiplier=multiplier):
                self.assertEqual(b.observe(Stress(OPEN + 2, multiplier)), 'stress_invalid')
        self.assertEqual(b.stress, 1)
        self.assertEqual(b.counts['stress_invalid'], 7)
        self.assertEqual(b.refusals, [])
        self.assertEqual(b.observe(Stress(OPEN + 3, F.MAX_STRESS)), 'stress_applied')
        self.assertEqual(b.stress, F.MAX_STRESS)
        self.assertEqual(b.observe(Stress(OPEN + 4, 1)), 'stress_applied')
        self.assertEqual(b.stress, 1)

    def test_an_open_with_a_bad_shape_is_refused_under_its_own_name(self):
        b = proved(OPEN)
        base = dict(symbol='FXGOLD', side='buy', volume_e6=LOT_E6, entry_minor=200_000,
                    cost_minor=10, swap_minor=30)
        for change in (dict(symbol='NOPE'), dict(symbol='fxgold'), dict(side='sideways'),
                       dict(volume_e6=0), dict(volume_e6=-LOT_E6), dict(volume_e6=1.5),
                       dict(entry_minor=-5), dict(cost_minor=-1), dict(swap_minor=-1),
                       dict(cost_minor=True)):
            with self.subTest(**change):
                self.assertEqual(b.observe(Open(OPEN + 2, **{**base, **change})), 'open_invalid')
        self.assertEqual(len(b.positions), 0)
        self.assertEqual(b.counts['opens_invalid'], 10)
        self.assertEqual(len(b.refusals), 10)
        self.assertEqual({r['reason'] for r in b.refusals}, {'shape'})

    def test_a_symbol_holds_one_position_at_a_time(self):
        b = with_position()
        self.assertEqual(b.observe(Open(OPEN + 3, 'FXGOLD', 'sell', LOT_E6, 200_000, 10, 30)),
                         'open_refused_already_open')
        self.assertEqual(len(b.positions), 1)
        self.assertEqual(b.positions['FXGOLD']['side'], 'buy')
        self.assertEqual(b.counts['opens_duplicate'], 1)

    def test_an_open_pays_exactly_its_supplied_cost_and_clears_an_old_mark(self):
        b = with_position(cost=166)
        b.observe(Mark(OPEN + 3, OPEN + 3, 'FXGOLD', 204_000))
        self.assertEqual(b.costs_paid, 166)
        b.observe(Close(OPEN + 4, 'FXGOLD', 0))
        b.observe(Open(OPEN + 5, 'FXGOLD', 'sell', LOT_E6, 200_000, 10, 30))
        self.assertIsNone(b.floating_minor('FXGOLD'))
        self.assertEqual(b.positions['FXGOLD']['side'], 'sell')


class TestMarksAndFloatingProfit(unittest.TestCase):
    def test_the_side_decides_the_sign_of_the_floating_profit(self):
        buy = with_position(side='buy')
        buy.observe(Mark(OPEN + 3, OPEN + 3, 'FXGOLD', 204_000))
        self.assertEqual(buy.floating_minor('FXGOLD'), 4_000)
        sell = with_position(side='sell')
        sell.observe(Mark(OPEN + 3, OPEN + 3, 'FXGOLD', 204_000))
        self.assertEqual(sell.floating_minor('FXGOLD'), -4_000)
        sell.observe(Mark(OPEN + 4, OPEN + 4, 'FXGOLD', 196_000))
        self.assertEqual(sell.floating_minor('FXGOLD'), 4_000)

    def test_every_derived_figure_is_a_whole_number_of_cents_and_never_a_float(self):
        b = with_position()
        b.observe(Mark(OPEN + 3, OPEN + 3, 'FXGOLD', 204_000))
        for value in (b.floating_minor('FXGOLD'), b.equity_minor, b.marked_equity_minor,
                      b.stressed_cost(166)):
            with self.subTest(value=value):
                self.assertIs(type(value), int)
        b.observe(Close(OPEN + 4, 'FXGOLD', 20))
        for value in (b.realized_minor, b.costs_paid, b.swaps_paid, b.equity_minor,
                      b.marked_equity_minor):
            with self.subTest(value=value):
                self.assertIs(type(value), int)
        rolled = proved(OPEN)
        rolled.observe(Open(OPEN + 2, 'FXGOLD', 'buy', LOT_E6, 200_000, 0, 30))
        rolled.observe(DayRoll(OPEN + 3))
        self.assertIs(type(rolled.swaps_paid), int)

    def test_the_volume_scales_the_floating_profit(self):
        b = with_position(volume=10_000)
        b.observe(Mark(OPEN + 3, OPEN + 3, 'FXGOLD', 200_100))
        self.assertEqual(b.floating_minor('FXGOLD'), 1)
        b.observe(Mark(OPEN + 4, OPEN + 4, 'FXGOLD', 201_000))
        self.assertEqual(b.floating_minor('FXGOLD'), 10)
        big = with_position(volume=3 * LOT_E6)
        big.observe(Mark(OPEN + 3, OPEN + 3, 'FXGOLD', 201_000))
        self.assertEqual(big.floating_minor('FXGOLD'), 3_000)

    def test_a_mark_without_a_position_or_without_a_mark_proves_nothing(self):
        b = proved(OPEN)
        self.assertIsNone(b.floating_minor('FXGOLD'))
        self.assertEqual(b.observe(Mark(OPEN + 2, OPEN + 2, 'FXGOLD', 204_000)),
                         'mark_without_position')
        self.assertEqual(b.counts['marks_unpositioned'], 1)
        self.assertEqual(len(b.refusals), 1)
        placed = with_position()
        self.assertIsNone(placed.floating_minor('FXGOLD'))
        self.assertEqual(placed.marked_equity_minor, START - 100)

    def test_a_mark_whose_floating_profit_is_not_whole_cents_is_refused(self):
        b = with_position(volume=10_000)
        self.assertEqual(b.observe(Mark(OPEN + 3, OPEN + 3, 'FXGOLD', 200_050)),
                         'mark_float_not_whole')
        self.assertNotIn('FXGOLD', b.marks)
        self.assertIsNone(b.floating_minor('FXGOLD'))
        self.assertEqual(b.counts['marks_fractional'], 1)
        self.assertEqual(len(b.refusals), 1)
        self.assertEqual(b.refusals[0]['reason'], 'float_not_whole_cents')

    def test_a_fractional_floating_figure_names_the_signed_gap_it_refused(self):
        buy = with_position(volume=10_000)
        self.assertEqual(buy.observe(Mark(OPEN + 3, OPEN + 3, 'FXGOLD', 200_050)),
                         'mark_float_not_whole')
        self.assertEqual(buy.refusals[-1]['subject'], '50 cents by 10000 is not whole cents')
        sell = with_position(side='sell', volume=10_000, entry=300_000)
        self.assertEqual(sell.observe(Mark(OPEN + 3, OPEN + 3, 'FXGOLD', 300_050)),
                         'mark_float_not_whole')
        # A sell flips the gap before it is refused, so the subject names the flipped figure.
        self.assertEqual(sell.refusals[-1]['subject'], '-50 cents by 10000 is not whole cents')

    def test_the_mark_window_is_inclusive_at_three_seconds(self):
        for age, outcome in ((0, 'mark_applied'), (3, 'mark_applied'), (4, 'mark_stale')):
            with self.subTest(age=age):
                b = with_position()
                at = OPEN + 10
                self.assertEqual(b.observe(Mark(at, at - age, 'FXGOLD', 204_000)), outcome)
                self.assertEqual(b.floating_minor('FXGOLD'), 4_000 if age <= 3 else None)

    def test_a_mark_from_the_future_is_refused(self):
        b = with_position()
        self.assertEqual(b.observe(Mark(OPEN + 3, OPEN + 4, 'FXGOLD', 204_000)),
                         'mark_from_the_future')
        self.assertNotIn('FXGOLD', b.marks)
        self.assertEqual(b.counts['marks_future'], 1)
        self.assertEqual(b.refusals, [])

    def test_a_malformed_mark_is_refused_by_the_reducer(self):
        b = with_position()
        for minor in (-1, 1.5, True, 'x', None):
            with self.subTest(minor=minor):
                self.assertEqual(b.observe(Mark(OPEN + 3, OPEN + 3, 'FXGOLD', minor)),
                                 'mark_invalid')
        self.assertEqual(b.observe(Mark(OPEN + 3, OPEN + 3, 'NOPE', 204_000)), 'mark_invalid')
        self.assertEqual(b.observe(Mark(OPEN + 3, 1.5, 'FXGOLD', 204_000)), 'mark_invalid')
        self.assertEqual(b.counts['marks_invalid'], 7)
        self.assertEqual(b.refusals, [])

    def test_marked_equity_is_equity_plus_every_open_floating_profit(self):
        b = proved(OPEN)
        b.observe(Open(OPEN + 2, 'FXGOLD', 'buy', LOT_E6, 200_000, 100, 30))
        b.observe(Open(OPEN + 3, 'BTCUSD', 'sell', LOT_E6, 300_000, 100, 40))
        self.assertEqual(b.equity_minor, START - 200)
        self.assertEqual(b.marked_equity_minor, START - 200)
        b.observe(Mark(OPEN + 4, OPEN + 4, 'FXGOLD', 204_000))
        b.observe(Mark(OPEN + 5, OPEN + 5, 'BTCUSD', 297_000))
        self.assertEqual(b.marked_equity_minor, START - 200 + 7_000)
        self.assertEqual(b.equity_minor, START - 200)


class TestTheDailyTargetLatch(unittest.TestCase):
    def latched_book(self, at=OPEN):
        b = proved(at)
        b.observe(Open(at + 2, 'FXGOLD', 'buy', LOT_E6, 200_000, 0, 30))
        return b

    def test_the_latch_is_inclusive_at_the_exact_target_cent(self):
        b = self.latched_book()
        b.observe(Mark(OPEN + 3, OPEN + 3, 'FXGOLD', 205_999))
        self.assertEqual(b.marked_equity_minor, TARGET - 1)
        self.assertIsNone(b.latched_day)
        self.assertEqual(b.counts['target_latches'], 0)
        b.observe(Mark(OPEN + 4, OPEN + 4, 'FXGOLD', 206_000))
        self.assertEqual(b.marked_equity_minor, TARGET)
        self.assertEqual(b.latched_day, b.day)
        self.assertEqual(b.counts['target_latches'], 1)
        self.assertEqual(b.evidence[-1]['kind'], 'target_latch')

    def test_after_the_latch_new_entries_are_off_and_management_is_not(self):
        b = self.latched_book()
        b.observe(Mark(OPEN + 3, OPEN + 3, 'FXGOLD', 216_000))
        self.assertEqual(b.observe(Open(OPEN + 4, 'BTCUSD', 'sell', LOT_E6, 300_000, 0, 40)),
                         'open_refused_target_reached')
        self.assertEqual(b.observe(Open(OPEN + 5, 'FXGOLD', 'buy', LOT_E6, 200_000, 0, 30)),
                         'open_refused_target_reached')
        self.assertEqual(b.observe(Close(OPEN + 6, 'FXGOLD', 0)), 'position_closed')
        self.assertEqual(b.observe(Mark(OPEN + 7, OPEN + 7, 'BTCUSD', 300_000)),
                         'mark_without_position')
        self.assertEqual(b.counts['opens_target'], 2)
        self.assertEqual(b.counts['closes_applied'], 1)

    def test_a_dip_below_the_target_never_unlatches_the_day(self):
        b = self.latched_book()
        b.observe(Mark(OPEN + 3, OPEN + 3, 'FXGOLD', 216_000))
        self.assertEqual(b.latched_day, b.day)
        b.observe(Close(OPEN + 4, 'FXGOLD', 12_000))
        self.assertEqual(b.realized_minor, 16_000)
        self.assertEqual(b.marked_equity_minor, START + 16_000 - 12_000)
        self.assertLess(b.marked_equity_minor, TARGET)
        self.assertEqual(b.latched_day, b.day)
        self.assertEqual(b.counts['target_latches'], 1)
        self.assertEqual(b.observe(Open(OPEN + 5, 'FXGOLD', 'buy', LOT_E6, 200_000, 0, 30)),
                         'open_refused_target_reached')

    def test_a_roll_clears_the_latch_and_cannot_re_arm_it(self):
        b = self.latched_book()
        b.observe(Mark(OPEN + 3, OPEN + 3, 'FXGOLD', 216_000))
        b.observe(DayRoll(OPEN + 4))
        self.assertEqual(b.day, 2)
        self.assertIsNone(b.latched_day)
        # Marked equity is still far above the target, yet the new day is not latched: a roll
        # carries no price evidence, so only a later adopted mark or close may latch the day.
        self.assertGreaterEqual(b.marked_equity_minor, TARGET)
        self.assertEqual(b.counts['target_latches'], 1)
        self.assertEqual(b.observe(Open(OPEN + 5, 'BTCUSD', 'sell', LOT_E6, 300_000, 0, 40)),
                         'position_opened')
        self.assertIsNone(b.latched_day)

    def test_the_first_adopted_price_fact_after_a_roll_re_arms_the_latch(self):
        b = proved(OPEN)
        b.observe(Open(OPEN + 2, 'FXGOLD', 'buy', LOT_E6, 200_000, 0, 30))
        b.observe(Open(OPEN + 3, 'BTCUSD', 'sell', LOT_E6, 300_000, 0, 40))
        b.observe(Mark(OPEN + 4, OPEN + 4, 'FXGOLD', 216_000))
        self.assertEqual(b.latched_day, 1)
        b.observe(DayRoll(OPEN + 5))
        self.assertIsNone(b.latched_day)
        b.observe(Open(OPEN + 6, 'ETHUSD', 'buy', 10_000, 400_000, 0, 50))
        self.assertIsNone(b.latched_day)
        b.observe(Close(OPEN + 7, 'BTCUSD', 0))
        self.assertEqual(b.latched_day, 2)
        self.assertEqual(b.counts['target_latches'], 2)
        self.assertEqual(b.evidence[-1]['kind'], 'target_latch')


class TestRollsSwapsAndCloses(unittest.TestCase):
    def test_a_roll_before_the_day_start_is_premature(self):
        b = book()
        self.assertEqual(b.observe(DayRoll(OPEN)), 'roll_before_day_start')
        self.assertEqual(b.day, 1)
        self.assertEqual(b.swaps_paid, 0)
        self.assertEqual(b.counts['rolls_premature'], 1)
        self.assertEqual(len(b.refusals), 1)

    def test_a_roll_charges_exactly_the_supplied_swaps_and_advances_one_day(self):
        b = proved(OPEN)
        b.observe(Open(OPEN + 2, 'FXGOLD', 'buy', LOT_E6, 200_000, 0, 30))
        b.observe(Open(OPEN + 3, 'BTCUSD', 'sell', LOT_E6, 300_000, 0, 40))
        b.observe(Open(OPEN + 4, 'ETHUSD', 'buy', 10_000, 400_000, 0, 50))
        b.observe(DayRoll(OPEN + 5))
        self.assertEqual(b.swaps_paid, 120)
        self.assertEqual(b.day, 2)
        self.assertEqual(b.equity_minor, START - 120)
        b.observe(DayRoll(OPEN + 6))
        self.assertEqual(b.swaps_paid, 240)
        self.assertEqual(b.day, 3)
        self.assertEqual(b.counts['rolls_applied'], 2)

    def test_a_roll_with_no_positions_charges_nothing(self):
        b = proved(OPEN)
        b.observe(DayRoll(OPEN + 2))
        self.assertEqual(b.swaps_paid, 0)
        self.assertEqual(b.day, 2)
        self.assertEqual(b.evidence[-1], dict(at_s=OPEN + 2, kind='roll', day=2, swaps=0))

    def test_a_closed_position_stops_owing_swap(self):
        b = proved(OPEN)
        b.observe(Open(OPEN + 2, 'FXGOLD', 'buy', LOT_E6, 200_000, 0, 30))
        b.observe(Open(OPEN + 3, 'BTCUSD', 'sell', LOT_E6, 300_000, 0, 40))
        b.observe(Close(OPEN + 4, 'FXGOLD', 0))
        b.observe(DayRoll(OPEN + 5))
        self.assertEqual(b.swaps_paid, 40)

    def test_a_close_books_exactly_the_last_floating_profit_and_pays_its_cost(self):
        b = with_position()
        b.observe(Mark(OPEN + 3, OPEN + 3, 'FXGOLD', 204_000))
        equity_before = b.equity_minor
        self.assertEqual(b.observe(Close(OPEN + 4, 'FXGOLD', 20)), 'position_closed')
        self.assertEqual(b.equity_minor, equity_before + 4_000 - 20)
        self.assertEqual(b.realized_minor, 4_000)
        self.assertEqual(b.costs_paid, 120)
        self.assertNotIn('FXGOLD', b.positions)
        self.assertNotIn('FXGOLD', b.marks)
        self.assertEqual(b.counts['realised_positive'], 1)
        self.assertEqual(b.evidence[-1], dict(at_s=OPEN + 4, kind='close', symbol='FXGOLD',
                                              floating=4_000, cost_minor=20))

    def test_a_close_on_an_unmarked_position_books_zero(self):
        b = with_position()
        equity_before = b.equity_minor
        self.assertEqual(b.observe(Close(OPEN + 3, 'FXGOLD', 5)), 'position_closed')
        self.assertEqual(b.equity_minor, equity_before - 5)
        self.assertEqual(b.realized_minor, 0)
        self.assertEqual(b.counts['realised_positive'], 0)
        self.assertEqual(b.counts['realised_negative'], 0)

    def test_a_loss_is_realised_as_a_loss(self):
        b = with_position()
        b.observe(Mark(OPEN + 3, OPEN + 3, 'FXGOLD', 199_000))
        equity_before = b.equity_minor
        b.observe(Close(OPEN + 4, 'FXGOLD', 0))
        self.assertEqual(b.equity_minor, equity_before - 1_000)
        self.assertEqual(b.realized_minor, -1_000)
        self.assertEqual(b.counts['realised_negative'], 1)
        self.assertEqual(b.counts['realised_positive'], 0)

    def test_a_close_without_a_position_or_with_a_bad_cost_is_refused(self):
        b = proved(OPEN)
        self.assertEqual(b.observe(Close(OPEN + 2, 'FXGOLD', 0)), 'close_without_position')
        self.assertEqual(b.observe(Close(OPEN + 3, 'NOPE', 0)), 'close_without_position')
        for cost in (-5, 1.5, True, '0', None):
            with self.subTest(cost=cost):
                self.assertEqual(b.observe(Close(OPEN + 4, 'FXGOLD', cost)), 'close_invalid')
        self.assertEqual(b.counts['closes_unpositioned'], 2)
        self.assertEqual(b.counts['closes_invalid'], 5)
        self.assertEqual(len(b.refusals), 2)


class TestTheReducerContract(unittest.TestCase):
    def test_a_fault_injection_empties_the_derived_answers_without_touching_the_book(self):
        b = with_position()
        b.observe(Mark(OPEN + 3, OPEN + 3, 'FXGOLD', 216_000))
        clean = b.review()
        fault = b.review(fault=True)
        self.assertIsNone(fault['marked_equity_minor'])
        self.assertIsNone(fault['equity_minor'])
        self.assertIsNone(fault['realised_minor'])
        self.assertFalse(fault['latched'])
        self.assertEqual([p['floating_minor'] for p in fault['positions']], [None])
        self.assertEqual([p['mark_minor'] for p in fault['positions']], [None])
        self.assertEqual(fault['status'], F.STATUS_BLOCKED)
        self.assertEqual(clean['status'], F.STATUS_READY)
        self.assertTrue(clean['latched'])
        self.assertEqual(b.review(), clean)
        self.assertEqual(b.marked_equity_minor, clean['marked_equity_minor'])

    def test_the_review_names_its_controls_and_ledgers(self):
        view = proved(OPEN).review()
        self.assertEqual(view['cost_percent'], 5)
        self.assertEqual(view['target_percent'], 160)
        self.assertEqual(view['max_stress'], 3)
        self.assertEqual(view['mark_max_age_s'], 3)
        self.assertEqual(view['day_start_minor'], START)
        self.assertEqual(view['target_minor'], TARGET)
        self.assertEqual(view['status'], F.STATUS_READY)
        self.assertEqual([e['kind'] for e in view['evidence']], ['day_start', 'target'])

    def test_the_review_ledgers_are_copies_not_aliases(self):
        b = proved(OPEN)
        view = b.review()
        view['evidence'].append('tampered')
        view['refusals'].append('tampered')
        view['counts']['targets_proved'] = 99
        self.assertEqual(len(b.evidence), 2)
        self.assertEqual(b.counts['targets_proved'], 1)

    def test_an_envelope_must_carry_its_fact_s_second(self):
        with self.assertRaisesRegex(InvalidCheckpoint, 'same second'):
            book().observe(Event(OPEN + 1, DayStart(OPEN, START)))
        for at in (1.5, 0, -1, None):
            with self.subTest(at=at):
                with self.assertRaisesRegex(InvalidCheckpoint, 'whole positive second'):
                    book().observe(Event(at, DayStart(OPEN, START)))
        started = book()
        started.observe(DayStart(OPEN, START))
        with self.assertRaisesRegex(InvalidCheckpoint, 'never runs backwards'):
            started.observe(Target(OPEN - 1, TARGET))
        self.assertEqual(started.counts['targets'], 0)
        for bad in ('not a fact', 7, None, object()):
            with self.subTest(bad=str(bad)):
                with self.assertRaisesRegex(InvalidCheckpoint, 'Not a floating-target'):
                    book().observe(bad)
                with self.assertRaisesRegex(InvalidCheckpoint, 'Not a floating-target'):
                    book().observe(Event(OPEN, bad))
        self.assertEqual(book().counts['day_starts'], 0)

    def test_a_fact_that_carries_a_second_but_is_not_one_of_the_seven_records_nothing(self):
        class Impostor:
            at_s = OPEN + 50

        for fact in (Impostor(), Event(OPEN + 50, Impostor())):
            with self.subTest(fact=type(fact).__name__):
                b = proved(OPEN)
                before = b.now_s
                with self.assertRaisesRegex(InvalidCheckpoint, 'Not a floating-target'):
                    b.observe(fact)
                self.assertEqual(b.now_s, before)
                self.assertEqual(b.counts['day_starts'], 1)
                self.assertEqual(b.review(), proved(OPEN).review() | dict(at_s=before))

    def test_the_clock_may_stand_still_but_never_run_backwards(self):
        b = proved(OPEN)
        self.assertEqual(b.observe(Open(OPEN + 1, 'FXGOLD', 'buy', LOT_E6, 200_000, 10, 30)),
                         'position_opened')
        self.assertEqual(b.observe(Mark(OPEN + 1, OPEN + 1, 'FXGOLD', 200_100)), 'mark_applied')
        self.assertEqual(b.now_s, OPEN + 1)
        with self.assertRaisesRegex(InvalidCheckpoint, 'never runs backwards'):
            b.observe(Mark(OPEN, OPEN, 'FXGOLD', 200_200))

    def test_an_unrecognised_fact_never_advances_the_clock(self):
        b = proved(OPEN)
        before = b.now_s
        with self.assertRaises(InvalidCheckpoint):
            b.observe(Event(OPEN + 50, 'not a fact'))
        self.assertEqual(b.now_s, before)
        self.assertEqual(b.observe(DayStart(OPEN + 1, START)), 'day_start_already_proved')

    def test_the_reader_refuses_shapes_the_reducer_never_sees(self):
        rows = (
            dict(name='mark', data=dict(at_s=OPEN, observed_s=OPEN, symbol='FXGOLD', minor=1.5)),
            dict(name='mark', data=dict(at_s=OPEN, observed_s=OPEN, symbol='FXGOLD',
                                        minor=True)),
            dict(name='open', data=dict(at_s=OPEN, symbol='FXGOLD', side='buy', volume_e6=LOT_E6,
                                        entry_minor=200_000, cost_minor='10', swap_minor=30)),
            dict(name='close', data=dict(at_s=OPEN, symbol='FXGOLD', cost_minor=None)),
            dict(name='stress', data=dict(at_s=OPEN, multiplier=1.0)),
            dict(name='day_start', data=dict(at_s=OPEN, minor=100, extra=1)),
            dict(name='target', data=dict(at_s=OPEN)),
            dict(name='roll', data=dict(at_s=OPEN, day=2)),
            dict(name='nope', data=dict(at_s=OPEN)),
            dict(name='mark', data='not a dict'),
            'not a row',
        )
        for row in rows:
            with self.subTest(row=str(row)[:60]):
                with self.assertRaises(InvalidCheckpoint):
                    J.event(row, OPEN)
        with self.assertRaisesRegex(InvalidCheckpoint, 'cannot precede'):
            J.event(dict(name='roll', data=dict(at_s=OPEN - 1)), OPEN)

    def test_the_reader_rebuilds_the_typed_fact_the_reducer_consumes(self):
        for row in ROWS:
            with self.subTest(name=row['name']):
                event = J.event(row, OPEN)
                self.assertEqual(event.at_s, row['data']['at_s'])
                self.assertEqual(C.row_event(row['name'], row['data']), event.data)


class TestTheJudgementAndTheWording(unittest.TestCase):
    def test_the_judgement_reports_both_sides_of_the_cross_product(self):
        b = proved(OPEN)
        b.observe(Stress(OPEN + 2, 2))
        judgement = b.cost_judgement(Open(OPEN + 3, 'FXGOLD', 'buy', LOT_E6, 200_000, 246, 30))
        self.assertEqual(judgement, dict(cost_minor=246, multiplier=2, judged_minor=492,
                                         marked_minor=10_000, cost_percent=5, lhs=49_200,
                                         rhs=50_000, fits=True))
        b.observe(Open(OPEN + 3, 'FXGOLD', 'buy', LOT_E6, 200_000, 246, 30))
        after = b.cost_judgement(Open(OPEN + 4, 'BTCUSD', 'sell', LOT_E6, 300_000, 246, 40))
        self.assertEqual((after['marked_minor'], after['lhs'], after['rhs'], after['fits']),
                         (9_754, 49_200, 48_770, False))

    def test_a_judgement_without_a_day_start_or_with_a_bad_cost_proves_nothing(self):
        fresh = book()
        judgement = fresh.cost_judgement(Open(OPEN, 'FXGOLD', 'buy', LOT_E6, 200_000, 10, 30))
        self.assertIsNone(judgement['marked_minor'])
        self.assertIsNone(judgement['lhs'])
        self.assertIsNone(judgement['rhs'])
        self.assertIsNone(judgement['fits'])
        b = proved(OPEN)
        for cost in (-1, 1.5, True, None):
            with self.subTest(cost=cost):
                bad = b.cost_judgement(Open(OPEN + 2, 'FXGOLD', 'buy', LOT_E6, 200_000, cost, 30))
                self.assertIsNone(bad['cost_minor'])
                self.assertIsNone(bad['judged_minor'])
                self.assertIsNone(bad['fits'])

    def test_every_outcome_carries_a_title_and_a_note_in_plain_words(self):
        self.assertEqual(set(F.OUTCOMES),
                         F.REFUSAL_OUTCOMES | F.EVIDENCE_OUTCOMES | F.SILENT_OUTCOMES)
        for outcome, (title, note) in F.OUTCOMES.items():
            with self.subTest(outcome=outcome):
                self.assertTrue(title and note)
                self.assertFalse(re.search(r'[a-z]+_[a-z]+', title + ' ' + note))
                self.assertEqual(title, title.strip())
                self.assertTrue(note.endswith('.'))
        self.assertEqual(set(F.REASONS), set(F.OPEN_REASONS))
        for code, (title, note) in F.REASONS.items():
            with self.subTest(reason=code):
                self.assertTrue(title and note)
                self.assertFalse(re.search(r'[a-z]+_[a-z]+', title + ' ' + note))
        self.assertEqual(set(F.STATUSES), {F.STATUS_READY, F.STATUS_BLOCKED})
        for status, (title, note) in F.STATUSES.items():
            self.assertTrue(title and note)

    def test_money_renders_whole_cents_and_rejects_everything_else(self):
        self.assertEqual(C.money(16_000), '$160.00')
        self.assertEqual(C.money(10_000), '$100.00')
        self.assertEqual(C.money(0), '$0.00')
        self.assertEqual(C.money(5), '$0.05')
        self.assertEqual(C.money(-100), '\u2212$1.00')
        self.assertEqual(C.money(-1), '\u2212$0.01')
        for bad in (1.5, True, '100', None):
            with self.subTest(bad=bad):
                self.assertEqual(C.money(bad), repr(bad))

    def test_the_summary_names_the_fact_and_the_outcome(self):
        for frame in FRAMES:
            with self.subTest(index=frame['index']):
                head, tail = frame['summary'].rsplit(' \u00b7 ', 1)
                self.assertEqual(tail, F.OUTCOMES[frame['outcome']][0].lower())
                self.assertTrue(head)
                self.assertFalse(re.search(r'\bNone\b|\bTrue\b|\bFalse\b', frame['summary']))
        at = {frame['index']: frame for frame in FRAMES}
        self.assertEqual(at[5]['summary'], 'day start $100.00 \u00b7 the day-start equity is proved')
        self.assertEqual(at[29]['summary'],
                         'mark ETHUSD at $4000.50 \u00b7 the floating figure is not a whole '
                         'number of cents')
        self.assertEqual(at[30]['summary'],
                         'mark ETHUSD at $4001.00 \u00b7 the mark is adopted and the floating '
                         'figure moves')
        self.assertEqual(at[39]['summary'], 'day roll \u00b7 the day rolls over')
        self.assertEqual(at[26]['summary'],
                         'mark BTCUSD at $2971.11 \u00b7 the mark is adopted and the floating '
                         'figure moves')

    def test_positions_are_always_listed_in_the_binding_order(self):
        # Frame 50 opened ether first, then gold, then bitcoin: the review lists them in the
        # binding order rather than in the order they happened to arrive.
        at = {frame['index']: frame for frame in FRAMES}
        self.assertEqual([row[0] for row in at[50]['view']['positions']], list(SYMBOLS))
        self.assertEqual([row[0] for row in at[30]['view']['positions']], list(SYMBOLS))
        self.assertEqual([entry['symbol'] for entry in PAYLOAD['refusals']
                          if entry['symbol']],
                         [entry['symbol'] for entry in PAYLOAD['refusals'] if entry['symbol']])

    def test_the_wording_the_page_renders_is_pinned(self):
        blob = json.dumps([F.OUTCOMES[key] for key in sorted(F.OUTCOMES)]
                          + [F.REASONS[key] for key in sorted(F.REASONS)]
                          + [F.STATUSES[key] for key in sorted(F.STATUSES)],
                          ensure_ascii=True, sort_keys=True)
        self.assertEqual(sha256(blob.encode('utf-8')).hexdigest(),
                         'bc21f321e6bedf83c67125a8e1db6235a70ea00158af8fe2153fd7b8b54ebbd7')
        self.assertEqual(F.OUTCOMES['target_mismatch'][0], 'The supplied target is not equivalent')
        self.assertEqual(F.OUTCOMES['open_refused_stressed_cost'][0],
                         'The stressed cost breaches the ceiling')
        self.assertEqual(F.OUTCOMES['roll_applied'][0], 'The day rolls over')
        self.assertEqual(F.REASONS['stressed_cost'][0], 'The stressed cost breaches the ceiling')
        self.assertEqual(F.STATUSES[F.STATUS_READY][0], 'Review ready \u00b7 no send path')

    def test_the_row_names_cover_every_fact_kind(self):
        self.assertEqual(set(C.ROW_NAMES), set(J.EVENT_NAMES))
        self.assertEqual({frame['name'] for frame in FRAMES}, set(J.EVENT_NAMES))


class TestTheFixtureWeek(unittest.TestCase):
    def test_the_week_walks_sixty_two_facts_in_six_sections(self):
        self.assertEqual(len(ROWS), 62)
        self.assertEqual([(s['first'], s['last']) for s in PAYLOAD['sections']],
                         [(1, 13), (14, 23), (24, 30), (31, 38), (39, 50), (51, 62)])
        covered = [index for s in PAYLOAD['sections'] for index in range(s['first'],
                                                                          s['last'] + 1)]
        self.assertEqual(covered, list(range(1, 63)))
        self.assertEqual([frame['index'] for frame in FRAMES], list(range(1, 63)))
        self.assertEqual([frame['at_s'] for frame in FRAMES],
                         [OPEN + index for index in range(62)])
        for section in PAYLOAD['sections']:
            self.assertTrue(section['title'] and section['note'])

    def test_every_fact_gets_the_outcome_it_was_designed_for(self):
        expected = {
            1: 'roll_before_day_start', 2: 'target_before_day_start',
            3: 'open_before_day_start', 4: 'day_start_invalid', 5: 'day_start_proved',
            6: 'open_before_target', 7: 'target_mismatch', 8: 'target_mismatch',
            9: 'target_proved', 10: 'day_start_already_proved', 11: 'target_already_proved',
            12: 'stress_invalid', 13: 'stress_applied',
            14: 'position_opened', 15: 'open_refused_stressed_cost', 16: 'position_opened',
            17: 'open_refused_already_open', 18: 'open_invalid', 19: 'open_invalid',
            20: 'stress_applied', 21: 'position_opened', 22: 'stress_applied',
            23: 'stress_invalid',
            24: 'mark_applied', 25: 'mark_applied', 26: 'mark_applied', 27: 'mark_stale',
            28: 'mark_from_the_future', 29: 'mark_float_not_whole', 30: 'mark_applied',
            31: 'position_closed', 32: 'open_refused_target_reached', 33: 'position_closed',
            34: 'open_refused_target_reached', 35: 'close_without_position',
            36: 'close_invalid', 37: 'mark_without_position', 38: 'mark_applied',
            39: 'roll_applied', 40: 'open_refused_stressed_cost', 41: 'stress_applied',
            42: 'position_opened', 43: 'open_refused_stressed_cost', 44: 'position_opened',
            45: 'mark_applied', 46: 'mark_applied', 47: 'open_refused_target_reached',
            48: 'roll_applied', 49: 'mark_applied', 50: 'roll_applied',
            51: 'day_start_invalid', 52: 'target_already_proved', 53: 'stress_invalid',
            54: 'position_closed', 55: 'open_refused_target_reached',
            56: 'mark_without_position', 57: 'mark_invalid', 58: 'close_invalid',
            59: 'position_closed', 60: 'mark_applied', 61: 'position_closed',
            62: 'close_without_position',
        }
        self.assertEqual(len(expected), 62)
        outcomes = {frame['index']: frame['outcome'] for frame in FRAMES}
        self.assertEqual(outcomes, expected)

    def test_the_designed_edges_land_on_the_cents_they_were_built_for(self):
        marked = {frame['index']: frame['view']['marked'] for frame in FRAMES}
        self.assertEqual(marked[15], 9_834)      # the ceiling re-read after one paid cost
        self.assertEqual(marked[26], 15_999)     # one cent below the target: entries stay on
        self.assertEqual(marked[30], 16_000)     # the exact target: the day latches
        self.assertEqual(marked[31], 15_980)     # the dip that never unlatches
        self.assertEqual(marked[33], 15_960)
        self.assertEqual(marked[39], 15_911)     # after the first roll charged one swap
        self.assertEqual(marked[46], 16_008)     # day two reaches the target on its own marks
        self.assertEqual(marked[48], 15_888)     # swaps alone pushed day three back below
        self.assertEqual(marked[49], 16_588)
        self.assertEqual(marked[50], 16_468)     # a roll above the target does not latch
        self.assertEqual(marked[61], 16_462)

    def test_the_latch_lands_once_on_each_of_the_four_days(self):
        key = C.COUNTER_ORDER.index('target_latches')
        seen = [frame['view']['counts'][key] for frame in FRAMES]
        latches = [index for index, value in enumerate(seen, start=1)
                   if value != (seen[index - 2] if index > 1 else 0)]
        self.assertEqual(latches, [30, 46, 49, 54])
        self.assertEqual(COUNTS['target_latches'], 4)
        days = [frame['view']['day'] for frame in FRAMES if frame['index'] in latches]
        self.assertEqual(days, [1, 2, 3, 4])
        self.assertTrue(FINAL['latched'])

    def test_the_stressed_cost_edge_lands_where_the_cross_product_says(self):
        opens = {frame['index']: frame for frame in FRAMES if frame['name'] == 'open'}
        self.assertEqual(opens[14]['facts']['cost_minor'], 166)      # 166*2 = 332 of 10000
        self.assertEqual(opens[14]['outcome'], 'position_opened')
        self.assertEqual(opens[15]['facts']['cost_minor'], 246)      # 246*2 = 492 of 9834
        self.assertEqual(opens[15]['outcome'], 'open_refused_stressed_cost')
        self.assertEqual(opens[16]['facts']['cost_minor'], 245)      # 245*2 = 490 of 9834
        self.assertEqual(opens[16]['outcome'], 'position_opened')
        self.assertEqual(opens[21]['facts']['cost_minor'], 479)      # 479*1 of 9589
        self.assertEqual(opens[21]['outcome'], 'position_opened')
        self.assertEqual(opens[43]['facts']['cost_minor'], 761)
        self.assertEqual(opens[44]['facts']['cost_minor'], 760)
        self.assertEqual((opens[43]['outcome'], opens[44]['outcome']),
                         ('open_refused_stressed_cost', 'position_opened'))

    def test_the_week_ends_flat_with_every_counter_reconciled(self):
        self.assertEqual(FINAL['day'], 4)
        self.assertEqual(FINAL['equity'], 16_462)
        self.assertEqual(FINAL['marked'], 16_462)
        self.assertEqual(FINAL['target'], TARGET)
        self.assertEqual(FINAL['positions'], [])
        self.assertEqual(COUNTS['swaps_charged'], 290)
        self.assertEqual(COUNTS['opens'], COUNTS['opens_placed'] + COUNTS['opens_premature']
                         + COUNTS['opens_stressed'] + COUNTS['opens_target']
                         + COUNTS['opens_duplicate'] + COUNTS['opens_invalid'])
        self.assertEqual(COUNTS['marks'], COUNTS['marks_applied'] + COUNTS['marks_stale']
                         + COUNTS['marks_future'] + COUNTS['marks_unpositioned']
                         + COUNTS['marks_invalid'] + COUNTS['marks_fractional'])
        self.assertEqual(COUNTS['closes'], COUNTS['closes_applied'] + COUNTS['closes_unpositioned']
                         + COUNTS['closes_invalid'])
        self.assertEqual(COUNTS['targets'], COUNTS['targets_proved'] + COUNTS['targets_mismatched']
                         + COUNTS['targets_premature'] + COUNTS['targets_repeat'])
        self.assertEqual(COUNTS['day_starts'], COUNTS['day_starts_proved']
                         + COUNTS['day_starts_invalid'] + COUNTS['day_starts_repeat'])
        self.assertEqual(COUNTS['stress_readings'], COUNTS['stress_applied']
                         + COUNTS['stress_invalid'])
        self.assertEqual(COUNTS['rolls'], COUNTS['rolls_applied'] + COUNTS['rolls_premature'])
        self.assertEqual(COUNTS['closes_applied'],
                         COUNTS['realised_positive'] + COUNTS['realised_negative'])
        self.assertEqual((COUNTS['realised_positive'], COUNTS['realised_negative']), (4, 1))

    def test_every_refusal_subject_names_its_own_figures_in_plain_words(self):
        expected = {
            ('roll', 'before_day_start'): 'day 1 with no opening balance',
            ('target', 'before_day_start'): '16000 cents with no opening balance',
            ('target', 'not_equivalent'): '15900 cents against an equivalence of 16000 cents',
            ('target', 'already_proved'): '16000 cents after 16000 cents was proved',
            ('day_start', 'already_proved'): '10000 cents after 10000 cents was proved',
            ('open', 'no_day_start'): 'no opening balance proved',
            ('open', 'no_target'): 'no equivalent target proved',
            ('open', 'stressed_cost'): '492 cents stressed against 9834 cents marked',
            ('open', 'symbol_already_open'): 'FXGOLD is already open',
            ('open', 'shape'): 'the supplied facts are malformed',
            ('open', 'target_reached'): 'day 1 is latched',
            ('mark', 'float_not_whole_cents'): '50 cents by 10000 is not whole cents',
            ('mark', 'without_position'): '204000 cents with no position',
            ('close', 'without_position'): '0 cents with no position',
        }
        seen = {}
        for refusal in PAYLOAD['refusals']:
            key = (refusal['kind'], refusal['reason'])
            seen.setdefault(key, refusal['subject'])
        self.assertEqual(seen, expected)
        for refusal in PAYLOAD['refusals']:
            with self.subTest(reason=refusal['reason']):
                self.assertTrue(re.search(r'[a-z]', refusal['subject']))
                self.assertNotIn('_', refusal['subject'])

    def test_the_ledgers_reconcile_against_the_counters_and_the_frames(self):
        self.assertEqual(len(PAYLOAD['evidence']),
                         COUNTS['day_starts_proved'] + COUNTS['targets_proved']
                         + COUNTS['stress_applied'] + COUNTS['opens_placed']
                         + COUNTS['marks_applied'] + COUNTS['closes_applied']
                         + COUNTS['rolls_applied'] + COUNTS['target_latches'])
        self.assertEqual(len(PAYLOAD['refusals']),
                         COUNTS['day_starts_repeat'] + COUNTS['targets_premature']
                         + COUNTS['targets_mismatched'] + COUNTS['targets_repeat']
                         + COUNTS['opens_premature'] + COUNTS['opens_stressed']
                         + COUNTS['opens_target'] + COUNTS['opens_duplicate']
                         + COUNTS['opens_invalid'] + COUNTS['marks_unpositioned']
                         + COUNTS['marks_fractional'] + COUNTS['closes_unpositioned']
                         + COUNTS['rolls_premature'])
        self.assertEqual(len(PAYLOAD['evidence']), sum(
            1 for frame in FRAMES if frame['outcome'] in F.EVIDENCE_OUTCOMES) + 4)
        self.assertEqual(len(PAYLOAD['refusals']), sum(
            1 for frame in FRAMES if frame['outcome'] in F.REFUSAL_OUTCOMES))
        self.assertEqual([entry['kind'] for entry in PAYLOAD['evidence']].count('target_latch'), 4)

    def test_every_frame_view_carries_the_columns_the_page_reads(self):
        for frame in FRAMES:
            with self.subTest(index=frame['index']):
                view = frame['view']
                self.assertEqual(set(view), {'day', 'start', 'stress', 'equity', 'marked',
                                             'target', 'latched', 'realised', 'costs', 'swaps',
                                             'positions', 'counts', 'evidence_n', 'refusals_n'})
                self.assertEqual(frame['status'], F.STATUS_READY)
                self.assertTrue(frame['summary'].startswith(
                    ('day roll', 'day start', 'target', 'stress', 'entry', 'mark', 'close')))
                self.assertIn(' · ', frame['summary'])
                if frame['name'] == 'open':
                    codes = [r['code'] for r in frame['reasons']]
                    self.assertEqual(codes, [c for c in F.OPEN_REASONS if c in codes])
                    if frame['outcome'] == 'position_opened':
                        self.assertEqual(codes, [])
                        self.assertTrue(frame['judgement']['fits'])
                    else:
                        self.assertEqual(FIRST_REASON[frame['outcome']], codes[0])
                        self.assertEqual(len(codes), len(set(codes)))
                    self.assertEqual(set(frame['judgement']),
                                     {'cost_minor', 'multiplier', 'judged_minor', 'marked_minor',
                                      'cost_percent', 'lhs', 'rhs', 'fits'})
                else:
                    self.assertIsNone(frame['judgement'])
                    self.assertIsNone(frame['reasons'])
                self.assertEqual(len(view['counts']), len(C.COUNTER_ORDER))
                for row in view['positions']:
                    self.assertEqual(len(row), len(C.POSITION_COLUMNS))
                self.assertLessEqual(view['evidence_n'], len(PAYLOAD['evidence']))
                self.assertLessEqual(view['refusals_n'], len(PAYLOAD['refusals']))

    def test_the_ledgers_only_grow(self):
        lengths = [(frame['view']['evidence_n'], frame['view']['refusals_n']) for frame in FRAMES]
        for earlier, later in zip(lengths, lengths[1:]):
            self.assertLessEqual(earlier[0], later[0])
            self.assertLessEqual(earlier[1], later[1])
        self.assertEqual(lengths[-1], (len(PAYLOAD['evidence']), len(PAYLOAD['refusals'])))

    def test_the_payload_carries_its_contracts(self):
        self.assertEqual(tuple(PAYLOAD['counter_order']), C.COUNTER_ORDER)
        self.assertEqual(tuple(PAYLOAD['position_columns']), C.POSITION_COLUMNS)
        self.assertEqual(PAYLOAD['symbols'], list(SYMBOLS))
        self.assertEqual(PAYLOAD['day_start_minor'], START)
        self.assertEqual(PAYLOAD['target_minor'], TARGET)
        self.assertEqual(PAYLOAD['cost_percent'], 5)
        self.assertEqual(PAYLOAD['target_percent'], 160)
        self.assertEqual(len(PAYLOAD['frames']), 62)
        self.assertEqual(PAYLOAD['frames'][-1]['view']['equity'], 16_462)
        self.assertEqual(len(C.COUNTER_ORDER), 37)
        self.assertEqual(set(PAYLOAD['refusal_outcomes']), set(F.REFUSAL_OUTCOMES))
        self.assertEqual(set(PAYLOAD['evidence_outcomes']), set(F.EVIDENCE_OUTCOMES))
        self.assertEqual(set(PAYLOAD['silent_outcomes']), set(F.SILENT_OUTCOMES))
        self.assertEqual(tuple(PAYLOAD['reason_order']), F.OPEN_REASONS)

    def test_no_frame_or_ledger_row_renders_a_python_artefact(self):
        blob = json.dumps(PAYLOAD, default=str)
        for token in ('NaN', 'undefined', '[object', 'None'):
            self.assertNotIn(token, blob)
        self.assertIn('"latched": 1', blob)


def reseal(payload: dict) -> None:
    """Recompute the three digests over the rows a tamper left behind."""
    events = payload['rows'][:payload['meta']['events']]
    review = payload['rows'][payload['meta']['events']:]
    head = sha256(canonical_json(events)).hexdigest()
    tail = sha256(canonical_json(review)).hexdigest()
    payload['meta'].update(
        head=head, tail=tail, rows=len(review),
        parent=sha256(canonical_json(dict(head=head, tail=tail, events=len(events),
                                          rows=len(review)))).hexdigest(),
        written_s=datetime.now(timezone.utc).timestamp())


class TestTheJournal(unittest.TestCase):
    def write(self, tmp):
        path = Path(tmp) / 'week.json'
        return path, J.write(str(path), ROWS)

    def test_a_written_journal_reopens_identically(self):
        with TemporaryDirectory() as tmp:
            path, (written, facts, review) = self.write(tmp)
            self.assertEqual(facts['kind'], J.KIND)
            self.assertEqual(facts['events'], 63)
            self.assertEqual(facts['version'], 1)
            self.assertEqual(set(facts), {'kind', 'version', 'events', 'symbols', 'cost_percent',
                                          'target_percent', 'max_stress', 'mark_max_age_s',
                                          'lot_e6', 'day_s', 'day_zero_s'})
            self.assertEqual(facts['symbols'], list(SYMBOLS))
            self.assertEqual((facts['cost_percent'], facts['target_percent'],
                              facts['max_stress'], facts['mark_max_age_s']), (5, 160, 3, 3))
            self.assertEqual(len(review), 58)
            loaded, _, review2 = J.load(str(path))
            self.assertEqual(loaded.review(), written.review())
            self.assertEqual(review2, review)
            reopened = J.reopen(str(path))
            self.assertEqual(reopened['day'], 4)
            self.assertEqual(reopened['equity'], 16_462)
            self.assertEqual(reopened['marked'], 16_462)
            self.assertEqual(reopened['target'], TARGET)
            self.assertEqual(reopened['latches'], 4)
            self.assertEqual(reopened['positions'], [])
            self.assertTrue(reopened['latched'])
            self.assertTrue(reopened['fresh'])
            self.assertEqual(reopened['status'], F.STATUS_READY)

    def test_the_proof_rows_cover_every_part_of_the_review(self):
        with TemporaryDirectory() as tmp:
            _, (_, _, review) = self.write(tmp)
            tags = {}
            for row in review:
                tags[row['row']] = tags.get(row['row'], 0) + 1
            self.assertEqual(tags, dict(account=1, counts=1, evidence=32, refusal=24))
            self.assertEqual(len(review), 58)
            account = review[0]
            self.assertEqual(account['at_s'], OPEN + 61)
            self.assertEqual(account['day'], 4)
            self.assertEqual(account['equity'], 16_462)
            self.assertEqual(review[1]['counts'], dict(zip(C.COUNTER_ORDER, FINAL['counts'])))

    def test_the_anchor_must_restate_the_control_facts(self):
        attacks = (
            ('symbols', dict(symbols=list(reversed(SYMBOLS))), 'instruments the week prices'),
            ('cost percent', dict(cost_percent=6), 'ceiling'),
            ('target percent', dict(target_percent=150), 'ceiling'),
            ('max stress', dict(max_stress=9), 'ceiling'),
            ('mark window', dict(mark_max_age_s=30), 'mark window'),
            ('lot unit', dict(lot_e6=1), 'mark window'),
            ('day length', dict(day_s=1), 'mark window'),
            ('opened', dict(opened_at_s=0), 'whole positive second'),
            ('kind', dict(kind='other'), 'anchor'),
            ('version', dict(version=2), 'anchor'),
        )
        with TemporaryDirectory() as tmp:
            path, _ = self.write(tmp)
            payload = json.loads(path.read_text(encoding='utf-8'))
            for name, change, needle in attacks:
                with self.subTest(anchor=name):
                    tampered = json.loads(json.dumps(payload))
                    tampered['rows'][0]['data'].update(change)
                    reseal(tampered)
                    target = Path(tmp) / f'{name.replace(" ", "-")}.json'
                    target.write_text(json.dumps(tampered), encoding='utf-8')
                    with self.assertRaisesRegex(InvalidCheckpoint, needle):
                        J.load(str(target))
            # Without the reseal the head digest answers first, which is the other half of the
            # defence: the anchor row is inside the sealed week, not beside it.
            tampered = json.loads(json.dumps(payload))
            tampered['rows'][0]['data']['cost_percent'] = 6
            target = Path(tmp) / 'unsealed.json'
            target.write_text(json.dumps(tampered), encoding='utf-8')
            with self.assertRaisesRegex(InvalidCheckpoint, 'does not match'):
                J.load(str(target))

    def test_the_anchor_refuses_a_week_that_is_only_an_anchor(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'only.json'
            path.write_text(json.dumps(dict(
                meta=dict(kind=J.KIND, version=1, events=1, rows=0, head='0' * 64,
                          tail='0' * 64, parent='0' * 64,
                          written_s=datetime.now(timezone.utc).timestamp()),
                rows=[dict(name='anchor', data=dict(
                    kind=J.KIND, version=1, symbols=list(SYMBOLS), cost_percent=5,
                    target_percent=160, max_stress=3, mark_max_age_s=3, lot_e6=LOT_E6,
                    day_s=86_400, day_zero_s=0, opened_at_s=OPEN))])), encoding='utf-8')
            with self.assertRaisesRegex(InvalidCheckpoint, 'anchor facts'):
                J.load(str(path))
            with self.assertRaisesRegex(InvalidCheckpoint, 'at least one observation'):
                J.anchor([dict(name='anchor', data=dict(
                    kind=J.KIND, version=1, symbols=list(SYMBOLS), cost_percent=5,
                    target_percent=160, max_stress=3, mark_max_age_s=3, lot_e6=LOT_E6,
                    day_s=86_400, day_zero_s=0, opened_at_s=OPEN))])
            with self.assertRaisesRegex(InvalidCheckpoint, 'opens with'):
                J.anchor([])

    def test_tampered_rows_are_refused_by_the_digests(self):
        attacks = (
            ('a day start moved by one cent', 'day_start', lambda d: d.update(minor=d['minor'] + 1)),
            ('a target moved by one cent', 'target', lambda d: d.update(minor=d['minor'] + 1)),
            ('a stress multiplier doubled', 'stress',
             lambda d: d.update(multiplier=max(1, d['multiplier'] * 2))),
            ('an open cost shaved', 'open',
             lambda d: d.update(cost_minor=max(0, d['cost_minor'] - 1))),
            ('an open entry moved', 'open', lambda d: d.update(entry_minor=d['entry_minor'] + 1)),
            ('an open swap waived', 'open', lambda d: d.update(swap_minor=0)),
            ('a mark moved', 'mark', lambda d: d.update(minor=d['minor'] + 1)),
            ('a mark back-dated', 'mark', lambda d: d.update(observed_s=d['observed_s'] - 2)),
            ('a close cost raised', 'close', lambda d: d.update(cost_minor=d['cost_minor'] + 7)),
            ('a roll second moved', 'roll', lambda d: d.update(at_s=d['at_s'] + 1)),
        )
        with TemporaryDirectory() as tmp:
            path, _ = self.write(tmp)
            payload = json.loads(path.read_text(encoding='utf-8'))
            events = payload['meta']['events']
            for label, name, mutate in attacks:
                with self.subTest(tamper=label):
                    tampered = json.loads(json.dumps(payload))
                    victims = [r for r in tampered['rows'][:events] if r['name'] == name]
                    self.assertTrue(victims)
                    mutate(victims[len(victims) // 2]['data'])
                    target = Path(tmp) / f'{len(label)}.json'
                    target.write_text(json.dumps(tampered), encoding='utf-8')
                    with self.assertRaisesRegex(InvalidCheckpoint, 'does not match'):
                        J.load(str(target))

    def test_a_dropped_or_reordered_row_is_refused(self):
        with TemporaryDirectory() as tmp:
            path, _ = self.write(tmp)
            payload = json.loads(path.read_text(encoding='utf-8'))
            dropped = json.loads(json.dumps(payload))
            del dropped['rows'][20]
            target = Path(tmp) / 'dropped.json'
            target.write_text(json.dumps(dropped), encoding='utf-8')
            with self.assertRaisesRegex(InvalidCheckpoint, 'row count'):
                J.load(str(target))
            swapped = json.loads(json.dumps(payload))
            swapped['rows'][20], swapped['rows'][21] = swapped['rows'][21], swapped['rows'][20]
            target = Path(tmp) / 'swapped.json'
            target.write_text(json.dumps(swapped), encoding='utf-8')
            with self.assertRaisesRegex(InvalidCheckpoint, 'does not match'):
                J.load(str(target))

    def test_a_review_row_that_disagrees_with_the_reducer_is_refused(self):
        with TemporaryDirectory() as tmp:
            path, _ = self.write(tmp)
            payload = json.loads(path.read_text(encoding='utf-8'))
            tampered = json.loads(json.dumps(payload))
            tampered['rows'][-1]['symbol'] = 'BTCUSD'
            target = Path(tmp) / 'review.json'
            target.write_text(json.dumps(tampered), encoding='utf-8')
            with self.assertRaisesRegex(InvalidCheckpoint, 'review digest'):
                J.load(str(target))
            # Resealing only the review digest still leaves the reducer's own answer disagreeing.
            events = tampered['rows'][:tampered['meta']['events']]
            review = tampered['rows'][tampered['meta']['events']:]
            tail = sha256(canonical_json(review)).hexdigest()
            head = sha256(canonical_json(events)).hexdigest()
            tampered['meta'].update(
                head=head, tail=tail,
                parent=sha256(canonical_json(dict(head=head, tail=tail, events=len(events),
                                                  rows=len(review)))).hexdigest())
            target = Path(tmp) / 'resealed-review.json'
            target.write_text(json.dumps(tampered), encoding='utf-8')
            with self.assertRaisesRegex(InvalidCheckpoint, 're-opened review differs'):
                J.load(str(target))

    def test_a_resealed_tamper_that_breaks_the_clock_order_is_still_refused(self):
        with TemporaryDirectory() as tmp:
            path, _ = self.write(tmp)
            payload = json.loads(path.read_text(encoding='utf-8'))
            tampered = json.loads(json.dumps(payload))
            events = tampered['rows'][:tampered['meta']['events']]
            # Move a late mark ahead of an early one: self-consistent digests, impossible clock.
            marks = [index for index, r in enumerate(events) if r['name'] == 'mark']
            first, last = marks[0], marks[-1]
            events[first]['data']['at_s'], events[last]['data']['at_s'] = \
                events[last]['data']['at_s'], events[first]['data']['at_s']
            events[first]['data']['observed_s'] = events[first]['data']['at_s']
            events[last]['data']['observed_s'] = events[last]['data']['at_s']
            with self.assertRaisesRegex(InvalidCheckpoint, 'never runs backwards'):
                J.anchor(events)

    def test_the_digests_pin_the_exact_week(self):
        with TemporaryDirectory() as tmp:
            path, (_, facts, review) = self.write(tmp)
            payload = json.loads(path.read_text(encoding='utf-8'))
            stored_head = payload['meta']['head']
            tampered = json.loads(json.dumps(payload))
            for row in tampered['rows']:
                if row.get('name') == 'close' and row['data']['cost_minor'] == 20:
                    row['data']['cost_minor'] = 0
                    break
            events = tampered['rows'][:tampered['meta']['events']]
            new_head = sha256(canonical_json(events)).hexdigest()
            self.assertNotEqual(new_head, stored_head)
            # The resealed week is internally consistent, so it is a *different* week: the digest
            # is what stops it being passed off as this one.
            self.assertNotEqual(J.anchor(events).review()['equity_minor'], 16_462)
            self.assertEqual(facts['events'], 63)
            self.assertEqual(len(review), 58)

    def test_a_journal_that_lies_about_its_write_time_is_refused(self):
        now = datetime.now(timezone.utc).timestamp()
        with TemporaryDirectory() as tmp:
            path, _ = self.write(tmp)
            payload = json.loads(path.read_text(encoding='utf-8'))
            payload['meta']['written_s'] = now - 3_600
            path.write_text(json.dumps(payload), encoding='utf-8')
            with self.assertRaisesRegex(InvalidCheckpoint, 'stale'):
                J.load(str(path))
            payload = json.loads(path.read_text(encoding='utf-8'))
            payload['meta']['written_s'] = now + 3_600
            path.write_text(json.dumps(payload), encoding='utf-8')
            with self.assertRaisesRegex(InvalidCheckpoint, 'future'):
                J.load(str(path))
            payload = json.loads(path.read_text(encoding='utf-8'))
            payload['meta']['written_s'] = 'yesterday'
            path.write_text(json.dumps(payload), encoding='utf-8')
            with self.assertRaisesRegex(InvalidCheckpoint, 'when it was written'):
                J.load(str(path))

    def test_a_broken_envelope_is_refused_before_any_replay(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'bad.json'
            path.write_text('not json', encoding='utf-8')
            with self.assertRaisesRegex(InvalidCheckpoint, 'not valid JSON'):
                J.load(str(path))
            for body, needle in ((dict(meta=dict(), rows=[]), 'meta line'),
                                 (dict(meta=dict(kind='x', version=1, events=1, rows=0,
                                                 head='0' * 64, tail='0' * 64, parent='0' * 64,
                                                 written_s=0), rows=[]),
                                  'Not a floating-target week'),
                                 ([], 'meta line and its rows'),
                                 (dict(meta=None, rows=[]), 'must be an object')):
                path.write_text(json.dumps(body), encoding='utf-8')
                with self.assertRaisesRegex(InvalidCheckpoint, needle):
                    J.load(str(path))
            with self.assertRaisesRegex(InvalidCheckpoint, 'Cannot read'):
                J.load(str(Path(tmp) / 'missing.json'))

    def test_a_journal_with_the_wrong_kind_or_row_count_is_refused(self):
        with TemporaryDirectory() as tmp:
            path, _ = self.write(tmp)
            payload = json.loads(path.read_text(encoding='utf-8'))
            for change, needle in ((dict(kind='other'), 'Not a floating-target week'),
                                   (dict(version=0), 'version'),
                                   (dict(events=2), 'row count'),
                                   (dict(rows=1), 'row count'),
                                   (dict(head='x' * 64), 'week digest'),
                                   (dict(tail='x' * 64), 'review digest'),
                                   (dict(parent='x' * 64), 'parent digest')):
                with self.subTest(change=change):
                    tampered = json.loads(json.dumps(payload))
                    tampered['meta'].update(change)
                    target = Path(tmp) / f'{list(change)[0]}.json'
                    target.write_text(json.dumps(tampered), encoding='utf-8')
                    with self.assertRaisesRegex(InvalidCheckpoint, needle):
                        J.load(str(target))


if __name__ == '__main__':
    unittest.main()
