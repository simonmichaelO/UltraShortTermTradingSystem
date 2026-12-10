"""Race order, conservation, restart and refusal checks for the offline stop/close slice."""

from dataclasses import replace
from itertools import permutations
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from EA.Tests.OfflinePairedOrders.book import Mark
from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint
from EA.Tests.OfflineStopRecovery.cases import receipt_for
from EA.Tests.OfflineStopCloseRace.book import Event
from EA.Tests.OfflineStopCloseRace.cases import (
    AFTER_COST, NEW_CLOSE, NEW_DEAL, NOMINAL, PENDING, SCOPE, close_first, exact_close_proof,
    quote, scenarios, source, stop,
)
from EA.Tests.OfflineStopCloseRace.journal import RaceJournal


def finance(view):
    return tuple(view[key] for key in ('cash_cents', 'realized_cents', 'entry_fees_cents',
                                       'exit_fees_cents', 'unallocated_entry_fees_cents'))


def position(view):
    row = view['tickets'][0]
    return row['filled_e6'], row['open_e6'], row['closed_e6'], row['stop_points']


class Checks(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix='tickframe-stop-close-race-tests-')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source, self.stop_journal = source(self.root)
        self.path = self.root / 'race.json'
        self.j = RaceJournal.create(self.path, self.source)

    def take(self, at, data, want):
        self.assertEqual(self.j.observe(Event(at, data)), want)
        return self.j.review()

    def attach(self, at=18):
        return self.take(at, NEW_CLOSE, 'observed_close_linked')

    def close_proof(self, revision, captured, *, deals=None, terminal=True, withdrawn=10_000,
                    working=0, remaining=10_000, complete=True):
        options = dict(terminal=terminal, withdrawn=withdrawn, working=working, remaining=remaining, complete=complete)
        if deals is not None:
            options['deals'] = deals
        return exact_close_proof(self.j._book, revision, captured, **options)

    def completed_close(self, *, event_at=20, captured=20, revision=1, deal_at=20):
        self.attach(at=event_at - 1)
        return self.take(event_at, self.close_proof(revision, captured, deals=(replace(NEW_DEAL, at_s=deal_at),)),
                         'close_outcome_joined')

    def test_verified_anchor_is_exact_and_never_an_entry_authorisation(self):
        v = self.j.review()
        self.assertEqual((v['open_e6'], v['closed_e6'], v['last_confirmed'], v['current_stop']),
                         (20_000, 20_000, NOMINAL, NOMINAL))
        self.assertEqual(finance(v), (7_980, -8, 18, 6, 12))
        self.assertIn('follow_on_close_not_observed', v['gates'])
        self.assertTrue(v['account_fresh'])  # The anchored D-034 account read is still current.
        self.assertIn('no entry evaluated', v['status'])

    def test_proposal_receipt_and_close_observation_change_no_booked_risk_or_cash(self):
        self.take(18, quote(18), 'executable_quote_observed')
        before = self.j.review()
        proposed = self.take(18, PENDING, 'proposal_not_applied')
        receipt = self.take(18, receipt_for(PENDING), 'receipt_not_applied')
        self.assertEqual((position(before), finance(before), before['total_loss_cents']),
                         (position(proposed), finance(proposed), proposed['total_loss_cents']))
        self.assertEqual((position(receipt), finance(receipt), receipt['total_loss_cents']),
                         (position(before), finance(before), before['total_loss_cents']))
        observed = self.attach(at=19)
        self.assertEqual((position(observed)[:3], finance(observed)), (position(before)[:3], finance(before)))
        self.assertEqual(observed['pending']['open_e6'], 20_000)
        self.assertEqual(observed['current_stop'], None)

    def test_verified_follow_on_deal_books_once_and_keeps_one_step_residual(self):
        v = self.completed_close()
        self.assertEqual(position(v), (40_000, 10_000, 30_000, None))
        self.assertEqual(finance(v), (7_981, -10, 18, 9, 9))
        self.assertEqual((v['close_working_e6'], v['close_withdrawn_e6'], v['close_facts'][1]['exit_deals']),
                         (0, 10_000, (963,)))
        self.assertEqual(v['total_loss_cents'], 3_000)  # $0.46 fallback on the residual plus unchanged other exposure.
        self.assertIn('residual_grid_review', v['gates'])
        self.assertIn('residual_stop_unverified', v['gates'])

    def test_close_receipt_books_no_fill_and_does_not_release_volume(self):
        self.attach(at=18)
        p = self.close_proof(1, 19, deals=(), terminal=False, withdrawn=0, working=20_000,
                             remaining=20_000, complete=False)
        before = self.j.review()
        v = self.take(19, p, 'close_receipt_only')
        self.assertEqual((position(v), finance(v), v['close_working_e6']),
                         (position(before), finance(before), 20_000))
        self.assertIn('close_in_flight', v['gates'])

    def test_partial_close_and_terminal_withdrawal_join_across_a_restart(self):
        self.attach(at=18)
        partial = self.close_proof(1, 19, deals=(replace(NEW_DEAL, at_s=19),), terminal=False,
                                   withdrawn=0, working=10_000, remaining=10_000)
        one = self.take(19, partial, 'partial_close_joined')
        self.assertEqual((position(one)[:3], finance(one), one['close_working_e6']),
                         ((40_000, 10_000, 30_000), (7_981, -10, 18, 9, 9), 10_000))
        self.j = RaceJournal.reopen(self.path, self.source, self.j.head, 20)
        two = self.j.review()
        self.assertEqual((position(two), finance(two)), (position(one), finance(one)))
        self.assertFalse(two['close_fresh'])
        terminal = self.close_proof(2, 21, deals=(replace(NEW_DEAL, at_s=19),), terminal=True,
                                    withdrawn=10_000, working=0, remaining=10_000)
        v = self.take(21, terminal, 'close_outcome_joined')
        self.assertEqual((position(v)[:3], finance(v), v['close_working_e6']),
                         ((40_000, 10_000, 30_000), (7_981, -10, 18, 9, 9), 0))

    def test_pre_restart_capture_and_retimed_revision_cannot_confirm_a_close(self):
        self.attach(at=19)
        self.j = RaceJournal.reopen(self.path, self.source, self.j.head, 20)
        old = self.close_proof(1, 19, deals=(replace(NEW_DEAL, at_s=19),))
        v = self.take(21, old, 'close_proof_not_current')
        self.assertEqual((position(v)[:3], finance(v), v['close_fresh']),
                         ((40_000, 20_000, 20_000), (7_980, -8, 18, 6, 12), False))
        fresh = self.close_proof(2, 21, deals=(replace(NEW_DEAL, at_s=20),))
        v = self.take(21, fresh, 'close_outcome_joined')
        self.assertEqual(position(v)[:3], (40_000, 10_000, 30_000))

    def test_old_stop_proposal_cannot_be_rebound_to_new_size(self):
        self.take(18, quote(18), 'executable_quote_observed')
        self.take(18, PENDING, 'proposal_not_applied')
        self.take(18, receipt_for(PENDING), 'receipt_not_applied')
        self.completed_close(event_at=20, captured=20, revision=1, deal_at=20)
        self.take(21, quote(21), 'executable_quote_observed')
        moved = self.take(21, stop(3, 21, AFTER_COST, 972, volume_e6=10_000), 'proposal_residual_changed')
        self.assertEqual((moved['last_confirmed'], moved['pending']['open_e6'], moved['open_e6']),
                         (NOMINAL, 20_000, 10_000))
        self.assertIsNone(moved['current_stop'])
        self.assertEqual(finance(moved), (7_981, -10, 18, 9, 9))
        self.assertIn('proposal_still_unresolved', moved['gates'])

    def test_old_size_read_and_account_snapshot_do_not_clear_the_hold(self):
        self.completed_close()
        self.take(21, quote(21), 'executable_quote_observed')
        v = self.take(21, stop(3, 21, NOMINAL, 971, volume_e6=20_000), 'residual_quantity_disputed')
        self.assertEqual((v['open_e6'], v['current_stop'], v['total_loss_cents']), (10_000, None, 3_000))
        read = self.j._book._expected_account(1, 21)
        self.assertEqual(self.take(21, read, 'account_read_waits_for_stop')['account_fresh'], False)

    def test_close_first_requires_current_stop_and_separate_whole_account_join(self):
        view = close_first(self.path.with_name('walkthrough.json'), self.source)
        final = view.frames[-1]['view']
        self.assertEqual((final['open_e6'], final['current_stop'], final['break_even']), (10_000, AFTER_COST, AFTER_COST))
        self.assertEqual(finance(final), (7_981, -10, 18, 9, 9))
        self.assertEqual(final['total_loss_cents'], 2_954)
        self.assertEqual(final['gates'], ['residual_grid_review'])
        self.assertFalse(final['status'].startswith('fits'))

    def test_current_stop_proof_is_separate_from_whole_account_and_equity(self):
        self.completed_close()
        self.take(21, quote(21), 'executable_quote_observed')
        self.take(21, stop(3, 21, NOMINAL, 971, volume_e6=10_000), 'known_stop_verified')
        expected = self.j._book._expected_account(1, 21)
        v = self.take(21, expected, 'account_read_joined')
        self.assertTrue(v['account_fresh'])
        self.assertFalse(v['equity_fresh'])
        self.assertIn('current_equity_mark_needed', v['gates'])
        v = self.take(22, Mark(SCOPE, 3, 22, 10_000), 'equity_mark_observed')
        self.assertTrue(v['equity_fresh'])
        self.assertNotIn('current_equity_mark_needed', v['gates'])
        self.assertTrue(v['status'].startswith('blocked'))  # The residual is below the fixture request minimum.

    def test_whole_account_read_matches_both_tickets_and_both_close_histories(self):
        self.completed_close()
        self.take(21, quote(21), 'executable_quote_observed')
        self.take(21, stop(3, 21, NOMINAL, 971, volume_e6=10_000), 'known_stop_verified')
        good = self.j._book._expected_account(1, 21)
        bad = (
            replace(good, tickets=(good.tickets[0], replace(good.tickets[1], stop_points=AFTER_COST))),
            replace(good, tickets=(replace(good.tickets[0], open_e6=20_000, closed_e6=20_000), good.tickets[1])),
            replace(good, closes=(good.closes[0], replace(good.closes[1], exit_deals=()))),
            replace(good, carry=()),
        )
        for revision, row in enumerate(bad, start=1):
            with self.subTest(revision=revision):
                v = self.take(21, replace(row, revision=revision), 'account_read_does_not_match_residuals')
                self.assertFalse(v['account_fresh'])
        v = self.take(21, replace(good, revision=5), 'account_read_joined')
        self.assertTrue(v['account_fresh'])

    def test_wider_stop_report_raises_fallback_instead_of_lowering_it(self):
        self.completed_close()
        self.take(21, quote(21), 'executable_quote_observed')
        v = self.take(21, stop(3, 21, 108_124, 999, volume_e6=10_000), 'reported_stop_moved_back')
        self.assertEqual((v['last_confirmed'], v['last_reported'], v['current_stop']), (NOMINAL, 108_124, None))
        self.assertEqual(v['risk_rows'][0]['loss_cents'], 60)
        self.assertEqual(finance(v), (7_981, -10, 18, 9, 9))

    def test_missing_stop_and_quote_cross_do_not_infer_a_close(self):
        self.completed_close()
        prior = self.j.review()
        v = self.take(21, quote(21, bid=108_060, ask=108_080), 'quote_reached_last_stop')
        self.assertEqual((v['open_e6'], v['closed_e6'], finance(v)),
                         (prior['open_e6'], prior['closed_e6'], finance(prior)))
        self.assertEqual(v['close_facts'][1]['exit_deals'], (963,))
        rebound = self.take(22, quote(22), 'executable_quote_observed')
        self.assertEqual((rebound['open_e6'], rebound['closed_e6'], rebound['current_stop']), (10_000, 30_000, None))
        self.assertIn('quote_reached_last_stop', rebound['gates'])
        missing = self.take(22, stop(3, 22, None, 971, volume_e6=10_000), 'residual_stop_unconfirmed')
        self.assertEqual((missing['open_e6'], missing['risk_rows'][0]['loss_cents']), (10_000, 46))
        self.assertEqual(finance(missing), finance(prior))

    def test_contradictory_close_history_cannot_omit_a_booked_deal(self):
        self.completed_close()
        prior = self.j.review()
        omitted = self.close_proof(2, 21, deals=(), terminal=True, withdrawn=20_000, working=0, remaining=20_000)
        disputed = self.take(21, omitted, 'close_history_disputed')
        self.assertEqual((position(disputed)[:3], finance(disputed)), (position(prior)[:3], finance(prior)))
        self.assertFalse(disputed['close_fresh'])
        self.assertIn('current_close_proof_needed', disputed['gates'])
        correct = self.close_proof(3, 22, deals=(replace(NEW_DEAL, at_s=20),))
        recovered = self.take(22, correct, 'close_outcome_joined')
        self.assertEqual((position(recovered)[:3], finance(recovered)), (position(prior)[:3], finance(prior)))

    def test_wrong_close_identity_duplicate_deal_and_bad_fee_are_refused(self):
        self.attach()
        bad_identity = replace(self.close_proof(1, 20), position_id=999)
        self.assertEqual(self.take(20, bad_identity, 'close_proof_not_matched')['open_e6'], 20_000)
        duplicate = self.close_proof(1, 20, deals=(replace(NEW_DEAL, deal_id=962, at_s=20),))
        self.assertEqual(self.take(20, duplicate, 'entry_close_id_conflict')['open_e6'], 20_000)
        fee = self.close_proof(2, 21, deals=(replace(NEW_DEAL, exit_fee_cents=4, at_s=21),))
        v = self.take(21, fee, 'close_proof_does_not_balance')
        self.assertEqual((v['open_e6'], finance(v)), (20_000, (7_980, -8, 18, 6, 12)))

    def test_failed_replacement_never_publishes_a_smaller_position(self):
        self.attach()
        before, head, source_bytes, stop_bytes = (self.path.read_bytes(), self.j.head,
                                                  self.source.stop.path.read_bytes(), self.source.stop_path.read_bytes())
        proof = self.close_proof(1, 20, deals=(replace(NEW_DEAL, at_s=20),))
        with patch('EA.Tests.OfflineRecoveryLab.recovery_ledger.os.replace', side_effect=OSError('fixture fault')):
            v = self.take(20, proof, 'race_checkpoint_unavailable')
        self.assertEqual((self.path.read_bytes(), self.j.head), (before, head))
        self.assertEqual((self.source.stop.path.read_bytes(), self.source.stop_path.read_bytes()), (source_bytes, stop_bytes))
        self.assertEqual((v['open_e6'], finance(v)), (20_000, (7_980, -8, 18, 6, 12)))
        self.assertIn('race_checkpoint_unavailable', v['gates'])
        self.assertEqual(sorted(p.name for p in self.root.iterdir()),
                         ['position-prefix.json', 'race.json', 'stop-prefix.json'])

    def test_source_tamper_and_sequential_stale_writer_fail_closed(self):
        stale = RaceJournal(self.path, self.source, self.j.head, self.j._events, self.j._book)
        self.take(18, quote(18), 'executable_quote_observed')
        self.assertEqual(stale.observe(Event(18, quote(18))), 'race_checkpoint_unavailable')
        self.assertEqual(stale.path.read_bytes(), self.path.read_bytes())
        after_writer = self.path.read_bytes()
        self.source.stop_path.write_bytes(self.source.stop_path.read_bytes() + b' ')
        self.assertEqual(self.j.observe(Event(19, quote(19))), 'race_checkpoint_unavailable')
        self.assertEqual(self.path.read_bytes(), after_writer)
        self.assertIn('race_checkpoint_unavailable', self.j.review()['gates'])
        with self.assertRaises(InvalidCheckpoint):
            RaceJournal.reopen(self.path, self.source, self.j.head, 20)

    def test_child_reopens_both_parent_heads_and_preserves_booked_accounting(self):
        self.completed_close()
        source_bytes = (self.source.stop.path.read_bytes(), self.source.stop_path.read_bytes())
        pos_head = self.source.stop.head
        stop_head = self.source.stop_head
        race_head = self.j.head
        code = '''
from dataclasses import asdict
from pathlib import Path
import json, sys
from EA.Tests.OfflineEntryHistory.model import Key
from EA.Tests.OfflinePositionContinuity.cases import SEED
from EA.Tests.OfflineRecoveryLab.recovery_ledger import Head
from EA.Tests.OfflineStopRecovery.journal import Source as StopSource
from EA.Tests.OfflineStopCloseRace.journal import Source, RaceJournal
src = Source(StopSource(Path(sys.argv[2]), SEED, Head(int(sys.argv[4]), sys.argv[5])),
             Path(sys.argv[3]), Head(int(sys.argv[6]), sys.argv[7]))
j = RaceJournal.reopen(Path(sys.argv[1]), src, Head(int(sys.argv[8]), sys.argv[9]), int(sys.argv[10]))
v = j.review()
print(json.dumps(dict(head=asdict(j.head), open=v['open_e6'], closed=v['closed_e6'], cash=v['cash_cents'],
                      realized=v['realized_cents'], current_stop=v['current_stop'], gates=v['gates'])))
'''
        result = subprocess.run([
            sys.executable, '-B', '-c', code, str(self.path), str(self.source.stop.path), str(self.source.stop_path),
            str(pos_head.revision), pos_head.digest, str(stop_head.revision), stop_head.digest,
            str(race_head.revision), race_head.digest, '22',
        ], cwd=Path(__file__).resolve().parents[3], check=True, capture_output=True, text=True, timeout=10)
        child = json.loads(result.stdout)
        self.assertEqual((child['open'], child['closed'], child['cash'], child['realized']), (10_000, 30_000, 7_981, -10))
        self.assertIsNone(child['current_stop'])
        self.assertIn('current_close_proof_needed', child['gates'])
        self.assertEqual(child['head']['revision'], race_head.revision + 1)
        self.assertIsInstance(child['head']['digest'], str)
        self.assertEqual(len(child['head']['digest']), 64)
        self.assertEqual((self.source.stop.path.read_bytes(), self.source.stop_path.read_bytes()), source_bytes)

    def test_prefix_bounds_and_canonical_heads_hold_last_verified_state(self):
        self.attach()
        before, head = self.path.read_bytes(), self.j.head
        for name, cap in (('MAX_RECORDS', head.revision), ('MAX_BYTES', len(before))):
            with self.subTest(bound=name):
                with patch('EA.Tests.OfflineStopCloseRace.journal.' + name, cap):
                    code = self.j.observe(Event(19, quote(19)))
                self.assertEqual(code, 'race_journal_bound')
                self.assertEqual((self.path.read_bytes(), self.j.head), (before, head))
                self.j.fault = False

    def test_twenty_four_arrival_orders_retain_facts_and_only_join_in_causal_order(self):
        reference = RaceJournal.create(self.root / 'order-reference.json', self.source)
        reference.observe(Event(18, NEW_CLOSE))
        proof = exact_close_proof(reference._book, 1, 21, deals=(replace(NEW_DEAL, at_s=20),))
        reference.observe(Event(21, proof))
        reference.observe(Event(21, quote(21)))
        reference.observe(Event(21, stop(3, 21, NOMINAL, 971, volume_e6=10_000)))
        account = reference._book._expected_account(1, 21)
        records = {
            'close': proof,
            'quote': quote(21),
            'stop': stop(3, 21, NOMINAL, 971, volume_e6=10_000),
            'account': account,
        }
        joined = []
        for order in permutations(records):
            with self.subTest(order=order):
                path = self.root / ('order-' + '-'.join(order) + '.json')
                journal = RaceJournal.create(path, self.source)
                self.assertEqual(journal.observe(Event(18, NEW_CLOSE)), 'observed_close_linked')
                for kind in order:
                    journal.observe(Event(21, records[kind]))
                v = journal.review()
                self.assertEqual((position(v)[:3], finance(v)),
                                 ((40_000, 10_000, 30_000), (7_981, -10, 18, 9, 9)))
                if order == ('close', 'quote', 'stop', 'account'):
                    self.assertTrue(v['stop_fresh'] and v['account_fresh'])
                    joined.append(order)
                else:
                    self.assertFalse(v['account_fresh'])
                    self.assertTrue(v['gates'])
        self.assertEqual(joined, [('close', 'quote', 'stop', 'account')])

    def test_walkthroughs_replay_deterministically(self):
        cases = scenarios()
        self.assertEqual([len(case['frames']) for case in cases], [12, 11, 4])
        self.assertTrue(all(case['frames'][-1]['view']['status'].startswith('blocked') for case in cases))
        self.assertEqual(cases[0]['frames'][-1]['view']['open_e6'], 10_000)
        self.assertEqual(cases[1]['frames'][-1]['view']['current_stop'], AFTER_COST)
        self.assertIn('quote_reached_last_stop', cases[2]['frames'][-1]['view']['gates'])


if __name__ == '__main__':
    unittest.main()
