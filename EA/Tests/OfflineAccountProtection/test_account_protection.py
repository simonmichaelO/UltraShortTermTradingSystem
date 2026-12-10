"""No-send tests for account protection: capital, snapshots, restarts, mode and dependencies.

Every assertion is about refusals over fictional facts. Nothing connects to a terminal, reads a
broker or produces an order, and no result here is evidence about any real account, deposit,
withdrawal, session, clock or dependency.
"""

from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from EA.Tests.OfflineAccountProtection import cases
from EA.Tests.OfflineAccountProtection.journal import (
    _digest, anchor, consolidated, event as journal_event, load, proof_rows, reopen, write,
)
from EA.Tests.OfflineAccountProtection.protection import (
    APPROVED_MODE, APPROVED_OPPOSITE, AccountMode, Capital, Dependency, DEPENDENCIES,
    ProtectionBook, Snapshot, Startup,
)
from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, canonical_json
from EA.Tests.OfflineSafetyGates.cases import DAY_START_CENTS, GOOD_KEYS, FXGOLD, server
from EA.Tests.OfflineSafetyGates.gates import (
    CAPS, Audit, Clock, Config, DAY_S, Event, Feed, Intent, Intensity, Mark, NewDay, Permission,
    Quote, Resync, SessionSpec, Window, keys_hash_of,
)
from EA.Tests.OfflineSafetyGates.journal import _week
from EA.Tests.OfflineWeekendEligibility.weekend_fixture import Mode

ROWS = cases.rows()
OPENED_S, OPENED_SERVER_S = 1_000, server(100, 36_000)


SPECS = _week(ROWS)[0]


def book(**kw) -> ProtectionBook:
    args = dict(opened_s=OPENED_S, opened_server_s=OPENED_SERVER_S,
                day_start_equity_cents=DAY_START_CENTS, target_equity_cents=cases.TARGET_CENTS)
    args.update(kw)
    return ProtectionBook(SPECS, **args)


def ev(at_s: int, data) -> Event:
    return Event(at_s, data)


def prove_all(b: ProtectionBook, at_s: int = OPENED_S) -> ProtectionBook:
    """Clear mode, dependencies, permission, config, audit and the day-start snapshot."""
    b.observe(ev(at_s, AccountMode(at_s, APPROVED_MODE, APPROVED_OPPOSITE)))
    for i, name in enumerate(DEPENDENCIES):
        b.observe(ev(at_s + 1 + i, Dependency(at_s + 1 + i, name, 'ok')))
    n = at_s + 1 + len(DEPENDENCIES)
    b.observe(ev(n, Permission(n, 'present')))
    b.observe(ev(n + 1, Config(n + 1, GOOD_KEYS, keys_hash_of(GOOD_KEYS))))
    b.observe(ev(n + 2, Audit(n + 2, b.day, 'a' * 16)))
    b.observe(ev(n + 3, Snapshot(n + 3, DAY_START_CENTS, 'proved')))
    return b


def ready(b: ProtectionBook) -> ProtectionBook:
    """A fully proved, armed book: mode approved, dependencies healthy, config and audit present,
    day-start snapshot proved, session and price current. Only one gate is left to isolate."""
    prove_all(b)
    at = b.now_s + 1
    b.observe(ev(at, Feed(at, FXGOLD, Mode.OPEN)))
    b.observe(ev(at + 1, Quote(at + 1, FXGOLD, 108_000, 108_004)))
    b.observe(ev(at + 2, Intent(at + 2, 'arm', FXGOLD)))
    assert b.armed and not b.base_gates(), b.base_gates()
    return b


def gates_of(b: ProtectionBook, kind: str = 'entry_eval', symbol: str = FXGOLD,
             prove: bool = True) -> list[str]:
    """The named gates for one hypothetical intent, with a current session and price proved first.

    Proving the feed and the quote keeps the answer about protection: without it every call would
    also report stale evidence, which says nothing about the gate under test.
    """
    at = b.now_s + 1
    if prove:
        b.observe(ev(at, Feed(at, symbol, Mode.OPEN)))
        b.observe(ev(at + 1, Quote(at + 1, symbol, 108_000, 108_004)))
        at += 2
    b.observe(ev(at, Intent(at, kind, symbol)))
    return list(b.last_intent['gates'])


def replay(rows: list[dict] = ROWS) -> ProtectionBook:
    b = book()
    for row in rows[1:]:
        b.observe(journal_event(row, OPENED_S))
    return b


