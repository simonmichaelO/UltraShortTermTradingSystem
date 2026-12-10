"""Two-residual proof separation, account-wide IDs, consolidation and no-netting checks."""

from dataclasses import asdict, dataclass, replace
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

from EA.Tests.OfflineEntryHistory.model import Cue
from EA.Tests.OfflineExecutionLab.lifecycle import MIN_STOP
from EA.Tests.OfflineMultiTrail.book import FAULT_GATE, MultiTrailBook, REOPENED, LegState
from EA.Tests.OfflineMultiTrail.journal import (MultiTrailJournal, Source, _anchor, consolidated,
                                                load, proof_rows)
from EA.Tests.OfflineMultiTrail.pair import Leg, _verify, read_pair
from EA.Tests.OfflinePairedOrders.book import Mark
from EA.Tests.OfflinePositionContinuity.cases import BUY, SCOPE, SELL, whole_read
from EA.Tests.OfflineRecoveryLab.recovery_ledger import Head, InvalidCheckpoint, canonical_json
from EA.Tests.OfflineStopRecovery.book import Basis, Event, Market, Proposal, Receipt, StopBook, StopRead, read_origin
from EA.Tests.OfflineStopRecovery.journal import load as load_stop
from EA.Tests.OfflineTrailingStop.cases import source as stop_source
from EA.Tests.OfflineTrailingStop.policy import HOLD, MAX_HISTORY, MAX_SIGNALS, PROPOSE, TrailPolicy, decide

# Leg 0 is the D-034 sell residual; leg 1 is the separate protected buy ticket.
A_ENTRY, A_STOP, A_BE, A_ORIGINAL = 108_074, 108_074, 108_064, 108_110
B_ENTRY, B_STOP, B_BE = 108_056, 108_030, 108_066
A_LOSS, B_LOSS, CARRY = 20, 72, (1_700, 1_182)
ANCHOR_TOTAL = 2_974
MARGIN = 5_092
FIRST_A, FIRST_B = 972, 973
WHOLE_REV, MARK_REV = 4, 3          # Next free revisions after the inherited anchor.


@dataclass(frozen=True)
class _Deal:
    """Stand-in exposing only the attested entry-deal fields `_verify` reads."""
    deal_id: int
    price: int
    fee_cents: int
    verified_stop: int
    symbol: str = 'EURUSD'
    ticket_id: int = 824


def leg(view, index):
    return view['legs'][index]


def losses(view):
    return tuple(row['loss_cents'] for row in view['risk'])


def max_signals_from_parent():
    import EA.Tests.OfflineTrailingStop.book as parent_book
    return parent_book.MAX_SIGNALS


def basis_improves(basis, d):
    return d.target is not None and basis.improves(d.target, d.confirmed)


def decision(view, index):
    d = leg(view, index)['last_decision']
    return None if d is None else (d['kind'], d['reason'], d['target'], d['trail'], d['gain'])


def quote(at, *, bid, ask):
    return Market(SCOPE, SELL.key.symbol, at, bid, ask)


def sell_stop(revision, at, price, applied_id):
    return StopRead(SELL.key, revision, at, True, 20_000, price, applied_id)


def buy_stop(revision, at, price, applied_id):
    return StopRead(BUY.key, revision, at, True, 20_000, price, applied_id)


