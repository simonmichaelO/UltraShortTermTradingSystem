"""Execution, cost, identity and timing safety under invented facts only."""

from dataclasses import replace
import unittest

from EA.Tests.OfflineExecutionLab.cases import BUY_LIMIT, MARKET, SELL_LIMIT, SELL_STOP, START, cases, deal_for, terminal_for
from EA.Tests.OfflineExecutionLab.lifecycle import Lifecycle, PlanRefused, Quote, Risk


class PlanChecks(unittest.TestCase):
    def test_request_requires_whole_steps_and_exact_minimum(self):
        for size in (1, 2.0, True, 13):
            with self.subTest(size=size), self.assertRaisesRegex(PlanRefused, 'invalid_plan_or_book'):
                Lifecycle(replace(MARKET, steps=size), START)
        self.assertEqual(Lifecycle(replace(MARKET, steps=2), START).state().working_steps, 2)

    def test_market_has_only_one_eligible_second_and_cannot_ignore_bound(self):
        with self.assertRaisesRegex(PlanRefused, 'market_has_one_eligible_second'):
            Lifecycle(replace(MARKET, expires_s=4), START)
        with self.assertRaisesRegex(PlanRefused, 'market_bound_not_met_at_plan'):
            Lifecycle(replace(MARKET, bound=108_066), START)

    def test_limit_direction_and_separate_stop_trigger_must_be_valid(self):
        for plan in (replace(BUY_LIMIT, bound=START.ask), replace(SELL_LIMIT, bound=START.bid)):
            with self.subTest(plan=plan), self.assertRaisesRegex(PlanRefused, 'limit_not_passive_at_plan'):
                Lifecycle(plan, START)
        for plan in (replace(SELL_STOP, trigger=None), replace(SELL_STOP, trigger=START.bid),
                     replace(SELL_STOP, bound=SELL_STOP.trigger + 1)):
            with self.subTest(plan=plan), self.assertRaisesRegex(PlanRefused, 'invalid_stop_entry_trigger_or_bound'):
                Lifecycle(plan, START)
        with self.assertRaisesRegex(PlanRefused, 'trigger_not_used'):
            Lifecycle(replace(MARKET, trigger=108_075), START)

    def test_current_quote_geometry_and_wide_spread_fail_at_plan(self):
        with self.assertRaisesRegex(PlanRefused, 'initial_stop_invalid_at_plan'):
            Lifecycle(replace(MARKET, stop=START.bid - 2), START)
        with self.assertRaisesRegex(PlanRefused, 'wide_spread_at_plan'):
            Lifecycle(MARKET, replace(START, ask=START.bid + 9))
        with self.assertRaisesRegex(PlanRefused, 'invalid_plan_or_book'):
            Lifecycle(MARKET, replace(START, second=1))

    def test_caps_accept_equality_and_refuse_one_cent_over(self):
        exact = Risk(equity_cents=2240, other_loss_cents=672, other_margin_cents=1200)
        state = Lifecycle(MARKET, START, exact).state()
        self.assertEqual((state.working_loss_cents, state.projected_margin_cents), (224, 368))
        for risk, reason in ((replace(exact, equity_cents=2239), 'single_risk'),
                             (replace(exact, other_loss_cents=673), 'aggregate_risk'),
                             (replace(exact, other_margin_cents=1201), 'margin_cap')):
            with self.subTest(reason=reason), self.assertRaisesRegex(PlanRefused, reason):
                Lifecycle(MARKET, START, risk)


