"""Fixed account, two opposite orders, and three branches of synthetic evidence."""

from dataclasses import asdict, replace
from pathlib import Path
from tempfile import TemporaryDirectory

from EA.Tests.OfflineEntryHistory.cases import deal, history, notice
from EA.Tests.OfflineEntryHistory.model import Cue, Leg, Seed
from EA.Tests.OfflineExecutionLab.cases import BUY_LIMIT, SELL_LIMIT, START
from EA.Tests.OfflineExecutionLab.lifecycle import Quote, Risk
from EA.Tests.OfflinePairedOrders.book import AccountRead, Mark, Observation, OnOrder, OrderFacts, PairSeed
from EA.Tests.OfflinePairedOrders.journal import PairJournal
from EA.Tests.OfflineWorkbench.portfolio_case import CANDIDATE, RiskRow

SCOPE = 'fixture-paired-orders'
A = Seed(SCOPE, SELL_LIMIT, START, Risk(starting_cash_cents=8000))
B = Seed(SCOPE, replace(BUY_LIMIT, order_id=814, ticket_id=824), START, Risk(starting_cash_cents=8000))
CARRY = (RiskRow('position', 401, 'BTCUSD', 'buy', 10_000, 1700, 1900),
         RiskRow('position', 402, 'XAUUSD', 'buy', 20_000, 1182, 2824))
SEED = PairSeed(SCOPE, (A, B), CARRY, 10_000, 8000)
SELL_QUOTE = Quote(2, 108_075, 108_079, 1, 1)
BUY_QUOTE = Quote(4, 108_050, 108_055, 1, 2)
SELL_LEG = deal(A, 2, 108_074, deal_id=931)
BUY_LEG = deal(B, 4, 108_056, deal_id=932, steps=2)
SELL_END = notice(A, 1, 4, 'withdrawn', (SELL_LEG,))
BUY_EARLY = notice(B, 1, 8, 'expired')
BUY_END = notice(B, 2, 8, 'expired', (BUY_LEG,))
SELL_FACTS = OrderFacts(A.key, 1, 0, 3, (931,), 108_110)
BUY_FACTS = OrderFacts(B.key, 2, 0, 2, (932,), 108_030)


def scoped(seed, payload):
    return OnOrder(seed.key, payload)


def leg(seed, d):
    return scoped(seed, Leg(seed.scope, d))


def account_read(rev, at, orders=(SELL_FACTS, BUY_FACTS), *, complete=True, carry=CARRY):
    return AccountRead(SCOPE, rev, at, complete, orders, carry)


class Story:
    def __init__(self, path):
        self.journal = PairJournal.create(path, SEED)
        self.frames = []
        self.frame('Two reservations, no netting', 'Both 0.04-lot orders count. Opposite tickets do not offset each other, and the two other fixture positions still count toward the account caps.', 'pair_reserved')

    def frame(self, title, note, code):
        self.frames.append(dict(title=title, note=note, code=code, revision=self.journal.head.revision,
                                review=self.journal.review(CANDIDATE)))

    def take(self, at, data, expected):
        code = self.journal.observe(Observation(at, data))
        if code != expected:
            raise RuntimeError(f'Paired example at {at}: expected {expected}, got {code}.')
        return code

    def event(self, at, data, title, note, expected):
        self.frame(title, note, self.take(at, data, expected))

    def reopen(self, at, title, note):
        self.journal = PairJournal.reopen(self.journal.path, SEED, self.journal.head, at)
        self.frame(title, note, 'pair_reopened_without_fresh_proof')

    def story(self, key, label, description, *, start=0):
        return dict(key=key, label=label, description=description, frames=self.frames[start:])