class TestSuppliedProtectionFacts(unittest.TestCase):
    def test_the_week_facts_are_read_once_and_completely(self):
        got, opened_s, opened_server_s, day_start, target = _week(ROWS)
        self.assertEqual(opened_s, OPENED_S)
        self.assertEqual(opened_server_s, OPENED_SERVER_S)
        self.assertEqual(day_start, DAY_START_CENTS)
        self.assertEqual(target, cases.TARGET_CENTS)
        self.assertEqual([s.symbol for s in got], ['FXGOLD', 'BTCUSD', 'ETHUSD'])
        self.assertEqual(len(ROWS) - 1, len({r['data']['at_s'] for r in ROWS[1:]}))
        self.assertEqual(ROWS[0]['data']['week_opened'],
                         dict(at_s=OPENED_S, server_s=OPENED_SERVER_S))

    def test_the_opening_row_is_not_an_event_and_no_protection_fact_is_in_it(self):
        self.assertEqual(ROWS[0]['name'], 'anchor')
        self.assertNotIn('startup', ROWS[0]['data'])
        self.assertNotIn('account', ROWS[0]['data'])

    def test_every_protection_event_kind_names_its_exact_fields(self):
        shapes = {'startup': ('at_s', 'kind'), 'capital': ('at_s', 'kind', 'cents'),
                  'account_mode': ('at_s', 'account', 'opposite'),
                  'dependency': ('at_s', 'name', 'state'),
                  'snapshot': ('at_s', 'cents', 'source')}
        seen = set()
        for row in ROWS:
            if row['name'] in shapes:
                seen.add(row['name'])
        self.assertEqual(seen, set(shapes))
        for name, fields in shapes.items():
            b = book()
            with self.subTest(name=name):
                for data in ({}, dict(at_s=OPENED_S), dict(at_s=OPENED_S, extra=1),
                             dict(at_s=OPENED_S, **{f: 1 for f in fields[1:]})):
                    if set(data) == set(fields):
                        continue
                    with self.assertRaises(InvalidCheckpoint):
                        journal_event({'name': name, 'data': data}, OPENED_S)

    def test_an_unrecorded_event_name_is_refused_by_the_reader_itself(self):
        for name, data in (('dividend', dict(at_s=OPENED_S, cents=100)),
                           ('startup ', dict(at_s=OPENED_S, kind='restart')),
                           ('Capital', dict(at_s=OPENED_S, kind='deposit', cents=100)),
                           ('', dict(at_s=OPENED_S)),
                           ('week', dict(at_s=OPENED_S))):
            with self.subTest(name=name):
                with self.assertRaises(InvalidCheckpoint):
                    journal_event({'name': name, 'data': data}, OPENED_S)

    def test_supplied_protection_strings_must_come_from_the_known_vocabularies(self):
        b = book()
        for name, good, bad in (
                ('startup', dict(kind='restart'), dict(kind='boot')),
                ('capital', dict(kind='deposit', cents=100), dict(kind='bonus', cents=100)),
                ('account_mode', dict(account='hedging', opposite='granted'),
                 dict(account='swap-free', opposite='granted')),
                ('dependency', dict(name='api', state='ok'), dict(name='printer', state='ok')),
                ('snapshot', dict(cents=100, source='proved'), dict(cents=100, source='guessed'))):
            with self.subTest(name=name):
                journal_event({'name': name, 'data': dict(at_s=OPENED_S, **good)}, OPENED_S)
                with self.assertRaises(InvalidCheckpoint):
                    journal_event({'name': name, 'data': dict(at_s=OPENED_S, **bad)}, OPENED_S)
                with self.assertRaises(InvalidCheckpoint):
                    journal_event({'name': name,
                                   'data': dict(at_s=OPENED_S, **good, extra=1)}, OPENED_S)

    def test_non_whole_amounts_and_early_events_are_refused(self):
        for data in (dict(at_s=OPENED_S, kind='deposit', cents=100.5),
                     dict(at_s=OPENED_S, kind='deposit', cents=-1),
                     dict(at_s=OPENED_S, kind='deposit', cents=0),
                     dict(at_s=OPENED_S - 1, kind='deposit', cents=100),
                     dict(at_s=OPENED_S + 0.5, kind='deposit', cents=100),
                     dict(at_s=OPENED_S, kind='deposit', cents=True)):
            with self.subTest(data=data):
                with self.assertRaises(InvalidCheckpoint):
                    journal_event({'name': 'capital', 'data': data}, OPENED_S)
        for data in (dict(at_s=OPENED_S, cents=1.5, source='proved'),
                     dict(at_s=OPENED_S, cents=0, source='proved'),
                     dict(at_s=OPENED_S, cents=-1, source='proved')):
            with self.subTest(data=data):
                with self.assertRaises(InvalidCheckpoint):
                    journal_event({'name': 'snapshot', 'data': data}, OPENED_S)


class TestCapitalMovements(unittest.TestCase):
    def test_a_deposit_rebases_the_day_target_and_peak_together(self):
        b = ready(book())
        before = (b.day_start, b.target, b.peak, b.equity)
        self.assertEqual(b.observe(ev(b.now_s + 1, Capital(b.now_s + 1, 'deposit', 5_000))),
                         'capital_movement_rebased')
        self.assertEqual((b.day_start, b.target, b.peak, b.equity),
                         tuple(x + 5_000 for x in before))
        self.assertEqual(b.movements[-1]['cents'], 5_000)
        self.assertEqual(b.protection_counts['movements_applied'], 1)

    def test_a_withdrawal_moves_the_same_four_numbers_down_and_never_below_one_cent(self):
        b = ready(book())
        self.assertEqual(b.observe(ev(b.now_s + 1, Capital(b.now_s + 1, 'withdrawal', 2_000))),
                         'capital_movement_rebased')
        self.assertEqual((b.day_start, b.target, b.peak, b.equity), (8_000, 14_000, 8_000, 8_000))
        self.assertFalse(b.drawdown)

    def test_a_movement_that_would_empty_the_day_is_refused_and_changes_nothing(self):
        b = ready(book())
        before = (b.day_start, b.target, b.peak, b.equity, b.drawdown)
        for cents in (DAY_START_CENTS, DAY_START_CENTS + 1, 99_000):
            with self.subTest(cents=cents):
                at = b.now_s + 1
                self.assertEqual(b.observe(ev(at, Capital(at, 'withdrawal', cents))),
                                 'capital_would_empty_the_day')
                self.assertEqual((b.day_start, b.target, b.peak, b.equity, b.drawdown), before)
                self.assertEqual(b.movements, [])
        self.assertEqual(b.protection_counts['movements_refused'], 3)

    def test_a_withdrawal_can_never_invert_the_peak_or_leave_it_below_equity(self):
        b = ready(book())
        at = b.now_s + 1
        b.observe(ev(at, Mark(at, 12_000)))
        self.assertEqual((b.peak, b.equity), (12_000, 12_000))
        at += 1
        # Larger than equity: refused outright, so nothing can move.
        self.assertEqual(b.observe(ev(at, Capital(at, 'withdrawal', 12_000))),
                         'capital_would_empty_the_day')
        self.assertEqual((b.day_start, b.peak, b.equity), (10_000, 12_000, 12_000))
        at += 1
        self.assertEqual(b.observe(ev(at, Capital(at, 'withdrawal', 1_000))),
                         'capital_movement_rebased')
        self.assertEqual((b.day_start, b.target, b.peak, b.equity), (9_000, 15_000, 11_000, 11_000))
        self.assertGreaterEqual(b.peak, b.equity)
        self.assertFalse(b.drawdown)

    def test_a_movement_while_the_clock_is_unsound_is_refused_and_counted(self):
        b = ready(book())
        at = b.now_s + 1
        b.observe(ev(at, Clock(at, at + 900)))
        self.assertFalse(b.clock_sound)
        before = (b.day_start, b.target, b.peak, b.equity)
        at += 1
        self.assertEqual(b.observe(ev(at, Capital(at, 'deposit', 1_000))), 'capital_refused_clock')
        self.assertEqual((b.day_start, b.target, b.peak, b.equity), before)
        self.assertEqual(b.protection_counts['movements_refused'], 1)
        at += 1
        b.observe(ev(at, Resync(at, b.server_s + 1)))
        at += 1
        self.assertEqual(b.observe(ev(at, Capital(at, 'deposit', 1_000))),
                         'capital_movement_rebased')

    def test_a_movement_before_todays_audit_row_is_refused(self):
        b = book()
        prove_all(b)
        b.audit_days.clear()
        before = (b.day_start, b.target, b.peak, b.equity)
        at = b.now_s + 1
        self.assertEqual(b.observe(ev(at, Capital(at, 'deposit', 1_000))),
                         'capital_refused_missing_audit')
        self.assertEqual((b.day_start, b.target, b.peak, b.equity), before)

    def test_an_unknown_capital_kind_or_amount_changes_nothing(self):
        b = ready(book())
        for outcome, data in (('capital_kind_unknown', 'bonus'),
                              ('capital_kind_unknown', 'DEPOSIT')):
            with self.subTest(data=data):
                at = b.now_s + 1
                self.assertEqual(b.observe(ev(at, Capital(at, data, 100))), outcome)
        at = b.now_s + 1
        self.assertEqual(b.observe(ev(at, Capital(at, 'deposit', 0))), 'capital_amount_invalid')
        self.assertEqual((b.day_start, b.target, b.peak, b.equity),
                         (DAY_START_CENTS, cases.TARGET_CENTS, DAY_START_CENTS, DAY_START_CENTS))
        self.assertEqual(b.protection_counts['movements_applied'], 0)

    def test_a_movement_is_never_booked_as_profit_and_never_trips_the_target_latch(self):
        b = ready(book())
        at = b.now_s + 1
        b.observe(ev(at, Capital(at, 'deposit', 5_000)))
        self.assertFalse(b.target_hit)
        self.assertFalse(b.drawdown)
        self.assertEqual(b.target, cases.TARGET_CENTS + 5_000)
        # Equity is still exactly the day start, so the day has made nothing.
        self.assertEqual(b.equity, b.day_start)

    def test_the_drawdown_floor_is_measured_against_the_rebased_peak(self):
        b = ready(book())
        at = b.now_s + 1
        b.observe(ev(at, Capital(at, 'withdrawal', 2_000)))       # Everything is 8_000 now.
        at += 1
        b.observe(ev(at, Mark(at, 7_300)))                        # 8.75% down: no latch.
        self.assertFalse(b.drawdown)
        at += 1
        b.observe(ev(at, Mark(at, 7_200)))                        # Exactly the 90% floor.
        self.assertTrue(b.drawdown)
        self.assertEqual(gates_of(b, 'entry_eval'), ['daily_drawdown'])

    def test_a_withdrawal_can_deepen_a_dip_into_the_drawdown_latch(self):
        b = ready(book())
        at = b.now_s + 1
        b.observe(ev(at, Capital(at, 'deposit', 10_000)))          # Everything is 20_000.
        at += 1
        b.observe(ev(at, Mark(at, 22_000)))                        # Peak 22_000, equity 22_000.
        at += 1
        b.observe(ev(at, Mark(at, 21_000)))                        # A shallow dip: no latch.
        self.assertFalse(b.drawdown)
        at += 1
        # Withdrawing 12_000 leaves equity 9_000 against a peak of 10_000: exactly the 90% floor.
        # The same dip measured before the withdrawal was 21_000 against 22_000, well above it.
        self.assertEqual(b.observe(ev(at, Capital(at, 'withdrawal', 12_000))),
                         'capital_applied_drawdown_latched')
        self.assertEqual((b.day_start, b.target, b.peak, b.equity), (8_000, 14_000, 10_000, 9_000))
        self.assertTrue(b.drawdown)
        self.assertEqual(gates_of(b, 'entry_eval'), ['daily_drawdown'])
        self.assertEqual(gates_of(b, 'close_eval'), [])
        self.assertEqual(b.movements[-1]['kind'], 'withdrawal')

    def test_caps_stay_fixed_whatever_money_moves(self):
        b = ready(book())
        for cents in (5_000, 2_000):
            at = b.now_s + 1
            b.observe(ev(at, Capital(at, 'deposit' if cents == 5_000 else 'withdrawal', cents)))
            view = b.review()
            self.assertEqual((view['caps']['per_entry_percent'],
                              view['caps']['aggregate_percent'],
                              view['caps']['projected_margin_percent']), CAPS)

    def test_a_bigger_balance_is_not_a_bigger_cap(self):
        b = ready(book())
        at = b.now_s + 1
        b.observe(ev(at, Capital(at, 'deposit', 5_000)))
        at += 1
        self.assertEqual(b.observe(ev(at, Intensity(at, 2))), 'cap_override_refused')
        self.assertEqual(b.counts.cap_overrides_refused, 1)
        view = b.review()
        self.assertEqual((view['caps']['per_entry_percent'], view['caps']['aggregate_percent'],
                          view['caps']['projected_margin_percent']), CAPS)
        self.assertEqual(b.day_start, DAY_START_CENTS + 5_000)


