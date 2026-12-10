"""No-send tests for the synthetic gate week: session, clock, permission, config, audit, latches.

Every assertion here is about refusals over fictional facts. Nothing connects to a terminal, reads
a broker, or produces an order, and no result is evidence about any real session, account or clock.
"""

from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest

from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint
from EA.Tests.OfflineSafetyGates import cases
from EA.Tests.OfflineSafetyGates.gates import (
    CAPS, DAY_S, MAX_AGE_S, MAX_JUMP_S, SESSION_MAX_AGE_S, Audit, Backup, Clock, Config, Event,
    Feed, GateBook, Intent, Intensity, Mark, NewDay, Permission, Quote, Resync, Restore,
    SessionSpec, Window, config_hash, keys_hash_of, stricter,
)
from EA.Tests.OfflineSafetyGates.journal import (
    _anchor, _event, _week, consolidated, load, proof_rows, reopen, write,
)
from EA.Tests.OfflineWeekendEligibility.weekend_fixture import Mode

ROWS = cases.rows()
SPECS = (
    SessionSpec('FXGOLD', (0, 1, 2, 3, 4), (Window(0, DAY_S),), 180),
    SessionSpec('BTCUSD', tuple(range(7)), (Window(0, DAY_S),), 180),
    SessionSpec('ETHUSD', (0, 1, 2, 3, 4, 6), (Window(3_600, 82_800),), 180),
)
OPENED_S, OPENED_SERVER_S = 1_000, cases.server(100, 36_000)
GOOD_KEYS = ('account_mode', 'audit_salt', 'risk_caps', 'session_table', 'symbol_map')


def book(**kw) -> GateBook:
    args = dict(opened_s=OPENED_S, opened_server_s=OPENED_SERVER_S,
                day_start_equity_cents=cases.DAY_START_CENTS,
                target_equity_cents=cases.TARGET_CENTS)
    args.update(kw)
    return GateBook(SPECS, **args)


def prove_all(b: GateBook, at_s: int = OPENED_S) -> GateBook:
    """Clear the permission, config and audit gates so a test can isolate one other gate."""
    b.observe(ev(at_s, Permission(at_s, 'present')))
    b.observe(ev(at_s + 1, Config(at_s + 1, GOOD_KEYS, keys_hash_of(GOOD_KEYS))))
    b.observe(ev(at_s + 2, Audit(at_s + 2, b.day, 'a' * 16)))
    return b


def ev(at_s: int, data) -> Event:
    return Event(at_s, data)


def intents(view_rows: list[dict]) -> list[dict]:
    """Every recorded intent answer, in order, from a replay of the fixture week."""
    out = []
    b = book()
    for row in ROWS[1:]:
        event = _event(row, OPENED_S)
        b.observe(event)
        if row['name'] == 'intent':
            out.append(dict(at_s=event.at_s, kind=event.data.kind, symbol=event.data.symbol,
                            gates=tuple(b.last_intent['gates'])))
    return out


def gates_at(at_s: int) -> tuple[str, ...]:
    for row in intents(None):
        if row['at_s'] == at_s:
            return row['gates']
    raise AssertionError(f'no intent recorded at {at_s}')


def replay(stop_at: int | None = None) -> GateBook:
    b = book()
    for row in ROWS[1:]:
        if stop_at is not None and row['data']['at_s'] > stop_at:
            break
        b.observe(_event(row, OPENED_S))
    return b


class TestSuppliedWeekFacts(unittest.TestCase):
    def test_week_facts_are_read_once_and_completely(self):
        specs, opened_s, opened_server_s, day_start, target = _week(ROWS)
        self.assertEqual([s.symbol for s in specs], ['FXGOLD', 'BTCUSD', 'ETHUSD'])
        self.assertEqual((opened_s, opened_server_s), (OPENED_S, OPENED_SERVER_S))
        self.assertEqual((day_start, target), (10_000, 16_000))
        self.assertEqual(specs[2].windows, (Window(3_600, 82_800),))

    def test_head_must_name_all_four_facts(self):
        for drop in ('specs', 'week_opened', 'day_start_equity', 'target_equity'):
            with self.subTest(drop=drop):
                rows = [dict(name='anchor', data={k: v for k, v in ROWS[0]['data'].items()
                                                  if k != drop})] + ROWS[1:]
                with self.assertRaises(InvalidCheckpoint):
                    _week(rows)

    def test_session_rows_are_validated(self):
        base = ROWS[0]['data']
        bad = [
            dict(symbol='FXGOLD', weekdays=[], windows=[dict(start_s=0, end_s=10)], offset_min=0),
            dict(symbol='FXGOLD', weekdays=[0, 0], windows=[dict(start_s=0, end_s=10)], offset_min=0),
            dict(symbol='FXGOLD', weekdays=[7], windows=[dict(start_s=0, end_s=10)], offset_min=0),
            dict(symbol='FXGOLD', weekdays=[0], windows=[], offset_min=0),
            dict(symbol='FXGOLD', weekdays=[0], windows=[dict(start_s=10, end_s=10)], offset_min=0),
            dict(symbol='FXGOLD', weekdays=[0], windows=[dict(start_s=0, end_s=86_401)],
                 offset_min=0),
            dict(symbol='FXGOLD', weekdays=[0], windows=[dict(start_s=0)], offset_min=0),
            dict(symbol='FXGOLD', weekdays=[0], windows=[dict(start_s=0, end_s=10)],
                 offset_min=900),
        ]
        for spec in bad:
            with self.subTest(spec=spec):
                rows = [dict(name='anchor', data=dict(base, specs=[spec]))] + ROWS[1:]
                with self.assertRaises(InvalidCheckpoint):
                    _week(rows)

    def test_duplicate_symbols_and_empty_table_are_refused(self):
        base = ROWS[0]['data']
        twice = list(base['specs']) + [base['specs'][0]]
        for specs in ([], twice):
            with self.subTest(n=len(specs)):
                rows = [dict(name='anchor', data=dict(base, specs=specs))] + ROWS[1:]
                with self.assertRaises(InvalidCheckpoint):
                    _week(rows)

    def test_target_must_exceed_day_start_and_amounts_must_be_positive(self):
        base = ROWS[0]['data']
        for equity, target in ((16_000, 16_000), (16_000, 100), (0, 100), (100, -1)):
            with self.subTest(equity=equity, target=target):
                rows = [dict(name='anchor', data=dict(base, day_start_equity=equity,
                                                      target_equity=target))] + ROWS[1:]
                with self.assertRaises(InvalidCheckpoint):
                    _week(rows)

    def test_opening_times_must_be_whole_seconds(self):
        base = ROWS[0]['data']
        for opened in ({'at_s': 1.5, 'server_s': 10}, {'at_s': 10}, {'server_s': 10},
                       {'at_s': '10', 'server_s': 10}):
            with self.subTest(opened=opened):
                rows = [dict(name='anchor', data=dict(base, week_opened=opened))] + ROWS[1:]
                with self.assertRaises(InvalidCheckpoint):
                    _week(rows)

    def test_a_week_needs_at_least_one_observation(self):
        with self.assertRaises(InvalidCheckpoint):
            _anchor([ROWS[0]])
        with self.assertRaises(InvalidCheckpoint):
            _anchor([])


