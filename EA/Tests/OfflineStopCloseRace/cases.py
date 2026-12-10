"""Three offline interleavings of an additional close on the D-033/D-034 sell residual."""

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from EA.Tests.OfflineEntryHistory.model import Cue
from EA.Tests.OfflinePairedOrders.book import Mark
from EA.Tests.OfflinePartialClose.close_ledger import CloseProof, Deal
from EA.Tests.OfflinePositionContinuity.book import CloseObserved, close_scope
from EA.Tests.OfflinePositionContinuity.cases import SCOPE, SELL
from EA.Tests.OfflineStopRecovery.book import Event as StopEvent, Proposal, Receipt
from EA.Tests.OfflineStopRecovery.cases import (
    AFTER_COST, FIRST, NOMINAL, ORIGINAL, account as stop_account, origin_source, quote as stop_quote,
    receipt_for, stop as stop_read,
)
from EA.Tests.OfflineStopRecovery.journal import StopJournal
from EA.Tests.OfflineStopCloseRace.book import Event
from EA.Tests.OfflineStopCloseRace.journal import RaceJournal, Source, REOPENED

PENDING = Proposal(SELL.key, 972, NOMINAL, AFTER_COST, 20_000)
NEW_CLOSE = CloseObserved(SELL.key, 941, 952, 20_000)
NEW_DEAL = Deal(963, 952, SELL.key.ticket_id, 20, 10_000, 108_070, 3)


def source(paths):
    """Build a fresh, verified D-034 stop prefix atop the immutable D-033 partial-close book."""
    position = origin_source(paths / 'position-prefix.json')
    stop_path = paths / 'stop-prefix.json'
    journal = StopJournal.create(stop_path, position)
    rows = (
        StopEvent(15, stop_quote(15)),
        StopEvent(15, stop_read(1, 15, ORIGINAL)),
        StopEvent(15, Mark(SCOPE, 1, 15, 10_000)),
        StopEvent(15, stop_account(1, 15, ORIGINAL)),
        StopEvent(16, FIRST),
        StopEvent(17, stop_quote(17)),
        StopEvent(17, stop_read(2, 17, NOMINAL, FIRST.request_id)),
        StopEvent(17, Mark(SCOPE, 2, 17, 10_000)),
        StopEvent(17, stop_account(2, 17, NOMINAL)),
    )
    expected = ('executable_quote_observed', 'known_stop_verified', 'equity_mark_observed', 'account_read_joined',
                'proposal_not_applied', 'executable_quote_observed', 'tightened_stop_verified',
                'equity_mark_observed', 'account_read_joined')
    for row, want in zip(rows, expected, strict=True):
        code = journal.observe(row)
        if code != want:
            raise RuntimeError(f'D-034 anchor row returned {code}; expected {want}.')
    return Source(position, stop_path, journal.head), journal


def close_proof(revision, captured, *, deals=(NEW_DEAL,), terminal=True, withdrawn=10_000, working=0,
                remaining=10_000, complete=True, stop_confirmed=False, stop_points=None):
    return CloseProof(close_scope(SELL.key), SELL.key.symbol, SELL.key.ticket_id, 952,
                      revision, captured, complete, terminal, working, withdrawn, remaining,
                      stop_confirmed, stop_points, deals)


def exact_close_proof(book, revision, captured, **options):
    """Use the reducer's derived scope, so fixtures bind to the complete original ticket key."""
    d = close_proof(revision, captured, **options)
    return replace(d, scope=book._close.position.scope)


def quote(at, *, bid=108_050, ask=108_054):
    return stop_quote(at, bid=bid, ask=ask)


def stop(revision, at, price=NOMINAL, applied_id=971, *, volume_e6=10_000, complete=True):
    return stop_read(revision, at, price, applied_id, volume_e6=volume_e6, complete=complete)


class Story:
    def __init__(self, path, anchor):
        self.j = RaceJournal.create(path, anchor)
        self.frames = []

    def take(self, at, data, expected):
        code = self.j.observe(Event(at, data))
        if code != expected:
            raise RuntimeError(f'Stop/close fixture t={at}: {code} != {expected}.')
        return self.j.review()

    def frame(self, title, detail, code):
        self.frames.append(dict(title=title, detail=detail, code=code,
                                rev=self.j.head.revision, view=self.j.review()))

    def show(self, at, data, expected, title, detail):
        view = self.take(at, data, expected)
        self.frame(title, detail, expected)
        return view

    def reopen(self, at, title, detail):
        self.j = RaceJournal.reopen(self.j.path, self.j.source, self.j.head, at)
        self.frame(title, detail, REOPENED)


