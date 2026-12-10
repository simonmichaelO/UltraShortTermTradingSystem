"""No-send tests for the micro-account sizing fixture: caps, grids, carried risk, capital moves.

Every assertion is about refusals over supplied fictional amounts. Nothing connects to a terminal,
prices an instrument, converts a currency, places a stop, sizes a real order or sends anything, and
no result here is evidence about a real broker, a real account or a real minimum lot.
"""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from EA.Tests.OfflineMicroAccountSizing import cases
from EA.Tests.OfflineMicroAccountSizing import sizing as S
from EA.Tests.OfflineMicroAccountSizing.sizing import (
    ACCOUNT_CURRENCY, AGGREGATE_RISK_PERCENT, Carried, Close, CORRELATED_RISK_PERCENT, Deposit,
    EQUITY_MINOR, Event, GRIDS, GROUPS, LOT_E6, Mark, NEW_RISK_PERCENT, Open,
    PROJECTED_MARGIN_PERCENT, Released, SYMBOLS, Withdrawal, floor_volume,
)
from EA.Tests.OfflineMicroAccountSizing.journal import (
    _digest, anchor, consolidated, event as journal_event, load, proof_rows, reopen, write,
)
from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, canonical_json

ROWS = cases.rows()
OPENED_S = ROWS[0]['data']['opened_at_s']
CAP_ORDER = ('per_position_limit', 'aggregate_risk_limit', 'projected_margin_limit',
             'correlated_risk_limit')
TYPED = {'mark': 'Mark', 'deposit': 'Deposit', 'withdrawal': 'Withdrawal', 'carried': 'Carried',
         'released': 'Released', 'close': 'Close', 'open': 'Open'}


def send(b: S.SizingBook, at_s: int, data) -> str:
    return b.observe(Event(at_s, data))


def fresh(*, equity_minor: int = EQUITY_MINOR) -> S.SizingBook:
    return S.SizingBook(equity_minor=equity_minor)


def open_(b, at_s, symbol, wanted_e6, loss, margin=1):
    return send(b, at_s, Open(at_s, symbol, wanted_e6, loss, margin))


def close_(b, at_s, symbol):
    return send(b, at_s, Close(at_s, symbol))


def carry(b, at_s, group, risk, margin=0):
    return send(b, at_s, Carried(at_s, group, risk, margin))


def release(b, at_s, group, risk, margin=0):
    return send(b, at_s, Released(at_s, group, risk, margin))


def mark(b, at_s, equity_minor):
    return send(b, at_s, Mark(at_s, equity_minor))


def deposit(b, at_s, currency, minor):
    return send(b, at_s, Deposit(at_s, currency, minor))


def withdraw(b, at_s, minor):
    return send(b, at_s, Withdrawal(at_s, minor))


def replay(rows: list[dict] = ROWS) -> S.SizingBook:
    return anchor(rows)


def last(b: S.SizingBook) -> dict:
    return b.refusals[-1]


def caps(b: S.SizingBook) -> dict:
    return b.review()['caps']


class TestCapsAreExactCrossProducts(unittest.TestCase):
    def test_the_control_vocabulary_is_exactly_the_supplied_one(self):
        self.assertEqual(SYMBOLS, ('FXGOLD', 'BTCUSD', 'ETHUSD'))
        self.assertEqual(GRIDS, {'FXGOLD': dict(min_e6=10_000, max_e6=1_000_000, step_e6=10_000),
                                 'BTCUSD': dict(min_e6=1_000, max_e6=1_000_000, step_e6=1_000),
                                 'ETHUSD': dict(min_e6=10_000, max_e6=1_000_000, step_e6=1_000)})
        self.assertEqual(S.CORRELATION_GROUPS,
                         {'metals': ('FXGOLD',), 'crypto': ('BTCUSD', 'ETHUSD')})
        self.assertEqual(GROUPS, ('none', 'metals', 'crypto'))
        self.assertEqual(S.CURRENCIES, ('USD', 'EUR', 'GBP', 'NGN', 'BTC'))
        self.assertEqual((NEW_RISK_PERCENT, AGGREGATE_RISK_PERCENT, PROJECTED_MARGIN_PERCENT,
                          CORRELATED_RISK_PERCENT), (10, 40, 70, 30))
        self.assertEqual(S.CAPS, (('per_position_limit', 10), ('aggregate_risk_limit', 40),
                                  ('projected_margin_limit', 70), ('correlated_risk_limit', 30)))
        self.assertEqual((LOT_E6, EQUITY_MINOR, ACCOUNT_CURRENCY), (1_000_000, 1_000, 'USD'))

    def test_the_checklist_caps_follow_from_a_ten_dollar_equity(self):
        b = fresh()
        self.assertEqual(b.equity_minor, 1000)
        self.assertEqual(caps(b), dict(per_position_minor=100, aggregate_minor=400,
                                       projected_margin_minor=700, correlated_minor=300,
                                       per_position_percent=NEW_RISK_PERCENT,
                                       aggregate_percent=AGGREGATE_RISK_PERCENT,
                                       projected_margin_percent=PROJECTED_MARGIN_PERCENT,
                                       correlated_percent=CORRELATED_RISK_PERCENT))
        self.assertEqual((NEW_RISK_PERCENT, AGGREGATE_RISK_PERCENT, PROJECTED_MARGIN_PERCENT,
                          CORRELATED_RISK_PERCENT), (10, 40, 70, 30))
        self.assertEqual(b.currency, ACCOUNT_CURRENCY)
        self.assertEqual(LOT_E6, 1_000_000)

    def test_the_single_entry_boundary_is_walked_to_the_cent(self):
        b = fresh()
        self.assertEqual(open_(b, 1, 'FXGOLD', 10_000, 99), 'candidate_fits')
        close_(b, 2, 'FXGOLD')
        self.assertEqual(open_(b, 3, 'FXGOLD', 10_000, 100), 'candidate_fits')
        close_(b, 4, 'FXGOLD')
        self.assertEqual(open_(b, 5, 'FXGOLD', 10_000, 101), 'candidate_refused')
        self.assertEqual(last(b)['reasons'], ['per_position_limit'])
        self.assertEqual(b.positions, {})
        self.assertEqual(b.counts['per_position_refusals'], 1)

    def test_the_projected_margin_boundary_is_walked_to_the_cent(self):
        b = fresh()
        self.assertEqual(open_(b, 1, 'FXGOLD', 10_000, 1, 699), 'candidate_fits')
        close_(b, 2, 'FXGOLD')
        self.assertEqual(open_(b, 3, 'FXGOLD', 10_000, 1, 700), 'candidate_fits')
        close_(b, 4, 'FXGOLD')
        self.assertEqual(open_(b, 5, 'FXGOLD', 10_000, 1, 701), 'candidate_refused')
        self.assertEqual(last(b)['reasons'], ['projected_margin_limit'])
        self.assertEqual(b.counts['margin_refusals'], 1)

    def test_the_aggregate_boundary_needs_risk_this_fixture_did_not_open(self):
        b = fresh()
        carry(b, 1, 'none', 300)
        self.assertEqual(open_(b, 2, 'BTCUSD', 1_000, 100), 'candidate_fits')
        self.assertEqual(b.existing_risk_minor, 400)
        close_(b, 3, 'BTCUSD')
        carry(b, 4, 'none', 1)
        self.assertEqual(open_(b, 5, 'BTCUSD', 1_000, 100), 'candidate_refused')
        self.assertEqual(last(b)['reasons'], ['aggregate_risk_limit'])
        self.assertEqual(b.counts['aggregate_refusals'], 1)

    def test_three_supported_symbols_alone_cannot_reach_the_aggregate_cap(self):
        b = fresh()
        for index, symbol in enumerate(SYMBOLS):
            grid = GRIDS[symbol]
            self.assertEqual(open_(b, index + 1, symbol, grid['min_e6'], 100), 'candidate_fits')
        self.assertEqual(b.existing_risk_minor, 300)
        self.assertEqual(b.free_risk_minor(), 100)
        self.assertEqual(b.review()['status'], 'sizing_review_ready_no_send_path')

    def test_the_correlated_group_boundary_is_walked_to_the_cent(self):
        b = fresh()
        carry(b, 1, 'crypto', 200)
        self.assertEqual(open_(b, 2, 'BTCUSD', 1_000, 100), 'candidate_fits')
        self.assertEqual(b.group_risk_minor('crypto'), 300)
        close_(b, 3, 'BTCUSD')
        carry(b, 4, 'crypto', 1)
        self.assertEqual(open_(b, 5, 'BTCUSD', 1_000, 100), 'candidate_refused')
        self.assertEqual(last(b)['reasons'], ['correlated_risk_limit'])
        self.assertEqual(b.counts['correlated_refusals'], 1)

    def test_a_fractional_budget_is_never_rounded_to_a_whole_cent(self):
        b = fresh(equity_minor=1005)
        self.assertEqual(b.cap_minor(NEW_RISK_PERCENT), (10_050, 100))
        self.assertEqual(caps(b)['per_position_minor'], 100)      # The shown cap is a floor.
        self.assertEqual(open_(b, 1, 'FXGOLD', 10_000, 100), 'candidate_fits')
        close_(b, 2, 'FXGOLD')
        self.assertEqual(open_(b, 3, 'FXGOLD', 10_000, 101), 'candidate_refused')
        self.assertEqual(last(b)['reasons'], ['per_position_limit'])
        close_(b, 4, 'FXGOLD')
        self.assertEqual(b.free_risk_minor(), 402)                # 1005 * 40 // 100

    def test_every_cap_a_candidate_breaches_is_named_rather_than_collapsed(self):
        b = fresh()
        self.assertEqual(open_(b, 1, 'FXGOLD', 10_000, 1_000, 1_000), 'candidate_refused')
        self.assertEqual(last(b)['reasons'], list(CAP_ORDER))
        self.assertEqual((b.counts['per_position_refusals'], b.counts['aggregate_refusals'],
                          b.counts['margin_refusals'], b.counts['correlated_refusals']),
                         (1, 1, 1, 1))
        self.assertEqual(b.counts['refused'], 1)
        self.assertEqual(b.positions, {})

    def test_the_free_risk_budget_is_a_floor_and_never_negative(self):
        b = fresh()
        self.assertEqual(b.free_risk_minor(), 400)
        carry(b, 1, 'none', 100)
        self.assertEqual(b.free_risk_minor(), 300)
        carry(b, 2, 'none', 300)
        self.assertEqual(b.free_risk_minor(), 0)
        carry(b, 3, 'none', 500)
        self.assertEqual(b.free_risk_minor(), 0)

    def test_an_open_position_and_carried_risk_are_reported_separately(self):
        b = fresh()
        open_(b, 1, 'FXGOLD', 10_000, 100, 100)
        carry(b, 2, 'crypto', 50)
        view = b.review()
        self.assertEqual(view['position_risk_minor'], 100)
        self.assertEqual(view['carried_risk_minor'], 50)
        self.assertEqual(view['existing_risk_minor'], 150)
        self.assertEqual(view['used_margin_minor'], 100)


