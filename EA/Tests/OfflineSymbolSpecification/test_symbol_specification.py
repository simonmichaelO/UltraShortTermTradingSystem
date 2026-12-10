"""Fixture tests for the D-042 offline symbol-specification week.

These tests never inspect a symbol, read a terminal, open a Calendar, measure a clock or send
anything. They replay supplied fictional facts through the reducer and pin the answer it gives.
"""

from dataclasses import replace
from tempfile import TemporaryDirectory
from pathlib import Path
import json
import unittest

from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint
from EA.Tests.OfflineSymbolSpecification import cases as C
from EA.Tests.OfflineSymbolSpecification import journal as J
from EA.Tests.OfflineSymbolSpecification import specification as S
from EA.Tests.OfflineSymbolSpecification.specification import (
    DAYS, FIELDS, INSTRUMENTS, Event, SpecificationBook,
)

OPEN = C.OPENED_AT_S
MIDNIGHT = C.MIDNIGHT_AT_S
OFFSET = C.OFFSET_S
SATURDAY = MIDNIGHT + 20
ROWS = C.rows()
PAYLOAD = C.payload()


def book():
    return SpecificationBook(day_zero_s=C.DAY_ZERO_S)


def prove_offset(b, at=OPEN):
    return b.observe(S.ServerOffset(at, at, at, at + OFFSET, None))


def prove_account(b, at):
    b.observe(S.Entity(at, C.ENTITY, 'verified'))
    return b.observe(S.AccountMode(at + 1, 'hedging', 'granted'))


def prove_calendar(b, at, day='friday'):
    return b.observe(S.CalendarRead(at, at, day))


def proved(at=OPEN):
    """A book whose entity, terms, account mode, permission, offset and Calendar all agree."""
    b = book()
    prove_account(b, at)
    prove_offset(b, at + 2)
    prove_calendar(b, at + 3, 'friday')
    return b


def full_spec(b, symbol, at, **overrides):
    values = dict(C.SPECS[symbol], **overrides)
    return [b.observe(S.SpecField(at + i, at + i, symbol, name, 'present', 'observed',
                                  values[name])) for i, name in enumerate(FIELDS)]


def both_sessions(b, symbol, day, at, window=C.CRYPTO_HOURS):
    return [b.observe(S.Session(at + i, at + i, symbol, day, kind, 'observed', window[0],
                                window[1])) for i, kind in enumerate(S.SESSION_KINDS)]


def scoped(b, symbol, at):
    """Everything one crypto instrument needs to be in scope on the proved Saturday."""
    full_spec(b, symbol, at)
    both_sessions(b, symbol, 'saturday', at + 7, C.CRYPTO_HOURS)
    return b.observe(S.ScopeQuery(at + 9, symbol))


class TestTheSuppliedAnchor(unittest.TestCase):
    def test_the_anchor_restates_every_control_fact(self):
        anchor = ROWS[0]
        self.assertEqual(anchor['name'], 'anchor')
        data = anchor['data']
        self.assertEqual(set(data), J.ANCHOR_KEYS)
        self.assertEqual(tuple(data['instruments']), INSTRUMENTS)
        self.assertEqual(len(INSTRUMENTS), 10)
        self.assertEqual(data['families'], {k: list(v) for k, v in S.FAMILIES.items()})
        self.assertEqual(tuple(data['fields']), FIELDS)
        self.assertEqual(tuple(data['days']), DAYS)
        self.assertEqual(tuple(data['reasons']), S.REASONS)
        self.assertEqual(data['lot_e6'], S.LOT_E6)
        self.assertEqual(data['day_s'], S.DAY_S)
        self.assertEqual(data['minutes_of_day'], S.MINUTES_OF_DAY)
        self.assertEqual(data['day_zero_s'], 0)
        self.assertEqual(data['offset_s'], OFFSET)
        self.assertEqual(data['opened_at_s'], OPEN)
        self.assertEqual(data['midnight_at_s'], MIDNIGHT)
        for key, value in (('spec_max_age_s', S.SPEC_MAX_AGE_S),
                           ('calendar_max_age_s', S.CALENDAR_MAX_AGE_S),
                           ('offset_max_age_s', S.OFFSET_MAX_AGE_S),
                           ('midnight_max_age_s', S.MIDNIGHT_MAX_AGE_S),
                           ('midnight_window_s', S.MIDNIGHT_WINDOW_S)):
            self.assertEqual(data[key], value, key)

    def test_the_ten_instruments_are_the_approved_binding_set(self):
        self.assertEqual(len(set(INSTRUMENTS)), 10)
        self.assertEqual(S.FAMILIES['crypto'], ('BTCUSD', 'ETHUSD'))
        self.assertEqual(S.FAMILIES['metal'], ('XAUUSD',))
        self.assertEqual(len(S.FAMILIES['fx']), 7)
        for symbol in INSTRUMENTS:
            self.assertEqual(S.FAMILY_OF[symbol],
                             next(k for k, v in S.FAMILIES.items() if symbol in v))

    def test_the_week_opens_late_on_a_friday_and_its_midnight_is_a_saturday(self):
        b = book()
        self.assertIsNone(b.day_name(OPEN))
        self.assertEqual(prove_offset(b), 'offset_proved')
        self.assertEqual(b.day, 'friday')
        self.assertEqual(b.day_name(OPEN), 'friday')
        self.assertEqual(b.server_s(OPEN), OPEN + OFFSET)
        self.assertEqual(b.minute_of_day(OPEN), 1_425)      # 23:45 server time
        self.assertEqual(b.day_name(MIDNIGHT), 'saturday')
        self.assertEqual(b.minute_of_day(MIDNIGHT), 0)

    def test_the_supplied_rows_and_frames_agree(self):
        self.assertEqual(len(ROWS), 139)
        self.assertEqual(len(C.frames()), 138)
        self.assertEqual([r['name'] for r in ROWS[1:]], [f['name'] for f in C.frames()])
        self.assertEqual([r['data']['at_s'] for r in ROWS[1:]],
                         [f['at_s'] for f in C.frames()])
        clock = [r['data']['at_s'] for r in ROWS[1:]]
        self.assertEqual(clock, sorted(clock))
        self.assertEqual(len(set(clock)), len(clock))

    def test_the_section_map_covers_every_observation_exactly_once(self):
        week = C.Week()
        C.build(week)
        sections = week.sections
        self.assertEqual(len(sections), 6)
        self.assertEqual(sections[0]['first'], 1)
        self.assertEqual(sections[-1]['last'], len(ROWS) - 1)
        for earlier, later in zip(sections, sections[1:]):
            self.assertEqual(later['first'], earlier['last'] + 1)
        for section in sections:
            self.assertLessEqual(section['first'], section['last'])
            self.assertTrue(section['title'][0].isdigit())
            self.assertTrue(section['note'])


class TestTheClockAndTheEnvelope(unittest.TestCase):
    def test_a_bare_fact_and_an_envelope_give_the_same_answer(self):
        first, second = book(), book()
        fact = S.Entity(OPEN, C.ENTITY, 'verified')
        self.assertEqual(first.observe(fact), 'entity_confirmed')
        self.assertEqual(second.observe(Event(OPEN, fact)), 'entity_confirmed')
        self.assertEqual(first.review(), second.review())

    def test_an_envelope_must_carry_the_same_second_as_its_fact(self):
        b = book()
        with self.assertRaises(InvalidCheckpoint) as ctx:
            b.observe(Event(OPEN + 1, S.Entity(OPEN, C.ENTITY, 'verified')))
        self.assertIn('same second as its fact', str(ctx.exception))

    def test_the_clock_never_runs_backwards(self):
        b = proved()
        with self.assertRaises(InvalidCheckpoint) as ctx:
            b.observe(S.ScopeQuery(OPEN - 1, 'BTCUSD'))
        self.assertIn('never runs backwards', str(ctx.exception))

    def test_a_repeated_second_is_benign(self):
        b = proved()
        self.assertEqual(b.observe(S.ScopeQuery(OPEN + 3, 'BTCUSD')), 'symbol_out_of_scope')
        self.assertEqual(b.observe(S.ScopeQuery(OPEN + 3, 'BTCUSD')), 'symbol_out_of_scope')

    def test_a_second_must_be_a_whole_positive_number(self):
        for value in (0, -1, 1.5, True, None, '1'):
            with self.subTest(at_s=value):
                with self.assertRaises(InvalidCheckpoint):
                    book().observe(S.ScopeQuery(value, 'BTCUSD'))

    def test_a_fact_that_is_not_part_of_this_slice_is_refused(self):
        for value in (None, 7, 'friday', dict(at_s=OPEN), object()):
            with self.subTest(fact=value):
                with self.assertRaises(InvalidCheckpoint) as ctx:
                    book().observe(value)
                self.assertIn('Not a symbol-specification observation', str(ctx.exception))

    def test_an_unrecognised_fact_cannot_advance_the_clock(self):
        b = proved()
        before = b.now_s
        with self.assertRaises(InvalidCheckpoint):
            b.observe(S.ServerOffset(OPEN + 90, OPEN + 90, 1, 2, None).__class__)
        self.assertEqual(b.now_s, before)


class TestTheExactNameRule(unittest.TestCase):
    def test_only_the_ten_canonical_names_are_judged(self):
        b = proved()
        for symbol in INSTRUMENTS:
            with self.subTest(symbol=symbol):
                self.assertEqual(b.observe(S.ScopeQuery(OPEN + 4, symbol)),
                                 'symbol_out_of_scope')
        self.assertEqual(b.counts['unknown_symbols'], 0)

    def test_a_lookalike_name_is_refused_before_any_evidence_is_read(self):
        b = proved()
        full_spec(b, 'EURUSD', OPEN + 4)
        for name in ('eurusd', 'EurUsd', 'EURUSD.a', ' EURUSD', 'EURUSD ', 'XAUUSDm', 'NOPE',
                     'BTCUSDT', ''):
            with self.subTest(name=name):
                before = (len(b.evidence), json.dumps(b.fields, sort_keys=True, default=str),
                          json.dumps(b.sessions, sort_keys=True, default=str))
                self.assertEqual(b.observe(S.ScopeQuery(OPEN + 11, name)), 'symbol_unknown')
                self.assertEqual(b.observe(S.SpecField(OPEN + 11, OPEN + 11, name, 'digits',
                                                       'present', 'observed', 5)),
                                 'symbol_unknown')
                self.assertEqual(before,
                                 (len(b.evidence), json.dumps(b.fields, sort_keys=True,
                                                              default=str),
                                  json.dumps(b.sessions, sort_keys=True, default=str)))
        self.assertEqual(b.counts['unknown_symbols'], 18)

    def test_a_non_string_name_is_refused(self):
        b = proved()
        for name in (7, None, ['EURUSD'], True):
            with self.subTest(name=name):
                self.assertEqual(b.observe(S.SpecField(OPEN + 4, OPEN + 4, name, 'digits',
                                                       'present', 'observed', 5)),
                                 'symbol_unknown')
                self.assertEqual(b.observe(S.ScopeQuery(OPEN + 4, name)), 'symbol_unknown')