def pending_race(path, anchor):
    s = Story(path, anchor)
    s.frame('Verified starting residual',
            'The read-only D-034 prefix confirms the sell stop at 108074 on 0.02 lots. This new journal begins at that exact head; it does not send a stop or close.',
            'd034_anchor_verified')
    s.take(18, quote(18), 'executable_quote_observed')
    s.show(18, PENDING, 'proposal_not_applied', 'A tighter stop is proposed on 0.02 lots',
           'Proposal 972 is scoped to the 0.02-lot residual. It changes neither the stop record nor fees, cash, open volume or margin.')
    s.show(18, receipt_for(PENDING),
           'receipt_not_applied', 'The receipt is not proof',
           'The matching receipt does not prove that 108064 is applied. The last confirmed stop remains 108074.')
    s.show(19, NEW_CLOSE, 'observed_close_linked', 'A second close is observed before the stop proof',
           'The new 0.02-lot close is linked to the existing ticket. Until deal and position evidence join, all 0.02 lots stay open and the old stop proposal remains pending.')
    s.reopen(20, 'Restart preserves both unresolved records',
             'The close and stop proposal remain separate. Neither old position evidence nor the pre-restart quote is current.')
    stale = exact_close_proof(s.j._book, 1, 19)
    s.show(21, stale, 'close_proof_not_current', 'A pre-restart close capture is rejected',
           'The report says one 0.01-lot exit, but it was captured before reopening. No cash, realized P/L, fee or residual is changed.')
    fresh = exact_close_proof(s.j._book, 2, 21, deals=(replace(NEW_DEAL, at_s=20),))
    s.show(21, fresh, 'close_outcome_joined', 'Fresh close evidence books exactly one deal',
               'The matched 0.01-lot deal reduces the open sell to 0.01. Its other 0.01 was withdrawn; the sub-minimum residual is kept, not rounded away.')
    s.take(22, quote(22), 'executable_quote_observed')
    s.show(22, stop(3, 22, AFTER_COST, 972, volume_e6=10_000), 'proposal_residual_changed',
           'Old proposal cannot move to the smaller residual',
           'Proposal 972 was created for 0.02 lots. Even a fresh report at its target cannot bind that request to the new 0.01-lot residual.')
    s.show(23, stop(4, 23, NOMINAL, 971, volume_e6=20_000), 'residual_quantity_disputed',
                        'A snapshot of the former volume is refused',
                        'A 0.02-lot stop read cannot prove protection on the 0.01 lots now open. Modeled risk falls back to the original-stop estimate.')
    wrong_account = s.j._book._expected_account(1, 23)
    s.show(23, wrong_account, 'account_read_waits_for_stop', 'The whole account still cannot join',
           'All tickets and both close records may be listed, but the unresolved stop proposal and missing current residual stop keep the read blocked.')
    s.take(24, quote(24), 'executable_quote_observed')
    s.show(24, stop(5, 24, NOMINAL, 971, volume_e6=10_000), 'known_stop_verified',
           'The prior applied stop can be re-proved on the smaller size',
           'A current read now confirms 108074 on 0.01 lots. Proposal 972 is still unresolved, so the fallback estimate remains and the account join stays blocked.')
    s.show(24, s.j._book._expected_account(2, 24), 'account_read_waits_for_stop',
           'Fresh protection does not resolve the old proposal',
           'The whole-account snapshot cannot discharge a request created for 0.02 lots. No entry is evaluated.')
    return s


