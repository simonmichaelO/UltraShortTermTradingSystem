"""Prove partial bookkeeping and conservative exposure recovery without an order path."""

from dataclasses import replace
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from EA.Tests.OfflinePartialClose.close_cases import FIRST, POSITION, SECOND, SEED, proof_for
from EA.Tests.OfflinePartialClose.close_ledger import (
    BookedDeal, InvalidCheckpoint, PartialCloseSession, canonical_json, close_fits, load_checkpoint, save_checkpoint, validate,
)


class PartialCloseTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix='tickframe-partial-test-')
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'partial.fixture.json'
        self.start()

    def start(self, book=SEED):
        self.seed = book
        self.initial_digest = save_checkpoint(self.path, book)
        self.session = PartialCloseSession(self.path, book.position.scope, self.initial_digest, book.as_of_s)

    def observe(self, revision, at_s, deals=(), *, terminal=False, withdrawn=0, **changes):
        self.assertTrue(self.session.advance(at_s))
        proof = proof_for(self.seed, revision, at_s, deals, terminal=terminal, withdrawn=withdrawn)
        return self.session.reconcile(replace(proof, **changes))

    def first(self):
        self.assertEqual(self.observe(1, 13, (FIRST,)), 'partial_evidence_booked')
        return self.session.book.accounting()

    def test_close_plan_checks_exact_size_and_minimum_residual(self):
        for size, fits in ((10_000, False), (20_000, True), (39_999, False), (40_000, True), (50_000, False),
                           (60_000, True), (70_000, False), (True, False)):
            with self.subTest(size=size):
                self.assertEqual(close_fits(60_000, size, 20_000, 10_000), fits)
        before = self.path.read_bytes()
        with self.assertRaises(InvalidCheckpoint):
            save_checkpoint(self.path, replace(SEED, plan=replace(SEED.plan, volume_e6=50_000)))
        self.assertEqual(self.path.read_bytes(), before)

    def test_receipt_does_not_move_remaining_volume_charge_fees_or_realize_cash(self):
        before = SEED.accounting()
        self.assertEqual(self.observe(1, 13, (FIRST,), complete=False), 'receipt_not_accounting')
        self.assertEqual(self.session.book.accounting(), before)
        self.assertEqual(self.session.close_veto, 'fresh_close_proof_required')
        self.assertIsNone(self.session.book.proof)

    def test_first_leg_and_remainder_reconcile_exactly(self):
        a = self.first()
        self.assertEqual(a.deals, (BookedDeal(501, 20_000, 40, 5, 3, 32),))
        self.assertEqual((a.remaining_e6, a.working_e6, a.modeled_loss_cents, a.projected_margin_cents),
                         (40_000, 20_000, 2645, 3685))
        self.assertEqual((a.realized_cents, a.cash_cents, a.unallocated_entry_fee_cents), (32, 100_020, 12))
        self.assertEqual(self.session.close_veto, 'close_in_flight')

    def test_new_python_process_recovers_existing_deal_risk_and_pnl_without_readiness(self):
        self.first()
        result = subprocess.run([sys.executable, '-c', '''
import json, sys
from pathlib import Path
from EA.Tests.OfflinePartialClose.close_cases import FIRST, SECOND, SEED, proof_for
from EA.Tests.OfflinePartialClose.close_ledger import PartialCloseSession
s = PartialCloseSession(Path(sys.argv[1]), sys.argv[2], sys.argv[3], 16)
a = s.book.accounting()
before = {"deals": [d.deal_id for d in a.deals], "closed": a.closed_e6, "remain": a.remaining_e6,
          "working": a.working_e6,
          "loss": a.modeled_loss_cents, "margin": a.projected_margin_cents, "net": a.realized_cents,
          "fee_left": a.unallocated_entry_fee_cents, "cash": a.cash_cents, "veto": s.close_veto}
s.advance(17)
code = s.reconcile(proof_for(SEED, 2, 17, (FIRST, SECOND), terminal=True))
print(json.dumps({"before": before, "result": code, "digest": s.digest}))
''', str(self.path), POSITION.scope, self.session.digest], cwd=Path(__file__).resolve().parents[3],
                                check=True, capture_output=True, text=True, timeout=10)
        captured = json.loads(result.stdout)
        self.assertEqual(captured['before'], {'deals': [501], 'closed': 20_000, 'remain': 40_000, 'working': 20_000,
                         'loss': 2645, 'margin': 3685, 'net': 32, 'fee_left': 12, 'cash': 100_020,
                         'veto': 'fresh_close_proof_required'})
        self.assertEqual(captured['result'], 'close_reconciled')
        closed_snapshot = load_checkpoint(self.path, POSITION.scope, captured['digest']).accounting()
        self.assertEqual(([d.deal_id for d in closed_snapshot.deals], closed_snapshot.realized_cents,
                          closed_snapshot.remaining_e6), ([501, 502], -178, 20_000))

    def test_fill_during_outage_adds_one_leg_only_and_keeps_protected_residual(self):
        self.first()
        self.session = PartialCloseSession(self.path, POSITION.scope, self.session.digest, 16)
        self.assertEqual(self.observe(2, 17, (FIRST, SECOND), terminal=True), 'close_reconciled')
        a = self.session.book.accounting()
        self.assertEqual(a.deals, (BookedDeal(501, 20_000, 40, 5, 3, 32), BookedDeal(502, 20_000, -200, 6, 4, -210)))
        self.assertEqual((a.remaining_e6, a.working_e6, a.modeled_loss_cents, a.projected_margin_cents),
                         (20_000, 0, 1323, 1843))
        self.assertEqual((a.realized_cents, a.cash_cents, a.unallocated_entry_fee_cents), (-178, 99_816, 6))
        self.assertIsNone(self.session.close_veto)  # Close-side proof only, never permission to enter.
        restored = PartialCloseSession(self.path, POSITION.scope, self.session.digest, 18)
        self.assertEqual(restored.book.accounting(), a)
        self.assertEqual(restored.close_veto, 'fresh_close_proof_required')

    def test_duplicate_revision_and_reobserved_unchanged_deals_cannot_book_twice(self):
        a = self.first()
        before = self.path.read_bytes()
        self.assertEqual(self.session.reconcile(self.session.book.proof), 'stale_revision')
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.observe(2, 14, (FIRST,)), 'partial_evidence_booked')
        self.assertEqual(self.session.book.accounting(), a)
        self.assertEqual(self.session.close_veto, 'close_in_flight')

    def test_duplicate_deal_inside_snapshot_and_overfill_are_inconsistent(self):
        a = self.first()
        self.assertEqual(self.observe(2, 16, (FIRST, FIRST), terminal=True), 'inconsistent_close_proof')
        self.assertEqual(self.observe(3, 17, (FIRST, replace(SECOND, volume_e6=30_000)), terminal=True),
                         'inconsistent_close_proof')
        self.assertEqual(self.session.book.accounting(), a)
        self.assertEqual(self.session.close_veto, 'fresh_close_proof_required')

    def test_confirmed_prefix_cannot_be_omitted_repriced_or_replaced(self):
        a = self.first()
        bad = ((SECOND,), (replace(FIRST, exit_points=108_000), SECOND),
               (replace(FIRST, exit_fee_cents=0), SECOND))
        for rev, deals in enumerate(bad, 2):
            with self.subTest(deals=deals):
                self.assertEqual(self.observe(rev, 17, deals), 'contradictory_close_history')
                self.assertEqual(self.session.book.accounting(), a)

    def test_empty_position_without_joined_deals_cannot_imply_flat(self):
        a = self.first()
        self.assertEqual(self.observe(2, 16, (FIRST,), remaining_e6=0, stop_points=None, stop_confirmed=False),
                         'inconsistent_close_proof')
        self.assertEqual(self.session.book.accounting(), a)
        # Cannot correct and replay the already-seen revision as new evidence.
        self.assertEqual(self.observe(2, 17, (FIRST, SECOND), terminal=True), 'stale_revision')

    def test_revision_of_ambiguous_proof_survives_restart_without_changing_accounting(self):
        a = self.first()
        self.assertEqual(self.observe(4, 16, (FIRST, SECOND), complete=False, terminal=True), 'receipt_not_accounting')
        self.session = PartialCloseSession(self.path, POSITION.scope, self.session.digest, 17)
        self.assertEqual(self.session.book.accounting(), a)
        self.assertEqual(self.observe(4, 18, (FIRST, SECOND), terminal=True), 'stale_revision')
        self.assertEqual(self.session.book.accounting(), a)
        self.assertEqual(self.session.close_veto, 'fresh_close_proof_required')
        self.assertEqual(self.observe(5, 19, (FIRST, SECOND), terminal=True), 'close_reconciled')

    def test_fresh_snapshot_cannot_append_deal_dated_inside_prior_complete_snapshot(self):
        a = self.first()
        for rev, at_s in ((2, 12), (3, 13)):
            with self.subTest(deal_at_s=at_s):
                before_cutoff = replace(SECOND, at_s=at_s)
                code = self.observe(rev, 16, (FIRST, before_cutoff), terminal=True)
                self.assertEqual(code, 'contradictory_close_history')
                self.assertEqual(self.session.book.accounting(), a)
        self.assertEqual(self.session.close_veto, 'fresh_close_proof_required')

    def test_foreign_scope_wrong_symbol_ticket_or_close_cannot_modify_file(self):
        a = self.first()
        before = self.path.read_bytes()
        for change in (dict(scope='fixture-partial-other'), dict(symbol='XAUUSD'), dict(position_id=402),
                       dict(close_id=72), dict(position_id=True)):
            with self.subTest(change=change):
                self.assertEqual(self.observe(2, 16, (FIRST, SECOND), terminal=True, **change), 'foreign_or_invalid_proof')
                self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.session.book.accounting(), a)

    def test_owning_ticket_identity_and_execution_step_are_checked_per_deal(self):
        a = self.first()
        for rev, deal in enumerate((replace(SECOND, position_id=402), replace(SECOND, close_id=72),
                                    replace(SECOND, volume_e6=19_999), replace(SECOND, at_s=18),
                                    replace(SECOND, exit_fee_cents=-1)), 2):
            with self.subTest(deal=deal):
                self.assertEqual(self.observe(rev, 17, (FIRST, deal)), 'inconsistent_close_proof')
                self.assertEqual(self.session.book.accounting(), a)

    def test_pre_restart_old_future_or_backdated_evidence_cannot_reduce_risk(self):
        a = self.first()
        self.session = PartialCloseSession(self.path, POSITION.scope, self.session.digest, 16)
        for rev, at_s in ((2, 15), (3, 16), (4, 17), (5, 22)):
            with self.subTest(at_s=at_s):
                self.assertTrue(self.session.advance(21))
                self.assertEqual(self.session.reconcile(proof_for(SEED, rev, at_s, (FIRST, SECOND), terminal=True)),
                                 'stale_or_future_proof')
                self.assertEqual(self.session.book.accounting(), a)
        self.assertEqual(self.observe(6, 21, (FIRST, SECOND), terminal=True), 'close_reconciled')
        self.assertEqual(self.observe(7, 21, (FIRST,), terminal=False, complete=False), 'receipt_not_accounting')
        self.assertEqual(self.session.close_veto, 'fresh_close_proof_required')
        backdated = proof_for(SEED, 8, 20, (FIRST, SECOND), terminal=True)
        self.assertEqual(self.session.reconcile(backdated), 'stale_or_future_proof')

    def test_terminal_work_must_be_zero_and_withdrawal_must_be_accounted(self):
        a = self.first()
        self.assertEqual(self.observe(2, 14, (FIRST,), terminal=True), 'inconsistent_close_proof')
        self.assertEqual(self.observe(3, 15, (FIRST,), terminal=True, withdrawn=20_000, complete=False),
                         'receipt_not_accounting')
        self.assertEqual(self.session.book.accounting(), a)
        self.assertEqual(self.observe(4, 16, (FIRST,), terminal=True, withdrawn=20_000), 'close_reconciled')
        b = self.session.book.accounting()
        self.assertEqual((b.remaining_e6, b.working_e6, b.withdrawn_e6, b.realized_cents), (40_000, 0, 20_000, 32))
        self.assertEqual(self.observe(5, 17, (FIRST, SECOND), terminal=True), 'contradictory_close_history')
        self.assertEqual(self.session.book.accounting(), b)
        self.assertEqual(self.session.close_veto, 'fresh_close_proof_required')

    def test_confirmed_fragment_may_be_smaller_than_request_minimum(self):
        fragment = replace(FIRST, volume_e6=10_000)
        self.assertEqual(self.observe(1, 13, (fragment,)), 'partial_evidence_booked')
        a = self.session.book.accounting()
        self.assertEqual((a.remaining_e6, a.working_e6, a.deals[0].entry_fee_share_cents), (50_000, 30_000, 2))
        self.assertEqual(self.session.close_veto, 'close_in_flight')

    def test_verified_below_minimum_residual_is_held_not_rounded_to_flat(self):
        self.start(replace(SEED, plan=replace(SEED.plan, volume_e6=60_000)))
        fragment = replace(FIRST, volume_e6=50_000)
        self.assertEqual(self.observe(1, 13, (fragment,), terminal=True, withdrawn=10_000), 'close_reconciled')
        a = self.session.book.accounting()
        self.assertEqual((a.remaining_e6, a.modeled_loss_cents, a.projected_margin_cents), (10_000, 662, 922))
        self.assertEqual((a.unallocated_entry_fee_cents, a.realized_cents), (3, 83))
        self.assertEqual(self.session.close_veto, 'residual_grid_review')
        restored = PartialCloseSession(self.path, POSITION.scope, self.session.digest, 14)
        self.assertEqual(restored.book.accounting(), a)

    def test_residual_protection_is_verified_separately_from_proven_deal_accounting(self):
        self.assertEqual(self.observe(1, 16, (FIRST, SECOND), terminal=True, stop_confirmed=False, stop_points=None),
                         'close_reconciled')
        a = self.session.book.accounting()
        self.assertEqual((a.remaining_e6, a.realized_cents), (20_000, -178))
        self.assertEqual(self.session.close_veto, 'residual_protection_unconfirmed')
        self.assertEqual(self.observe(2, 17, (FIRST, SECOND), terminal=True, stop_points=POSITION.stop_points - 1),
                         'close_reconciled')
        self.assertEqual(self.session.close_veto, 'residual_protection_unconfirmed')
        self.assertEqual(self.session.book.position.stop_points, POSITION.stop_points)
        self.assertEqual(self.observe(3, 18, (FIRST, SECOND), terminal=True), 'close_reconciled')
        self.assertEqual(self.session.book.accounting(), a)
        self.assertIsNone(self.session.close_veto)

    def test_entire_position_close_allocates_all_fee_cents_once(self):
        self.start(replace(SEED, plan=replace(SEED.plan, volume_e6=60_000)))
        third = replace(SECOND, deal_id=503, at_s=16, exit_points=108_066, exit_fee_cents=2)
        self.assertEqual(self.observe(1, 17, (FIRST, SECOND, third), terminal=True), 'close_reconciled')
        a = self.session.book.accounting()
        self.assertEqual([d.entry_fee_share_cents for d in a.deals], [5, 6, 6])
        self.assertEqual((a.remaining_e6, a.modeled_loss_cents, a.projected_margin_cents, a.unallocated_entry_fee_cents),
                         (0, 0, 0, 0))
        self.assertEqual((a.realized_cents, a.cash_cents), (-186, 99_814))
        self.assertIsNone(self.session.close_veto)

    def test_conservation_across_all_deal_splits_on_six_step_fixture(self):
        def splits(steps):
            if not steps:
                yield ()
            for first in range(1, steps + 1):
                for rest in splits(steps - first):
                    yield (first, *rest)

        step = POSITION.step_e6
        for side, stop, direction in (('buy', 108_010, 1), ('sell', 108_120, -1)):
            p = replace(POSITION, side=side, stop_points=stop)
            for request_steps in (2, 3, 4, 6):
                seed = replace(SEED, position=p, plan=replace(SEED.plan, volume_e6=request_steps * step))
                for closed_steps in range(request_steps + 1):
                    for fragments in splits(closed_steps):
                        with self.subTest(side=side, request=request_steps, fragments=fragments):
                            deals = tuple(replace(FIRST, deal_id=501 + i, volume_e6=n * step, at_s=12 + i,
                                                  exit_points=p.entry_points + (-1)**i * (12 + i), exit_fee_cents=i + 1)
                                          for i, n in enumerate(fragments))
                            withdrawal = (request_steps - closed_steps) * step
                            proof = proof_for(seed, 1, 20, deals, terminal=True, withdrawn=withdrawal)
                            book = replace(seed, proof=proof, revision=1, as_of_s=20)
                            validate(book)
                            a = book.accounting()
                            self.assertEqual([leg.volume_e6 for leg in a.deals], [d.volume_e6 for d in deals])
                            self.assertEqual(a.closed_e6, closed_steps * step)
                            self.assertEqual(a.closed_e6 + a.remaining_e6, p.volume_e6)
                            self.assertEqual(a.closed_e6 + a.working_e6 + a.withdrawn_e6, seed.plan.volume_e6)
                            entry_allocation = int(Fraction(p.entry_fee_cents * closed_steps, 6))
                            self.assertEqual(sum(d.entry_fee_share_cents for d in a.deals), entry_allocation)
                            self.assertEqual(entry_allocation + a.unallocated_entry_fee_cents, p.entry_fee_cents)
                            gross = direction * sum(n * (-1)**i * (12 + i) for i, n in enumerate(fragments))
                            exits = sum(d.exit_fee_cents for d in deals)
                            self.assertEqual(sum(d.exit_fee_cents for d in a.deals), exits)
                            self.assertEqual(a.realized_cents, gross - exits - entry_allocation)
                            self.assertEqual(a.cash_cents, p.starting_cents - p.entry_fee_cents + gross - exits)
                            for kept, original in ((a.modeled_loss_cents, p.modeled_loss_cents),
                                                   (a.projected_margin_cents, p.projected_margin_cents)):
                                self.assertLessEqual(0, kept - Fraction(original * (6 - closed_steps), 6))
                                self.assertLess(kept - Fraction(original * (6 - closed_steps), 6), 1)

    def test_short_uses_reverse_point_sign_and_books_same_costs_once(self):
        p = replace(POSITION, side='sell', stop_points=108_120)
        self.start(replace(SEED, position=p))
        a = self.first()
        self.assertEqual(a.deals, (BookedDeal(501, 20_000, -40, 5, 3, -48),))
        self.assertEqual(a.cash_cents, 99_940)

    def test_current_close_proof_expires_without_reversing_any_booking(self):
        self.assertEqual(self.observe(1, 16, (FIRST, SECOND), terminal=True), 'close_reconciled')
        a = self.session.book.accounting()
        self.session.advance(19)
        self.assertIsNone(self.session.close_veto)
        self.session.advance(20)
        self.assertEqual(self.session.close_veto, 'fresh_close_proof_required')
        self.assertEqual(self.session.book.accounting(), a)
        self.assertFalse(self.session.advance(19))
        self.assertEqual(self.session.close_veto, 'restore_blocked')

    def test_checkpoint_write_failure_leaves_original_file_accounting_and_digest(self):
        a = self.first()
        before = self.path.read_bytes()
        digest = self.session.digest
        with patch('EA.Tests.OfflineRecoveryLab.recovery_ledger.os.replace', side_effect=OSError('test write failure')):
            self.assertEqual(self.observe(2, 16, (FIRST, SECOND), terminal=True), 'checkpoint_write_failed')
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        self.assertEqual(self.session.digest, digest)
        self.assertEqual(self.session.book.accounting(), a)
        self.assertEqual(self.session.close_veto, 'restore_blocked')

    def test_stale_digest_missing_or_rolled_back_checkpoint_never_assumes_flat(self):
        prior = self.path.read_bytes()
        self.first()
        committed = self.session.digest
        self.assertEqual(PartialCloseSession(self.path, POSITION.scope, None, 16).close_veto, 'restore_blocked')
        self.assertEqual(PartialCloseSession(self.path, 'fixture-partial-other', committed, 16).close_veto, 'restore_blocked')
        for broken in (prior, prior[:60], b'\xFF' * 12_289):
            with self.subTest(length=len(broken)):
                self.path.write_bytes(broken)
                session = PartialCloseSession(self.path, POSITION.scope, committed, 16)
                self.assertIsNone(session.book)
                self.assertEqual(session.close_veto, 'restore_blocked')
        self.path.unlink()
        self.assertIsNone(PartialCloseSession(self.path, POSITION.scope, committed, 16).book)

    def test_matching_digest_does_not_accept_impossible_typed_checkpoint(self):
        self.first()
        data = json.loads(self.path.read_bytes())
        data['book']['proof']['remaining_e6'] = 0
        payload = canonical_json(data)
        self.path.write_bytes(payload)
        with self.assertRaises(InvalidCheckpoint):
            load_checkpoint(self.path, POSITION.scope, sha256(payload).hexdigest())


if __name__ == '__main__':
    unittest.main()