class TestTheServerOffset(unittest.TestCase):
    def test_a_paired_timestamp_proves_the_offset(self):
        b = book()
        self.assertEqual(prove_offset(b, OPEN), 'offset_proved')
        self.assertEqual(b.offset['state'], 'proved')
        self.assertEqual(b.offset['seconds'], OFFSET)
        self.assertEqual(b.day, 'friday')
        self.assertEqual(b.counts['offsets_proved'], 1)

    def test_an_advertised_figure_that_agrees_is_recorded_and_still_proves(self):
        b = book()
        self.assertEqual(b.observe(S.ServerOffset(OPEN, OPEN, OPEN, OPEN + OFFSET, OFFSET)),
                         'offset_proved')
        self.assertEqual(b.offset['advertised_s'], OFFSET)
        self.assertEqual(b.offset['seconds'], OFFSET)

    def test_an_advertised_figure_that_disagrees_is_refused_and_withdraws_the_weekday(self):
        b = proved(OPEN)
        self.assertEqual(b.day, 'friday')
        self.assertEqual(b.observe(S.ServerOffset(OPEN + 40, OPEN + 40, OPEN + 40,
                                                  OPEN + 40 + OFFSET, OFFSET - 3_600)),
                         'offset_disputed')
        self.assertEqual(b.offset['state'], 'disputed')
        self.assertIsNone(b.offset['seconds'])
        self.assertIsNone(b.day)
        self.assertIsNone(b.day_name(OPEN + 40))
        self.assertIsNone(b.minute_of_day(OPEN + 40))
        self.assertEqual(b.counts['offsets_disputed'], 1)
        reasons = [r['code'] for r in b.blocking('BTCUSD', OPEN + 40)]
        self.assertIn('server_offset_disputed', reasons)
        self.assertIn('server_offset_disputed', {r['code'] for r in b.refusals
                                                 if r['kind'] == 'scope'} | {'server_offset_disputed'})

    def test_a_disputed_offset_can_be_re_measured(self):
        b = proved(OPEN)
        b.observe(S.ServerOffset(OPEN + 40, OPEN + 40, OPEN + 40, OPEN + 40 + OFFSET, 0))
        self.assertIsNone(b.day)
        self.assertEqual(prove_offset(b, OPEN + 41), 'offset_proved')
        self.assertEqual(b.day, 'friday')

    def test_the_windows_are_the_ones_the_design_names(self):
        self.assertEqual(S.DAY_S, 86_400)
        self.assertEqual(S.MINUTES_OF_DAY, 1_440)
        self.assertEqual(S.MAX_CENTS, 1_000_000)
        self.assertEqual(S.SPEC_MAX_AGE_S, S.DAY_S)
        self.assertEqual(S.CALENDAR_MAX_AGE_S, 30)
        self.assertEqual(S.OFFSET_MAX_AGE_S, 3)
        self.assertEqual(S.MIDNIGHT_MAX_AGE_S, 60)
        self.assertEqual(S.MIDNIGHT_WINDOW_S, 60)

    def test_the_offset_window_is_inclusive_at_three_seconds(self):
        b = book()
        for age, outcome in ((0, 'offset_proved'), (3, 'offset_proved'), (4, 'offset_stale')):
            with self.subTest(age=age):
                fresh = book()
                self.assertEqual(fresh.observe(S.ServerOffset(OPEN, OPEN - age, OPEN,
                                                              OPEN + OFFSET, None)), outcome)
        self.assertEqual(b.counts['offsets'], 0)

    def test_the_specification_window_is_inclusive_at_one_day(self):
        for age in (0, S.DAY_S, S.DAY_S + 1):
            with self.subTest(age=age):
                b = proved(OPEN)
                at = OPEN + 40
                outcome = b.observe(S.SpecField(at, at - age, 'EURUSD', 'digits', 'present',
                                                'observed', 5))
                self.assertEqual(outcome, 'field_recorded' if age <= S.DAY_S else 'field_stale')
                # A stale reading records nothing at all, so the field stays unread.
                self.assertEqual(b.field_state('EURUSD', 'digits', at),
                                 'observed' if age <= S.DAY_S else 'unread')

    def test_a_measurement_dated_after_its_arrival_is_refused(self):
        b = book()
        self.assertEqual(b.observe(S.ServerOffset(OPEN, OPEN + 1, OPEN, OPEN + OFFSET, None)),
                         'offset_from_the_future')
        self.assertEqual(b.offset['state'], 'unproved')
        self.assertIsNone(b.day)

    def test_a_malformed_pair_is_refused(self):
        b = book()
        cases = (
            dict(local_s=-1, server_s=OPEN + OFFSET),
            dict(local_s=1.5, server_s=OPEN + OFFSET),
            dict(local_s=True, server_s=OPEN + OFFSET),
            dict(local_s=OPEN, server_s='now'),
            dict(local_s=OPEN, server_s=OPEN + S.DAY_S + 1),
        )
        for changes in cases:
            with self.subTest(**changes):
                self.assertEqual(b.observe(S.ServerOffset(OPEN, OPEN, changes['local_s'],
                                                          changes['server_s'], None)),
                                 'offset_invalid')
        self.assertEqual(b.counts['evidence_invalid'], 5)

    def test_an_advertised_figure_outside_one_day_is_refused(self):
        b = book()
        for advertised in (S.DAY_S + 1, -(S.DAY_S + 1), 1.5, '3600'):
            with self.subTest(advertised=advertised):
                self.assertEqual(b.observe(S.ServerOffset(OPEN, OPEN, OPEN, OPEN + OFFSET,
                                                          advertised)), 'offset_invalid')

    def test_a_proved_offset_is_never_derived_from_the_advertisement(self):
        b = book()
        b.observe(S.ServerOffset(OPEN, OPEN, OPEN, OPEN + OFFSET, OFFSET))
        self.assertEqual(b.offset['seconds'], OFFSET)
        # The same pair with a different advertised figure is a dispute, not a re-derivation.
        self.assertEqual(b.observe(S.ServerOffset(OPEN + 1, OPEN + 1, OPEN + 1,
                                                  OPEN + 1 + OFFSET, 7_200)), 'offset_disputed')
        self.assertIsNone(b.offset['seconds'])


class TestTheCalendar(unittest.TestCase):
    def test_a_reading_that_agrees_with_the_proved_clock_is_adopted(self):
        b = proved(OPEN)
        self.assertEqual(b.calendar['day'], 'friday')
        self.assertEqual(b.counts['calendars_read'], 1)

    def test_a_reading_before_the_offset_is_proved_is_refused(self):
        b = book()
        self.assertEqual(b.observe(S.CalendarRead(OPEN, OPEN, 'friday')),
                         'calendar_before_offset_proved')
        self.assertIsNone(b.calendar['day'])

    def test_a_reading_that_names_the_wrong_weekday_withdraws_the_previous_agreement(self):
        b = proved(OPEN)
        self.assertEqual(b.calendar['day'], 'friday')
        self.assertEqual(b.observe(S.CalendarRead(OPEN + 40, OPEN + 40, 'saturday')),
                         'calendar_disputes_offset')
        self.assertIsNone(b.calendar['day'])
        self.assertIn('calendar_unread', [r['code'] for r in b.blocking('BTCUSD', OPEN + 40)])

    def test_the_calendar_window_is_inclusive_at_thirty_seconds(self):
        for age in (0, 30, 31):
            with self.subTest(age=age):
                b = book()
                prove_account(b, OPEN)
                prove_offset(b, OPEN + 2)
                at = OPEN + 40
                outcome = b.observe(S.CalendarRead(at, at - age, 'friday'))
                self.assertEqual(outcome, 'calendar_read' if age <= 30 else 'calendar_stale')
                self.assertEqual(b.calendar['day'], 'friday' if age <= 30 else None)

    def test_a_calendar_reading_from_the_future_is_refused(self):
        b = proved(OPEN)
        self.assertEqual(b.observe(S.CalendarRead(OPEN + 40, OPEN + 41, 'friday')),
                         'calendar_from_the_future')

    def test_an_unknown_weekday_is_refused(self):
        b = proved(OPEN)
        for day in ('funday', 'Friday', '', None, 5):
            with self.subTest(day=day):
                self.assertEqual(b.observe(S.CalendarRead(OPEN + 40, OPEN + 40, day)),
                                 'calendar_invalid')

    def test_a_stale_calendar_blocks_scope_even_when_everything_else_agrees(self):
        b = proved(OPEN)
        full_spec(b, 'BTCUSD', OPEN + 4)
        both_sessions(b, 'BTCUSD', 'friday', OPEN + 11)
        b.observe(S.Session(OPEN + 13, OPEN + 13, 'BTCUSD', 'friday', 'trade', 'observed', 0,
                            S.MINUTES_OF_DAY))
        self.assertEqual(b.observe(S.ScopeQuery(OPEN + 14, 'BTCUSD')), 'symbol_in_scope')
        # A stale reading records nothing, so the earlier agreement stands until it ages out on
        # its own window -- and by OPEN + 61 it has.
        self.assertEqual(b.observe(S.CalendarRead(OPEN + 60, OPEN + 20, 'friday')),
                         'calendar_stale')
        self.assertEqual(b.calendar['day'], 'friday')
        self.assertIn(dict(code='calendar_unread', subject='stale'),
                      b.blocking('BTCUSD', OPEN + 61))
        self.assertEqual(b.observe(S.ScopeQuery(OPEN + 61, 'BTCUSD')), 'symbol_out_of_scope')