class TestVolumeGrid(unittest.TestCase):
    def test_a_wanted_volume_floors_to_the_step_and_the_floor_is_what_is_judged(self):
        b = fresh()
        self.assertEqual(open_(b, 1, 'ETHUSD', 10_500, 1), 'candidate_fits')
        self.assertEqual(b.positions['ETHUSD']['volume_e6'], 10_000)
        self.assertEqual(b.counts['floored'], 1)
        self.assertEqual(b.refusals, [])

    def test_a_volume_is_never_rounded_up_to_the_next_step(self):
        b = fresh()
        self.assertEqual(open_(b, 1, 'FXGOLD', 19_999, 1), 'candidate_fits')
        self.assertEqual(b.positions['FXGOLD']['volume_e6'], 10_000)
        close_(b, 2, 'FXGOLD')
        self.assertEqual(open_(b, 3, 'FXGOLD', 10_001, 1), 'candidate_fits')
        self.assertEqual(b.positions['FXGOLD']['volume_e6'], 10_000)
        self.assertEqual(b.counts['floored'], 2)

    def test_a_volume_below_the_minimum_is_refused_rather_than_raised_to_it(self):
        b = fresh()
        self.assertEqual(open_(b, 1, 'BTCUSD', 999, 1), 'candidate_refused')
        self.assertEqual(last(b)['reasons'], ['below_minimum_volume'])
        self.assertIsNone(last(b)['candidate_e6'])
        self.assertEqual(b.positions, {})
        self.assertEqual(open_(b, 2, 'ETHUSD', 9_999, 1), 'candidate_refused')
        self.assertEqual(last(b)['reasons'], ['below_minimum_volume'])
        self.assertEqual(open_(b, 3, 'BTCUSD', 1, 1), 'candidate_refused')
        self.assertEqual(last(b)['reasons'], ['below_minimum_volume'])

    def test_a_volume_above_the_ceiling_is_refused_rather_than_clamped_down(self):
        b = fresh()
        self.assertEqual(open_(b, 1, 'FXGOLD', 1_000_001, 1), 'candidate_refused')
        self.assertEqual(last(b)['reasons'], ['above_maximum_volume'])
        self.assertIsNone(last(b)['candidate_e6'])
        self.assertEqual(b.positions, {})

    def test_a_minimum_lot_is_not_safe_just_because_it_is_the_minimum(self):
        b = fresh()
        self.assertEqual(open_(b, 1, 'FXGOLD', GRIDS['FXGOLD']['min_e6'], 1_000),
                         'candidate_refused')
        self.assertEqual(last(b)['reasons'], ['per_position_limit', 'aggregate_risk_limit',
                                              'correlated_risk_limit'])
        self.assertEqual(last(b)['candidate_e6'], 10_000)
        self.assertEqual(b.counts['floored'], 0)

    def test_every_grid_minimum_and_maximum_is_an_exact_multiple_of_its_step(self):
        for symbol in SYMBOLS:
            grid = GRIDS[symbol]
            with self.subTest(symbol=symbol):
                self.assertEqual(set(grid), {'min_e6', 'max_e6', 'step_e6'})
                self.assertGreater(grid['step_e6'], 0)
                self.assertEqual(grid['min_e6'] % grid['step_e6'], 0)
                self.assertEqual(grid['max_e6'] % grid['step_e6'], 0)
                self.assertLess(grid['min_e6'], grid['max_e6'])

    def test_flooring_a_volume_at_or_above_the_minimum_can_never_go_below_it(self):
        for symbol in SYMBOLS:
            grid = GRIDS[symbol]
            for wanted in (grid['min_e6'], grid['min_e6'] + 1, grid['min_e6'] + grid['step_e6'] - 1,
                           grid['max_e6'], grid['max_e6'] - 1):
                floored = floor_volume(wanted, grid)
                with self.subTest(symbol=symbol, wanted=wanted):
                    self.assertEqual(floored % grid['step_e6'], 0)
                    self.assertGreaterEqual(floored, grid['min_e6'])
                    self.assertLessEqual(floored, wanted)

    def test_floor_volume_is_pure_and_only_ever_moves_down(self):
        grid = GRIDS['FXGOLD']
        for wanted in range(0, 60_001, 1_337):
            with self.subTest(wanted=wanted):
                self.assertLessEqual(floor_volume(wanted, grid), wanted)
                self.assertEqual(floor_volume(wanted, grid), wanted - wanted % grid['step_e6'])
        self.assertEqual(floor_volume(grid['step_e6'], grid), grid['step_e6'])
        self.assertEqual(floor_volume(grid['step_e6'] - 1, grid), 0)

    def test_a_booked_volume_is_always_a_whole_number_of_millionths_of_a_lot(self):
        b = replay()
        self.assertTrue(b.ledger)
        for entry in b.ledger:
            if entry['kind'] == 'close':
                with self.subTest(at_s=entry['at_s']):
                    self.assertEqual(type(entry['volume_e6']), int)
                    self.assertGreater(entry['volume_e6'], 0)
                    self.assertLessEqual(entry['volume_e6'], LOT_E6)
                    self.assertEqual(entry['volume_e6'] % GRIDS[entry['symbol']]['step_e6'], 0)


class TestOnePositionPerSymbol(unittest.TestCase):
    def test_a_second_candidate_on_an_open_symbol_is_refused_not_added_to(self):
        b = fresh()
        open_(b, 1, 'FXGOLD', 10_000, 100)
        self.assertEqual(open_(b, 2, 'FXGOLD', 10_000, 100), 'candidate_refused')
        self.assertEqual(last(b)['reasons'], ['symbol_already_open'])
        self.assertEqual(b.positions['FXGOLD']['risk_minor'], 100)
        self.assertEqual(b.existing_risk_minor, 100)
        self.assertEqual(b.used_margin_minor, 1)
        self.assertEqual(len(b.positions), 1)

    def test_a_close_releases_exactly_its_own_risk_and_margin(self):
        b = fresh()
        open_(b, 1, 'FXGOLD', 10_000, 100, 100)
        open_(b, 2, 'BTCUSD', 1_000, 50, 20)
        self.assertEqual(b.existing_risk_minor, 150)
        self.assertEqual(b.used_margin_minor, 120)
        self.assertEqual(close_(b, 3, 'BTCUSD'), 'position_closed')
        self.assertEqual(b.existing_risk_minor, 100)
        self.assertEqual(b.used_margin_minor, 100)
        self.assertEqual(b.counts['closed'], 1)
        self.assertEqual(b.ledger[-1], dict(at_s=3, kind='close', symbol='BTCUSD', volume_e6=1_000,
                                            risk_minor=50, equity_minor=1_000))

    def test_a_close_with_no_position_changes_nothing_at_all(self):
        b = fresh()
        before = (b.equity_minor, dict(b.positions), b.counts['closed'], len(b.ledger))
        self.assertEqual(close_(b, 1, 'BTCUSD'), 'close_without_position')
        self.assertEqual((b.equity_minor, dict(b.positions), b.counts['closed'], len(b.ledger)),
                         before)
        self.assertEqual(b.refusals, [])

    def test_closing_a_symbol_twice_names_the_second_close_as_having_nothing_to_close(self):
        b = fresh()
        open_(b, 1, 'FXGOLD', 10_000, 100)
        self.assertEqual(close_(b, 2, 'FXGOLD'), 'position_closed')
        self.assertEqual(close_(b, 3, 'FXGOLD'), 'close_without_position')
        self.assertEqual(b.counts['closed'], 1)

    def test_an_unknown_symbol_is_refused_before_any_cap_is_considered(self):
        b = fresh()
        at = 0
        for symbol in ('XAUUSD', 'EURUSD', 'fxgold', '', 'BTCUSD.a'):
            at += 2
            with self.subTest(symbol=symbol):
                self.assertEqual(open_(b, at - 1, symbol, 10_000, 1_000, 1_000), 'symbol_unknown')
                self.assertEqual(close_(b, at, symbol), 'symbol_unknown')
        self.assertEqual(b.positions, {})
        self.assertEqual(b.refusals, [])
        self.assertEqual(b.counts['unknown_symbols'], 10)
        self.assertEqual(b.counts['candidates'], 0)

    def test_the_review_reports_positions_by_symbol_whatever_order_they_arrived(self):
        b = fresh()
        open_(b, 1, 'FXGOLD', 10_000, 10)
        open_(b, 2, 'BTCUSD', 1_000, 10)
        open_(b, 3, 'ETHUSD', 10_000, 10)
        self.assertEqual(list(b.positions), ['FXGOLD', 'BTCUSD', 'ETHUSD'])
        self.assertEqual([p['symbol'] for p in b.review()['positions']],
                         ['BTCUSD', 'ETHUSD', 'FXGOLD'])
        self.assertEqual([p['symbol'] for p in proof_rows(b) if p['row'] == 'position'],
                         ['BTCUSD', 'ETHUSD', 'FXGOLD'])

    def test_every_supported_symbol_maps_to_exactly_one_correlation_group(self):
        self.assertEqual(sorted(S.GROUP_OF), sorted(SYMBOLS))
        self.assertEqual(S.GROUP_OF['FXGOLD'], 'metals')
        self.assertEqual(S.GROUP_OF['BTCUSD'], 'crypto')
        self.assertEqual(S.GROUP_OF['ETHUSD'], 'crypto')
        self.assertEqual(set(S.CORRELATION_GROUPS), {'metals', 'crypto'})
        self.assertEqual(GROUPS, ('none', 'metals', 'crypto'))


