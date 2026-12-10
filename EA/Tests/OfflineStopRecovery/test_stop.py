"""Directional cost, stop monotonicity, scoped confirmation and scratch restart checks."""

from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from EA.Tests.OfflineEntryHistory.model import Cue
from EA.Tests.OfflinePairedOrders.book import Mark
from EA.Tests.OfflinePositionContinuity.cases import BUY, SCOPE, start
from EA.Tests.OfflineStopRecovery.book import Basis, Event
from EA.Tests.OfflineStopRecovery.cases import (
    AFTER_COST, FIRST, NOMINAL, ORIGINAL, SECOND, account, origin_source, quote, receipt_for, scenarios, stop,
)
from EA.Tests.OfflineStopRecovery.journal import Source, StopJournal, load
from EA.Tests.OfflineRecoveryLab.recovery_ledger import Head, InvalidCheckpoint


def finances(v):
    return tuple(v[k] for k in ('cash_cents', 'realized_cents', 'entry_fees_cents', 'exit_fees_cents'))


def budget(v):
    return tuple(v['projection']['projected'][k] for k in ('loss', 'margin'))


class CostTests(unittest.TestCase):
    def test_bid_ask_and_improvement_are_directional(self):
        buy = Basis('buy', 108_056, 20_000, 6)
        sell = Basis('sell', 108_074, 20_000, 6)
        self.assertTrue(buy.improves(108_066, 108_030))
        self.assertTrue(sell.improves(108_064, 108_110))
        self.assertFalse(buy.improves(108_030, 108_066))
        self.assertFalse(sell.improves(108_110, 108_064))
        self.assertFalse(buy.improves(108_030, 108_030))
        self.assertEqual(buy.distance(108_066, 108_067, 108_072), 1)
        self.assertEqual(sell.distance(108_064, 108_061, 108_065), -1)
        self.assertEqual((buy.break_even, sell.break_even), (108_066, 108_064))
        self.assertEqual((sell.net_at(108_074), sell.net_at(108_064), sell.net_at(108_060), sell.loss_at(108_060)), (-20, 0, 8, 0))

    def test_break_even_rounds_outward_at_every_volume_and_fee_boundary(self):
        count = 0
        for side in ('buy', 'sell'):
            for steps in range(1, 13):
                for fee in range(37):
                    count += 1
                    b = Basis(side, 108_074, steps * 10_000, fee)
                    self.assertGreaterEqual(b.net_at(b.break_even), 0)
                    self.assertLess(b.net_at(b.break_even - b.direction), 0)
                    self.assertEqual(b.loss_at(b.break_even + b.direction * 2), 0)
        self.assertEqual(count, 888)