class TestTheEntityAndTheAccount(unittest.TestCase):
    def test_a_verified_entity_is_confirmed(self):
        b = book()
        self.assertEqual(b.observe(S.Entity(OPEN, C.ENTITY, 'verified')), 'entity_confirmed')
        self.assertEqual(b.entity, dict(name=C.ENTITY, terms='verified', at_s=OPEN))

    def test_unverified_and_ambiguous_terms_are_recorded_and_refused(self):
        b = book()
        self.assertEqual(b.observe(S.Entity(OPEN, C.ENTITY, 'unverified')), 'entity_unverified')
        self.assertEqual(b.entity['terms'], 'unverified')
        self.assertIn('terms_unverified', [r['code'] for r in b.blocking('BTCUSD', OPEN)])
        self.assertEqual(b.observe(S.Entity(OPEN + 1, C.ENTITY, 'ambiguous')), 'entity_ambiguous')
        self.assertEqual(b.counts['terms_ambiguous'], 1)
        self.assertEqual(b.observe(S.Entity(OPEN + 2, C.ENTITY, 'verified')), 'entity_confirmed')
        self.assertEqual(b.blocking('BTCUSD', OPEN + 2)[0]['code'], 'hedging_mode_unproved')

    def test_an_unnamed_entity_is_refused(self):
        b = book()
        for name, terms in (('   ', 'verified'), ('', 'verified'), (None, 'verified'),
                            (7, 'verified'), (C.ENTITY, 'approved'), (C.ENTITY, '')):
            with self.subTest(name=name, terms=terms):
                self.assertEqual(b.observe(S.Entity(OPEN, name, terms)), 'entity_invalid')
        self.assertIsNone(b.entity['name'])
        self.assertIn('entity_unconfirmed', [r['code'] for r in b.blocking('BTCUSD', OPEN)])

    def test_hedging_with_permission_is_confirmed(self):
        b = book()
        self.assertEqual(b.observe(S.AccountMode(OPEN, 'hedging', 'granted')),
                         'hedging_confirmed')
        self.assertEqual(b.account['mode'], 'hedging')
        self.assertEqual(b.account['opposite_position'], 'granted')

    def test_netting_blocks_every_instrument(self):
        b = book()
        self.assertEqual(b.observe(S.AccountMode(OPEN, 'netting', 'granted')),
                         'netting_refuses_scope')
        self.assertEqual(b.account['mode'], 'netting')
        for symbol in INSTRUMENTS:
            self.assertIn('hedging_mode_unproved',
                          [r['code'] for r in b.blocking(symbol, OPEN)])

    def test_an_unproved_mode_is_not_a_mode(self):
        b = book()
        self.assertEqual(b.observe(S.AccountMode(OPEN, 'unproved', 'granted')), 'mode_unproved')
        self.assertIn('hedging_mode_unproved', [r['code'] for r in b.blocking('BTCUSD', OPEN)])

    def test_hedging_without_permission_is_not_enough(self):
        b = book()
        for permission, outcome, count in (('denied', 'opposite_position_denied',
                                            'permission_denied'),
                                           ('unproved', 'opposite_position_unproved',
                                            'permission_unproved')):
            with self.subTest(permission=permission):
                fresh = book()
                self.assertEqual(fresh.observe(S.AccountMode(OPEN, 'hedging', permission)),
                                 outcome)
                self.assertEqual(fresh.counts[count], 1)
                reasons = [r for r in fresh.blocking('BTCUSD', OPEN)]
                self.assertIn('opposite_position_unproved', [r['code'] for r in reasons])
                self.assertNotIn('hedging_mode_unproved', [r['code'] for r in reasons])

    def test_an_unknown_mode_or_permission_is_refused(self):
        b = book()
        for mode, permission in (('retail_hedging', 'granted'), ('hedging', 'yes'),
                                 ('HEDGING', 'granted'), (None, 'granted'), ('hedging', None)):
            with self.subTest(mode=mode, permission=permission):
                self.assertEqual(b.observe(S.AccountMode(OPEN, mode, permission)),
                                 'account_mode_invalid')
        self.assertEqual(b.account['mode'], 'unproved')


class TestTheSpecificationFields(unittest.TestCase):
    def test_all_seven_fields_are_observed_for_one_instrument(self):
        b = proved(OPEN)
        self.assertEqual(full_spec(b, 'EURUSD', OPEN + 4), ['field_recorded'] * 7)
        for field in FIELDS:
            self.assertEqual(b.field_state('EURUSD', field, OPEN + 11), 'observed')
        self.assertEqual(b.counts['fields_observed'], 7)

    def test_an_advertised_value_is_recorded_and_refused(self):
        b = proved(OPEN)
        self.assertEqual(b.observe(S.SpecField(OPEN + 4, OPEN + 4, 'EURUSD', 'digits', 'present',
                                               'advertised', 5)), 'field_advertised_only')
        self.assertEqual(b.field_state('EURUSD', 'digits', OPEN + 4), 'advertised')
        self.assertIn('field_advertised_only', [r['code'] for r in b.blocking('EURUSD', OPEN + 4)])
        self.assertEqual(b.observe(S.SpecField(OPEN + 5, OPEN + 5, 'EURUSD', 'digits', 'present',
                                               'observed', 5)), 'field_recorded')
        self.assertEqual(b.field_state('EURUSD', 'digits', OPEN + 5), 'observed')

    def test_absent_and_unavailable_are_two_different_answers(self):
        b = proved(OPEN)
        self.assertEqual(b.observe(S.SpecField(OPEN + 4, OPEN + 4, 'XAUUSD', 'contract_size',
                                               'absent', 'observed', None)), 'field_absent')
        self.assertEqual(b.field_state('XAUUSD', 'contract_size', OPEN + 4), 'absent')
        self.assertEqual(b.observe(S.SpecField(OPEN + 5, OPEN + 5, 'XAUUSD', 'volume_step_e6',
                                               'unavailable', 'observed', None)),
                         'field_unavailable')
        self.assertEqual(b.field_state('XAUUSD', 'volume_step_e6', OPEN + 5), 'unavailable')
        codes = [r['code'] for r in b.blocking('XAUUSD', OPEN + 5)]
        self.assertIn('field_missing', codes)
        self.assertIn('field_unavailable', codes)
        self.assertNotIn('field_unavailable',
                         [r['code'] for r in b.blocking('XAUUSD', OPEN + 5)
                          if r['subject'] == 'contract_size'])

    def test_a_never_read_field_is_missing_rather_than_defaulted(self):
        b = proved(OPEN)
        for field in FIELDS:
            self.assertEqual(b.field_state('GBPUSD', field, OPEN + 4), 'unread')
        codes = [r for r in b.blocking('GBPUSD', OPEN + 4) if r['code'] == 'field_missing']
        self.assertEqual([r['subject'] for r in codes], list(FIELDS))

    def test_the_specification_window_is_inclusive_at_one_server_day(self):
        for age, outcome in ((0, 'field_recorded'), (S.SPEC_MAX_AGE_S, 'field_recorded'),
                             (S.SPEC_MAX_AGE_S + 1, 'field_stale')):
            with self.subTest(age=age):
                b = proved(OPEN)
                at = OPEN + 4
                self.assertEqual(b.observe(S.SpecField(at, at - age, 'EURUSD', 'digits', 'present',
                                                       'observed', 5)), outcome)
                self.assertEqual(b.field_state('EURUSD', 'digits', at),
                                 'observed' if age <= S.SPEC_MAX_AGE_S else 'unread')

    def test_a_reading_that_was_fresh_when_it_arrived_can_age_out_before_it_is_used(self):
        b = proved(OPEN)
        at = OPEN + 4
        age = S.SPEC_MAX_AGE_S - 5
        self.assertEqual(b.observe(S.SpecField(at, at - age, 'EURUSD', 'digits', 'present',
                                               'observed', 5)), 'field_recorded')
        self.assertEqual(b.field_state('EURUSD', 'digits', at), 'observed')
        later = at + 10
        self.assertEqual(b.field_state('EURUSD', 'digits', later), 'stale')
        self.assertIn('field_stale', [r['code'] for r in b.blocking('EURUSD', later)])

    def test_a_reading_from_the_future_is_refused(self):
        b = proved(OPEN)
        self.assertEqual(b.observe(S.SpecField(OPEN + 4, OPEN + 5, 'EURUSD', 'digits', 'present',
                                               'observed', 5)), 'field_from_the_future')
        self.assertEqual(b.field_state('EURUSD', 'digits', OPEN + 4), 'unread')

    def test_a_malformed_field_reading_is_refused(self):
        b = proved(OPEN)
        cases = (
            dict(field='spread', availability='present', source='observed', value=12),
            dict(field='digits', availability='maybe', source='observed', value=5),
            dict(field='digits', availability='present', source='published', value=5),
            dict(field='digits', availability='present', source='observed', value=-1),
            dict(field='digits', availability='present', source='observed', value=10 ** 12),
            dict(field='digits', availability='present', source='observed', value=5.0),
            dict(field='digits', availability='present', source='observed', value=True),
            dict(field='digits', availability='present', source='observed', value='5'),
            dict(field='digits', availability='absent', source='observed', value=5),
            dict(field='digits', availability='present', source='observed', value=None),
            dict(field=7, availability='present', source='observed', value=5),
        )
        for changes in cases:
            with self.subTest(**changes):
                self.assertEqual(b.observe(S.SpecField(OPEN + 4, OPEN + 4, 'EURUSD', **changes)),
                                 'field_invalid')
        self.assertEqual(b.field_state('EURUSD', 'digits', OPEN + 4), 'unread')

    def test_a_trade_mode_comes_from_its_own_vocabulary(self):
        b = proved(OPEN)
        for mode in S.TRADE_MODES:
            with self.subTest(mode=mode):
                self.assertEqual(b.observe(S.SpecField(OPEN + 4, OPEN + 4, 'EURUSD',
                                                       S.MODE_FIELD, 'present', 'observed',
                                                       mode)), 'field_recorded')
        self.assertEqual(b.observe(S.SpecField(OPEN + 5, OPEN + 5, 'EURUSD', S.MODE_FIELD,
                                               'present', 'observed', 'full_only')),
                         'field_invalid')

    def test_every_trade_mode_other_than_full_blocks_scope(self):
        for mode in S.TRADE_MODES:
            with self.subTest(mode=mode):
                b = proved(OPEN)
                full_spec(b, 'BTCUSD', OPEN + 4, trade_mode=mode)
                both_sessions(b, 'BTCUSD', 'friday', OPEN + 11)
                b.observe(S.Session(OPEN + 13, OPEN + 13, 'BTCUSD', 'friday', 'trade', 'observed',
                                    0, S.MINUTES_OF_DAY))
                reasons = [r for r in b.blocking('BTCUSD', OPEN + 14)]
                blocked = [r for r in reasons if r['code'] == 'trade_mode_blocks']
                if mode == 'full':
                    self.assertEqual(reasons, [])
                else:
                    self.assertEqual(blocked, [dict(code='trade_mode_blocks', subject=mode)])

    def test_a_newer_reading_supersedes_an_older_one(self):
        b = proved(OPEN)
        b.observe(S.SpecField(OPEN + 4, OPEN + 4, 'EURUSD', 'digits', 'present', 'observed', 4))
        b.observe(S.SpecField(OPEN + 5, OPEN + 5, 'EURUSD', 'digits', 'present', 'observed', 5))
        self.assertEqual(b.fields['EURUSD']['digits']['value'], 5)
        self.assertEqual(len(b.fields['EURUSD']), 1)


