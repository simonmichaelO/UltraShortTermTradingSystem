"""Three branches on the same synthetic D-033 residual; no broker data or execution."""

from dataclasses import asdict, replace
from pathlib import Path
from tempfile import TemporaryDirectory

from EA.Tests.OfflinePairedOrders.book import Mark
from EA.Tests.OfflinePositionContinuity.cases import EXIT1, EXIT2, SCOPE, SEED, SELL, close_read, settle_buy, start, whole_read
from EA.Tests.OfflineStopRecovery.book import CANDIDATE, Event, Market, Proposal, Receipt, StopRead
from EA.Tests.OfflineStopRecovery.journal import REOPENED, Source, StopJournal

ORIGINAL = 108_110
NOMINAL = 108_074
AFTER_COST = 108_064
FIRST = Proposal(SELL.key, 971, ORIGINAL, NOMINAL, 20_000)
SECOND = Proposal(SELL.key, 972, NOMINAL, AFTER_COST, 20_000)


def origin_source(path, *, locked=False):
    story = start(path)
    story.take(12, Mark(SCOPE, 1, 12, 6300 if locked else 10_500), 'equity_observed')
    story.take(12, close_read(4, 12, (EXIT1, EXIT2)), 'close_outcome_joined')
    settle_buy(story)
    if locked:
        story.take(14, Mark(SCOPE, 2, 14, 10_500), 'equity_observed')
    story.take(14, whole_read(1, 14), 'residual_book_joined')
    return Source(path, SEED, story.j.head)


def quote(at, *, bid=108_050, ask=108_054):
    return Market(SCOPE, SELL.key.symbol, at, bid, ask)


def stop(rev, at, price=ORIGINAL, applied_id=0, *, volume_e6=20_000, complete=True):
    return StopRead(SELL.key, rev, at, complete, volume_e6, price, applied_id)


def receipt_for(proposal):
    return Receipt(proposal.key, proposal.request_id, proposal.target_stop)


def account(rev, at, price):
    read = whole_read(rev, at)
    return replace(read, tickets=(replace(read.tickets[0], stop_points=price), read.tickets[1]))


class Story:
    def __init__(self, path, source):
        self.j = StopJournal.create(path, source)
        self.frames = []

    def take(self, at, data, want):
        code = self.j.observe(Event(at, data))
        if code != want:
            raise RuntimeError(f'Stop fixture t={at}: {code} != {want}.')

    def frame(self, title, detail, code):
        self.frames.append(dict(title=title, detail=detail, code=code, rev=self.j.head.revision, view=self.j.review()))

    def show(self, at, data, want, title, detail):
        self.take(at, data, want)
        self.frame(title, detail, want)

    def reopen(self, at, title, detail):
        self.j = StopJournal.reopen(self.j.path, self.j.source, self.j.head, at)
        self.frame(title, detail, REOPENED)