class TestCarriedAccountRisk(unittest.TestCase):
    def test_carried_risk_counts_against_the_aggregate_and_margin_caps(self):
        b = fresh()
        carry(b, 1, 'none', 300, 500)
        self.assertEqual(b.existing_risk_minor, 300)
        self.assertEqual(b.used_margin_minor, 500)
        self.assertEqual(open_(b, 2, 'BTCUSD', 1_000, 100, 200), 'candidate_fits')
        self.assertEqual(b.used_margin_minor, 700)
        close_(b, 3, 'BTCUSD')
        self.assertEqual(open_(b, 4, 'BTCUSD', 1_000, 100, 201), 'candidate_refused')
        self.assertEqual(last(b)['reasons'], ['projected_margin_limit'])
        self.assertEqual(open_(b, 5, 'BTCUSD', 1_000, 101, 200), 'candidate_refused')
        self.assertEqual(last(b)['reasons'], ['per_position_limit', 'aggregate_risk_limit'])

    def test_carried_risk_counts_against_its_own_correlation_group_only(self):
        b = fresh()
        carry(b, 1, 'crypto', 250)
        self.assertEqual(b.group_risk_minor('crypto'), 250)
        self.assertEqual(b.group_risk_minor('metals'), 0)
        self.assertEqual(open_(b, 2, 'FXGOLD', 10_000, 50), 'candidate_fits')
        close_(b, 3, 'FXGOLD')
        self.assertEqual(open_(b, 4, 'BTCUSD', 1_000, 51), 'candidate_refused')
        self.assertEqual(last(b)['reasons'], ['correlated_risk_limit'])

    def test_a_release_gives_back_exactly_what_was_carried(self):
        b = fresh()
        carry(b, 1, 'metals', 200, 100)
        self.assertEqual(release(b, 2, 'metals', 200, 100), 'carry_released')
        self.assertEqual(b.carried['metals'], dict(risk_minor=0, margin_minor=0))
        self.assertEqual(b.existing_risk_minor, 0)
        self.assertEqual(b.used_margin_minor, 0)
        self.assertEqual((b.counts['carried'], b.counts['released']), (1, 1))
        self.assertEqual(b.ledger[-1], dict(at_s=2, kind='released', group='metals',
                                            risk_minor=-200, margin_minor=-100,
                                            equity_minor=1_000))

    def test_a_release_larger_than_the_bucket_is_refused_rather_than_going_negative(self):
        b = fresh()
        carry(b, 1, 'crypto', 100, 50)
        self.assertEqual(release(b, 2, 'crypto', 101, 0), 'release_without_carry')
        self.assertEqual(b.carried['crypto'], dict(risk_minor=100, margin_minor=50))
        self.assertEqual(release(b, 3, 'crypto', 0, 51), 'release_without_carry')
        self.assertEqual(b.carried['crypto'], dict(risk_minor=100, margin_minor=50))
        self.assertEqual(b.counts['carry_refused'], 2)
        self.assertEqual(release(b, 4, 'none', 1), 'release_without_carry')
        self.assertEqual(b.counts['carry_refused'], 3)

    def test_an_unknown_correlation_group_is_refused_and_changes_nothing(self):
        b = fresh()
        at = 0
        for group in ('bogus', 'Metals', '', 'fx'):
            at += 2
            with self.subTest(group=group):
                self.assertEqual(carry(b, at - 1, group, 10, 10), 'carry_group_unknown')
                self.assertEqual(release(b, at, group, 10, 10), 'carry_group_unknown')
        self.assertEqual(b.carried, {g: dict(risk_minor=0, margin_minor=0) for g in GROUPS})
        self.assertEqual(b.refusals, [])

    def test_a_negative_carried_amount_is_refused_as_a_shape_problem(self):
        b = fresh()
        self.assertEqual(carry(b, 1, 'none', -5, 0), 'carry_amount_invalid')
        self.assertEqual(carry(b, 2, 'none', 0, -5), 'carry_amount_invalid')
        self.assertEqual(release(b, 3, 'none', -1, 0), 'carry_amount_invalid')
        self.assertEqual(carry(b, 4, 'none', True, 0), 'carry_amount_invalid')
        self.assertEqual(b.carried['none'], dict(risk_minor=0, margin_minor=0))
        self.assertEqual(b.refusals, [])

    def test_a_zero_carried_amount_is_accepted_and_changes_nothing(self):
        b = fresh()
        self.assertEqual(carry(b, 1, 'none', 0, 0), 'carry_applied')
        self.assertEqual(b.existing_risk_minor, 0)
        self.assertEqual(b.used_margin_minor, 0)
        self.assertEqual(b.ledger[-1]['kind'], 'carried')

    def test_carried_risk_is_never_a_position_this_fixture_may_close(self):
        b = fresh()
        carry(b, 1, 'metals', 300, 100)
        for symbol in SYMBOLS:
            with self.subTest(symbol=symbol):
                self.assertEqual(close_(b, 2, symbol), 'close_without_position')
        self.assertEqual(b.existing_risk_minor, 300)
        self.assertEqual(b.used_margin_minor, 100)
        self.assertEqual(b.positions, {})

    def test_the_none_group_holds_risk_outside_every_correlation_group(self):
        b = fresh()
        carry(b, 1, 'none', 300)
        self.assertEqual(b.group_risk_minor('metals'), 0)
        self.assertEqual(b.group_risk_minor('crypto'), 0)
        self.assertEqual(open_(b, 2, 'BTCUSD', 1_000, 100), 'candidate_fits')
        close_(b, 3, 'BTCUSD')
        self.assertEqual(open_(b, 4, 'ETHUSD', 10_000, 100), 'candidate_fits')


class TestCapitalMovements(unittest.TestCase):
    def test_a_deposit_in_the_account_currency_raises_equity_and_every_cap(self):
        b = fresh()
        self.assertEqual(deposit(b, 1, 'USD', 1_000), 'deposit_applied')
        self.assertEqual(b.equity_minor, 2_000)
        self.assertEqual(caps(b)['per_position_minor'], 200)
        self.assertEqual(caps(b)['aggregate_minor'], 800)
        self.assertEqual(caps(b)['projected_margin_minor'], 1_400)
        self.assertEqual(caps(b)['correlated_minor'], 600)
        self.assertEqual(b.ledger[-1], dict(at_s=1, kind='deposit', minor=1_000,
                                            equity_minor=2_000))
        self.assertEqual(b.counts['deposits_applied'], 1)

    def test_a_deposit_in_any_other_currency_is_refused_and_never_converted(self):
        b = fresh()
        for currency, minor in (('EUR', 5_000), ('GBP', 5_000), ('NGN', 100_000), ('BTC', 1)):
            with self.subTest(currency=currency):
                self.assertEqual(deposit(b, 1, currency, minor),
                                 'deposit_currency_not_converted')
        self.assertEqual(b.equity_minor, 1_000)
        self.assertEqual(caps(b)['per_position_minor'], 100)
        self.assertEqual([r['reason'] for r in b.refusals],
                         ['deposit_currency_not_converted'] * 4)
        self.assertEqual(b.counts['currency_refused'], 4)
        self.assertEqual(b.counts['deposits_refused'], 4)
        self.assertEqual(b.ledger, [])

    def test_an_unknown_currency_is_named_separately_from_a_known_but_unconverted_one(self):
        b = fresh()
        self.assertEqual(deposit(b, 1, 'XYZ', 100), 'deposit_currency_unknown')
        self.assertEqual(deposit(b, 2, 'usd', 100), 'deposit_currency_unknown')
        self.assertEqual(b.refusals, [])
        self.assertEqual(b.counts['currency_refused'], 0)
        self.assertEqual(b.counts['deposits_refused'], 2)

    def test_a_zero_or_negative_deposit_is_refused(self):
        b = fresh()
        for minor in (0, -1, -1_000):
            with self.subTest(minor=minor):
                self.assertEqual(deposit(b, 1, 'USD', minor), 'deposit_amount_invalid')
        self.assertEqual(b.equity_minor, 1_000)
        self.assertEqual(b.counts['deposits_refused'], 3)
        self.assertEqual(b.refusals, [])

    def test_a_boolean_or_a_float_is_never_accepted_as_an_amount(self):
        b = fresh()
        self.assertEqual(deposit(b, 1, 'USD', True), 'deposit_amount_invalid')
        self.assertEqual(deposit(b, 2, 'USD', 100.0), 'deposit_amount_invalid')
        self.assertEqual(withdraw(b, 3, False), 'withdrawal_amount_invalid')
        self.assertEqual(mark(b, 4, 1_500.5), 'mark_invalid')
        self.assertEqual(b.equity_minor, 1_000)
        self.assertEqual(b.ledger, [])

    def test_a_withdrawal_that_would_empty_the_account_is_refused(self):
        b = fresh()
        self.assertEqual(withdraw(b, 1, 1_000), 'withdrawal_would_empty_the_account')
        self.assertEqual(b.equity_minor, 1_000)
        self.assertEqual(withdraw(b, 2, 5_000), 'withdrawal_would_empty_the_account')
        self.assertEqual(b.equity_minor, 1_000)
        self.assertEqual(b.counts['withdrawals_refused'], 2)
        self.assertEqual(b.ledger, [])

    def test_an_applied_withdrawal_lowers_equity_and_every_cap(self):
        b = fresh()
        deposit(b, 1, 'USD', 1_000)
        self.assertEqual(withdraw(b, 2, 1_000), 'withdrawal_applied')
        self.assertEqual(b.equity_minor, 1_000)
        self.assertEqual(b.ledger[-1], dict(at_s=2, kind='withdrawal', minor=-1_000,
                                            equity_minor=1_000))
        self.assertEqual(caps(b)['per_position_minor'], 100)
        self.assertEqual(withdraw(b, 3, 999), 'withdrawal_applied')
        self.assertEqual(b.equity_minor, 1)
        self.assertEqual(caps(b)['per_position_minor'], 0)
        self.assertEqual(open_(b, 4, 'FXGOLD', 10_000, 1), 'candidate_refused')

    def test_capital_movements_are_recorded_in_the_ledger_and_never_as_positions(self):
        b = fresh()
        deposit(b, 1, 'USD', 500)
        withdraw(b, 2, 100)
        self.assertEqual(b.positions, {})
        self.assertEqual([e['kind'] for e in b.ledger], ['deposit', 'withdrawal'])
        self.assertEqual(b.counts['deposits_applied'] + b.counts['withdrawals_applied'], 2)

    def test_a_refused_capital_movement_changes_nothing_at_all(self):
        b = fresh()
        before = (b.equity_minor, b.review(), len(b.ledger))
        for outcome in (deposit(b, 1, 'EUR', 100), withdraw(b, 2, 10_000),
                        deposit(b, 3, 'USD', 0)):
            with self.subTest(outcome=outcome):
                self.assertNotEqual(outcome, 'deposit_applied')
        after = (b.equity_minor, b.review(), len(b.ledger))
        self.assertEqual(before[0], after[0])
        self.assertEqual(before[2], after[2])
        self.assertEqual(before[1]['caps'], after[1]['caps'])