class TestTheSessions(unittest.TestCase):
    def test_a_quote_session_is_never_a_trade_session(self):
        b = proved(OPEN)
        full_spec(b, 'AUDUSD', OPEN + 4)
        self.assertEqual(b.observe(S.Session(OPEN + 11, OPEN + 11, 'AUDUSD', 'friday', 'quote',
                                             'observed', 0, 1_320)), 'session_recorded')
        self.assertEqual(b.session_state('AUDUSD', OPEN + 11), 'unknown')
        reasons = [r for r in b.blocking('AUDUSD', OPEN + 11)]
        self.assertIn(dict(code='session_unobserved', subject='friday:trade'), reasons)
        self.assertNotIn(dict(code='session_unobserved', subject='friday:quote'), reasons)

    def test_a_session_belongs_to_one_symbol_and_one_weekday(self):
        b = proved(OPEN)
        b.observe(S.Session(OPEN + 4, OPEN + 4, 'EURUSD', 'friday', 'trade', 'observed', 0, 1_320))
        self.assertEqual(b.sessions['EURUSD'].keys(), {('friday', 'trade')})
        for symbol in INSTRUMENTS:
            if symbol != 'EURUSD':
                self.assertEqual(b.sessions[symbol], {})
        self.assertEqual(b.session_state('GBPUSD', OPEN + 4), 'unknown')

    def test_an_observed_closure_is_evidence_and_a_closed_market_is_not_in_scope(self):
        b = proved(OPEN)
        full_spec(b, 'EURUSD', OPEN + 4)
        both_sessions(b, 'EURUSD', 'friday', OPEN + 11, C.CLOSED)
        self.assertEqual(b.session_state('EURUSD', OPEN + 13), 'closed')
        reasons = b.blocking('EURUSD', OPEN + 13)
        self.assertEqual(reasons, [dict(code='session_closed', subject='friday')])

    def test_an_open_window_is_judged_by_the_minute_of_the_proved_server_day(self):
        b = proved(OPEN)
        full_spec(b, 'BTCUSD', OPEN + 4)
        both_sessions(b, 'BTCUSD', 'friday', OPEN + 11, (0, 1_426))
        self.assertEqual(b.minute_of_day(OPEN + 13), 1_425)
        self.assertEqual(b.session_state('BTCUSD', OPEN + 13), 'open')
        self.assertEqual(b.observe(S.ScopeQuery(OPEN + 13, 'BTCUSD')), 'symbol_in_scope')
        later = OPEN + 200
        self.assertEqual(b.minute_of_day(later), 1_428)
        self.assertEqual(b.session_state('BTCUSD', later), 'closed')

    def test_an_overnight_window_wraps_past_server_midnight(self):
        b = proved(OPEN)
        b.observe(S.Session(OPEN + 4, OPEN + 4, 'BTCUSD', 'friday', 'trade', 'observed', 1_380,
                            60))
        self.assertEqual(b.minute_of_day(OPEN + 4), 1_425)
        self.assertEqual(b.session_state('BTCUSD', OPEN + 4), 'open')
        b2 = proved(OPEN)
        b2.observe(S.Session(OPEN + 4, OPEN + 4, 'BTCUSD', 'friday', 'trade', 'observed', 60,
                             1_380))
        self.assertEqual(b2.session_state('BTCUSD', OPEN + 4), 'closed')

    def test_an_advertised_window_proves_nothing(self):
        b = proved(OPEN)
        self.assertEqual(b.observe(S.Session(OPEN + 4, OPEN + 4, 'ETHUSD', 'friday', 'trade',
                                             'advertised', 0, S.MINUTES_OF_DAY)),
                         'session_advertised_only')
        self.assertEqual(b.session_state('ETHUSD', OPEN + 4), 'unknown')
        self.assertIn(dict(code='session_advertised_only', subject='friday:trade'),
                      b.blocking('ETHUSD', OPEN + 4))

    def test_a_session_reading_can_age_out(self):
        b = proved(OPEN)
        at = OPEN + 4
        b.observe(S.Session(at, at - (S.SPEC_MAX_AGE_S - 5), 'USDJPY', 'friday', 'trade',
                            'observed', 0, S.MINUTES_OF_DAY))
        self.assertEqual(b.session_state('USDJPY', at), 'open')
        later = at + 10
        self.assertEqual(b.session_state('USDJPY', later), 'unknown')
        self.assertIn(dict(code='session_stale', subject='friday:trade'),
                      b.blocking('USDJPY', later))

    def test_a_malformed_session_is_refused(self):
        b = proved(OPEN)
        cases = (
            dict(day='funday', kind='trade', source='observed', open_minute=0, close_minute=0),
            dict(day='friday', kind='opening', source='observed', open_minute=0, close_minute=0),
            dict(day='friday', kind='trade', source='published', open_minute=0, close_minute=0),
            dict(day='friday', kind='trade', source='observed', open_minute=-1, close_minute=0),
            dict(day='friday', kind='trade', source='observed', open_minute=0,
                 close_minute=S.MINUTES_OF_DAY + 1),
            dict(day='friday', kind='trade', source='observed', open_minute=0.5, close_minute=0),
        )
        for changes in cases:
            with self.subTest(**changes):
                self.assertEqual(b.observe(S.Session(OPEN + 4, OPEN + 4, 'EURUSD', **changes)),
                                 'session_invalid')
        self.assertEqual(b.sessions['EURUSD'], {})

    def test_a_session_reading_from_the_future_is_refused(self):
        b = proved(OPEN)
        self.assertEqual(b.observe(S.Session(OPEN + 4, OPEN + 5, 'EURUSD', 'friday', 'trade',
                                             'observed', 0, 1_320)), 'session_from_the_future')


class TestMaintenance(unittest.TestCase):
    def test_a_maintenance_notice_is_recorded_against_its_own_weekday(self):
        b = proved(OPEN)
        self.assertEqual(b.observe(S.Maintenance(OPEN + 4, OPEN + 4, 'NZDUSD', 'friday')),
                         'maintenance_recorded')
        self.assertEqual(b.maintenance['NZDUSD'], {'friday'})
        self.assertEqual(b.session_state('NZDUSD', OPEN + 4), 'maintenance')
        self.assertIn(dict(code='maintenance_window', subject='friday'),
                      b.blocking('NZDUSD', OPEN + 4))

    def test_maintenance_on_another_weekday_does_not_block_today(self):
        b = proved(OPEN)
        full_spec(b, 'NZDUSD', OPEN + 4)
        b.observe(S.Maintenance(OPEN + 11, OPEN + 11, 'NZDUSD', 'saturday'))
        both_sessions(b, 'NZDUSD', 'friday', OPEN + 12)
        b.observe(S.Session(OPEN + 14, OPEN + 14, 'NZDUSD', 'friday', 'trade', 'observed', 0,
                            S.MINUTES_OF_DAY))
        self.assertEqual(b.session_state('NZDUSD', OPEN + 14), 'open')
        self.assertEqual(b.blocking('NZDUSD', OPEN + 14), [])

    def test_maintenance_outranks_an_open_session(self):
        b = proved(OPEN)
        full_spec(b, 'BTCUSD', OPEN + 4)
        both_sessions(b, 'BTCUSD', 'friday', OPEN + 11)
        b.observe(S.Session(OPEN + 13, OPEN + 13, 'BTCUSD', 'friday', 'trade', 'observed', 0,
                            S.MINUTES_OF_DAY))
        self.assertEqual(b.session_state('BTCUSD', OPEN + 13), 'open')
        b.observe(S.Maintenance(OPEN + 14, OPEN + 14, 'BTCUSD', 'friday'))
        self.assertEqual(b.session_state('BTCUSD', OPEN + 14), 'maintenance')
        self.assertEqual(b.observe(S.ScopeQuery(OPEN + 15, 'BTCUSD')), 'symbol_out_of_scope')

    def test_a_stale_or_future_or_malformed_notice_is_refused(self):
        b = proved(OPEN)
        self.assertEqual(b.observe(S.Maintenance(OPEN + 4, OPEN + 4 - (S.SPEC_MAX_AGE_S + 1),
                                                 'GBPUSD', 'friday')), 'maintenance_stale')
        self.assertEqual(b.observe(S.Maintenance(OPEN + 5, OPEN + 6, 'GBPUSD', 'friday')),
                         'maintenance_from_the_future')
        self.assertEqual(b.observe(S.Maintenance(OPEN + 6, OPEN + 6, 'GBPUSD', 'someday')),
                         'maintenance_invalid')
        self.assertEqual(b.maintenance['GBPUSD'], set())