class Checks(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix='tickframe-multi-trail-tests-')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source, self.stop_journal = stop_source(self.root)
        self.path = self.root / 'pair.json'
        self.j = MultiTrailJournal.create(self.path, self.source)

    def take(self, at, data, want):
        self.assertEqual(self.j.observe(Event(at, data)), want)
        return self.j.review()

    def propose_both(self, at=18, bid=108_056, ask=108_060):
        """One quote that improves both legs: 108064 on the sell, 108052 on the buy."""
        return self.take(at, quote(at, bid=bid, ask=ask), 'trail_proposed')

    def parent_bytes(self):
        return (self.source.stop.path.read_bytes(), self.source.stop_path.read_bytes())

    # --- anchor and derivation ----------------------------------------------------------------
    def test_anchor_proves_both_residuals_from_attested_facts(self):
        v = self.j.review()
        self.assertTrue(v['sealed'])
        self.assertEqual((v['status'], v['gates'], v['all_gates']), ('fits_offline_review', [], []))
        a, b = v['legs']
        self.assertEqual((a['ticket_id'], a['side'], a['entry_points'], a['confirmed'], a['confirmed_id'],
                          a['break_even'], a['original_stop'], a['managed_loss_cents']),
                         (823, 'sell', A_ENTRY, A_STOP, 971, A_BE, A_ORIGINAL, A_LOSS))
        self.assertEqual((b['ticket_id'], b['side'], b['entry_points'], b['confirmed'], b['confirmed_id'],
                          b['break_even'], b['original_stop'], b['managed_loss_cents']),
                         (824, 'buy', B_ENTRY, B_STOP, 0, B_BE, B_STOP, B_LOSS))
        self.assertTrue(a['stop_fresh'] and b['stop_fresh'] and v['account_fresh'] and v['equity_fresh'])
        self.assertEqual(losses(v), (A_LOSS, B_LOSS, *CARRY))
        self.assertEqual((v['projection']['loss'], v['projection']['margin']), (ANCHOR_TOTAL, MARGIN))
        self.assertEqual((v['equity_cents'], v['cash_cents'], v['realized_cents']), (10_000, 7_980, -8))
        self.assertEqual(v['request_rev'], 971)          # The inherited anchor's applied ID.
        self.assertEqual((v['trailed_loss_cents'], v['modeled_lock_cents'], v['netted_lock_credits_cents']),
                         (A_LOSS + B_LOSS, 0, 0))

    def test_the_second_basis_is_derived_and_tied_to_the_attested_entry_deal(self):
        origin = read_origin(self.source.stop.path, self.source.stop.seed, self.source.stop.head)
        pair = read_pair(self.source.stop.path, self.source.stop.seed, self.source.stop.head)
        second = pair.legs[1]
        self.assertEqual((second.side, second.basis.entry_points, second.basis.entry_fee_cents),
                         ('buy', B_ENTRY, 6))
        self.assertEqual(pair.legs[0].basis, origin.basis)  # Leg 0 re-derives the proved basis exactly.
        self.assertEqual(pair.legs[0].basis, Basis('sell', A_ENTRY, 20_000, 6))
        ticket, row = origin.tickets[1], origin.risk[1]
        attested = _Deal(942, B_ENTRY, 6, B_STOP)
        for label, bad in (
            ('entry price', replace(second, basis=replace(second.basis, entry_points=B_ENTRY + 1))),
            ('original stop', replace(second, original_stop=B_STOP + 1)),
            ('side', replace(second, side='sell')),
            ('size', replace(second, basis=replace(second.basis, open_e6=10_000))),
            ('symbol', replace(second, symbol='GBPUSD')),
            ('identity', replace(second, key=replace(second.key, ticket_id=823))),
            ('entry fee', replace(second, basis=replace(second.basis, entry_fee_cents=0))),
            ('break even', replace(second, basis=replace(second.basis, entry_fee_cents=12))),
            # Same modeled loss at the original stop, different entry and fee: only the tie to the
            # attested deal can tell them apart.
            ('loss-equivalent wrong basis', replace(second, basis=Basis('buy', 108_020, 20_000, 78))),
        ):
            with self.subTest(leg_tied=label):
                with self.assertRaises(InvalidCheckpoint):
                    _verify(bad, ticket, row, attested, True)
        for label, bad in (
            ('deal id', replace(attested, deal_id=943)),
            ('deal price', replace(attested, price=B_ENTRY + 1)),
            ('deal fee', replace(attested, fee_cents=5)),
            ('deal stop', replace(attested, verified_stop=B_STOP + 1)),
            ('deal ticket', replace(attested, ticket_id=823)),
            ('deal symbol', replace(attested, symbol='GBPUSD')),
        ):
            with self.subTest(deal_tied=label):
                with self.assertRaises(InvalidCheckpoint):
                    _verify(second, ticket, row, bad, True)
        _verify(second, ticket, row, attested, True)                   # The real one passes.
        # Leg 0 keeps read_origin's basis, whose fee is the unallocated remainder of a 12c entry fee
        # after the partial close. It is tied to the same deal by price, size and a bounded fee.
        first, first_row = pair.legs[0], origin.risk[0]
        first_deal = _Deal(941, A_ENTRY, 12, A_ORIGINAL, ticket_id=823)
        _verify(first, origin.tickets[0], first_row, first_deal, False)
        for label, bad in (
            ('fee above the deal', replace(first, basis=replace(first.basis, entry_fee_cents=13))),
            ('fee not positive', replace(first, basis=replace(first.basis, entry_fee_cents=0))),
            ('price off the deal', replace(first, basis=replace(first.basis, entry_points=A_ENTRY + 1))),
        ):
            with self.subTest(first_leg_tied=label):
                with self.assertRaises(InvalidCheckpoint):
                    _verify(bad, origin.tickets[0], first_row, first_deal, False)
        self.assertEqual(first.basis.entry_fee_cents, 6)
        self.assertEqual(first_deal.price, first.basis.entry_points)

    def test_leg_zero_reproduces_the_d034_reducer_exactly(self):
        origin = read_origin(self.source.stop.path, self.source.stop.seed, self.source.stop.head)
        events, _ = load_stop(self.source.stop_path, origin, self.source.stop_head)
        pair = read_pair(self.source.stop.path, self.source.stop.seed, self.source.stop.head)
        reference, ours = StopBook(origin), MultiTrailBook(pair)
        stricter = []
        for event in events:
            want, got = reference.observe(event), ours.observe(event)
            if want != got:
                # The only permitted difference: the consolidated join also needs the second leg.
                self.assertEqual((type(event.data).__name__, want, got),
                                 ('WholeRead', 'account_read_joined', 'account_read_waits_for_stop'))
                stricter.append(event.at_s)
            ra, rb = reference.review(), ours.review()
            la = leg(rb, 0)
            self.assertEqual((ra['last_confirmed'], ra['confirmed_id'], ra['last_reported'], ra['pending']),
                             (la['confirmed'], la['confirmed_id'], la['last_reported'], la['pending']))
            self.assertEqual(ra['stop_fresh'], la['stop_fresh'])
            self.assertEqual([r['loss_cents'] for r in ra['risk']], [r['loss_cents'] for r in rb['risk']])
            self.assertEqual(ra['projection']['loss'], rb['projection']['loss'])
        self.assertEqual(len(stricter), 2)               # Both inherited account reads.
        self.assertEqual(leg(ours.review(), 0)['confirmed'], A_STOP)

    # --- one tape, two legs -------------------------------------------------------------------
    def test_one_quote_derives_one_suggestion_per_leg_on_its_own_side(self):
        v = self.propose_both()
        a, b = leg(v, 0), leg(v, 1)
        self.assertEqual(decision(v, 0), (PROPOSE, 'trail_target_suggested', A_BE, 4, 10))
        self.assertEqual(decision(v, 1), (PROPOSE, 'trail_target_suggested', 108_052, 4, 22))
        self.assertEqual((a['executable'], b['executable']), (108_060, 108_056))  # ask vs bid.
        self.assertEqual((a['pending']['request_id'], b['pending']['request_id']), (FIRST_A, FIRST_B))
        self.assertEqual(v['request_rev'], FIRST_B)      # One account-wide namespace, consumed in order.
        self.assertEqual((a['confirmed'], b['confirmed']), (A_STOP, B_STOP))       # Nothing moved.
        self.assertEqual(losses(v), (A_LOSS, B_LOSS, *CARRY))
        self.assertIn('trailing_proposal_unverified', a['gates'])
        self.assertIn('trailing_proposal_unverified', b['gates'])

    def test_request_ids_are_never_reused_or_shared_between_legs(self):
        self.propose_both()
        seen = set()
        for index in (0, 1):
            pending = leg(self.j.review(), index)['pending']
            self.assertNotIn(pending['request_id'], seen)
            seen.add(pending['request_id'])
        # A receipt carrying the other leg's ID matches nothing on either leg.
        self.assertEqual(self.j.observe(Event(18, Receipt(BUY.key, FIRST_A, A_BE))), 'receipt_not_matched')
        self.assertEqual(self.j.observe(Event(18, Receipt(SELL.key, FIRST_B, 108_052))), 'receipt_not_matched')
        self.assertEqual(self.j.review()['request_rev'], FIRST_B)

    def test_proposals_never_stack_and_the_budget_is_shared(self):
        self.propose_both()
        v = self.take(19, quote(19, bid=108_056, ask=108_060), 'executable_quote_observed')
        self.assertEqual(decision(v, 0), (HOLD, 'proposal_pending', None, 4, 0))
        self.assertEqual(decision(v, 1), (HOLD, 'proposal_pending', None, 4, 0))
        # A held decision still records what was observed on its own leg.
        self.assertEqual(leg(v, 0)['last_decision']['executable'], 108_060)
        self.assertEqual(leg(v, 1)['last_decision']['executable'], 108_056)
        self.assertIsNone(leg(v, 0)['last_decision']['outcome'])
        book = self.j._book
        self.assertEqual(book._proposals_made(),
                         sum(st.counts.proposals for st in book.legs))
        self.assertEqual(book._proposals_made(), 2)

    def test_the_spread_prevents_both_legs_improving_at_once_when_both_are_trailed_near(self):
        # Once each leg sits close to the market on its own side, no single quote can clear the
        # minimum gain on both: the sell needs a low ask while the buy needs a high bid.
        self.propose_both()
        self.take(19, quote(19, bid=108_056, ask=108_060), 'executable_quote_observed')
        self.take(19, sell_stop(3, 19, A_BE, FIRST_A), 'tightened_stop_verified')
        self.take(19, buy_stop(2, 19, 108_052, FIRST_B), 'tightened_stop_verified')
        history = (leg(self.j.review(), 0)['history'], leg(self.j.review(), 1)['history'])
        confirmed = (A_BE, 108_052)
        both = 0
        for bid in range(108_046, 108_066):
            ask = bid + 4
            proposed = 0
            for index in (0, 1):
                st = self.j._book.legs[index]
                executable = ask if index == 0 else bid
                d = decide(TrailPolicy(), st.leg.basis, confirmed[index], None,
                           quote(20, bid=bid, ask=ask), True, (*history[index], executable), 20)
                self.assertTrue(basis_improves(st.leg.basis, d) or d.kind != PROPOSE)
                proposed += d.kind == PROPOSE
            both += proposed == 2
        self.assertEqual(both, 0)                        # Never both legs on one quote.

    # --- proof separation ---------------------------------------------------------------------
    def test_a_read_for_one_leg_cannot_carry_the_others_target(self):
        self.propose_both()
        self.take(19, quote(19, bid=108_056, ask=108_060), 'executable_quote_observed')
        v = self.take(19, sell_stop(3, 19, 108_052, FIRST_A), 'reported_stop_not_joined')
        self.assertEqual(leg(v, 0)['confirmed'], A_STOP)         # Nothing joined.
        self.assertFalse(leg(v, 0)['stop_fresh'])                # And proof freshness was lost.
        self.assertEqual(leg(v, 0)['managed_loss_cents'], 92)    # Conservative fallback.
        self.assertTrue(leg(v, 1)['stop_fresh'])                 # The other leg is unaffected.
        self.assertEqual(losses(v), (92, B_LOSS, *CARRY))

    def test_a_wrong_applied_id_does_not_join_either_leg(self):
        self.propose_both()
        self.take(19, quote(19, bid=108_056, ask=108_060), 'executable_quote_observed')
        v = self.take(19, buy_stop(2, 19, 108_052, 999), 'reported_stop_not_joined')
        self.assertEqual(leg(v, 1)['confirmed'], B_STOP)
        self.assertFalse(leg(v, 1)['stop_fresh'])
        self.assertEqual(leg(v, 1)['pending']['request_id'], FIRST_B)   # Still unresolved.
        v = self.take(19, buy_stop(3, 19, 108_052, FIRST_B), 'tightened_stop_verified')
        self.assertEqual(leg(v, 1)['confirmed'], 108_052)
        self.assertEqual(leg(v, 1)['managed_loss_cents'], 28)
        self.assertEqual(leg(v, 0)['confirmed'], A_STOP)               # The sell leg never moved.
        self.assertEqual(leg(v, 0)['pending']['request_id'], FIRST_A)  # And is still unresolved.

    def test_a_receipt_on_the_right_leg_with_the_wrong_target_is_refused(self):
        self.propose_both()
        self.assertEqual(self.j.observe(Event(18, Receipt(SELL.key, FIRST_A, 108_070))), 'receipt_not_matched')
        v = self.j.review()
        self.assertEqual(leg(v, 0)['pending']['request_id'], FIRST_A)   # Still unresolved.
        self.assertIsNone(leg(v, 0)['receipt_s'])                        # Nothing was acknowledged.
        self.assertEqual(leg(v, 0)['confirmed'], A_STOP)                 # And no stop moved.
        self.assertEqual(self.j.observe(Event(18, Receipt(SELL.key, FIRST_A, A_BE))), 'receipt_not_applied')
        self.assertIsNotNone(self.j.review()['legs'][0]['receipt_s'])
        self.assertEqual(self.j.observe(Event(18, Receipt(SELL.key, FIRST_A, A_BE))), 'receipt_already_seen')

    def test_proving_one_leg_never_proves_or_refreshes_the_other(self):
        self.propose_both()
        self.take(19, quote(19, bid=108_056, ask=108_060), 'executable_quote_observed')
        v = self.take(19, sell_stop(3, 19, A_BE, FIRST_A), 'tightened_stop_verified')
        self.assertEqual((leg(v, 0)['confirmed'], leg(v, 0)['stop_fresh']), (A_BE, True))
        self.assertEqual((leg(v, 1)['confirmed'], leg(v, 1)['pending']['request_id']), (B_STOP, FIRST_B))
        self.assertEqual(leg(v, 0)['managed_loss_cents'], 0)
        self.assertEqual(leg(v, 1)['managed_loss_cents'], B_LOSS)
        self.assertTrue(leg(v, 0)['at_or_inside_break_even'])
        self.assertFalse(leg(v, 1)['at_or_inside_break_even'])

    def test_the_equity_mark_only_counts_once_the_account_is_joined(self):
        self.propose_both()
        self.take(19, quote(19, bid=108_056, ask=108_060), 'executable_quote_observed')
        self.take(19, sell_stop(3, 19, A_BE, FIRST_A), 'tightened_stop_verified')
        self.take(19, buy_stop(2, 19, 108_052, FIRST_B), 'tightened_stop_verified')
        # Let the inherited account read expire, then mark equity on its own.
        v = self.take(23, Mark(SCOPE, MARK_REV, 23, 10_000), 'equity_mark_observed')
        self.assertFalse(v['account_fresh'])
        self.assertFalse(v['equity_fresh'])              # A mark without a joined account proves nothing.
        self.assertIn('current_equity_mark_needed', v['all_gates'])
        self.take(23, quote(23, bid=108_056, ask=108_060), 'executable_quote_observed')
        self.take(23, sell_stop(4, 23, A_BE, FIRST_A), 'known_stop_verified')
        self.take(23, buy_stop(3, 23, 108_052, FIRST_B), 'known_stop_verified')
        v = self.take(23, consolidated(self.j._book, WHOLE_REV, 23), 'account_read_joined')
        self.assertTrue(v['account_fresh'])
        self.assertTrue(v['equity_fresh'])               # The same mark now counts.
        self.assertEqual((v['status'], v['projection']['loss']), ('fits_offline_review', 2_910))

    def test_the_consolidated_read_must_name_both_confirmed_stops(self):
        self.propose_both()
        self.take(19, quote(19, bid=108_056, ask=108_060), 'executable_quote_observed')
        self.take(19, sell_stop(3, 19, A_BE, FIRST_A), 'tightened_stop_verified')
        self.take(19, buy_stop(2, 19, 108_052, FIRST_B), 'tightened_stop_verified')
        # A read still naming the original stops is refused, and its revision is consumed.
        v = self.take(19, whole_read(WHOLE_REV, 19), 'account_read_does_not_match_residuals')
        self.assertFalse(v['account_fresh'])
        # A read naming only the sell's new stop is equally refused.
        base = whole_read(WHOLE_REV + 1, 19)
        half = replace(base, tickets=(replace(base.tickets[0], stop_points=A_BE), base.tickets[1]))
        v = self.take(19, half, 'account_read_does_not_match_residuals')
        self.assertFalse(v['account_fresh'])
        v = self.take(19, consolidated(self.j._book, WHOLE_REV + 2, 19), 'account_read_joined')
        self.assertTrue(v['account_fresh'])
        self.assertEqual((v['projection']['loss'], v['projection']['margin']), (2_910, MARGIN))
        self.assertEqual(losses(v), (0, 28, *CARRY))

    def test_the_account_waits_while_either_leg_holds_an_unresolved_proposal(self):
        self.propose_both()
        self.take(19, quote(19, bid=108_056, ask=108_060), 'executable_quote_observed')
        self.take(19, sell_stop(3, 19, A_BE, FIRST_A), 'tightened_stop_verified')
        v = self.take(19, consolidated(self.j._book, WHOLE_REV, 19), 'account_read_waits_for_stop')
        self.assertFalse(v['account_fresh'])
        self.assertEqual(leg(v, 1)['pending']['request_id'], FIRST_B)
        self.take(19, buy_stop(2, 19, 108_052, FIRST_B), 'tightened_stop_verified')
        v = self.take(19, consolidated(self.j._book, WHOLE_REV + 1, 19), 'account_read_joined')
        self.assertTrue(v['account_fresh'])
        self.assertEqual(v['all_gates'], [])       # The anchor's equity mark is still inside the window.
        self.assertEqual((v['status'], v['projection']['loss']), ('fits_offline_review', 2_910))
        v = self.take(20, Mark(SCOPE, MARK_REV, 20, 10_000), 'equity_mark_observed')
        self.assertEqual((v['status'], v['all_gates']), ('fits_offline_review', []))

    # --- locked profit is never a credit -------------------------------------------------------
    def test_locked_profit_on_one_leg_is_not_a_credit_on_the_other(self):
        self.take(18, quote(18, bid=108_040, ask=108_044), 'trail_proposed')
        self.take(19, quote(19, bid=108_040, ask=108_044), 'executable_quote_observed')
        v = self.take(19, sell_stop(3, 19, 108_048, FIRST_A), 'tightened_stop_verified')
        self.assertEqual((leg(v, 0)['net_at_confirmed_cents'], leg(v, 0)['modeled_lock_cents']), (32, 32))
        self.assertTrue(leg(v, 0)['trailed_into_profit'])
        self.assertEqual(leg(v, 0)['managed_loss_cents'], 0)     # Floored, never negative.
        v = self.take(19, buy_stop(2, 19, 108_036, FIRST_B), 'tightened_stop_verified')
        self.assertEqual((leg(v, 1)['net_at_confirmed_cents'], leg(v, 1)['managed_loss_cents']), (-60, 60))
        self.assertEqual(losses(v), (0, 60, *CARRY))
        self.assertEqual(v['projection']['loss'], 2_942)         # Not 2_910: no netting.
        self.assertEqual((v['trailed_loss_cents'], v['modeled_lock_cents'], v['netted_lock_credits_cents']),
                         (60, 32, 0))
        self.assertEqual(v['projection']['loss'],
                         sum(row['loss_cents'] for row in v['risk']))

    def test_a_crossing_on_one_leg_keeps_the_others_lock_and_suspends_suggesting(self):
        self.take(18, quote(18, bid=108_040, ask=108_044), 'trail_proposed')
        self.take(19, quote(19, bid=108_040, ask=108_044), 'executable_quote_observed')
        self.take(19, sell_stop(3, 19, 108_048, FIRST_A), 'tightened_stop_verified')
        self.take(19, buy_stop(2, 19, 108_036, FIRST_B), 'tightened_stop_verified')
        before = self.j.review()
        v = self.take(20, quote(20, bid=108_028, ask=108_032), 'quote_reached_last_stop')
        crossed, other = leg(v, 1), leg(v, 0)
        self.assertFalse(crossed['stop_fresh'])
        self.assertEqual(crossed['managed_loss_cents'], 72)      # Conservative fallback, not 60.
        self.assertIsNone(crossed['last_decision'])              # No stale suggestion left on screen.
        self.assertEqual(crossed['problem'], 'quote_reached_last_stop')
        self.assertTrue(other['stop_fresh'])                     # The other leg keeps its own proof.
        self.assertEqual(other['modeled_lock_cents'], 32)        # And keeps its lock.
        self.assertEqual(other['managed_loss_cents'], 0)
        self.assertEqual(decision(v, 0), decision(before, 0))    # No new suggestion while one is crossed.
        self.assertEqual(v['request_rev'], before['request_rev'])
        self.assertEqual(losses(v), (0, 72, *CARRY))
        self.assertEqual(v['projection']['loss'], 2_954)         # Netting the lock would give 2_922.
        self.assertFalse(v['account_fresh'])
        self.assertIn('quote_reached_last_stop', crossed['gates'])
        self.assertEqual(leg(v, 1)['open_e6'], 20_000)           # No fill, release or P/L inferred.
        self.assertEqual((v['cash_cents'], v['realized_cents']), (7_980, -8))

    def test_a_rebound_restores_nothing_and_reproof_restores_the_same_stop(self):
        self.take(18, quote(18, bid=108_040, ask=108_044), 'trail_proposed')
        self.take(19, quote(19, bid=108_040, ask=108_044), 'executable_quote_observed')
        self.take(19, sell_stop(3, 19, 108_048, FIRST_A), 'tightened_stop_verified')
        self.take(19, buy_stop(2, 19, 108_036, FIRST_B), 'tightened_stop_verified')
        self.take(20, quote(20, bid=108_028, ask=108_032), 'quote_reached_last_stop')
        v = self.take(21, quote(21, bid=108_040, ask=108_044), 'executable_quote_observed')
        self.assertFalse(leg(v, 1)['stop_fresh'])
        self.assertEqual(leg(v, 1)['managed_loss_cents'], 72)
        v = self.take(21, buy_stop(3, 21, 108_036, FIRST_B), 'known_stop_verified')
        self.assertEqual(leg(v, 1)['confirmed'], 108_036)        # The same stop, not a new one.
        self.assertEqual(leg(v, 1)['managed_loss_cents'], 60)
        v = self.take(21, consolidated(self.j._book, 5, 21), 'account_read_joined')
        self.assertEqual(v['projection']['loss'], 2_942)

    def test_neither_leg_ever_widens_its_confirmed_stop(self):
        # A rising tape lets the buy trail up; a later fall suggests a wider stop and is refused.
        v = self.take(18, quote(18, bid=108_036, ask=108_040), 'trail_proposed')
        self.assertEqual(decision(v, 1), (PROPOSE, 'trail_target_suggested', 108_032, 4, 2))
        self.take(19, quote(19, bid=108_036, ask=108_040), 'executable_quote_observed')
        v = self.take(19, buy_stop(2, 19, 108_032, FIRST_B), 'tightened_stop_verified')
        self.assertEqual(leg(v, 1)['confirmed'], 108_032)
        v = self.take(20, quote(20, bid=108_024, ask=108_028), 'quote_reached_last_stop')
        self.assertEqual(leg(v, 1)['confirmed'], 108_032)        # Never regressed to 108030.
        self.assertEqual(decision(v, 1), None)                   # A crossing records no suggestion.
        self.assertEqual(leg(v, 1)['counts']['refused_widen'], 0)
        # A rebound that still implies a wider target is refused as a widening, not applied.
        v = self.take(21, quote(21, bid=108_034, ask=108_038), 'executable_quote_observed')
        self.assertEqual(decision(v, 1), (HOLD, 'would_widen', 108_029, 5, 0))
        self.assertEqual(leg(v, 1)['confirmed'], 108_032)
        self.assertEqual(leg(v, 1)['counts']['refused_widen'], 1)
        self.assertEqual(leg(v, 0)['confirmed'], A_STOP)         # The sell never moved either.

    # --- restart -------------------------------------------------------------------------------
    def test_restart_keeps_both_stops_and_both_ledgers_but_no_freshness(self):
        self.propose_both()
        head, parents = self.j.head, self.parent_bytes()
        self.j = MultiTrailJournal.reopen(self.path, self.source, head, 20)
        v = self.j.review()
        self.assertEqual(v['at_s'], 20)
        self.assertTrue(v['sealed'])                             # A restart does not unseal.
        self.assertEqual((leg(v, 0)['confirmed'], leg(v, 1)['confirmed']), (A_STOP, B_STOP))
        self.assertEqual((leg(v, 0)['pending']['request_id'], leg(v, 1)['pending']['request_id']),
                         (FIRST_A, FIRST_B))
        self.assertFalse(leg(v, 0)['stop_fresh'] or leg(v, 1)['stop_fresh'])
        self.assertFalse(v['account_fresh'] or v['equity_fresh'] or v['quote_fresh'])
        self.assertIsNone(leg(v, 0)['last_decision'])
        self.assertIsNone(leg(v, 1)['last_decision'])
        self.assertEqual((leg(v, 0)['history'], leg(v, 1)['history']), ([108_060], [108_056]))
        self.assertEqual(losses(v), (92, B_LOSS, *CARRY))
        self.assertEqual(v['projection']['loss'], 3_046)
        self.assertEqual(v['all_gates'][:2], ['current_account_read_needed', 'current_equity_mark_needed'])
        self.assertEqual(self.parent_bytes(), parents)           # Both prefixes untouched.

    def test_after_a_restart_a_derived_suggestion_burns_an_id_and_is_refused(self):
        self.propose_both()
        self.take(19, quote(19, bid=108_056, ask=108_060), 'executable_quote_observed')
        self.take(19, sell_stop(3, 19, A_BE, FIRST_A), 'tightened_stop_verified')
        self.take(19, buy_stop(2, 19, 108_052, FIRST_B), 'tightened_stop_verified')
        self.take(19, consolidated(self.j._book, WHOLE_REV, 19), 'account_read_joined')
        self.take(19, Mark(SCOPE, MARK_REV, 19, 10_000), 'equity_mark_observed')
        self.j = MultiTrailJournal.reopen(self.path, self.source, self.j.head, 20)
        before = self.j.review()['request_rev']
        v = self.take(21, quote(21, bid=108_054, ask=108_056), 'trail_current_stop_and_quote_needed')
        self.assertEqual(v['request_rev'], before + 1)           # An ID was consumed...
        self.assertIsNone(leg(v, 0)['pending'])                  # ...but nothing is pending.
        self.assertEqual(decision(v, 0), (PROPOSE, 'trail_target_suggested', 108_062, 6, 2))
        self.assertEqual(decision(v, 1), (HOLD, 'would_widen', 108_049, 5, 0))
        self.assertEqual(leg(v, 0)['last_decision']['outcome'], 'current_stop_and_quote_needed')
        self.assertEqual((leg(v, 0)['confirmed'], leg(v, 1)['confirmed']), (A_BE, 108_052))
        self.assertFalse(leg(v, 0)['stop_fresh'] or leg(v, 1)['stop_fresh'])

    # --- derived only --------------------------------------------------------------------------
    def test_supplied_proposals_are_refused_once_the_anchor_is_sealed(self):
        v = self.j.review()
        self.assertTrue(v['sealed'])
        supplied = Proposal(SELL.key, 9_000, A_STOP, A_BE, 20_000)
        self.assertEqual(self.j.observe(Event(18, supplied)), 'pair_proposal_must_be_derived')
        after = self.j.review()
        self.assertIsNone(leg(after, 0)['pending'])
        self.assertEqual(after['request_rev'], v['request_rev'])
        self.assertEqual(self.j.observe(Event(18, Cue('nonsense'))), 'pair_observation_refused')

    def test_both_legs_draw_on_one_allowance_until_the_corridor_closes(self):
        """One shared budget, one ID namespace — and the corridor closes before the allowance does."""
        at, rev, ids = 18, WHOLE_REV, []
        while True:
            v = self.j.review()
            a, b = leg(v, 0), leg(v, 1)
            self.assertGreater(a['confirmed'], b['confirmed'])   # The corridor never inverts.
            ask, bid = a['confirmed'] - 16, b['confirmed'] + 16
            if bid + 4 >= ask or self.j.observe(Event(at, quote(at, bid=bid, ask=ask))) != 'trail_proposed':
                break
            v = self.j.review()
            ids.extend(state['pending']['request_id'] for state in v['legs'])
            at += 1
            self.take(at, quote(at, bid=bid, ask=ask), 'executable_quote_observed')
            for state, key in ((leg(v, 0), SELL.key), (leg(v, 1), BUY.key)):
                pending = state['pending']
                rev += 1
                self.assertEqual(
                    self.j.observe(Event(at, StopRead(key, rev, at, True, 20_000,
                                                      pending['target_stop'], pending['request_id']))),
                    'tightened_stop_verified')
            at += 1
        v = self.j.review()
        made = self.j._book._proposals_made()
        counts = tuple(leg(v, i)['counts']['proposals'] for i in (0, 1))
        self.assertEqual(made, sum(counts))                      # One counter, not one per leg.
        self.assertEqual(made, v['request_rev'] - 971)           # One new account-wide ID per proposal.
        self.assertEqual(ids, sorted(set(ids)))                  # Strictly increasing, never reused.
        self.assertEqual(len(ids), made)
        self.assertTrue(all(c > 0 for c in counts), counts)      # Both legs spent the same allowance.
        self.assertLess(made, MAX_SIGNALS)
        self.assertLess(leg(v, 0)['confirmed'] - leg(v, 1)['confirmed'], A_STOP - B_STOP)
        # Two residuals 44 points apart close their own corridor long before the shared allowance
        # is spent, so the suppression D-036 pins is inherited here but never binds. Assert that
        # honestly: no recorded signal on either leg was ever refused for budget reasons.
        reasons = {row['reason'] for state in v['legs'] for row in state['signals']}
        self.assertNotIn('signal_budget_exhausted', reasons)
        self.assertEqual({row['outcome'] for state in v['legs'] for row in state['signals']
                          if row['kind'] == 'propose'}, {'proposal_not_applied'})
        self.assertIs(MAX_SIGNALS, max_signals_from_parent())    # The same bound D-036 pins.

    def test_history_and_signal_ledgers_stay_bounded_per_leg(self):
        for step in range(40):
            at, ask = 18 + step, 108_060 - (step % 5)
            self.j.observe(Event(at, quote(at, bid=ask - 4, ask=ask)))
        v = self.j.review()
        for index in (0, 1):
            self.assertEqual((len(leg(v, index)['signals']), len(leg(v, index)['history'])),
                             (MAX_SIGNALS, MAX_HISTORY))
        self.assertEqual(leg(v, 0)['counts']['signals'], 40)
        self.assertEqual(leg(v, 1)['counts']['signals'], 40)
        self.assertEqual(leg(v, 0)['counts']['proposals'], 1)    # One unresolved proposal blocks the rest.
        self.assertEqual(leg(v, 1)['counts']['proposals'], 1)
        self.assertEqual(v['request_rev'], FIRST_B)

    # --- the seal gate and the pair shape -------------------------------------------------------
    def test_an_unsealed_pair_records_prices_but_derives_no_suggestion(self):
        pair = read_pair(self.source.stop.path, self.source.stop.seed, self.source.stop.head)
        book = MultiTrailBook(pair)
        self.assertFalse(book.review()['sealed'])
        # The tape is favourable for both legs, but the anchor is not proved yet: the rule records
        # the quote and derives nothing, so no request ID can be burned before the journal exists.
        self.assertEqual(book.observe(Event(18, quote(18, bid=108_056, ask=108_060))),
                         'executable_quote_observed')
        v = book.review()
        self.assertEqual(v['request_rev'], 0)
        for state in v['legs']:
            self.assertIsNone(state['pending'])
            self.assertIsNone(state['last_decision'])
            self.assertEqual(state['history'], [])       # Not even a price window is accumulated.
        with self.assertRaises(InvalidCheckpoint):
            book.seal()
        self.assertFalse(book.review()['sealed'])

    def test_sealing_needs_both_residuals_proved_and_the_account_joined(self):
        pair, stop_events = _anchor(self.source, TrailPolicy())
        book = MultiTrailBook(pair, TrailPolicy())
        for event in stop_events:
            book.observe(event)
        at = stop_events[-1].at_s
        with self.assertRaises(InvalidCheckpoint):       # Leg 1 is still unproved.
            book.seal()
        v = book.review()
        self.assertEqual((v['legs'][1]['confirmed'], v['legs'][1]['confirmed_id']), (B_STOP, 0))
        self.assertFalse(v['legs'][1]['stop_fresh'])
        self.assertFalse(v['account_fresh'])             # The inherited read named only one stop.
        self.assertEqual(book.observe(proof_rows(pair, at)[0]), 'known_stop_verified')
        self.assertTrue(book.review()['legs'][1]['stop_fresh'])
        with self.assertRaises(InvalidCheckpoint):       # Proved, but the account is not rejoined.
            book.seal()
        book.observe(Event(at, consolidated(book, 3, at)))
        sealed = book.seal()
        self.assertTrue(sealed['sealed'])
        self.assertEqual(sealed['all_gates'], [])
        self.assertEqual([leg_['confirmed'] for leg_ in sealed['legs']], [A_STOP, B_STOP])
        with self.assertRaises(InvalidCheckpoint):       # Sealing twice is not a no-op either.
            book.seal()

    def test_the_reducer_refuses_a_pair_that_is_not_two_distinct_residuals(self):
        pair = read_pair(self.source.stop.path, self.source.stop.seed, self.source.stop.head)
        MultiTrailBook(pair)                             # The real shape is accepted.
        for label, bad in (
            ('one leg', replace(pair, legs=pair.legs[:1])),
            ('three legs', replace(pair, legs=(*pair.legs, pair.legs[1]))),
            ('reordered', replace(pair, legs=(pair.legs[1], pair.legs[0]))),
            ('same key twice', replace(pair, legs=(pair.legs[0], replace(pair.legs[1],
                                                                        key=pair.legs[0].key)))),
            ('two symbols', replace(pair, legs=(pair.legs[0], replace(pair.legs[1], symbol='GBPUSD')))),
        ):
            with self.subTest(shape=label):
                with self.assertRaises(InvalidCheckpoint):
                    MultiTrailBook(bad)

    def test_one_symbol_serves_both_legs_and_one_bad_quote_invalidates_both(self):
        for label, bad, want in (
            ('other symbol', Market(SCOPE, 'GBPUSD', 18, 108_056, 108_060), 'quote_not_current_or_matched'),
            ('other scope', Market('other-scope', SELL.key.symbol, 18, 108_056, 108_060),
             'quote_not_current_or_matched'),
            ('stale second', Market(SCOPE, SELL.key.symbol, 16, 108_056, 108_060),
             'quote_not_current_or_matched'),
            ('crossed book', Market(SCOPE, SELL.key.symbol, 18, 108_060, 108_056), 'matched_quote_unusable'),
            ('bad price', Market(SCOPE, SELL.key.symbol, 18, 0, 108_060), 'matched_quote_unusable'),
        ):
            with self.subTest(quote=label):
                journal = MultiTrailJournal.create(self.root / f'shape-{label}.json', self.source)
                self.assertEqual(journal.observe(Event(18, bad)), want)
                v = journal.review()
                self.assertEqual(v['request_rev'], 971)          # No ID was consumed.
                self.assertTrue(all(state['pending'] is None for state in v['legs']))
                if want == 'matched_quote_unusable':
                    # A quote that cannot be read invalidates BOTH legs' proof at once.
                    self.assertTrue(all(not state['stop_fresh'] for state in v['legs']))
                    self.assertFalse(v['account_fresh'] or v['quote_fresh'])
                else:
                    self.assertTrue(all(state['stop_fresh'] for state in v['legs']))

    def test_the_consolidated_helper_names_both_residuals_and_changes_nothing_else(self):
        book = self.j._book
        origin = book.pair.origin
        read = consolidated(book, 7, 19)
        self.assertEqual(tuple(t.stop_points for t in read.tickets), (A_STOP, B_STOP))
        self.assertEqual((read.close, read.carry), (origin.close, origin.carry))
        self.assertEqual(tuple((t.open_e6, t.closed_e6) for t in read.tickets),
                         tuple((t.open_e6, t.closed_e6) for t in origin.tickets))
        self.take(18, quote(18, bid=108_056, ask=108_060), 'trail_proposed')
        self.take(19, quote(19, bid=108_056, ask=108_060), 'executable_quote_observed')
        self.take(19, sell_stop(3, 19, A_BE, FIRST_A), 'tightened_stop_verified')
        self.take(19, buy_stop(2, 19, 108_052, FIRST_B), 'tightened_stop_verified')
        moved = consolidated(self.j._book, 8, 19)
        self.assertEqual(tuple(t.stop_points for t in moved.tickets), (A_BE, 108_052))
        self.assertNotEqual(canonical_json(asdict(read)), canonical_json(asdict(moved)))

    # --- journal integrity ----------------------------------------------------------------------
    def test_journal_replays_deterministically_and_refuses_tampering(self):
        self.propose_both()
        self.take(19, quote(19, bid=108_056, ask=108_060), 'executable_quote_observed')
        head, raw, parents = self.j.head, self.path.read_bytes(), self.parent_bytes()
        again = MultiTrailJournal.reopen(self.path, self.source, head, 20)
        self.assertEqual(again.head.revision, head.revision + 1)  # The reopen restart is recorded.
        self.path.write_bytes(raw)
        pair, stop_events = _anchor(self.source, TrailPolicy())
        events, book = load(self.path, self.source, pair, stop_events, head, TrailPolicy())
        self.assertEqual(len(events), 2)
        self.assertEqual(canonical_json(book.review()), canonical_json(self.j.review()))
        for bad in (raw.replace(b'"ask":108060', b'"ask":108061'),          # one price changed
                    raw.replace(b'multi-trail-v1', b'trailing-stop-v1'),        # wrong format
                    raw[:20] + raw[21:],                                     # one byte dropped
                    raw + b' '):                                             # not canonical
            self.assertNotEqual(bad, raw)
            self.path.write_bytes(bad)
            with self.assertRaises(InvalidCheckpoint):
                MultiTrailJournal.reopen(self.path, self.source, head, 20)
        self.path.write_bytes(raw)
        with self.assertRaises(InvalidCheckpoint):
            MultiTrailJournal.reopen(self.path, self.source, Head(head.revision + 1, head.digest), 20)
        with self.assertRaises(InvalidCheckpoint):
            MultiTrailJournal.reopen(self.path, self.source, Head(head.revision - 1, head.digest), 20)
        self.path.write_bytes(raw)
        self.assertEqual(MultiTrailJournal.reopen(self.path, self.source, head, 20)
                         .review()['legs'][0]['pending']['request_id'], FIRST_A)
        self.assertEqual(self.parent_bytes(), parents)

    def test_a_parent_changed_between_anchor_and_write_is_never_published(self):
        self.propose_both()
        head, raw, before = self.j.head, self.path.read_bytes(), self.parent_bytes()
        for name in ('position', 'stop'):
            with self.subTest(parent=name):
                path = self.root / f'pair-{name}.json'
                journal = MultiTrailJournal.create(path, self.source)
                self.assertEqual(journal.observe(Event(18, quote(18, bid=108_056, ask=108_060))),
                                 'trail_proposed')
                published, head = path.read_bytes(), journal.head
                tampered = self.source.stop.path if name == 'position' else self.source.stop_path
                original = tampered.read_bytes()
                tampered.write_bytes(original + b' ')
                try:
                    self.assertEqual(journal.observe(Event(19, quote(19, bid=108_056, ask=108_060))),
                                     'pair_checkpoint_unavailable')
                    self.assertTrue(journal.fault)
                    self.assertEqual(path.read_bytes(), published)    # Nothing new was published.
                    self.assertEqual(journal.head, head)
                    self.assertEqual(journal.review()['gates'][0], 'pair_checkpoint_unavailable')
                    with self.assertRaises(InvalidCheckpoint):
                        MultiTrailJournal.reopen(path, self.source, head, 20)
                finally:
                    tampered.write_bytes(original)
                self.assertEqual(tampered.read_bytes(), original)
        self.assertEqual(self.parent_bytes(), before)

    def test_a_sequential_stale_writer_cannot_overwrite_a_newer_record(self):
        self.propose_both()
        stale_head = self.j.head
        newer = MultiTrailJournal.reopen(self.path, self.source, stale_head, 19)
        self.assertEqual(newer.head.revision, stale_head.revision + 1)
        newer_bytes = self.path.read_bytes()
        # This handle still believes the file is one revision behind; it is a check, not a lock.
        self.assertEqual(self.j.observe(Event(20, quote(20, bid=108_052, ask=108_056))),
                         'pair_checkpoint_unavailable')
        self.assertTrue(self.j.fault)
        self.assertEqual(self.path.read_bytes(), newer_bytes)     # The newer record stands.
        self.assertEqual(self.j.head, stale_head)
        self.assertEqual(self.j.review()['gates'][0], 'pair_checkpoint_unavailable')
        self.assertEqual(newer.review()['legs'][0]['pending']['request_id'], FIRST_A)

    def test_a_child_process_reopens_all_three_heads_and_leaves_parents_untouched(self):
        self.propose_both()
        self.take(19, quote(19, bid=108_056, ask=108_060), 'executable_quote_observed')
        parents = self.parent_bytes()
        pos_head, stop_head, head = self.source.stop.head, self.source.stop_head, self.j.head
        code = '''
from dataclasses import asdict
from pathlib import Path
import json, sys
from EA.Tests.OfflineRecoveryLab.recovery_ledger import Head
from EA.Tests.OfflineStopRecovery.journal import Source as StopSource
from EA.Tests.OfflinePositionContinuity.cases import SEED
from EA.Tests.OfflineTrailingStop.journal import Source
from EA.Tests.OfflineMultiTrail.journal import MultiTrailJournal
from EA.Tests.OfflineTrailingStop.policy import TrailPolicy
src = Source(StopSource(Path(sys.argv[2]), SEED, Head(int(sys.argv[4]), sys.argv[5])),
             Path(sys.argv[3]), Head(int(sys.argv[6]), sys.argv[7]))
j = MultiTrailJournal.reopen(Path(sys.argv[1]), src, Head(int(sys.argv[8]), sys.argv[9]),
                             int(sys.argv[10]), TrailPolicy())
v = j.review()
print(json.dumps(dict(head=asdict(j.head), sealed=v['sealed'],
                      confirmed=[l['confirmed'] for l in v['legs']],
                      fresh=[l['stop_fresh'] for l in v['legs']],
                      pending=[None if l['pending'] is None else l['pending']['request_id'] for l in v['legs']],
                      history=[l['history'] for l in v['legs']],
                      risk=[r['loss_cents'] for r in v['risk']], proj=v['projection']['loss'],
                      cash=v['cash_cents'], gates=v['all_gates'])))
'''
        result = subprocess.run([
            sys.executable, '-B', '-c', code, str(self.path), str(self.source.stop.path),
            str(self.source.stop_path), str(pos_head.revision), pos_head.digest,
            str(stop_head.revision), stop_head.digest, str(head.revision), head.digest, '20',
        ], cwd=Path(__file__).resolve().parents[3], check=True, capture_output=True, text=True,
            timeout=60, env={**__import__('os').environ, 'PYTHONPATH': 'Backend'})
        child = json.loads(result.stdout)
        self.assertEqual(child['confirmed'], [A_STOP, B_STOP])
        self.assertEqual(child['fresh'], [False, False])
        self.assertEqual(child['pending'], [FIRST_A, FIRST_B])
        self.assertEqual(child['history'], [[108_060, 108_060], [108_056, 108_056]])
        self.assertEqual(tuple(child['risk']), (92, B_LOSS, *CARRY))
        self.assertEqual(child['proj'], 3_046)
        self.assertEqual(child['cash'], 7_980)
        self.assertTrue(child['sealed'])
        self.assertIn('current_account_read_needed', child['gates'])
        self.assertEqual(child['head']['revision'], head.revision + 1)
        self.assertEqual(len(child['head']['digest']), 64)
        self.assertEqual(self.parent_bytes(), parents)

    def test_the_fault_gate_reports_this_slice_not_the_parents(self):
        head, raw, parents = self.j.head, self.path.read_bytes(), self.parent_bytes()
        with patch('EA.Tests.OfflineMultiTrail.journal.replace_scratch_file', side_effect=OSError('disk')):
            self.assertEqual(self.j.observe(Event(18, quote(18, bid=108_056, ask=108_060))),
                             'pair_checkpoint_unavailable')
        self.assertEqual(self.path.read_bytes(), raw)             # Nothing was published.
        self.assertEqual(self.j.head, head)
        self.assertEqual(self.parent_bytes(), parents)
        v = self.j.review()
        self.assertEqual(v['gates'][0], FAULT_GATE)
        self.assertEqual(FAULT_GATE, 'pair_checkpoint_unavailable')
        self.assertNotIn('stop_checkpoint_unavailable', v['gates'])  # Named for this slice, not a parent.
        self.assertEqual(v['status'], 'blocked')
        self.assertTrue(all(not state['stop_fresh'] for state in v['legs']))
        self.assertEqual(self.j.observe(Event(19, quote(19, bid=108_056, ask=108_060))),
                         'pair_checkpoint_unavailable')

    def test_a_derived_suggestion_changes_no_booked_fact(self):
        before = self.j.review()
        self.propose_both()
        after = self.j.review()
        for key in ('cash_cents', 'realized_cents', 'entry_fees_cents', 'exit_fees_cents',
                    'equity_cents', 'origin_tickets'):
            self.assertEqual(before[key], after[key], key)
        self.assertEqual(before['projection']['margin'], after['projection']['margin'])
        self.assertEqual(losses(before), losses(after))
        for index in (0, 1):
            self.assertEqual(leg(before, index)['confirmed'], leg(after, index)['confirmed'])
            self.assertEqual(leg(before, index)['open_e6'], leg(after, index)['open_e6'])
        self.assertEqual([t['open_e6'] for t in after['origin_tickets']], [20_000, 20_000])

    def test_no_entry_is_ever_evaluated(self):
        self.propose_both()
        self.take(19, quote(19, bid=108_056, ask=108_060), 'executable_quote_observed')
        self.take(19, sell_stop(3, 19, A_BE, FIRST_A), 'tightened_stop_verified')
        self.take(19, buy_stop(2, 19, 108_052, FIRST_B), 'tightened_stop_verified')
        v = self.take(19, consolidated(self.j._book, WHOLE_REV, 19), 'account_read_joined')
        self.assertEqual(v['projection']['projected']['single'], 1_000)   # The candidate is never added.
        self.assertEqual(v['projection']['vetoes'], [])
        self.assertEqual(v['projection']['loss'], ANCHOR_TOTAL - 64)

    def test_walkthroughs_are_deterministic_and_hold_their_invariants(self):
        from EA.Tests.OfflineMultiTrail.cases import payload
        first = json.dumps(payload(), sort_keys=True, default=str)
        second = json.dumps(payload(), sort_keys=True, default=str)
        self.assertEqual(first, second)
        data = json.loads(first)
        self.assertEqual([c['key'] for c in data['cases']], ['both', 'lock', 'isolation'])
        self.assertEqual(sum(len(c['frames']) for c in data['cases']), 32)
        for case in data['cases']:
            highs = [None, None]
            for frame in case['frames']:
                v = frame['view']
                self.assertEqual(len(v['legs']), 2)
                self.assertEqual(v['projection']['loss'], sum(r['loss_cents'] for r in v['risk']))
                self.assertEqual(v['netted_lock_credits_cents'], 0)
                self.assertEqual(v['modeled_lock_cents'],
                                 sum(l['modeled_lock_cents'] for l in v['legs']))
                for index, l in enumerate(v['legs']):
                    self.assertGreaterEqual(l['managed_loss_cents'], 0)     # Floored per leg.
                    self.assertEqual(l['modeled_lock_cents'], max(0, l['net_at_confirmed_cents']))
                    if highs[index] is None:
                        highs[index] = l['confirmed']
                    else:
                        basis = Basis(l['side'], l['entry_points'], l['open_e6'], 6)
                        self.assertFalse(basis.improves(highs[index], l['confirmed']),
                                         f'{case["key"]}: leg {index} regressed')
                        highs[index] = l['confirmed']
                    for row in l['signals']:
                        self.assertEqual(row['ticket_id'], l['ticket_id'])
                        if row['kind'] == 'propose':
                            self.assertTrue(basis.improves(row['target'], row['confirmed']))
                            # Either the suggestion was recorded as pending, or it was refused on
                            # this leg's own proof. It is never reported as applied.
                            self.assertIn(row['outcome'],
                                          ('proposal_not_applied', 'current_stop_and_quote_needed'))


if __name__ == '__main__':
    unittest.main()