class TestJournalRowShapes(unittest.TestCase):
    def test_every_event_kind_names_its_exact_fields(self):
        seen = set()
        for row in ROWS[1:]:
            seen.add(row['name'])
            _event(row, OPENED_S)                    # Must not raise.
        self.assertEqual(len(seen), 13)              # Every event kind appears in the week.
        self.assertIn('intent', seen)

    def test_unknown_names_and_field_sets_are_refused(self):
        for row in (dict(name='order', data=dict(at_s=OPENED_S)),
                    dict(name='clock', data=dict(at_s=OPENED_S)),
                    dict(name='clock', data=dict(at_s=OPENED_S, server_s=1, extra=2)),
                    dict(name='feed', data=dict(at_s=OPENED_S, symbol='FXGOLD')),
                    dict(name='intent', data=dict(at_s=OPENED_S, kind='entry_eval')),
                    'not-a-row'):
            with self.subTest(row=row):
                with self.assertRaises(InvalidCheckpoint):
                    _event(row, OPENED_S)

    def test_supplied_strings_must_come_from_the_known_vocabularies(self):
        for row in (dict(name='feed', data=dict(at_s=OPENED_S, symbol='FXGOLD', mode='trading')),
                    dict(name='permission', data=dict(at_s=OPENED_S, state='maybe')),
                    dict(name='intent', data=dict(at_s=OPENED_S, kind='place', symbol='FXGOLD'))):
            with self.subTest(row=row['name']):
                with self.assertRaises(InvalidCheckpoint):
                    _event(row, OPENED_S)

    def test_non_whole_numbers_and_early_events_are_refused(self):
        for row in (dict(name='clock', data=dict(at_s=OPENED_S, server_s=1.5)),
                    dict(name='mark', data=dict(at_s=OPENED_S, equity_cents=-1)),
                    dict(name='quote', data=dict(at_s=OPENED_S, symbol='FXGOLD', bid=0, ask=4)),
                    dict(name='intensity', data=dict(at_s=OPENED_S, level=-1)),
                    dict(name='audit', data=dict(at_s=OPENED_S, day=1, digest='short')),
                    dict(name='clock', data=dict(at_s=OPENED_S - 1, server_s=10))):
            with self.subTest(row=row['name']):
                with self.assertRaises(InvalidCheckpoint):
                    _event(row, OPENED_S)

    def test_observations_must_name_a_symbol_from_the_table(self):
        rows = list(ROWS)
        rows[1] = dict(name='quote', data=dict(at_s=OPENED_S, symbol='XAUUSD', bid=1, ask=2))
        with self.assertRaises(InvalidCheckpoint):
            _anchor(rows)

    def test_the_fixture_clock_never_runs_backwards(self):
        b = book()
        b.observe(ev(OPENED_S, Clock(OPENED_S, OPENED_SERVER_S)))
        with self.assertRaises(InvalidCheckpoint):
            b.observe(ev(OPENED_S - 1, Clock(OPENED_S - 1, OPENED_SERVER_S)))
        with self.assertRaises(InvalidCheckpoint):
            b.observe(ev(OPENED_S, 'not-an-event'))


