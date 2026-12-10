"""Three offline trailing branches on the verified D-033/D-034 sell residual; nothing is sent."""

from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

from EA.Tests.OfflinePairedOrders.book import Mark
from EA.Tests.OfflinePositionContinuity.cases import SCOPE, SELL
from EA.Tests.OfflineStopRecovery.book import Event as StopEvent, Receipt
from EA.Tests.OfflineStopRecovery.cases import (
    FIRST, NOMINAL, ORIGINAL, account as stop_account, origin_source, quote as stop_quote, stop as stop_read,
)
from EA.Tests.OfflineStopRecovery.journal import StopJournal
from EA.Tests.OfflineTrailingStop.book import Event
from EA.Tests.OfflineTrailingStop.journal import REOPENED, Source, TrailJournal
from EA.Tests.OfflineTrailingStop.policy import TrailPolicy

# Derived request IDs continue above the anchor's applied 971.
FIRST_TRAIL = 972
SECOND_TRAIL = 973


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


def quote(at, *, bid, ask):
    return stop_quote(at, bid=bid, ask=ask)


def stop(revision, at, price, applied_id, *, volume_e6=20_000, complete=True):
    return stop_read(revision, at, price, applied_id, volume_e6=volume_e6, complete=complete)


def receipt_for(request_id, target):
    return Receipt(SELL.key, request_id, target)


class Story:
    def __init__(self, path, anchor, policy=TrailPolicy()):
        self.j = TrailJournal.create(path, anchor, policy)
        self.frames = []

    def take(self, at, data, expected):
        code = self.j.observe(Event(at, data))
        if code != expected:
            raise RuntimeError(f'Trailing fixture t={at}: {code} != {expected}.')
        return self.j.review()

    def frame(self, title, detail, code):
        self.frames.append(dict(title=title, detail=detail, code=code,
                                rev=self.j.head.revision, view=self.j.review()))

    def show(self, at, data, expected, title, detail):
        self.take(at, data, expected)
        self.frame(title, detail, expected)
        return self.j.review()

    def reopen(self, at, title, detail):
        self.j = TrailJournal.reopen(self.j.path, self.j.source, self.j.head, at)
        self.frame(title, detail, REOPENED)


def opening(detail):
    return ('Verified residual, stop 108074', detail, 'd034_anchor_verified')


def trail_tightens(path, anchor):
    s = Story(path, anchor)
    title, detail, code = opening(
        'The read-only D-034 prefix confirms the sell stop at 108074 on 0.02 lots, with the account and equity '
        'joined. The trailing rule starts here. It can only suggest a price; the confirmed stop is unchanged.')
    s.frame(title, detail, code)
    s.show(18, quote(18, bid=108_056, ask=108_060), 'trail_proposed',
           'A favorable tick suggests the break-even stop',
           'The ask fell to 108060, so the adaptive four-point distance suggests 108064 — exactly this fixture’s '
           'after-cost break-even. That became proposal 972. The confirmed stop is still 108074 and the modeled '
           'loss is still $0.20.')
    s.show(18, receipt_for(FIRST_TRAIL, 108_064), 'receipt_not_applied',
           'The receipt proves delivery, not protection',
           'A matching receipt for 108064 changes nothing: no stop, fee, cash, volume or margin moves, and the '
           'whole-account join is now stale.')
    s.take(19, quote(19, bid=108_050, ask=108_054), 'executable_quote_observed')
    s.frame('Price keeps falling but proposals never stack',
            'The ask is now 108054 and the adaptive distance has grown to seven points, but a proposal is already '
            'unresolved. The rule holds instead of queueing a second request.', 'executable_quote_observed')
    s.reopen(20, 'Restart keeps the pending trail, not its freshness',
             'Proposal 972 and the historical 108074 survive; the quote, stop, account and equity proof do not. '
             'With protection unverified the projection reverts to the conservative $0.92 original-stop estimate.')
    s.take(21, quote(21, bid=108_050, ask=108_054), 'executable_quote_observed')
    s.frame('A fresh quote alone still does not apply the trail',
            'The same favorable price is observed again after reopening. It refreshes the quote, but the pending '
            'target 108064 remains unproven and the fallback estimate stands.', 'executable_quote_observed')
    s.show(21, stop(3, 21, 108_064, FIRST_TRAIL), 'tightened_stop_verified',
           'Only a verified read moves the confirmed stop',
           'A complete current snapshot of the 0.02-lot residual reports 108064 under applied ID 972, with a '
           'separately observed same-second quote. Now the stop record moves and the modeled residual loss is $0.00.')
    s.take(21, Mark(SCOPE, 3, 21, 10_000), 'equity_mark_observed')
    s.show(21, stop_account(3, 21, 108_064), 'account_read_joined',
           'The whole account rejoins at the trailed stop',
           'Both tickets, the close history and the carried rows match the newly confirmed stop. Equity is a '
           'separate read. No entry is evaluated and no candidate is booked.')
    s.show(22, quote(22, bid=108_044, ask=108_048), 'trail_proposed',
           'The trail follows into modeled profit',
           'A wider recent range adapts the distance to ten points, suggesting 108058 as proposal 973. The '
           'confirmed stop stays 108064 until that target is separately verified.')
    s.take(23, quote(23, bid=108_044, ask=108_048), 'executable_quote_observed')
    s.show(23, stop(4, 23, 108_058, SECOND_TRAIL), 'tightened_stop_verified',
           'Locked profit is modeled, never credited elsewhere',
           'Verification joins 108058. On this residual the model now shows +$0.12, reported as $0.00 risk: a '
           'locked modeled profit is never a credit against the other ticket, the carried positions or a new entry.')
    return s