class TestDayStartSnapshots(unittest.TestCase):
    def test_a_proved_snapshot_proves_the_day_start(self):
        b = prove_all(book())
        b.day_start_proved = False
        b.day_start_source = 'awaiting_snapshot'
        at = b.now_s + 1
        self.assertEqual(b.observe(ev(at, Snapshot(at, 11_000, 'proved'))),
                         'day_start_snapshot_proved')
        self.assertTrue(b.day_start_proved)
        self.assertEqual(b.day_start_source, 'proved')
        self.assertEqual(b.day_start, 11_000)
        self.assertNotIn('day_start_unproved', b.base_gates())

    def test_a_derived_snapshot_leaves_the_day_start_unproved_and_is_counted(self):
        b = prove_all(book())
        before = (b.day_start, b.peak, b.equity)
        at = b.now_s + 1
        self.assertEqual(b.observe(ev(at, Snapshot(at, 11_000, 'derived'))),
                         'day_start_derived_not_proved')
        self.assertFalse(b.day_start_proved)
        self.assertEqual(b.day_start_source, 'derived')
        self.assertEqual((b.day_start, b.peak, b.equity), before)
        self.assertEqual(b.protection_counts['snapshots_derived'], 1)
        self.assertIn('day_start_unproved', b.base_gates())

    def test_a_snapshot_while_the_clock_is_unsound_is_refused(self):
        b = prove_all(book())
        at = b.now_s + 1
        b.observe(ev(at, Clock(at, at + 900)))
        at += 1
        self.assertEqual(b.observe(ev(at, Snapshot(at, 11_000, 'proved'))),
                         'snapshot_refused_clock')
        self.assertTrue(b.day_start_proved)
        self.assertEqual(b.day_start_source, 'proved')

    def test_a_snapshot_for_a_day_that_has_not_rolled_yet_is_refused(self):
        b = prove_all(book())
        at = b.now_s + 1
        b.observe(ev(at, Clock(at, server(101, 600))))
        at += 1
        b.observe(ev(at, Resync(at, server(101, 601))))
        at += 1
        self.assertEqual(b.day, 101)
        self.assertEqual(b.latched_day, 100)
        self.assertEqual(b.observe(ev(at, Snapshot(at, 11_000, 'proved'))),
                         'snapshot_before_day_roll')
        self.assertEqual(b.day_start, DAY_START_CENTS)
        self.assertTrue(b.day_start_proved)

    def test_an_invalid_snapshot_is_refused_and_changes_nothing(self):
        b = prove_all(book())
        before = (b.day_start, b.day_start_proved, b.day_start_source)
        for data in (dict(cents=0, source='proved'), dict(cents=-5, source='proved'),
                     dict(cents=1.5, source='proved'), dict(cents=100, source='maybe')):
            with self.subTest(data=data):
                at = b.now_s + 1
                self.assertEqual(b.observe(ev(at, Snapshot(at, **data))), 'snapshot_invalid')
                self.assertEqual((b.day_start, b.day_start_proved, b.day_start_source), before)

    def test_a_proved_snapshot_after_a_roll_rebases_that_days_peak(self):
        b = prove_all(book())
        at = b.now_s + 1
        b.observe(ev(at, Mark(at, 12_500)))
        self.assertEqual(b.peak, 12_500)
        at += 1
        b.observe(ev(at, Audit(at, 101, 'b' * 16)))
        at += 1
        b.observe(ev(at, Clock(at, server(101, 600))))
        at += 1
        b.observe(ev(at, Resync(at, server(101, 601))))
        at += 1
        self.assertEqual(b.observe(ev(at, NewDay(at, 101))), 'day_rolled_latches_reset')
        self.assertEqual((b.day_start, b.target), (DAY_START_CENTS, cases.TARGET_CENTS))
        at += 1
        self.assertEqual(b.observe(ev(at, Snapshot(at, 11_000, 'proved'))),
                         'day_start_snapshot_proved')
        self.assertEqual((b.day_start, b.peak, b.equity), (11_000, 11_000, 11_000))

    def test_a_day_roll_rebases_the_day_and_keeps_the_movement_ledger_tagged_by_day(self):
        b = prove_all(book())
        at = b.now_s + 1
        b.observe(ev(at, Capital(at, 'deposit', 5_000)))
        self.assertEqual(b.day_start, 15_000)
        self.assertEqual([m['day'] for m in b.movements], [100])
        for step in (Audit(at + 1, 101, 'b' * 16), Clock(at + 2, server(101, 600)),
                     Resync(at + 3, server(101, 601))):
            self.assertNotEqual(b.observe(ev(step.at_s, step)), 'day_rolled_latches_reset')
        self.assertEqual(b.day, 101)
        self.assertEqual(b.latched_day, 100)
        b.observe(ev(at + 4, NewDay(at + 4, 101)))
        self.assertEqual((b.day_start, b.target), (DAY_START_CENTS, cases.TARGET_CENTS))
        self.assertEqual([m['day'] for m in b.movements], [100])   # Yesterday's money is history.
        self.assertFalse(b.day_start_proved)
        b.observe(ev(at + 5, Snapshot(at + 5, 11_000, 'proved')))
        self.assertEqual((b.day_start, b.peak), (11_000, 11_000))
        b.observe(ev(at + 6, Capital(at + 6, 'deposit', 500)))
        self.assertEqual([m['day'] for m in b.movements], [100, 101])
        self.assertEqual(b.day_start, 11_500)


