"""Walk through a late report, a missing quote and a contradiction after withdrawal."""

from dataclasses import asdict, replace
from pathlib import Path
from tempfile import TemporaryDirectory

from EA.Tests.OfflineEntryHistory.journal import Journal
from EA.Tests.OfflineEntryHistory.model import Cue, Event, History, Leg, Notice, Seed
from EA.Tests.OfflineExecutionLab.cases import BUY_LIMIT, MARKET, SELL_LIMIT, START
from EA.Tests.OfflineExecutionLab.lifecycle import Deal, FEE_PER_SIDE, Quote

SELL = Seed('fixture-late-cancel', SELL_LIMIT, START)
GAP = Seed('fixture-unseen-price', MARKET, START)
EXPIRY = Seed('fixture-disputed-expiry', BUY_LIMIT, START)
QUOTE = Quote(2, 108_075, 108_079, 1, 1)
LAST_QUOTE = Quote(7, 108_050, 108_055, 1, 1)


def deal(seed, at_s, price, *, deal_id=901, steps=1):
    p = seed.plan
    return Deal(p.order_id, p.ticket_id, p.symbol, deal_id, at_s, steps, price, steps * FEE_PER_SIDE, p.stop)


FIRST = deal(SELL, 2, 108_074)


def notice(seed, revision, cutoff, reason, deals=()):
    size = sum(d.steps for d in deals)
    return Notice(seed.key, revision, cutoff, reason, tuple(sorted(d.deal_id for d in deals)), size, seed.plan.steps - size)


def history(seed, revision, n, captured, deals=()):
    size = sum(d.steps for d in deals)
    return History(seed.key, revision, n.revision, captured, n.cutoff_s, True, 0, size, seed.plan.stop if size else None, tuple(deals))


class Story:
    def __init__(self, path, key, label, intro, seed):
        self.seed = seed
        self.journal = Journal.create(path, seed)
        self.data = dict(key=key, label=label, intro=intro, order=asdict(seed.plan), frames=[])
        self._frame('Request reserved', 'The fixture starts with 0.04 lots reserved. It has not observed a quote for execution, a deal, or a terminal outcome.', 'plan_reserved')

    def _frame(self, title, explanation, code, evidence=None):
        self.data['frames'].append(dict(title=title, text=explanation, code=code, evidence=evidence,
                                        ledger=asdict(self.journal.view()), revision=self.journal.head.revision,
                                        offers=[asdict(o) for o in self.journal.offers],
                                        legs=[asdict(row) for row in self.journal.legs],
                                        notice=asdict(n) if (n := self.journal.notice) is not None else None))

    def show(self, t, data, title, explanation, expected):
        actual = self.journal.observe(Event(t, data))
        if actual != expected:
            raise RuntimeError(f'{title}: wanted {expected}, got {actual}.')
        tags = ('deal', 'executed_s', data.deal.at_s) if type(data) is Leg else (
            ('notice', 'cutoff_s', data.cutoff_s) if type(data) is Notice else (
                ('history', 'captured_s', data.captured_s) if type(data) is History else None))
        self._frame(title, explanation, actual, tags)

    def restart(self, t, title, explanation):
        old = self.journal
        self.journal = Journal.reopen(old.path, old.seed, old.head, t)
        self._frame(title, explanation, 'reopened_without_fresh_history')