class TestOverCapIsReportedNeverActedOn(unittest.TestCase):
    def test_an_equity_mark_can_put_an_open_position_over_its_cap(self):
        b = fresh()
        open_(b, 1, 'FXGOLD', 10_000, 100)
        self.assertEqual(b.review()['over_cap'], [])
        self.assertEqual(mark(b, 2, 900), 'mark_applied')
        self.assertEqual(b.review()['over_cap'], ['FXGOLD'])
        self.assertEqual(b.counts['newly_over_cap'], 1)

    def test_an_over_cap_position_is_never_closed_re_sized_or_margin_called(self):
        b = fresh()
        open_(b, 1, 'FXGOLD', 10_000, 100, 100)
        booked = dict(b.positions['FXGOLD'])
        mark(b, 2, 100)
        self.assertEqual(b.positions['FXGOLD'], booked)
        self.assertEqual(b.review()['over_cap'], ['FXGOLD'])
        self.assertEqual(b.counts['closed'], 0)
        self.assertEqual(b.ledger, [])
        self.assertEqual(b.review()['status'], 'sizing_review_ready_no_send_path')

    def test_a_withdrawal_can_also_put_an_open_position_over_its_cap(self):
        b = fresh()
        deposit(b, 1, 'USD', 1_000)
        open_(b, 2, 'FXGOLD', 10_000, 200)
        open_(b, 3, 'BTCUSD', 1_000, 200)
        self.assertEqual(b.review()['over_cap'], [])
        self.assertEqual(withdraw(b, 4, 1_000), 'withdrawal_applied')
        self.assertEqual(b.review()['over_cap'], ['BTCUSD', 'FXGOLD'])
        self.assertEqual(b.counts['newly_over_cap'], 2)
        self.assertEqual(b.existing_risk_minor, 400)
        self.assertEqual(len(b.positions), 2)

    def test_a_repeated_breach_is_counted_again_each_time_headroom_is_lost(self):
        b = fresh()
        open_(b, 1, 'FXGOLD', 10_000, 100)
        mark(b, 2, 900)
        self.assertEqual(b.counts['newly_over_cap'], 1)
        mark(b, 3, 1_000)
        self.assertEqual(b.review()['over_cap'], [])
        self.assertEqual(b.counts['newly_over_cap'], 1)
        mark(b, 4, 500)
        self.assertEqual(b.review()['over_cap'], ['FXGOLD'])
        self.assertEqual(b.counts['newly_over_cap'], 2)

    def test_a_deposit_that_restores_headroom_clears_the_breach_list(self):
        b = fresh()
        open_(b, 1, 'FXGOLD', 10_000, 100)
        mark(b, 2, 900)
        self.assertEqual(b.review()['over_cap'], ['FXGOLD'])
        self.assertEqual(deposit(b, 3, 'USD', 100), 'deposit_applied')
        self.assertEqual(b.review()['over_cap'], [])
        self.assertEqual(b.counts['newly_over_cap'], 1)

    def test_a_breach_still_standing_is_not_counted_again_by_the_next_check(self):
        b = fresh()
        open_(b, 1, 'FXGOLD', 10_000, 100)
        mark(b, 2, 900)
        self.assertEqual(b.counts['newly_over_cap'], 1)
        deposit(b, 3, 'USD', 1)                       # Equity $9.01: the cap is $0.90, still short.
        self.assertEqual(b.review()['over_cap'], ['FXGOLD'])
        self.assertEqual(b.counts['newly_over_cap'], 1)
        carry(b, 4, 'none', 0)                        # Another re-check with nothing changed.
        close_(b, 5, 'FXGOLD')
        self.assertEqual(b.counts['newly_over_cap'], 1)
        self.assertEqual(b.review()['over_cap'], [])

    def test_only_an_open_position_can_be_reported_over_its_cap(self):
        b = fresh()
        carry(b, 1, 'metals', 300, 100)
        mark(b, 2, 100)
        self.assertEqual(b.review()['over_cap'], [])
        self.assertEqual(b.existing_risk_minor, 300)
        self.assertEqual(b.counts['newly_over_cap'], 0)

    def test_an_over_cap_list_is_sorted_and_holds_only_known_symbols(self):
        b = replay()
        self.assertEqual(b.review()['over_cap'], [])
        for entry in b.ledger:
            with self.subTest(at_s=entry['at_s']):
                self.assertTrue(set(b.over_cap) <= set(SYMBOLS))