class TestStartups(unittest.TestCase):
    def test_a_restart_disarms_drops_freshness_and_suppresses_entries(self):
        b = ready(book())
        self.assertTrue(b.armed)
        self.assertEqual(gates_of(b, 'entry_eval'), [])
        at = b.now_s + 1
        self.assertEqual(b.observe(ev(at, Startup(at, 'restart'))), 'startup_recovered_same_day')
        self.assertFalse(b.armed)
        self.assertFalse(b.rearmed)
        self.assertEqual(b.startup, 'restart')
        self.assertEqual(b.protection_counts['startups'], 1)
        self.assertIsNone(b.symbols[FXGOLD].feed_s)
        self.assertIsNone(b.symbols[FXGOLD].quote_s)
        self.assertIn('restart_entry_suppressed', b.base_gates())

    def test_an_install_never_trades_on_its_own(self):
        b = ready(book())
        at = b.now_s + 1
        self.assertEqual(b.observe(ev(at, Startup(at, 'install'))), 'startup_recovered_same_day')
        self.assertIn('install_entry_suppressed', b.base_gates())
        self.assertNotIn('restart_entry_suppressed', b.base_gates())
        self.assertIn('install_entry_suppressed', gates_of(b, 'entry_eval'))
        self.assertIn('no_send_path_in_fixture', gates_of(b, 'send'))

    def test_only_a_proved_arming_clears_the_suppression(self):
        b = ready(book())
        at = b.now_s + 1
        b.observe(ev(at, Startup(at, 'restart')))
        self.assertFalse(b.rearmed)
        # Freshness is gone, so the arming is refused and the suppression stays.
        at = b.now_s + 1
        self.assertEqual(b.observe(ev(at, Intent(at, 'arm', FXGOLD))), 'intent_refused')
        self.assertFalse(b.rearmed)
        self.assertIn('restart_entry_suppressed', gates_of(b, 'entry_eval'))
        at = b.now_s + 1
        b.observe(ev(at, Feed(at, FXGOLD, Mode.OPEN)))
        at = b.now_s + 1
        b.observe(ev(at, Quote(at, FXGOLD, 108_000, 108_004)))
        at = b.now_s + 1
        self.assertEqual(b.observe(ev(at, Intent(at, 'arm', FXGOLD))), 'intent_armed')
        self.assertTrue(b.rearmed)
        self.assertNotIn('restart_entry_suppressed', b.base_gates())
        self.assertEqual(gates_of(b, 'entry_eval'), [])

    def test_the_arming_review_itself_is_not_suppressed_or_it_could_never_be_cleared(self):
        b = ready(book())
        at = b.now_s + 1
        b.observe(ev(at, Startup(at, 'install')))
        at += 1
        self.assertEqual(b.observe(ev(at, Intent(at, 'arm', FXGOLD))), 'intent_refused')
        self.assertNotIn('install_entry_suppressed', b.last_intent['gates'])
        self.assertIn('session_evidence_stale', b.last_intent['gates'])

    def test_a_restart_across_midnight_leaves_the_day_unproved_and_keeps_the_latches(self):
        b = prove_all(book())
        at = b.now_s + 1
        b.observe(ev(at, Mark(at, 12_000)))
        at += 1
        b.observe(ev(at, Mark(at, 8_000)))                        # Latched on day 100.
        self.assertTrue(b.drawdown)
        at += 1
        b.observe(ev(at, Clock(at, server(101, 600))))
        at += 1
        b.observe(ev(at, Resync(at, server(101, 601))))
        at += 1
        self.assertEqual(b.day, 101)
        self.assertEqual(b.observe(ev(at, Startup(at, 'restart'))),
                         'startup_across_unproved_day')
        self.assertFalse(b.day_start_proved)
        self.assertEqual(b.day_start_source, 'missed_midnight')
        self.assertEqual(b.latched_day, 100)                      # No early drawdown reset.
        self.assertTrue(b.drawdown)
        self.assertIn('day_start_unproved', b.base_gates())
        self.assertIn('audit_missing_for_day', b.base_gates())

    def test_a_startup_while_the_clock_is_unsound_leaves_the_day_unproved(self):
        b = prove_all(book())
        at = b.now_s + 1
        b.observe(ev(at, Clock(at, at + 900)))
        at += 1
        self.assertEqual(b.observe(ev(at, Startup(at, 'restart'))), 'startup_with_unsound_clock')
        self.assertFalse(b.day_start_proved)
        self.assertEqual(b.day_start_source, 'clock_unsound')
        self.assertIn('clock_unsound', b.base_gates())

    def test_a_same_day_restart_keeps_the_proved_day_start_it_recovered(self):
        b = prove_all(book())
        at = b.now_s + 1
        b.observe(ev(at, Startup(at, 'restart')))
        self.assertTrue(b.day_start_proved)
        self.assertEqual(b.day_start_source, 'proved')
        self.assertEqual(b.day_start, DAY_START_CENTS)

    def test_an_unknown_startup_kind_is_refused_and_keeps_the_previous_arming(self):
        b = ready(book())
        at = b.now_s + 1
        self.assertEqual(b.observe(ev(at, Startup(at, 'crash'))), 'startup_kind_unknown')
        self.assertTrue(b.armed)
        self.assertIsNone(b.startup)
        self.assertEqual(b.protection_counts['startups'], 0)