class TestSessionReading(unittest.TestCase):
    def test_the_stricter_of_two_session_facts_always_wins(self):
        self.assertIs(stricter(Mode.OPEN, Mode.MAINTENANCE), Mode.MAINTENANCE)
        self.assertIs(stricter(Mode.CLOSE_ONLY, Mode.QUOTE_ONLY), Mode.QUOTE_ONLY)
        self.assertIs(stricter(Mode.UNKNOWN, Mode.OPEN), Mode.UNKNOWN)
        self.assertIs(stricter(Mode.OPEN, Mode.OPEN), Mode.OPEN)

    def test_the_table_closes_a_symbol_outside_its_weekdays_and_windows(self):
        b = book()
        saturday = cases.server(103, 43_200)
        b.observe(ev(OPENED_S, Clock(OPENED_S, saturday)))
        self.assertIs(b.table_mode('FXGOLD', saturday), Mode.CLOSED)
        self.assertIs(b.table_mode('BTCUSD', saturday), Mode.OPEN)
        self.assertIs(b.table_mode('ETHUSD', saturday), Mode.CLOSED)
        early = cases.server(104, 1_800)                  # Sunday 00:30, before the ETH window.
        b.observe(ev(OPENED_S + 1, Clock(OPENED_S + 1, early)))
        self.assertIs(b.table_mode('ETHUSD', early), Mode.CLOSED)
        inside = cases.server(104, 3_600)
        b.observe(ev(OPENED_S + 2, Clock(OPENED_S + 2, inside)))
        self.assertIs(b.table_mode('ETHUSD', inside), Mode.OPEN)

    def test_a_feed_can_only_narrow_the_session_never_widen_it(self):
        b = book()
        saturday = cases.server(103, 43_200)
        b.observe(ev(OPENED_S, Clock(OPENED_S, saturday)))
        b.observe(ev(OPENED_S + 1, Resync(OPENED_S + 1, saturday + 1)))
        self.assertTrue(b.review()['clock']['sound'])
        b.observe(ev(OPENED_S + 2, Feed(OPENED_S + 2, 'ETHUSD', Mode.OPEN)))
        mode, source, fresh = b.session_evidence('ETHUSD')
        self.assertIs(mode, Mode.CLOSED)                  # Table closed beats an open feed.
        self.assertEqual((source, fresh), ('feed', True))
        self.assertEqual(b.review()['symbols']['ETHUSD']['problem'], 'feed_disagrees_with_table')

    def test_without_a_feed_the_table_is_used_but_marked_unproved(self):
        b = book()
        mode, source, fresh = b.session_evidence('FXGOLD')
        self.assertEqual((mode, source, fresh), (Mode.OPEN, 'table_only', False))
        b.observe(ev(OPENED_S, Feed(OPENED_S, 'FXGOLD', Mode.OPEN)))
        self.assertEqual(b.session_evidence('FXGOLD')[1:], ('feed', True))

    def test_the_quote_window_is_not_the_session_window(self):
        b = book()
        b.observe(ev(OPENED_S, Feed(OPENED_S, 'FXGOLD', Mode.OPEN)))
        b.observe(ev(OPENED_S, Quote(OPENED_S, 'FXGOLD', 108_000, 108_004)))
        at = OPENED_S + MAX_AGE_S + 1
        b.observe(ev(at, Mark(at, 10_000)))
        self.assertFalse(b.quote_fresh('FXGOLD'))            # Four seconds is a stale price.
        self.assertTrue(b.session_evidence('FXGOLD')[2])     # Four seconds is a current session.
        b.observe(ev(at + 1, Quote(at + 1, 'FXGOLD', 108_000, 108_004)))
        self.assertTrue(b.quote_fresh('FXGOLD'))             # A new price clears it again.

    def test_session_evidence_ages_slower_than_a_quote_but_still_ages(self):
        b = book()
        b.observe(ev(OPENED_S, Feed(OPENED_S, 'FXGOLD', Mode.OPEN)))
        b.observe(ev(OPENED_S, Quote(OPENED_S, 'FXGOLD', 108_000, 108_004)))
        later = OPENED_S + SESSION_MAX_AGE_S
        b.observe(ev(later, Mark(later, 10_000)))
        self.assertFalse(b.quote_fresh('FXGOLD'))
        self.assertEqual(b.session_evidence('FXGOLD')[1:], ('feed', True))
        stale = later + 1
        b.observe(ev(stale, Mark(stale, 10_000)))
        self.assertEqual(b.session_evidence('FXGOLD')[1:], ('stale_feed', False))
        self.assertGreater(SESSION_MAX_AGE_S, MAX_AGE_S)

    def test_a_quote_is_refused_when_the_effective_session_is_below_quote_only(self):
        for mode in (Mode.CLOSED, Mode.MAINTENANCE, Mode.UNKNOWN):
            with self.subTest(mode=mode.value):
                b = book()
                b.observe(ev(OPENED_S, Feed(OPENED_S, 'FXGOLD', mode)))
                self.assertEqual(b.observe(ev(OPENED_S + 1, Quote(OPENED_S + 1, 'FXGOLD', 1, 2))),
                                 'quote_refused_session')
                self.assertFalse(b.quote_fresh('FXGOLD'))
        open_book = book()
        self.assertEqual(open_book.observe(ev(OPENED_S, Quote(OPENED_S, 'FXGOLD', 1, 2))),
                         'quote_observed')                  # Table says open on a Wednesday.

    def test_inverted_and_unmatched_quotes_are_refused(self):
        b = book()
        self.assertEqual(b.observe(ev(OPENED_S, Quote(OPENED_S, 'FXGOLD', 5, 5))), 'quote_not_matched')
        self.assertEqual(b.observe(ev(OPENED_S, Quote(OPENED_S, 'FXGOLD', 6, 5))), 'quote_not_matched')
        self.assertEqual(b.observe(ev(OPENED_S, Quote(OPENED_S, 'XAUUSD', 1, 2))), 'quote_not_matched')