def start_ready(path):
    s = Story(path)
    s.take(2, SELL_QUOTE, 'shared_quote_saved')
    s.take(3, replace(SELL_QUOTE, second=3), 'shared_quote_saved')
    s.take(3, scoped(A, Cue('cancel_request')), 'cancel_request_recorded')
    s.event(3, scoped(A, Cue('cancel_receipt')), 'Sell cancellation receipt only',
            'The sell order has a saved price. Its cancellation receipt changes neither reservation.', 'cancel_receipt_only')
    s.event(4, BUY_QUOTE, 'Buy price saved separately',
            'The t=4 quote supports the buy order. A saved price is not proof that either order filled.', 'shared_quote_saved')
    s.take(5, leg(A, SELL_LEG), 'deal_booked_once')
    s.event(5, scoped(A, SELL_END), 'Sell fill confirmed; withdrawal still a claim',
            'One sell step is confirmed at the t=2 price. Both the unfilled sell remainder and the entire buy order still use budget.', 'terminal_claim_only')
    s.event(6, scoped(A, history(A, 1, SELL_END, 6, (SELL_LEG,))), 'Sell remainder released; buy reserve untouched',
            'The sell history releases 0.03 lots, not the buy order’s 0.04 lots. The confirmed 0.01-lot sell position remains on the book.', 'terminal_verified')
    s.event(7, account_read(1, 7, (SELL_FACTS,)), 'Incomplete account read refused',
            'The read lists the sell order but omits the buy order. Neither matching one order nor leaving the other out is proof of a complete book.', 'account_read_does_not_join_both')
    s.reopen(8, 'One restart restores both orders',
             'The sell fill, its fee and its withdrawal survive. The buy reserve stays in place. Validating the file does not make either order’s history current.')
    s.event(9, scoped(B, BUY_EARLY), 'Buy expiry notice is not a release',
            'The notice claims no fills. The buy pricing window ended at t=8, but no matching full history has established the outcome.', 'terminal_claim_only')
    s.event(10, leg(B, replace(BUY_LEG, verified_stop=None)), 'A late buy report has no stop proof',
            'The report points to the saved t=4 price; the entire buy reserve stays until the exact original protective stop joins.', 'priced_leg_needs_original_stop')
    s.event(11, leg(B, BUY_LEG), 'The two buy steps are confirmed',
            'The buy position adds 0.02 lots, while 0.02 lots remain reserved. The sell position and prior sell withdrawal do not change.', 'deal_booked_once')
    s.event(12, scoped(B, history(B, 1, BUY_EARLY, 12)), 'Flat buy history refused',
            'This read omits the confirmed buy deal. The account still counts both positions and the unresolved buy remainder.', 'history_does_not_join_book')
    s.take(12, scoped(A, history(A, 2, SELL_END, 12, (SELL_LEG,))), 'verified_history_refreshed')
    s.event(12, scoped(B, BUY_END), 'Buy notice corrected; sell evidence refreshed',
            'The corrected notice now accounts for the buy fill. Both orders still require their own matching evidence.', 'terminal_claim_only')
    s.event(13, scoped(B, history(B, 2, BUY_END, 13, (BUY_LEG,))), 'Both orders reconcile, but the account read is missing',
            'The buy remainder is released. The numbers now fit exactly, but a complete account read and a current equity mark are still missing.', 'terminal_verified')
    s.take(14, Mark(SCOPE, 1, 14, 10_000), 'equity_observed')
    s.event(14, account_read(2, 14), 'Both orders match the complete account read',
            'At $100 fictional equity the proposed entry lands exactly at $40 modeled aggregate loss and $70 projected margin. It is only a review; no candidate is booked.', 'paired_account_read_verified')
    return s


def walkthroughs():
    with TemporaryDirectory(prefix='tickframe-paired-orders-') as temp:
        path = Path(temp)
        main = start_ready(path / 'pair.json')
        recall = start_ready(path / 'recall.json')
        start = len(recall.frames) - 1
        late = deal(A, 3, 108_074, deal_id=933)
        recall.event(15, leg(A, late), 'Late sell conflict restores only the sell remainder',
                     'The new report contradicts the earlier sell withdrawal. Restore the sell order’s 0.03-lot reserve; the buy’s verified 0.02-lot withdrawal and both booked positions remain.',
                     'new_deal_after_verified_withdrawal')
        recall.reopen(16, 'Disputed sell reserve survives restart',
                      'The sell review hold is durable in this fixture. Nothing rebooks a fee, erases the buy outcome, or permits a candidate.')
        day = start_ready(path / 'day.json')
        day_start = len(day.frames) - 1
        day.event(15, Mark(SCOPE, 2, 15, 6000), 'Exact 40% day drawdown blocks the candidate',
                  'The independent mark falls from $100 to $60. Both orders remain reconciled; the account lock affects only the hypothetical candidate.', 'equity_observed')
        day.reopen(16, 'The day lock survives the same-day restart',
                   'Portfolio quantities and the drawdown lock are recovered together. The reopened session has not verified fresh evidence.')
        day.take(17, scoped(A, history(A, 3, SELL_END, 17, (SELL_LEG,))), 'verified_history_refreshed')
        day.take(17, scoped(B, history(B, 3, BUY_END, 17, (BUY_LEG,))), 'verified_history_refreshed')
        day.take(17, Mark(SCOPE, 3, 17, 10_000), 'equity_observed')
        day.event(17, account_read(3, 17), 'Rebound and fresh evidence cannot clear the day lock',
                  'Equity returns to $100 and all proof is fresh. The caps fit again, but the day lock still blocks the candidate. No daily reset is modeled here.', 'paired_account_read_verified')
        return [main.story('pair', 'Two orders across restart', 'Follow a sell withdrawal and a delayed buy fill. The two intents share a clock and a journal, not a reserve or a proof.'),
                recall.story('recall', 'Late conflict', 'Start from the verified pair. A new report disputes only the sell withdrawal.', start=start),
                day.story('day', 'Same-day drawdown', 'Once the pair reconciles, a separate equity mark can still block the candidate.', start=day_start)]


def payload():
    return dict(cases=walkthroughs(), candidate=asdict(CANDIDATE), carry=[asdict(row) for row in CARRY])