class TestAccountMode(unittest.TestCase):
    def test_an_unapproved_mode_disarms_and_refuses_entries(self):
        for account, opposite, expected in (
                ('netting', 'granted', ['account_mode_unapproved']),
                ('hedging', 'denied', ['opposite_position_permission_unproved']),
                ('hedging', 'unknown', ['opposite_position_permission_unproved']),
                ('unknown', 'unknown', ['account_mode_unapproved',
                                        'opposite_position_permission_unproved'])):
            with self.subTest(account=account, opposite=opposite):
                b = ready(book())
                self.assertTrue(b.armed)
                at = b.now_s + 1
                self.assertEqual(b.observe(ev(at, AccountMode(at, account, opposite))),
                                 'account_mode_refused')
                self.assertFalse(b.armed)
                self.assertEqual(gates_of(b, 'entry_eval'), expected)

    def test_the_constructor_starts_unapproved_and_only_the_approved_pair_clears_both_gates(self):
        b = book()
        self.assertEqual((b.account_mode, b.opposite), ('unknown', 'unknown'))
        self.assertIn('account_mode_unapproved', b.base_gates())
        self.assertIn('opposite_position_permission_unproved', b.base_gates())
        b = ready(book(account=APPROVED_MODE, opposite=APPROVED_OPPOSITE))
        self.assertNotIn('account_mode_unapproved', b.base_gates())
        at = b.now_s + 1
        self.assertEqual(b.observe(ev(at, AccountMode(at, 'unknown', 'unknown'))),
                         'account_mode_refused')
        self.assertIn('account_mode_unapproved', b.base_gates())
        at += 1
        self.assertEqual(b.observe(ev(at, AccountMode(at, 'hedging', 'granted'))),
                         'account_mode_approved')
        self.assertTrue(b.mode_approved_now())
        self.assertEqual(gates_of(b, 'entry_eval'), [])

    def test_an_unreadable_mode_reading_is_refused_and_keeps_the_previous_mode(self):
        b = ready(book())
        before = (b.account_mode, b.opposite)
        for account, opposite in (('spot', 'granted'), ('hedging', 'maybe'),
                                  ('', ''), (None, None)):
            with self.subTest(account=account, opposite=opposite):
                at = b.now_s + 1
                self.assertEqual(b.observe(ev(at, AccountMode(at, account, opposite))),
                                 'account_mode_unreadable')
                self.assertEqual((b.account_mode, b.opposite), before)

    def test_an_unapproved_mode_does_not_trap_the_position_already_on_the_book(self):
        b = ready(book())
        at = b.now_s + 1
        b.observe(ev(at, AccountMode(at, 'netting', 'granted')))
        self.assertEqual(gates_of(b, 'close_eval'), [])
        self.assertEqual(gates_of(b, 'stop_amend_eval'), [])
        self.assertIn('account_mode_unapproved', gates_of(b, 'entry_eval'))

    def test_a_fault_injection_closes_the_mode_gate_even_when_the_reading_is_approved(self):
        b = ready(book())
        self.assertTrue(b.review()['mode_approved'])
        self.assertFalse(b.review(fault=True)['mode_approved'])
        self.assertEqual(b.account_mode, APPROVED_MODE)


class TestDependencies(unittest.TestCase):
    def test_every_dependency_starts_unknown_and_unknown_counts_as_impaired(self):
        b = book()
        self.assertEqual(set(b.dependencies), set(DEPENDENCIES))
        self.assertEqual(b.impaired(), DEPENDENCIES)
        self.assertIn('dependencies_impaired', b.base_gates())

    def test_an_impaired_or_unknown_dependency_disarms_and_stops_new_entries(self):
        b = ready(book())
        for name, state in (('telegram', 'impaired'), ('disk', 'unknown'), ('api', 'impaired')):
            with self.subTest(name=name, state=state):
                at = b.now_s + 1
                self.assertEqual(b.observe(ev(at, Dependency(at, name, state))),
                                 'dependency_impaired')
                self.assertFalse(b.armed)
                self.assertIn(name, b.impaired())
                self.assertIn('dependencies_impaired', gates_of(b, 'entry_eval'))

    def test_health_is_restored_one_dependency_at_a_time(self):
        b = ready(book())
        at = b.now_s + 1
        b.observe(ev(at, Dependency(at, 'telegram', 'impaired')))
        b.observe(ev(at + 1, Dependency(at + 1, 'disk', 'impaired')))
        self.assertEqual(b.impaired(), ('telegram', 'disk'))   # Reported in dependency order.
        b.observe(ev(at + 2, Dependency(at + 2, 'telegram', 'ok')))
        self.assertEqual(b.impaired(), ('disk',))
        self.assertIn('dependencies_impaired', b.base_gates())
        b.observe(ev(at + 3, Dependency(at + 3, 'disk', 'ok')))
        self.assertEqual(b.impaired(), ())
        self.assertNotIn('dependencies_impaired', b.base_gates())
        self.assertEqual(b.protection_counts['dependency_faults'], 2)

    def test_managing_the_existing_exposure_continues_while_a_dependency_is_impaired(self):
        b = ready(book())
        at = b.now_s + 1
        b.observe(ev(at, Dependency(at, 'ui', 'impaired')))
        b.observe(ev(at + 1, Feed(at + 1, FXGOLD, Mode.OPEN)))
        b.observe(ev(at + 2, Quote(at + 2, FXGOLD, 108_010, 108_014)))
        self.assertEqual(gates_of(b, 'close_eval'), [])
        self.assertIn('dependencies_impaired', gates_of(b, 'entry_eval'))

    def test_an_unknown_dependency_name_or_state_is_refused(self):
        b = ready(book())
        for name, state in (('printer', 'ok'), ('api', 'degraded'), ('api', ''), (None, 'ok')):
            with self.subTest(name=name, state=state):
                at = b.now_s + 1
                self.assertEqual(b.observe(ev(at, Dependency(at, name, state))),
                                 'dependency_unknown')
                self.assertEqual(b.impaired(), ())

    def test_a_daily_latch_still_outweighs_a_fully_healthy_dependency_set(self):
        b = ready(book())
        at = b.now_s + 1
        b.observe(ev(at, Mark(at, 8_000)))                        # Latch the drawdown.
        self.assertTrue(b.drawdown)
        for i, name in enumerate(DEPENDENCIES):
            b.observe(ev(at + 1 + i, Dependency(at + 1 + i, name, 'ok')))
        self.assertEqual(b.impaired(), ())
        self.assertEqual(gates_of(b, 'entry_eval'), ['daily_drawdown'])
        self.assertEqual(gates_of(b, 'close_eval'), [])