class TestClockSoundness(unittest.TestCase):
    def test_a_repeated_second_is_benign_and_a_small_step_is_accepted(self):
        b = book()
        self.assertEqual(b.observe(ev(OPENED_S, Clock(OPENED_S, OPENED_SERVER_S))), 'clock_reobserved')
        self.assertEqual(b.observe(ev(OPENED_S + 1, Clock(OPENED_S + 1, OPENED_SERVER_S + 1))),
                         'clock_observed')
        self.assertEqual(b.observe(ev(OPENED_S + 2, Clock(OPENED_S + 2,
                                                          OPENED_SERVER_S + 1 + MAX_JUMP_S))),
                         'clock_observed')
        self.assertTrue(b.review()['clock']['sound'])
        self.assertEqual(b.counts.clock_faults, 0)

    def test_rollback_jump_and_invalid_readings_make_the_week_unsound_and_disarm_it(self):
        for step, problem in ((-1, 'clock_rollback'), (MAX_JUMP_S + 1, 'clock_jump')):
            with self.subTest(problem=problem):
                b = prove_all(book())
                b.observe(ev(OPENED_S + 10, Feed(OPENED_S + 10, 'FXGOLD', Mode.OPEN)))
                b.observe(ev(OPENED_S + 11, Quote(OPENED_S + 11, 'FXGOLD', 1, 2)))
                b.observe(ev(OPENED_S + 12, Intent(OPENED_S + 12, 'arm', 'FXGOLD')))
                self.assertTrue(b.armed)
                self.assertEqual(b.observe(ev(OPENED_S + 13,
                                                  Clock(OPENED_S + 13, OPENED_SERVER_S + step))),
                                 'clock_unsound')
                self.assertFalse(b.armed)
                self.assertIsNone(b.armed_s)
                self.assertEqual(b.review()['clock']['problem'], problem)
                self.assertEqual(b.counts.clock_faults, 1)
        b = book()
        self.assertEqual(b.observe(ev(OPENED_S, Clock(OPENED_S, 1.5))), 'clock_unsound')
        self.assertEqual(b.review()['clock']['problem'], 'clock_invalid')

    def test_an_unsound_clock_refuses_quotes_backups_and_day_rolls_until_a_resync(self):
        b = book()
        b.observe(ev(OPENED_S, Clock(OPENED_S, OPENED_SERVER_S + 900)))     # Leap: unsound.
        self.assertEqual(b.observe(ev(OPENED_S + 1, Quote(OPENED_S + 1, 'FXGOLD', 1, 2))),
                         'quote_refused_clock')
        self.assertEqual(b.observe(ev(OPENED_S + 2, Backup(OPENED_S + 2))), 'backup_refused_clock')
        leapt = cases.day_of(cases.server(101, 3_600))
        self.assertEqual(b.observe(ev(OPENED_S + 3, NewDay(OPENED_S + 3, leapt))),
                         'day_boundary_not_reached')        # The server second never moved.
        self.assertEqual(b.observe(ev(OPENED_S + 4, Resync(OPENED_S + 4, OPENED_SERVER_S + 901))),
                         'clock_resynced')
        self.assertTrue(b.review()['clock']['sound'])
        self.assertEqual(b.observe(ev(OPENED_S + 5, Resync(OPENED_S + 5, OPENED_SERVER_S + 902))),
                         'resync_not_needed')
        b.observe(ev(OPENED_S + 6, Clock(OPENED_S + 6, OPENED_SERVER_S + 5_000)))   # Unsound.
        self.assertEqual(b.observe(ev(OPENED_S + 7, Resync(OPENED_S + 7,
                                                           OPENED_SERVER_S + 901))),
                         'resync_not_monotonic')
        self.assertFalse(b.review()['clock']['sound'])


class TestLatchesAndDayRolls(unittest.TestCase):
    def test_the_drawdown_latch_fires_at_the_floor_and_not_one_cent_above(self):
        for equity, latched in ((13_501, False), (13_500, True), (13_400, True)):
            with self.subTest(equity=equity):
                b = book()
                b.observe(ev(OPENED_S, Mark(OPENED_S, 15_000)))
                outcome = b.observe(ev(OPENED_S + 1, Mark(OPENED_S + 1, equity)))
                self.assertEqual(b.drawdown, latched)
                self.assertEqual(outcome, 'daily_drawdown_latched' if latched
                                 else 'equity_mark_observed')

    def test_the_peak_never_falls_and_a_latch_never_releases_on_its_own(self):
        b = book()
        b.observe(ev(OPENED_S, Mark(OPENED_S, 15_000)))
        b.observe(ev(OPENED_S + 1, Mark(OPENED_S + 1, 13_400)))
        self.assertTrue(b.drawdown)
        b.observe(ev(OPENED_S + 2, Mark(OPENED_S + 2, 15_900)))
        self.assertTrue(b.drawdown)
        self.assertEqual(b.peak, 15_900)
        self.assertEqual(b.observe(ev(OPENED_S + 3, Mark(OPENED_S + 3, 16_000))),
                         'daily_target_latched')
        b.observe(ev(OPENED_S + 4, Mark(OPENED_S + 4, 11_000)))
        self.assertTrue(b.target_hit)                       # Falling back does not unlatch.

    def test_invalid_marks_and_marks_from_another_day_are_refused(self):
        b = book()
        self.assertEqual(b.observe(ev(OPENED_S, Mark(OPENED_S, 0))), 'equity_mark_invalid')
        saturday = cases.server(103, 43_200)
        b.observe(ev(OPENED_S + 1, Clock(OPENED_S + 1, saturday)))
        b.observe(ev(OPENED_S + 2, Resync(OPENED_S + 2, saturday + 1)))
        self.assertEqual(b.observe(ev(OPENED_S + 3, Mark(OPENED_S + 3, 10_000))),
                         'equity_mark_before_day_roll')
        self.assertEqual(b.equity, cases.DAY_START_CENTS)

    def test_a_day_roll_resets_latches_only_with_a_sound_clock_and_that_days_audit(self):
        b = book()
        b.observe(ev(OPENED_S, Mark(OPENED_S, 15_000)))
        b.observe(ev(OPENED_S + 1, Mark(OPENED_S + 1, 13_400)))
        b.observe(ev(OPENED_S + 2, Clock(OPENED_S + 2, cases.server(101, 36_000))))
        b.observe(ev(OPENED_S + 3, Resync(OPENED_S + 3, cases.server(101, 36_001))))
        self.assertEqual(b.observe(ev(OPENED_S + 4, NewDay(OPENED_S + 4, 101))),
                         'day_roll_needs_sound_clock_and_audit')
        self.assertTrue(b.drawdown)
        b.observe(ev(OPENED_S + 5, Audit(OPENED_S + 5, 101, 'a' * 16)))
        self.assertEqual(b.observe(ev(OPENED_S + 6, NewDay(OPENED_S + 6, 100))),
                         'day_boundary_not_reached')
        self.assertEqual(b.observe(ev(OPENED_S + 7, NewDay(OPENED_S + 7, 101))),
                         'day_rolled_latches_reset')
        self.assertFalse(b.drawdown)
        self.assertEqual(b.latched_day, 101)
        self.assertEqual(b.observe(ev(OPENED_S + 8, NewDay(OPENED_S + 8, 101))),
                         'day_already_current')
        self.assertEqual(b.observe(ev(OPENED_S + 9, Audit(OPENED_S + 9, 102, 'short'))),
                         'audit_row_invalid')

    def test_each_refused_restore_names_its_own_reason(self):
        b = book()
        b.observe(ev(OPENED_S, Backup(OPENED_S)))
        filed = b.backups[b.latched_day]
        self.assertEqual(b.observe(ev(OPENED_S + 1, Restore(OPENED_S + 1, 999, filed))),
                         'restore_without_backup')
        self.assertEqual(b.observe(ev(OPENED_S + 2, Restore(OPENED_S + 2, b.latched_day,
                                                            '0' * 16))),
                         'restore_digest_mismatch')
        self.assertEqual(b.counts.restores_refused, 2)
        self.assertEqual(b.observe(ev(OPENED_S + 3, Restore(OPENED_S + 3, b.latched_day, filed))),
                         'daily_state_restored')
        self.assertEqual(b.counts.restores_refused, 2)
        b.observe(ev(OPENED_S + 4, Clock(OPENED_S + 4, OPENED_SERVER_S + 900)))
        self.assertEqual(b.observe(ev(OPENED_S + 5, Restore(OPENED_S + 5, b.latched_day, filed))),
                         'restore_refused_clock')
        self.assertEqual(b.counts.restores_refused, 3)

    def test_an_audit_row_for_another_day_does_not_clear_todays_gate(self):
        b = book()
        b.observe(ev(OPENED_S, Audit(OPENED_S, 999, 'b' * 16)))
        self.assertIn('audit_missing_for_day', b.base_gates())
        b.observe(ev(OPENED_S + 1, Audit(OPENED_S + 1, b.day, 'c' * 16)))
        self.assertNotIn('audit_missing_for_day', b.base_gates())