class TestTheBrokerMidnight(unittest.TestCase):
    def test_only_a_broker_server_midnight_advances_the_day(self):
        b = proved(OPEN)
        self.assertEqual(b.day, 'friday')
        self.assertEqual(b.observe(S.Midnight(MIDNIGHT, MIDNIGHT, 'saturday', 'broker_server')),
                         'midnight_proved')
        self.assertEqual(b.day, 'saturday')
        self.assertEqual(b.counts['midnights_proved'], 1)

    def test_a_swap_rollover_is_not_a_midnight(self):
        b = proved(OPEN)
        self.assertEqual(b.observe(S.Midnight(MIDNIGHT, MIDNIGHT, 'saturday', 'swap_rollover')),
                         'swap_rollover_is_not_a_midnight')
        self.assertEqual(b.day, 'friday')

    def test_a_maintenance_reopening_is_not_a_daily_reset(self):
        b = proved(OPEN)
        self.assertEqual(b.observe(S.Midnight(MIDNIGHT, MIDNIGHT, 'saturday',
                                              'maintenance_reopen')),
                         'reopening_is_not_a_daily_reset')
        self.assertEqual(b.day, 'friday')

    def test_an_advertised_midnight_is_not_an_observed_one(self):
        b = proved(OPEN)
        self.assertEqual(b.observe(S.Midnight(MIDNIGHT, MIDNIGHT, 'saturday', 'advertised')),
                         'advertised_midnight_is_not_observed')
        self.assertEqual(b.day, 'friday')
        self.assertEqual(b.counts['midnights_refused'], 1)

    def test_a_midnight_claimed_before_the_offset_was_proved_is_refused(self):
        b = book()
        self.assertEqual(b.observe(S.Midnight(MIDNIGHT, MIDNIGHT, 'saturday', 'broker_server')),
                         'midnight_before_offset_proved')
        self.assertIsNone(b.day)

    def test_a_midnight_must_name_the_next_weekday(self):
        b = proved(OPEN)
        for day in ('friday', 'sunday', 'monday'):
            with self.subTest(day=day):
                self.assertEqual(b.observe(S.Midnight(MIDNIGHT, MIDNIGHT, day, 'broker_server')),
                                 'midnight_day_out_of_order')
        self.assertEqual(b.day, 'friday')

    def test_the_midnight_window_is_inclusive_at_sixty_seconds_into_the_day(self):
        b = proved(OPEN)
        self.assertEqual(b.observe(S.Midnight(MIDNIGHT + 60, MIDNIGHT + 60, 'saturday',
                                              'broker_server')), 'midnight_proved')
        b2 = proved(OPEN)
        self.assertEqual(b2.observe(S.Midnight(MIDNIGHT + 61, MIDNIGHT + 61, 'saturday',
                                               'broker_server')), 'midnight_outside_the_window')
        self.assertEqual(b2.day, 'friday')

    def test_a_midnight_observation_has_its_own_prompt_window(self):
        for age, outcome in ((0, 'midnight_proved'), (S.MIDNIGHT_MAX_AGE_S, 'midnight_proved'),
                             (S.MIDNIGHT_MAX_AGE_S + 1, 'midnight_stale')):
            with self.subTest(age=age):
                b = proved(OPEN)
                self.assertEqual(b.observe(S.Midnight(MIDNIGHT, MIDNIGHT - age, 'saturday',
                                                      'broker_server')), outcome)
                self.assertEqual(b.day, 'saturday' if age <= S.MIDNIGHT_MAX_AGE_S else 'friday')

    def test_a_midnight_from_the_future_or_an_unknown_source_is_refused(self):
        b = proved(OPEN)
        self.assertEqual(b.observe(S.Midnight(MIDNIGHT, MIDNIGHT + 1, 'saturday',
                                              'broker_server')), 'midnight_from_the_future')
        self.assertEqual(b.observe(S.Midnight(MIDNIGHT, MIDNIGHT, 'saturday', 'exchange_clock')),
                         'midnight_invalid')
        self.assertEqual(b.observe(S.Midnight(MIDNIGHT, MIDNIGHT, 'someday', 'broker_server')),
                         'midnight_invalid')
        self.assertEqual(b.day, 'friday')

    def test_a_proved_midnight_makes_the_calendar_stale_until_it_is_re_read(self):
        b = proved(OPEN)
        self.assertEqual(b.calendar['day'], 'friday')
        b.observe(S.Midnight(MIDNIGHT, MIDNIGHT, 'saturday', 'broker_server'))
        self.assertEqual(b.day, 'saturday')
        self.assertIn(dict(code='calendar_unread', subject='friday'),
                      b.blocking('BTCUSD', MIDNIGHT + 1))
        self.assertEqual(b.observe(S.CalendarRead(MIDNIGHT + 1, MIDNIGHT + 1, 'friday')),
                         'calendar_disputes_offset')
        self.assertEqual(b.observe(S.CalendarRead(MIDNIGHT + 2, MIDNIGHT + 2, 'saturday')),
                         'calendar_read')
        self.assertNotIn('calendar_unread', [r['code'] for r in b.blocking('BTCUSD',
                                                                          MIDNIGHT + 2)])


class TestSwapRollover(unittest.TestCase):
    def test_a_swap_charge_is_recorded_and_never_advances_the_day(self):
        b = proved(OPEN)
        self.assertEqual(b.observe(S.SwapRollover(OPEN + 4, 'EURUSD', 'friday', -3, 1)),
                         'swap_recorded')
        self.assertEqual(b.day, 'friday')
        self.assertEqual(b.swaps, [dict(at_s=OPEN + 4, symbol='EURUSD', day='friday',
                                        long_cents=-3, short_cents=1)])

    def test_a_malformed_swap_charge_is_refused(self):
        b = proved(OPEN)
        cases = (
            dict(day='funday', long_cents=0, short_cents=0),
            dict(day='friday', long_cents=0.5, short_cents=0),
            dict(day='friday', long_cents=10 ** 9, short_cents=0),
            dict(day='friday', long_cents=True, short_cents=0),
            dict(day='friday', long_cents=0, short_cents='free'),
        )
        for changes in cases:
            with self.subTest(**changes):
                self.assertEqual(b.observe(S.SwapRollover(OPEN + 4, 'EURUSD', **changes)),
                                 'swap_invalid')
        self.assertEqual(b.swaps, [])

    def test_a_swap_on_an_unknown_instrument_is_refused(self):
        b = proved(OPEN)
        self.assertEqual(b.observe(S.SwapRollover(OPEN + 4, 'XAUUSDm', 'friday', 0, 0)),
                         'symbol_unknown')


class TestTheScopeQuery(unittest.TestCase):
    def test_an_instrument_with_everything_proved_and_an_open_market_is_in_scope(self):
        b = proved(OPEN)
        full_spec(b, 'BTCUSD', OPEN + 4)
        both_sessions(b, 'BTCUSD', 'friday', OPEN + 11)
        b.observe(S.Session(OPEN + 13, OPEN + 13, 'BTCUSD', 'friday', 'trade', 'observed', 0,
                            S.MINUTES_OF_DAY))
        self.assertEqual(b.blocking('BTCUSD', OPEN + 14), [])
        self.assertEqual(b.observe(S.ScopeQuery(OPEN + 14, 'BTCUSD')), 'symbol_in_scope')
        self.assertEqual(b.counts['in_scope'], 1)

    def test_a_query_is_the_only_thing_that_can_answer_the_scope_question(self):
        b = proved(OPEN)
        full_spec(b, 'BTCUSD', OPEN + 4)
        both_sessions(b, 'BTCUSD', 'friday', OPEN + 11)
        b.observe(S.Session(OPEN + 13, OPEN + 13, 'BTCUSD', 'friday', 'trade', 'observed', 0,
                            S.MINUTES_OF_DAY))
        self.assertEqual(b.counts['queries'], 0)
        self.assertEqual(b.blocking('BTCUSD', OPEN + 14), [])
        self.assertEqual(b.counts['in_scope'], 0)

    def test_in_scope_plus_out_of_scope_always_equals_queries(self):
        b = proved(OPEN)
        for index, symbol in enumerate(INSTRUMENTS):
            b.observe(S.ScopeQuery(OPEN + 4 + index, symbol))
            self.assertEqual(b.counts['in_scope'] + b.counts['out_of_scope'],
                             b.counts['queries'])
        b.observe(S.ScopeQuery(OPEN + 20, 'NOPE'))
        self.assertEqual(b.counts['in_scope'] + b.counts['out_of_scope'], b.counts['queries'])

    def test_a_query_never_changes_any_evidence(self):
        b = proved(OPEN)
        full_spec(b, 'BTCUSD', OPEN + 4)
        before = json.dumps(b.review(), sort_keys=True, default=str)
        for index, symbol in enumerate(INSTRUMENTS):
            b.observe(S.ScopeQuery(OPEN + 11 + index, symbol))
        after = b.review()
        after.pop('at_s')
        expected = json.loads(before)
        expected.pop('at_s')
        for key in ('entity', 'account', 'offset', 'calendar', 'day', 'derived_day',
                    'minute_of_day', 'swaps'):
            self.assertEqual(after[key], expected[key], key)
        for row, old in zip(after['instruments'], expected['instruments']):
            self.assertEqual(row['fields'], old['fields'])
            self.assertEqual(row['sessions'], old['sessions'])
            self.assertEqual(row['maintenance'], old['maintenance'])

    def test_the_blocking_reasons_come_in_one_fixed_order(self):
        b = book()
        codes = [r['code'] for r in b.blocking('BTCUSD', OPEN)]
        self.assertEqual(codes, ['entity_unconfirmed', 'hedging_mode_unproved',
                                 'opposite_position_unproved', 'server_offset_unproved',
                                 'calendar_unread', 'session_unobserved', 'session_unobserved'])
        self.assertEqual(len(set(codes)), 6)

    def test_an_unproved_offset_short_circuits_the_per_symbol_evidence(self):
        b = book()
        b.observe(S.Entity(OPEN, C.ENTITY, 'verified'))
        b.observe(S.AccountMode(OPEN + 1, 'hedging', 'granted'))
        full_spec(b, 'BTCUSD', OPEN + 2)
        codes = [r['code'] for r in b.blocking('BTCUSD', OPEN + 9)]
        self.assertNotIn('field_missing', codes)
        self.assertIn('server_offset_unproved', codes)

    def test_every_reason_code_is_reachable(self):
        b = book()
        seen = set()
        for row in ROWS[1:]:
            b.observe(Event(row['data']['at_s'], C.row_event(row['name'], row['data'])))
            for symbol in INSTRUMENTS:
                seen.update(r['code'] for r in b.blocking(symbol, row['data']['at_s']))
        self.assertEqual(seen, set(S.REASONS))
        self.assertEqual(len(S.REASONS), 17)

    def test_a_disputed_offset_blocks_every_instrument_at_once(self):
        b = proved(OPEN)
        full_spec(b, 'BTCUSD', OPEN + 4)
        both_sessions(b, 'BTCUSD', 'friday', OPEN + 11)
        b.observe(S.Session(OPEN + 13, OPEN + 13, 'BTCUSD', 'friday', 'trade', 'observed', 0,
                            S.MINUTES_OF_DAY))
        self.assertEqual(b.observe(S.ScopeQuery(OPEN + 14, 'BTCUSD')), 'symbol_in_scope')
        b.observe(S.ServerOffset(OPEN + 20, OPEN + 20, OPEN + 20, OPEN + 20 + OFFSET, 0))
        for symbol in INSTRUMENTS:
            with self.subTest(symbol=symbol):
                self.assertIn('server_offset_disputed',
                              [r['code'] for r in b.blocking(symbol, OPEN + 21)])
        self.assertEqual(b.observe(S.ScopeQuery(OPEN + 21, 'BTCUSD')), 'symbol_out_of_scope')