class TestMalformedRows(unittest.TestCase):
    def test_a_zero_or_negative_equity_mark_is_refused_and_the_previous_equity_stands(self):
        b = fresh()
        open_(b, 1, 'FXGOLD', 10_000, 100)
        for equity in (0, -5, -1_000):
            with self.subTest(equity=equity):
                self.assertEqual(mark(b, 2, equity), 'mark_invalid')
        self.assertEqual(b.equity_minor, 1_000)
        self.assertEqual(caps(b)['per_position_minor'], 100)
        self.assertEqual(b.counts['marks'], 0)
        self.assertEqual(b.review()['over_cap'], [])

    def test_a_non_integer_amount_is_refused_whatever_the_row(self):
        b = fresh()
        self.assertEqual(mark(b, 1, '1000'), 'mark_invalid')
        self.assertEqual(deposit(b, 2, 'USD', '100'), 'deposit_amount_invalid')
        self.assertEqual(withdraw(b, 3, '100'), 'withdrawal_amount_invalid')
        self.assertEqual(carry(b, 4, 'none', '10'), 'carry_amount_invalid')
        self.assertEqual(release(b, 5, 'none', '10'), 'carry_amount_invalid')
        self.assertEqual(b.equity_minor, 1_000)
        self.assertEqual(b.ledger, [])

    def test_a_zero_or_negative_cost_is_a_shape_problem_not_a_candidate(self):
        b = fresh()
        for loss, margin in ((0, 1), (1, 0), (-1, 1), (1, -1)):
            with self.subTest(loss=loss, margin=margin):
                self.assertEqual(open_(b, 1, 'FXGOLD', 10_000, loss, margin),
                                 'invalid_candidate_costs')
        self.assertEqual(b.counts['candidates'], 0)
        self.assertEqual(b.counts['refused'], 0)
        self.assertEqual(b.refusals, [])

    def test_a_zero_or_negative_volume_is_a_shape_problem_not_a_candidate(self):
        b = fresh()
        for wanted in (0, -1, -10_000):
            with self.subTest(wanted=wanted):
                self.assertEqual(open_(b, 1, 'BTCUSD', wanted, 10, 10),
                                 'invalid_requested_volume')
        self.assertEqual(b.counts['candidates'], 0)
        self.assertEqual(b.refusals, [])

    def test_the_scope_is_checked_before_the_shape(self):
        b = fresh()
        self.assertEqual(open_(b, 1, 'XAUUSD', 0, 0, 0), 'symbol_unknown')
        self.assertEqual(open_(b, 2, 'FXGOLD', 0, 0, 0), 'invalid_requested_volume')

    def test_a_shape_problem_is_not_counted_as_a_judged_candidate(self):
        b = fresh()
        open_(b, 1, 'FXGOLD', 0, 10, 10)
        open_(b, 2, 'XAUUSD', 10_000, 10, 10)
        self.assertEqual(open_(b, 3, 'FXGOLD', 10_000, 500, 10), 'candidate_refused')
        self.assertEqual(b.counts, dict(marks=0, deposits_applied=0, deposits_refused=0,
                                        currency_refused=0, withdrawals_applied=0,
                                        withdrawals_refused=0, candidates=1, fits=0, refused=1,
                                        per_position_refusals=1, aggregate_refusals=1,
                                        margin_refusals=0, correlated_refusals=1, floored=0,
                                        closed=0, newly_over_cap=0, unknown_symbols=1, carried=0,
                                        released=0, carry_refused=0))

    def test_the_fixture_clock_never_runs_backwards(self):
        b = fresh()
        open_(b, 5, 'FXGOLD', 10_000, 10)
        with self.assertRaises(InvalidCheckpoint) as ctx:
            open_(b, 4, 'BTCUSD', 1_000, 10)
        self.assertIn('never runs backwards', str(ctx.exception))
        self.assertEqual(b.now_s, 5)
        self.assertEqual(open_(b, 5, 'BTCUSD', 1_000, 10), 'candidate_fits')

    def test_a_non_whole_or_negative_second_is_refused(self):
        b = fresh()
        for at_s in (-1, 1.5, '1', None, True):
            with self.subTest(at_s=at_s):
                with self.assertRaises(InvalidCheckpoint) as ctx:
                    b.observe(Event(at_s, Mark(1, 1_000)))
                self.assertIn('whole non-negative second', str(ctx.exception))
        self.assertEqual(b.now_s, 0)

    def test_a_bare_fact_with_a_non_whole_second_is_refused_by_name(self):
        b = fresh()
        for at_s in (-1, 1.5, '1'):
            with self.subTest(at_s=at_s):
                with self.assertRaises(InvalidCheckpoint) as ctx:
                    b.observe(Mark(at_s, 1_000))
                self.assertIn('whole non-negative second', str(ctx.exception))
        self.assertEqual(b.now_s, 0)
        self.assertEqual(b.equity_minor, 1_000)

    def test_something_that_is_not_a_sizing_observation_is_refused(self):
        b = fresh()
        for payload in ('mark', 1, None, dict(at_s=1), object()):
            with self.subTest(payload=str(payload)):
                with self.assertRaises(InvalidCheckpoint) as ctx:
                    b.observe(Event(1, payload))
                self.assertIn('Not a micro-account sizing observation', str(ctx.exception))
        with self.assertRaises(InvalidCheckpoint) as ctx:
            b.observe(Event(1, Event(1, Mark(1, 1_000))))
        self.assertIn('Not a micro-account sizing observation', str(ctx.exception))
        self.assertEqual(b.now_s, 0)

    def test_an_envelope_must_carry_the_same_second_as_the_fact_it_holds(self):
        b = fresh()
        with self.assertRaises(InvalidCheckpoint) as ctx:
            b.observe(Event(9, Mark(1, 1_500)))
        self.assertIn('same second as its fact', str(ctx.exception))
        self.assertEqual(b.equity_minor, 1_000)
        self.assertEqual(b.now_s, 0)
        self.assertEqual(send(b, 1, Mark(1, 1_500)), 'mark_applied')
        self.assertEqual(b.now_s, 1)

    def test_an_event_and_a_bare_fact_are_both_accepted(self):
        first, second = fresh(), fresh()
        self.assertEqual(send(first, 1, Mark(1, 1_500)), 'mark_applied')
        self.assertEqual(second.observe(Mark(1, 1_500)), 'mark_applied')
        self.assertEqual(first.review()['caps'], second.review()['caps'])


class TestReviewStatus(unittest.TestCase):
    def test_a_clean_week_ends_ready_with_no_send_path(self):
        b = replay()
        view = b.review()
        self.assertEqual(view['status'], 'sizing_review_ready_no_send_path')
        self.assertEqual(view['currency'], ACCOUNT_CURRENCY)
        self.assertEqual(view['equity_minor'], 1_500)
        self.assertEqual(view['existing_risk_minor'], 250)
        self.assertEqual(view['used_margin_minor'], 150)
        self.assertEqual(view['free_risk_minor'], 350)

    def test_a_fault_injection_is_a_property_of_the_reading_not_of_the_book(self):
        b = fresh()
        open_(b, 1, 'FXGOLD', 10_000, 100)
        view = b.review(fault=True)
        self.assertEqual(view['status'], 'blocked')
        self.assertEqual(view['equity_minor'], 0)
        self.assertEqual(view['free_risk_minor'], 0)
        self.assertTrue(all(value == 0 for key, value in view['caps'].items()
                            if key.endswith('minor')))
        self.assertEqual(b.equity_minor, 1_000)
        self.assertEqual(b.review()['status'], 'sizing_review_ready_no_send_path')
        self.assertEqual(open_(b, 2, 'BTCUSD', 1_000, 100), 'candidate_fits')

    def test_every_judged_candidate_is_either_accepted_or_refused(self):
        b = replay()
        self.assertEqual(b.counts['fits'] + b.counts['refused'], b.counts['candidates'])
        self.assertEqual(b.counts['candidates'], 29)
        self.assertEqual(b.counts['fits'], 17)
        self.assertEqual(b.counts['refused'], 12)

    def test_the_review_never_contains_a_price_a_stop_or_a_leverage(self):
        text = canonical_json(replay().review()).decode().lower()
        for word in ('price', 'bid', 'ask', 'stop', 'leverage', 'spread', 'commission', 'swap',
                     'ticket', 'magic', 'broker', 'terminal', 'order_send', 'sl_', 'tp_'):
            with self.subTest(word=word):
                self.assertNotIn(word, text)

    def test_the_review_restates_the_grids_and_groups_it_was_judged_under(self):
        view = replay().review()
        self.assertEqual(view['grids'], {s: dict(GRIDS[s]) for s in SYMBOLS})
        self.assertEqual(view['groups'], {k: list(v) for k, v in S.CORRELATION_GROUPS.items()})
        self.assertEqual([p['group'] for p in view['positions']],
                         [S.GROUP_OF[p['symbol']] for p in view['positions']])

    def test_the_review_names_every_refusal_with_the_equity_it_was_judged_under(self):
        view = replay().review()
        self.assertEqual(len(view['refusals']), 16)
        for refusal in view['refusals']:
            with self.subTest(at_s=refusal['at_s']):
                if 'reasons' in refusal:
                    self.assertTrue(refusal['reasons'])
                    self.assertIn(refusal['symbol'], SYMBOLS)
                    self.assertEqual(refusal['equity_minor'], 1_000 if refusal['at_s'] < 1_060
                                     else 1_500)
                    for reason in refusal['reasons']:
                        self.assertIn(reason, set(CAP_ORDER) | {'below_minimum_volume',
                                                                 'above_maximum_volume',
                                                                 'symbol_already_open'})
                else:
                    self.assertIn(refusal['reason'], {'deposit_currency_not_converted',
                                                      'withdrawal_would_empty_the_account'})

    def test_the_ledger_records_only_applied_capital_moves_and_real_closes(self):
        view = replay().review()
        kinds = [e['kind'] for e in view['ledger']]
        self.assertEqual(set(kinds), {'deposit', 'withdrawal', 'close', 'carried', 'released'})
        self.assertEqual(kinds.count('deposit'), view['counts']['deposits_applied'])
        self.assertEqual(kinds.count('withdrawal'), view['counts']['withdrawals_applied'])
        self.assertEqual(kinds.count('close'), view['counts']['closed'])
        self.assertEqual(kinds.count('carried'), view['counts']['carried'])
        self.assertEqual(kinds.count('released'), view['counts']['released'])
        self.assertEqual([e['at_s'] for e in view['ledger']],
                         sorted(e['at_s'] for e in view['ledger']))

