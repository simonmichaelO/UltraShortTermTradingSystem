"""Delayed synthetic execution evidence, including a closed-file child-process restart."""

from dataclasses import replace
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from EA.Tests.OfflineEntryHistory.cases import EXPIRY, FIRST, GAP, LAST_QUOTE, QUOTE, SELL, deal, history, notice, walkthroughs
from EA.Tests.OfflineEntryHistory.journal import Journal, MAX_BYTES, load
from EA.Tests.OfflineEntryHistory.model import Cue, Event, Ledger, Leg
from EA.Tests.OfflineExecutionLab.lifecycle import Quote
from EA.Tests.OfflineRecoveryLab.recovery_ledger import Head, InvalidCheckpoint, canonical_json


class HistoryChecks(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory(prefix='tickframe-late-leg-qa-')
        self.addCleanup(scratch.cleanup)
        self.path = Path(scratch.name) / 'one-intent.json'
        self.j = Journal.create(self.path, SELL)

    def event(self, at, data, code):
        self.assertEqual(self.j.observe(Event(at, data)), code)
        return self.j.view()

    def begin_cancel(self, *, extra_quote=False):
        self.event(2, QUOTE, 'pricing_evidence_saved_only')
        if extra_quote:
            self.event(3, replace(QUOTE, second=3), 'pricing_evidence_saved_only')
        self.event(3, Cue('cancel_request'), 'cancel_request_recorded')
        self.event(3, Cue('cancel_receipt'), 'cancel_receipt_only')

    def quoted_then_claim(self):
        self.begin_cancel()
        zero = notice(SELL, 1, 4, 'withdrawn')
        self.event(5, zero, 'terminal_claim_only')
        return zero

    def confirmed_then_closed(self, *, extra_quote=False):
        self.begin_cancel(extra_quote=extra_quote)
        self.event(5, Leg(SELL.scope, FIRST), 'deal_booked_once')
        n = notice(SELL, 1, 4, 'withdrawn', (FIRST,))
        self.event(6, n, 'terminal_claim_only')
        self.event(7, history(SELL, 1, n, 7, (FIRST,)), 'terminal_verified')
        return n

    def assert_book(self, s, known, reserved, withdrawn, fees, loss, margin):
        self.assertEqual((s.confirmed_steps, s.reserved_steps, s.withdrawn_steps, s.fees_paid_cents,
                          s.reserved_loss_cents + s.held_loss_cents, s.projected_margin_cents),
                         (known, reserved, withdrawn, fees, loss, margin))
        self.assertEqual(known + reserved + withdrawn, s.requested_steps)
        self.assertEqual(s.cash_cents, 10_000 - fees)

    def test_receipts_quote_clock_and_notice_never_clear_reservation(self):
        self.quoted_then_claim()
        s = self.event(9, Cue('clock'), 'clock_only')
        self.assert_book(s, 0, 4, 0, 0, 200, 368)
        self.assertEqual(s.cancel_receipt_s, 3)
        self.assertFalse(s.fresh_history)

    def test_restart_replays_quote_not_fresh_proof_and_books_only_correct_stop(self):
        early = self.quoted_then_claim()
        self.j = Journal.reopen(self.path, SELL, self.j.head, 6)
        self.assertEqual((self.j.view().opened_s, self.j.offers[0].quote.second, self.j.offers[0].price), (6, 2, 108_074))
        staged = self.event(7, Leg(SELL.scope, replace(FIRST, verified_stop=FIRST.verified_stop + 1)),
                            'priced_leg_needs_original_stop')
        self.assert_book(staged, 0, 4, 0, 0, 200, 368)
        self.assertEqual(staged.unproved_steps, 1)
        self.j = Journal.reopen(self.path, SELL, self.j.head, 8)
        self.event(9, history(SELL, 1, early, 9), 'unproved_leg_holds_reserve')
        booked = self.event(10, Leg(SELL.scope, FIRST), 'deal_booked_once')
        self.assert_book(booked, 1, 3, 0, 3, 196, 368)
        row, = self.j.legs
        self.assertEqual((row.deal.at_s, row.first_seen_s, row.confirmed_s), (2, 7, 10))
        self.assertEqual(booked.verified_stop, 108_110)

    def test_child_process_recovers_pending_entry_and_writes_late_partial(self):
        self.quoted_then_claim()
        process = subprocess.run([sys.executable, '-B', '-c', '''
from dataclasses import asdict
import json, sys
from pathlib import Path
from EA.Tests.OfflineEntryHistory.cases import FIRST, SELL
from EA.Tests.OfflineEntryHistory.journal import Journal
from EA.Tests.OfflineEntryHistory.model import Event, Leg
from EA.Tests.OfflineRecoveryLab.recovery_ledger import Head
j = Journal.reopen(Path(sys.argv[1]), SELL, Head(int(sys.argv[2]), sys.argv[3]), 6)
before = asdict(j.view())
result = j.observe(Event(7, Leg(SELL.scope, FIRST)))
print(json.dumps(dict(before=before, result=result, new=asdict(j.head))))
''', str(self.path), str(self.j.head.revision), self.j.head.digest], cwd=Path(__file__).resolve().parents[3],
                                 check=True, capture_output=True, text=True, timeout=10)
        result = json.loads(process.stdout)
        before = result['before']
        self.assertEqual((before['reserved_steps'], before['opened_s'], before['fresh_history']), (4, 6, False))
        self.assertEqual(result['result'], 'deal_booked_once')
        _, restored = load(self.path, SELL, Head(**result['new']))
        self.assert_book(restored.view(), 1, 3, 0, 3, 196, 368)
        self.assertEqual((restored.legs[0].deal.at_s, restored.legs[0].first_seen_s), (2, 7))

    def test_audit_requires_post_open_time_and_updates_revision_without_replay(self):
        n = self.quoted_then_claim()
        self.j = Journal.reopen(self.path, SELL, self.j.head, 6)
        self.event(6, history(SELL, 1, n, 6), 'history_not_current_after_open')
        self.event(7, history(SELL, 1, n, 7), 'history_revision_seen')
        self.event(8, history(SELL, 2, n, 5), 'history_not_current_after_open')
        self.event(9, replace(history(SELL, 3, n, 9), covered_through_s=3), 'history_incomplete_through_cutoff')
        self.assert_book(self.event(10, replace(history(SELL, 4, n, 10), complete=False),
                                    'history_incomplete_through_cutoff'), 0, 4, 0, 0, 200, 368)
        s = self.event(11, history(SELL, 5, n, 11), 'terminal_verified')
        self.assert_book(s, 0, 0, 4, 0, 0, 0)
        self.assertTrue(s.fresh_history)

    def test_complete_history_must_join_order_deal_position_and_stop(self):
        n = self.quoted_then_claim()
        self.event(6, Leg(SELL.scope, FIRST), 'deal_booked_once')
        self.event(7, history(SELL, 1, n, 7), 'history_does_not_join_book')
        corrected = notice(SELL, 2, 4, 'withdrawn', (FIRST,))
        self.event(8, corrected, 'terminal_claim_only')
        for rev, changes, code in ((2, {'position_steps': 0}, 'history_does_not_join_book'),
                                   (3, {'position_stop': None}, 'history_does_not_join_book'),
                                   (4, {'position_stop': float(FIRST.verified_stop)}, 'history_does_not_join_book'),
                                   (5, {'working_steps': 1}, 'history_does_not_join_book'),
                                   (6, {'deals': ()}, 'history_does_not_join_book'),
                                   (7, {'deals': (FIRST, FIRST)}, 'history_does_not_join_book'),
                                   (8, {'notice_revision': 1}, 'current_terminal_notice_needed')):
            with self.subTest(changes=changes):
                failed = self.event(9, replace(history(SELL, rev, corrected, 9, (FIRST,)), **changes), code)
                self.assert_book(failed, 1, 3, 0, 3, 196, 368)
        ready = self.event(10, history(SELL, 9, corrected, 10, (FIRST,)), 'terminal_verified')
        self.assert_book(ready, 1, 0, 3, 3, 46, 92)

    def test_history_can_surface_a_leg_but_cannot_prove_it_or_discard_it(self):
        early = self.quoted_then_claim()
        s = self.event(6, history(SELL, 1, early, 6, (FIRST,)), 'unproved_leg_holds_reserve')
        self.assert_book(s, 0, 4, 0, 0, 200, 368)
        self.assertEqual(s.unproved_steps, 1)
        self.j = Journal.reopen(self.path, SELL, self.j.head, 7)
        s = self.event(8, history(SELL, 2, early, 8), 'unproved_leg_holds_reserve')
        self.assertEqual(s.unproved_steps, 1)
        self.event(9, Leg(SELL.scope, FIRST), 'deal_booked_once')
        correct = notice(SELL, 2, 4, 'withdrawn', (FIRST,))
        self.event(10, correct, 'terminal_claim_only')
        self.assert_book(self.event(11, history(SELL, 3, correct, 11, (FIRST,)), 'terminal_verified'),
                         1, 0, 3, 3, 46, 92)

    def test_unexplained_reported_position_stays_on_review_even_after_empty_read(self):
        n = self.quoted_then_claim()
        s = self.event(6, replace(history(SELL, 1, n, 6), position_steps=1), 'unjoined_position_reported')
        self.assert_book(s, 0, 4, 0, 0, 200, 368)
        self.j = Journal.reopen(self.path, SELL, self.j.head, 7)
        self.assert_book(self.event(8, history(SELL, 2, n, 8), 'review_hold'), 0, 4, 0, 0, 200, 368)
        self.assertEqual(self.j.view().hold, 'unjoined_position_reported')

    def test_foreign_scope_ticket_and_symbol_never_join(self):
        n = self.quoted_then_claim()
        for evidence in (Leg(GAP.scope, FIRST), Leg(SELL.scope, replace(FIRST, ticket_id=1)),
                         Leg(SELL.scope, replace(FIRST, symbol='BTCUSD'))):
            self.event(6, evidence, 'leg_not_matched')
        self.event(7, replace(n, key=replace(n.key, order_id=1)), 'notice_not_matched')
        self.event(8, replace(history(SELL, 1, n, 8), key=GAP.key), 'history_not_matched')
        self.assert_book(self.j.view(), 0, 4, 0, 0, 200, 368)
        self.assertEqual(self.j.view().history_revision, 0)

    def test_cancel_and_expiry_cutoffs_are_exclusive(self):
        self.event(2, QUOTE, 'pricing_evidence_saved_only')
        self.event(3, Cue('cancel_request'), 'cancel_request_recorded')
        self.event(3, notice(SELL, 1, 3, 'withdrawn'), 'notice_cutoff_not_supported')
        self.event(4, replace(QUOTE, second=4), 'pricing_evidence_saved_only')
        late_at_cutoff = deal(SELL, 4, 108_074)
        self.event(5, Leg(SELL.scope, late_at_cutoff), 'deal_booked_once')
        self.event(6, notice(SELL, 1, 4, 'expired', (late_at_cutoff,)), 'notice_cutoff_not_supported')
        n = notice(SELL, 2, 4, 'withdrawn', (late_at_cutoff,))
        self.event(6, n, 'terminal_claim_only')
        s = self.event(7, history(SELL, 1, n, 7, (late_at_cutoff,)), 'history_does_not_join_book')
        self.assert_book(s, 1, 3, 0, 3, 196, 368)

    def test_exact_price_depth_and_fees_are_not_inferred_from_delayed_report(self):
        for position, changed in enumerate(({'price': 108_073}, {'steps': 2, 'fee_cents': 6}, {'fee_cents': 0}), 1):
            with self.subTest(changed=changed):
                self.j = Journal.create(self.path.with_name(f'changed-{position}.json'), SELL)
                self.quoted_then_claim()
                s = self.event(6, Leg(SELL.scope, replace(FIRST, **changed)), 'execution_outside_saved_terms')
                self.assert_book(s, 0, 4, 0, 0, 200, 368)
                self.assertEqual(s.phase, 'review_hold')

    def test_new_id_cannot_spend_the_same_quote_or_change_booked_facts(self):
        self.quoted_then_claim()
        self.event(6, Leg(SELL.scope, FIRST), 'deal_booked_once')
        self.event(7, Leg(SELL.scope, replace(FIRST, verified_stop=None)), 'deal_already_booked')
        self.event(8, Leg(SELL.scope, replace(FIRST, deal_id=902)), 'quantity_or_liquidity_conflict')
        self.event(9, Leg(SELL.scope, replace(FIRST, fee_cents=4)), 'deal_id_disputed')
        self.assert_book(self.j.view(), 1, 3, 0, 3, 196, 368)
        self.assertEqual(self.j.legs[0].deal, FIRST)

    def test_gap_and_expiry_cannot_be_repaired_by_backdated_quote_or_clock(self):
        self.j = Journal.create(self.path.with_name('gap.json'), GAP)
        self.event(2, Cue('clock'), 'clock_only')
        self.event(3, Quote(3, 108_063, 108_069, 1, 4), 'window_ended_evidence_required')
        n = notice(GAP, 1, 3, 'expired')
        self.event(4, n, 'terminal_claim_only')
        before = self.j.head
        self.event(2, Quote(2, 108_063, 108_069, 1, 4), 'observation_refused')
        self.assertEqual(self.j.head, before)
        self.assertEqual(self.j.offers, ())
        self.event(5, Leg(GAP.scope, deal(GAP, 2, 108_070)), 'execution_without_saved_quote')
        self.j = Journal.reopen(self.j.path, GAP, self.j.head, 6)
        self.assert_book(self.event(7, history(GAP, 1, n, 7), 'review_hold'), 0, 4, 0, 0, 224, 368)

    def test_new_leg_after_clear_recalls_remainder_not_confirmed_position(self):
        n = self.confirmed_then_closed(extra_quote=True)
        self.event(8, Leg(SELL.scope, FIRST), 'deal_already_booked')
        late = deal(SELL, 3, 108_074, deal_id=902)
        s = self.event(9, Leg(SELL.scope, late), 'new_deal_after_verified_withdrawal')
        self.assert_book(s, 1, 3, 0, 3, 196, 368)
        self.j = Journal.reopen(self.path, SELL, self.j.head, 10)
        s = self.event(11, history(SELL, 2, n, 11, (FIRST,)), 'review_hold')
        self.assert_book(s, 1, 3, 0, 3, 196, 368)
        self.assertEqual(s.hold, 'new_deal_after_verified_withdrawal')

    def test_current_complete_contradiction_recalls_previous_release(self):
        n = self.confirmed_then_closed()
        stale = self.event(8, replace(history(SELL, 2, n, 8, (FIRST,)), complete=False), 'history_incomplete_through_cutoff')
        self.assert_book(stale, 1, 0, 3, 3, 46, 92)
        s = self.event(9, replace(history(SELL, 3, n, 9, (FIRST,)), position_steps=2), 'verified_history_disputed')
        self.assert_book(s, 1, 3, 0, 3, 196, 368)
        self.assertFalse(s.fresh_history)

    def test_terminal_audit_age_and_booked_outcome_are_distinct(self):
        n = self.confirmed_then_closed()
        self.assertTrue(self.event(10, Cue('clock'), 'clock_only').fresh_history)
        self.assertFalse(self.event(11, Cue('clock'), 'clock_only').fresh_history)
        self.j = Journal.reopen(self.path, SELL, self.j.head, 12)
        self.assert_book(self.j.view(), 1, 0, 3, 3, 46, 92)
        self.event(12, history(SELL, 1, n, 12, (FIRST,)), 'history_revision_seen')
        s = self.event(13, history(SELL, 2, n, 13, (FIRST,)), 'verified_history_refreshed')
        self.assertTrue(s.fresh_history)
        self.assert_book(s, 1, 0, 3, 3, 46, 92)

    def test_two_late_leg_arrival_orders_and_claim_arrival_permutations(self):
        vectors = 0
        for seed, q1, q2, unit1, unit2 in (
            (EXPIRY, Quote(2, 108_049, 108_054, 1, 0), Quote(3, 108_050, 108_055, 1, 0), 35, 36),
            (SELL, QUOTE, Quote(3, 108_073, 108_078, 1, 0), 46, 48),
        ):
            for first in range(1, 4):
                for second in range(1, 5 - first):
                    d1 = deal(seed, 2, q1.ask + q1.slip if seed is EXPIRY else q1.bid - q1.slip, deal_id=902, steps=first)
                    d2 = deal(seed, 3, q2.ask + q2.slip if seed is EXPIRY else q2.bid - q2.slip, steps=second)
                    n = notice(seed, 1, 5, 'withdrawn', (d1, d2))
                    for arrivals in permutations((Leg(seed.scope, d1), Leg(seed.scope, d2), n, Cue('entry_receipt'))):
                        vectors += 1
                        book = Ledger(seed)
                        with self.subTest(side=seed.plan.side, first=first, second=second, first_arrival=type(arrivals[0]).__name__):
                            for e in (Event(2, replace(q1, depth_steps=first)), Event(3, replace(q2, depth_steps=second)),
                                      Event(4, Cue('cancel_request')), Event(5, Cue('restart'))):
                                book.observe(e)
                            for time, row in enumerate(arrivals, 6):
                                book.observe(Event(time, row))
                                self.assertEqual(book.view().withdrawn_steps, 0)
                            self.assertEqual(book.observe(Event(10, history(seed, 1, n, 10, (d1, d2)))), 'terminal_verified')
                            self.assert_book(book.view(), first + second, 0, 4 - first - second, (first + second) * 3,
                                             first * unit1 + second * unit2, (first + second) * 92)
        self.assertEqual(vectors, 288)

    def test_protected_volume_and_unproved_legs_cannot_overfill_request(self):
        for t in (2, 3, 4):
            self.event(t, replace(QUOTE, second=t, depth_steps=3), 'pricing_evidence_saved_only')
        self.event(5, Leg(SELL.scope, deal(SELL, 2, 108_074, steps=3)), 'deal_booked_once')
        self.event(6, Leg(SELL.scope, replace(deal(SELL, 3, 108_074, deal_id=902), verified_stop=None)),
                   'priced_leg_needs_original_stop')
        s = self.event(7, Leg(SELL.scope, deal(SELL, 4, 108_074, deal_id=903)), 'quantity_or_liquidity_conflict')
        self.assert_book(s, 3, 1, 0, 9, 188, 368)
        self.assertEqual(s.unproved_steps, 1)

    def test_journal_verifies_independent_head_scope_size_and_replay(self):
        self.quoted_then_claim()
        payload, head = self.path.read_bytes(), self.j.head
        for expected in (None, Head(head.revision + 1, head.digest), Head(head.revision, '0' * 64)):
            with self.assertRaises(InvalidCheckpoint):
                load(self.path, SELL, expected)
        with self.assertRaises(InvalidCheckpoint):
            load(self.path, GAP, head)
        malformed = json.loads(payload)
        malformed['events'][-1]['at'] = 1
        tampered = canonical_json(malformed)
        for data, expected in ((payload[:-1], head), (b' ' * (MAX_BYTES + 1), head),
                               (tampered, Head(head.revision, sha256(tampered).hexdigest()))):
            self.path.write_bytes(data)
            with self.assertRaises(InvalidCheckpoint):
                load(self.path, SELL, expected)
        self.path.write_bytes(payload)
        with self.assertRaises(InvalidCheckpoint):
            Journal.reopen(self.path, SELL, head, 4)
        with self.assertRaises(InvalidCheckpoint):
            Journal.create(self.path, SELL)
        self.assertEqual(self.path.read_bytes(), payload)

    def test_replacement_failure_does_not_publish_terminal_transition(self):
        n = self.quoted_then_claim()
        payload, head = self.path.read_bytes(), self.j.head
        with patch('EA.Tests.OfflineEntryHistory.journal.replace_scratch_file', side_effect=OSError('fixture disk fault')):
            s = self.event(6, history(SELL, 1, n, 6), 'checkpoint_unavailable')
        self.assertEqual(self.path.read_bytes(), payload)
        self.assertEqual(self.j.head, head)
        self.assert_book(s, 0, 4, 0, 0, 200, 368)
        self.assertFalse(s.fresh_history)

    def test_stale_writer_is_refused_and_does_not_overwrite_restart(self):
        self.confirmed_then_closed()
        original = self.j
        self.j = Journal.reopen(self.path, SELL, self.j.head, 8)
        payload = self.path.read_bytes()
        self.assertEqual(original.observe(Event(8, Cue('clock'))), 'checkpoint_unavailable')
        self.assertEqual(self.path.read_bytes(), payload)
        self.assert_book(original.view(), 1, 3, 0, 3, 196, 368)
        self.assert_book(self.j.view(), 1, 0, 3, 3, 46, 92)

    def test_journal_bound_fails_closed(self):
        with patch('EA.Tests.OfflineEntryHistory.journal.MAX_RECORDS', 2):
            self.event(1, Cue('clock'), 'clock_only')
            self.event(2, QUOTE, 'pricing_evidence_saved_only')
            old = self.path.read_bytes()
            self.assert_book(self.event(3, Cue('cancel_request'), 'journal_bound_reached'), 0, 4, 0, 0, 200, 368)
            self.assertEqual(self.path.read_bytes(), old)

    def test_walkthroughs_report_three_distinct_verified_or_held_endings(self):
        stories = walkthroughs()
        self.assertEqual([len(s['frames']) for s in stories], [14, 6, 6])
        late, gap, disputed = [s['frames'][-1]['ledger'] for s in stories]
        self.assertEqual((late['confirmed_steps'], late['withdrawn_steps'], late['fresh_history']), (1, 3, False))
        for held in (gap, disputed):
            self.assertEqual((held['phase'], held['reserved_steps'], held['withdrawn_steps']), ('review_hold', 4, 0))


if __name__ == '__main__':
    unittest.main()
