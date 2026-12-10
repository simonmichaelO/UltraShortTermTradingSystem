"""Paired accounting, scoped late evidence, and atomic scratch-file restart checks."""

from dataclasses import replace
from hashlib import sha256
from itertools import combinations, product
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from EA.Tests.OfflineEntryHistory.cases import deal, history, notice
from EA.Tests.OfflineEntryHistory.model import Cue, Leg
from EA.Tests.OfflinePairedOrders.book import Mark, Observation, OnOrder, OrderFacts, PairBook
from EA.Tests.OfflinePairedOrders.cases import (
    A, B, BUY_EARLY, BUY_END, BUY_FACTS, BUY_LEG, BUY_QUOTE, CANDIDATE, CARRY, SCOPE, SEED,
    SELL_END, SELL_FACTS, SELL_LEG, SELL_QUOTE, account_read, leg, scoped, start_ready, walkthroughs,
)
from EA.Tests.OfflinePairedOrders.journal import MAX_BYTES, PairJournal, load
from EA.Tests.OfflineRecoveryLab.recovery_ledger import Head, InvalidCheckpoint, canonical_json


def quantities(v):
    return tuple((r['quantity']['confirmed_steps'], r['quantity']['reserved_steps'], r['quantity']['withdrawn_steps'])
                 for r in v['orders'])


def projected(v):
    return tuple(v['report']['projected'][key] for key in ('loss', 'margin'))