class TestPermissionConfigIntensity(unittest.TestCase):
    def test_revoking_the_permission_disarms_immediately_and_names_its_own_gate(self):
        b = prove_all(book())
        b.observe(ev(OPENED_S + 10, Feed(OPENED_S + 10, 'FXGOLD', Mode.OPEN)))
        b.observe(ev(OPENED_S + 11, Quote(OPENED_S + 11, 'FXGOLD', 1, 2)))
        b.observe(ev(OPENED_S + 12, Intent(OPENED_S + 12, 'arm', 'FXGOLD')))
        self.assertTrue(b.armed)
        self.assertEqual(b.observe(ev(OPENED_S + 13, Permission(OPENED_S + 13, 'revoked'))),
                         'permission_revoked_disarmed')
        self.assertFalse(b.armed)
        self.assertIsNone(b.armed_s)
        b.observe(ev(OPENED_S + 14, Quote(OPENED_S + 14, 'FXGOLD', 1, 2)))
        b.observe(ev(OPENED_S + 15, Intent(OPENED_S + 15, 'entry_eval', 'FXGOLD')))
        self.assertEqual(b.last_intent['gates'], ['arming_permission_revoked'])
        self.assertEqual(b.observe(ev(OPENED_S + 16, Permission(OPENED_S + 16, 'maybe'))),
                         'permission_state_unknown')
        self.assertEqual(b.permission, 'revoked')            # An unknown state changes nothing.

    def test_absent_and_revoked_permissions_are_named_differently(self):
        absent = book()
        self.assertIn('arming_permission_absent', absent.base_gates())
        revoked = book()
        revoked.observe(ev(OPENED_S, Permission(OPENED_S, 'present')))
        revoked.observe(ev(OPENED_S + 1, Permission(OPENED_S + 1, 'revoked')))
        self.assertIn('arming_permission_revoked', revoked.base_gates())

    def test_every_malformed_config_bundle_is_named_and_keeps_the_gate_closed(self):
        b = book()
        self.assertIn('config_missing', b.base_gates())
        doubled = ('account_mode', 'account_mode') + GOOD_KEYS[1:]
        short = ('risk_caps', 'session_table', 'symbol_map')
        supplied = [
            (GOOD_KEYS, keys_hash_of(GOOD_KEYS), 'config_verified', True),
            (doubled, config_hash(doubled), 'config_duplicate_key', False),
            (short, keys_hash_of(short), 'config_keys_missing', False),
            (GOOD_KEYS, 'f' * 16, 'config_hash_mismatch', False),
            (GOOD_KEYS, keys_hash_of(GOOD_KEYS), 'config_verified', True),
        ]
        for n, (keys, digest, outcome, clear) in enumerate(supplied):
            with self.subTest(outcome=outcome, n=n):
                at = OPENED_S + n
                self.assertEqual(b.observe(ev(at, Config(at, keys, digest))), outcome)
                self.assertEqual(b.config_ok, clear)
                self.assertNotIn('config_missing', b.base_gates())

    def test_the_config_hash_depends_on_the_key_set_not_its_order(self):
        self.assertEqual(keys_hash_of(GOOD_KEYS), keys_hash_of(tuple(reversed(GOOD_KEYS))))
        self.assertNotEqual(keys_hash_of(GOOD_KEYS), keys_hash_of(GOOD_KEYS[:-1]))

    def test_an_intensity_level_cannot_move_the_caps(self):
        b = book()
        self.assertEqual(b.observe(ev(OPENED_S, Intensity(OPENED_S, 1))), 'intensity_observed')
        self.assertEqual(b.observe(ev(OPENED_S + 1, Intensity(OPENED_S + 1, 3))),
                         'cap_override_refused')
        self.assertEqual(b.counts.cap_overrides_refused, 1)
        self.assertEqual(b.observe(ev(OPENED_S + 2, Intensity(OPENED_S + 2, -1))),
                         'intensity_invalid')
        self.assertEqual(b.review()['caps'], dict(per_entry_percent=CAPS[0],
                                                 aggregate_percent=CAPS[1],
                                                 projected_margin_percent=CAPS[2]))


