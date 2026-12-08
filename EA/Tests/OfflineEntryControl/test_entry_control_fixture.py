"""Expected no-send outcomes, including a closed-file weekend restart round trip."""

from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from EA.Tests.OfflineEntryControl.entry_control_fixture import (
    AccountMark, DAY_SECONDS, EntryControl, PaperBook, PaperOutcome, SCOPE,
    drawdown_reached,
)


SAT, SUN, MON = DAY_SECONDS, 2 * DAY_SECONDS, 3 * DAY_SECONDS


def mark(second, cents, *, boundary=False, verified=True, covered=True):
    return AccountMark(SCOPE, second, cents, verified, covered, boundary)


def reconciled_start(cents=1000, boundary=SAT):
    model = EntryControl()
    if not model.observe(mark(boundary, cents, boundary=True)):
        raise AssertionError("test needs a verified fictional start")
    model.reconcile_fixture(True)
    return model


class EntryControlTests(unittest.TestCase):
    def test_manual_off_and_auto_arm_are_not_trade_actions(self):
        model = reconciled_start()
        self.assertEqual(model.entry_control_vetoes(), ("not_armed",))
        self.assertTrue(model.arm_auto())
        self.assertEqual(model.entry_control_vetoes(), ())
        model.turn_off()
        self.assertEqual(model.entry_control_vetoes(), ("not_armed",))
        self.assertTrue(model.observe(mark(SAT + 1, 1100)))
        self.assertEqual(model.day.peak_cents, 1100)  # inputs still observed while OFF
        self.assertTrue(model.arm_auto())
        model.reconcile_fixture(False)
        self.assertFalse(model.arm_auto())
        self.assertIn("reconciliation_pending", model.entry_control_vetoes())
        self.assertTrue(model.observe(mark(SAT + 2, 16_000)))  # still tracks risk while OFF
        model.reconcile_fixture(True)
        self.assertFalse(model.arm_auto())
        self.assertIn("daily_target", model.entry_control_vetoes())

    def test_target_is_inclusive_and_stays_latched_after_a_pullback(self):
        model = reconciled_start()
        self.assertTrue(model.arm_auto())
        self.assertTrue(model.observe(mark(SAT + 1, 15_999)))
        self.assertEqual(model.entry_control_vetoes(), ())
        self.assertTrue(model.observe(mark(SAT + 2, 16_000)))
        self.assertEqual(model.entry_control_vetoes(), ("daily_target", "not_armed"))
        self.assertTrue(model.observe(mark(SAT + 3, 15_999)))
        self.assertFalse(model.arm_auto())
        self.assertTrue(model.day.target_latched)

    def test_drawdown_uses_peak_including_fixture_equity_changes(self):
        model = reconciled_start(cents=10_000)
        self.assertTrue(model.arm_auto())
        self.assertTrue(model.observe(mark(SAT + 1, 15_000)))
        self.assertTrue(model.observe(mark(SAT + 2, 9_001)))
        self.assertEqual(model.entry_control_vetoes(), ())
        self.assertTrue(model.observe(mark(SAT + 3, 9_000)))
        self.assertEqual(model.entry_control_vetoes(), ("daily_drawdown", "not_armed"))
        self.assertTrue(model.observe(mark(SAT + 4, 11_000)))
        self.assertFalse(model.arm_auto())
        self.assertEqual(model.day.peak_cents, 15_000)

    def test_fractional_drawdown_boundary_is_not_rounded(self):
        self.assertFalse(drawdown_reached(15_001, 9_001))
        self.assertTrue(drawdown_reached(15_001, 9_000))

    def test_weekend_restart_keeps_both_latches_until_verified_midnight(self):
        model = reconciled_start()
        self.assertTrue(model.arm_auto())
        self.assertTrue(model.observe(mark(SUN - 2, 16_000)))
        self.assertTrue(model.observe(mark(SUN - 1, 9_600)))
        model.record_gap()
        with TemporaryDirectory(prefix="tickframe-synthetic-day-") as folder:
            closed_file = Path(folder) / "day.json"
            closed_file.write_bytes(model.checkpoint())
            new_model = EntryControl.restore(closed_file.read_bytes())
        self.assertEqual(new_model.day, model.day)
        self.assertFalse(new_model.arm_auto())
        self.assertFalse(new_model.observe(mark(SUN, 10_000)))  # calendar flip alone
        self.assertFalse(new_model.observe(mark(SUN + 30, 10_000, boundary=True)))  # not midnight
        self.assertFalse(new_model.observe(mark(SUN, 10_000, boundary=True)))  # stale/backdated evidence
        self.assertEqual(new_model.day.midnight_s, SAT)
        self.assertEqual(new_model.day.peak_cents, 16_000)
        self.assertEqual(new_model.entry_control_vetoes(), (
            "daily_drawdown", "daily_target", "broker_day_unverified", "reconciliation_pending", "not_armed",
        ))
        self.assertTrue(new_model.observe(mark(MON, 1200, boundary=True)))
        self.assertEqual((new_model.day.start_cents, new_model.day.peak_cents), (1200, 1200))
        self.assertFalse(new_model.day.target_latched or new_model.day.drawdown_latched)
        self.assertFalse(new_model.arm_auto())
        new_model.reconcile_fixture(True)
        self.assertEqual(new_model.entry_control_vetoes(), ("not_armed",))
        self.assertTrue(new_model.arm_auto())

    def test_clean_checkpoint_round_trip_cannot_replay_arm_or_reconciliation(self):
        model = reconciled_start()
        self.assertTrue(model.arm_auto())
        self.assertTrue(model.observe(mark(SAT + 10, 1300)))
        recovered = EntryControl.restore(model.checkpoint())
        self.assertEqual(recovered.checkpoint(), model.checkpoint())
        recovered.reconcile_fixture(True)
        self.assertFalse(recovered.arm_auto())  # no fresh mark since restore
        self.assertTrue(recovered.observe(mark(SAT + 11, 1290)))
        self.assertFalse(recovered.arm_auto())
        recovered.reconcile_fixture(True)
        self.assertEqual(recovered.entry_control_vetoes(), ("not_armed",))
        self.assertTrue(recovered.arm_auto())

    def test_missing_high_water_coverage_is_not_replaced_with_later_equity(self):
        model = reconciled_start()
        self.assertTrue(model.observe(mark(SAT + 1, 1500)))
        model.record_gap()
        self.assertFalse(model.observe(mark(SAT + 100, 1300)))
        self.assertEqual(model.day.peak_cents, 1500)
        self.assertIn("broker_day_unverified", model.entry_control_vetoes())
        self.assertFalse(model.arm_auto())

    def test_unverified_clock_or_midday_baseline_refused(self):
        for first in (mark(SAT, 1000, boundary=True, verified=False),
                      mark(SAT, 1000, boundary=True, covered=False),
                      mark(SAT + 22 * 3600, 1000, boundary=True),
                      mark(SAT, 0, boundary=True),
                      replace(mark(SAT, 1000, boundary=True), scope="fixture-different-account")):
            with self.subTest(first=first):
                model = EntryControl()
                self.assertFalse(model.observe(first))
                self.assertFalse(model.arm_auto())
                self.assertIsNone(model.day)

    def test_bad_checkpoint_fails_closed(self):
        model = reconciled_start()
        good = model.checkpoint()
        inconsistent = json.loads(good)
        inconsistent["day"]["target_latched"] = True  # target not reached according to saved peak
        for payload in (None, b"{", b" " * 2050, good.replace(SCOPE.encode(), b"fixture-foreign"),
                        good.replace(b'"version":1', b'"version":1,"version":1'),
                        good.replace(b'"version":1', b'"version":true'),
                        json.dumps(inconsistent).encode()):
            with self.subTest(payload=str(payload)[:100]):
                recovered = EntryControl.restore(payload)
                recovered.reconcile_fixture(True)
                self.assertIsNone(recovered.day)
                self.assertFalse(recovered.arm_auto())

    def test_paper_can_record_a_win_while_off_and_a_loss_after_auto_stop(self):
        model = reconciled_start()
        book = PaperBook(1000)
        self.assertEqual(book.provenance, "PAPER / SIMULATED")
        before = model.checkpoint()
        self.assertTrue(book.record(PaperOutcome("win-off", True, 90, 8, 4, 6)))
        self.assertEqual(book.balance_cents, 1072)
        self.assertEqual(model.checkpoint(), before)
        self.assertEqual(model.entry_control_vetoes(), ("not_armed",))
        self.assertTrue(model.arm_auto())
        self.assertTrue(model.observe(mark(SAT + 1, 16_000)))
        stopped = model.checkpoint()
        self.assertTrue(book.record(PaperOutcome("loss-stopped", True, -30, 4, 3, 3)))
        self.assertEqual(book.balance_cents, 1032)
        self.assertEqual(model.checkpoint(), stopped)
        self.assertEqual(model.entry_control_vetoes(), ("daily_target", "not_armed"))
        self.assertFalse(model.arm_auto())

    def test_paper_marks_are_not_account_marks_and_missing_data_creates_no_fill(self):
        model = reconciled_start()
        book = PaperBook(1000)
        valid = PaperOutcome("paper", True, 90, 8, 4, 6)
        self.assertFalse(book.record(replace(valid, usable_fixture_data=False)))
        self.assertFalse(book.record(replace(valid, commission_cents=-1)))
        self.assertEqual(book.balance_cents, 1000)
        self.assertTrue(book.record(valid))
        self.assertFalse(book.record(valid))  # same outcome cannot double-count
        self.assertEqual(book.balance_cents, 1072)
        self.assertFalse(model.observe(valid))
        self.assertEqual(model.day.peak_cents, 1000)
        self.assertIn("broker_day_unverified", model.entry_control_vetoes())


if __name__ == "__main__":
    unittest.main()
