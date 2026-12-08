"""Closed-file restart, evidence, accounting and refusal tests for the offline lab."""

from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from EA.Tests.OfflineEntryControl.entry_control_fixture import AccountMark, DAY_SECONDS, EntryControl, SCOPE as DAY_SCOPE
from EA.Tests.OfflineRecoveryLab.recovery_ledger import (
    BookProof, Exposure, Head, IntentProof, InvalidCheckpoint, Ledger, RecoverySession, Reservation,
    canonical_json, read_checkpoint, write_checkpoint,
)


SCOPE = "fixture-recovery-usd"
AT = DAY_SECONDS - 10
FILL = Exposure(41, 901, "BTCUSD", 20_000, 48, 220, True)
INTENTS = (Reservation(41, "BTCUSD", 30_000, 78, 340), Reservation(42, "ETHUSD", 200_000, 65, 250))


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="tickframe-recovery-test-")
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "ledger.fixture.json"
        day = EntryControl()
        self.assertTrue(day.observe(AccountMark(DAY_SCOPE, 0, 1000, True, True, True)))
        self.assertTrue(day.observe(AccountMark(DAY_SCOPE, AT, 1000, True, True)))
        self.seed = Ledger(SCOPE, 10, AT, AT, 42, day.checkpoint().decode("ascii"), INTENTS)
        self.head = write_checkpoint(self.path, self.seed)
        self.session = self.reopen(at_s=AT)
        self.assertTrue(self.session.advance(AT + 1))

    def reopen(self, *, at_s=None):
        head = self.session.head if hasattr(self, "session") else self.head
        return RecoverySession(self.path, SCOPE, head, self.session.now_s if at_s is None else at_s)

    def final(self, revision, intent_id=41, **kwargs):
        fill, withdrawn = (FILL, 10_000) if intent_id == 41 else (None, 200_000)
        return replace(IntentProof(SCOPE, revision, self.session.now_s, intent_id, True,
                                   0, fill.volume_e6 if fill else 0, withdrawn, True, fill), **kwargs)

    def book(self, revision, *, ids=(), exposures=(FILL,), complete=True, at_s=None):
        return BookProof(SCOPE, revision, self.session.now_s if at_s is None else at_s, ids, exposures, complete)

    def mark(self, equity=1000, *, clock=True, coverage=True, midnight=False):
        return self.session.observe_day(AccountMark(SCOPE, self.session.now_s, equity, clock, coverage, midnight))

    def settle(self, *, verify_book=False):
        self.assertEqual(self.session.intent_proof(self.final(11)), "intent_reconciled")
        self.assertEqual(self.session.intent_proof(self.final(12, 42)), "intent_reconciled")
        if verify_book:
            self.assertEqual(self.session.book_proof(self.book(13)), "book_verified")

    def test_new_process_restores_two_intents_and_partial_floor(self):
        partial = IntentProof(SCOPE, 11, AT + 1, 41, True, 15_000, 10_000, 5_000, False)
        self.assertEqual(self.session.intent_proof(partial), "exposure_or_terminal_unconfirmed")
        self.assertEqual(self.session.off(), "off_requested")
        head = self.session.head
        run = subprocess.run([sys.executable, "-c", '''
import json, sys
from pathlib import Path
from EA.Tests.OfflineRecoveryLab.recovery_ledger import Head, RecoverySession
model = RecoverySession(Path(sys.argv[1]), sys.argv[2], Head(int(sys.argv[3]), sys.argv[4]), int(sys.argv[5]))
print(json.dumps({"ids": [r.intent_id for r in model.ledger.reservations], "reserved": model.ledger.reserved,
                  "rows": [[r.loss_cents, r.margin_cents] for r in model.ledger.reservations],
                  "floor": [model.ledger.reservations[0].filled_e6, model.ledger.reservations[0].withdrawn_e6],
                  "phase": model.phase, "arm": model.arm(), "old_id": model.candidate_veto(42)}))
''', str(self.path), SCOPE, str(head.revision), head.digest, str(AT + 2)], cwd=Path(__file__).resolve().parents[3],
                             check=True, text=True, capture_output=True, timeout=10)
        self.assertEqual(json.loads(run.stdout), {"ids": [41, 42], "reserved": [143, 590],
                         "rows": [[78, 340], [65, 250]], "floor": [10_000, 5_000], "phase": "reconcile_pending",
                         "arm": "arm_blocked_recovery", "old_id": "id_already_seen"})

    def test_off_receipt_and_empty_book_cannot_drop_reservations(self):
        self.assertEqual(self.session.off(), "off_requested")
        self.assertEqual(self.session.intent_proof(self.final(11, complete=False)), "receipt_not_final")
        self.assertEqual(self.session.book_proof(self.book(12, exposures=())), "book_unverified")
        self.assertEqual(self.session.ledger.reservations, INTENTS)
        self.assertEqual(self.session.ledger.accounted, (0, 0))
        self.assertEqual(self.session.phase, "reconcile_pending")
        self.assertEqual(self.session.arm(), "arm_blocked_recovery")

    def test_fill_racing_off_needs_exact_protected_accounting(self):
        self.session.off()
        for revision, exposure in enumerate((None, replace(FILL, protected=False), replace(FILL, intent_id=42),
                                              replace(FILL, instrument="ETHUSD"), replace(FILL, volume_e6=10_000)), 11):
            with self.subTest(exposure=exposure):
                result = self.session.intent_proof(self.final(revision, exposure=exposure))
                self.assertEqual(result, "exposure_or_terminal_unconfirmed")
                self.assertEqual(self.session.ledger.reserved, (143, 590))
                self.assertEqual(self.session.ledger.accounted, (0, 0))
        self.assertEqual(self.session.intent_proof(self.final(16)), "intent_reconciled")
        restored = self.reopen()
        self.assertEqual(restored.ledger.reservations, (INTENTS[1],))
        self.assertEqual(restored.ledger.exposures, (FILL,))
        self.assertEqual(restored.ledger.tracked, (113, 470))
        self.assertEqual(restored.arm(), "arm_blocked_recovery")

    def test_fresh_verified_book_still_blocks_one_unresolved_after_restart(self):
        self.assertEqual(self.session.intent_proof(self.final(11)), "intent_reconciled")
        self.session = self.reopen()
        self.session.advance(AT + 2)
        self.assertEqual(self.mark(), "day_verified")
        self.assertEqual(self.session.book_proof(self.book(12, ids=(42,))), "book_verified")
        self.assertIsNone(self.session.daily_veto())
        self.assertEqual(self.session.phase, "reconcile_pending")
        self.assertEqual(self.session.arm(), "arm_blocked_recovery")
        self.assertEqual(self.session.candidate_veto(43), "not_armed_or_reconciled")

    def test_foreign_duplicate_and_unseen_intent_proofs(self):
        before = self.path.read_bytes()
        self.assertEqual(self.session.intent_proof(self.final(11, scope="fixture-foreign")), "foreign_proof")
        self.assertEqual(self.session.intent_proof(self.final(10)), "stale_revision")
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.session.intent_proof(replace(self.final(11), intent_id=45)), "unknown_intent")
        self.assertEqual(self.session.ledger.revision, 11)
        self.assertEqual(self.session.ledger.reservations, INTENTS)
        self.assertEqual(self.session.intent_proof(self.final(11)), "stale_revision")

    def test_high_revision_does_not_make_pre_restart_or_future_proof_fresh(self):
        self.session = self.reopen(at_s=AT + 2)
        self.session.advance(AT + 3)
        for rev, at_s in ((11, AT + 1), (12, AT + 2), (13, AT + 4)):
            with self.subTest(revision=rev, observed=at_s):
                self.assertEqual(self.session.intent_proof(self.final(rev, at_s=at_s)), "stale_or_future_proof")
                self.assertEqual(self.session.ledger.reservations, INTENTS)
                self.assertEqual(self.session.intent_proof(self.final(rev)), "stale_revision")

    def test_proof_age_and_backdating_do_not_reduce_reservations(self):
        self.session.advance(AT + 6)
        self.assertEqual(self.session.intent_proof(self.final(11, at_s=AT + 2)), "stale_or_future_proof")
        self.assertEqual(self.session.intent_proof(self.final(12, exposure=None)), "exposure_or_terminal_unconfirmed")
        self.assertEqual(self.session.intent_proof(self.final(13, at_s=AT + 5)), "stale_or_future_proof")
        self.assertEqual(self.session.ledger.reserved, (143, 590))

    def test_fill_and_withdrawal_quantities_cannot_backslide_after_restart(self):
        self.assertEqual(self.session.intent_proof(self.final(11, exposure=None)), "exposure_or_terminal_unconfirmed")
        self.session = self.reopen()
        self.session.advance(AT + 2)
        cases = (self.final(12, filled_e6=10_000, withdrawn_e6=20_000),
                 self.final(13, filled_e6=30_000, withdrawn_e6=0), self.final(14, working_e6=1),
                 self.final(15, working_e6=True), self.final(16, working_e6=1_000, filled_e6=19_000))
        for proof in cases:
            with self.subTest(proof=proof):
                self.assertEqual(self.session.intent_proof(proof), "inconsistent_intent_proof")
                row = self.session.ledger.reservations[0]
                self.assertEqual((row.filled_e6, row.withdrawn_e6), (20_000, 10_000))

    def test_replayed_settlement_cannot_duplicate_its_fill(self):
        self.assertEqual(self.session.intent_proof(self.final(11)), "intent_reconciled")
        self.assertEqual(self.session.intent_proof(self.final(12)), "unknown_intent")
        self.assertEqual(self.session.ledger.accounted, (48, 220))
        self.assertEqual(self.session.ledger.reserved, (65, 250))
        self.assertEqual(self.session.ledger.tracked, (113, 470))

    def test_same_position_cannot_be_claimed_by_both_intents(self):
        self.assertEqual(self.session.intent_proof(self.final(11)), "intent_reconciled")
        second = Exposure(42, 901, "ETHUSD", 200_000, 55, 245, True)
        proof = self.final(12, 42, filled_e6=200_000, withdrawn_e6=0, exposure=second)
        self.assertEqual(self.session.intent_proof(proof), "exposure_or_terminal_unconfirmed")
        self.assertEqual(self.session.ledger.tracked, (113, 470))
        self.assertEqual(self.session.intent_proof(replace(proof, revision=13, exposure=replace(second, position_id=902))),
                         "intent_reconciled")
        self.assertEqual(self.session.ledger.reserved, (0, 0))
        self.assertEqual(self.session.ledger.accounted, (103, 465))
        self.assertEqual(self.session.ledger.tracked, (103, 465))

    def test_whole_book_rejects_missing_extra_duplicate_or_unprotected_positions(self):
        self.settle()
        cases = ((), (FILL, FILL), (replace(FILL, position_id=902),), (replace(FILL, protected=False),),
                 (replace(FILL, margin_cents=0),))
        for rev, exposures in enumerate(cases, 13):
            with self.subTest(exposures=exposures):
                self.assertEqual(self.session.book_proof(self.book(rev, exposures=exposures)), "book_unverified")
                self.assertEqual(self.session.phase, "reconcile_pending")
                self.assertEqual(self.session.ledger.accounted, (48, 220))
        self.assertEqual(self.session.book_proof(self.book(18, complete=False)), "book_unverified")
        self.assertEqual(self.session.book_proof(self.book(19)), "book_verified")

    def test_all_settled_needs_complete_book_verified_day_and_new_arm(self):
        self.settle()
        self.assertEqual(self.session.ledger.reservations, ())
        self.assertEqual(self.session.arm(), "arm_blocked_recovery")
        self.assertEqual(self.session.book_proof(self.book(13)), "book_verified")
        self.assertEqual(self.session.phase, "off_confirmed")
        self.assertEqual(self.session.arm(), "arm_blocked_broker_day_unverified")
        self.assertEqual(self.mark(), "day_verified")
        self.assertEqual(self.session.phase, "off_confirmed")
        self.assertEqual(self.session.candidate_veto(43), "not_armed_or_reconciled")
        self.assertEqual(self.session.arm(), "auto_simulated_only")
        self.assertEqual(self.session.candidate_veto(41), "id_already_seen")
        self.assertEqual(self.session.candidate_veto(42), "id_already_seen")
        self.assertIsNone(self.session.candidate_veto(43))
        restored = self.reopen()
        self.assertEqual(restored.arm(), "arm_blocked_recovery")
        self.assertEqual(restored.ledger.accounted, (48, 220))
        self.assertEqual(restored.candidate_veto(42), "id_already_seen")

    def test_arm_expiry_is_fail_closed_and_does_not_silently_rearm(self):
        self.settle(verify_book=True)
        self.assertEqual(self.mark(), "day_verified")
        self.assertEqual(self.session.arm(), "auto_simulated_only")
        self.session.advance(AT + 4)  # Exactly three seconds is the fixture boundary.
        self.assertEqual(self.session.phase, "simulated_auto")
        self.session.advance(AT + 5)
        self.assertEqual(self.session.phase, "reconcile_pending")
        self.assertEqual(self.session.book_proof(self.book(14)), "book_verified")
        self.assertEqual(self.session.arm(), "arm_blocked_broker_day_unverified")
        self.assertEqual(self.mark(), "day_verified")
        self.assertEqual(self.session.phase, "off_confirmed")
        self.assertEqual(self.session.candidate_veto(43), "not_armed_or_reconciled")

    def test_missing_new_evidence_revokes_arm_without_touching_filled_exposure(self):
        self.settle(verify_book=True)
        self.assertEqual(self.mark(), "day_verified")
        self.assertEqual(self.session.arm(), "auto_simulated_only")
        self.assertEqual(self.session.book_proof(None), "invalid_proof")
        self.assertEqual(self.session.phase, "reconcile_pending")
        self.assertEqual(self.session.ledger.exposures, (FILL,))

    def test_midnight_requires_new_book_even_if_pre_midnight_book_is_recent(self):
        self.settle()
        self.session.advance(DAY_SECONDS - 1)
        self.assertEqual(self.mark(), "day_verified")
        self.assertEqual(self.session.book_proof(self.book(13)), "book_verified")
        self.assertEqual(self.session.arm(), "auto_simulated_only")
        self.session.advance(DAY_SECONDS)
        self.assertEqual(self.session.phase, "reconcile_pending")
        self.assertEqual(self.mark(midnight=True), "day_verified")
        self.assertEqual(self.session.book_proof(self.book(14, at_s=DAY_SECONDS - 1)), "stale_or_future_proof")
        self.assertEqual(self.session.arm(), "arm_blocked_recovery")
        self.assertEqual(self.session.book_proof(self.book(15)), "book_verified")
        self.assertEqual(self.session.phase, "off_confirmed")

    def test_locks_and_peak_survive_missing_midnight_and_two_intents_survive_verified_midnight(self):
        self.assertEqual(self.mark(16_000), "day_verified")
        self.session.advance(AT + 2)
        self.assertEqual(self.mark(9_600), "day_verified")
        self.session = self.reopen(at_s=DAY_SECONDS + 1)
        self.session.advance(DAY_SECONDS + 2)
        self.assertEqual(self.mark(16_001), "broker_day_unverified")
        self.assertEqual(self.session.day.peak_cents, 16_000)
        self.assertTrue(self.session.day.drawdown_latched)
        self.assertTrue(self.session.day.target_latched)
        self.assertEqual(self.session.ledger.reserved, (143, 590))
        self.session.advance(2 * DAY_SECONDS)
        self.assertEqual(self.mark(midnight=True), "day_verified")
        self.assertFalse(self.session.day.drawdown_latched)
        self.assertFalse(self.session.day.target_latched)
        self.assertEqual(self.session.ledger.reservations, INTENTS)
        self.assertEqual(self.session.arm(), "arm_blocked_recovery")

    def test_off_after_arm_leaves_book_and_protection_unchanged(self):
        self.settle(verify_book=True)
        self.assertEqual(self.mark(), "day_verified")
        self.assertEqual(self.session.arm(), "auto_simulated_only")
        before = self.path.read_bytes()
        self.assertEqual(self.session.off(), "off_requested")
        self.assertEqual(self.session.phase, "off_confirmed")
        self.assertEqual(self.session.ledger.exposures, (FILL,))
        self.assertEqual(self.path.read_bytes(), before)

    def test_write_failure_does_not_publish_a_release_or_remove_old_file(self):
        before = self.path.read_bytes()
        with patch("EA.Tests.OfflineRecoveryLab.recovery_ledger.os.replace", side_effect=OSError("test interruption")):
            self.assertEqual(self.session.intent_proof(self.final(11)), "checkpoint_write_failed")
        self.assertEqual(self.session.ledger, self.seed)
        self.assertEqual(self.session.head, self.head)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        self.assertEqual(self.session.phase, "restore_blocked")
        self.assertEqual(self.session.arm(), "arm_blocked_recovery")
        self.assertEqual(self.reopen().ledger, self.seed)

    def blocked(self, model):
        self.assertIsNone(model.ledger)
        self.assertEqual(model.phase, "restore_blocked")
        self.assertEqual(model.arm(), "arm_blocked_recovery")
        self.assertEqual(model.book_proof(self.book(20)), "recovery_blocked")

    def test_missing_corrupt_or_foreign_checkpoint_never_defaults_to_empty(self):
        self.blocked(RecoverySession(self.path.with_name("absent.json"), SCOPE, self.head, AT))
        self.blocked(RecoverySession(self.path, "fixture-not-it", self.head, AT))
        self.blocked(RecoverySession(self.path, SCOPE, None, AT))
        self.blocked(RecoverySession(self.path, SCOPE, self.head, AT - 1))
        payload = self.path.read_bytes()
        for bad in (payload[:20], b"\xff", b"x" * 16_385, payload.replace(b'"revision":10', b'"revision":10,"revision":10'),
                    payload.replace(b'"loss_cents":78', b'"loss_cents":18')):
            self.path.write_bytes(bad)
            self.blocked(RecoverySession(self.path, SCOPE, self.head, AT))

    def test_valid_old_checkpoint_without_matching_independent_head_blocks(self):
        old = self.path.read_bytes()
        self.assertEqual(self.session.intent_proof(self.final(11)), "intent_reconciled")
        self.path.write_bytes(old)
        self.assertEqual(read_checkpoint(self.path, SCOPE, self.head), self.seed)
        self.blocked(self.reopen())  # Correct hash for the old file is not the head we expect.

    def test_matching_hash_cannot_bypass_checkpoint_schema(self):
        envelope = json.loads(self.path.read_bytes())
        envelope["data"]["reservations"].append(envelope["data"]["reservations"][0])
        digest = sha256(canonical_json(envelope["data"])).hexdigest()
        envelope["digest"] = digest
        self.path.write_bytes(canonical_json(envelope))
        self.blocked(RecoverySession(self.path, SCOPE, Head(10, digest), AT))

    def test_invalid_ledger_is_rejected_before_write(self):
        before = self.path.read_bytes()
        malformed = (replace(self.seed, reservations=INTENTS * 2), replace(self.seed, scope="account-data"),
                     replace(self.seed, max_intent_id=39), replace(self.seed, exposures=(FILL,)),
                     replace(self.seed, reservations=(replace(INTENTS[0], loss_cents=True),)),
                     replace(self.seed, day_state='{}'))
        for ledger in malformed:
            with self.subTest(ledger=ledger):
                with self.assertRaises(InvalidCheckpoint):
                    write_checkpoint(self.path, ledger)
                self.assertEqual(self.path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
