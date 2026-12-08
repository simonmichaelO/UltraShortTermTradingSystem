"""Fault, cost and control-isolation checks. All quotations and marks are invented."""

from collections import Counter
from dataclasses import replace
import unittest

from app.replay.engine import LOOKBACK, replay
from app.replay.market import INSTRUMENTS, SCENARIOS, Quote, make_tape
from app.replay.model import ReplayInput

from EA.Tests.OfflineShadowReplay.shadow_audit import align
from EA.Tests.OfflineShadowReplay.shadow_control import control_tape
from EA.Tests.OfflineShadowReplay.shadow_runner import paper_replay, replay_paper_tape


INPUTS = ReplayInput()


def trend(duration=90, *, skip=(), shift=0, shift_at=16):
    return tuple(Quote(s, bid, bid + 5, 1) for s in range(duration) if s not in skip
                 for bid in [108_000 + s * 4 + (shift if s >= shift_at else 0)])


def opportunity_at(run, second):
    return next(o for o in run.opportunities if o.signal.second == second)


class Controls(unittest.TestCase):
    def test_auto_refused_at_restart_until_both_reconciliation_and_explicit_arm(self):
        marks = control_tape(360)
        self.assertEqual((marks[0].requested, marks[0].effective, marks[0].reason),
                         ('Off / Paper', 'Off confirmed', 'manual_off'))
        self.assertEqual(marks[60].reason, 'control_clear')
        self.assertEqual((marks[100].requested, marks[100].reason), ('On / Auto', 'reconciliation_pending'))
        self.assertEqual(marks[154].reason, 'reconciliation_pending')
        self.assertEqual(marks[155].reason, 'fresh_arm_required')
        self.assertEqual(marks[164].reason, 'fresh_arm_required')
        self.assertEqual(marks[165].reason, 'control_clear')

    def test_daily_drawdown_and_target_do_not_rearm_on_recovery_or_off(self):
        for profile, why, peak, equity, later in (
                ('drawdown', 'daily_drawdown', 15_000, 9_000, 13_000),
                ('target', 'daily_target', 160_000, 160_000, 155_000)):
            with self.subTest(profile=profile):
                marks = control_tape(360, profile)
                self.assertEqual(marks[204].reason, 'control_clear')
                self.assertEqual((marks[205].reason, marks[205].peak_cents, marks[205].equity_cents),
                                 (why, peak, equity))
                self.assertEqual((marks[220].requested, marks[220].reason, marks[220].equity_cents),
                                 ('On / Auto', why, later))
                self.assertEqual((marks[285].requested, marks[285].reason), ('Off / Paper', why))
                self.assertEqual(marks[359].reason, why)

    def test_paper_keeps_both_wins_and_losses_while_account_entries_are_blocked(self):
        paper = paper_replay(INPUTS, delay_s=2)
        account = control_tape(360)
        rows = align(paper, account)
        by_gate = Counter(row.at_signal.reason for row in rows if row.trade is not None)
        self.assertEqual(by_gate, {'manual_off': 1, 'reconciliation_pending': 1, 'daily_drawdown': 5,
                                   'control_clear': 3})
        self.assertEqual(account, control_tape(360))
        locked = [row.trade.net_cents for row in rows if row.trade and row.at_signal.drawdown]
        self.assertTrue(any(net > 0 for net in locked) and any(net < 0 for net in locked))
        self.assertFalse(paper.day_veto)
        self.assertEqual(paper, paper_replay(INPUTS, delay_s=2))
        off = align(paper, control_tape(360, 'off'))
        self.assertEqual([(r.opportunity, r.trade) for r in rows], [(r.opportunity, r.trade) for r in off])
        self.assertNotEqual([r.at_signal for r in rows], [r.at_signal for r in off])

    def test_held_paper_trade_is_managed_through_a_change_of_account_state(self):
        paper = paper_replay(INPUTS)
        account = control_tape(360)
        row = next(r for r in align(paper, account) if r.opportunity.signal.second == 90)
        self.assertEqual((row.at_signal.reason, account[row.trade.closed_second].reason),
                         ('control_clear', 'reconciliation_pending'))
        self.assertEqual((row.trade.closed_second, row.trade.exit_reason), (117, 'time_limit'))

    def test_attribution_preserves_control_at_signal_and_at_delayed_fill(self):
        paper = replay_paper_tape(INPUTS, trend(), duration=90, delay_s=2)
        marks = control_tape(90)
        # Stress an account-only change between the first signal and its simulated fill.
        marks = (*marks[:16], replace(marks[16], reason='reconciliation_pending'),
                 replace(marks[17], reason='reconciliation_pending'), *marks[18:])
        row = align(paper, marks)[0]
        self.assertEqual((row.at_signal.second, row.at_signal.reason, row.at_resolution.second,
                          row.at_resolution.reason), (15, 'manual_off', 17, 'reconciliation_pending'))
        self.assertEqual(row.trade.entered_second, 17)

    def test_invalid_alignment_rejected_instead_of_using_neighboring_account_evidence(self):
        paper = paper_replay(INPUTS)
        marks = control_tape(360)
        for broken in (marks[:-1], (*marks[1:2], *marks[1:])):
            with self.subTest(length=len(broken)), self.assertRaises(ValueError):
                align(paper, broken)
        with self.assertRaises(ValueError):
            align(replace(paper, trades=paper.trades[:-1]), marks)