class TestIntentGates(unittest.TestCase):
    def test_a_send_intent_is_refused_before_any_other_gate_is_consulted(self):
        b = book()                                     # No permission, no config, no audit.
        b.observe(ev(OPENED_S, Intent(OPENED_S, 'send', 'FXGOLD')))
        self.assertEqual(b.last_intent['gates'], ['no_send_path_in_fixture'])
        self.assertEqual(b.counts.intents_refused, 1)
        self.assertEqual(b.counts.intents_fit, 0)

    def test_unknown_kinds_and_unknown_symbols_are_refused(self):
        b = book()
        self.assertEqual(b.intent_gates(Intent(OPENED_S, 'modify', 'FXGOLD')),
                         ('unknown_intent_kind',))
        self.assertEqual(b.intent_gates(Intent(OPENED_S, 'entry_eval', 'XAUUSD')),
                         ('symbol_not_in_session_table',))

    def test_an_entry_needs_a_proved_session_a_current_quote_and_every_base_gate(self):
        b = book()
        b.observe(ev(OPENED_S, Permission(OPENED_S, 'present')))
        b.observe(ev(OPENED_S + 1, Config(OPENED_S + 1, GOOD_KEYS, keys_hash_of(GOOD_KEYS))))
        b.observe(ev(OPENED_S + 2, Audit(OPENED_S + 2, b.day, 'a' * 16)))
        b.observe(ev(OPENED_S + 3, Feed(OPENED_S + 3, 'FXGOLD', Mode.OPEN)))
        b.observe(ev(OPENED_S + 4, Intent(OPENED_S + 4, 'entry_eval', 'FXGOLD')))
        self.assertEqual(b.last_intent['gates'], ['current_quote_needed'])
        b.observe(ev(OPENED_S + 5, Quote(OPENED_S + 5, 'FXGOLD', 108_000, 108_004)))
        b.observe(ev(OPENED_S + 6, Intent(OPENED_S + 6, 'entry_eval', 'FXGOLD')))
        self.assertEqual(b.last_intent['gates'], [])
        self.assertEqual(b.counts.intents_fit, 1)

    def test_a_close_review_is_not_blocked_by_latches_config_audit_or_permission(self):
        b = book()
        b.observe(ev(OPENED_S, Mark(OPENED_S, 15_000)))
        b.observe(ev(OPENED_S + 1, Mark(OPENED_S + 1, 13_400)))          # Drawdown latch.
        b.observe(ev(OPENED_S + 2, Mark(OPENED_S + 2, 16_000)))          # Target latch.
        b.observe(ev(OPENED_S + 3, Feed(OPENED_S + 3, 'FXGOLD', Mode.CLOSE_ONLY)))
        b.observe(ev(OPENED_S + 4, Quote(OPENED_S + 4, 'FXGOLD', 108_000, 108_004)))
        b.observe(ev(OPENED_S + 5, Intent(OPENED_S + 5, 'close_eval', 'FXGOLD')))
        self.assertEqual(b.last_intent['gates'], [])
        b.observe(ev(OPENED_S + 6, Intent(OPENED_S + 6, 'entry_eval', 'FXGOLD')))
        self.assertEqual(b.last_intent['gates'],
                         ['arming_permission_absent', 'config_missing', 'audit_missing_for_day',
                          'daily_drawdown', 'daily_target', 'close_only',
                          'feed_disagrees_with_table'])

    def test_an_unsound_clock_blocks_even_a_close_review(self):
        b = book()
        b.observe(ev(OPENED_S, Clock(OPENED_S, OPENED_SERVER_S + 600)))
        b.observe(ev(OPENED_S + 1, Intent(OPENED_S + 1, 'close_eval', 'FXGOLD')))
        self.assertIn('clock_unsound', b.last_intent['gates'])

    def test_arming_needs_permission_an_open_session_and_proved_evidence(self):
        b = book()
        b.observe(ev(OPENED_S, Intent(OPENED_S, 'arm', 'FXGOLD')))
        self.assertEqual(b.last_intent['gates'],
                         ['arming_permission_absent', 'config_missing', 'audit_missing_for_day',
                          'session_evidence_stale', 'arm_requires_permission'])
        b.observe(ev(OPENED_S + 1, Permission(OPENED_S + 1, 'present')))
        b.observe(ev(OPENED_S + 2, Config(OPENED_S + 2, GOOD_KEYS, keys_hash_of(GOOD_KEYS))))
        b.observe(ev(OPENED_S + 3, Audit(OPENED_S + 3, b.day, 'a' * 16)))
        b.observe(ev(OPENED_S + 4, Intent(OPENED_S + 4, 'arm', 'FXGOLD')))
        self.assertEqual(b.last_intent['gates'], ['session_evidence_stale'])
        b.observe(ev(OPENED_S + 5, Feed(OPENED_S + 5, 'FXGOLD', Mode.OPEN)))
        b.observe(ev(OPENED_S + 6, Intent(OPENED_S + 6, 'arm', 'FXGOLD')))
        self.assertEqual(b.last_intent['gates'], [])
        self.assertTrue(b.armed)
        b.observe(ev(OPENED_S + 7, Intent(OPENED_S + 7, 'arm', 'FXGOLD')))
        self.assertIn('already_armed', b.last_intent['gates'])

    def test_arming_is_refused_while_the_session_is_narrower_than_open(self):
        b = book()
        b.observe(ev(OPENED_S, Permission(OPENED_S, 'present')))
        b.observe(ev(OPENED_S + 1, Config(OPENED_S + 1, GOOD_KEYS, keys_hash_of(GOOD_KEYS))))
        b.observe(ev(OPENED_S + 2, Audit(OPENED_S + 2, b.day, 'a' * 16)))
        b.observe(ev(OPENED_S + 3, Feed(OPENED_S + 3, 'FXGOLD', Mode.CLOSE_ONLY)))
        b.observe(ev(OPENED_S + 4, Intent(OPENED_S + 4, 'arm', 'FXGOLD')))
        self.assertEqual(b.last_intent['gates'], ['close_only', 'feed_disagrees_with_table',
                                                  'arm_requires_open_session'])
        self.assertFalse(b.armed)

    def test_the_fixture_week_records_the_expected_answer_for_every_intent(self):
        expected = [
            ('entry_eval', 'ETHUSD', ('session_evidence_stale', 'current_quote_needed')),
            ('entry_eval', 'FXGOLD', ()),
            ('arm', 'FXGOLD', ()),
            ('send', 'FXGOLD', ('no_send_path_in_fixture',)),
            ('entry_eval', 'ETHUSD', ()),
            ('arm', 'FXGOLD', ()),
            ('entry_eval', 'FXGOLD', ('close_only', 'feed_disagrees_with_table')),
            ('close_eval', 'FXGOLD', ()),                      # An exit fits in close-only.
            ('close_eval', 'FXGOLD', ('maintenance', 'current_quote_needed')),
            ('entry_eval', 'BTCUSD', ()),                      # Weekend crypto, table open.
            ('entry_eval', 'ETHUSD', ('session_closed', 'feed_disagrees_with_table',
                                      'current_quote_needed')),
            ('entry_eval', 'FXGOLD', ('session_closed', 'current_quote_needed')),
            ('entry_eval', 'BTCUSD', ('daily_drawdown',)),
            ('close_eval', 'BTCUSD', ()),                      # An exit fits while latched.
            ('entry_eval', 'BTCUSD', ('daily_drawdown', 'daily_target')),
            ('entry_eval', 'BTCUSD', ('clock_unsound', 'daily_drawdown', 'daily_target',
                                      'current_quote_needed')),
            ('close_eval', 'BTCUSD', ('clock_unsound', 'current_quote_needed')),
            ('entry_eval', 'FXGOLD', ('current_quote_needed',)),   # Monday, stale Friday quote.
            ('entry_eval', 'FXGOLD', ()),
            ('arm', 'FXGOLD', ()),
            ('entry_eval', 'FXGOLD', ('arming_permission_revoked',)),
            ('entry_eval', 'FXGOLD', ('config_duplicate_key',)),
            ('entry_eval', 'FXGOLD', ('config_keys_missing',)),
            ('entry_eval', 'FXGOLD', ('config_hash_mismatch',)),
            ('entry_eval', 'FXGOLD', ()),                      # A refused cap override moves
            ('entry_eval', 'FXGOLD', ('audit_missing_for_day', 'current_quote_needed')),
            ('stop_amend_eval', 'FXGOLD', ('audit_missing_for_day', 'current_quote_needed')),
            ('close_eval', 'FXGOLD', ('current_quote_needed',)),
            ('close_eval', 'FXGOLD', ()),                      # An exit fits without audit data.
            ('entry_eval', 'FXGOLD', ('audit_missing_for_day',)),
        ]
        answers = intents(None)
        self.assertEqual(len(answers), len(expected))
        for n, (row, want) in enumerate(zip(answers, expected)):
            with self.subTest(n=n, at_s=row['at_s']):
                self.assertEqual((row['kind'], row['symbol'], row['gates']), want)
        self.assertEqual([r['at_s'] for r in answers], sorted(r['at_s'] for r in answers))