class PricingChecks(unittest.TestCase):
    def test_market_missing_exact_second_cannot_slide_to_returning_quote(self):
        book = Lifecycle(MARKET, START)
        self.assertEqual(book.observe_second(1, replace(START, second=1)), 'too_early')
        self.assertEqual(book.observe_second(2), 'no_quote')
        self.assertIsNone(book.quote)
        self.assertIsNone(book.offer)
        self.assertEqual(book.observe_second(3, replace(START, second=3)), 'window_ended_evidence_required')
        self.assertEqual(book.state().working_steps, 4)
        self.assertEqual(book.state().phase, 'expired_unconfirmed')

    def test_market_uses_executable_side_and_includes_adverse_slip(self):
        for plan, bid, ask, want in ((MARKET, 108_067, 108_074, 108_076),
                                      (replace(MARKET, side='sell', bound=108_052, stop=108_100),
                                       108_054, 108_060, 108_052)):
            with self.subTest(side=plan.side):
                book = Lifecycle(plan, START)
                self.assertEqual(book.observe_second(2, Quote(2, bid, ask, 2, 4)), 'price_eligible_not_filled')
                self.assertEqual(book.state().known_filled_steps, 0)
                self.assertIsNone(book.state().stop)
                self.assertEqual(book.offer.price, want)

    def test_late_or_malformed_quote_discards_old_offer(self):
        book = Lifecycle(BUY_LIMIT, START)
        quote = Quote(2, 108_049, 108_054, 1, 4)
        book.observe_second(2, quote)
        proof = deal_for(book)
        with self.assertRaisesRegex(ValueError, 'Invalid fixture quote'):
            book.observe_second(3, quote)
        self.assertIsNone(book.quote)
        self.assertIsNone(book.offer)
        self.assertEqual(book.observe_deal(proof), 'no_matching_offer')
        with self.assertRaisesRegex(ValueError, 'Invalid fixture second'):
            book.observe_second(2, quote)
        self.assertEqual(book.observe_second(4, replace(quote, second=4)), 'price_eligible_not_filled')
        last = deal_for(book)
        self.assertEqual(book.observe_second(5), 'no_quote')
        self.assertIsNone(book.offer)
        self.assertEqual(book.observe_deal(replace(last, at_s=5)), 'no_matching_offer')
        self.assertEqual(book.state().working_steps, 4)

    def test_both_limits_hold_through_modeled_slippage(self):
        for p, bad, good in (
            (BUY_LIMIT, Quote(2, 108_052, 108_057, 2, 4), Quote(3, 108_052, 108_057, 1, 4)),
            (SELL_LIMIT, Quote(2, 108_071, 108_077, 2, 4), Quote(3, 108_071, 108_077, 1, 4)),
        ):
            with self.subTest(side=p.side):
                book = Lifecycle(p, START)
                self.assertEqual(book.observe_second(2, bad), 'outside_price_bound')
                self.assertIsNone(book.offer)
                self.assertEqual(book.observe_second(3, good), 'price_eligible_not_filled')
                self.assertEqual(book.offer.price, p.bound)

    def test_buy_stop_triggers_on_ask_not_bid_and_keeps_first_observed_time(self):
        p = replace(SELL_STOP, side='buy', trigger=108_080, bound=108_089, stop=108_035)
        book = Lifecycle(p, START)
        self.assertEqual(book.observe_second(1, Quote(1, 108_072, 108_079, 1, 2)), 'waiting_for_trigger')
        self.assertEqual(book.observe_second(2, Quote(2, 108_073, 108_080, 1, 0)), 'no_modeled_liquidity')
        self.assertEqual(book.state().triggered_s, 2)
        self.assertEqual(book.observe_second(3, Quote(3, 108_068, 108_073, 1, 2)), 'price_eligible_not_filled')
        self.assertEqual(book.state().triggered_s, 2)
        self.assertEqual(book.offer.price, 108_074)

    def test_spread_and_protective_stop_are_rechecked_at_offer_time(self):
        book = Lifecycle(BUY_LIMIT, START)
        self.assertEqual(book.observe_second(2, Quote(2, 108_041, 108_052, 1, 4)), 'spread_veto')
        self.assertEqual(book.observe_second(3, Quote(3, 108_032, 108_038, 1, 4)), 'protective_stop_invalid_now')
        self.assertEqual(book.observe_second(4, Quote(4, 108_033, 108_039, 1, 4)), 'price_eligible_not_filled')
        self.assertEqual(book.plan.stop, 108_030)