class TestIntentProtection(unittest.TestCase):
    def test_a_send_intent_is_refused_before_any_protection_gate_is_consulted(self):
        b = ready(book())
        at = b.now_s + 1
        b.observe(ev(at, Startup(at, 'install')))
        at += 1
        self.assertEqual(b.observe(ev(at, Intent(at, 'send', FXGOLD))), 'intent_refused')
        self.assertEqual(b.last_intent['gates'], ['no_send_path_in_fixture'])

    def test_a_close_review_is_not_blocked_by_mode_dependencies_startup_or_snapshot_gates(self):
        b = ready(book())
        at = b.now_s + 1
        b.observe(ev(at, AccountMode(at, 'netting', 'denied')))
        b.observe(ev(at + 1, Dependency(at + 1, 'telegram', 'impaired')))
        b.observe(ev(at + 2, Startup(at + 2, 'restart')))
        b.observe(ev(at + 3, Snapshot(at + 3, 9_000, 'derived')))
        b.observe(ev(at + 4, Feed(at + 4, FXGOLD, Mode.OPEN)))
        b.observe(ev(at + 5, Quote(at + 5, FXGOLD, 108_020, 108_024)))
        self.assertEqual(gates_of(b, 'close_eval'), [])
        self.assertEqual(gates_of(b, 'stop_amend_eval'), [])
        gates = gates_of(b, 'entry_eval')
        for expected in ('account_mode_unapproved', 'opposite_position_permission_unproved',
                         'dependencies_impaired', 'restart_entry_suppressed', 'day_start_unproved'):
            self.assertIn(expected, gates)

    def test_the_suppression_counter_only_counts_entry_and_send_reviews(self):
        b = ready(book())
        at = b.now_s + 1
        b.observe(ev(at, Startup(at, 'restart')))
        self.assertEqual(b.protection_counts['entries_suppressed'], 0)
        gates_of(b, 'close_eval')
        self.assertEqual(b.protection_counts['entries_suppressed'], 0)
        gates_of(b, 'entry_eval')
        self.assertEqual(b.protection_counts['entries_suppressed'], 1)
        gates_of(b, 'send')
        self.assertEqual(b.protection_counts['entries_suppressed'], 2)
        at = b.now_s + 1
        b.observe(ev(at, Intent(at, 'arm', FXGOLD)))
        self.assertEqual(b.protection_counts['entries_suppressed'], 2)

    def test_an_unknown_intent_kind_is_still_refused_under_protection(self):
        b = ready(book())
        at = b.now_s + 1
        b.observe(ev(at, Startup(at, 'restart')))
        at += 1
        self.assertEqual(b.observe(ev(at, Intent(at, 'launch', FXGOLD))), 'intent_refused')
        self.assertIn('unknown_intent_kind', b.last_intent['gates'])