# The supplied week, step by step: row kind, outcome, and every cap or grid rule named.
EXPECTED = (
    ('mark', 'mark_applied', ()),
    ('open', 'candidate_fits', ()),
    ('close', 'position_closed', ()),
    ('open', 'candidate_fits', ()),
    ('close', 'position_closed', ()),
    ('open', 'candidate_refused', ('per_position_limit',)),
    ('open', 'candidate_fits', ()),
    ('close', 'position_closed', ()),
    ('open', 'candidate_fits', ()),
    ('close', 'position_closed', ()),
    ('open', 'candidate_refused', ('projected_margin_limit',)),
    ('open', 'invalid_candidate_costs', ()),
    ('carried', 'carry_applied', ()),
    ('open', 'candidate_fits', ()),
    ('close', 'position_closed', ()),
    ('carried', 'carry_applied', ()),
    ('open', 'candidate_refused', ('aggregate_risk_limit',)),
    ('released', 'carry_released', ()),
    ('carried', 'carry_applied', ()),
    ('open', 'candidate_fits', ()),
    ('close', 'position_closed', ()),
    ('open', 'candidate_refused', ('projected_margin_limit',)),
    ('released', 'carry_released', ()),
    ('open', 'candidate_refused', ('below_minimum_volume',)),
    ('open', 'candidate_fits', ()),
    ('close', 'position_closed', ()),
    ('open', 'candidate_fits', ()),
    ('close', 'position_closed', ()),
    ('open', 'candidate_refused', ('below_minimum_volume',)),
    ('open', 'candidate_fits', ()),
    ('close', 'position_closed', ()),
    ('open', 'candidate_refused', ('above_maximum_volume',)),
    ('open', 'candidate_refused', ('per_position_limit', 'aggregate_risk_limit', 'correlated_risk_limit')),
    ('open', 'symbol_unknown', ()),
    ('open', 'invalid_candidate_costs', ()),
    ('open', 'candidate_fits', ()),
    ('open', 'candidate_fits', ()),
    ('open', 'candidate_fits', ()),
    ('open', 'candidate_refused', ('symbol_already_open',)),
    ('carried', 'carry_applied', ()),
    ('close', 'position_closed', ()),
    ('open', 'candidate_fits', ()),
    ('close', 'position_closed', ()),
    ('carried', 'carry_applied', ()),
    ('open', 'candidate_refused', ('aggregate_risk_limit', 'correlated_risk_limit')),
    ('close', 'position_closed', ()),
    ('released', 'carry_released', ()),
    ('deposit', 'deposit_currency_not_converted', ()),
    ('deposit', 'deposit_currency_not_converted', ()),
    ('deposit', 'deposit_currency_not_converted', ()),
    ('deposit', 'deposit_amount_invalid', ()),
    ('deposit', 'deposit_currency_unknown', ()),
    ('withdrawal', 'withdrawal_would_empty_the_account', ()),
    ('deposit', 'deposit_applied', ()),
    ('open', 'candidate_fits', ()),
    ('withdrawal', 'withdrawal_applied', ()),
    ('open', 'candidate_refused', ('per_position_limit', 'aggregate_risk_limit')),
    ('close', 'position_closed', ()),
    ('deposit', 'deposit_applied', ()),
    ('mark', 'mark_applied', ()),
    ('mark', 'mark_invalid', ()),
    ('mark', 'mark_invalid', ()),
    ('close', 'position_closed', ()),
    ('open', 'candidate_fits', ()),
    ('open', 'candidate_fits', ()),
    ('open', 'candidate_refused', ('per_position_limit',)),
    ('open', 'candidate_fits', ()),
    ('close', 'position_closed', ()),
    ('close', 'position_closed', ()),
    ('close', 'close_without_position', ()),
    ('released', 'release_without_carry', ()),
    ('carried', 'carry_group_unknown', ()),
    ('carried', 'carry_amount_invalid', ()),
    ('withdrawal', 'withdrawal_amount_invalid', ()),
    ('open', 'invalid_requested_volume', ()),
    ('open', 'invalid_requested_volume', ()),
)
COUNTS = dict(marks=2, deposits_applied=2, deposits_refused=5, currency_refused=3,
              withdrawals_applied=1, withdrawals_refused=2, candidates=29, fits=17, refused=12,
              per_position_refusals=4, aggregate_refusals=4, margin_refusals=2,
              correlated_refusals=2, floored=2, closed=16, newly_over_cap=1, unknown_symbols=1,
              carried=5, released=3, carry_refused=1)


class TestFixtureWeek(unittest.TestCase):
    def test_the_sizing_week_records_the_expected_answer_for_every_step(self):
        book = replay()
        frames = cases.frames()
        self.assertEqual(len(EXPECTED), len(ROWS) - 1)
        self.assertEqual(len(frames), len(EXPECTED))
        seen = S.SizingBook()
        for index, row in enumerate(ROWS[1:], start=1):
            name, outcome, reasons = EXPECTED[index - 1]
            with self.subTest(step=index):
                self.assertEqual(row['name'], name)
                self.assertEqual(seen.observe(S.Event(row['data']['at_s'],
                                                      cases.row_event(name, row['data']))),
                                 outcome)
                frame = frames[index - 1]
                self.assertEqual(frame['index'], index)
                self.assertEqual(frame['name'], name)
                self.assertEqual(frame['outcome'], outcome)
                if reasons:
                    self.assertEqual(tuple(seen.refusals[-1]['reasons']), reasons)
                    self.assertEqual(tuple(frame['refusal']['reasons']), reasons)
                else:
                    self.assertIsNone(frame['refusal'])
        self.assertEqual(seen.review(), book.review())

    def test_the_week_walks_the_single_entry_and_margin_boundaries_to_the_cent(self):
        first = [row for row in ROWS[1:] if row['name'] == 'open'
                 and row['data']['symbol'] == 'FXGOLD'
                 and row['data']['at_s'] <= OPENED_S + 12]
        self.assertEqual([row['data']['new_loss_minor'] for row in first],
                         [99, 100, 101, 100, 100, 100, 0])
        self.assertEqual([row['data']['margin_minor'] for row in first],
                         [100, 100, 100, 699, 700, 701, 100])
        self.assertEqual([row['data']['wanted_e6'] for row in first], [10_000] * 7)

    def test_the_week_walks_the_aggregate_and_correlated_boundaries_with_carried_risk(self):
        carried = [row['data'] for row in ROWS[1:] if row['name'] == 'carried']
        self.assertEqual([(c['group'], c['risk_minor'], c['margin_minor']) for c in carried],
                         [('none', 300, 0), ('none', 1, 0), ('none', 0, 600), ('none', 100, 0),
                          ('crypto', 200, 0), ('bogus', 10, 10), ('none', -5, 0)])

    def test_the_week_ends_with_one_position_open_at_exactly_the_single_entry_cap(self):
        view = replay().review()
        self.assertEqual(view['positions'], [dict(symbol='FXGOLD', volume_e6=10_000,
                                                  risk_minor=150, margin_minor=150, at_s=1_067,
                                                  group='metals')])
        self.assertEqual(view['caps']['per_position_minor'], 150)
        self.assertEqual(view['carried_risk_minor'], 100)
        self.assertEqual(view['used_margin_minor'], 150)
        self.assertEqual(view['free_risk_minor'], 350)
        self.assertEqual(view['over_cap'], [])
        self.assertEqual(view['status'], 'sizing_review_ready_no_send_path')

    def test_the_week_ends_with_every_counter_accounted_for(self):
        view = replay().review()
        self.assertEqual(view['counts'], COUNTS)
        self.assertEqual(COUNTS['fits'] + COUNTS['refused'], COUNTS['candidates'])
        self.assertEqual(COUNTS['deposits_applied'] + COUNTS['deposits_refused'], 7)
        self.assertEqual(COUNTS['withdrawals_applied'] + COUNTS['withdrawals_refused'], 3)
        self.assertEqual(len(view['refusals']), 16)
        self.assertEqual(len(view['ledger']), 27)

    def test_replaying_the_same_week_twice_gives_the_identical_review(self):
        first, second = replay(), replay(cases.rows())
        self.assertEqual(first.review(), second.review())
        self.assertEqual(proof_rows(first), proof_rows(second))
        self.assertEqual(canonical_json(first.review()), canonical_json(second.review()))

    def test_every_labelled_outcome_is_exercised_and_no_unlabelled_one_appears(self):
        codes = {f['outcome'] for f in cases.frames()}
        self.assertEqual(codes, set(cases.OUTCOMES))
        self.assertGreaterEqual(len(codes), 19)
        for code, (title, note) in cases.OUTCOMES.items():
            with self.subTest(code=code):
                self.assertTrue(title and note)
                self.assertNotEqual(title.lower(), code)
        reasons = {r for refusal in replay().refusals for r in refusal.get('reasons', ())}
        self.assertTrue(reasons <= set(cases.REASONS))
        self.assertEqual(set(cases.REASONS), set(CAP_ORDER) | {'below_minimum_volume',
                                                              'above_maximum_volume',
                                                              'symbol_already_open'})
        self.assertEqual(set(cases.STATUSES), {'sizing_review_ready_no_send_path', 'blocked'})

    def test_the_labels_never_leak_a_raw_outcome_or_reason_code(self):
        codes = set(cases.OUTCOMES) | set(cases.REASONS) | set(cases.STATUSES)
        for row in ROWS[1:]:
            text = cases.summary(row)
            with self.subTest(name=row['name']):
                self.assertTrue(text)
                for code in codes:
                    self.assertNotIn(code, text)

    def test_the_proof_rows_cover_account_caps_positions_carried_risk_ledger_and_refusals(self):
        rows = proof_rows(replay())
        tags = [row['row'] for row in rows]
        self.assertEqual(len(rows), 51)
        self.assertEqual(tags[0], 'account')
        self.assertEqual(tags[1], 'caps')
        self.assertEqual(tags[2], 'over_cap')
        self.assertEqual(tags[3], 'counts')
        self.assertEqual(tags.count('position'), 1)
        self.assertEqual(tags.count('carried'), 3)
        self.assertEqual(tags.count('ledger'), 27)
        self.assertEqual(tags.count('refusal'), 16)
        self.assertEqual(set(tags), {'account', 'caps', 'over_cap', 'counts', 'position',
                                     'carried', 'ledger', 'refusal'})
        self.assertEqual([row['seq'] for row in rows if row['row'] == 'refusal'], list(range(16)))
        self.assertEqual([row['group'] for row in rows if row['row'] == 'carried'],
                         ['crypto', 'metals', 'none'])
        self.assertNotIn('kind', tags)
        view = replay().review()
        self.assertEqual(set(rows[0]), {'row', 'currency', 'equity_minor', 'position_risk_minor',
                                        'carried_risk_minor', 'existing_risk_minor',
                                        'used_margin_minor', 'free_risk_minor', 'status'})
        self.assertEqual(set(rows[1]), {'row'} | set(view['caps']))
        self.assertEqual(set(rows[2]), {'row', 'symbols'})
        self.assertEqual(set(rows[3]), {'row', 'counts'})
        self.assertEqual(rows[3]['counts'], view['counts'])
        self.assertEqual(rows[2]['symbols'], view['over_cap'])
        self.assertEqual([row['seq'] for row in rows if row['row'] == 'position'], [0])

    def test_consolidated_facts_repeat_the_supplied_vocabulary(self):
        book = replay()
        facts, review = consolidated(book, ROWS)
        self.assertEqual(facts['kind'], 'tickframe-micro-account-sizing-week-v1')
        self.assertEqual(facts['version'], 1)
        self.assertEqual(facts['events'], len(ROWS))
        self.assertEqual(facts['currency'], ACCOUNT_CURRENCY)
        self.assertEqual(facts['symbols'], list(SYMBOLS))
        self.assertEqual(facts['groups'], list(GROUPS))
        self.assertEqual(facts['grids'], {s: dict(GRIDS[s]) for s in SYMBOLS})
        self.assertEqual(facts['lot_e6'], LOT_E6)
        self.assertEqual(facts['caps'], dict(per_position_percent=NEW_RISK_PERCENT,
                                             aggregate_percent=AGGREGATE_RISK_PERCENT,
                                             projected_margin_percent=PROJECTED_MARGIN_PERCENT,
                                             correlated_percent=CORRELATED_RISK_PERCENT))
        self.assertEqual(review, proof_rows(book))

    def test_frames_give_one_rendered_snapshot_per_observation(self):
        frames = cases.frames()
        self.assertEqual(len(frames), len(ROWS) - 1)
        for frame, row in zip(frames, ROWS[1:]):
            with self.subTest(index=frame['index']):
                self.assertEqual(frame['at_s'], row['data']['at_s'])
                self.assertEqual(frame['name'], row['name'])
                self.assertTrue(frame['summary'])
                self.assertEqual(frame['currency'], ACCOUNT_CURRENCY)
                self.assertGreater(frame['equity_minor'], 0)
                self.assertEqual(set(frame['caps']),
                                 {'per_position_minor', 'aggregate_minor',
                                  'projected_margin_minor', 'correlated_minor',
                                  'per_position_percent', 'aggregate_percent',
                                  'projected_margin_percent', 'correlated_percent'})
                self.assertEqual(frame['status'], 'sizing_review_ready_no_send_path')
                self.assertTrue(set(frame) >= {'positions', 'carried', 'over_cap', 'counts',
                                               'existing_risk_minor', 'used_margin_minor',
                                               'free_risk_minor', 'position_risk_minor',
                                               'carried_risk_minor'})
        self.assertEqual([f['index'] for f in frames], list(range(1, len(ROWS))))
        self.assertEqual(frames[-1]['positions'], replay().review()['positions'])

    def test_the_rendered_payload_carries_the_whole_week(self):
        data = cases.payload()
        self.assertEqual(set(data), {'title', 'subtitle', 'view', 'frames', 'sections', 'events',
                                     'anchor', 'refusals', 'ledger', 'symbols', 'grids', 'groups',
                                     'outcomes', 'reasons', 'statuses', 'caps', 'currency',
                                     'lot_e6'})
        self.assertEqual(len(data['frames']), len(ROWS) - 1)
        self.assertEqual(len(data['events']), len(ROWS) - 1)
        self.assertEqual(len(data['refusals']), 16)
        self.assertEqual(len(data['ledger']), 27)
        self.assertEqual(data['view']['status'], 'sizing_review_ready_no_send_path')
        self.assertEqual(data['anchor']['currency'], ACCOUNT_CURRENCY)
        self.assertEqual(data['anchor']['equity_minor'], EQUITY_MINOR)
        self.assertEqual(data['anchor']['lot_e6'], LOT_E6)
        self.assertEqual(data['symbols'], list(SYMBOLS))
        self.assertEqual(data['currency'], ACCOUNT_CURRENCY)
        self.assertEqual(len(data['outcomes']), 21)
        self.assertTrue(all(len(v) == 2 for v in data['outcomes'].values()))
        self.assertTrue(all(len(v) == 2 for v in data['reasons'].values()))
        self.assertTrue(all(len(v) == 2 for v in data['statuses'].values()))
        self.assertTrue(data['title'] and data['subtitle'])

    def test_the_sections_tile_the_week(self):
        data = cases.payload()
        self.assertEqual([(s['first'], s['last']) for s in data['sections']],
                         [(1, 12), (13, 23), (24, 35), (36, 47), (48, 59), (60, 76)])
        covered = [i for s in data['sections'] for i in range(s['first'], s['last'] + 1)]
        self.assertEqual(covered, list(range(1, len(ROWS))))
        for section in data['sections']:
            with self.subTest(section=section['title']):
                self.assertTrue(section['title'][0].isdigit())
                self.assertTrue(section['note'])
                self.assertLessEqual(section['first'], section['last'])

    def test_the_anchor_must_restate_the_control_facts(self):
        attacks = {
            'currency': (dict(currency='EUR'), 'Not a tickframe micro-account anchor.'),
            'lot size': (dict(lot_e6=100_000), 'Not a tickframe micro-account anchor.'),
            'equity': (dict(equity_minor=2_000),
                       'The anchor restates the equity the week is replayed under.'),
            'symbols': (dict(symbols=['BTCUSD', 'FXGOLD', 'ETHUSD']),
                        'The anchor restates the supported symbols in order.'),
            'grid': (dict(grids={**{s: dict(GRIDS[s]) for s in SYMBOLS},
                                 'FXGOLD': dict(min_e6=1, max_e6=1, step_e6=1)}),
                     'The anchor restates the volume grids it is replayed under.'),
            'cap': (dict(caps=dict(per_position_percent=20, aggregate_percent=40,
                                    projected_margin_percent=70, correlated_percent=30)),
                    'The anchor restates the four cap percentages.'),
            'aggregate cap': (dict(caps=dict(per_position_percent=10, aggregate_percent=50,
                                              projected_margin_percent=70,
                                              correlated_percent=30)),
                              'The anchor restates the four cap percentages.'),
            'margin cap': (dict(caps=dict(per_position_percent=10, aggregate_percent=40,
                                          projected_margin_percent=80, correlated_percent=30)),
                           'The anchor restates the four cap percentages.'),
            'correlated cap': (dict(caps=dict(per_position_percent=10, aggregate_percent=40,
                                              projected_margin_percent=70,
                                              correlated_percent=40)),
                               'The anchor restates the four cap percentages.'),
            'group': (dict(groups=dict(metals=['FXGOLD'], crypto=['BTCUSD'])),
                      'The anchor restates the correlation groups.'),
            'opened': (dict(opened_at_s=0),
                       'The week opens at a whole positive second.'),
            'extra key': (dict(extra=1), 'The anchor names every control fact exactly once.'),
        }
        for name, (changes, message) in attacks.items():
            with self.subTest(attack=name):
                rows = [dict(name='anchor', data=dict(ROWS[0]['data'], **changes))] + ROWS[1:]
                with self.assertRaises(InvalidCheckpoint) as ctx:
                    anchor(rows)
                self.assertIn(message, str(ctx.exception))
        with self.assertRaises(InvalidCheckpoint) as ctx:
            anchor(ROWS[1:])
        self.assertIn('opens with its supplied anchor facts', str(ctx.exception))
        with self.assertRaises(InvalidCheckpoint) as ctx:
            anchor([ROWS[0]])
        self.assertIn('at least one observation', str(ctx.exception))