def ready(path, source):
    s = Story(path, source)
    s.frame('Two residual tickets, one stop under review',
            'The verified position file includes 0.02 lots of the sell still open, plus the separate buy. Its prices and fees are historical here; no new session proof is implied.', 'position_origin_bound')
    s.take(15, quote(15), 'executable_quote_observed')
    s.take(15, stop(1, 15), 'known_stop_verified')
    s.take(15, Mark(SCOPE, 1, 15, 10_000), 'equity_mark_observed')
    s.show(15, account(1, 15, ORIGINAL), 'account_read_joined', 'Original stop verified at 108110',
           'The sell contributes $0.92 of modeled loss. Including the hypothetical entry, the aggregate projection is $40.46 against the $40.00 cap.')
    s.show(16, FIRST, 'proposal_not_applied', 'Entry-price stop proposed, not applied',
           'The quote’s ask is below the proposed sell stop. This scoped proposal is still only a recorded observation; the original stop counts until a position read joins.')
    s.show(16, receipt_for(FIRST), 'receipt_not_applied', 'Receipt does not tighten the stop',
           'The receipt matches the proposal ID. It is not a working stop, and it cannot lower accounted exposure.')
    s.take(17, quote(17), 'executable_quote_observed')
    s.show(17, stop(2, 17, NOMINAL, FIRST.request_id), 'tightened_stop_verified', 'Entry price still leaves $0.20 modeled loss',
           'The new read confirms 108074. Entry and modeled exit fees plus the buffer still apply to the open 0.02 lots. The whole-account read must now be refreshed.')
    s.take(18, SECOND, 'proposal_not_applied')
    s.show(18, receipt_for(SECOND), 'receipt_not_applied', 'After-cost stop is still pending',
           'The new proposal is 108064, ten points below the sell entry. Its receipt adds no proof. The last verified stop is still 108074.')
    s.reopen(19, 'Restart restores the record, not proof',
             'Both the last verified stop and the pending proposal survived. The earlier stop cannot be treated as current, and the candidate stays blocked.')
    s.show(20, stop(3, 18, AFTER_COST, SECOND.request_id), 'stop_read_not_current_complete', 'Late capture cannot confirm the pending stop',
           'Even a higher revision does not make a capture from before the restart current. No stop, fill or fee is changed.')
    s.take(21, quote(21), 'executable_quote_observed')
    s.show(21, stop(4, 21, AFTER_COST, SECOND.request_id), 'tightened_stop_verified', 'Fresh read joins the after-cost stop',
           'The exact ticket, remaining size, proposal ID and current quote agree. The projected net on the sell residual is $0.00 under this fixed model, not a fill or guarantee.')
    s.take(21, Mark(SCOPE, 2, 21, 10_000), 'equity_mark_observed')
    s.show(21, account(2, 21, AFTER_COST), 'account_read_joined', 'Current stop, whole account and equity agree',
           'The sell risk estimate drops to $0.00, but margin, the buy’s risk and the earlier realized loss are unchanged. The candidate fits the offline review only.')
    return s


def scenarios():
    with TemporaryDirectory(prefix='tickframe-stop-recovery-') as tmp:
        p = Path(tmp)
        source = origin_source(p / 'position-prefix.json')
        main, wide, gap = (ready(p / f'{name}.json', source) for name in ('main', 'wide', 'gap'))
        wide.frames = wide.frames[-1:]
        wide.take(22, quote(22), 'executable_quote_observed')
        wide.show(22, stop(5, 22, 108_124, SECOND.request_id), 'reported_stop_moved_back', 'Reported wider stop does not overwrite the record',
                  'The 108124 report would undo the improvement. Keep 108064 as last confirmed, mark protection unverified, and include the larger $1.20 estimate while review stays blocked.')
        wide.reopen(23, 'A restart keeps the wider-risk hold',
                    'The historical high-water stop and the contradictory report are separate. Reopening does not accept the worse stop or release budget.')
        wide.take(24, quote(24), 'executable_quote_observed')
        wide.take(24, stop(6, 24, AFTER_COST, SECOND.request_id), 'known_stop_verified')
        wide.take(24, Mark(SCOPE, 3, 24, 10_000), 'equity_mark_observed')
        wide.show(24, account(3, 24, AFTER_COST), 'account_read_joined', 'New proof rejoins the confirmed stop',
                  'Re-verification needs an exact current stop and account read. No amendment was sent, and no profit was booked.')

        gap.frames = gap.frames[-1:]
        gap.show(22, quote(22, bid=108_060, ask=108_068), 'quote_reached_last_stop', 'The ask crosses the sell stop',
                 'The bid is still below the stop, but closing a sell depends on the ask. No exit is inferred. The open volume, realized P/L and fees are unchanged; protection needs fresh proof.')
        gap.show(23, quote(23), 'executable_quote_observed', 'Price rebound does not restore proof',
                 'A quote back below the stop does not establish what happened in the gap. The residual stays on the book and the candidate stays blocked.')
        gap.show(23, stop(5, 23, None, SECOND.request_id), 'residual_stop_unconfirmed', 'A missing stop is not zero risk',
                 'The size still agrees but the stop is absent. The displayed fallback is the original modeled loss, not a bound on a potentially unprotected position.')
        return [dict(key='restart', label='Tighten across restart', frames=main.frames),
                dict(key='wider', label='Wider stop reported', frames=wide.frames),
                dict(key='gap', label='Quote gap and missing stop', frames=gap.frames)]


def payload():
    return dict(cases=scenarios(), candidate=asdict(CANDIDATE))
