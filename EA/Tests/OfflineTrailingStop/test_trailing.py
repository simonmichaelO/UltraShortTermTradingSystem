"""Trailing-rule, proof-separation, restart and refusal checks for the offline trailing slice."""

from itertools import permutations
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from EA.Tests.OfflineEntryHistory.journal import MAX_RECORDS
from EA.Tests.OfflineEntryHistory.model import Cue, MAX_CLOCK
from EA.Tests.OfflineExecutionLab.lifecycle import MIN_STOP
from EA.Tests.OfflinePairedOrders.book import Mark
from EA.Tests.OfflinePositionContinuity.cases import SCOPE, SELL
from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, canonical_json
from EA.Tests.OfflineStopRecovery.book import Basis, Event as StopEvent, Market, Proposal, Receipt, _price
from EA.Tests.OfflineStopRecovery.cases import (
    FIRST, NOMINAL, ORIGINAL, account as stop_account, origin_source,
)
from EA.Tests.OfflineStopRecovery.journal import StopJournal
from EA.Tests.OfflineTrailingStop.book import Event
from EA.Tests.OfflineTrailingStop.cases import (
    FIRST_TRAIL, churn_and_adaptive_distance, quote, retrace_never_widens, scenarios, source, stop, trail_tightens,
)
from EA.Tests.OfflineTrailingStop.journal import Source, TrailJournal, _anchor, load
from EA.Tests.OfflineTrailingStop.policy import (
    HOLD, MAX_HISTORY, MAX_SIGNALS, PROPOSE, TrailPolicy, decide, trail_points,
)

ENTRY = 108_074
CONFIRMED = 108_074
BREAK_EVEN = 108_064
ORIGINAL_LOSS = 92


def finance(view):
    return tuple(view[key] for key in ('cash_cents', 'realized_cents', 'entry_fees_cents', 'exit_fees_cents'))


def position(view):
    row = view['origin_tickets'][0]
    return row['open_e6'], row['closed_e6'], row['stop_points']


def decision(view):
    d = view['last_decision']
    return None if d is None else (d['kind'], d['reason'], d['target'], d['trail'], d['gain'])


def decision_of(d):
    return (d.kind, d.reason, d.target, d.trail, d.gain)