class Checks(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix='tickframe-stop-tests-')
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'stop.json'
        self.source = origin_source(self.path.with_name('position.json'))
        self.j = StopJournal.create(self.path, self.source)

    def take(self, at, data, want):
        self.assertEqual(self.j.observe(Event(at, data)), want)
        return self.j.review()

    def baseline(self):
        self.take(15, quote(15), 'executable_quote_observed')
        self.take(15, stop(1, 15), 'known_stop_verified')
        self.take(15, Mark(SCOPE, 1, 15, 10_000), 'equity_mark_observed')
        return self.take(15, account(1, 15, ORIGINAL), 'account_read_joined')

    def nominal(self):
        self.baseline()
        self.take(16, FIRST, 'proposal_not_applied')
        self.take(17, quote(17), 'executable_quote_observed')
        return self.take(17, stop(2, 17, NOMINAL, FIRST.request_id), 'tightened_stop_verified')

    def pending(self):
        self.nominal()
        self.take(18, SECOND, 'proposal_not_applied')
        return self.take(18, receipt_for(SECOND), 'receipt_not_applied')

    def ready(self):
        self.pending()
        self.take(21, quote(21), 'executable_quote_observed')
        self.take(21, stop(3, 21, AFTER_COST, SECOND.request_id), 'tightened_stop_verified')
        self.take(21, Mark(SCOPE, 2, 21, 10_000), 'equity_mark_observed')
        return self.take(21, account(2, 21, AFTER_COST), 'account_read_joined')

    def test_anchor_is_verified_but_historical_and_cannot_double_allocate_fees(self):
        v = self.j.review()
        self.assertEqual((v['original_stop'], v['current_stop'], v['open_entry_fee_cents']), (ORIGINAL, None, 6))
        self.assertEqual([p['open_e6'] for p in v['origin_tickets']], [20_000, 20_000])
        self.assertEqual((finances(v), v['break_even'], budget(v)), ((7980, -8, 18, 6), AFTER_COST, (4046, 6992)))
        self.take(14, quote(14), 'quote_not_current_or_matched')
        self.take(14, FIRST, 'current_stop_and_quote_needed')
        self.take(14, stop(1, 14), 'stop_read_not_current_complete')
        self.assertEqual(self.j.review()['last_confirmed'], ORIGINAL)

    def test_proposal_and_receipt_spend_no_risk_budget_change(self):
        v = self.baseline()
        a = self.take(16, FIRST, 'proposal_not_applied')
        b = self.take(16, receipt_for(FIRST), 'receipt_not_applied')
        self.assertEqual((a['last_confirmed'], b['current_stop'], budget(b), finances(b)), (ORIGINAL, ORIGINAL, budget(v), finances(v)))
        self.assertEqual((b['pending']['target_stop'], b['receipt_s']), (NOMINAL, 16))
        self.assertIn('proposal_still_unresolved', b['gates'])
        self.take(16, receipt_for(FIRST), 'receipt_already_seen')
        self.take(16, receipt_for(SECOND), 'receipt_not_matched')
        self.take(16, replace(SECOND, from_stop=ORIGINAL), 'prior_proposal_unresolved')
        self.take(16, stop(2, 16, NOMINAL, FIRST.request_id), 'reported_stop_not_joined')
        self.assertEqual(self.j.review()['last_confirmed'], ORIGINAL)

    def test_dont_widen_or_reuse_id_or_wrong_from_basis(self):
        self.baseline()
        self.take(16, replace(FIRST, target_stop=108_111), 'proposal_does_not_tighten')
        self.take(16, FIRST, 'proposal_id_seen')
        self.take(16, replace(FIRST, request_id=972, target_stop=ORIGINAL), 'proposal_does_not_tighten')
        self.take(16, replace(FIRST, request_id=973, from_stop=NOMINAL), 'proposal_basis_mismatch')
        self.take(16, replace(FIRST, request_id=974, open_e6=10_000), 'proposal_basis_mismatch')
        self.assertIsNone(self.j.review()['pending'])

    def test_proposal_and_new_read_use_ask_and_exact_minimum_buffer(self):
        self.baseline()
        self.take(16, replace(FIRST, target_stop=108_056), 'proposal_inside_executable_buffer')
        p = replace(FIRST, request_id=972, target_stop=108_057)
        self.take(16, p, 'proposal_not_applied')
        self.take(17, quote(17, ask=108_055), 'executable_quote_observed')
        self.take(17, stop(2, 17, p.target_stop, p.request_id), 'stop_at_or_inside_quote_buffer')
        self.assertEqual(self.j.review()['last_confirmed'], ORIGINAL)
        self.take(18, quote(18), 'executable_quote_observed')
        v = self.take(18, stop(3, 18, p.target_stop, p.request_id), 'tightened_stop_verified')
        self.assertGreater(v['last_stop_net_cents'], 0)
        self.assertEqual((v['risk'][0]['loss_cents'], budget(v), finances(v)), (0, (3954, 6992), (7980, -8, 18, 6)))

    def test_invalid_scoped_quote_cannot_reuse_older_valid_prices(self):
        self.baseline()
        self.take(16, quote(16, bid=108_057, ask=108_055), 'matched_quote_unusable')
        self.take(16, quote(16), 'quote_not_current_or_matched')
        v = self.take(16, FIRST, 'current_stop_and_quote_needed')
        self.assertIn('matched_quote_unusable', v['gates'])
        self.assertIsNone(v['current_stop'])

    def test_scope_and_exact_types_cannot_transfer_a_stop_to_other_ticket(self):
        v = self.baseline()
        for proposal in (replace(FIRST, key=BUY.key), replace(FIRST, request_id=True),
                         replace(FIRST, key=replace(FIRST.key, ticket_id=float(FIRST.key.ticket_id)))):
            self.take(16, proposal, 'proposal_not_matched')
        self.take(16, FIRST, 'proposal_not_applied')
        self.take(17, quote(17), 'executable_quote_observed')
        self.take(17, replace(stop(100, 17, NOMINAL, FIRST.request_id), key=BUY.key), 'stop_read_not_matched')
        self.take(17, stop(2, 17, NOMINAL, float(FIRST.request_id)), 'reported_stop_not_joined')
        a = self.take(17, stop(3, 17, NOMINAL, FIRST.request_id), 'tightened_stop_verified')
        self.assertEqual((a['origin_tickets'][1], a['risk'][1:]), (v['origin_tickets'][1], v['risk'][1:]))

    def test_recognizing_entry_price_is_not_break_even_or_fresh_account_clearance(self):
        v = self.nominal()
        self.assertEqual((v['current_stop'], v['nominal_net_cents'], v['last_stop_net_cents'], v['risk'][0]['loss_cents']), (NOMINAL, -20, -20, 20))
        self.assertEqual((budget(v), v['gates'], v['projection']['vetoes']), ((3974, 6992), ['current_account_read_needed'], []))
        a = self.take(17, account(2, 17, NOMINAL), 'account_read_joined')
        self.assertEqual(a['status'], 'fits_offline_review')

    def test_old_stop_can_rejoin_but_not_discharge_pending_move(self):
        self.pending()
        self.take(19, quote(19), 'executable_quote_observed')
        self.take(19, stop(3, 19, NOMINAL, FIRST.request_id), 'known_stop_verified')
        a = self.take(19, account(2, 19, NOMINAL), 'account_read_waits_for_stop')
        self.assertEqual((a['current_stop'], a['pending']['request_id'], a['risk'][0]['loss_cents']), (NOMINAL, SECOND.request_id, 20))
        self.assertIn('proposal_still_unresolved', a['gates'])

    def test_new_confirmation_needs_current_quote_complete_volume_and_intent(self):
        self.pending()
        self.take(21, stop(3, 21, AFTER_COST, SECOND.request_id), 'stop_read_needs_same_second_quote')
        self.take(21, quote(21), 'executable_quote_observed')
        cases = ((stop(4, 21, AFTER_COST, SECOND.request_id, complete=False), 'stop_read_not_current_complete'),
                 (stop(5, 21, AFTER_COST, SECOND.request_id, volume_e6=0), 'residual_quantity_disputed'),
                 (stop(6, 21, AFTER_COST, FIRST.request_id), 'reported_stop_not_joined'),
                 (stop(7, 21, 108_063, SECOND.request_id), 'reported_stop_not_joined'))
        for d, code in cases:
            v = self.take(21, d, code)
            self.assertEqual((v['last_confirmed'], v['origin_tickets'][0]['open_e6'], budget(v)), (NOMINAL, 20_000, (4046, 6992)))
        s = self.take(21, stop(8, 21, AFTER_COST, SECOND.request_id), 'tightened_stop_verified')
        self.assertEqual((s['last_confirmed'], s['pending'], finances(s)), (AFTER_COST, None, (7980, -8, 18, 6)))

    def test_reopen_neither_reapplies_receipt_nor_retimes_evidence(self):
        self.pending()
        self.j = StopJournal.reopen(self.path, self.source, self.j.head, 19)
        v = self.take(20, receipt_for(SECOND), 'receipt_already_seen')
        self.assertEqual((v['last_confirmed'], v['current_stop'], v['receipt_s'], budget(v)), (NOMINAL, None, 18, (4046, 6992)))
        self.take(20, stop(3, 18, AFTER_COST, SECOND.request_id), 'stop_read_not_current_complete')
        self.take(21, quote(21), 'executable_quote_observed')
        self.take(21, stop(3, 21, AFTER_COST, SECOND.request_id), 'stop_revision_seen')
        v = self.take(21, stop(4, 21, AFTER_COST, SECOND.request_id), 'tightened_stop_verified')
        self.assertEqual((v['current_stop'], v['risk'][0]['loss_cents'], v['gates']), (AFTER_COST, 0, ['current_account_read_needed', 'current_equity_mark_needed']))

    def test_wider_stop_cannot_move_high_water_and_raises_risk_across_restart(self):
        v = self.ready()
        self.take(22, quote(22), 'executable_quote_observed')
        s = self.take(22, stop(4, 22, 108_124, 'unknown'), 'reported_stop_moved_back')
        self.assertEqual((s['last_confirmed'], s['last_reported'], s['current_stop'], s['risk'][0]['loss_cents'], budget(s)),
                         (AFTER_COST, 108_124, None, 120, (4074, 6992)))
        self.assertEqual((s['origin_tickets'], finances(s)), (v['origin_tickets'], finances(v)))
        self.j = StopJournal.reopen(self.path, self.source, self.j.head, 23)
        self.assertEqual((self.j.review()['risk'][0]['loss_cents'], self.j.review()['last_confirmed']), (120, AFTER_COST))
        self.take(24, quote(24), 'executable_quote_observed')
        s = self.take(24, stop(5, 24, AFTER_COST, SECOND.request_id), 'known_stop_verified')
        self.assertEqual((s['risk'][0]['loss_cents'], s['account_fresh']), (0, False))

    def test_gap_crossing_and_rebound_cannot_infer_exit_or_restore_proof(self):
        v = self.ready()
        self.take(22, quote(22, bid=108_061, ask=AFTER_COST), 'quote_reached_last_stop')
        s = self.take(23, quote(23), 'executable_quote_observed')
        self.assertEqual((s['last_confirmed'], s['risk'][0]['volume_e6'], finances(s)), (AFTER_COST, 20_000, finances(v)))
        self.assertIn('quote_reached_last_stop', s['gates'])
        z = self.take(23, stop(4, 23, None, SECOND.request_id), 'residual_stop_unconfirmed')
        self.assertEqual((z['last_reported'], z['current_stop'], z['risk'][0]['loss_cents']), (None, None, 92))

    def test_account_demands_original_residuals_and_both_tickets(self):
        self.ready()
        good = account(8, 22, AFTER_COST)
        bads = ({'tickets': good.tickets[:1]}, {'tickets': (good.tickets[0], replace(good.tickets[1], stop_points=AFTER_COST))},
                {'tickets': (replace(good.tickets[0], stop_points=NOMINAL), good.tickets[1])}, {'carry': ()},
                {'close': replace(good.close, exit_deals=(961,))})
        for rev, change in enumerate(bads, start=3):
            v = self.take(22, replace(good, revision=rev, **change), 'account_read_does_not_match_residuals')
            self.assertFalse(v['account_fresh'])
        self.assertEqual(self.take(22, good, 'account_read_joined')['status'], 'fits_offline_review')

    def test_freshness_window_and_equity_remain_independent(self):
        self.ready()
        self.assertEqual(self.take(24, Cue('clock'), 'clock_only')['status'], 'fits_offline_review')
        self.take(25, quote(25), 'executable_quote_observed')
        self.take(25, stop(4, 25, AFTER_COST, SECOND.request_id), 'known_stop_verified')
        v = self.take(25, account(3, 25, AFTER_COST), 'account_read_joined')
        self.assertEqual(v['gates'], ['current_equity_mark_needed'])
        self.take(25, Mark(SCOPE, 3, 21, 10_000), 'equity_mark_not_current')
        self.take(25, Mark(SCOPE, 3, 25, 10_000), 'equity_revision_seen')
        v = self.take(25, Mark(SCOPE, 4, 25, 9_900), 'equity_mark_observed')
        self.assertEqual((v['projection']['caps']['margin'], v['cash_cents']), (6930, 7980))
        self.assertIn('margin_cap', v['projection']['vetoes'])

    def test_inherited_day_lock_never_blocks_recording_reconciled_stop(self):
        locked = origin_source(self.path.with_name('locked.json'), locked=True)
        self.j = StopJournal.create(self.path.with_name('locked-stop.json'), locked)
        self.ready()
        self.assertEqual((self.j.review()['gates'], self.j.review()['current_stop']), (['daily_drawdown'], AFTER_COST))
        self.j = StopJournal.reopen(self.j.path, locked, self.j.head, 22)
        self.assertIn('daily_drawdown', self.j.review()['gates'])

    def test_child_reads_both_prefixes_and_accounts_only_one_move(self):
        self.pending()
        before_source = self.source.path.read_bytes()
        result = subprocess.run([sys.executable, '-B', '-c', '''
from dataclasses import asdict
from pathlib import Path
import json, sys
from EA.Tests.OfflinePositionContinuity.cases import SEED
from EA.Tests.OfflineRecoveryLab.recovery_ledger import Head
from EA.Tests.OfflineStopRecovery.book import Event
from EA.Tests.OfflineStopRecovery.cases import AFTER_COST, SECOND, quote, stop
from EA.Tests.OfflineStopRecovery.journal import Source, StopJournal
source = Source(Path(sys.argv[2]), SEED, Head(int(sys.argv[3]), sys.argv[4]))
j = StopJournal.reopen(Path(sys.argv[1]), source, Head(int(sys.argv[5]), sys.argv[6]), 19)
prior = j.review()
j.observe(Event(21, quote(21)))
code = j.observe(Event(21, stop(3, 21, AFTER_COST, SECOND.request_id)))
print(json.dumps(dict(prior=prior, code=code, head=asdict(j.head))))
''', str(self.path), str(self.source.path), str(self.source.head.revision), self.source.head.digest,
                                 str(self.j.head.revision), self.j.head.digest], cwd=Path(__file__).resolve().parents[3],
                                check=True, capture_output=True, text=True, timeout=10)
        c = json.loads(result.stdout)
        self.assertEqual((c['prior']['current_stop'], c['prior']['last_confirmed'], c['prior']['pending']['request_id']), (None, NOMINAL, SECOND.request_id))
        self.assertEqual(c['code'], 'tightened_stop_verified')
        _, restored = load(self.path, self.j.origin, Head(**c['head']))
        self.assertEqual((restored.review()['last_confirmed'], finances(restored.review())), (AFTER_COST, (7980, -8, 18, 6)))
        self.assertEqual(self.source.path.read_bytes(), before_source)

    def test_failed_publication_is_read_only_and_does_not_show_new_lower_risk(self):
        self.pending()
        self.take(21, quote(21), 'executable_quote_observed')
        before, parent, head = self.path.read_bytes(), self.source.path.read_bytes(), self.j.head
        with patch('EA.Tests.OfflineRecoveryLab.recovery_ledger.os.replace', side_effect=OSError('fixture disk fault')):
            v = self.take(21, stop(3, 21, AFTER_COST, SECOND.request_id), 'stop_checkpoint_unavailable')
        self.assertEqual((self.path.read_bytes(), self.source.path.read_bytes(), self.j.head), (before, parent, head))
        self.assertEqual((v['last_confirmed'], v['current_stop'], v['risk'][0]['loss_cents']), (NOMINAL, None, 92))
        self.assertIn('stop_checkpoint_unavailable', v['gates'])
        self.assertEqual(sorted(p.name for p in self.path.parent.iterdir()), ['position.json', 'stop.json'])

    def test_binding_requires_complete_source_and_both_independent_heads(self):
        unready = start(self.path.with_name('unready.json')).j
        for bad in (Source(unready.path, self.source.seed, unready.head), replace(self.source, head=Head(1, '0' * 64))):
            with self.assertRaises(InvalidCheckpoint):
                StopJournal.create(self.path.with_name('refused.json'), bad)
        other = origin_source(self.path.with_name('different-valid.json'), locked=True)
        with self.assertRaises(InvalidCheckpoint):
            StopJournal.reopen(self.path, other, self.j.head, 19)
        with self.assertRaises(InvalidCheckpoint):
            StopJournal.reopen(self.path, self.source, Head(0, '0' * 64), 19)
        raw = self.path.read_bytes()
        b = raw[:-1] + b',"events":[]}'
        self.path.write_bytes(b)
        with self.assertRaises(InvalidCheckpoint):
            StopJournal.reopen(self.path, self.source, Head(0, sha256(b).hexdigest()), 19)
        self.assertEqual(self.path.read_bytes(), b)

    def test_changed_source_or_sequential_stale_writer_cannot_republish(self):
        self.pending()
        restored = StopJournal.reopen(self.path, self.source, self.j.head, 19)
        prior = self.path.read_bytes()
        self.take(20, quote(20), 'stop_checkpoint_unavailable')
        self.assertEqual(self.path.read_bytes(), prior)
        self.j = restored
        self.source.path.write_bytes(self.source.path.read_bytes() + b' ')
        self.take(20, quote(20), 'stop_checkpoint_unavailable')
        self.assertEqual(self.path.read_bytes(), prior)

    def test_count_and_byte_limits_hold_the_prior_prefix(self):
        self.pending()
        raw, head = self.path.read_bytes(), self.j.head
        for which, cap in (('MAX_RECORDS', head.revision), ('MAX_BYTES', len(raw))):
            events, book = load(self.path, self.j.origin, head)
            self.j = StopJournal(self.path, self.source, self.j.origin, head, events, book)
            with patch('EA.Tests.OfflineStopRecovery.journal.' + which, cap):
                s = self.take(19, quote(19), 'stop_journal_bound')
            self.assertEqual((s['last_confirmed'], s['pending']['request_id'], self.path.read_bytes(), self.j.head),
                             (NOMINAL, SECOND.request_id, raw, head))

    def test_walkthroughs_agree_at_final_frames(self):
        scenes = scenarios()
        self.assertEqual([len(c['frames']) for c in scenes], [10, 4, 4])
        self.assertEqual([c['frames'][-1]['view']['status'] for c in scenes], ['fits_offline_review', 'fits_offline_review', 'blocked'])


if __name__ == '__main__':
    unittest.main()