class TestTheRefusalLedger(unittest.TestCase):
    def test_a_refused_reading_records_no_evidence(self):
        b = proved(OPEN)
        full_spec(b, 'EURUSD', OPEN + 4)
        before = len(b.evidence)
        refusals = (
            S.SpecField(OPEN + 20, OPEN + 21, 'EURUSD', 'digits', 'present', 'observed', 5),
            S.SpecField(OPEN + 21, OPEN + 21 - (S.SPEC_MAX_AGE_S + 1), 'EURUSD', 'digits',
                        'present', 'observed', 5),
            S.SpecField(OPEN + 22, OPEN + 22, 'EURUSD', 'spread', 'present', 'observed', 1),
            S.Session(OPEN + 23, OPEN + 24, 'EURUSD', 'friday', 'trade', 'observed', 0, 1),
            S.CalendarRead(OPEN + 24, OPEN + 25, 'friday'),
            S.Midnight(OPEN + 25, OPEN + 25, 'saturday', 'swap_rollover'),
            S.Midnight(OPEN + 26, OPEN + 26, 'sunday', 'broker_server'),
            S.SwapRollover(OPEN + 27, 'EURUSD', 'funday', 0, 0),
            S.Entity(OPEN + 28, '  ', 'verified'),
            S.AccountMode(OPEN + 29, 'retail_hedging', 'granted'),
            S.ScopeQuery(OPEN + 30, 'NOPE'),
        )
        for fact in refusals:
            with self.subTest(fact=type(fact).__name__):
                self.assertIn(b.observe(fact), J.UNCHANGED)
        self.assertEqual(len(b.evidence), before)

    def test_a_recorded_but_refused_reading_still_moves_the_book_to_what_was_read(self):
        b = book()
        self.assertEqual(b.observe(S.Entity(OPEN, C.ENTITY, 'unverified')), 'entity_unverified')
        self.assertEqual(b.entity['terms'], 'unverified')
        self.assertEqual(b.observe(S.AccountMode(OPEN + 1, 'netting', 'granted')),
                         'netting_refuses_scope')
        self.assertEqual(b.account['mode'], 'netting')
        prove_offset(b, OPEN + 2)
        self.assertEqual(b.observe(S.SpecField(OPEN + 3, OPEN + 3, 'EURUSD', 'digits', 'present',
                                               'advertised', 5)), 'field_advertised_only')
        self.assertEqual(b.fields['EURUSD']['digits']['source'], 'advertised')
        self.assertEqual(b.observe(S.SpecField(OPEN + 4, OPEN + 4, 'XAUUSD', 'contract_size',
                                               'absent', 'observed', None)), 'field_absent')
        self.assertEqual(b.fields['XAUUSD']['contract_size']['availability'], 'absent')

    def test_every_refusal_names_its_kind_and_its_subject(self):
        view = PAYLOAD['view']
        self.assertEqual(len(view['refusals']), 43)
        kinds = {'entity', 'account', 'offset', 'calendar', 'field', 'session', 'maintenance',
                 'midnight', 'swap', 'scope'}
        for refusal in view['refusals']:
            with self.subTest(refusal=refusal):
                self.assertEqual(set(refusal), {'at_s', 'kind', 'reason', 'symbol', 'subject'})
                self.assertIn(refusal['kind'], kinds)
                self.assertTrue(refusal['reason'])
                self.assertTrue(refusal['subject'])
                if refusal['symbol'] is not None and refusal['reason'] != 'symbol_unknown':
                    self.assertIn(refusal['symbol'], INSTRUMENTS)
                if refusal['reason'] == 'symbol_unknown' and refusal['symbol'] is not None:
                    self.assertNotIn(refusal['symbol'], INSTRUMENTS)

    def test_the_evidence_ledger_only_holds_readings_that_were_adopted(self):
        view = PAYLOAD['view']
        kinds = {entry['kind'] for entry in view['evidence']}
        self.assertEqual(kinds, {'entity', 'account', 'offset', 'calendar', 'field_observed',
                                 'field_advertised', 'field_absent', 'field_unavailable',
                                 'session_observed', 'session_advertised', 'maintenance',
                                 'midnight', 'swap', 'in_scope', 'out_of_scope'})
        for entry in view['evidence']:
            with self.subTest(kind=entry['kind']):
                self.assertIn('at_s', entry)
                self.assertGreater(entry['at_s'], 0)


class TestTheSuppliedWeek(unittest.TestCase):
    def setUp(self):
        self.frames = C.frames()

    def test_every_observation_gives_the_outcome_the_builder_recorded(self):
        b = book()
        for row, frame in zip(ROWS[1:], self.frames):
            with self.subTest(index=frame['index']):
                self.assertEqual(b.observe(Event(row['data']['at_s'],
                                                 C.row_event(row['name'], row['data']))),
                                 frame['outcome'])

    def test_the_outcome_vocabulary_is_fully_walked_and_declared(self):
        seen = {frame['outcome'] for frame in self.frames}
        self.assertEqual(seen, set(C.OUTCOMES))
        self.assertEqual(len(C.OUTCOMES), 52)
        for code, words in C.OUTCOMES.items():
            with self.subTest(code=code):
                self.assertEqual(len(words), 2)
                self.assertTrue(words[0] and words[1])
                self.assertNotIn('_', words[0])

    def test_the_week_ends_on_a_proved_saturday_with_only_the_two_crypto_instruments_in_scope(self):
        view = PAYLOAD['view']
        self.assertEqual(view['day'], 'saturday')
        self.assertEqual(view['derived_day'], 'saturday')
        self.assertEqual(view['minute_of_day'], 0)
        self.assertEqual(view['status'], S.STATUS_READY)
        rows = {row['symbol']: row for row in view['instruments']}
        self.assertEqual([s for s in INSTRUMENTS if rows[s]['in_scope']], ['BTCUSD', 'ETHUSD'])
        # Proved but closed is a different answer from never proved, and the week keeps them apart.
        for symbol in ('EURUSD', 'XAUUSD'):
            self.assertEqual(rows[symbol]['session_state'], 'closed')
            self.assertEqual([r['code'] for r in rows[symbol]['blocking']], ['session_closed'])
            self.assertEqual(list(rows[symbol]['fields'].values()), ['observed'] * 7)
        for symbol in ('AUDUSD', 'GBPUSD', 'NZDUSD', 'USDCAD', 'USDCHF', 'USDJPY'):
            self.assertIn('field_missing', [r['code'] for r in rows[symbol]['blocking']])
        self.assertEqual(rows['AUDUSD']['session_state'], 'unknown')
        self.assertIn('session_stale', [r['code'] for r in rows['USDJPY']['blocking']])
        self.assertIn('field_stale', [r['code'] for r in rows['USDCAD']['blocking']])

    def test_the_counters_reconcile(self):
        counts = PAYLOAD['view']['counts']
        self.assertEqual(counts['in_scope'] + counts['out_of_scope'], counts['queries'])
        self.assertEqual(counts['queries'], 20)
        self.assertEqual(counts['in_scope'], 2)
        self.assertEqual(counts['out_of_scope'], 18)
        self.assertEqual(counts['offsets'], 8)
        self.assertEqual(counts['offsets_proved'], 3)
        self.assertEqual(counts['offsets_disputed'], 2)
        self.assertEqual(counts['offsets_stale'], 1)
        self.assertEqual(counts['calendars'], 10)
        self.assertEqual(counts['calendars_read'], 3)
        self.assertEqual(counts['calendars_disputed'], 2)
        self.assertEqual(counts['midnights'], 10)
        self.assertEqual(counts['midnights_proved'], 1)
        self.assertEqual(counts['midnights_refused'], 7)
        self.assertEqual(counts['midnights_stale'], 1)
        self.assertEqual(counts['swaps'], 3)
        self.assertEqual(counts['swaps_recorded'], 2)
        self.assertEqual(counts['fields'], 45)
        self.assertEqual(counts['fields_observed'], 35)
        self.assertEqual(counts['fields_advertised'], 1)
        self.assertEqual(counts['fields_absent'], 1)
        self.assertEqual(counts['fields_unavailable'], 1)
        self.assertEqual(counts['fields_stale'], 1)
        self.assertEqual(counts['sessions'], 26)
        self.assertEqual(counts['sessions_observed'], 22)
        self.assertEqual(counts['sessions_advertised'], 1)
        self.assertEqual(counts['sessions_stale'], 1)
        self.assertEqual(counts['maintenance_windows'], 1)
        self.assertEqual(counts['maintenances_stale'], 1)
        self.assertEqual(counts['entities'], 5)
        self.assertEqual(counts['entities_confirmed'], 1)
        self.assertEqual(counts['account_modes'], 6)
        self.assertEqual(counts['hedging_confirmed'], 1)
        self.assertEqual(counts['netting_readings'], 1)
        self.assertEqual(counts['unknown_symbols'], 3)
        self.assertEqual(counts['evidence_from_the_future'], 6)
        self.assertEqual(counts['evidence_stale'], 6)
        self.assertEqual(counts['evidence_invalid'], 11)
        # Every field reading is accounted for: adopted in one of four states, refused as too old,
        # refused as dated after its arrival, refused as malformed, or refused on its name.
        self.assertEqual(counts['fields'],
                         counts['fields_observed'] + counts['fields_advertised']
                         + counts['fields_absent'] + counts['fields_unavailable']
                         + counts['fields_stale'] + 1 + 3 + 2)
        self.assertEqual(counts['sessions'],
                         counts['sessions_observed'] + counts['sessions_advertised']
                         + counts['sessions_stale'] + 1 + 1)
        # Two of the three refused names arrived on a field row and one on a scope query, so a
        # refused name is never counted as a judged instrument.
        self.assertEqual(counts['unknown_symbols'], 3)

    def test_every_frame_carries_the_whole_review_it_was_rendered_from(self):
        for frame in self.frames:
            with self.subTest(index=frame['index']):
                self.assertEqual(len(frame['inventory']), 10)
                for line in frame['inventory']:
                    self.assertEqual(len(line), len(C.INVENTORY_COLUMNS))
                    self.assertIn(line[0], INSTRUMENTS)
                    self.assertIn(line[5], S.SESSION_STATES)
                    self.assertIn(line[6], (0, 1))
                self.assertEqual(len(frame['clock']), len(C.CLOCK_COLUMNS))
                self.assertEqual(len(frame['counts']), len(C.COUNTER_ORDER))
                self.assertIn(frame['outcome'], C.OUTCOMES)
                self.assertTrue(frame['summary'])
                self.assertEqual(frame['status'], S.STATUS_READY)
                self.assertIn(frame['name'], ('entity', 'account', 'offset', 'calendar', 'field',
                                              'session', 'maintenance', 'midnight', 'swap',
                                              'query'))

    def test_the_compact_rows_are_the_review_the_reducer_actually_gave(self):
        b = book()
        for row, frame in zip(ROWS[1:], self.frames):
            with self.subTest(index=frame['index']):
                at = row['data']['at_s']
                b.observe(Event(at, C.row_event(row['name'], row['data'])))
                view = b.review()
                offset, entity, account = view['offset'], view['entity'], view['account']
                self.assertEqual([offset['state'], offset['seconds'], offset['advertised_s'],
                                  offset['local_s'], offset['server_s'], view['day'],
                                  view['derived_day'], view['minute_of_day'],
                                  view['calendar']['day'], entity['name'], entity['terms'],
                                  account['mode'], account['opposite_position']], frame['clock'])
                self.assertEqual([view['counts'][key] for key in C.COUNTER_ORDER],
                                 frame['counts'])
                expected = []
                for row in view['instruments']:
                    def cell(kind, row=row):
                        entry = row['sessions'].get(f"{view['day']}:{kind}") \
                            if view['day'] else None
                        if entry is None:
                            return 'never read'
                        if entry['source'] != 'observed':
                            return 'advertised only'
                        if entry['state'] == 'stale':
                            return 'stale'
                        return C.window(entry['open_minute'], entry['close_minute'])
                    expected.append([row['symbol'], row['family'],
                                     sum(1 for value in row['fields'].values()
                                         if value == 'observed'),
                                     cell('quote'), cell('trade'), row['session_state'],
                                     1 if row['in_scope'] else 0, len(row['blocking'])])
                self.assertEqual(expected, frame['inventory'])
                # The two ledgers are append-only, so a frame only has to say how far it got.
                self.assertEqual(view['evidence'][:frame['evidence_n']],
                                 PAYLOAD['evidence'][:frame['evidence_n']])
                self.assertEqual(view['refusals'][:frame['refusals_n']],
                                 PAYLOAD['refusals'][:frame['refusals_n']])
                self.assertEqual(len(view['swaps']), frame['swaps'])
        self.assertEqual(self.frames[-1]['evidence_n'], len(PAYLOAD['evidence']))
        self.assertEqual(self.frames[-1]['refusals_n'], len(PAYLOAD['refusals']))
        lengths = [f['evidence_n'] for f in self.frames]
        self.assertEqual(lengths, sorted(lengths))
        lengths = [f['refusals_n'] for f in self.frames]
        self.assertEqual(lengths, sorted(lengths))

    def test_the_compact_row_contracts_are_the_ones_the_page_reads(self):
        self.assertEqual(C.CLOCK_COLUMNS,
                         ('offset_state', 'offset_seconds', 'offset_advertised', 'offset_local',
                          'offset_server', 'day', 'derived_day', 'minute_of_day', 'calendar_day',
                          'entity_name', 'entity_terms', 'mode', 'permission'))
        self.assertEqual(C.INVENTORY_COLUMNS,
                         ('symbol', 'family', 'observed', 'quote', 'trade', 'state', 'scope',
                          'blocked'))
        self.assertEqual(len(self.frames[0]['clock']), len(C.CLOCK_COLUMNS))
        self.assertEqual(len(self.frames[0]['inventory'][0]), len(C.INVENTORY_COLUMNS))
        self.assertEqual(tuple(PAYLOAD['clock_columns']), C.CLOCK_COLUMNS)
        self.assertEqual(tuple(PAYLOAD['inventory_columns']), C.INVENTORY_COLUMNS)

    def test_only_a_query_frame_carries_a_subject_row(self):
        for frame in self.frames:
            with self.subTest(index=frame['index']):
                if frame['name'] == 'query' and frame['facts']['symbol'] in INSTRUMENTS:
                    self.assertIsNotNone(frame['subject'])
                    self.assertEqual(frame['subject']['symbol'], frame['facts']['symbol'])
                    line = frame['inventory'][INSTRUMENTS.index(frame['subject']['symbol'])]
                    self.assertEqual(line[6], 1 if frame['subject']['in_scope'] else 0)
                    self.assertEqual(line[7], len(frame['subject']['blocking']))
                else:
                    self.assertIsNone(frame['subject'])

    def test_every_summary_describes_the_fact_it_was_built_from(self):
        for row, frame in zip(ROWS[1:], self.frames):
            with self.subTest(index=frame['index']):
                self.assertNotIn('None', frame['summary'])
                for token in ('NaN', 'undefined', 'null', '[object'):
                    self.assertNotIn(token, frame['summary'])

    def test_the_rendered_review_reports_no_market_or_order_vocabulary(self):
        text = json.dumps(PAYLOAD['view'], sort_keys=True, default=str).lower()
        for word in ('price', 'bid', 'ask', 'leverage', 'ticket', 'slippage', 'commission',
                     'profit', 'equity', 'balance', 'margin', 'deal', 'stop'):
            with self.subTest(word=word):
                self.assertNotIn(word, text)
        # `opposite_position` is an account permission, and the only place the word appears.
        self.assertEqual(text.count('position'), text.count('opposite_position'))

    def test_no_rendered_value_is_a_float(self):
        def walk(value, path='view'):
            if isinstance(value, float):
                self.fail(f'{path} is a float: {value!r}')
            elif isinstance(value, dict):
                for key, item in value.items():
                    walk(item, f'{path}.{key}')
            elif isinstance(value, (list, tuple)):
                for index, item in enumerate(value):
                    walk(item, f'{path}[{index}]')
        walk(PAYLOAD['view'])

    def test_the_payload_shape_is_stable(self):
        self.assertEqual(sorted(PAYLOAD), sorted(
            ['title', 'subtitle', 'view', 'frames', 'sections', 'events', 'anchor', 'refusals',
             'evidence', 'instruments', 'families', 'fields', 'days', 'specs', 'outcomes',
             'reasons', 'statuses', 'counter_order', 'inventory_columns', 'clock_columns',
             'lot_e6', 'offset_s', 'day_zero_s']))
        self.assertEqual(len(PAYLOAD['counter_order']), 43)
        self.assertEqual(len(PAYLOAD['inventory_columns']), 8)
        self.assertEqual(len(PAYLOAD['clock_columns']), 13)
        self.assertEqual(len(PAYLOAD['reasons']), 17)
        self.assertEqual(len(PAYLOAD['statuses']), 2)
        self.assertEqual(PAYLOAD['instruments'], list(INSTRUMENTS))


