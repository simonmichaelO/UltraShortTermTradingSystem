"""Separate synthetic tape: partial close of a confirmed sell while an unrelated buy is still reserved."""

from dataclasses import asdict, replace
from pathlib import Path
from tempfile import TemporaryDirectory

from EA.Tests.OfflineEntryHistory.cases import deal, history, notice
from EA.Tests.OfflineEntryHistory.model import Cue, Seed
from EA.Tests.OfflinePairedOrders.book import Mark, PairSeed
from EA.Tests.OfflinePairedOrders.cases import A, B, BUY_QUOTE, CARRY, SELL_QUOTE, leg, scoped
from EA.Tests.OfflinePartialClose.close_ledger import CloseProof, Deal
from EA.Tests.OfflinePositionContinuity.book import CloseFacts, CloseObserved, Event, TicketFacts, WholeRead, close_scope
from EA.Tests.OfflinePositionContinuity.journal import ContinuityJournal, REOPENED
from EA.Tests.OfflineWorkbench.portfolio_case import CANDIDATE

SCOPE = 'fixture-position-continuity'
SELL = Seed(SCOPE, replace(A.plan, steps=5), A.starting_quote, A.risk)
BUY = replace(B, scope=SCOPE)
SEED = PairSeed(SCOPE, (SELL, BUY), CARRY, 10_500, 8_000)
S_IN = deal(SELL, 2, 108_074, steps=4, deal_id=941)
B_IN = deal(BUY, 4, 108_056, steps=2, deal_id=942)
S_END = notice(SELL, 1, 4, 'withdrawn', (S_IN,))
B_END = notice(BUY, 1, 8, 'expired', (B_IN,))
CLOSE = CloseObserved(SELL.key, S_IN.deal_id, 951, 20_000)
EXIT1 = Deal(961, CLOSE.close_id, SELL.key.ticket_id, 8, 10_000, 108_057, 3)
EXIT2 = Deal(962, CLOSE.close_id, SELL.key.ticket_id, 11, 10_000, 108_087, 3)


def close_read(rev, captured, deals=(), *, stop=True, plan=CLOSE, terminal=None, withdrawn=0):
    closed = sum(d.volume_e6 for d in deals)
    working = plan.volume_e6 - closed - withdrawn
    held = 40_000 - closed
    return CloseProof(close_scope(SELL.key), SELL.key.symbol, SELL.key.ticket_id, plan.close_id,
                      rev, captured, True, working == 0 if terminal is None else terminal, working, withdrawn, held,
                      stop and held > 0, SELL.plan.stop if stop and held > 0 else None, deals)


def whole_read(rev, at, *, stop=True, sell_open=20_000):
    fields = (TicketFacts(SELL.key, 40_000, 0, 10_000, (941,), sell_open, 20_000,
                          SELL.plan.stop if stop else None),
              TicketFacts(BUY.key, 20_000, 0, 20_000, (942,), 20_000, 0, BUY.plan.stop))
    close = CloseFacts(CLOSE.close_id, 20_000, 0, 0, (961, 962))
    return WholeRead(SCOPE, rev, at, True, fields, close, CARRY)


class Story:
    def __init__(self, path):
        self.j = ContinuityJournal.create(path, SEED)
        self.frames = []

    def take(self, at, data, expected):
        code = self.j.observe(Event(at, data))
        if code != expected:
            raise RuntimeError(f'Continuity at {at}: {code} != {expected}.')

    def frame(self, title, note, code):
        self.frames.append(dict(title=title, note=note, code=code, revision=self.j.head.revision, view=self.j.review(CANDIDATE)))

    def show(self, at, data, expected, title, note):
        self.take(at, data, expected)
        self.frame(title, note, expected)

    def reopen(self, at, title, note):
        self.j = ContinuityJournal.reopen(self.j.path, SEED, self.j.head, at)
        self.frame(title, note, REOPENED)


def start(path):
    s = Story(path)
    s.frame('Both entry reservations count', 'This tape starts with a 0.05-lot sell order and a 0.04-lot buy order. BTCUSD and XAUUSD also use part of the account budget.', 'entry_reserves_held')
    s.take(2, replace(SELL_QUOTE, depth_steps=4), 'shared_quote_saved')
    s.take(3, replace(SELL_QUOTE, second=3), 'shared_quote_saved')
    s.take(3, scoped(SELL, Cue('cancel_request')), 'cancel_request_recorded')
    s.take(4, BUY_QUOTE, 'shared_quote_saved')
    s.take(5, leg(SELL, S_IN), 'deal_booked_once')
    s.show(5, scoped(SELL, S_END), 'terminal_claim_only', 'Sell fill confirmed; remainder still reserved',
           'The sell’s 0.04-lot protected fill is booked. Its 0.01-lot entry remainder still counts until the withdrawal joins history.')
    s.show(6, scoped(SELL, history(SELL, 1, S_END, 6, (S_IN,))), 'terminal_verified', 'Sell entry reconciled',
           'The sell’s 0.01-lot entry remainder is withdrawn. Its 0.04-lot open position and the buy’s 0.04-lot reserve still count in full.')
    s.show(7, CLOSE, 'observed_close_linked', 'Observed close linked to the sell ticket',
           'The observed 0.02-lot close is tied to the confirmed sell deal and its original stop. The position has not shrunk; this is not a request to send a close.')
    s.show(8, replace(close_read(1, 8), complete=False), 'close_receipt_only', 'Close receipt changes nothing',
           'The receipt does not establish a fill. The buy reserve and all 0.04 lots of the sell position remain on the book.')
    s.show(9, close_read(2, 9, (EXIT1,)), 'partial_close_joined', 'First close deal: sell open falls to 0.03',
           'One 0.01-lot exit is joined to the sell ticket. The other 0.01 lots of the close are unresolved. The entire buy reserve is unchanged.')
    s.reopen(10, 'Restart keeps the close and the buy reserve',
             'Both entry records and the first close deal survive in one file. The close proof, account read and equity are not current on reopen.')
    s.show(11, close_read(3, 9, (EXIT1,)), 'close_proof_not_current', 'Old capture cannot be made fresh',
           'Raising the revision on a pre-restart read cannot make it current. The first close deal stays booked, and no new quantity or fee is counted.')
    return s