class Paper(unittest.TestCase):
    def test_immediate_run_matches_reference_v08_closed_trade_ledger(self):
        v08, paper = replay(INPUTS), paper_replay(INPUTS)
        self.assertEqual(paper.closed_net_cents, 11_658)
        self.assertEqual(paper.marked_ending_cents, v08.summary.ending_equity_cents)
        self.assertEqual([(t.entered_second, t.closed_second, t.steps, t.net_cents) for t in paper.trades],
                         [(t.opened_second, t.closed_second, t.size_steps, t.net_cents) for t in v08.trades])

    def test_deterministic_delay_costs_and_separate_fee_accounting(self):
        a = paper_replay(INPUTS, delay_s=2)
        self.assertEqual(a, paper_replay(INPUTS, delay_s=2))
        self.assertEqual((a.closed_net_cents, a.cash_cents, len(a.trades)), (4464, 104_464, 10))
        raw, delay, spread, slip, fee = (sum(getattr(t, field) for t in a.trades) for field in (
            'raw_half_cents', 'delay_half_cents', 'spread_half_cents', 'slippage_half_cents', 'fees_cents'))
        self.assertEqual((raw, delay, spread, slip, fee), (32_431, 7913, 5992, 3202, 3198))
        self.assertEqual(raw - delay - spread - slip - 2 * fee, 2 * a.closed_net_cents)

    def test_long_and_short_prices_are_executable_side_plus_adverse_slippage(self):
        r = paper_replay(INPUTS, delay_s=2)
        self.assertEqual({t.side for t in r.trades}, {'buy', 'sell'})
        quotes = {q.second: q for q in make_tape(INPUTS)}
        for t in r.trades:
            start, end = quotes[t.entered_second], quotes[t.closed_second]
            prices = (start.ask + start.slippage, end.bid - end.slippage) if t.side == 'buy' else (
                start.bid - start.slippage, end.ask + end.slippage)
            self.assertEqual((t.entry_price, t.exit_price), prices)
            self.assertEqual(t.net_cents, (prices[1] - prices[0]) * t.steps * (1 if t.side == 'buy' else -1) - t.fees_cents)
            self.assertEqual(t.fees_cents, 2 * 3 * t.steps)
            self.assertEqual(t.entered_second, t.signal_second + 2)

    def test_adverse_delay_rechecks_size_and_never_tightens_the_original_stop(self):
        immediate = replay_paper_tape(INPUTS, trend(), duration=90).trades[0]
        delayed = replay_paper_tape(INPUTS, trend(), duration=90, delay_s=2).trades[0]
        self.assertLess(delayed.steps, immediate.steps)
        self.assertEqual(delayed.initial_stop, immediate.initial_stop)
        self.assertLessEqual(delayed.entry_risk_cents, 4000)  # Reference budget, below 10% hard cap.
        self.assertGreater(delayed.delay_half_cents, 0)

    def test_favorable_move_is_signed_but_cannot_increase_the_planned_size(self):
        immediate = replay_paper_tape(INPUTS, trend(), duration=90).trades[0]
        delayed = replay_paper_tape(INPUTS, trend(shift=-20), duration=90, delay_s=2).trades[0]
        self.assertEqual(delayed.signal_second, 15)
        self.assertEqual(delayed.steps, immediate.steps)
        self.assertEqual(delayed.initial_stop, immediate.initial_stop)
        self.assertLess(delayed.delay_half_cents, 0)

    def test_slipping_past_the_stop_before_due_voids_the_estimate_even_if_price_returns(self):
        tape = trend()
        broken = (*tape[:16], replace(tape[16], bid=107_900, ask=107_905), *tape[17:])
        r = replay_paper_tape(INPUTS, broken, duration=90, delay_s=2)
        event = opportunity_at(r, 15)
        self.assertEqual((event.outcome, event.resolved_second), ('stop_crossed_before_fill', 16))
        self.assertNotIn(15, [t.signal_second for t in r.trades])

    def test_wider_spread_on_due_quote_is_rechecked(self):
        initial = trend()
        for spread, expected in ((18, 'paper_fill'), (19, 'wide_spread')):
            tape = (*initial[:17], replace(initial[17], ask=initial[17].bid + spread), *initial[18:])
            with self.subTest(spread=spread):
                r = replay_paper_tape(INPUTS, tape, duration=90, delay_s=2)
                event = opportunity_at(r, 15)
                self.assertEqual((event.outcome, event.resolved_second), (expected, 17))

    def test_missing_due_quote_expires_and_never_catches_up_after_the_gap(self):
        r = paper_replay(ReplayInput(scenario='feed_gap', seed=10), delay_s=4)
        event = opportunity_at(r, 100)
        self.assertEqual((event.outcome, event.resolved_second), ('gap_before_fill', 104))
        self.assertEqual(r.gaps, ((104, 127),))
        self.assertEqual(len(r.marks), 337)
        self.assertFalse(any(104 <= m.second < 127 for m in r.marks))
        self.assertFalse(any(104 <= o.signal.second < 127 + LOOKBACK for o in r.opportunities))
        self.assertFalse(any(t.signal_second == 100 for t in r.trades))

    def test_gap_even_before_due_is_not_a_permission_to_use_later_quotes(self):
        r = replay_paper_tape(INPUTS, trend(skip=(16,)), duration=90, delay_s=2)
        self.assertEqual(opportunity_at(r, 15).outcome, 'gap_before_fill')
        self.assertNotIn(15, [t.signal_second for t in r.trades])
        self.assertNotIn(16, [m.second for m in r.marks])

    def test_a_stop_crossing_a_gap_uses_first_observed_price_and_is_flagged(self):
        r = replay_paper_tape(INPUTS, trend(skip=range(16, 46), shift=-400), duration=90)
        first = r.trades[0]
        self.assertEqual((first.entered_second, first.closed_second, first.exit_reason, first.crossed_gap),
                         (15, 46, 'stop', True))
        self.assertLess(first.net_cents, -first.entry_risk_cents)
        self.assertNotIn(45, [m.second for m in r.marks])

    def test_missing_end_does_not_backdate_a_close_or_carry_a_fresh_mark(self):
        r = replay_paper_tape(INPUTS, trend(duration=16), duration=40)
        self.assertEqual(r.gaps, ((16, 40),))
        self.assertEqual(r.open_signal_second, 15)
        self.assertIsNone(r.marked_ending_cents)
        self.assertFalse(r.trades)
        self.assertEqual(r.marks[-1].second, 15)
        self.assertEqual(len(align(r, control_tape(40))), 1)

    def test_empty_tape_has_no_prices_equity_marks_signals_or_fills(self):
        r = replay_paper_tape(INPUTS, (), duration=90, delay_s=2)
        self.assertEqual((r.marks, r.trades, r.opportunities, r.gaps), ((), (), (), ((0, 90),)))
        self.assertIsNone(r.marked_ending_cents)
        self.assertEqual(r.cash_cents, r.starting_cents)

    def test_prefix_marks_and_signals_do_not_peek_at_changed_future_quotes(self):
        a = replay_paper_tape(INPUTS, trend(), duration=90, delay_s=2)
        b = replay_paper_tape(INPUTS, trend(shift=-200, shift_at=35), duration=90, delay_s=2)
        self.assertEqual(a.marks[:35], b.marks[:35])
        self.assertEqual([o.signal for o in a.opportunities if o.signal.second < 35],
                         [o.signal for o in b.opportunities if o.signal.second < 35])
        self.assertNotEqual(a.trades, b.trades)

    def test_paper_own_daily_stops_do_not_change_account_marks(self):
        for move, expected in ((-4000, 'daily_drawdown'), (40_000, 'daily_target')):
            with self.subTest(why=expected):
                account = control_tape(90)
                r = replay_paper_tape(INPUTS, trend(shift=move), duration=90)
                self.assertEqual(r.day_veto, expected)
                self.assertEqual(len(r.trades), 1)
                self.assertTrue(any(o.outcome == expected for o in r.opportunities))
                self.assertEqual(account, control_tape(90))
                self.assertFalse(any(m.drawdown or m.target for m in account))

    def test_wide_spread_and_small_account_veto_without_upward_rounding(self):
        r = paper_replay(ReplayInput(scenario='wide_spread'), delay_s=2)
        self.assertEqual(Counter(o.outcome for o in r.opportunities), {'wide_spread': 32})
        self.assertFalse(r.trades)
        small = paper_replay(ReplayInput(instrument='XAUUSD', starting_equity_cents=1000), delay_s=2)
        self.assertFalse(small.trades)
        self.assertEqual(small.cash_cents, 1000)
        self.assertIn('margin_cap', {o.outcome for o in small.opportunities})

    def test_reject_duplicate_backdated_or_invalid_quotes_and_delays(self):
        q = trend()
        for tape in ((q[0], q[0]), (q[1], q[0]), (replace(q[0], second=True),),
                     (replace(q[0], ask=q[0].bid),), (replace(q[0], second=90),),
                     (replace(q[0], slippage=-1),)):
            with self.subTest(tape=tape), self.assertRaises(ValueError):
                replay_paper_tape(INPUTS, tape, duration=90)
        for delay in (True, -1, 6, 2.0):
            with self.subTest(delay=delay), self.assertRaises(ValueError):
                replay_paper_tape(INPUTS, q, duration=90, delay_s=delay)

    def test_reference_universe_and_scenarios_reconcile_without_overlapping_fills(self):
        for symbol in INSTRUMENTS:
            for scenario in SCENARIOS:
                with self.subTest(symbol=symbol, scenario=scenario):
                    inputs = ReplayInput(instrument=symbol, scenario=scenario)
                    paper = paper_replay(inputs, delay_s=3)
                    quotes = {q.second for q in make_tape(inputs)}
                    self.assertEqual(paper.symbol, symbol)
                    self.assertEqual(align(paper, control_tape(paper.duration))[0].at_signal.second,
                                     paper.opportunities[0].signal.second)
                    self.assertEqual(paper.cash_cents, inputs.starting_equity_cents + paper.closed_net_cents)
                    for t in paper.trades:
                        self.assertIn(t.entered_second, quotes)
                        self.assertIn(t.closed_second, quotes)
                        self.assertLess(t.entered_second, t.closed_second)
                    self.assertTrue(all(a.closed_second < b.entered_second for a, b in zip(paper.trades, paper.trades[1:])))


if __name__ == '__main__':
    unittest.main()
