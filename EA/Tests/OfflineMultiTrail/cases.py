"""Three offline multi-position trailing branches on one verified account; nothing is sent.

Both parents stay read-only: the D-033 position prefix and the D-034 stop prefix are rebuilt by
`EA.Tests.OfflineTrailingStop.cases.source`, then re-read here to derive BOTH residuals. Leg 0 is
the D-034 sell residual (#823, entry 108074); leg 1 is the separate protected buy ticket (#824,
entry 108056, stop 108030). One EURUSD quote stream serves both, on opposite executable sides.
"""

from pathlib import Path
from tempfile import TemporaryDirectory

from EA.Tests.OfflineMultiTrail.book import REOPENED
from EA.Tests.OfflineMultiTrail.journal import MultiTrailJournal, consolidated
from EA.Tests.OfflinePositionContinuity.cases import BUY, SCOPE, SELL, whole_read
from EA.Tests.OfflinePairedOrders.book import Mark
from EA.Tests.OfflineStopRecovery.book import Event, Market, Receipt, StopRead
from EA.Tests.OfflineTrailingStop.cases import source as stop_source
from EA.Tests.OfflineTrailingStop.policy import TrailPolicy

# Derived request IDs continue above the inherited anchor's applied 971, account-wide.
FIRST_A = 972
FIRST_B = 973
SECOND_A = 974
OPENING = 'pair_anchor_verified'


def source(paths: Path):
    """Rebuild the read-only D-033 + D-034 prefixes this slice is anchored to."""
    return stop_source(paths)


def quote(at, *, bid, ask):
    return Market(SCOPE, SELL.key.symbol, at, bid, ask)


def sell_stop(revision, at, price, applied_id):
    return StopRead(SELL.key, revision, at, True, 20_000, price, applied_id)


def buy_stop(revision, at, price, applied_id):
    return StopRead(BUY.key, revision, at, True, 20_000, price, applied_id)


def receipt_for(key, request_id, target):
    return Receipt(key, request_id, target)


class Story:
    def __init__(self, path, anchor, policy=TrailPolicy()):
        self.j = MultiTrailJournal.create(path, anchor, policy)
        self.frames = []

    def take(self, at, data, expected):
        code = self.j.observe(Event(at, data))
        if code != expected:
            raise RuntimeError(f'Multi-trail fixture t={at}: {code} != {expected}.')
        return self.j.review()

    def frame(self, title, detail, code):
        self.frames.append(dict(title=title, detail=detail, code=code,
                                rev=self.j.head.revision, view=self.j.review()))

    def show(self, at, data, expected, title, detail):
        self.take(at, data, expected)
        self.frame(title, detail, expected)
        return self.j.review()

    def reopen(self, at, title, detail):
        self.j = MultiTrailJournal.reopen(self.j.path, self.j.source, self.j.head, at)
        self.frame(title, detail, REOPENED)

    def whole(self, revision, at, expected, title, detail):
        return self.show(at, consolidated(self.j._book, revision, at), expected, title, detail)


def opening(detail):
    return ('Two proved residuals, one account', detail, OPENING)


ANCHOR_DETAIL = (
    'The read-only D-033 and D-034 prefixes confirm the sell residual #823 at 108074 and, on the same '
    'second, the separate buy ticket #824 at 108030. Both cost bases are derived from the attested entry '
    'deals, never supplied. The consolidated account read and the equity mark are joined, so the projection '
    'starts at $29.74. The trailing rule starts here and can only suggest a price.')


def both_tighten(path, anchor):
    """One falling tape tightens a sell and a buy at the same time, on opposite executable sides."""
    s = Story(path, anchor)
    title, detail, code = opening(ANCHOR_DETAIL)
    s.frame(title, detail, code)
    s.show(18, quote(18, bid=108_056, ask=108_060), 'trail_proposed',
           'One quote suggests on both legs at once',
           'The same EURUSD quote is read on its own executable side per leg: the ask 108060 for the sell, '
           'the bid 108056 for the buy. The four-point distance suggests 108064 on #823 (gain 10) and '
           '108052 on #824 (gain 22). Request IDs are account-wide, so they are 972 and 973 — never reused, '
           'never shared. Neither confirmed stop has moved.')
    s.show(18, receipt_for(SELL.key, FIRST_A, 108_064), 'receipt_not_applied',
           'A receipt for one leg proves nothing on either',
           'Delivery of the sell proposal changes no stop, fee, cash, volume or margin, and it says nothing '
           'about the buy leg. The consolidated account join is now stale on both legs.')
    s.show(18, receipt_for(BUY.key, FIRST_B, 108_052), 'receipt_not_applied',
           'The buy receipt is equally inert',
           'Each receipt is leg-scoped: it must name that leg and match that leg’s pending request ID and '
           'target. A receipt for the wrong leg is refused outright.')
    s.take(19, quote(19, bid=108_056, ask=108_060), 'executable_quote_observed')
    s.frame('Proposals never stack on either leg',
            'The same prices are observed again. Both legs already hold an unresolved proposal, so the rule '
            'records the observed price and the adapted distance on each leg and derives no second target.',
            'executable_quote_observed')
    s.show(19, sell_stop(3, 19, 108_064, FIRST_A), 'tightened_stop_verified',
           'The sell reaches its after-cost break-even',
           'A complete current snapshot of the 0.02-lot sell residual reports 108064 under applied ID 972, '
           'with a separately observed same-second quote. Its modeled loss is now $0.00. The buy leg is '
           'untouched and still holds its own unresolved proposal.')
    s.show(19, buy_stop(2, 19, 108_052, FIRST_B), 'tightened_stop_verified',
           'The buy tightens by 22 points and still shows a loss',
           'The buy leg proves 108052 under its own applied ID 973. Tightening from 108030 to 108052 cuts '
           'its modeled loss from $0.72 to $0.28, but it is still below its 108066 break-even, so it stays '
           'a loss. Proof on one leg never refreshed the other.')
    s.whole(4, 19, 'account_read_joined',
            'One read must name BOTH confirmed stops',
            'The consolidated whole-account read reports 108064 on #823 and 108052 on #824, with the close '
            'history and both carried rows unchanged. A read naming only one moved stop is refused: the '
            'account joins as a whole or not at all. Modeled risk falls to $29.10 — the sum of each leg '
            'floored at zero, never a netting of one leg’s gain against the other’s loss.')
    s.show(19, Mark(SCOPE, 3, 19, 10_000), 'equity_mark_observed',
           'Equity stays a separate, independent read',
           'The equity mark joins only after the consolidated account read is current. Nothing here '
           'evaluates or authorises an entry, and no candidate is booked.')
    return s


