"""End-to-end invariants for the standalone evidence build and combined risk projection."""

from contextlib import redirect_stderr
from dataclasses import replace
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from app.replay.engine import replay
from app.replay.model import ReplayInput

from EA.Tests.OfflineWorkbench.build_workbench import build_payload, html_bytes, main
from EA.Tests.OfflineWorkbench.portfolio_case import CANDIDATE, RiskRow, portfolio_frames, review_risk


class ReplayWorkbenchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = build_payload()

    def test_all_128_configurations_have_reconciled_trade_and_coverage_ledgers(self):
        cases = self.payload['cases']
        self.assertEqual(len(cases), 128)
        self.assertEqual(len(self.payload['symbols']), 8)
        self.assertNotIn('BTCUSD', self.payload['symbols'])
        for key, run in cases.items():
            with self.subTest(key=key):
                self.assertEqual(len(run['marks']), 360)
                missing = {s for s, mark in enumerate(run['marks']) if mark is None}
                self.assertEqual(missing, {s for a, b in run['gaps'] for s in range(a, b)})
                self.assertEqual(run['observed'] + len(missing), 360)
                self.assertEqual(run['ending'], run['marks'][-1])
                self.assertEqual(run['closed_net'], sum(t['net'] for t in run['trades']))
                self.assertTrue(all(t['start'] not in missing and t['end'] not in missing for t in run['trades']))

    def test_default_numbers_match_the_unmodified_v08_reference(self):
        model = replay(ReplayInput())
        actual = self.payload['cases']['EURUSD:baseline:0:0']
        self.assertEqual(actual['ending'], 111_658)
        self.assertEqual(actual['cash'], model.summary.ending_equity_cents)
        self.assertEqual(actual['closed_net'], 11_658)
        self.assertEqual([(t['start'], t['end'], t['net']) for t in actual['trades']],
                         [(t.opened_second, t.closed_second, t.net_cents) for t in model.trades])

    def test_replay_can_distinguish_spread_refusals_gap_and_open_end(self):
        cases = self.payload['cases']
        wide = cases['EURUSD:wide_spread:2:0']
        self.assertEqual((wide['trades'], wide['reasons']), ([], {'wide_spread': 32}))
        gap = cases['EURUSD:feed_gap:2:2']
        self.assertEqual(gap['observed'], 337)
        self.assertEqual(gap['marks'][104:127], [None] * 23)
        self.assertGreater(gap['open_']['risk'], 0)
        self.assertNotEqual(gap['cash'], gap['ending'])

    def test_controlled_unpriced_exit_has_no_realization(self):
        vectors = self.payload['exits']
        self.assertEqual(len(vectors), 6)
        self.assertEqual((vectors[3]['trigger'], vectors[3]['eligible'], vectors[3]['priced'], vectors[3]['net']),
                         (16, 18, 22, -10_380))
        self.assertEqual((vectors[-1]['priced'], vectors[-1]['net'], vectors[-1]['missing']), (None, None, 9))

    def test_export_bytes_are_reproducible_with_embedded_assets_and_network_disabled(self):
        document = html_bytes()
        self.assertEqual(document, html_bytes())
        text = document.decode('utf-8')
        self.assertIn("connect-src 'none'", text)
        self.assertNotIn('__WORKBENCH_', text)
        self.assertNotIn('<script src=', text)
        self.assertIn('Copyright 2020 The Inter Project Authors', text)
        self.assertEqual(text.count('data:font/woff2;base64,'), 2)
        embedded = text.split('<script type="application/json" id="workbench-data">', 1)[1].split('</script>', 1)[0]
        self.assertEqual(len(json.loads(embedded)['cases']), 128)

    def test_exporter_will_not_overwrite_a_prior_report(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'workbench.html'
            path.write_bytes(b'keep this')
            with patch('sys.argv', ['workbench', str(path)]), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main()
            self.assertEqual(path.read_bytes(), b'keep this')


class PortfolioWorkbenchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frames = {f['key']: f for f in portfolio_frames()}

    def test_opposite_tickets_and_other_symbols_are_not_netted(self):
        start = self.frames['restored']
        self.assertEqual([r['symbol'] for r in start['rows']], ['EURUSD', 'EURUSD', 'BTCUSD', 'XAUUSD'])
        self.assertEqual([r['side'] for r in start['rows']], ['buy', 'sell', 'buy', 'unresolved'])
        self.assertEqual((start['totals']['loss'], start['totals']['margin']), (3300, 5700))
        self.assertEqual(start['totals']['vetoes'], ['loss_cap', 'margin_cap'])

    def test_receipts_change_neither_accounting_nor_risk(self):
        stable = ['totals', 'rows', 'closed', 'open', 'close_realized']
        self.assertEqual([self.frames['restored'][k] for k in stable], [self.frames['receipt'][k] for k in stable])
        self.assertIn('unresolved_entry', self.frames['receipt']['gates'])

    def test_partial_lands_on_caps_without_implying_readiness(self):
        frame = self.frames['partial']
        self.assertEqual(frame['totals']['projected'], frame['totals']['caps'])
        self.assertEqual(frame['totals']['vetoes'], [])
        self.assertEqual((frame['closed'], frame['open'], frame['close_realized']), (20_000, 40_000, 32))
        self.assertEqual(frame['gates'], ['close_in_flight', 'unresolved_entry'])
        self.assertEqual(frame['assessment'], 'blocked')

    def test_restart_and_unexplained_flatness_keep_other_tickets_and_booked_leg(self):
        first = self.frames['partial']
        for key in ('restart', 'mismatch'):
            rebuilt = self.frames[key]
            self.assertEqual(rebuilt['rows'], first['rows'])
            self.assertEqual((rebuilt['open'], rebuilt['close_realized']), (40_000, 32))
            self.assertIn('fresh_close_proof_required', rebuilt['gates'])

    def test_confirmed_close_changes_only_target_leg_and_withdrawal_changes_only_reservation(self):
        first, terminal, withdrawn = (self.frames[k] for k in ('partial', 'terminal', 'withdrawn'))
        self.assertEqual(terminal['rows'][1:], first['rows'][1:])
        self.assertEqual(terminal['rows'][0]['volume_e6'], 20_000)
        self.assertEqual(terminal['close_realized'], -178)
        self.assertEqual(withdrawn['rows'], terminal['rows'][:-1])
        self.assertEqual((withdrawn['totals']['loss'], withdrawn['totals']['margin']), (2000, 3300))
        self.assertEqual(withdrawn['assessment'], 'blocked')
        self.assertEqual(self.frames['cleared']['assessment'], 'fits_fixture')

    def test_daily_latch_stays_despite_rebound_and_unchanged_receipts(self):
        latch, rebound = (self.frames[k] for k in ('latched', 'rebound'))
        self.assertEqual((latch['equity'], rebound['equity']), (6000, 10_000))
        self.assertIn('daily_drawdown', latch['gates'])
        self.assertEqual(rebound['totals']['vetoes'], [])
        self.assertIn('daily_drawdown', rebound['gates'])
        self.assertEqual(rebound['close_realized'], -178)
        self.assertEqual(rebound['assessment'], 'blocked')
        self.assertEqual(latch['rows'], rebound['rows'])

    def test_each_cap_refuses_one_cent_over_exact_equality(self):
        held = RiskRow('position', 5, 'XAUUSD', 'sell', 40_000, 3000, 5000)
        self.assertEqual(review_risk((held,), CANDIDATE, 10_000, 'EURUSD')['vetoes'], [])
        self.assertEqual(review_risk((held,), replace(CANDIDATE, loss_cents=1001), 10_000, 'EURUSD')['vetoes'],
                         ['single_cap', 'loss_cap'])
        self.assertEqual(review_risk((held,), replace(CANDIDATE, margin_cents=2001), 10_000, 'EURUSD')['vetoes'],
                         ['margin_cap'])
        self.assertEqual(review_risk((held,), CANDIDATE, 9_999, 'EURUSD')['vetoes'],
                         ['single_cap', 'loss_cap', 'margin_cap'])

    def test_wrong_selection_duplicate_ticket_and_unknown_equity_refuse(self):
        held = RiskRow('position', 7, 'BTCUSD', 'buy', 20_000, 700, 1700)
        self.assertEqual(review_risk((held,), CANDIDATE, 10_000, 'GBPUSD')['vetoes'], ['symbol_not_selected'])
        with self.assertRaises(ValueError):
            review_risk((held, replace(held, symbol='EURUSD')), CANDIDATE, 10_000, 'EURUSD')
        for equity in (None, 0, True, 10_000.0):
            with self.subTest(equity=equity), self.assertRaises(ValueError):
                review_risk((held,), CANDIDATE, equity, 'EURUSD')

    def test_outstanding_reservation_occupies_one_fixture_slot(self):
        held = tuple(RiskRow('position', k, 'EURUSD', 'sell', 20_000, 500, 500) for k in range(1, 5))
        pending = RiskRow('reservation', 10, 'XAUUSD', 'unresolved', 20_000, 500, 500)
        self.assertEqual(review_risk(held, CANDIDATE, 10_000, 'EURUSD')['vetoes'], [])
        self.assertEqual(review_risk((*held, pending), CANDIDATE, 10_000, 'EURUSD')['vetoes'], ['slots_occupied'])


if __name__ == '__main__':
    unittest.main()