class TestFixtureWeekEndState(unittest.TestCase):
    def setUp(self):
        self.book = _anchor(ROWS)
        self.view = self.book.review()

    def test_the_week_ends_blocked_on_missing_audit_data_with_no_latches_left_over(self):
        self.assertEqual(self.view['gates'], ['audit_missing_for_day'])
        self.assertEqual(self.view['status'], 'blocked')
        self.assertEqual((self.view['day'], self.view['latched_day']), (106, 105))
        self.assertFalse(self.view['drawdown'])
        self.assertFalse(self.view['target_hit'])

    def test_every_counter_is_accounted_for(self):
        self.assertEqual(self.view['counts'], dict(intents_fit=11, intents_refused=19,
                                                   cap_overrides_refused=1, restores_refused=2,
                                                   clock_faults=5))
        self.assertEqual(self.view['counts']['intents_fit'] + self.view['counts']['intents_refused'],
                         sum(1 for r in ROWS[1:] if r['name'] == 'intent'))

    def test_the_final_session_reading_names_its_source_per_symbol(self):
        symbols = self.view['symbols']
        self.assertEqual(symbols['FXGOLD']['session_source'], 'feed')
        self.assertTrue(symbols['FXGOLD']['session_fresh'])
        self.assertEqual(symbols['BTCUSD']['session_source'], 'stale_feed')
        self.assertEqual(symbols['ETHUSD']['problem'], 'feed_disagrees_with_table')

    def test_a_fault_injection_closes_every_gate_that_depends_on_the_journal(self):
        view = self.book.review(fault=True)
        self.assertIn('gate_journal_unavailable', view['gates'])
        self.assertFalse(view['clock']['sound'])
        self.assertFalse(view['config_ok'])
        self.assertFalse(all(s['quote_fresh'] for s in view['symbols'].values()))
        self.assertEqual(view['status'], 'blocked')
        self.book.fault = False
        self.assertEqual(self.book.review()['gates'], ['audit_missing_for_day'])

    def test_the_proof_rows_cover_the_clock_permission_config_audit_latches_and_sessions(self):
        rows = proof_rows(self.book)
        kinds = [r['kind'] for r in rows]
        self.assertEqual(kinds[:6], ['clock', 'permission', 'config', 'audit', 'latches', 'gates'])
        self.assertEqual(kinds[6:9], ['session'] * 3)
        self.assertEqual(kinds[-1], 'counts')
        self.assertEqual(rows[3]['ok'], False)
        self.assertEqual(rows[4]['caps']['per_entry_percent'], CAPS[0])

    def test_consolidated_facts_repeat_the_supplied_table(self):
        facts, rows = consolidated(self.book, ROWS)
        self.assertEqual(facts['symbols'], ['BTCUSD', 'ETHUSD', 'FXGOLD'])
        self.assertEqual(facts['week_opened'], dict(at_s=OPENED_S, server_s=OPENED_SERVER_S))
        self.assertEqual(facts['session_rows'][2]['windows'],
                         [dict(start_s=3_600, end_s=82_800)])
        self.assertEqual(rows, proof_rows(self.book))