def lock_is_not_a_credit(path, anchor):
    """One leg locks modeled profit while the other crosses; the gain is never a credit."""
    s = Story(path, anchor)
    title, detail, code = opening(ANCHOR_DETAIL)
    s.frame(title, detail, code)
    s.show(18, quote(18, bid=108_040, ask=108_044), 'trail_proposed',
           'A sharp move suggests on both legs',
           'The ask 108044 suggests 108048 on the sell (gain 26, request 972); the bid 108040 suggests '
           '108036 on the buy (gain 6, request 973). Both are only proposals.')
    s.take(19, quote(19, bid=108_040, ask=108_044), 'executable_quote_observed')
    s.frame('Both proposals wait for their own proof',
            'Prices repeat, so neither leg derives a second target. Each proposal stays bound to its own '
            'leg, request ID and target.', 'executable_quote_observed')
    s.show(19, sell_stop(3, 19, 108_048, FIRST_A), 'tightened_stop_verified',
           'The sell locks $0.32 of modeled profit',
           'Verified at 108048, the sell residual models +$0.32 against its 108074 entry. It is reported '
           'as $0.00 risk on that leg and as a lock — it is never booked as cash, never reduces another '
           'position’s risk, and never frees margin.')
    s.show(19, buy_stop(2, 19, 108_036, FIRST_B), 'tightened_stop_verified',
           'The buy tightens and still models a $0.60 loss',
           'Verified at 108036, the buy leg models −$0.60. Account risk is $0.00 + $0.60 + the unchanged '
           'carried rows = $29.42. Netting the sell’s +$0.32 against it would have reported $29.10; this '
           'fixture refuses to do that.')
    s.show(20, quote(20, bid=108_028, ask=108_032), 'quote_reached_last_stop',
           'The buy crosses its trailed stop; the sell keeps its lock',
           'The bid 108028 is through the buy’s confirmed 108036, so that leg records a crossing and infers '
           'no fill, no release and no P/L, reverting to its conservative $0.72 fallback. The sell is still '
           'freshly proved at 108048 and still models +$0.32. While one leg is crossed the rule derives no '
           'new suggestion on the other: the account is not re-proved yet. Modeled risk is $29.54 — the '
           'sell’s lock is not credited against the buy’s fallback.')
    s.take(21, quote(21, bid=108_040, ask=108_044), 'executable_quote_observed')
    s.frame('A rebound restores nothing on the crossed leg',
            'Prices recover above the buy’s stop, but a rebound is not proof. The buy leg stays unproved on '
            'its $0.72 fallback, and the crossing is still recorded. Neither leg derives a suggestion: both '
            'targets would only repeat the confirmed stops.', 'executable_quote_observed')
    s.show(21, buy_stop(3, 21, 108_036, FIRST_B), 'known_stop_verified',
           'Re-proof restores the same stop, not a new one',
           'A complete current snapshot of the buy residual reports 108036 under the same applied ID 973. '
           'The confirmed stop is unchanged and its modeled loss returns to the proved $0.60.')
    s.whole(5, 21, 'account_read_joined',
            'The account rejoins only when both legs are proved',
            'The consolidated read names 108048 and 108036. Modeled risk is $29.42, with the sell’s +$0.32 '
            'lock still shown as a lock and still excluded from every other figure.')
    s.show(21, Mark(SCOPE, 4, 21, 10_000), 'equity_mark_observed',
           'Equity is observed again, separately',
           'The mark joins after the account read. Both legs are proved, nothing is pending, and no entry '
           'has been evaluated at any point.')
    return s