class PairChecks(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix='tickframe-pair-qa-')
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'pair.json'
        self.j = PairJournal.create(self.path, SEED)

    def take(self, at, data, want):
        self.assertEqual(self.j.observe(Observation(at, data)), want)
        return self.j.review(CANDIDATE)

    def price_both(self):
        self.take(2, SELL_QUOTE, 'shared_quote_saved')
        self.take(3, replace(SELL_QUOTE, second=3), 'shared_quote_saved')
        self.take(3, scoped(A, Cue('cancel_request')), 'cancel_request_recorded')
        self.take(3, scoped(A, Cue('cancel_receipt')), 'cancel_receipt_only')
        self.take(4, BUY_QUOTE, 'shared_quote_saved')

    def settle_sell(self):
        self.price_both()
        self.take(5, leg(A, SELL_LEG), 'deal_booked_once')
        self.take(5, scoped(A, SELL_END), 'terminal_claim_only')
        return self.take(6, scoped(A, history(A, 1, SELL_END, 6, (SELL_LEG,))), 'terminal_verified')

    def ready(self):
        self.j = start_ready(self.path.with_name('ready.json')).journal
        return self.j.review(CANDIDATE)

    def test_both_opposite_reserves_and_carry_positions_count_in_full(self):
        s = self.j.review(CANDIDATE)
        self.assertEqual(quantities(s), ((0, 4, 0), (0, 4, 0)))
        self.assertEqual((s['report']['loss'], s['report']['margin'], s['slots']), (3234, 5460, 4))
        self.assertEqual(projected(s), (4234, 7460))
        self.assertEqual(s['report']['vetoes'], ['loss_cap', 'margin_cap'])
        self.assertEqual((s['equity_cents'], s['cash_cents']), (10_000, 8000))
        self.price_both()
        self.assertEqual(quantities(self.j.review(CANDIDATE)), quantities(s))

    def test_sell_withdrawal_does_not_free_buy_or_erase_sell_position(self):
        s = self.settle_sell()
        self.assertEqual(quantities(s), ((1, 0, 3), (0, 4, 0)))
        self.assertEqual(projected(s), (4080, 7184))
        self.assertEqual((s['fees_cents'], s['cash_cents'], s['slots']), (3, 7997, 4))
        self.assertTrue(s['orders'][0]['quantity']['fresh_history'])
        self.assertFalse(s['orders'][1]['quantity']['fresh_history'])

    def test_zero_fill_withdrawal_frees_only_its_own_slot(self):
        self.price_both()
        n = notice(A, 1, 4, 'withdrawn')
        self.take(5, scoped(A, n), 'terminal_claim_only')
        s = self.take(6, scoped(A, history(A, 1, n, 6)), 'terminal_verified')
        self.assertEqual(quantities(s), ((0, 0, 4), (0, 4, 0)))
        self.assertEqual((s['slots'], s['fees_cents']), (3, 0))
        self.assertIn('unresolved_orders', s['gates'])

    def test_account_snapshot_cannot_omit_other_order_or_make_pending_order_terminal(self):
        self.settle_sell()
        self.take(7, account_read(1, 7, (SELL_FACTS,)), 'account_read_does_not_join_both')
        actual_pending = OrderFacts(B.key, 0, 4, 0, (), None)
        claimed_flat = replace(actual_pending, working_steps=0, withdrawn_steps=4)
        self.take(7, account_read(2, 7, (SELL_FACTS, claimed_flat)), 'account_read_does_not_join_both')
        s = self.take(8, account_read(3, 8, (SELL_FACTS, actual_pending)), 'account_read_waits_for_orders')
        self.assertEqual(quantities(s), ((1, 0, 3), (0, 4, 0)))
        self.assertFalse(s['account_read_fresh'])
        self.assertIn('unresolved_orders', s['gates'])

    def test_delayed_buy_withdrawal_needs_original_stop_and_its_own_history(self):
        self.settle_sell()
        self.j = PairJournal.reopen(self.path, SEED, self.j.head, 8)
        self.take(9, scoped(B, BUY_EARLY), 'terminal_claim_only')
        s = self.take(10, leg(B, replace(BUY_LEG, verified_stop=None)), 'priced_leg_needs_original_stop')
        self.assertEqual(quantities(s), ((1, 0, 3), (0, 4, 0)))
        self.assertEqual((s['fees_cents'], s['orders'][1]['quantity']['unproved_steps']), (3, 2))
        self.take(11, leg(B, BUY_LEG), 'deal_booked_once')
        s = self.take(12, scoped(B, history(B, 1, BUY_EARLY, 12)), 'history_does_not_join_book')
        self.assertEqual(quantities(s), ((1, 0, 3), (2, 2, 0)))
        self.assertEqual((projected(s), s['fees_cents'], s['slots']), ((4076, 7184), 9, 4))
        self.take(12, scoped(B, BUY_END), 'terminal_claim_only')
        s = self.take(13, scoped(B, history(B, 2, BUY_END, 13, (BUY_LEG,))), 'terminal_verified')
        self.assertEqual(quantities(s), ((1, 0, 3), (2, 0, 2)))
        self.assertEqual(projected(s), (4000, 7000))
        self.assertEqual(s['status'], 'blocked')
        self.assertIn('order_history_not_fresh', s['gates'])  # A did not inherit B's current read.

    def test_projection_exact_caps_and_one_cent_refusals_after_both_reconcile(self):
        s = self.ready()
        self.assertEqual(s['status'], 'fits_offline_review')
        self.assertEqual((s['report']['caps'], s['report']['projected']),
                         ({'single': 1000, 'loss': 4000, 'margin': 7000}, {'single': 1000, 'loss': 4000, 'margin': 7000}))
        self.assertEqual(quantities(s), ((1, 0, 3), (2, 0, 2)))
        self.assertEqual((s['fees_cents'], s['cash_cents'], s['equity_cents'], s['slots']), (9, 7991, 10_000, 4))
        for pending, vetoes in ((replace(CANDIDATE, loss_cents=1001), ['single_cap', 'loss_cap']),
                                (replace(CANDIDATE, margin_cents=2001), ['margin_cap']),
                                (replace(CANDIDATE, symbol='XAUUSD'), ['symbol_not_selected'])):
            with self.subTest(candidate=pending):
                self.assertEqual(self.j.review(pending)['report']['vetoes'], vetoes)
                self.assertEqual(quantities(self.j.review(pending)), quantities(s))

    def test_shared_slot_count_for_fragments_does_not_drop_distinct_order_ticket(self):
        book = PairBook(replace(SEED, carry=(*CARRY, replace(CARRY[-1], key=407, loss_cents=1, margin_cents=1))))
        self.assertEqual(book.review(CANDIDATE)['slots'], 5)
        self.assertIn('slots_occupied', book.review(CANDIDATE)['report']['vetoes'])
        self.settle_sell()
        self.take(9, leg(B, BUY_LEG), 'deal_booked_once')
        self.assertEqual(self.j.review(CANDIDATE)['slots'], 4)

    def test_misrouted_facts_do_not_change_either_order(self):
        self.price_both()
        for record, code in ((OnOrder(A.key, Leg(SCOPE, BUY_LEG)), 'order_evidence_not_matched'),
                             (OnOrder(A.key, BUY_END), 'order_evidence_not_matched'),
                             (OnOrder(A.key, history(B, 80, BUY_EARLY, 9)), 'order_evidence_not_matched'),
                             (OnOrder(replace(A.key, ticket_id=B.key.ticket_id), Cue('cancel_receipt')), 'order_not_matched'),
                             (OnOrder(replace(B.key, scope='fixture-foreign'), BUY_END), 'order_not_matched'),
                             (OnOrder(A.key, Leg(SCOPE, replace(SELL_LEG, order_id=float(A.key.order_id)))),
                              'order_evidence_not_matched')):
            with self.subTest(record=record):
                self.assertEqual(quantities(self.take(9, record, code)), ((0, 4, 0), (0, 4, 0)))
        self.assertEqual(self.j.review(CANDIDATE)['fees_cents'], 0)

    def test_global_deal_id_collision_rejects_second_booking_and_holds_account(self):
        self.settle_sell()
        collided = replace(BUY_LEG, deal_id=SELL_LEG.deal_id)
        s = self.take(9, leg(B, collided), 'account_deal_id_conflict')
        self.assertEqual(quantities(s), ((1, 3, 0), (0, 4, 0)))
        self.assertEqual((s['fees_cents'], s['cash_cents']), (3, 7997))
        self.assertIn('account_deal_id_conflict', s['gates'])
        self.j = PairJournal.reopen(self.path, SEED, self.j.head, 10)
        self.assertEqual(quantities(self.take(11, leg(B, BUY_LEG), 'account_identity_review_hold')), quantities(s))

    def test_same_deal_id_hidden_inside_history_cannot_be_staged_on_other_order(self):
        self.settle_sell()
        collided = replace(BUY_LEG, deal_id=SELL_LEG.deal_id)
        self.take(9, scoped(B, BUY_EARLY), 'terminal_claim_only')
        s = self.take(10, scoped(B, history(B, 1, BUY_EARLY, 10, (collided,))), 'account_deal_id_conflict')
        self.assertEqual((s['fees_cents'], s['orders'][1]['legs']), (3, []))
        self.assertIn('order_review_hold', s['gates'])

    def test_late_sell_dispute_recalls_only_sell_and_does_not_double_book(self):
        ready = self.ready()
        s = self.take(15, leg(A, deal(A, 3, 108_074, deal_id=933)), 'new_deal_after_verified_withdrawal')
        self.assertEqual(quantities(s), ((1, 3, 0), (2, 0, 2)))
        self.assertEqual(projected(s), (4150, 7276))
        self.assertEqual((s['fees_cents'], s['cash_cents']), (ready['fees_cents'], ready['cash_cents']))
        self.assertTrue(s['orders'][1]['quantity']['fresh_history'])
        self.assertEqual(s['orders'][1]['legs'], ready['orders'][1]['legs'])
        self.j = PairJournal.reopen(self.j.path, SEED, self.j.head, 16)
        restored = self.j.review(CANDIDATE)
        self.assertEqual(quantities(restored), quantities(s))
        self.assertFalse(restored['account_read_fresh'])

    def test_matching_duplicate_leg_does_not_rebook_or_change_other_order(self):
        s = self.ready()
        self.take(15, leg(A, SELL_LEG), 'deal_already_booked')
        again = self.take(15, leg(B, BUY_LEG), 'deal_already_booked')
        self.assertEqual(quantities(again), quantities(s))
        self.assertEqual((again['status'], again['fees_cents']), ('fits_offline_review', 9))

    def test_current_aggregate_read_demands_exact_order_keys_sets_and_carry(self):
        self.ready()
        for rev, changes in enumerate(({'orders': (BUY_FACTS, SELL_FACTS)}, {'orders': (SELL_FACTS, SELL_FACTS)},
                                       {'orders': (replace(SELL_FACTS, stop=None), BUY_FACTS)},
                                       {'orders': (SELL_FACTS, replace(BUY_FACTS, filled_steps=2.0))},
                                       {'orders': (SELL_FACTS, replace(BUY_FACTS, deal_ids=()))}, {'carry': ()}), start=3):
            with self.subTest(changes=changes):
                s = self.take(15, replace(account_read(rev, 15), **changes), 'account_read_does_not_join_both')
                self.assertEqual(quantities(s), ((1, 0, 3), (2, 0, 2)))
                self.assertIn('complete_account_read_needed', s['gates'])
        self.take(15, account_read(9, 15, complete=False), 'account_read_not_current_and_complete')
        self.take(15, account_read(9, 15), 'account_read_revision_seen')
        self.assertEqual(self.take(15, account_read(10, 15), 'paired_account_read_verified')['status'], 'fits_offline_review')

    def test_revised_order_history_requires_a_new_account_join(self):
        original = self.ready()
        updated = self.take(15, scoped(A, history(A, 3, SELL_END, 15, (SELL_LEG,))), 'verified_history_refreshed')
        self.assertEqual(quantities(updated), quantities(original))
        self.assertEqual(updated['gates'], ('complete_account_read_needed',))
        self.take(15, account_read(2, 15), 'account_read_revision_seen')
        self.assertEqual(self.take(15, account_read(3, 15), 'paired_account_read_verified')['status'], 'fits_offline_review')

    def test_restart_and_proof_age_do_not_erase_accounting_or_allow_cached_gate(self):
        s = self.ready()
        aged = self.take(18, Cue('clock'), 'clock_only')
        self.assertEqual(quantities(aged), quantities(s))
        self.assertIn('fresh_equity_needed', aged['gates'])
        self.assertIn('complete_account_read_needed', aged['gates'])
        self.j = PairJournal.reopen(self.j.path, SEED, self.j.head, 19)
        self.take(19, account_read(3, 19), 'account_read_not_current_and_complete')
        self.take(20, account_read(3, 20), 'account_read_revision_seen')
        self.take(20, account_read(4, 20), 'account_read_waits_for_orders')
        self.assertFalse(self.j.review(CANDIDATE)['orders'][0]['quantity']['fresh_history'])

    def test_reopen_clears_proof_that_would_otherwise_still_be_current(self):
        self.ready()
        recent = self.take(15, Cue('clock'), 'clock_only')
        self.assertEqual(recent['status'], 'fits_offline_review')  # Sell history is exactly 3 s old.
        self.j = PairJournal.reopen(self.j.path, SEED, self.j.head, 15)
        restored = self.j.review(CANDIDATE)
        self.assertEqual((quantities(restored), projected(restored), restored['fees_cents']),
                         (quantities(recent), projected(recent), recent['fees_cents']))
        self.assertEqual(restored['gates'], ('order_history_not_fresh', 'complete_account_read_needed', 'fresh_equity_needed'))
        self.take(16, scoped(A, history(A, 3, SELL_END, 16, (SELL_LEG,))), 'verified_history_refreshed')
        self.take(16, scoped(B, history(B, 3, BUY_END, 16, (BUY_LEG,))), 'verified_history_refreshed')
        read = self.take(16, account_read(3, 16), 'paired_account_read_verified')
        self.assertEqual(read['gates'], ('fresh_equity_needed',))
        self.take(16, Mark(SCOPE, 2, 16, 10_000), 'equity_observed')
        self.assertEqual(self.take(19, Cue('clock'), 'clock_only')['status'], 'fits_offline_review')
        self.assertEqual(self.take(20, Cue('clock'), 'clock_only')['gates'], restored['gates'])

    def test_current_equity_watermark_is_not_cash_and_is_not_retimed(self):
        self.ready()
        self.j = PairJournal.reopen(self.j.path, SEED, self.j.head, 15)
        self.take(15, Mark(SCOPE, 2, 15, 10_000), 'equity_not_current')
        self.take(16, Mark(SCOPE, 2, 16, 10_000), 'equity_revision_seen')
        unpriced = self.take(16, Mark(SCOPE, 3, 16, 0), 'equity_nonpositive')
        self.assertFalse(unpriced['equity_fresh'])
        self.assertIn('daily_drawdown', unpriced['gates'])
        s = self.take(17, Mark(SCOPE, 4, 17, 9900), 'equity_observed')
        self.assertEqual((s['equity_cents'], s['cash_cents'], s['report']['caps']['margin']), (9900, 7991, 6930))
        self.assertIn('daily_drawdown', s['gates'])

    def test_day_drawdown_exact_boundary_latches_through_restart_and_rebound(self):
        self.ready()
        s = self.take(15, Mark(SCOPE, 2, 15, 6001), 'equity_observed')
        self.assertNotIn('daily_drawdown', s['gates'])
        s = self.take(15, Mark(SCOPE, 3, 15, 6000), 'equity_observed')
        self.assertIn('daily_drawdown', s['gates'])
        self.j = PairJournal.reopen(self.j.path, SEED, self.j.head, 16)
        self.take(17, scoped(A, history(A, 3, SELL_END, 17, (SELL_LEG,))), 'verified_history_refreshed')
        self.take(17, scoped(B, history(B, 3, BUY_END, 17, (BUY_LEG,))), 'verified_history_refreshed')
        self.take(17, Mark(SCOPE, 4, 17, 10_000), 'equity_observed')
        s = self.take(17, account_read(3, 17), 'paired_account_read_verified')
        self.assertEqual((s['gates'], s['report']['vetoes'], s['status']), (('daily_drawdown',), [], 'blocked'))

    def test_other_daily_latch_does_not_depend_on_order_results(self):
        self.ready()
        s = self.take(15, Mark(SCOPE, 2, 15, 160_000), 'equity_observed')
        self.assertEqual((s['report']['vetoes'], s['gates']), ([], ('daily_target',)))
        self.assertEqual(quantities(s), ((1, 0, 3), (2, 0, 2)))

    def test_cross_order_interleavings_preserve_other_allocations_and_exact_totals(self):
        count = 0
        a = (leg(A, SELL_LEG), scoped(A, SELL_END), scoped(A, history(A, 1, SELL_END, 9, (SELL_LEG,))))
        b = (leg(B, BUY_LEG), scoped(B, BUY_END), scoped(B, history(B, 1, BUY_END, 9, (BUY_LEG,))))
        for swap_a, swap_b in product((False, True), repeat=2):
            x = (a[1], a[0], a[2]) if swap_a else a
            y = (b[1], b[0], b[2]) if swap_b else b
            for left in combinations(range(6), 3):
                count += 1
                with self.subTest(sell_slots=left, sell_claim_first=swap_a, buy_claim_first=swap_b):
                    book = PairBook(SEED)
                    for at, data in ((2, SELL_QUOTE), (3, scoped(A, Cue('cancel_request'))),
                                     (4, BUY_QUOTE), (8, Cue('restart'))):
                        book.observe(Observation(at, data))
                    streams = (iter(x), iter(y))
                    for i in range(6):
                        route = 0 if i in left else 1
                        before = quantities(book.review(CANDIDATE))
                        book.observe(Observation(9, next(streams[route])))
                        s = book.review(CANDIDATE)
                        self.assertEqual(quantities(s)[1 - route], before[1 - route])
                        self.assertEqual(s['status'], 'blocked')
                    self.assertEqual(quantities(s), ((1, 0, 3), (2, 0, 2)))
                    self.assertEqual((projected(s), s['fees_cents']), ((4000, 7000), 9))
                    book.observe(Observation(10, Mark(SCOPE, 1, 10, 10_000)))
                    self.assertEqual(book.observe(Observation(10, account_read(1, 10))), 'paired_account_read_verified')
                    self.assertEqual(book.review(CANDIDATE)['status'], 'fits_offline_review')
        self.assertEqual(count, 80)

    def test_child_reopens_one_file_with_both_reserves_and_books_only_late_buy(self):
        self.settle_sell()
        result = subprocess.run([sys.executable, '-B', '-c', '''
from dataclasses import asdict
import json, sys
from pathlib import Path
from EA.Tests.OfflinePairedOrders.cases import B, BUY_LEG, CANDIDATE, SEED, leg
from EA.Tests.OfflinePairedOrders.book import Observation
from EA.Tests.OfflinePairedOrders.journal import PairJournal
from EA.Tests.OfflineRecoveryLab.recovery_ledger import Head
j = PairJournal.reopen(Path(sys.argv[1]), SEED, Head(int(sys.argv[2]), sys.argv[3]), 8)
before = j.review(CANDIDATE)
result = j.observe(Observation(9, leg(B, BUY_LEG)))
print(json.dumps(dict(before=before, result=result, head=asdict(j.head))))
''', str(self.path), str(self.j.head.revision), self.j.head.digest], cwd=Path(__file__).resolve().parents[3],
                                check=True, capture_output=True, text=True, timeout=10)
        child = json.loads(result.stdout)
        self.assertEqual(quantities(child['before']), ((1, 0, 3), (0, 4, 0)))
        self.assertFalse(child['before']['account_read_fresh'])
        self.assertEqual(child['result'], 'deal_booked_once')
        _, restored = load(self.path, SEED, Head(**child['head']))
        self.assertEqual(quantities(restored.review(CANDIDATE)), ((1, 0, 3), (2, 2, 0)))
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_failed_atomic_replace_publishes_neither_a_half_transition_nor_a_clear_gate(self):
        self.settle_sell()
        self.take(9, leg(B, BUY_LEG), 'deal_booked_once')
        self.take(9, scoped(B, BUY_END), 'terminal_claim_only')
        before, head = self.path.read_bytes(), self.j.head
        with patch('EA.Tests.OfflineRecoveryLab.recovery_ledger.os.replace', side_effect=OSError('fixture replace failed')):
            s = self.take(10, scoped(B, history(B, 1, BUY_END, 10, (BUY_LEG,))), 'pair_checkpoint_unavailable')
        self.assertEqual((self.path.read_bytes(), self.j.head), (before, head))
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        self.assertEqual(quantities(s), ((1, 3, 0), (2, 2, 0)))  # Writer cannot trust any withdrawal.
        self.assertIn('checkpoint_unavailable', s['gates'])
        _, prior = load(self.path, SEED, head)
        self.assertEqual(quantities(prior.review(CANDIDATE)), ((1, 0, 3), (2, 2, 0)))
        self.assertEqual(prior.review(CANDIDATE)['fees_cents'], 9)

    def test_independent_head_wrong_pair_and_bad_prefix_fail_as_one_file(self):
        self.settle_sell()
        valid, head = self.path.read_bytes(), self.j.head
        for seed, digest in ((replace(SEED, orders=(B, A)), head), (SEED, Head(head.revision, '0' * 64)),
                             (SEED, Head(head.revision - 1, head.digest))):
            with self.assertRaises(InvalidCheckpoint):
                PairJournal.reopen(self.path, seed, digest, 8)
        data = json.loads(valid)
        data['events'][-1]['at'] = 1
        bad = canonical_json(data)
        self.path.write_bytes(bad)
        with self.assertRaises(InvalidCheckpoint):
            PairJournal.reopen(self.path, SEED, Head(head.revision, sha256(bad).hexdigest()), 8)
        self.assertEqual(self.path.read_bytes(), bad)

    def test_missing_oversized_or_duplicate_field_checkpoint_does_not_reopen(self):
        self.settle_sell()
        valid, head = self.path.read_bytes(), self.j.head
        self.path.unlink()
        with self.assertRaises(InvalidCheckpoint):
            PairJournal.reopen(self.path, SEED, head, 8)
        self.assertFalse(self.path.exists())
        for data in (b' ' * (MAX_BYTES + 1), valid[:-1] + b',"events":[]}'):
            self.path.write_bytes(data)
            with self.assertRaises(InvalidCheckpoint):
                PairJournal.reopen(self.path, SEED, Head(head.revision, sha256(data).hexdigest()), 8)
            self.assertEqual(self.path.read_bytes(), data)

    def test_record_or_byte_budget_exhaustion_leaves_prior_both_order_prefix(self):
        self.settle_sell()
        before, head = self.path.read_bytes(), self.j.head
        for bound, limit in (('MAX_RECORDS', head.revision), ('MAX_BYTES', len(before))):
            with self.subTest(bound=bound):
                events, last = load(self.path, SEED, head)
                self.j = PairJournal(self.path, SEED, head, events, last)
                with patch('EA.Tests.OfflinePairedOrders.journal.' + bound, limit):
                    s = self.take(8, Cue('clock'), 'pair_journal_bound')
                self.assertEqual(quantities(s), ((1, 3, 0), (0, 4, 0)))
                self.assertIn('checkpoint_unavailable', s['gates'])
                self.assertEqual((self.path.read_bytes(), self.j.head), (before, head))

    def test_stale_writer_cannot_overwrite_both_books_after_reopen(self):
        self.settle_sell()
        restored = PairJournal.reopen(self.path, SEED, self.j.head, 8)
        data = self.path.read_bytes()
        self.take(9, leg(B, BUY_LEG), 'pair_checkpoint_unavailable')
        self.assertEqual(self.path.read_bytes(), data)
        self.assertEqual(quantities(restored.review(CANDIDATE)), ((1, 0, 3), (0, 4, 0)))

    def test_invalid_pair_or_deposit_never_aliases_orders(self):
        for invalid in (replace(SEED, orders=(A, A)), replace(SEED, orders=(A, replace(B, scope='fixture-other'))),
                        replace(SEED, orders=(A, replace(B, plan=replace(B.plan, ticket_id=A.key.ticket_id)))),
                        replace(SEED, carry=(CARRY[0], CARRY[0])), replace(SEED, starting_cash_cents=True)):
            with self.subTest(binding=invalid), self.assertRaises(ValueError):
                PairBook(invalid)

    def test_shared_quote_cannot_backfill_after_another_order_observation(self):
        self.take(4, scoped(A, Cue('entry_receipt')), 'entry_receipt_only')
        original = self.j.head
        self.take(4, BUY_QUOTE, 'paired_observation_refused')
        self.take(3, BUY_QUOTE, 'paired_observation_refused')
        self.assertEqual(self.j.head, original)
        s = self.take(6, leg(B, BUY_LEG), 'execution_without_saved_quote')
        self.assertEqual(quantities(s), ((0, 4, 0), (0, 4, 0)))
        self.assertEqual(s['orders'][1]['quantity']['hold'], 'execution_without_saved_quote')

    def test_walkthroughs_cover_split_after_restart_dispute_and_day_lock(self):
        pair, recall, day = walkthroughs()
        self.assertEqual(tuple(len(s['frames']) for s in (pair, recall, day)), (14, 3, 4))
        self.assertEqual([s['frames'][-1]['review']['status'] for s in (pair, recall, day)],
                         ['fits_offline_review', 'blocked', 'blocked'])
        self.assertEqual(day['frames'][-1]['review']['gates'], ('daily_drawdown',))


if __name__ == '__main__':
    unittest.main()
