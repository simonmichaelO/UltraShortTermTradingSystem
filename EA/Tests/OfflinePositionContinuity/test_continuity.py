"""Prove that held positions, working entries, known closes, and cash remain distinct."""

from dataclasses import replace
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from EA.Tests.OfflineEntryHistory.cases import deal, history
from EA.Tests.OfflineEntryHistory.model import Cue
from EA.Tests.OfflinePairedOrders.book import Mark
from EA.Tests.OfflinePairedOrders.cases import BUY_QUOTE, SELL_QUOTE, account_read, leg, scoped
from EA.Tests.OfflinePositionContinuity.book import ContinuityBook, Event
from EA.Tests.OfflinePositionContinuity.cases import (
    B_END, B_IN, BUY, CANDIDATE, CLOSE, EXIT1, EXIT2, SEED, SELL, S_END, S_IN, SCOPE,
    close_read, scenarios, whole_read,
)
from EA.Tests.OfflinePositionContinuity.journal import ContinuityJournal, load
from EA.Tests.OfflineRecoveryLab.recovery_ledger import Head, InvalidCheckpoint, canonical_json

PRE_ENTRY = ((2, replace(SELL_QUOTE, depth_steps=4), 'shared_quote_saved'),
             (3, replace(SELL_QUOTE, second=3), 'shared_quote_saved'),
             (3, scoped(SELL, Cue('cancel_request')), 'cancel_request_recorded'),
             (4, BUY_QUOTE, 'shared_quote_saved'),
             (5, leg(SELL, S_IN), 'deal_booked_once'),
             (5, scoped(SELL, S_END), 'terminal_claim_only'))
SELL_JOIN = (6, scoped(SELL, history(SELL, 1, S_END, 6, (S_IN,))), 'terminal_verified')
ATTACH = (7, CLOSE, 'observed_close_linked')
BUY_EVENTS = (leg(BUY, B_IN), scoped(BUY, B_END))


def qty(review):
    return tuple(tuple(t[k] for k in ('filled_e6', 'open_e6', 'closed_e6', 'reserved_e6', 'entry_withdrawn_e6'))
                 for t in review['tickets'])


def projection(v):
    return v['report']['projected']['loss'], v['report']['projected']['margin']


def cash(v):
    return tuple(v[key] for key in ('cash_cents', 'realized_cents', 'entry_fee_cents', 'exit_fee_cents', 'unallocated_entry_fee_cents'))