def isolation(path, anchor):
    """Evidence for one leg can never prove, reuse or shadow the other."""
    s = Story(path, anchor)
    title, detail, code = opening(ANCHOR_DETAIL)
    s.frame(title, detail, code)
    s.show(18, quote(18, bid=108_056, ask=108_060), 'trail_proposed',
           'Both legs propose: 972 on the sell, 973 on the buy',
           'One quote, two derived suggestions, two distinct account-wide request IDs. Each proposal binds '
           'its own leg identity, its own previously confirmed stop and its own remaining size.')
    s.take(19, quote(19, bid=108_056, ask=108_060), 'executable_quote_observed')
    s.frame('Both proposals stay unresolved',
            'Repeated prices derive no second target on either leg.', 'executable_quote_observed')
    s.show(19, sell_stop(3, 19, 108_052, FIRST_A), 'reported_stop_not_joined',
           'A sell read carrying the buy’s target is refused',
           'The snapshot names #823 under applied ID 972 but reports 108052, which is the buy leg’s target '
           'and not the sell’s pending 108064. It joins nothing, and because the read is not current and '
           'complete for this leg the sell falls back to its conservative $0.92 estimate.')
    s.show(19, receipt_for(BUY.key, FIRST_A, 108_064), 'receipt_not_matched',
           'A receipt is leg-scoped and ID-scoped',
           'This receipt names the buy ticket but carries the sell’s request ID 972 and target 108064. It '
           'matches nothing on the buy leg and cannot migrate to the sell leg.')
    s.show(19, buy_stop(2, 19, 108_052, 999), 'reported_stop_not_joined',
           'The right price under the wrong applied ID proves nothing',
           'The buy snapshot reports the correct 108052 but under applied ID 999 instead of 973, so it does '
           'not join the pending proposal. The buy leg loses its proof freshness too.')
    s.show(19, buy_stop(3, 19, 108_052, FIRST_B), 'tightened_stop_verified',
           'The buy proves correctly on its own',
           'Applied ID 973 with a same-second quote joins 108052 on #824. The sell leg is still unproved '
           'and still on its fallback; proving one leg did not prove the other.')
    s.show(19, whole_read(4, 19), 'account_read_does_not_match_residuals',
           'A read naming the original stops is refused',
           'This consolidated read still reports 108110 and 108030. Because the confirmed stops are now '
           '108074 and 108052, the read does not match the residuals and the account stays unjoined. The '
           'revision is consumed, so it can never be replayed.')
    s.show(19, sell_stop(4, 19, 108_064, FIRST_A), 'tightened_stop_verified',
           'The sell then proves correctly',
           'Applied ID 972 with a same-second quote joins 108064 on #823, taking that leg to break-even and '
           '$0.00 modeled risk.')
    s.whole(5, 19, 'account_read_joined',
           'The account joins only once both stops are named',
           'The consolidated read now reports 108064 and 108052 with both legs freshly proved and nothing '
           'pending. Modeled risk is $29.10.')
    s.show(19, Mark(SCOPE, 3, 19, 10_000), 'equity_mark_observed',
           'Equity joins last, as a separate read',
           'Both legs are proved and the account is joined. No entry has been evaluated.')
    s.reopen(20, 'Restart keeps both stops and neither freshness',
             'A separate process reopens all three heads. Both confirmed stops (108064 and 108052) and both '
             'derived suggestion ledgers survive as records; the quote, stop, account and equity proof do '
             'not. Both legs revert to their conservative fallbacks and the projection returns to $30.46.')
    s.show(21, quote(21, bid=108_054, ask=108_056), 'trail_current_stop_and_quote_needed',
           'After a restart a suggestion cannot become a proposal',
           'The ask 108056 lets the sell derive 108062 (gain 2, six-point distance), but the sell leg holds '
           'no fresh stop read, so the proposal is refused before it is ever recorded as pending — and request '
           'ID 974 is consumed and never reused, because the fixture would rather burn an ID than suggest on '
           'stale proof. On the same quote the buy leg derives 108049, below its confirmed 108052, so it is '
           'refused as a widening. One tape, two different refusals, and neither confirmed stop moved.')
    return s


SCENARIOS = (
    ('both', 'One tape, two directions', both_tighten),
    ('lock', 'Locked profit is not a credit', lock_is_not_a_credit),
    ('isolation', 'Evidence never crosses legs', isolation),
)


def payload():
    """Build every scenario in a disposable directory and return the review payload."""
    with TemporaryDirectory(prefix='tickframe-multi-trail-cases-') as tmp:
        root = Path(tmp)
        anchor, _ = source(root)
        cases = []
        for key, label, build in SCENARIOS:
            story = build(root / f'{key}.json', anchor)
            cases.append(dict(key=key, label=label, frames=story.frames))
        policy = TrailPolicy()
    return dict(cases=cases, policy={
        'base_trail': policy.base_trail, 'min_trail': policy.min_trail, 'max_trail': policy.max_trail,
        'min_gain': policy.min_gain, 'window': policy.window})