class TestJournalPersistence(unittest.TestCase):
    def test_write_then_load_replays_the_identical_review(self):
        with TemporaryDirectory() as tmp:
            path = str(Path(tmp) / 'sizing.json')
            book_out, facts, review = write(path, ROWS)
            again, facts2, review2 = load(path)
            self.assertEqual(review2, review)
            self.assertEqual(facts2, facts)
            self.assertEqual(again.review(), book_out.review())
            self.assertEqual(reopen(path)['status'], 'sizing_review_ready_no_send_path')

    def test_a_tampered_journal_is_refused_whatever_was_changed(self):
        attacks = {
            'meta kind': (lambda d: d['meta'].update(kind='tickframe-command-channel-week-v1'),
                          'Not a micro-account sizing week journal.', False),
            'meta field set': (lambda d: d['meta'].pop('head'),
                               'The sizing meta line names every control field.', False),
            'meta type': (lambda d: d.update(meta='x'),
                          'The sizing meta line must be an object.', False),
            'version': (lambda d: d['meta'].update(version='1'),
                        'The journal version is a positive integer.', False),
            'zero events': (lambda d: d['meta'].update(events=0),
                            'The sizing week records its anchor facts and an observation.', False),
            'row count': (lambda d: d['rows'].pop(),
                          'The journal row count must match its events and review rows.', False),
            'head': (lambda d: d['meta'].update(head='0' * 64),
                     'The sizing week digest does not match its events.', False),
            'tail': (lambda d: d['meta'].update(tail='0' * 64),
                     'The sizing review digest does not match its rows.', False),
            'parent': (lambda d: d['meta'].update(parent='0' * 64),
                       'The journal parent does not match its own contents.', False),
            'short digest': (lambda d: d['meta'].update(head='abc'),
                             'The journal head must be a 64-character digest.', False),
            'future write': (lambda d: d['meta'].update(written_s=9e18),
                             'The journal claims a future write time.', False),
            'written_s type': (lambda d: d['meta'].update(written_s='now'),
                               'The journal must record when it was written.', False),
            'non-row object': (lambda d: d['rows'].__setitem__(2, 'x'),
                               'Every journal row must be an object.', False),
            'extra top key': (lambda d: d.update(extra=1),
                              'A sizing journal holds its meta line and its rows.', False),
            'extra meta key': (lambda d: d['meta'].update(extra=1),
                               'The sizing meta line names every control field.', False),
            'parent left stale': (lambda d: self._reseal(self._drop(d, 'close'), parent=False),
                                  'The journal parent does not match its own contents.', False),
            'row shape': (lambda d: d['rows'][1].update(extra=1),
                          'Every journal event names its kind and its supplied facts.', True),
            'unknown event': (lambda d: d['rows'][1].update(name='launch'),
                              'Not a recorded sizing event.', True),
            'missing fact': (lambda d: d['rows'][1]['data'].pop('at_s'),
                             'A recorded event supplies exactly the facts its kind names.', True),
            'float amount': (lambda d: self._mutate(d, 'open', 'new_loss_minor', 10.5),
                             'Every supplied amount, volume and second is a whole number.', True),
            'boolean amount': (lambda d: self._mutate(d, 'withdrawal', 'minor', True),
                               'Every supplied amount, volume and second is a whole number.', True),
            'non-string name': (lambda d: self._mutate(d, 'open', 'symbol', 7),
                                'Every supplied name is a string.', True),
            # Re-sealed semantic changes: only the replay-then-compare proof can catch them.
            'dropped volume': (lambda d: self._mutate(d, 'open', 'wanted_e6', 20_000, nth=8),
                               'different sizing review', True),
            'changed loss': (lambda d: self._mutate(d, 'open', 'new_loss_minor', 1, nth=8),
                             'different sizing review', True),
            'changed deposit': (lambda d: self._mutate(d, 'deposit', 'minor', 1, nth=6),
                                'different sizing review', True),
            'changed mark': (lambda d: self._mutate(d, 'mark', 'equity_minor', 9_999, nth=1),
                             'different sizing review', True),
            'dropped event': (lambda d: self._drop(d, 'close'),
                              'different sizing review', True),
            'reordered events': (lambda d: self._swap(d), 'never runs backwards', True),
            'unknown symbol': (lambda d: self._mutate(d, 'open', 'symbol', 'XAUUSD', nth=8),
                               'different sizing review', True),
            'unknown group': (lambda d: self._mutate(d, 'carried', 'group', 'bogus'),
                              'different sizing review', True),
            'unknown currency': (lambda d: self._mutate(d, 'deposit', 'currency', 'XYZ'),
                                 'different sizing review', True),
        }
        with TemporaryDirectory() as tmp:
            good = Path(tmp) / 'good.json'
            write(str(good), ROWS)
            raw = good.read_bytes()
            for name, (mutate, message, reseal) in attacks.items():
                with self.subTest(attack=name):
                    broken = json.loads(raw)
                    mutate(broken)
                    if reseal:
                        self._reseal(broken)
                    target = Path(tmp) / 'broken.json'
                    target.write_text(json.dumps(broken, sort_keys=True))
                    with self.assertRaises(InvalidCheckpoint) as ctx:
                        load(str(target))
                    self.assertIn(message, str(ctx.exception))
            malformed = Path(tmp) / 'malformed.json'
            malformed.write_bytes(b'{')
            with self.assertRaises(InvalidCheckpoint) as ctx:
                load(str(malformed))
            self.assertIn('not valid JSON', str(ctx.exception))
            with self.assertRaises(InvalidCheckpoint) as ctx:
                load(str(Path(tmp) / 'absent.json'))
            self.assertIn('Cannot read sizing journal', str(ctx.exception))
            stale = json.loads(raw)
            stale['meta']['written_s'] -= 10
            target = Path(tmp) / 'stale.json'
            target.write_text(json.dumps(stale, sort_keys=True))
            with self.assertRaises(InvalidCheckpoint) as ctx:
                load(str(target))
            self.assertIn('stale', str(ctx.exception))

    def test_a_long_refusal_run_never_books_a_position_and_the_next_honest_one_still_fits(self):
        """Refusals must not wedge the book: this is what the anchor re-checks at every step."""
        at = OPENED_S
        rows = [dict(name='anchor', data=dict(ROWS[0]['data'], opened_at_s=at))]
        for index in range(20):
            at += 1
            rows.append(dict(name='open', data=dict(at_s=at, symbol='FXGOLD', wanted_e6=10_000,
                                                    new_loss_minor=10_000, margin_minor=10)))
        book = anchor(rows)
        self.assertEqual(book.positions, {})
        self.assertEqual(book.counts['candidates'], 20)
        self.assertEqual(book.counts['refused'], 20)
        self.assertEqual(book.counts['fits'], 0)
        self.assertEqual(len(book.refusals), 20)
        at += 1
        rows.append(dict(name='open', data=dict(at_s=at, symbol='FXGOLD', wanted_e6=10_000,
                                                new_loss_minor=100, margin_minor=1)))
        book = anchor(rows)
        self.assertEqual(book.counts['fits'], 1)
        self.assertEqual(book.positions['FXGOLD']['risk_minor'], 100)
        self.assertEqual(book.review()['status'], 'sizing_review_ready_no_send_path')

    def test_an_anchor_that_replays_to_a_different_review_is_refused(self):
        with TemporaryDirectory() as tmp:
            path = str(Path(tmp) / 's.json')
            write(path, ROWS)
            payload = json.loads(Path(path).read_text())
            n = payload['meta']['events']
            review = payload['rows'][n:]
            review[0]['equity_minor'] = 99_999
            payload['meta']['tail'] = _digest(canonical_json(review))
            payload['meta']['parent'] = _digest(canonical_json(
                dict(head=payload['meta']['head'], tail=payload['meta']['tail'], events=n,
                     rows=len(review))))
            target = Path(tmp) / 'q.json'
            target.write_text(json.dumps(payload, sort_keys=True))
            with self.assertRaises(InvalidCheckpoint) as ctx:
                load(str(target))
            self.assertIn('different sizing review', str(ctx.exception))

    def test_the_reopen_view_names_what_a_separate_process_would_need(self):
        with TemporaryDirectory() as tmp:
            path = str(Path(tmp) / 's.json')
            write(path, ROWS)
            view = reopen(path)
            self.assertEqual(view['kind'], 'separate-process-reopen')
            self.assertTrue(view['fresh'])
            self.assertEqual(view['currency'], ACCOUNT_CURRENCY)
            self.assertEqual(view['equity_minor'], 1_500)
            self.assertEqual(view['existing_risk_minor'], 250)
            self.assertEqual(view['used_margin_minor'], 150)
            self.assertEqual(view['free_risk_minor'], 350)
            self.assertEqual(view['over_cap'], [])
            self.assertEqual(view['positions'], [dict(symbol='FXGOLD', volume_e6=10_000,
                                                      risk_minor=150, margin_minor=150,
                                                      at_s=1_067, group='metals')])
            self.assertEqual(view['counts'], COUNTS)
            self.assertEqual(view['caps']['per_position_minor'], 150)
            self.assertEqual(view['status'], 'sizing_review_ready_no_send_path')

    def test_a_reopen_under_a_fault_injection_is_blocked_but_still_verifies(self):
        with TemporaryDirectory() as tmp:
            path = str(Path(tmp) / 's.json')
            book, _, review = write(path, ROWS)
            reloaded, _, rows = load(path)
            self.assertEqual(rows, review)
            self.assertEqual(reloaded.review(fault=True)['status'], 'blocked')
            self.assertEqual(book.review(), reloaded.review())

    def test_a_written_journal_survives_a_byte_for_byte_copy(self):
        with TemporaryDirectory() as tmp:
            src = Path(tmp) / 's.json'
            write(str(src), ROWS)
            dst = Path(tmp) / 'copy.json'
            dst.write_bytes(src.read_bytes())
            self.assertEqual(load(str(dst))[1:], load(str(src))[1:])

    def test_the_row_reader_refuses_a_negative_supplied_second(self):
        for name, data in (('mark', dict(equity_minor=1_000)),
                           ('open', dict(symbol='FXGOLD', wanted_e6=10_000, new_loss_minor=1,
                                         margin_minor=1))):
            with self.subTest(name=name):
                with self.assertRaises(InvalidCheckpoint) as ctx:
                    journal_event(dict(name=name, data=dict(data, at_s=-1)), 0)
                self.assertIn('whole non-negative second', str(ctx.exception))

    def test_the_row_reader_typed_every_supplied_fact(self):
        for row in ROWS:
            if row['name'] == 'anchor':
                continue
            with self.subTest(name=row['name'], at_s=row['data']['at_s']):
                fact = journal_event(row, OPENED_S)
                self.assertEqual(fact.at_s, row['data']['at_s'])
                self.assertEqual(type(fact.data).__name__, TYPED[row['name']])
                self.assertEqual(fact.data.at_s, row['data']['at_s'])
        with self.assertRaises(InvalidCheckpoint) as ctx:
            journal_event(dict(name='open', data=dict(at_s=OPENED_S - 1, symbol='FXGOLD',
                                                      wanted_e6=1, new_loss_minor=1,
                                                      margin_minor=1)), OPENED_S)
        self.assertIn('cannot precede the week opening', str(ctx.exception))

    @staticmethod
    def _drop(payload, name):
        for index, row in enumerate(payload['rows']):
            if row.get('name') == name:
                del payload['rows'][index]
                payload['meta']['events'] -= 1
                return payload
        raise AssertionError(f'no {name} row to drop')

    @staticmethod
    def _reseal(payload, parent=True):
        """Recompute the digests so a semantic change is caught by the replay, not by the hash."""
        n = payload['meta']['events']
        events, review = payload['rows'][:n], payload['rows'][n:]
        head, tail = _digest(canonical_json(events)), _digest(canonical_json(review))
        payload['meta'].update(head=head, tail=tail, rows=len(review))
        if parent:
            payload['meta']['parent'] = _digest(canonical_json(
                dict(head=head, tail=tail, events=n, rows=len(review))))
        return payload

    @staticmethod
    def _swap(payload):
        rows = payload['rows']
        rows[2], rows[3] = rows[3], rows[2]

    def _mutate(self, payload, name, field, value, nth=0):
        seen = 0
        for row in payload['rows']:
            if row.get('name') != name:
                continue
            if seen == nth:
                before = row['data'][field]
                row['data'][field] = value
                if before == value:
                    raise AssertionError(f'{name}.{field} already held {value!r}')
                return
            seen += 1
        raise AssertionError(f'no {name} row {nth} to mutate')


if __name__ == '__main__':
    unittest.main()