class Checks(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix='tickframe-trailing-tests-')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source, self.stop_journal = source(self.root)
        self.path = self.root / 'trail.json'
        self.j = TrailJournal.create(self.path, self.source)

    def take(self, at, data, want):
        self.assertEqual(self.j.observe(Event(at, data)), want)
        return self.j.review()

    def propose_first(self, at=18):
        return self.take(at, quote(at, bid=108_056, ask=108_060), 'trail_proposed')

    # --- anchor and policy -----------------------------------------------------------------
    def test_anchor_is_exact_and_trailing_starts_from_verified_proof(self):
        v = self.j.review()
        self.assertEqual((v['confirmed'], v['high_water'], v['break_even'], v['open_e6']),
                         (CONFIRMED, CONFIRMED, BREAK_EVEN, 20_000))
        self.assertEqual((v['gates'], v['status'], v['counts']),
                         ([], 'fits_offline_review', dict(signals=0, proposals=0, verified=0, refused_widen=0)))
        self.assertEqual((v['risk'][0]['loss_cents'], v['net_at_confirmed_cents'], v['modeled_lock_cents']),
                         (20, -20, 0))
        self.assertFalse(v['trailed_into_profit'])
        self.assertFalse(v['at_or_inside_break_even'])  # 108074 is still worse than the 108064 break-even.
        self.assertEqual(position(v), (20_000, 20_000, 108_110))
        # The view names the residual it describes, so no reader can mistake it for another position.
        self.assertEqual((v['symbol'], v['side'], v['position_id']), ('EURUSD', 'sell', 823))

    def test_policy_bounds_are_validated(self):
        for bad in (dict(base_trail=2), dict(min_trail=MIN_STOP - 1), dict(max_trail=20), dict(min_gain=0),
                    dict(window=0), dict(window=MAX_HISTORY + 1), dict(base_trail=10, max_trail=6),
                    dict(min_trail=8, base_trail=4), dict(min_gain=MAX_SIGNALS)):
            with self.assertRaises(InvalidCheckpoint):
                TrailPolicy(**bad)
        self.assertEqual(TrailPolicy(min_trail=MIN_STOP).min_trail, MIN_STOP)
        self.assertEqual(trail_points(TrailPolicy(), ()), 4)

    def test_the_distance_floor_makes_an_inside_buffer_suggestion_impossible(self):
        # `min_trail` is validated at or above MIN_STOP, and the suggested distance is exactly the
        # executable gap, so the buffer refusal in `decide` is defense in depth, never a live path.
        policy, basis, at = TrailPolicy(), Basis('sell', ENTRY, 20_000, 6), 20
        for span in range(0, 41):
            ask = 108_040
            d = decide(policy, basis, CONFIRMED, None, Market(SCOPE, SELL.key.symbol, at, ask - 4, ask),
                       True, (ask - span, ask), at)
            self.assertGreaterEqual(d.trail, MIN_STOP)
            self.assertNotEqual(d.reason, 'inside_executable_buffer')
            if d.target is not None:
                self.assertGreaterEqual(basis.distance(d.target, ask - 4, ask), MIN_STOP)

    def test_trail_distance_adapts_to_range_and_stays_clamped(self):
        expected = {0: 4, 1: 4, 2: 5, 4: 6, 8: 8, 15: 11, 16: 12, 24: 12, 400: 12}
        for span, want in expected.items():
            self.assertEqual(trail_points(TrailPolicy(), (100_000, 100_000 + span)), want, span)
        self.assertEqual(trail_points(TrailPolicy(window=2), (100_000, 100_040, 100_000, 100_001)), 4)
        self.assertEqual(trail_points(TrailPolicy(window=4), (100_000, 100_040, 100_000, 100_001)), 12)

    def test_every_derived_suggestion_tightens_and_clears_the_buffer(self):
        policy = TrailPolicy()
        at, combos, proposed = 20, 0, 0
        for side, entry in (('sell', ENTRY), ('buy', 107_000)):
            basis = Basis(side, entry, 20_000, 6)
            for confirmed in range(entry - 30, entry + 31):
                for executable in range(confirmed - 30, confirmed + 31):
                    bid, ask = (executable - 4, executable) if side == 'sell' else (executable, executable + 4)
                    d = decide(policy, basis, confirmed, None, Market(SCOPE, SELL.key.symbol, at, bid, ask),
                               True, (executable,), at)
                    combos += 1
                    self.assertIn(d.kind, (HOLD, PROPOSE))
                    if d.kind != PROPOSE:
                        continue
                    proposed += 1
                    self.assertTrue(basis.improves(d.target, confirmed), d)
                    self.assertGreaterEqual(basis.distance(d.target, bid, ask), MIN_STOP, d)
                    self.assertGreaterEqual(d.gain, policy.min_gain, d)
                    self.assertTrue(_price(d.target), d)
                    self.assertEqual(d.target, executable - basis.direction * d.trail, d)
                    self.assertNotEqual(d.target, confirmed, d)
        self.assertEqual(combos, 7_442)
        self.assertGreater(proposed, 500)

    def test_gain_and_direction_boundaries_hold_then_pass(self):
        policy, basis, at = TrailPolicy(), Basis('sell', ENTRY, 20_000, 6), 20

        def run(ask, confirmed, *, trail_span=()):
            history = (*trail_span, ask)
            return decision_of(decide(policy, basis, confirmed, None,
                                      Market(SCOPE, SELL.key.symbol, at, ask - 4, ask), True, history, at))

        self.assertEqual(run(108_069, CONFIRMED)[1], 'gain_below_minimum')   # one point better
        self.assertEqual(run(108_068, CONFIRMED)[1], 'trail_target_suggested')  # two points clears the gate
        self.assertEqual(run(108_070, CONFIRMED)[1], 'no_improvement')       # exactly flat
        self.assertEqual(run(108_076, CONFIRMED)[1], 'would_widen')          # worse than confirmed
        self.assertEqual(run(108_076, 108_064)[1], 'would_widen')            # and worse than a trailed stop
        self.assertEqual(run(108_060, 108_064)[1], 'no_improvement')         # already fully trailed
        buy = Basis('buy', 107_000, 20_000, 6)
        up = decision_of(decide(policy, buy, 107_010, None,
                                Market(SCOPE, SELL.key.symbol, at, 107_024, 107_028), True, (107_024,), at))
        self.assertEqual(up[1], 'trail_target_suggested')
        self.assertEqual(up[2], 107_020)  # A buy trail sits below its bid.
        self.assertEqual(decide(policy, buy, 107_010, None, Market(SCOPE, SELL.key.symbol, at, 107_004, 107_008),
                                True, (107_004,), at).reason, 'would_widen')

    def test_a_missing_or_stale_quote_cannot_produce_a_suggestion(self):
        policy, basis = TrailPolicy(), Basis('sell', ENTRY, 20_000, 6)
        q = Market(SCOPE, SELL.key.symbol, 20, 108_056, 108_060)
        self.assertEqual(decide(policy, basis, CONFIRMED, None, None, False, (), 20).reason, 'no_current_quote')
        self.assertEqual(decide(policy, basis, CONFIRMED, None, q, False, (108_060,), 20).reason, 'no_current_quote')
        pending = Proposal(SELL.key, FIRST_TRAIL, CONFIRMED, BREAK_EVEN, 20_000)
        self.assertEqual(decide(policy, basis, CONFIRMED, pending, q, True, (108_060,), 20).reason, 'proposal_pending')
        with self.assertRaises(InvalidCheckpoint):
            decide(policy, basis, CONFIRMED, None, q, True, (108_059,), 20)  # history must end at the quote

    # --- suggestion is not proof ------------------------------------------------------------
    def test_a_derived_suggestion_changes_no_booked_fact(self):
        before = self.j.review()
        after = self.propose_first()
        self.assertEqual((after['confirmed'], after['high_water'], after['last_confirmed']),
                         (CONFIRMED, CONFIRMED, CONFIRMED))
        self.assertEqual(finance(after), finance(before))
        self.assertEqual(position(after), position(before))
        self.assertEqual(after['risk'][0]['loss_cents'], 20)
        self.assertEqual(decision(after), (PROPOSE, 'trail_target_suggested', BREAK_EVEN, 4, 10))
        # The exposed decision must carry its outcome, or a suggestion reads as a refusal.
        self.assertEqual(after['last_decision']['outcome'], 'proposal_not_applied')
        self.assertEqual(after['signals'][-1], after['last_decision'])
        self.assertEqual(after['counts'], dict(signals=1, proposals=1, verified=0, refused_widen=0))
        self.assertFalse(after['stop_fresh'] is False and after['account_fresh'])
        self.assertFalse(after['account_fresh'])
        self.assertIn('trailing_proposal_unverified', after['gates'])
        self.assertEqual(after['pending']['request_id'], FIRST_TRAIL)
        self.assertEqual(after['pending']['target_stop'], BREAK_EVEN)
        # The suggested price is never presented as the working or confirmed stop.
        self.assertEqual(after['current_stop'], CONFIRMED)
        self.assertEqual(after['last_confirmed'], CONFIRMED)
        self.assertNotEqual(after['current_stop'], after['pending']['target_stop'])

    def test_receipt_for_a_trailed_stop_proves_nothing(self):
        self.propose_first()
        v = self.take(18, Receipt(SELL.key, FIRST_TRAIL, BREAK_EVEN), 'receipt_not_applied')
        self.assertEqual((v['confirmed'], v['high_water'], v['receipt_s']), (CONFIRMED, CONFIRMED, 18))
        self.assertEqual(v['risk'][0]['loss_cents'], 20)
        self.assertIn('proposal_still_unresolved', v['gates'])
        self.assertEqual(self.take(18, Receipt(SELL.key, FIRST_TRAIL, BREAK_EVEN), 'receipt_already_seen')
                         ['confirmed'], CONFIRMED)

    def test_proposals_never_stack_and_request_ids_are_never_reused(self):
        self.propose_first()
        seen = {FIRST_TRAIL}
        for at, ask in ((19, 108_054), (20, 108_050), (21, 108_046)):
            v = self.take(at, quote(at, bid=ask - 4, ask=ask), 'executable_quote_observed')
            self.assertEqual(decision(v)[1], 'proposal_pending')
            # A held decision still records what was observed, so the ledger never shows a gap.
            self.assertEqual(v['last_decision']['executable'], ask)
            self.assertIsNone(v['last_decision']['target'])
            self.assertIsNone(v['last_decision']['outcome'])
            self.assertGreaterEqual(v['last_decision']['trail'], v['policy']['min_trail'])
            self.assertEqual(v['pending']['request_id'], FIRST_TRAIL)
            self.assertEqual(v['confirmed'], CONFIRMED)
            seen.add(v['pending']['request_id'])
        self.assertEqual(self.j._book._request_rev, FIRST_TRAIL)
        self.assertEqual(seen, {FIRST_TRAIL})

    def test_supplied_proposals_and_unknown_cues_are_refused(self):
        self.assertEqual(self.j.observe(Event(18, Proposal(SELL.key, 999, CONFIRMED, BREAK_EVEN, 20_000))),
                         'trail_proposal_must_be_derived')
        self.assertEqual(self.j.review()['counts']['proposals'], 0)
        self.assertEqual(self.j.observe(Event(18, Cue('bogus'))), 'trail_observation_refused')
        self.assertEqual(self.j.observe(Event(17, quote(17, bid=108_056, ask=108_060))), 'trail_observation_refused')

    # --- restart ---------------------------------------------------------------------------
    def test_restart_keeps_the_pending_trail_but_no_freshness(self):
        self.propose_first()
        self.take(19, quote(19, bid=108_050, ask=108_054), 'executable_quote_observed')
        head, parents = self.j.head, self.parent_bytes()
        self.j = TrailJournal.reopen(self.path, self.source, head, 20)
        v = self.j.review()
        self.assertEqual(v['gates'][0], 'current_stop_read_needed')
        self.assertIn('trailing_proposal_unverified', v['gates'])
        self.assertEqual((v['confirmed'], v['pending']['request_id'], v['pending']['target_stop']),
                         (CONFIRMED, FIRST_TRAIL, BREAK_EVEN))
        self.assertFalse(v['stop_fresh'] or v['account_fresh'] or v['equity_fresh'])
        self.assertIsNone(v['quote'])
        self.assertEqual(v['history'], [108_060, 108_054])  # The path survives as a record only.
        self.assertEqual(v['risk'][0]['loss_cents'], ORIGINAL_LOSS)
        self.assertEqual(finance(v), (7_980, -8, 18, 6))
        self.assertEqual(self.parent_bytes(), parents)

    def test_a_pre_restart_capture_cannot_verify_the_trail(self):
        self.propose_first()
        self.j = TrailJournal.reopen(self.path, self.source, self.j.head, 20)
        v = self.take(21, stop(3, 19, BREAK_EVEN, FIRST_TRAIL), 'stop_read_not_current_complete')
        self.assertEqual((v['confirmed'], v['high_water']), (CONFIRMED, CONFIRMED))
        self.assertEqual(v['risk'][0]['loss_cents'], ORIGINAL_LOSS)

    def test_only_a_verified_read_moves_the_confirmed_stop(self):
        self.propose_first()
        self.take(19, quote(19, bid=108_052, ask=108_056), 'executable_quote_observed')
        v = self.take(19, stop(3, 19, BREAK_EVEN, FIRST_TRAIL), 'tightened_stop_verified')
        self.assertEqual((v['confirmed'], v['high_water'], v['confirmed_id'], v['last_confirmed']),
                         (BREAK_EVEN, BREAK_EVEN, FIRST_TRAIL, BREAK_EVEN))
        self.assertIsNone(v['pending'])
        self.assertEqual((v['risk'][0]['loss_cents'], v['net_at_confirmed_cents']), (0, 0))
        self.assertEqual(v['counts']['verified'], 1)
        self.assertTrue(v['at_or_inside_break_even'])
        self.assertNotIn('trailing_proposal_unverified', v['gates'])

    def test_a_mismatched_read_still_cannot_adopt_the_suggestion(self):
        self.propose_first()
        self.take(19, quote(19, bid=108_052, ask=108_056), 'executable_quote_observed')
        for read, want in ((stop(3, 19, BREAK_EVEN, 999), 'reported_stop_not_joined'),
                           (stop(4, 19, 108_060, FIRST_TRAIL), 'reported_stop_not_joined'),
                           (stop(5, 19, BREAK_EVEN, FIRST_TRAIL, volume_e6=10_000), 'residual_quantity_disputed'),
                           (stop(6, 19, None, FIRST_TRAIL), 'residual_stop_unconfirmed'),
                           (stop(7, 19, 108_080, FIRST_TRAIL), 'reported_stop_moved_back')):
            v = self.take(19, read, want)
            self.assertEqual(v['confirmed'], CONFIRMED, want)
        self.assertEqual(self.take(19, stop(8, 19, BREAK_EVEN, FIRST_TRAIL), 'tightened_stop_verified')
                         ['confirmed'], BREAK_EVEN)

    # --- never widen, never infer a fill ----------------------------------------------------
    def test_trailing_never_widens_across_a_retracement(self):
        self.propose_first()
        self.take(19, quote(19, bid=108_052, ask=108_056), 'executable_quote_observed')
        v = self.take(19, stop(3, 19, BREAK_EVEN, FIRST_TRAIL), 'tightened_stop_verified')
        confirmed = [v['confirmed']]
        for at, bid, ask, want in ((20, 108_058, 108_062, 'executable_quote_observed'),
                                   (21, 108_059, 108_063, 'executable_quote_observed'),
                                   (22, 108_066, 108_070, 'quote_reached_last_stop'),
                                   (23, 108_074, 108_078, 'quote_reached_last_stop')):
            self.assertEqual(self.j.observe(Event(at, quote(at, bid=bid, ask=ask))), want)
            v = self.j.review()
            confirmed.append(v['confirmed'])
            self.assertLessEqual(v['confirmed'], BREAK_EVEN)
            self.assertLessEqual(v['high_water'], BREAK_EVEN)
        self.assertEqual(confirmed, [BREAK_EVEN] * 5)
        self.assertEqual(v['counts']['refused_widen'], 2)  # Both pre-crossing retracements were refused.
        self.assertEqual(v['counts']['proposals'], 1)      # No retracement ever produced a request.
        self.assertIsNone(v['last_decision'])              # A crossing records no suggestion at all.
        self.assertEqual(v['signals'][-1]['reason'], 'would_widen')  # The ledger keeps the refusal.

    def test_a_quote_through_the_trailed_stop_infers_no_fill(self):
        story = retrace_never_widens(self.root / 'retrace.json', self.source)
        crossed = story.frames[4]['view']
        self.assertEqual(crossed['gates'][0], 'quote_reached_last_stop')
        self.assertEqual(position(crossed), (20_000, 20_000, 108_110))
        self.assertEqual(finance(crossed), (7_980, -8, 18, 6))
        self.assertEqual((crossed['confirmed'], crossed['high_water']), (BREAK_EVEN, BREAK_EVEN))
        self.assertEqual(crossed['risk'][0]['loss_cents'], ORIGINAL_LOSS)  # Fallback, not the trailed price.
        self.assertEqual(crossed['counts']['proposals'], 1)
        rebound = story.frames[5]['view']
        self.assertEqual((rebound['confirmed'], rebound['risk'][0]['loss_cents']), (BREAK_EVEN, ORIGINAL_LOSS))
        self.assertEqual(decision(rebound)[1], 'would_widen')

    def test_locked_modeled_profit_is_never_credited_elsewhere(self):
        story = trail_tightens(self.root / 'tighten.json', self.source)
        final = story.frames[-1]['view']
        self.assertEqual((final['confirmed'], final['high_water']), (108_058, 108_058))
        self.assertEqual(final['net_at_confirmed_cents'], 12)
        self.assertEqual(final['modeled_lock_cents'], 12)
        self.assertTrue(final['trailed_into_profit'])
        self.assertEqual(final['risk'][0]['loss_cents'], 0)  # Clamped, never negative.
        first = story.frames[0]['view']
        self.assertEqual([r['loss_cents'] for r in final['risk'][1:]], [r['loss_cents'] for r in first['risk'][1:]])
        self.assertEqual(finance(final), finance(first))
        self.assertEqual(position(final), position(first))
        # The aggregate only ever falls by the residual's own modeled loss, never by its locked profit.
        self.assertEqual(final['projection']['loss'], sum(r['loss_cents'] for r in final['risk']))
        self.assertEqual(first['projection']['loss'] - final['projection']['loss'], 20)
        self.assertEqual(final['projection']['projected']['single'], first['projection']['projected']['single'])
        self.assertEqual(final['projection']['projected']['loss'], final['projection']['loss'] + 1_000)
        self.assertEqual(final['projection']['margin'], first['projection']['margin'])  # A stop frees no margin.

    def test_churn_gate_suppresses_a_sub_minimum_gain_without_consuming_an_id(self):
        story = churn_and_adaptive_distance(self.root / 'churn.json', self.source)
        suppressed, accepted = story.frames[1]['view'], story.frames[2]['view']
        self.assertEqual(decision(suppressed), (HOLD, 'gain_below_minimum', 108_073, 4, 1))
        self.assertIsNone(suppressed['last_decision']['outcome'])  # Nothing was requested.
        self.assertEqual(suppressed['counts'], dict(signals=1, proposals=0, verified=0, refused_widen=0))
        self.assertIsNone(suppressed['pending'])
        self.assertEqual(decision(accepted), (PROPOSE, 'trail_target_suggested', 108_072, 5, 2))
        self.assertEqual(accepted['pending']['request_id'], FIRST_TRAIL)
        self.assertEqual(story.frames[-1]['view']['trail_points'], 10)  # Volatile spacing persists.
        self.assertFalse(accepted['at_or_inside_break_even'])           # 108074 has not reached 108064.
        self.assertFalse(story.frames[-1]['view']['at_or_inside_break_even'])  # Nor has 108072.

    def test_signal_and_history_ledgers_stay_bounded(self):
        for step in range(40):
            at, ask = 18 + step, 108_060 - (step % 5)
            self.j.observe(Event(at, quote(at, bid=ask - 4, ask=ask)))
        v = self.j.review()
        self.assertEqual((len(v['signals']), len(v['history'])), (MAX_SIGNALS, MAX_HISTORY))
        self.assertEqual(v['counts']['signals'], 40)
        self.assertEqual(v['counts']['proposals'], 1)  # One unresolved proposal blocks the rest.
        self.assertEqual(self.j._book._request_rev, FIRST_TRAIL)
        self.assertTrue(all(row['reason'] for row in v['signals']))

    def test_the_proposal_budget_stops_suggesting_and_never_starts_sending(self):
        # Thirty-two accepted proposals exhaust the fixture budget. The rule then holds: it stops
        # deriving suggestions, consumes no further request ID and still changes no confirmed stop.
        rev, at = 2, 17
        for _ in range(MAX_SIGNALS):
            v = self.j.review()
            at += 1
            ask = v['confirmed'] - 14                     # Keep falling so each target improves.
            self.assertEqual(self.j.observe(Event(at, quote(at, bid=ask - 4, ask=ask))),
                             'trail_proposed')
            pending = self.j.review()['pending']
            self.assertIsNotNone(pending)
            at += 1
            target = pending['target_stop']
            self.j.observe(Event(at, quote(at, bid=target - 20, ask=target - 16)))
            rev += 1
            self.assertIn(self.j.observe(Event(at, stop(rev, at, target, pending['request_id']))),
                          ('tightened_stop_verified', 'known_stop_verified'))
        exhausted_at = at + 1
        before = self.j.review()
        self.assertEqual(before['counts']['proposals'], MAX_SIGNALS)
        self.assertEqual(self.j.observe(Event(exhausted_at, quote(exhausted_at, bid=107_861,
                                                                 ask=107_865))),
                         'executable_quote_observed')
        after = self.j.review()
        held = after['last_decision']
        self.assertEqual((held['kind'], held['reason']), (HOLD, 'signal_budget_exhausted'))
        # The row still records what the rule would have suggested, so the budget is the only
        # reason nothing was proposed -- and that suggestion was a genuine tightening.
        self.assertTrue(Basis('sell', ENTRY, 20_000, 6).improves(held['target'], held['confirmed']))
        self.assertGreaterEqual(held['gain'], after['policy']['min_gain'])
        self.assertGreaterEqual(held['trail'], MIN_STOP)
        self.assertIsNone(held['outcome'])                            # No request ID was consumed.
        self.assertEqual(after['counts']['proposals'], MAX_SIGNALS)   # No further proposal was made.
        self.assertIsNone(after['pending'])
        self.assertEqual(after['confirmed'], before['confirmed'])     # Nothing moved without proof.
        self.assertEqual(self.j._book._request_rev, FIRST_TRAIL + MAX_SIGNALS - 1)
        self.assertLessEqual(len(self.j._events), MAX_RECORDS)        # Still inside the journal bound.
        self.assertLessEqual(exhausted_at, MAX_CLOCK)                 # Still inside the fixture clock.
        self.assertEqual(after['counts']['verified'], MAX_SIGNALS)    # Every proposal was proved.

    # --- journal integrity -----------------------------------------------------------------
    def parent_bytes(self):
        return (self.source.stop.path.read_bytes(), self.source.stop_path.read_bytes())

    def test_journal_replays_deterministically_and_refuses_tampering(self):
        self.propose_first()
        self.take(19, quote(19, bid=108_050, ask=108_054), 'executable_quote_observed')
        head, raw = self.j.head, self.path.read_bytes()
        origin, stop_events = _anchor(self.source, TrailPolicy())
        events, book = load(self.path, self.source, origin, stop_events, head, TrailPolicy())
        self.assertEqual(len(events), 2)
        self.assertEqual(canonical_json(book.review()), canonical_json(self.j.review()))
        self.path.write_bytes(raw.replace(b'"ask":108060', b'"ask":108061'))
        with self.assertRaises(InvalidCheckpoint):
            TrailJournal.reopen(self.path, self.source, head, 20, TrailPolicy())
        self.path.write_bytes(raw.replace(b'"tickframe-fixture-trailing-stop-v1"', b'"tickframe-fixture-stop-recovery-v1"'))
        with self.assertRaises(InvalidCheckpoint):
            TrailJournal.reopen(self.path, self.source, head, 20, TrailPolicy())
        self.path.write_bytes(raw)
        reopened = TrailJournal.reopen(self.path, self.source, head, 20, TrailPolicy())
        self.assertEqual(reopened.review()['pending']['request_id'], FIRST_TRAIL)

    def test_failed_replacement_never_publishes_a_trailed_stop(self):
        self.propose_first()
        head, raw, parents = self.j.head, self.path.read_bytes(), self.parent_bytes()
        with patch('EA.Tests.OfflineTrailingStop.journal.replace_scratch_file', side_effect=OSError('disk')):
            self.assertEqual(self.j.observe(Event(19, quote(19, bid=108_050, ask=108_054))),
                             'trail_checkpoint_unavailable')
        self.assertEqual(self.path.read_bytes(), raw)
        self.assertEqual(self.parent_bytes(), parents)
        self.assertEqual(self.j.observe(Event(20, quote(20, bid=108_046, ask=108_050))),
                         'trail_checkpoint_unavailable')
        self.assertIn('trail_checkpoint_unavailable', self.j.review()['gates'])

    def test_tampered_parent_prefixes_fail_closed_and_stay_read_only(self):
        for name in ('position', 'stop'):
            with self.subTest(parent=name):
                path = self.root / f'trail-{name}.json'
                journal = TrailJournal.create(path, self.source)
                self.assertEqual(journal.observe(Event(18, quote(18, bid=108_056, ask=108_060))), 'trail_proposed')
                head, published = journal.head, path.read_bytes()
                tampered = self.source.stop.path if name == 'position' else self.source.stop_path
                original = tampered.read_bytes()
                tampered.write_bytes(original + b' ')
                try:
                    self.assertEqual(journal.observe(Event(19, quote(19, bid=108_050, ask=108_054))),
                                     'trail_checkpoint_unavailable')
                    self.assertEqual(path.read_bytes(), published)  # Nothing new was published.
                    self.assertIn('trail_checkpoint_unavailable', journal.review()['gates'])
                    with self.assertRaises(InvalidCheckpoint):
                        TrailJournal.reopen(path, self.source, head, 20, TrailPolicy())
                finally:
                    tampered.write_bytes(original)
                self.assertEqual(tampered.read_bytes(), original)

    def test_child_reopens_both_parent_heads_and_preserves_the_trail_record(self):
        self.propose_first()
        self.take(19, quote(19, bid=108_052, ask=108_056), 'executable_quote_observed')
        self.take(19, stop(3, 19, BREAK_EVEN, FIRST_TRAIL), 'tightened_stop_verified')
        parents = self.parent_bytes()
        pos_head, stop_head, head = self.source.stop.head, self.source.stop_head, self.j.head
        code = '''
from dataclasses import asdict
from pathlib import Path
import json, sys
from EA.Tests.OfflineRecoveryLab.recovery_ledger import Head
from EA.Tests.OfflineStopRecovery.journal import Source as StopSource
from EA.Tests.OfflinePositionContinuity.cases import SEED
from EA.Tests.OfflineTrailingStop.journal import Source, TrailJournal
from EA.Tests.OfflineTrailingStop.policy import TrailPolicy
src = Source(StopSource(Path(sys.argv[2]), SEED, Head(int(sys.argv[4]), sys.argv[5])),
             Path(sys.argv[3]), Head(int(sys.argv[6]), sys.argv[7]))
j = TrailJournal.reopen(Path(sys.argv[1]), src, Head(int(sys.argv[8]), sys.argv[9]), int(sys.argv[10]), TrailPolicy())
v = j.review()
print(json.dumps(dict(head=asdict(j.head), confirmed=v['confirmed'], high_water=v['high_water'],
                      pending=None if v['pending'] is None else v['pending']['request_id'],
                      risk=v['risk'][0]['loss_cents'], cash=v['cash_cents'], gates=v['gates'],
                      counts=v['counts'], history=v['history'])))
'''
        result = subprocess.run([
            sys.executable, '-B', '-c', code, str(self.path), str(self.source.stop.path), str(self.source.stop_path),
            str(pos_head.revision), pos_head.digest, str(stop_head.revision), stop_head.digest,
            str(head.revision), head.digest, '20',
        ], cwd=Path(__file__).resolve().parents[3], check=True, capture_output=True, text=True, timeout=20)
        child = json.loads(result.stdout)
        self.assertEqual(child['confirmed'], BREAK_EVEN)
        self.assertEqual(child['high_water'], BREAK_EVEN)
        self.assertIsNone(child['pending'])
        self.assertEqual(child['risk'], ORIGINAL_LOSS)  # Verified price, but no fresh proof after reopen.
        self.assertEqual(child['cash'], 7_980)
        self.assertEqual(child['history'], [108_060, 108_056])
        self.assertIn('current_stop_read_needed', child['gates'])
        self.assertEqual(child['head']['revision'], head.revision + 1)
        self.assertEqual(len(child['head']['digest']), 64)
        self.assertEqual(self.parent_bytes(), parents)

    def test_the_confirmed_stop_is_itself_the_high_water_record(self):
        # Nothing may widen a confirmed stop, so no separate high-water state is kept or needed.
        self.assertFalse(hasattr(self.j._book, '_high_water'))
        story = trail_tightens(self.root / 'hw.json', self.source)
        seen = []
        for frame in story.frames:
            v = frame['view']
            self.assertEqual(v['high_water'], v['confirmed'])
            self.assertEqual(v['high_water'], v['last_confirmed'])
            seen.append(v['confirmed'])
        self.assertEqual(seen, sorted(seen, reverse=True))  # Monotone tightening for a sell.
        self.assertEqual(seen[-1], 108_058)
        retrace = retrace_never_widens(self.root / 'hw2.json', self.source)
        self.assertEqual({f['view']['high_water'] for f in retrace.frames}, {CONFIRMED, BREAK_EVEN})

    def test_a_parent_changed_between_anchor_and_write_is_never_published(self):
        self.propose_first()
        published, head = self.path.read_bytes(), self.j.head
        parent, original = self.source.stop_path, self.source.stop_path.read_bytes()

        def anchor_then_tamper(source, policy):
            result = _anchor(source, policy)
            parent.write_bytes(original + b' ')  # The parent changes inside the write window.
            return result

        try:
            with patch('EA.Tests.OfflineTrailingStop.journal._anchor', anchor_then_tamper):
                self.assertEqual(self.j.observe(Event(19, quote(19, bid=108_050, ask=108_054))),
                                 'trail_checkpoint_unavailable')
            self.assertEqual(self.path.read_bytes(), published)  # Nothing replaced the good record.
            self.assertEqual(self.j.head, head)
            with self.assertRaises(InvalidCheckpoint):
                TrailJournal.reopen(self.path, self.source, head, 20, TrailPolicy())
        finally:
            parent.write_bytes(original)
        self.assertEqual(parent.read_bytes(), original)

    def test_a_sequential_stale_writer_cannot_overwrite_a_newer_record(self):
        self.propose_first()
        stale_head = self.j.head
        newer = TrailJournal.reopen(self.path, self.source, stale_head, 19)
        self.assertEqual(newer.head.revision, stale_head.revision + 1)
        newer_bytes = self.path.read_bytes()
        # This handle still believes the file is one revision behind; it is not a lock, only a check.
        self.assertEqual(self.j.observe(Event(20, quote(20, bid=108_050, ask=108_054))),
                         'trail_checkpoint_unavailable')
        self.assertEqual(self.path.read_bytes(), newer_bytes)
        self.assertEqual(self.j.head, stale_head)
        self.assertIn('trail_checkpoint_unavailable', self.j.review()['gates'])
        self.assertEqual(newer.review()['pending']['request_id'], FIRST_TRAIL)

    # --- walkthroughs ----------------------------------------------------------------------
    def test_whole_account_and_equity_stay_separate_from_trail_proof(self):
        self.propose_first()
        # At t=21 the anchor's t=17 equity mark has aged out, so each read must be re-proved alone.
        self.take(21, quote(21, bid=108_052, ask=108_056), 'executable_quote_observed')
        v = self.take(21, stop_account(3, 21, CONFIRMED), 'account_read_waits_for_stop')
        self.assertFalse(v['account_fresh'] or v['equity_fresh'])
        self.assertEqual(v['confirmed'], CONFIRMED)
        self.take(21, stop(3, 21, BREAK_EVEN, FIRST_TRAIL), 'tightened_stop_verified')
        v = self.take(21, stop_account(4, 21, CONFIRMED), 'account_read_does_not_match_residuals')
        self.assertFalse(v['account_fresh'])
        v = self.take(21, stop_account(5, 21, BREAK_EVEN), 'account_read_joined')
        self.assertTrue(v['account_fresh'] and v['stop_fresh'])
        self.assertFalse(v['equity_fresh'])  # The equity mark is a separate, still-stale read.
        self.assertIn('current_equity_mark_needed', v['gates'])
        v = self.take(21, Mark(SCOPE, 3, 21, 10_000), 'equity_mark_observed')
        self.assertTrue(v['equity_fresh'] and v['account_fresh'] and v['stop_fresh'])
        self.assertEqual(v['gates'], [])
        self.assertEqual(v['status'], 'fits_offline_review')

    def test_twenty_four_arrival_orders_retain_facts_and_only_join_in_causal_order(self):
        names = ('quote', 'stop', 'mark', 'account')
        joined, verified = 0, 0
        for order in permutations(names):
            with self.subTest(order=order):
                tmp = TemporaryDirectory(prefix='tickframe-trail-order-')
                self.addCleanup(tmp.cleanup)
                root = Path(tmp.name)
                anchor, _ = source(root)
                journal = TrailJournal.create(root / 'trail.json', anchor)
                self.assertEqual(journal.observe(Event(18, quote(18, bid=108_056, ask=108_060))), 'trail_proposed')
                facts = {
                    'quote': quote(19, bid=108_052, ask=108_056),
                    'stop': stop(3, 19, BREAK_EVEN, FIRST_TRAIL),
                    'mark': Mark(SCOPE, 3, 19, 10_000),
                    'account': stop_account(4, 19, BREAK_EVEN),
                }
                for name in order:
                    journal.observe(Event(19, facts[name]))
                v = journal.review()
                quote_first = order.index('quote') < order.index('stop')
                self.assertEqual(v['confirmed'], BREAK_EVEN if quote_first else CONFIRMED)
                self.assertEqual(v['stop_fresh'], quote_first)
                self.assertEqual(v['equity_fresh'], True)
                self.assertEqual(v['account_fresh'], quote_first and order.index('stop') < order.index('account'))
                self.assertEqual(v['pending'] is None, quote_first)
                self.assertEqual(v['counts']['proposals'], 1)
                joined += v['account_fresh']
                verified += v['stop_fresh']
        self.assertEqual(verified, 12)   # Only a quote before the read can verify the trail.
        self.assertEqual(joined, 4)      # quote, then read, then account; the mark may sit anywhere.

    def test_a_verified_trail_does_not_clear_a_day_lock(self):
        locked_root = self.root / 'locked'
        locked_root.mkdir()
        position = origin_source(locked_root / 'position-prefix.json', locked=True)
        stop_path = locked_root / 'stop-prefix.json'
        stop_journal = StopJournal.create(stop_path, position)
        for row in (StopEvent(15, quote(15, bid=108_050, ask=108_054)), StopEvent(15, stop(1, 15, ORIGINAL, 0)),
                    StopEvent(15, Mark(SCOPE, 1, 15, 10_000)), StopEvent(15, stop_account(1, 15, ORIGINAL)),
                    StopEvent(16, FIRST), StopEvent(17, quote(17, bid=108_050, ask=108_054)),
                    StopEvent(17, stop(2, 17, NOMINAL, FIRST.request_id)), StopEvent(17, Mark(SCOPE, 2, 17, 10_500)),
                    StopEvent(17, stop_account(2, 17, NOMINAL))):
            stop_journal.observe(row)
        journal = TrailJournal.create(locked_root / 'trail.json', Source(position, stop_path, stop_journal.head))
        self.assertIn('daily_drawdown', journal.review()['gates'])
        self.assertEqual(journal.observe(Event(18, quote(18, bid=108_056, ask=108_060))), 'trail_proposed')
        self.assertEqual(journal.observe(Event(19, quote(19, bid=108_052, ask=108_056))), 'executable_quote_observed')
        v = journal.observe(Event(19, stop(3, 19, BREAK_EVEN, FIRST_TRAIL)))
        self.assertEqual(v, 'tightened_stop_verified')
        review = journal.review()
        self.assertEqual(review['confirmed'], BREAK_EVEN)
        self.assertIn('daily_drawdown', review['gates'])
        self.assertEqual(review['status'], 'blocked')  # A latched drawdown survives a rebound and a trailed stop.

    def test_walkthroughs_are_deterministic_and_hold_their_invariants(self):
        first = scenarios()
        self.assertEqual(canonical_json(first), canonical_json(scenarios()))
        self.assertEqual([len(c['frames']) for c in first], [10, 7, 6])
        best = {'tighten': 108_058, 'retrace': BREAK_EVEN, 'churn': 108_072}
        for case in first:
            confirmed = []
            for frame in case['frames']:
                v = frame['view']
                confirmed.append(v['confirmed'])
                self.assertTrue(v['status'] in ('blocked', 'fits_offline_review'))
                self.assertEqual(v['status'], 'blocked' if v['gates'] else 'fits_offline_review')
                self.assertLessEqual(v['risk'][0]['loss_cents'], ORIGINAL_LOSS)
                self.assertGreaterEqual(v['modeled_lock_cents'], 0)
                if len(v['signals']) == v['counts']['signals']:  # Ledger not yet truncated.
                    self.assertEqual(v['counts']['proposals'], sum(1 for s in v['signals'] if s['kind'] == PROPOSE))
                    self.assertEqual(v['counts']['refused_widen'],
                                     sum(1 for s in v['signals'] if s['reason'] == 'would_widen'))
            self.assertEqual(min(confirmed), best[case['key']])
            self.assertEqual(confirmed, sorted(confirmed, reverse=True))  # Monotone tightening for a sell.


if __name__ == '__main__':
    unittest.main()