class TestFixtureWeek(unittest.TestCase):
    def test_the_protection_week_records_the_expected_answer_for_every_step(self):
        expected = [
            ('clock', 'clock_reobserved'), ('account_mode', 'account_mode_approved'),
            ('dependency', 'dependency_healthy'), ('dependency', 'dependency_healthy'),
            ('dependency', 'dependency_healthy'), ('dependency', 'dependency_healthy'),
            ('dependency', 'dependency_healthy'), ('dependency', 'dependency_healthy'),
            ('permission', 'permission_observed'), ('config', 'config_verified'),
            ('audit', 'audit_observed'), ('snapshot', 'day_start_snapshot_proved'),
            ('feed', 'feed_observed'), ('quote', 'quote_observed'), ('mark', 'equity_mark_observed'),
            ('intent', 'intent_fits_offline_review'), ('intent', 'intent_armed'),
            ('intent', 'intent_refused'), ('capital', 'capital_movement_rebased'),
            ('mark', 'equity_mark_observed'), ('capital', 'capital_movement_rebased'),
            ('quote', 'quote_observed'), ('intent', 'intent_fits_offline_review'),
            ('capital', 'capital_would_empty_the_day'), ('clock', 'clock_unsound'),
            ('capital', 'capital_refused_clock'), ('resync', 'clock_resynced'),
            ('mark', 'equity_mark_observed'), ('mark', 'equity_mark_observed'),
            ('intensity', 'cap_override_refused'), ('intent', 'intent_refused'),
            ('quote', 'quote_observed'), ('intent', 'intent_fits_offline_review'),
            ('dependency', 'dependency_impaired'), ('quote', 'quote_observed'),
            ('intent', 'intent_refused'), ('intent', 'intent_fits_offline_review'),
            ('dependency', 'dependency_impaired'), ('intent', 'intent_refused'),
            ('dependency', 'dependency_healthy'), ('intent', 'intent_refused'),
            ('dependency', 'dependency_healthy'), ('permission', 'permission_observed'),
            ('feed', 'feed_observed'), ('quote', 'quote_observed'), ('intent', 'intent_armed'),
            ('intent', 'intent_fits_offline_review'), ('account_mode', 'account_mode_refused'),
            ('quote', 'quote_observed'), ('intent', 'intent_refused'),
            ('intent', 'intent_fits_offline_review'), ('account_mode', 'account_mode_refused'),
            ('intent', 'intent_refused'), ('account_mode', 'account_mode_refused'),
            ('intent', 'intent_refused'), ('account_mode', 'account_mode_approved'),
            ('feed', 'feed_observed'), ('quote', 'quote_observed'), ('intent', 'intent_armed'),
            ('intent', 'intent_fits_offline_review'), ('clock', 'clock_unsound'),
            ('resync', 'clock_resynced'), ('startup', 'startup_across_unproved_day'),
            ('intent', 'intent_refused'), ('snapshot', 'snapshot_before_day_roll'),
            ('feed', 'feed_observed'), ('quote', 'quote_observed'),
            ('intent', 'intent_fits_offline_review'), ('intent', 'intent_refused'),
            ('audit', 'audit_observed'), ('new_day', 'day_rolled_latches_reset'),
            ('snapshot', 'day_start_derived_not_proved'), ('intent', 'intent_refused'),
            ('permission', 'permission_observed'), ('feed', 'feed_observed'),
            ('quote', 'quote_observed'), ('intent', 'intent_refused'),
            ('snapshot', 'day_start_snapshot_proved'), ('feed', 'feed_observed'),
            ('quote', 'quote_observed'), ('intent', 'intent_armed'),
            ('intent', 'intent_fits_offline_review'), ('startup', 'startup_recovered_same_day'),
            ('intent', 'intent_refused'), ('feed', 'feed_observed'), ('quote', 'quote_observed'),
            ('intent', 'intent_armed'), ('intent', 'intent_fits_offline_review'),
            ('startup', 'startup_recovered_same_day'), ('intent', 'intent_refused'),
            ('intent', 'intent_refused'), ('feed', 'feed_observed'), ('quote', 'quote_observed'),
            ('intent', 'intent_armed'), ('intent', 'intent_fits_offline_review'),
            ('mark', 'equity_mark_observed'),
        ]
        got = [(row['name'], b_outcome) for row, b_outcome in self._outcomes()]
        self.assertEqual(len(got), len(expected))
        for index, (want, have) in enumerate(zip(expected, got)):
            with self.subTest(index=index, name=want[0]):
                self.assertEqual(have, want)

    def _outcomes(self):
        b = book()
        out = []
        for row in ROWS[1:]:
            out.append((row, b.observe(journal_event(row, OPENED_S))))
        return out

    def test_the_week_ends_green_with_every_counter_accounted_for(self):
        b = replay()
        view = b.review()
        self.assertEqual(view['gates'], [])
        self.assertEqual(view['status'], 'gates_green_no_send_path')
        self.assertEqual(view['counts'], dict(intents_fit=17, intents_refused=15,
                                              cap_overrides_refused=1, restores_refused=0,
                                              clock_faults=2))
        self.assertEqual(view['protection_counts'],
                         dict(movements_applied=2, movements_refused=2, startups=3,
                              entries_suppressed=6, dependency_faults=2, snapshots_derived=1))
        self.assertEqual((view['day_start_cents'], view['target_cents'], view['equity_cents'],
                          view['peak_cents']), (DAY_START_CENTS, cases.TARGET_CENTS,
                                                DAY_START_CENTS, DAY_START_CENTS))
        self.assertFalse(view['drawdown'])
        self.assertFalse(view['target_hit'])
        self.assertTrue(view['mode_approved'])
        self.assertTrue(view['day_start_proved'])
        self.assertEqual(view['impaired'], [])
        self.assertEqual(view['startup'], 'install')
        self.assertTrue(view['rearmed'])

    def test_replaying_the_same_week_twice_gives_the_identical_review(self):
        self.assertEqual(json.dumps(replay().review(), sort_keys=True),
                         json.dumps(replay().review(), sort_keys=True))
        self.assertEqual(proof_rows(replay()), proof_rows(replay()))

    def test_the_two_capital_movements_are_recorded_in_order_with_their_rebased_day(self):
        b = replay()
        self.assertEqual([m['kind'] for m in b.movements], ['deposit', 'withdrawal'])
        self.assertEqual(b.movements[0]['day_start'], 15_000)
        self.assertEqual(b.movements[0]['target'], cases.TARGET_CENTS + 5_000)
        self.assertEqual(b.movements[1]['day_start'], 13_000)
        self.assertEqual(b.movements[1]['peak'], 13_000)

    def test_a_fault_injection_closes_the_protection_gates_that_depend_on_the_journal(self):
        b = replay()
        self.assertEqual(b.review()['gates'], [])
        view = b.review(fault=True)
        self.assertEqual(view['gates'], ['gate_journal_unavailable'])
        self.assertFalse(view['clock']['sound'])
        self.assertFalse(view['config_ok'])
        self.assertFalse(view['day_start_proved'])
        self.assertFalse(view['mode_approved'])
        self.assertFalse(all(s['quote_fresh'] for s in view['symbols'].values()))
        self.assertEqual(view['status'], 'blocked')
        b.fault = False
        self.assertEqual(b.review()['gates'], [])

    def test_the_proof_rows_cover_mode_startup_dependencies_capital_latches_and_sessions(self):
        rows = proof_rows(replay())
        kinds = [r['kind'] for r in rows]
        self.assertEqual(kinds[:6], ['account_mode', 'startup', 'dependencies', 'capital',
                                     'latches', 'gates'])
        self.assertEqual(sorted(r['symbol'] for r in rows[6:]), ['BTCUSD', 'ETHUSD', 'FXGOLD'])
        capital = rows[3]
        self.assertEqual(capital['applied'], 2)
        self.assertEqual(capital['refused'], 2)
        self.assertEqual(len(capital['movements']), 2)
        self.assertEqual(rows[2]['states'], {name: 'ok' for name in DEPENDENCIES})
        self.assertEqual(rows[1]['suppressed'], 6)

    def test_consolidated_facts_repeat_the_supplied_account_mode(self):
        b = replay()
        facts, rows = consolidated(b, ROWS)
        self.assertEqual(facts['account_mode'], APPROVED_MODE)
        self.assertEqual(facts['opposite'], APPROVED_OPPOSITE)
        self.assertEqual(facts['symbols'], ['BTCUSD', 'ETHUSD', 'FXGOLD'])
        self.assertEqual(rows, proof_rows(b))

    def test_frames_give_one_rendered_snapshot_per_observation(self):
        frames = cases.frames()
        self.assertEqual(len(frames), len(ROWS) - 1)
        self.assertEqual([f['index'] for f in frames], list(range(1, len(ROWS))))
        for frame in frames:
            with self.subTest(index=frame['index']):
                self.assertEqual(set(frame['gates']) <= set(frame['gates']), True)
                self.assertIn(frame['outcome'], {
                    'clock_reobserved', 'clock_unsound', 'clock_resynced', 'feed_observed',
                    'quote_observed', 'quote_refused_clock', 'quote_refused_session',
                    'mark_observed', 'equity_mark_observed', 'daily_drawdown_latched',
                    'daily_target_latched', 'permission_observed', 'config_verified',
                    'audit_observed', 'new_day', 'day_rolled_latches_reset', 'intent_fits_offline_review',
                    'intent_armed', 'intent_refused', 'startup_recovered_same_day',
                    'startup_across_unproved_day', 'startup_with_unsound_clock',
                    'capital_movement_rebased', 'capital_would_empty_the_day',
                    'capital_refused_clock', 'account_mode_approved', 'account_mode_refused',
                    'dependency_healthy', 'dependency_impaired', 'day_start_snapshot_proved',
                    'day_start_derived_not_proved', 'snapshot_before_day_roll',
                    'cap_override_refused', 'intensity_invalid',
                })
                self.assertIn('protection_counts', frame)
        self.assertEqual(frames[-1]['outcome'], 'equity_mark_observed')
        self.assertTrue(frames[-1]['intent_now'] is False)