class EvidenceChecks(unittest.TestCase):
    def market_offer(self, depth=4):
        book = Lifecycle(MARKET, START)
        book.observe_second(2, Quote(2, 108_063, 108_069, 1, depth))
        return book

    def test_receipt_does_not_book_fee_volume_or_protection(self):
        book = Lifecycle(MARKET, START)
        original = book.state()
        for _ in range(2):
            self.assertEqual(book.observe_receipt('entry_received'), 'entry_receipt_only')
            self.assertEqual(book.state(), original)
        self.assertEqual(book.observe_receipt('cancel_received'), 'receipt_not_matched')
        self.assertEqual(book.state(), original)

    def test_cancel_receipt_by_itself_changes_neither_reserved_risk_nor_known_position(self):
        book = Lifecycle(MARKET, START)
        original = book.state()
        self.assertEqual(book.observe_receipt('cancel_requested'), 'cancel_request_observed')
        self.assertEqual(book.observe_receipt('cancel_received'), 'cancel_receipt_only')
        after = book.state()
        self.assertEqual(after.phase, 'withdrawal_unconfirmed')
        self.assertEqual(replace(after, phase='working', closure_ack_seen=False), original)

    def test_foreign_and_non_integer_deals_cannot_book(self):
        book = self.market_offer()
        proof, original = deal_for(book), book.state()
        for bad in (replace(proof, ticket_id=1), replace(proof, order_id=777), replace(proof, symbol='BTCUSD'),
                    replace(proof, steps=True), replace(proof, price=float(proof.price)), replace(proof, at_s=2.0)):
            with self.subTest(bad=bad):
                self.assertEqual(book.observe_deal(bad), 'deal_not_matched')
                self.assertEqual(book.state(), original)

    def test_wrong_quantity_price_and_fee_leave_eligible_offer_unbooked(self):
        book = self.market_offer(depth=2)
        proof, original = deal_for(book), book.state()
        for bad in (replace(proof, steps=3), replace(proof, price=108_071), replace(proof, fee_cents=5)):
            with self.subTest(bad=bad):
                self.assertEqual(book.observe_deal(bad), 'deal_does_not_join_quote_or_fee')
                self.assertEqual(book.state(), original)
        self.assertEqual(book.observe_deal(proof), 'deal_booked')
        self.assertEqual(book.state().known_filled_steps, 2)

    def test_replayed_or_mutated_deal_and_second_offer_consumption_are_vetoed(self):
        book = self.market_offer(depth=2)
        proof = deal_for(book)
        self.assertEqual(book.observe_deal(proof), 'deal_booked')
        now = book.state()
        self.assertEqual(book.observe_deal(proof), 'deal_already_booked')
        self.assertEqual(book.observe_deal(replace(proof, price=proof.price - 1)), 'deal_id_conflict')
        self.assertEqual(book.observe_deal(replace(proof, deal_id=902)), 'no_matching_offer')
        self.assertEqual(book.state(), now)

    def test_full_deal_replaces_reserve_with_held_risk_and_charges_entry_fee_once(self):
        book = self.market_offer()
        before = book.state()
        book.observe_deal(deal_for(book))
        now = book.state()
        self.assertEqual((before.working_loss_cents, before.projected_margin_cents), (224, 368))
        self.assertEqual((now.working_loss_cents, now.held_loss_cents, now.projected_margin_cents), (0, 200, 368))
        self.assertEqual((now.fees_paid_cents, now.cash_after_entry_fees_cents, now.stop), (12, 9988, 108_030))
        self.assertEqual(now.known_filled_steps, 4)
        self.assertEqual(now.phase, 'resolved')

    def test_initial_stop_proof_cannot_be_widened_or_replaced_by_another_deal(self):
        book = self.market_offer(depth=2)
        proof = deal_for(book)
        for stop in (proof.verified_stop - 1, proof.verified_stop + 1, float(proof.verified_stop), 0):
            with self.subTest(stop=stop):
                self.assertEqual(book.observe_deal(replace(proof, verified_stop=stop)), 'initial_protection_unconfirmed')
                self.assertEqual(book.state().known_filled_steps, 0)
        hold = book.state()
        self.assertEqual(book.observe_deal(replace(proof, deal_id=999)), 'unverified_deal_conflict')
        self.assertEqual(book.state(), hold)
        self.assertEqual((hold.known_filled_steps, hold.working_loss_cents, hold.fees_paid_cents), (0, 224, 0))
        self.assertEqual(book.observe_deal(proof), 'deal_booked')  # Same local offer and joined initial protection.
        self.assertEqual((book.state().known_filled_steps, book.state().proof_needed), (2, False))

    def test_unverified_priced_leg_blocks_release_even_with_balanced_expiry_claim(self):
        book = self.market_offer(depth=1)
        self.assertEqual(book.observe_deal(replace(deal_for(book), verified_stop=None)), 'initial_protection_unconfirmed')
        self.assertEqual(book.observe_second(3), 'unconfirmed_protection_hold')
        self.assertEqual(book.observe_terminal(terminal_for(book, 'expired')), 'unconfirmed_protection_hold')
        self.assertEqual((book.state().working_steps, book.state().stop, book.state().proof_needed), (4, None, True))

    def test_expiry_needs_fresh_complete_and_matching_identity(self):
        book = Lifecycle(MARKET, START)
        book.observe_second(2)
        self.assertEqual(book.observe_terminal(terminal_for(book, 'expired')), 'terminal_reason_not_supported')
        book.observe_second(3)
        end = terminal_for(book, 'expired')
        for changed, code in ((replace(end, order_id=101), 'terminal_not_matched'),
                              (replace(end, at_s=2), 'terminal_not_current_and_complete'),
                              (replace(end, complete=False), 'terminal_not_current_and_complete'),
                              (replace(end, withdrawn_steps=3), 'terminal_does_not_join_book')):
            self.assertEqual(book.observe_terminal(changed), code)
            self.assertEqual(book.state().working_steps, 4)
        self.assertEqual(book.observe_terminal(end), 'terminal_verified')
        book.observe_second(4)
        self.assertEqual(book.observe_terminal(end), 'terminal_replayed')
        self.assertEqual(book.observe_terminal(replace(end, complete=1)), 'terminal_not_current_and_complete')
        self.assertEqual(book.observe_terminal(replace(end, filled_steps=False)), 'terminal_does_not_join_book')
        self.assertEqual((book.state().held_loss_cents, book.state().projected_margin_cents), (0, 0))

    def test_partial_fill_and_reserve_survive_exclusive_expiry(self):
        book = Lifecycle(BUY_LIMIT, START)
        quote = Quote(7, 108_050, 108_055, 1, 1)
        self.assertEqual(book.observe_second(7, quote), 'price_eligible_not_filled')
        last = deal_for(book)
        self.assertEqual(book.observe_deal(last), 'deal_booked')
        self.assertEqual(book.observe_second(8, replace(quote, second=8)), 'window_ended_evidence_required')
        before = book.state()
        self.assertEqual((before.known_filled_steps, before.working_steps, before.withdrawn_steps), (1, 3, 0))
        self.assertEqual((before.held_loss_cents, before.working_loss_cents, before.projected_margin_cents), (36, 114, 368))
        self.assertEqual(book.observe_deal(replace(last, deal_id=902)), 'no_matching_offer')
        end = terminal_for(book, 'expired')
        self.assertEqual(book.observe_terminal(replace(end, deal_ids=(), filled_steps=0, withdrawn_steps=4)),
                         'terminal_does_not_join_book')
        self.assertEqual(book.state(), before)
        self.assertEqual(book.observe_terminal(end), 'terminal_verified')
        after = book.state()
        self.assertEqual((after.known_filled_steps, after.working_steps, after.withdrawn_steps), (1, 0, 3))
        self.assertEqual((after.held_loss_cents, after.working_loss_cents, after.projected_margin_cents), (36, 0, 92))
        self.assertEqual(book.observe_deal(last), 'deal_already_booked')
        self.assertEqual(after.fees_paid_cents, 3)
        self.assertEqual(book.state(), after)

    def test_withdrawal_requires_a_cancel_event_and_cannot_erase_a_deal(self):
        book = self.market_offer(depth=1)
        self.assertEqual(book.observe_terminal(terminal_for(book, 'withdrawn')), 'terminal_reason_not_supported')
        book.observe_receipt('cancel_requested')
        book.observe_receipt('cancel_received')
        book.observe_deal(deal_for(book))
        end = terminal_for(book, 'withdrawn')
        before = book.state()
        for bad in (replace(end, deal_ids=()), replace(end, deal_ids=(902,)), replace(end, filled_steps=2),
                    replace(end, deal_ids=(), filled_steps=0, withdrawn_steps=4)):
            with self.subTest(terminal=bad):
                self.assertEqual(book.observe_terminal(bad), 'terminal_does_not_join_book')
                self.assertEqual(book.state(), before)
        self.assertEqual(book.observe_terminal(end), 'terminal_verified')
        s = book.state()
        self.assertEqual((s.known_filled_steps, s.working_steps, s.withdrawn_steps), (1, 0, 3))
        self.assertEqual((s.held_loss_cents, s.projected_margin_cents, s.fees_paid_cents), (50, 92, 3))

    def test_verified_cancellation_consumes_current_offer_and_late_receipts_do_not_reopen(self):
        book = Lifecycle(BUY_LIMIT, START)
        quote = Quote(2, 108_050, 108_055, 1, 4)
        book.observe_second(2, quote)
        book.observe_receipt('cancel_requested')
        terminal = terminal_for(book, 'withdrawn')
        self.assertEqual(book.observe_terminal(terminal), 'terminal_verified')
        self.assertIsNone(book.offer)
        resolved = book.state()
        self.assertEqual((resolved.working_steps, resolved.withdrawn_steps), (0, 4))
        self.assertEqual(book.observe_receipt('cancel_received'), 'late_receipt_no_change')
        self.assertEqual(book.observe_second(3, replace(quote, second=3)), 'intent_resolved')
        self.assertEqual(book.observe_terminal(replace(terminal, reason='expired')), 'terminal_conflict')
        self.assertEqual(book.state(), resolved)

    def test_two_deal_splits_keep_book_and_conserve_both_sides(self):
        # Fixed per-step risk oracles for 108055/108056 buys and 108073/108070 sells.
        vectors = 0
        for plan, q1, q2, unit_reserve, unit1, unit2 in (
            (BUY_LIMIT, Quote(2, 108_049, 108_054, 1, 0), Quote(3, 108_050, 108_055, 1, 12), 38, 35, 36),
            (SELL_LIMIT, Quote(2, 108_074, 108_080, 1, 0), Quote(3, 108_072, 108_077, 2, 12), 50, 47, 50),
        ):
            for size in range(2, 13):
                for first in range(1, size):
                    for second in range(1, size - first + 1):
                        with self.subTest(side=plan.side, size=size, first=first, second=second):
                            vectors += 1
                            book = Lifecycle(replace(plan, steps=size), START)
                            original = book.state()
                            self.assertEqual(original.working_loss_cents, size * unit_reserve)
                            self.assertEqual(book.observe_second(2, replace(q1, depth_steps=first)), 'price_eligible_not_filled')
                            self.assertEqual(book.offer.max_steps, first)
                            self.assertEqual(book.state(), original)
                            self.assertEqual(book.observe_deal(deal_for(book, 901, first)), 'deal_booked')
                            after_first = book.state()
                            self.assertEqual(after_first.held_loss_cents, first * unit1)
                            self.assertEqual(after_first.working_loss_cents, (size - first) * unit_reserve)
                            self.assertEqual(book.observe_second(3, q2), 'price_eligible_not_filled')
                            self.assertEqual(book.offer.max_steps, size - first)
                            self.assertEqual(book.state(), after_first)
                            self.assertEqual(book.observe_deal(deal_for(book, 902, second)), 'deal_booked')
                            filled = first + second
                            rest = size - filled
                            s = book.state()
                            self.assertEqual((s.known_filled_steps, s.working_steps, s.withdrawn_steps), (filled, rest, 0))
                            self.assertEqual(s.held_loss_cents, first * unit1 + second * unit2)
                            self.assertEqual(s.working_loss_cents, rest * unit_reserve)
                            self.assertEqual((s.projected_margin_cents, s.fees_paid_cents, s.cash_after_entry_fees_cents),
                                             (size * 92, filled * 3, 10_000 - filled * 3))
                            if rest:
                                book.observe_second(plan.expires_s)
                                self.assertEqual(book.state().working_loss_cents, rest * unit_reserve)
                                self.assertEqual(book.observe_terminal(terminal_for(book, 'expired')), 'terminal_verified')
                                s = book.state()
                                self.assertEqual((s.known_filled_steps, s.working_steps, s.withdrawn_steps), (filled, 0, rest))
                                self.assertEqual((s.held_loss_cents, s.projected_margin_cents, s.fees_paid_cents),
                                                 (first * unit1 + second * unit2, filled * 92, filled * 3))
        self.assertEqual(vectors, 572)

    def test_cash_is_independent_of_budget_equity_and_margin(self):
        book = Lifecycle(MARKET, START, Risk(equity_cents=5000, starting_cash_cents=2500))
        book.observe_second(2, Quote(2, 108_063, 108_069, 1, 1))
        book.observe_deal(deal_for(book))
        self.assertEqual(book.state().cash_after_entry_fees_cents, 2497)
        self.assertEqual(book.risk.equity_cents, 5000)

    def test_controlled_cases_conserve_volume_costs_and_reservation_at_every_event(self):
        scenarios = cases()
        self.assertEqual(len(scenarios), 6)
        for case in scenarios:
            for event in case['events']:
                with self.subTest(case=case['key'], event=event['title']):
                    s = event['state']
                    self.assertEqual(s['requested_steps'], s['known_filled_steps'] + s['working_steps'] + s['withdrawn_steps'])
                    self.assertEqual(s['fees_paid_cents'], 3 * s['known_filled_steps'])
                    self.assertEqual(s['cash_after_entry_fees_cents'], 10_000 - s['fees_paid_cents'])
                    self.assertEqual(s['projected_margin_cents'], 92 * (s['known_filled_steps'] + s['working_steps']))
                    self.assertIn(s['stop'], (None, case['plan']['stop']))
        endings = {c['key']: c['events'][-1]['state'] for c in scenarios}
        self.assertEqual(endings['gap']['known_filled_steps'], 0)
        self.assertEqual(endings['stop']['triggered_s'], 2)
        self.assertEqual(endings['cancel']['known_filled_steps'], 1)
        self.assertTrue(endings['protection']['proof_needed'])


if __name__ == '__main__':
    unittest.main()
