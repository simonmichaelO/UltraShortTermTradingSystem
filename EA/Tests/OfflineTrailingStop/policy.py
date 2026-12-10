"""Deterministic adaptive trailing rule. It suggests prices; it can never move a confirmed stop.

Every value here is a synthetic fixture calculation on integer points. Nothing is sent, armed,
scheduled or executed, and no output of this module is evidence that a stop exists.
"""

from dataclasses import dataclass

from EA.Tests.OfflineExecutionLab.lifecycle import MIN_STOP
from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, whole
from EA.Tests.OfflineStopRecovery.book import Basis, _price

# Invented fixture bounds, not a broker or strategy recommendation.
BASE_TRAIL = 4     # Points kept between the executable price and a suggested stop.
MIN_TRAIL = 4      # Never suggest inside the executable buffer.
MAX_TRAIL = 12     # A volatile stretch widens the distance, not the stop.
MIN_GAIN = 2       # Suppress churn: ignore improvements smaller than this.
WINDOW = 4         # Executable prices considered when adapting the distance.
MAX_SIGNALS = 32   # Bounded ledger of derived decisions.
MAX_HISTORY = 16   # Bounded price window.

HOLD = 'hold'
PROPOSE = 'propose'


@dataclass(frozen=True, slots=True)
class TrailPolicy:
    """Fixed, validated bounds for the adaptive distance and the churn gate."""
    base_trail: int = BASE_TRAIL
    min_trail: int = MIN_TRAIL
    max_trail: int = MAX_TRAIL
    min_gain: int = MIN_GAIN
    window: int = WINDOW

    def __post_init__(self):
        if (not whole(self.base_trail, MIN_STOP, MAX_TRAIL) or not whole(self.min_trail, MIN_STOP, MAX_TRAIL)
                or not whole(self.max_trail, MIN_STOP, MAX_TRAIL) or not whole(self.min_gain, 1, MAX_TRAIL)
                or not whole(self.window, 1, MAX_HISTORY)
                or not self.min_trail <= self.base_trail <= self.max_trail
                or self.min_trail < MIN_STOP or self.max_trail < self.min_trail):
            raise InvalidCheckpoint('Trailing bounds must stay inside the fixture grid and buffer.')


@dataclass(frozen=True, slots=True)
class Decision:
    """One derived trailing observation. `kind` is `propose` or `hold`; it is never an order."""
    at_s: int
    kind: str
    reason: str
    executable: int | None
    trail: int
    target: int | None
    confirmed: int
    gain: int

    def as_row(self):
        return dict(at_s=self.at_s, kind=self.kind, reason=self.reason, executable=self.executable,
                    trail=self.trail, target=self.target, confirmed=self.confirmed, gain=self.gain)


def trail_points(policy: TrailPolicy, history):
    """Adapt the distance to the recent executable range, then clamp it to the fixed bounds."""
    recent = tuple(history)[-policy.window:]
    span = max(recent) - min(recent) if recent else 0
    if not whole(span, 0):
        raise InvalidCheckpoint('Trailing history must be integer fixture prices.')
    return max(policy.min_trail, min(policy.max_trail, policy.base_trail + span // 2))


def decide(policy: TrailPolicy, basis: Basis, confirmed: int, pending, quote, quote_fresh: bool,
           history, at_s: int) -> Decision:
    """Return the single derived decision for one synthetic price observation.

    `history` must already end with this observation's executable price. The rule only ever
    suggests a *tightening* target. A retracement, a flat target, a stale or missing quote, an
    unresolved proposal, a sub-minimum gain or a target inside the executable buffer all hold.
    """
    if type(policy) is not TrailPolicy or type(basis) is not Basis or not whole(at_s, 0):
        raise InvalidCheckpoint('Trailing decision needs one policy, basis and fixture second.')

    def hold(reason, executable=None, trail=0, target=None, gain=0):
        return Decision(at_s, HOLD, reason, executable, trail, target, confirmed, gain)

    if quote is None or not quote_fresh:
        return hold('no_current_quote')
    if not _price(quote.bid) or not _price(quote.ask) or quote.bid >= quote.ask:
        return hold('quote_unusable')
    executable = quote.bid if basis.side == 'buy' else quote.ask
    recent = tuple(history)
    if not recent or recent[-1] != executable:
        raise InvalidCheckpoint('Trailing history must end with the observed executable price.')
    trail = trail_points(policy, recent)
    if pending is not None:
        # Record the observed price and distance, but never a second target while one is unresolved.
        return hold('proposal_pending', executable, trail)
    # A sell stop sits above its ask; a buy stop sits below its bid.
    target = executable - basis.direction * trail
    if not _price(target):
        return hold('off_grid', executable, trail)
    if target == confirmed:
        return hold('no_improvement', executable, trail, target)
    if not basis.improves(target, confirmed):
        # Never widen: the confirmed high-water stop survives any retracement.
        return hold('would_widen', executable, trail, target)
    gain = basis.direction * (target - confirmed)
    if gain < policy.min_gain:
        return hold('gain_below_minimum', executable, trail, target, gain)
    if basis.distance(target, quote.bid, quote.ask) < MIN_STOP:
        return hold('inside_executable_buffer', executable, trail, target, gain)
    return Decision(at_s, PROPOSE, 'trail_target_suggested', executable, trail, target, confirmed, gain)