class TestTheReview(unittest.TestCase):
    def test_a_fault_injection_empties_every_derived_answer(self):
        b = proved(OPEN)
        full_spec(b, 'BTCUSD', OPEN + 4)
        both_sessions(b, 'BTCUSD', 'friday', OPEN + 11)
        b.observe(S.Session(OPEN + 13, OPEN + 13, 'BTCUSD', 'friday', 'trade', 'observed', 0,
                            S.MINUTES_OF_DAY))
        self.assertEqual(b.observe(S.ScopeQuery(OPEN + 14, 'BTCUSD')), 'symbol_in_scope')
        view = b.review(fault=True)
        self.assertEqual(view['status'], S.STATUS_BLOCKED)
        self.assertIsNone(view['day'])
        self.assertIsNone(view['derived_day'])
        self.assertIsNone(view['minute_of_day'])
        for row in view['instruments']:
            self.assertFalse(row['in_scope'])
            self.assertEqual(row['blocking'], [])
            self.assertEqual(row['session_state'], 'unknown')
            self.assertEqual(set(row['fields'].values()), {'unread'})
            for entry in row['sessions'].values():
                self.assertEqual(entry['source'], 'none')
        # The fault is a report filter, not a mutation: the book itself is untouched.
        self.assertEqual(b.review()['status'], S.STATUS_READY)
        self.assertEqual(b.observe(S.ScopeQuery(OPEN + 15, 'BTCUSD')), 'symbol_in_scope')

    def test_the_review_lists_every_instrument_in_the_anchor_order(self):
        view = proved(OPEN).review()
        self.assertEqual([row['symbol'] for row in view['instruments']], list(INSTRUMENTS))
        self.assertEqual([row['family'] for row in view['instruments']],
                         [S.FAMILY_OF[s] for s in INSTRUMENTS])
        self.assertEqual(view['reasons'], list(S.REASONS))
        self.assertEqual(view['session_states'], list(S.SESSION_STATES))

    def test_the_review_reports_the_session_window_it_was_given(self):
        b = proved(OPEN)
        b.observe(S.Session(OPEN + 4, OPEN + 4, 'EURUSD', 'friday', 'trade', 'observed', 60,
                            1_320))
        row = next(r for r in b.review()['instruments'] if r['symbol'] == 'EURUSD')
        self.assertEqual(row['sessions']['friday:trade'],
                         dict(source='observed', open_minute=60, close_minute=1_320,
                              state='observed'))