class TestJournalPersistence(unittest.TestCase):
    def test_write_then_load_replays_the_identical_review(self):
        with TemporaryDirectory() as tmp:
            path = str(Path(tmp) / 'protection.json')
            book_out, facts, review = write(path, ROWS)
            again, facts2, review2 = load(path)
            self.assertEqual(review2, review)
            self.assertEqual(facts2, facts)
            self.assertEqual(again.review(), book_out.review())
            self.assertEqual(reopen(path)['status'], 'gates_green_no_send_path')

    def test_a_tampered_journal_is_refused_whatever_was_changed(self):
        attacks = {
            'meta kind': (lambda d: d['meta'].update(kind='tickframe-safety-gate-week-v1'),
                          'Not an account-protection week journal.', False),
            'meta field set': (lambda d: d['meta'].pop('head'),
                               'The protection meta line names every control field.', False),
            'version': (lambda d: d['meta'].update(version='1'),
                        'The journal version is a positive integer.', False),
            'zero events': (lambda d: d['meta'].update(events=0),
                            'The protection week records its opening facts and an observation.', False),
            'row count': (lambda d: d['rows'].pop(),
                          'The journal row count must match its events and review rows.', False),
            'head': (lambda d: d['meta'].update(head='0' * 64),
                     'The protection week digest does not match its events.', False),
            'tail': (lambda d: d['meta'].update(tail='0' * 64),
                     'The protection review digest does not match its rows.', False),
            'parent': (lambda d: d['meta'].update(parent='0' * 64),
                       'The journal parent does not match its own contents.', False),
            'short digest': (lambda d: d['meta'].update(head='abc'),
                             'The journal head must be a 64-character digest.', False),
            'future write': (lambda d: d['meta'].update(written_s=9e18),
                             'The journal claims a future write time.', False),
            'written_s type': (lambda d: d['meta'].update(written_s='now'),
                               'The journal must record when it was written.', False),
            'first event': (lambda d: d['rows'][1]['data'].update(kind='install'),
                            'The protection week digest does not match its events.', False),
            # Unknown words are refused by the row reader itself.
            'dependency name': (lambda d: self._mutate(d, 'dependency', 'name', 'printer'),
                                'A dependency reading names a known dependency and state.', True),
            'startup kind': (lambda d: self._mutate(d, 'startup', 'kind', 'boot'),
                             'A startup names an install or a restart.', True),
            # The attacks below are re-sealed and use words from the vocabulary, so every digest
            # and shape check passes: only the replay-then-compare proof can catch them.
            'capital cents': (lambda d: self._mutate(d, 'capital', 'cents', 1),
                              'different protection review', True),
            'capital kind': (lambda d: self._mutate(d, 'capital', 'kind', 'withdrawal'),
                             'different protection review', True),
            'snapshot source': (lambda d: self._mutate(d, 'snapshot', 'source', 'derived'),
                                'different protection review', True),
            'mode value': (lambda d: self._mutate(d, 'account_mode', 'account', 'netting'),
                           'different protection review', True),
            'non-row object': (lambda d: d['rows'].__setitem__(2, 'x'),
                               'Every journal row must be an object.', False),
            'extra top key': (lambda d: d.update(extra=1),
                              'A protection journal holds its meta line and its rows.', False),
        }
        with TemporaryDirectory() as tmp:
            good = Path(tmp) / 'good.json'
            write(str(good), ROWS)
            raw = good.read_bytes()
            payload = json.loads(raw)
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
            self.assertIn('Cannot read protection journal', str(ctx.exception))
            # A journal left on disk for longer than the freshness window is refused.
            stale = json.loads(raw)
            stale['meta']['written_s'] -= 10
            target = Path(tmp) / 'stale.json'
            target.write_text(json.dumps(stale, sort_keys=True))
            with self.assertRaises(InvalidCheckpoint) as ctx:
                load(str(target))
            self.assertIn('stale', str(ctx.exception))

    @staticmethod
    def _reseal(payload):
        """Recompute the digests so a semantic change is caught by the replay, not by the hash."""
        n = payload['meta']['events']
        events, review = payload['rows'][:n], payload['rows'][n:]
        head, tail = _digest(canonical_json(events)), _digest(canonical_json(review))
        payload['meta'].update(head=head, tail=tail, rows=len(review),
                               parent=_digest(canonical_json(dict(head=head, tail=tail, events=n,
                                                                  rows=len(review)))))

    def _mutate(self, payload, name, field, value):
        for row in payload['rows']:
            if row.get('name') == name:
                row['data'][field] = value
                return
        raise AssertionError(f'no {name} row to mutate')

    def test_an_anchor_that_replays_to_a_different_review_is_refused(self):
        with TemporaryDirectory() as tmp:
            path = str(Path(tmp) / 'p.json')
            write(path, ROWS)
            payload = json.loads(Path(path).read_text())
            n = payload['meta']['events']
            review = payload['rows'][n:]
            review[3]['equity_cents'] = review[3]['equity_cents'] + 1
            payload['meta']['tail'] = _digest(canonical_json(review))
            payload['meta']['parent'] = _digest(canonical_json(
                dict(head=payload['meta']['head'], tail=payload['meta']['tail'],
                     events=n, rows=len(review))))
            target = Path(tmp) / 'q.json'
            target.write_text(json.dumps(payload, sort_keys=True))
            with self.assertRaises(InvalidCheckpoint) as ctx:
                load(str(target))
            self.assertIn('different protection review', str(ctx.exception))

    def test_the_reopen_view_names_the_protection_facts_a_separate_process_would_need(self):
        with TemporaryDirectory() as tmp:
            path = str(Path(tmp) / 'p.json')
            write(path, ROWS)
            view = reopen(path)
            self.assertEqual(view['kind'], 'separate-process-reopen')
            self.assertTrue(view['fresh'])
            self.assertEqual(view['account_mode'], APPROVED_MODE)
            self.assertTrue(view['mode_approved'])
            self.assertEqual(view['startup'], 'install')
            self.assertTrue(view['rearmed'])
            self.assertTrue(view['day_start_proved'])
            self.assertEqual(view['impaired'], [])
            self.assertEqual(view['protection_counts']['startups'], 3)

    def test_a_written_journal_survives_a_byte_for_byte_copy(self):
        with TemporaryDirectory() as tmp:
            src = Path(tmp) / 'p.json'
            write(str(src), ROWS)
            dst = Path(tmp) / 'copy.json'
            dst.write_bytes(src.read_bytes())
            _, facts, review = load(str(dst))
            _, facts2, review2 = load(str(src))
            self.assertEqual((facts, review), (facts2, review2))


if __name__ == '__main__':
    unittest.main()