class TestJournalPersistence(unittest.TestCase):
    def test_write_then_load_replays_the_identical_review(self):
        with TemporaryDirectory() as tmp:
            path = str(Path(tmp) / 'gates.json')
            written, facts, review = write(path, ROWS)
            reopened, facts2, review2 = load(path)
            self.assertEqual(review, review2)
            self.assertEqual(facts, facts2)
            self.assertEqual(reopened.review(), written.review())
            self.assertEqual(reopen(path)['status'], 'blocked')

    def test_a_tampered_journal_is_refused_whatever_was_changed(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'gates.json'
            write(str(path), ROWS)
            clean = json.loads(path.read_text())
            attacks = []
            head = dict(clean['meta'], head='0' * 64)
            attacks.append(('head', dict(clean, meta=head), 'does not match its events'))
            tail = dict(clean['meta'], tail='0' * 64)
            attacks.append(('tail', dict(clean, meta=tail), 'does not match its rows'))
            parent = dict(clean['meta'], parent='0' * 64)
            attacks.append(('parent', dict(clean, meta=parent), 'parent'))
            rows = dict(clean['meta'], rows=clean['meta']['rows'] + 1)
            attacks.append(('row count', dict(clean, meta=rows), 'row count'))
            kind = dict(clean['meta'], kind='tickframe-something-else')
            attacks.append(('kind', dict(clean, meta=kind), 'Not a safety-gate week'))
            version = dict(clean['meta'], version=0)
            attacks.append(('version', dict(clean, meta=version), 'version'))
            stale = dict(clean['meta'], written_s=time.time() - 30)
            attacks.append(('stale', dict(clean, meta=stale), 'stale'))
            future = dict(clean['meta'], written_s=time.time() + 300)
            attacks.append(('future', dict(clean, meta=future), 'future write time'))
            edited = json.loads(json.dumps(clean))
            mark = next(k for k, r in enumerate(clean['rows']) if r['name'] == 'mark')
            edited['rows'][mark]['data']['equity_cents'] = 1
            attacks.append(('event fact', edited, 'does not match its events'))
            edited2 = json.loads(json.dumps(clean))
            edited2['rows'][-1]['intents_fit'] = 999
            attacks.append(('review row', edited2, 'does not match its rows'))
            attacks.append(('rows not a list', dict(clean, rows='nope'), 'row count'))
            attacks.append(('extra key', dict(clean, extra=1), 'meta line and its rows'))
            for name, payload, message in attacks:
                with self.subTest(attack=name):
                    path.write_text(json.dumps(payload))
                    with self.assertRaises(InvalidCheckpoint) as ctx:
                        load(str(path))
                    self.assertIn(message, str(ctx.exception))
            path.write_text('{not json')
            with self.assertRaises(InvalidCheckpoint) as ctx:
                load(str(path))
            self.assertIn('not valid JSON', str(ctx.exception))
            with self.assertRaises(InvalidCheckpoint) as ctx:
                load(str(Path(tmp) / 'missing.json'))
            self.assertIn('Cannot read gate journal', str(ctx.exception))

    def test_a_journal_that_replays_to_a_different_review_is_refused(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'gates.json'
            write(str(path), ROWS)
            payload = json.loads(path.read_text())
            n = payload['meta']['events']
            payload['rows'][-1] = dict(payload['rows'][-1], intents_fit=999)
            from EA.Tests.OfflineSafetyGates.journal import _digest
            from EA.Tests.OfflineRecoveryLab.recovery_ledger import canonical_json
            review = payload['rows'][n:]
            assert review[-1]['kind'] == 'counts'
            payload['meta']['tail'] = _digest(canonical_json(review))
            head = payload['meta']['head']
            payload['meta']['parent'] = _digest(canonical_json(
                dict(head=head, tail=payload['meta']['tail'], events=n,
                     rows=len(review))))
            path.write_text(json.dumps(payload))
            with self.assertRaises(InvalidCheckpoint) as ctx:
                load(str(path))
            self.assertIn('different gate review', str(ctx.exception))


if __name__ == '__main__':
    unittest.main(verbosity=2)