def close_first(path, anchor):
    s = Story(path, anchor)
    s.frame('Verified starting residual',
            'The same independent D-034 head is the starting point. This branch records the close first, then re-proves the stop against the smaller residual.',
            'd034_anchor_verified')
    s.show(18, NEW_CLOSE, 'observed_close_linked', 'The second close is observed',
           'No volume changes yet. The prior stop proof is no longer enough while a close is outstanding.')
    partial = exact_close_proof(s.j._book, 1, 19, terminal=False, withdrawn=0, working=10_000,
                                remaining=10_000, deals=(replace(NEW_DEAL, at_s=19),))
    s.show(19, partial, 'partial_close_joined', 'One deal is known; the close is still in flight',
           'The 0.01-lot confirmed deal is booked once, while the other 0.01 remains unresolved. The open residual and one-step entry-fee allocation are visible, but no stop proof is current.')
    s.reopen(20, 'Restart retains the partial deal, not freshness',
             'The known exit and remaining close quantity survive. Close, stop, whole-account and equity proof must be observed again.')
    terminal = exact_close_proof(s.j._book, 2, 21, terminal=True, withdrawn=10_000, working=0,
                                 remaining=10_000, deals=(replace(NEW_DEAL, at_s=19),))
    s.show(21, terminal, 'close_outcome_joined', 'The unresolved close remainder is verified withdrawn',
           'The 0.01-lot open sell is a verified fragment below the fixture’s 0.02 request minimum. The closed 0.01 and its fee allocation remain booked exactly once.')
    s.take(22, quote(22), 'executable_quote_observed')
    s.show(22, stop(3, 22), 'known_stop_verified', 'The original stop is freshly proved on 0.01 lots',
           'Applied stop 971 is now joined to the exact 0.01 residual and same-second ask. This restores evidence freshness, not a guarantee of execution.')
    s.take(22, Mark(SCOPE, 3, 22, 10_000), 'equity_mark_observed')
    s.show(22, s.j._book._expected_account(1, 22), 'account_read_joined', 'Both tickets and both closes join',
           'The whole-account snapshot matches the 0.01 open residual, all three cumulative exit deals, the other ticket and carried risk. Equity is a separate read.')
    new = Proposal(SELL.key, 973, NOMINAL, AFTER_COST, 10_000)
    s.show(22, new, 'proposal_not_applied', 'A new proposal binds the new size',
           'Only now is a fresh request recorded for exactly 0.01 lots. No order or amendment is sent.')
    s.show(22, Receipt(SELL.key, 973, AFTER_COST), 'receipt_not_applied', 'The new receipt still changes nothing',
           'The last confirmed stop remains 108074 and its modeled residual loss remains 0.10 dollars.')
    s.take(23, quote(23), 'executable_quote_observed')
    s.show(23, stop(4, 23, AFTER_COST, 973), 'tightened_stop_verified', 'After-cost stop joins on the new residual',
           'The exact 0.01-lot residual, applied ID and same-second ask agree. Its modeled net is zero for this slice only; the earlier closed P/L remains unchanged.')
    s.take(23, Mark(SCOPE, 4, 23, 10_000), 'equity_mark_observed')
    s.show(23, s.j._book._expected_account(2, 23), 'account_read_joined', 'Final accounting is joined; the minimum-size veto remains',
           'Cash, realized P/L, fees, both close histories and current stop agree. The confirmed 0.01 fragment remains visible with a grid-review hold.')
    return s


def crossed_stop(path, anchor):
    s = Story(path, anchor)
    s.frame('Verified starting residual',
            'A second close is followed by a quote through the sell stop. Only a separately joined deal can change the quantities.',
            'd034_anchor_verified')
    s.take(18, NEW_CLOSE, 'observed_close_linked')
    proof = exact_close_proof(s.j._book, 1, 20, deals=(replace(NEW_DEAL, at_s=19),))
    s.show(20, proof, 'close_outcome_joined', 'The explicit partial close is booked',
           'The independently joined deal leaves 0.01 lots open. This evidence, not a quote, is what changed the residual.')
    s.show(21, quote(21, bid=108_060, ask=108_080), 'quote_reached_last_stop', 'The ask crosses the historical stop',
           'A sell stop is checked against the ask. The open 0.01 remains on the book; the quote does not imply a stop fill or a second close.')
    s.show(22, quote(22), 'executable_quote_observed', 'A rebound does not restore proof',
               'The quote is back below the stop, but the gap outcome is unknown. The residual, realized amount and fees stay unchanged until fresh position evidence joins.')
    return s


def scenarios():
    with TemporaryDirectory(prefix='tickframe-stop-close-race-') as directory:
        root = Path(directory)
        anchor, _ = source(root)
        first = pending_race(root / 'pending-race.json', anchor)
        second = close_first(root / 'close-first.json', anchor)
        third = crossed_stop(root / 'crossed-stop.json', anchor)
        return [
            dict(key='pending', label='Proposal meets a close', frames=first.frames),
            dict(key='close-first', label='Close first, then re-prove', frames=second.frames),
            dict(key='crossing', label='Crossed stop, outcome unknown', frames=third.frames),
        ]


def payload():
    return dict(cases=scenarios())