def settle_buy(s):
    s.take(13, leg(BUY, B_IN), 'deal_booked_once')
    s.take(13, scoped(BUY, B_END), 'terminal_claim_only')
    s.take(14, scoped(BUY, history(BUY, 1, B_END, 14, (B_IN,))), 'terminal_verified')


def scenarios():
    with TemporaryDirectory(prefix='tickframe-continuity-') as tmp:
        p = Path(tmp)
        main = start(p / 'main.json')
        main.take(12, Mark(SCOPE, 1, 12, 10_500), 'equity_observed')
        main.show(12, close_read(4, 12, (EXIT1, EXIT2)), 'close_outcome_joined', 'Close finishes; buy reserve still blocks',
                  'Both close deals now join. The sell is 0.02 lots open with its original stop. The 0.04-lot buy reserve still counts even though the projected numbers fit.')
        settle_buy(main)
        main.show(14, whole_read(1, 14, sell_open=40_000), 'residual_book_does_not_join', 'Read repeats the sell’s pre-close position',
                  'Both entries are reconciled, but their historical fills are not current open volume. This read overstates the sell residual and cannot clear the review.')
        main.show(14, whole_read(2, 14), 'residual_book_joined', 'Current residuals join the whole account',
                  'Each ticket now has 0.02 lots open. The sell keeps 0.04 cumulative entry lots and 0.02 cumulative closed lots. The hypothetical candidate is not booked.')

        stop = start(p / 'stop.json')
        stop.frames = stop.frames[-2:-1]
        stop.take(12, Mark(SCOPE, 1, 12, 10_500), 'equity_observed')
        stop.show(12, close_read(4, 12, (EXIT1, EXIT2), stop=False), 'close_outcome_joined', 'Close deals join; residual stop unconfirmed',
                  'The reported close volumes and fees are booked once. The sell’s 0.02-lot remainder stays on the book. Its original stop has not been verified on that remainder.')
        settle_buy(stop)
        stop.show(14, whole_read(1, 14, stop=False), 'residual_book_waits_for_proof', 'Balanced quantities are not protection',
                  'The account read matches the quantities and missing stop. This does not prove protection. The modeled risk is an estimate, not a limit on an unprotected loss.')
        stop.take(15, close_read(5, 15, (EXIT1, EXIT2)), 'close_outcome_joined')
        stop.show(15, whole_read(2, 15), 'residual_book_joined', 'Original stop joins; no fee is counted again',
                  'A current read verifies the original stop. The same exits do not move cash or realized P/L a second time. This is still only a fixture review.')

        dispute = start(p / 'dispute.json')
        dispute.take(12, Mark(SCOPE, 1, 12, 10_500), 'equity_observed')
        dispute.take(12, close_read(4, 12, (EXIT1, EXIT2)), 'close_outcome_joined')
        dispute.frame('Close accounted for; buy reserve intact', 'Both close deals are still on the book. The other order is unresolved.', 'close_outcome_joined')
        dispute.frames = dispute.frames[-1:]
        extra = deal(SELL, 3, 108_074, deal_id=943)
        dispute.show(13, leg(SELL, extra), 'new_deal_after_verified_withdrawal', 'Late sell conflict recalls only its entry remainder',
                     'The sell’s disputed 0.01-lot entry reserve returns, alongside the 0.02-lot open sell. Neither booked close is undone. The 0.04-lot buy reserve is untouched.')
        dispute.reopen(14, 'Both close deals and the sell review hold survive',
                       'The file restores the open and closed volume together. It supplies no fresh proof, and it cannot invent a third execution.')
        return [dict(key='restart', label='Close across restart', frames=main.frames),
                dict(key='protection', label='Missing stop proof', frames=stop.frames),
                dict(key='conflict', label='Late entry conflict', frames=dispute.frames)]


def payload():
    return dict(cases=scenarios(), candidate=asdict(CANDIDATE), carry=[asdict(p) for p in CARRY])