def _late(path):
    t = Story(path, 'late', 'Fill reports after restart',
              'A sell limit partly fills before cancellation, but its confirmation arrives after the restart. Neither the cancellation receipt nor the first terminal notice releases the reserve.', SELL)
    t.show(2, QUOTE, 'Execution price recorded at t=2', 'One step of the recorded quote could price at 108074. Saving a quote does not book a deal.', 'pricing_evidence_saved_only')
    t.show(3, Cue('cancel_request'), 'Cancellation request observed', 'The mock request does not close the order or cancel the reserved volume.', 'cancel_request_recorded')
    t.show(3, Cue('cancel_receipt'), 'Cancellation receipt observed', 'The receipt acknowledges the request, not its outcome. All 0.04 lots remain reserved.', 'cancel_receipt_only')
    early = notice(SELL, 1, 4, 'withdrawn')
    t.show(5, early, 'First notice claims all lots were withdrawn', 'The notice claims no execution before the t=4 cutoff. The fixture keeps it as a claim, not verified book history.', 'terminal_claim_only')
    t.restart(6, 'Journal reopened, reserve intact', 'The saved quote and the first notice survive. Reopening the file does not supply fresh evidence.')
    t.show(6, history(SELL, 1, early, 5), 'Cached history rejected', 'This read was captured at t=5, before reopening. Receiving it at t=6 does not make it fresh.', 'history_not_current_after_open')
    t.show(7, Leg(SELL.scope, replace(FIRST, verified_stop=None)), 'Late execution arrives without stop proof', 'The fill report refers to t=2, not t=7. It joins the saved price but its original protective stop is unverified, so all 0.04 lots stay reserved.', 'priced_leg_needs_original_stop')
    t.show(8, Leg(SELL.scope, FIRST), 'The same leg is confirmed', 'With the exact original stop, 0.01 lots move from reserved to confirmed. The entry fee is $0.03. The remaining 0.03 lots are still reserved.', 'deal_booked_once')
    t.show(9, history(SELL, 2, early, 9), 'A fresh but flat snapshot is refused', 'The snapshot is current but omits the known deal. A newer timestamp cannot erase a confirmed fill.', 'history_does_not_join_book')
    corrected = notice(SELL, 2, 4, 'withdrawn', (FIRST,))
    t.show(10, corrected, 'Corrected terminal notice arrives', 'It now accounts for the filled 0.01 lots and the unfilled 0.03 lots. A separate, complete history read is still required.', 'terminal_claim_only')
    t.show(11, history(SELL, 3, corrected, 11, (FIRST,)), 'Verified history releases only the remainder', 'The current read covers the cutoff and matches the deal, position, and stop. The 0.03 lots are withdrawn. The 0.01-lot position and its $0.92 modeled margin remain.', 'terminal_verified')
    t.show(12, Leg(SELL.scope, FIRST), 'Replayed deal is not rebooked', 'The confirmed volume and the entry fee are unchanged.', 'deal_already_booked')
    t.restart(15, 'Second restart keeps the fill, not fresh proof', 'The prior withdrawal and the booked position still reconcile as historical records. The restarted session does not have fresh history.')
    return t.data


def _gap(path):
    t = Story(path, 'gap', 'Missing execution quote',
              'A price in a late fill report is not a substitute for the quote that was missing when the order was eligible.', GAP)
    t.show(2, Cue('clock'), 'No quote in the eligible second', 'This market order is eligible only at t=2. The fixture stores no execution price.', 'clock_only')
    expired = notice(GAP, 1, 3, 'expired')
    t.show(4, expired, 'Expiry reported; reserve stays', 'The report claims no deals. Expiry and the notice do not settle the position or quantity by themselves.', 'terminal_claim_only')
    t.restart(5, 'Reopen does not fill the gap', 'The reserve is unchanged. Replaying saved observations cannot create a missing quote.')
    t.show(6, Leg(GAP.scope, deal(GAP, 2, 108_070)), 'Same-order report lacks a saved price', 'The price and position cannot be joined to an observation at t=2. Keep the full reservation and flag the discrepancy instead of booking or assuming it is flat.', 'execution_without_saved_quote')
    t.show(7, history(GAP, 1, expired, 7), 'Flat history cannot clear the review hold', 'Even a fresh read cannot automatically resolve the contradictory evidence. No exposure is invented or released.', 'review_hold')
    return t.data


def _dispute(path):
    t = Story(path, 'dispute', 'Late conflict after release',
              'Two supplied records initially agree there was no fill. A later same-order report contradicts that conclusion; the fixture must stop treating the unconfirmed remainder as released.', EXPIRY)
    t.show(7, LAST_QUOTE, 'Last eligible quote saved', 'The buy limit can price one step at 108056 in the final eligible second, but no deal is known yet.', 'pricing_evidence_saved_only')
    expired = notice(EXPIRY, 1, 8, 'expired')
    t.show(8, expired, 'Expiry notice claims zero fills', 'The pricing window excludes t=8. The notice itself changes nothing in the ledger.', 'terminal_claim_only')
    t.show(9, history(EXPIRY, 1, expired, 9), 'Two records initially agree', 'The current, complete zero-fill read joins the expiry notice. The fixture verifies that all 0.04 lots were withdrawn based on the evidence available so far.', 'terminal_verified')
    t.show(10, Leg(EXPIRY.scope, deal(EXPIRY, 7, 108_056)), 'Late evidence contradicts the released state', 'The new report refers to the old order and a priced second. The release is no longer trusted. The fixture restores the 0.04-lot reserve for review and books no disputed fee.', 'new_deal_after_verified_withdrawal')
    t.restart(12, 'Review hold survives reopening', 'The disputed release stays blocked. Restarting cannot erase the late report or make the old zero-fill evidence current.')
    return t.data


def walkthroughs():
    with TemporaryDirectory(prefix='tickframe-entry-history-') as tmp:
        work = Path(tmp)
        return [_late(work / 'late.json'), _gap(work / 'gap.json'), _dispute(work / 'dispute.json')]