class Checks(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix='tickframe-continuity-tests-')
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'fixture.json'
        self.j = ContinuityJournal.create(self.path, SEED)

    def review(self):
        return self.j.review(CANDIDATE)

    def take(self, at, data, want):
        self.assertEqual(self.j.observe(Event(at, data)), want)
        return self.review()

    def observed(self, plan=CLOSE):
        for event in (*PRE_ENTRY, SELL_JOIN, (7, plan, 'observed_close_linked')):
            self.take(*event)

    def partial(self):
        self.observed()
        return self.take(9, close_read(1, 9, (EXIT1,)), 'partial_close_joined')

    def close_and_buy(self, stop=True):
        self.partial()
        self.take(12, Mark(SCOPE, 1, 12, 10_500), 'equity_observed')
        self.take(12, close_read(2, 12, (EXIT1, EXIT2), stop=stop), 'close_outcome_joined')
        self.take(13, BUY_EVENTS[0], 'deal_booked_once')
        self.take(13, BUY_EVENTS[1], 'terminal_claim_only')
        return self.take(14, scoped(BUY, history(BUY, 1, B_END, 14, (B_IN,))), 'terminal_verified')

    def test_needs_fresh_terminal_entry_not_a_receipt_or_filled_leg_alone(self):
        for row in PRE_ENTRY:
            self.take(*row)
        self.take(5, CLOSE, 'current_protected_entry_needed')
        self.take(*SELL_JOIN)
        self.take(10, CLOSE, 'current_protected_entry_needed')
        self.take(10, scoped(SELL, history(SELL, 2, S_END, 10, (S_IN,))), 'verified_history_refreshed')
        self.assertIsNotNone(self.take(10, CLOSE, 'observed_close_linked')['close'])

    def test_attachment_is_scoped_and_cannot_round_or_overclose(self):
        for row in (*PRE_ENTRY, SELL_JOIN):
            self.take(*row)
        for d in (replace(CLOSE, key=BUY.key), replace(CLOSE, entry_deal_id=B_IN.deal_id),
                  replace(CLOSE, close_id=True), replace(CLOSE, key=replace(SELL.key, ticket_id=float(SELL.key.ticket_id)))):
            self.assertIsNone(self.take(7, d, 'close_origin_not_matched')['close'])
        for volume in (0, 10_000, 25_000, 30_000, 50_000, 20_000.0):
            self.assertIsNone(self.take(7, replace(CLOSE, volume_e6=volume), 'close_plan_outside_fixture_grid')['close'])
        s = self.take(7, CLOSE, 'observed_close_linked')
        self.assertEqual(self.take(7, replace(CLOSE, close_id=979), 'close_already_linked')['close'], s['close'])
        self.assertEqual(qty(s), ((40_000, 40_000, 0, 0, 10_000), (0, 0, 0, 40_000, 0)))

    def test_receipt_does_not_move_position_or_cash(self):
        self.observed()
        s = self.review()
        after = self.take(9, replace(close_read(1, 9, (EXIT1,)), complete=False), 'close_receipt_only')
        self.assertEqual((qty(after), cash(after), projection(after)), (qty(s), cash(s), projection(s)))
        self.assertEqual(after['close']['working_e6'], 20_000)

    def test_first_close_shrinks_only_held_sell_and_counts_cash_once(self):
        s = self.partial()
        self.assertEqual(qty(s), ((40_000, 30_000, 10_000, 0, 10_000), (0, 0, 0, 40_000, 0)))
        self.assertEqual((s['close']['working_e6'], projection(s), cash(s)), (10_000, (4172, 7368), (8002, 11, 12, 3, 9)))
        self.assertEqual(s['exit_deals'], [dict(deal_id=961, volume_e6=10_000, gross_cents=17, entry_fee_share_cents=3,
                                                exit_fee_cents=3, net_cents=11)])

    def test_cost_and_quote_fields_are_not_inferred_from_wrong_close_evidence(self):
        self.observed()
        for rev, changes in enumerate(({'scope': 'fixture-partial-foreign'}, {'symbol': 'XAUUSD'},
                                       {'position_id': BUY.key.ticket_id}, {'close_id': 952}), 1):
            s = self.take(9, replace(close_read(rev, 9, (EXIT1,)), **changes), 'close_proof_not_matched')
            self.assertEqual(s['exit_deals'], [])
        for rev, row in enumerate((replace(EXIT1, exit_fee_cents=4), replace(EXIT1, exit_points=100),
                                   replace(EXIT1, position_id=BUY.key.ticket_id), replace(EXIT1, volume_e6=11_000)), 1):
            s = self.take(9, close_read(rev, 9, (row,)), 'close_proof_does_not_balance')
            self.assertEqual((s['exit_deals'], s['cash_cents']), ([], 7988))
        self.take(9, replace(close_read(5, 9, (EXIT1,)), remaining_e6=0, stop_points=None, stop_confirmed=False),
                  'close_proof_does_not_balance')

    def test_close_history_cannot_rewrite_omit_or_backdate_a_booked_deal(self):
        zero = self.partial()
        for rev, rows in enumerate(((replace(EXIT1, exit_points=108_051),), (),
                                    (EXIT1, replace(EXIT2, at_s=9))), 2):
            with self.subTest(rows=rows):
                s = self.take(12, close_read(rev, 12, rows), 'close_history_disputed')
                self.assertEqual((qty(s), cash(s)), (qty(zero), cash(zero)))
                self.assertEqual(s['close_veto'], 'current_close_proof_needed')
        s = self.take(12, close_read(5, 12, (EXIT1, EXIT2)), 'close_outcome_joined')
        self.assertEqual((projection(s), cash(s)), ((4126, 7276), (7986, -8, 12, 6, 6)))

    def test_caps_fit_before_buy_reserve_releases_but_do_not_clear_review(self):
        self.partial()
        self.take(12, Mark(SCOPE, 1, 12, 10_500), 'equity_observed')
        s = self.take(12, close_read(2, 12, (EXIT1, EXIT2)), 'close_outcome_joined')
        self.assertEqual((s['report']['vetoes'], s['status']), ([], 'blocked'))
        self.assertIn('unresolved_orders', s['gates'])
        self.assertEqual(qty(s)[1], (0, 0, 0, 40_000, 0))

    def test_two_terminal_entries_and_old_open_volume_are_not_a_current_book(self):
        self.close_and_buy()
        self.take(14, account_read(1, 14), 'continuity_observation_refused')
        good = whole_read(5, 14)
        for rev, change in enumerate(({'tickets': good.tickets[1:]}, {'carry': ()},
                                      {'close': replace(good.close, exit_deals=(962,))},
                                      {'tickets': (replace(good.tickets[0], open_e6=40_000), good.tickets[1])}), 1):
            s = self.take(14, replace(good, revision=rev, **change), 'residual_book_does_not_join')
            self.assertFalse(s['whole_fresh'])
            self.assertEqual(s['status'], 'blocked')
        s = self.take(14, good, 'residual_book_joined')
        self.assertEqual((s['status'], s['slots'], projection(s), cash(s)),
                         ('fits_offline_review', 4, (4046, 7092), (7980, -8, 18, 6, 12)))
        self.assertEqual(qty(s), ((40_000, 20_000, 20_000, 0, 10_000), (20_000, 20_000, 0, 0, 20_000)))

    def test_entry_only_history_cannot_overwrite_a_post_close_position(self):
        self.close_and_buy()
        before = self.take(14, whole_read(1, 14), 'residual_book_joined')
        s = self.take(15, scoped(SELL, history(SELL, 2, S_END, 15, (S_IN,))), 'use_residual_account_read')
        self.assertEqual((qty(s), cash(s), projection(s)), (qty(before), cash(before), projection(before)))
        self.assertEqual(s['gates'], ['current_residual_book_needed'])

    def test_missing_stop_books_facts_but_cannot_clear_candidate(self):
        s = self.close_and_buy(stop=False)
        self.assertIsNone(s['tickets'][0]['stop_points'])
        no = self.take(14, whole_read(1, 14, stop=False), 'residual_book_waits_for_proof')
        self.assertEqual(no['close_veto'], 'residual_protection_unconfirmed')
        s = self.take(15, close_read(3, 15, (EXIT1, EXIT2)), 'close_outcome_joined')
        self.assertEqual((qty(s), cash(s)), (qty(no), cash(no)))
        self.assertEqual(self.take(15, whole_read(2, 15), 'residual_book_joined')['status'], 'fits_offline_review')

    def test_fresh_close_proof_cannot_reuse_prior_whole_book_join(self):
        self.close_and_buy()
        before = self.take(14, whole_read(1, 14), 'residual_book_joined')
        s = self.take(15, close_read(3, 15, (EXIT1, EXIT2)), 'close_outcome_joined')
        self.assertEqual(cash(s), cash(before))
        self.assertEqual(s['gates'], ['current_residual_book_needed'])
        self.take(15, whole_read(1, 15), 'residual_book_revision_seen')
        self.assertEqual(self.take(15, whole_read(2, 15), 'residual_book_joined')['status'], 'fits_offline_review')

    def test_reopen_clears_fresh_but_not_booked_and_can_reverify_without_preclose_read(self):
        self.close_and_buy()
        prior = self.take(14, whole_read(1, 14), 'residual_book_joined')
        self.j = ContinuityJournal.reopen(self.path, SEED, self.j.head, 15)
        s = self.review()
        self.assertEqual((qty(s), cash(s)), (qty(prior), cash(prior)))
        self.assertEqual(s['gates'], ['fresh_equity_needed', 'entry_outcomes_not_current', 'current_close_proof_needed', 'current_residual_book_needed'])
        self.take(16, close_read(3, 14, (EXIT1, EXIT2)), 'close_proof_not_current')
        self.take(16, close_read(3, 16, (EXIT1, EXIT2)), 'close_revision_seen')
        self.take(16, close_read(4, 16, (EXIT1, EXIT2)), 'close_outcome_joined')
        self.take(16, scoped(BUY, history(BUY, 2, B_END, 16, (B_IN,))), 'verified_history_refreshed')
        self.take(16, Mark(SCOPE, 2, 16, 10_500), 'equity_observed')
        self.assertEqual(self.take(16, whole_read(2, 16), 'residual_book_joined')['status'], 'fits_offline_review')
        self.assertEqual(self.take(19, Cue('clock'), 'clock_only')['status'], 'fits_offline_review')
        self.assertEqual(self.take(20, Cue('clock'), 'clock_only')['status'], 'blocked')

    def test_day_lock_never_suppresses_close_accounting(self):
        self.observed()
        self.take(8, Mark(SCOPE, 1, 8, 6300), 'equity_observed')
        s = self.take(9, close_read(1, 9, (EXIT1,)), 'partial_close_joined')
        self.assertIn('daily_drawdown', s['gates'])
        self.j = ContinuityJournal.reopen(self.path, SEED, self.j.head, 10)
        self.take(12, close_read(2, 12, (EXIT1, EXIT2)), 'close_outcome_joined')
        self.take(13, BUY_EVENTS[0], 'deal_booked_once')
        self.take(13, BUY_EVENTS[1], 'terminal_claim_only')
        self.take(14, scoped(BUY, history(BUY, 1, B_END, 14, (B_IN,))), 'terminal_verified')
        self.take(14, Mark(SCOPE, 2, 14, 10_500), 'equity_observed')
        s = self.take(14, whole_read(1, 14), 'residual_book_joined')
        self.assertEqual((s['gates'], s['report']['vetoes'], cash(s)), (['daily_drawdown'], [], (7980, -8, 18, 6, 12)))

    def test_late_entry_conflict_recalls_only_its_reserve_not_the_booked_close(self):
        before = self.close_and_buy()
        s = self.take(15, leg(SELL, deal(SELL, 3, 108_074, deal_id=943)), 'new_deal_after_verified_withdrawal')
        self.assertEqual(qty(s), ((40_000, 20_000, 20_000, 10_000, 0), qty(before)[1]))
        self.assertEqual((s['exit_deals'], cash(s)), (before['exit_deals'], cash(before)))
        self.assertIn('order_review_hold', s['gates'])

    def test_close_deal_cannot_reuse_entry_id(self):
        self.observed()
        s = self.take(9, close_read(1, 9, (replace(EXIT1, deal_id=S_IN.deal_id),)), 'entry_close_id_conflict')
        self.assertEqual((s['exit_deals'], s['cash_cents']), ([], 7988))
        self.j = ContinuityJournal.reopen(self.path, SEED, self.j.head, 10)
        self.take(12, close_read(2, 12, (EXIT1, EXIT2)), 'entry_close_identity_held')
        self.assertIn('entry_close_id_conflict', self.review()['gates'])

    def test_late_entry_cannot_reuse_booked_close_id(self):
        before = self.partial()
        s = self.take(9, leg(BUY, replace(B_IN, deal_id=EXIT1.deal_id)), 'entry_close_id_conflict')
        self.assertEqual((cash(s), qty(s)), (cash(before), qty(before)))
        self.assertIn('entry_close_id_conflict', s['gates'])

    def test_full_exit_changes_only_its_slot_and_keeps_all_fees(self):
        plan = replace(CLOSE, volume_e6=40_000)
        self.observed(plan)
        full = replace(EXIT1, volume_e6=40_000, exit_fee_cents=12)
        s = self.take(9, close_read(1, 9, (full,), plan=plan), 'close_outcome_joined')
        self.assertEqual(qty(s), ((40_000, 0, 40_000, 0, 10_000), (0, 0, 0, 40_000, 0)))
        self.assertEqual((s['slots'], s['tickets'][0]['stop_points'], cash(s)), (3, None, (8044, 44, 12, 12, 0)))

    def test_one_step_residual_is_not_rounded_into_a_full_exit(self):
        plan = replace(CLOSE, volume_e6=40_000)
        self.observed(plan)
        partial = replace(EXIT1, volume_e6=30_000, exit_fee_cents=9)
        s = self.take(9, close_read(1, 9, (partial,), plan=plan, withdrawn=10_000), 'close_outcome_joined')
        self.assertEqual(qty(s)[0], (40_000, 10_000, 30_000, 0, 10_000))
        self.assertEqual((s['tickets'][0]['open_loss_cents'], s['slots'], s['close_veto']), (46, 4, 'residual_grid_review'))

    def test_child_reopens_same_prefix_then_books_only_second_close(self):
        expected = self.partial()
        result = subprocess.run([sys.executable, '-B', '-c', '''
from dataclasses import asdict
from pathlib import Path
import json, sys
from EA.Tests.OfflinePositionContinuity.book import Event
from EA.Tests.OfflinePositionContinuity.cases import CANDIDATE, EXIT1, EXIT2, SEED, close_read
from EA.Tests.OfflinePositionContinuity.journal import ContinuityJournal
from EA.Tests.OfflineRecoveryLab.recovery_ledger import Head
j = ContinuityJournal.reopen(Path(sys.argv[1]), SEED, Head(int(sys.argv[2]), sys.argv[3]), 10)
before = j.review(CANDIDATE)
code = j.observe(Event(12, close_read(2, 12, (EXIT1, EXIT2))))
print(json.dumps(dict(before=before, code=code, head=asdict(j.head))))
''', str(self.path), str(self.j.head.revision), self.j.head.digest], check=True, text=True, capture_output=True,
                                cwd=Path(__file__).resolve().parents[3], timeout=10)
        facts = json.loads(result.stdout)
        self.assertEqual((qty(facts['before']), cash(facts['before'])), (qty(expected), cash(expected)))
        self.assertEqual(facts['before']['close_veto'], 'current_close_proof_needed')
        self.assertEqual(facts['code'], 'close_outcome_joined')
        _, book = load(self.path, SEED, Head(**facts['head']))
        self.assertEqual((qty(book.review(CANDIDATE))[1], cash(book.review(CANDIDATE))), ((0, 0, 0, 40_000, 0), (7986, -8, 12, 6, 6)))
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_failed_replace_keeps_all_preclose_amounts_in_writer_and_restart(self):
        before = self.partial()
        old, head = self.path.read_bytes(), self.j.head
        with patch('EA.Tests.OfflineRecoveryLab.recovery_ledger.os.replace', side_effect=OSError('fixture disk failure')):
            s = self.take(12, close_read(2, 12, (EXIT1, EXIT2)), 'continuity_checkpoint_unavailable')
        self.assertEqual((self.path.read_bytes(), self.j.head, list(self.path.parent.iterdir())), (old, head, [self.path]))
        self.assertEqual((qty(s)[0][:3], qty(s)[1], cash(s)), (qty(before)[0][:3], qty(before)[1], cash(before)))
        self.assertEqual(s['tickets'][0]['reserved_e6'], 10_000)  # Conservative recall on storage fault.
        self.assertIn('checkpoint_unavailable', s['gates'])
        reopened = ContinuityJournal.reopen(self.path, SEED, head, 12).review(CANDIDATE)
        self.assertEqual((qty(reopened), cash(reopened)), (qty(before), cash(before)))

    def test_bad_binding_tamper_and_stale_writer_cannot_publish_partial_state(self):
        self.partial()
        good, head = self.path.read_bytes(), self.j.head
        with self.assertRaises(InvalidCheckpoint):
            ContinuityJournal.reopen(self.path, replace(SEED, orders=tuple(reversed(SEED.orders))), head, 10)
        with self.assertRaises(InvalidCheckpoint):
            ContinuityJournal.reopen(self.path, SEED, Head(head.revision, '0' * 64), 10)
        old = json.loads(good)
        old['events'][-1]['at'] = 1
        bad = canonical_json(old)
        self.path.write_bytes(bad)
        with self.assertRaises(InvalidCheckpoint):
            ContinuityJournal.reopen(self.path, SEED, Head(head.revision, sha256(bad).hexdigest()), 10)
        self.assertEqual(self.path.read_bytes(), bad)
        self.path.write_bytes(good)
        ContinuityJournal.reopen(self.path, SEED, head, 10)
        current = self.path.read_bytes()
        self.take(12, close_read(2, 12, (EXIT1, EXIT2)), 'continuity_checkpoint_unavailable')
        self.assertEqual(self.path.read_bytes(), current)

    def test_prefix_limits_hold_the_last_verified_close(self):
        before = self.partial()
        payload, head = self.path.read_bytes(), self.j.head
        for name, limit in (('MAX_RECORDS', head.revision), ('MAX_BYTES', len(payload))):
            with self.subTest(bound=name):
                events, book = load(self.path, SEED, head)
                self.j = ContinuityJournal(self.path, SEED, head, events, book)
                with patch('EA.Tests.OfflinePositionContinuity.journal.' + name, limit):
                    s = self.take(12, close_read(2, 12, (EXIT1, EXIT2)), 'continuity_journal_bound')
                self.assertEqual((s['exit_deals'], cash(s)), (before['exit_deals'], cash(before)))
                self.assertIn('checkpoint_unavailable', s['gates'])
                self.assertEqual((self.path.read_bytes(), self.j.head), (payload, head))

    def test_interleaving_buy_reports_with_close_and_reopen_conserves_book(self):
        # Three buy observations preserve their internal order. Interleave first close, reopen,
        # and terminal close in every position (20 sequences); defer the independent gate.
        for buy_slots in combinations(range(6), 3):
            with self.subTest(buy_slots=buy_slots):
                book = ContinuityBook(SEED)
                for at, d, expected in (*PRE_ENTRY, SELL_JOIN, ATTACH):
                    self.assertEqual(book.observe(Event(at, d)), expected)
                first = (close_read(1, 0, (EXIT1,)), Cue('restart'), close_read(2, 0, (EXIT1, EXIT2)))
                orders, closes = iter((*BUY_EVENTS, None)), iter(first)
                for i in range(6):
                    t = 12 + i
                    d = next(orders) if i in buy_slots else next(closes)
                    before = qty(book.review(CANDIDATE))
                    if d is None:
                        d = scoped(BUY, history(BUY, 1, B_END, t, (B_IN,)))
                    if type(d) is type(first[0]):
                        # Treat these as independent fixture timelines so the appended deal is
                        # always genuinely newer than the first complete close read.
                        rows = d.deals if len(d.deals) == 1 else (EXIT1, replace(EXIT2, at_s=t))
                        d = replace(d, at_s=t, deals=rows)
                    book.observe(Event(t, d))
                    s = book.review(CANDIDATE)
                    self.assertEqual(qty(s)[0 if i in buy_slots else 1], before[0 if i in buy_slots else 1])
                self.assertEqual((qty(s), cash(s)),
                                 (((40_000, 20_000, 20_000, 0, 10_000), (20_000, 20_000, 0, 0, 20_000)), (7980, -8, 18, 6, 12)))

    def test_walkthrough_outcomes(self):
        steps = [c['frames'] for c in scenarios()]
        self.assertEqual([len(f) for f in steps], [11, 4, 3])
        self.assertEqual([f[-1]['view']['status'] for f in steps], ['fits_offline_review', 'fits_offline_review', 'blocked'])


if __name__ == '__main__':
    unittest.main()
