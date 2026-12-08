"""Causal, paper-only exit tests. No native or broker integration."""

import unittest

from app.replay.market import INSTRUMENTS, SCENARIOS, make_tape
from app.replay.model import ReplayInput

from EA.Tests.OfflineExitDelay.exit_cases import BOUNCE, BY_KEY, HORIZON, INPUTS, WORSENING, fixed_tape
from EA.Tests.OfflineShadowReplay.shadow_audit import align
from EA.Tests.OfflineShadowReplay.shadow_control import control_tape
from EA.Tests.OfflineShadowReplay.shadow_runner import paper_replay, replay_paper_tape


class ExitDelayTests(unittest.TestCase):
    def test_same_tape_exit_delays_change_realized_paper_loss_not_entry_risk(self):
        immediate, delayed = (BY_KEY[key].run() for key in ('immediate', 'worse'))
        a, b = immediate.trades[0], delayed.trades[0]
        self.assertEqual(BY_KEY['immediate'].tape, BY_KEY['worse'].tape)
        self.assertEqual((a.signal_second, a.entered_second, a.entry_price, a.steps, a.initial_stop),
                         (b.signal_second, b.entered_second, b.entry_price, b.steps, b.initial_stop))
        self.assertEqual((a.closed_second, b.closed_second), (16, 18))
        self.assertEqual((a.entry_risk_cents, b.entry_risk_cents), (3960, 3960))
        self.assertEqual((a.net_cents, b.net_cents, b.trigger_mark_net_cents), (-4080, -6780, -4080))
        self.assertEqual((immediate.cash_cents, delayed.cash_cents), (95920, 93220))

    def test_bounce_does_not_untrigger_stop_or_shift_eligibility(self):
        r = BY_KEY['bounce'].run()
        trade, = r.trades
        self.assertGreater(trade.exit_price, trade.initial_stop)
        self.assertEqual((trade.exit_reason, trade.exit_observation.first_stop_second,
                          trade.exit_observation.eligible_second, trade.closed_second), ('stop', 16, 18, 18))
        self.assertEqual((trade.exit_delay_half_cents, trade.net_cents), (-4680, -1740))

    def test_missing_due_quote_retains_open_estimate_until_first_observation(self):
        r = BY_KEY['missing_due'].run()
        t, = r.trades
        self.assertEqual((t.exit_observation.trigger_quote.second, t.exit_observation.eligible_second, t.closed_second),
                         (16, 18, 22))
        self.assertEqual(t.exit_observation.missing_seconds, 5)
        self.assertEqual(r.gaps, ((17, 22),))
        self.assertTrue(t.crossed_gap)
        self.assertEqual((t.exit_price, t.net_cents), (107_899, -10_380))
        self.assertFalse(any(17 <= m.second < 22 for m in r.marks))
        marks = {m.second: m for m in r.marks}
        self.assertEqual((marks[16].open_signal_second, marks[16].exit_trigger_second), (15, 16))
        self.assertIsNone(marks[22].open_signal_second)

    def test_gap_before_eligibility_does_not_invent_a_later_price_when_due_quote_exists(self):
        tape = fixed_tape(overrides=WORSENING, missing=(17,))
        r = replay_paper_tape(INPUTS, tape, duration=HORIZON, exit_delay_s=2)
        t, = r.trades
        self.assertEqual((t.exit_observation.eligible_second, t.closed_second, t.exit_observation.missing_seconds),
                         (18, 18, 1))

    def test_stop_first_seen_after_gap_is_not_backdated(self):
        r = BY_KEY['late_detection'].run()
        t, = r.trades
        self.assertEqual((t.exit_observation.first_stop_second, t.exit_observation.trigger_quote.second,
                          t.exit_observation.eligible_second, t.closed_second), (21, 21, 23, 23))
        self.assertEqual(t.exit_observation.missing_seconds, 0)
        self.assertEqual(r.gaps, ((16, 21),))
        self.assertTrue(t.crossed_gap)
        self.assertEqual(t.net_cents, -9780)

    def test_no_return_means_open_exposure_not_realized_credit_or_exit_fee(self):
        r = BY_KEY['unresolved'].run()
        self.assertEqual(r.trades, ())
        self.assertEqual(r.closed_net_cents, 0)
        self.assertIsNone(r.marked_ending_cents)
        self.assertEqual((r.open_signal_second, r.cash_cents, r.marks[-1].second), (15, 99_820, 16))
        exposure = r.open_exposure
        self.assertEqual((exposure.steps, exposure.initial_stop, exposure.entry_risk_cents, exposure.projected_margin_cents),
                         (60, 108_010, 3960, 5520))
        self.assertEqual((exposure.exit_observation.eligible_second, exposure.exit_observation.missing_seconds), (18, 9))
        rows = align(r, control_tape(HORIZON))
        self.assertEqual((len(rows), rows[0].opportunity.outcome, rows[0].trade), (1, 'paper_fill', None))

    def test_observed_final_quote_before_eligibility_is_a_mark_not_a_fill(self):
        r = replay_paper_tape(INPUTS, fixed_tape(duration=18, overrides=WORSENING), duration=18, exit_delay_s=2)
        self.assertEqual(r.trades, ())
        self.assertEqual(r.open_exposure.exit_observation.eligible_second, 18)
        self.assertEqual(r.marks[-1].second, 17)
        self.assertEqual((r.marked_ending_cents, r.cash_cents, r.closed_net_cents), (95080, 99820, 0))

    def test_tape_end_trigger_does_not_bypass_the_delay_to_force_flatness(self):
        tape = fixed_tape()
        now = replay_paper_tape(INPUTS, tape, duration=HORIZON)
        delayed = replay_paper_tape(INPUTS, tape, duration=HORIZON, exit_delay_s=2)
        self.assertEqual((now.trades[0].exit_reason, now.trades[0].closed_second), ('end_of_tape', 25))
        self.assertEqual(delayed.trades, ())
        e = delayed.open_exposure.exit_observation
        self.assertEqual((e.reason, e.trigger_quote.second, e.eligible_second), ('end_of_tape', 25, 27))

    def test_unseen_stop_in_trailing_gap_is_not_inferred(self):
        r = replay_paper_tape(INPUTS, fixed_tape(missing=range(16, 26)), duration=26, exit_delay_s=2)
        self.assertTrue(r.open_exposure.crossed_gap)
        self.assertIsNone(r.open_exposure.exit_observation)
        self.assertIsNone(r.marked_ending_cents)
        self.assertFalse(r.trades)

    def test_stop_is_inclusive_using_bid_for_long_and_ask_for_short(self):
        for short, trigger, due, side, stop, exit_price in (
                (False, (108_010, 108_015, 1), (107_960, 107_965, 1), 'buy', 108_010, 107_959),
                (True, (107_990, 107_995, 1), (108_025, 108_030, 1), 'sell', 107_995, 108_031)):
            with self.subTest(side=side):
                tape = fixed_tape(short=short, overrides={16: trigger, 18: due})
                r = replay_paper_tape(INPUTS, tape, duration=HORIZON, exit_delay_s=2)
                t, = r.trades
                self.assertEqual((t.side, t.initial_stop, t.exit_reason), (side, stop, 'stop'))
                self.assertEqual((t.exit_observation.first_stop_second, t.closed_second, t.exit_price), (16, 18, exit_price))

    def test_objective_then_stop_records_both_observations_but_only_one_close(self):
        tape = fixed_tape(overrides={16: (108_170, 108_175, 1), 17: WORSENING[16], 18: WORSENING[18]})
        r = replay_paper_tape(INPUTS, tape, duration=HORIZON, exit_delay_s=2)
        t, = r.trades
        self.assertEqual((t.exit_reason, t.exit_observation.trigger_quote.second, t.exit_observation.first_stop_second,
                          t.closed_second), ('objective', 16, 17, 18))
        self.assertGreater(t.trigger_mark_net_cents, 0)
        self.assertLess(t.net_cents, 0)

    def test_time_limit_also_uses_observation_then_eligible_quote(self):
        r = replay_paper_tape(INPUTS, fixed_tape(duration=50), duration=50, exit_delay_s=2)
        t, = r.trades
        self.assertEqual((t.exit_reason, t.exit_observation.trigger_quote.second,
                          t.exit_observation.eligible_second, t.closed_second), ('time_limit', 42, 44, 44))
        self.assertIsNone(t.exit_observation.first_stop_second)

    def test_wide_exit_quote_prices_the_open_position_without_an_entry_spread_veto(self):
        tape = fixed_tape(overrides={**WORSENING, 18: (107_960, 108_000, 2)})
        r = replay_paper_tape(INPUTS, tape, duration=HORIZON, exit_delay_s=2)
        t, = r.trades
        self.assertEqual((t.closed_second, t.exit_price, t.net_cents), (18, 107_958, -6840))
        # The trigger-to-final net difference includes changed spread and slippage;
        # it is not just the elapsed midpoint-cost component.
        self.assertEqual(t.trigger_mark_net_cents - t.net_cents, 2760)
        self.assertEqual(t.exit_delay_half_cents, 3300)
        self.assertEqual(t.raw_half_cents - t.delay_half_cents - t.exit_delay_half_cents - t.spread_half_cents
                         - t.slippage_half_cents - 2 * t.fees_cents, 2 * t.net_cents)

    def test_paper_drawdown_latches_while_waiting_and_does_not_change_account_trace(self):
        tape = fixed_tape(duration=45, overrides={**BOUNCE, 17: (106_000, 106_005, 1)})
        control = control_tape(45)
        r = replay_paper_tape(INPUTS, tape, duration=45, exit_delay_s=2)
        self.assertEqual(r.day_veto, 'daily_drawdown')
        t, = r.trades
        self.assertEqual((t.closed_second, t.net_cents), (18, -1740))
        before_due = next(m for m in r.marks if m.second == 17)
        self.assertEqual(before_due.exit_trigger_second, 16)
        self.assertLess(before_due.equity_cents, 60_000)
        self.assertEqual(control, control_tape(45))
        self.assertFalse(any(m.drawdown for m in control))

    def test_position_slot_stays_occupied_until_after_the_pricing_tick(self):
        tape = fixed_tape(duration=36, overrides={**BOUNCE, 19: (108_080, 108_085, 1), 20: (108_150, 108_155, 1)})
        r = replay_paper_tape(INPUTS, tape, duration=36, exit_delay_s=4)
        self.assertEqual(r.trades[0].closed_second, 20)
        self.assertEqual(next(o.outcome for o in r.opportunities if o.signal.second == 20), 'paper_busy')

    def test_marks_before_eligibility_do_not_look_ahead_to_exit_price(self):
        a = BY_KEY['worse'].run()
        b = replay_paper_tape(INPUTS, fixed_tape(overrides={**WORSENING, 18: BOUNCE[18]}), duration=26, exit_delay_s=2)
        self.assertEqual(a.marks[:18], b.marks[:18])
        self.assertEqual(a.trades[0].exit_observation, b.trades[0].exit_observation)
        self.assertNotEqual(a.trades[0].net_cents, b.trades[0].net_cents)

    def test_seeded_entry_and_exit_delay_and_costs_reconcile_across_reference_labels(self):
        for symbol in INSTRUMENTS:
            for scenario in SCENARIOS:
                with self.subTest(symbol=symbol, scenario=scenario):
                    inputs = ReplayInput(instrument=symbol, scenario=scenario)
                    tape = {q.second: q for q in make_tape(inputs)}
                    r = paper_replay(inputs, delay_s=2, exit_delay_s=5)
                    align(r, control_tape(r.duration))
                    for t in r.trades:
                        e = t.exit_observation
                        self.assertEqual(e.trigger_quote, tape[e.trigger_quote.second])
                        self.assertEqual(e.eligible_second, e.trigger_quote.second + 5)
                        self.assertEqual(t.closed_second, min(s for s in tape if s >= e.eligible_second))
                        self.assertEqual(e.missing_seconds,
                                         sum(s not in tape for s in range(e.trigger_quote.second + 1, t.closed_second)))
                        self.assertEqual(t.raw_half_cents - t.delay_half_cents - t.exit_delay_half_cents
                                         - t.spread_half_cents - t.slippage_half_cents - 2 * t.fees_cents, 2 * t.net_cents)
                    self.assertTrue(all(a.closed_second < b.entered_second for a, b in zip(r.trades, r.trades[1:])))
                    if r.open_exposure is not None:
                        e = r.open_exposure.exit_observation
                        if e is not None:
                            self.assertFalse(any(s >= e.eligible_second for s in tape))

    def test_exit_delay_input_is_bounded_and_rejects_booleans_floats_and_missing(self):
        for delay in (True, -1, 6, 2.0, None):
            with self.subTest(delay=delay), self.assertRaises(ValueError):
                replay_paper_tape(INPUTS, fixed_tape(), duration=HORIZON, exit_delay_s=delay)


if __name__ == '__main__':
    unittest.main()