def retrace_never_widens(path, anchor):
    s = Story(path, anchor)
    title, detail, code = opening(
        'The same anchor, followed by a favorable move, a retracement and then a quote through the trailed stop. '
        'The high-water stop is the point: nothing here may widen it.')
    s.frame(title, detail, code)
    s.show(18, quote(18, bid=108_056, ask=108_060), 'trail_proposed',
           'The first suggestion is 108064',
           'A four-point distance from the 108060 ask suggests the after-cost break-even as proposal 972.')
    s.take(19, quote(19, bid=108_052, ask=108_056), 'executable_quote_observed')
    s.show(19, stop(3, 19, 108_064, FIRST_TRAIL), 'tightened_stop_verified',
           'The trailed stop is verified one second later',
           'A proposal and its confirmation cannot share a synthetic second. The read at t=19 matches the pending '
           'target, ID and quote, so 108064 becomes the confirmed high-water stop.')
    s.show(20, quote(20, bid=108_058, ask=108_062), 'executable_quote_observed',
           'A retracement suggests a wider stop and is refused',
           'Price climbs back to a 108062 ask. The adaptive rule computes 108069, which is worse than the '
           'confirmed 108064, so it holds as a widening refusal. The confirmed stop and the record are untouched.')
    s.show(21, quote(21, bid=108_064, ask=108_068), 'quote_reached_last_stop',
           'A quote through the trailed stop infers no fill',
           'A sell stop is tested against the ask, and 108068 is above 108064. No exit, release, fee or P/L is '
           'inferred; the 0.02 lots stay open and protection simply needs fresh proof again.')
    s.show(22, quote(22, bid=108_054, ask=108_058), 'executable_quote_observed',
           'A rebound restores nothing and still cannot widen',
           'The ask is back below the stop, but the crossed outcome stays unknown and the stop is not current. '
           'The suggestion is again refused as a widening, and the fallback estimate is unchanged.')
    s.take(23, quote(23, bid=108_054, ask=108_058), 'executable_quote_observed')
    s.show(23, stop(4, 23, 108_064, FIRST_TRAIL), 'known_stop_verified',
           'Re-proof restores the same stop, not a new one',
           'A current read of 108064 under the already applied ID 972 rejoins the high-water stop. It does not '
           'create a second improvement, and it does not prove what happened during the crossing.')
    return s


def churn_and_adaptive_distance(path, anchor):
    s = Story(path, anchor)
    title, detail, code = opening(
        'The same anchor under small ticks and then a volatile stretch, to show the churn gate and the adaptive '
        'distance. Both are derived from recorded quotes; neither is supplied.')
    s.frame(title, detail, code)
    s.show(18, quote(18, bid=108_065, ask=108_069), 'executable_quote_observed',
           'A one-point gain is suppressed',
           'The 108069 ask suggests 108073, one point better than 108074. That is below the two-point minimum '
           'gain, so no proposal is created and no request ID is consumed.')
    s.show(19, quote(19, bid=108_063, ask=108_067), 'trail_proposed',
           'Two points clears the gate',
           'The distance adapts to five points and the target 108072 is two points better, so proposal 972 is '
           'derived. Modeled loss on the residual would fall from $0.20 to $0.16 once verified.')
    s.take(20, quote(20, bid=108_050, ask=108_072), 'executable_quote_observed')
    s.frame('A volatile stretch widens the distance, not the stop',
            'A 22-point bar moves the recent range and the adaptive distance to six points. Because a proposal is '
            'still unresolved the rule holds; adaptivity changes spacing only, and it can never raise a stop.',
            'executable_quote_observed')
    s.take(21, quote(21, bid=108_058, ask=108_062), 'executable_quote_observed')
    s.show(21, stop(3, 21, 108_072, FIRST_TRAIL), 'tightened_stop_verified',
           'The accepted trail is verified',
           'A current read of 108072 under applied ID 972 joins with a same-second quote. The confirmed stop is '
           'now 108072 and the modeled residual loss is $0.16, still short of the $0.00 break-even at 108064.')
    s.show(22, quote(22, bid=108_056, ask=108_060), 'trail_proposed',
           'The next suggestion keeps the wider spacing',
            'With the recent range still wide the distance stays at ten points, suggesting 108070 as proposal 973. '
            'It is only two points better, exactly at the churn gate, and it is still unverified.')
    return s


def scenarios():
    with TemporaryDirectory(prefix='tickframe-trailing-stop-') as directory:
        root = Path(directory)
        anchor, _ = source(root)
        first = trail_tightens(root / 'tighten.json', anchor)
        second = retrace_never_widens(root / 'retrace.json', anchor)
        third = churn_and_adaptive_distance(root / 'churn.json', anchor)
        return [
            dict(key='tighten', label='Trail tightens, proof required', frames=first.frames),
            dict(key='retrace', label='Retrace never widens', frames=second.frames),
            dict(key='churn', label='Churn gate and adaptive distance', frames=third.frames),
        ]


def payload():
    return dict(cases=scenarios(), policy=asdict(TrailPolicy()))