class TestTheJournal(unittest.TestCase):
    def test_a_written_journal_reopens_identically(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'week.json'
            written, facts, review = J.write(str(path), ROWS)
            self.assertEqual(facts['kind'], J.KIND)
            self.assertEqual(facts['events'], 139)
            loaded, facts2, review2 = J.load(str(path))
            self.assertEqual(review2, review)
            self.assertEqual(facts2, facts)
            self.assertEqual(loaded.review(), written.review())
            reopened = J.reopen(str(path))
            self.assertEqual(reopened['in_scope'], ['BTCUSD', 'ETHUSD'])
            self.assertEqual(reopened['day'], 'saturday')
            self.assertEqual(reopened['status'], S.STATUS_READY)
            self.assertTrue(reopened['fresh'])

    def test_a_journal_written_an_hour_ago_is_stale(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'week.json'
            J.write(str(path), ROWS)
            payload = json.loads(path.read_text(encoding='utf-8'))
            payload['meta']['written_s'] -= 3_600
            path.write_text(json.dumps(payload), encoding='utf-8')
            with self.assertRaises(InvalidCheckpoint):
                J.load(str(path))

    def test_the_proof_rows_cover_every_part_of_the_review(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'week.json'
            _, _, review = J.write(str(path), ROWS)
            tags = {}
            for row in review:
                tags[row['row']] = tags.get(row['row'], 0) + 1
            self.assertEqual(tags, dict(account=1, counts=1, instrument=10, swap=2, evidence=102,
                                        refusal=43))
            self.assertEqual(len(review), 159)

    def test_the_anchor_must_restate_the_control_facts(self):
        attacks = {
            'instruments': (dict(instruments=list(reversed(INSTRUMENTS))),
                            'ten canonical instruments in order'),
            'ninth instrument': (dict(instruments=list(INSTRUMENTS[:-1]) + ['XAUUSDm']),
                                 'ten canonical instruments in order'),
            'families': (dict(families={'fx': list(INSTRUMENTS)}), 'instrument families'),
            'fields': (dict(fields=['digits']), 'specification fields'),
            'days': (dict(days=['monday']), 'weekdays and the blocking reasons'),
            'reasons': (dict(reasons=['field_missing']), 'weekdays and the blocking reasons'),
            'vocabulary': (dict(trade_modes=['full']), 'every vocabulary'),
            'lot unit': (dict(lot_e6=100_000), 'Not a tickframe symbol-specification anchor.'),
            'day length': (dict(day_s=86_399), 'Not a tickframe symbol-specification anchor.'),
            'minutes': (dict(minutes_of_day=1_439),
                        'Not a tickframe symbol-specification anchor.'),
            'day zero': (dict(day_zero_s=1), 'weekday convention'),
            'offset': (dict(offset_s=7_200), 'the server offset the week proves'),
            'spec window': (dict(spec_max_age_s=1), 'four freshness windows'),
            'calendar window': (dict(calendar_max_age_s=1), 'four freshness windows'),
            'offset window': (dict(offset_max_age_s=1), 'four freshness windows'),
            'midnight window': (dict(midnight_max_age_s=1), 'four freshness windows'),
            'midnight bound': (dict(midnight_window_s=1), 'four freshness windows'),
            'opened': (dict(opened_at_s=0), 'whole positive second'),
            'midnight second': (dict(midnight_at_s=OPEN), 'one broker midnight'),
            'extra key': (dict(extra=1), 'names every control fact exactly once'),
        }
        for name, (changes, message) in attacks.items():
            with self.subTest(attack=name):
                rows = [dict(name='anchor', data=dict(ROWS[0]['data'], **changes))] + ROWS[1:]
                with self.assertRaises(InvalidCheckpoint) as ctx:
                    J.anchor(rows)
                self.assertIn(message, str(ctx.exception))
        with self.assertRaises(InvalidCheckpoint) as ctx:
            J.anchor(ROWS[1:])
        self.assertIn('opens with its supplied anchor facts', str(ctx.exception))

    def _reseal(self, payload):
        events = payload['rows'][:payload['meta']['events']]
        review = payload['rows'][payload['meta']['events']:]
        head = J._digest(J.canonical_json(events))
        tail = J._digest(J.canonical_json(review))
        payload['meta'].update(
            head=head, tail=tail, events=len(events), rows=len(review),
            parent=J._digest(J.canonical_json(dict(head=head, tail=tail, events=len(events),
                                                   rows=len(review)))))
        return payload

    def _drop(self, payload, kind):
        rows = payload['rows']
        index = next(i for i, r in enumerate(rows[:payload['meta']['events']])
                     if r['name'] == kind and r['data']['source'] == 'broker_server')
        rows.pop(index)
        payload['meta']['events'] -= 1
        return payload

    def _mutate(self, payload, kind, key, value, where=None, nth=1):
        """Retarget one supplied fact. `where` pins the row by its existing facts, so an attack
        can never land on a row the reducer already refused."""
        seen = 0
        for row in payload['rows'][:payload['meta']['events']]:
            if row['name'] != kind:
                continue
            if where and any(row['data'].get(k) != v for k, v in where.items()):
                continue
            seen += 1
            if seen == nth:
                row['data'][key] = value
                return payload
        raise AssertionError(f'no {kind} row {nth} matching {where}')

    def test_a_tampered_journal_is_refused_whatever_was_changed(self):
        attacks = {
            'meta kind': (lambda d: d['meta'].update(kind='tickframe-micro-account-sizing-week-v1'),
                          'Not a symbol-specification week journal.', False),
            'meta field set': (lambda d: d['meta'].pop('head'),
                               'The specification meta line names every control field.', False),
            'meta type': (lambda d: d.update(meta='x'),
                          'The specification meta line must be an object.', False),
            'version': (lambda d: d['meta'].update(version='1'),
                        'The journal version is a positive integer.', False),
            'zero events': (lambda d: d['meta'].update(events=0),
                            'records its anchor facts and an observation', False),
            'row count': (lambda d: d['rows'].pop(),
                          'The journal row count must match its events and review rows.', False),
            'head': (lambda d: d['meta'].update(head='0' * 64),
                     'The specification week digest does not match its events.', False),
            'tail': (lambda d: d['meta'].update(tail='0' * 64),
                     'The specification review digest does not match its rows.', False),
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
                              'A specification journal holds its meta line and its rows.', False),
            'extra meta key': (lambda d: d['meta'].update(extra=1),
                               'The specification meta line names every control field.', False),
            'parent left stale': (lambda d: self._reseal(self._drop(d, 'midnight')),
                                  'different specification review', False),
            'row shape': (lambda d: d['rows'][1].update(extra=1),
                          'Every journal event names its kind and its supplied facts.', True),
            'unknown event': (lambda d: d['rows'][1].update(name='launch'),
                              'Not a recorded specification event.', True),
            'missing fact': (lambda d: d['rows'][1]['data'].pop('at_s'),
                             'A recorded event supplies exactly the facts its kind names.', True),
            'float second': (lambda d: self._mutate(d, 'offset', 'local_s', 1.5),
                             'Every supplied second, minute and charge is a whole number.', True),
            'boolean minute': (lambda d: self._mutate(d, 'session', 'open_minute', True),
                               'Every supplied second, minute and charge is a whole number.', True),
            'non-string name': (lambda d: self._mutate(d, 'field', 'symbol', 7),
                                'Every supplied name is a string.', True),
            'float advertised': (lambda d: self._mutate(d, 'offset', 'advertised_s', 1.5),
                                 'An advertised offset is a whole number of seconds or absent.',
                                 True),
            'event before opening': (lambda d: self._mutate(d, 'entity', 'at_s', 1),
                                     'An event cannot precede the week opening.', True),
            # Re-sealed semantic changes: only the replay-then-compare proof can catch them.
            'observed field becomes advertised': (
                lambda d: self._mutate(d, 'field', 'source', 'advertised',
                                       where=dict(symbol='EURUSD', field='digits',
                                                  source='observed')),
                'different specification review', True),
            'changed specification value': (
                lambda d: self._mutate(d, 'field', 'value', 4,
                                       where=dict(symbol='EURUSD', field='digits',
                                                  source='observed')),
                'different specification review', True),
            'closed session becomes open': (
                lambda d: self._mutate(d, 'session', 'close_minute', 1_440,
                                       where=dict(symbol='EURUSD', day='saturday', kind='trade')),
                'different specification review', True),
            'hedging becomes netting': (
                lambda d: self._mutate(d, 'account', 'mode', 'netting',
                                       where=dict(mode='hedging', opposite_position='granted')),
                'different specification review', True),
            'permission withdrawn': (
                lambda d: self._mutate(d, 'account', 'opposite_position', 'denied',
                                       where=dict(mode='hedging', opposite_position='granted')),
                'different specification review', True),
            'terms become unverified': (
                lambda d: self._mutate(d, 'entity', 'terms', 'unverified',
                                       where=dict(terms='verified', name=C.ENTITY)),
                'different specification review', True),
            'an agreed offset becomes a dispute': (
                lambda d: self._mutate(d, 'offset', 'advertised_s', 0,
                                       where=dict(advertised_s=OFFSET), nth=2),
                'different specification review', True),
            'calendar weekday changed': (lambda d: self._mutate(d, 'calendar', 'day', 'sunday'),
                                         'different specification review', True),
            'midnight source laundered': (
                lambda d: self._mutate(d, 'midnight', 'source', 'broker_server',
                                       where=dict(source='swap_rollover')),
                'different specification review', True),
            'dropped event': (lambda d: self._drop(d, 'midnight'),
                              'different specification review', True),
            'reordered events': (lambda d: self._swap(d), 'never runs backwards', True),
            'unknown instrument': (lambda d: self._mutate(d, 'field', 'symbol', 'XAUUSDm'),
                                   'different specification review', True),
            'unknown weekday': (lambda d: self._mutate(d, 'session', 'day', 'funday'),
                                'different specification review', True),
        }
        with TemporaryDirectory() as tmp:
            good = Path(tmp) / 'good.json'
            J.write(str(good), ROWS)
            raw = good.read_bytes()
            for name, (mutate, message, reseal) in attacks.items():
                with self.subTest(attack=name):
                    broken = json.loads(raw)
                    mutate(broken)
                    if reseal:
                        broken = self._reseal(broken)
                    target = Path(tmp) / f'{abs(hash(name))}.json'
                    target.write_bytes(json.dumps(broken, indent=2, sort_keys=True).encode())
                    with self.assertRaises(InvalidCheckpoint) as ctx:
                        J.load(str(target))
                    self.assertIn(message, str(ctx.exception))

    @staticmethod
    def _swap(payload):
        # Exchange two rows and leave their seconds where they were, so the replayed clock runs
        # backwards and the reducer refuses the week rather than replaying a different one.
        rows = payload['rows']            # in place: a slice would be a copy and the swap inert
        limit = payload['meta']['events']
        later = next(i for i, r in enumerate(rows[:limit]) if r['name'] == 'query')
        earlier = next(i for i, r in enumerate(rows[:limit]) if r['name'] == 'midnight')
        rows[later], rows[earlier] = rows[earlier], rows[later]
        return payload

    def test_a_row_the_reader_refuses_never_reaches_the_reducer(self):
        for row, message in (
                (dict(name='anchor', data={}), 'Not a recorded specification event.'),
                (dict(name='query', data=dict(at_s=OPEN)), 'supplies exactly the facts'),
                (dict(name='query', data=dict(at_s=OPEN, symbol='BTCUSD', extra=1)),
                 'supplies exactly the facts'),
                (dict(name='query', data=dict(at_s='now', symbol='BTCUSD')),
                 'whole number'),
                (dict(name='query', data=dict(at_s=OPEN, symbol=7)), 'Every supplied name')):
            with self.subTest(row=row):
                with self.assertRaises(InvalidCheckpoint) as ctx:
                    J.event(row, OPEN)
                self.assertIn(message, str(ctx.exception))

    def test_the_reducer_still_refuses_a_vocabulary_the_reader_cannot_see(self):
        # The reader types shapes; an unknown instrument, weekday, trade mode or source is the
        # reducer's answer, not the reader's.
        rows = [dict(name='query', data=dict(at_s=OPEN, symbol='NOPE')),
                dict(name='field', data=dict(at_s=OPEN + 1, observed_s=OPEN + 1, symbol='EURUSD',
                                             field='digits', availability='present',
                                             source='observed', value=5)),
                dict(name='midnight', data=dict(at_s=OPEN + 2, observed_s=OPEN + 2,
                                                day='saturday', source='exchange_clock'))]
        b = book()
        for row in rows:
            b.observe(J.event(row, OPEN))
        self.assertEqual(b.counts['unknown_symbols'], 1)
        self.assertEqual(b.fields['EURUSD']['digits']['value'], 5)
        self.assertIsNone(b.day)


if __name__ == '__main__':
    unittest.main()
