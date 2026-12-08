"""Small synthetic stop/latency vectors; no broker prices or inputs."""

from dataclasses import dataclass

from app.replay.market import Quote
from app.replay.model import ReplayInput

from EA.Tests.OfflineShadowReplay.shadow_runner import replay_paper_tape


HORIZON = 26
INPUTS = ReplayInput(instrument='EURUSD', starting_equity_cents=100_000)


def fixed_tape(*, duration=HORIZON, overrides=None, missing=(), short=False):
    """Fifteen seconds of directional movement allow the same initial paper entry."""
    overrides = overrides or {}
    return tuple(Quote(s, *overrides.get(s, (bid, bid + 5, 1)))
                 for s in range(duration) if s not in missing
                 for bid in (108_000 + (-1 if short else 1) * min(s, 15) * 4,))


WORSENING = {16: (108_005, 108_010, 1), 17: (107_991, 107_996, 1), 18: (107_960, 107_965, 1)}
BOUNCE = {16: (108_005, 108_010, 1), 17: (108_025, 108_030, 1), 18: (108_044, 108_049, 1)}


@dataclass(frozen=True, slots=True)
class Case:
    key: str
    label: str
    tape: tuple[Quote, ...]
    delay_s: int

    def run(self):
        return replay_paper_tape(INPUTS, self.tape, duration=HORIZON, exit_delay_s=self.delay_s)


CASES = (
    Case('immediate', 'Immediate reference', fixed_tape(overrides=WORSENING), 0),
    Case('worse', 'Delay, worse price', fixed_tape(overrides=WORSENING), 2),
    Case('bounce', 'Delay, price rebounds', fixed_tape(overrides=BOUNCE), 2),
    Case('missing_due', 'Eligible quote missing',
         fixed_tape(missing=range(17, 22), overrides={16: WORSENING[16], 22: (107_900, 107_905, 1)}), 2),
    Case('late_detection', 'Stop first seen after gap',
         fixed_tape(missing=range(16, 21), overrides={21: (107_950, 107_955, 1), 23: (107_910, 107_915, 1)}), 2),
    Case('unresolved', 'No eligible quote returns', fixed_tape(overrides=WORSENING, missing=range(17, HORIZON)), 2),
)
BY_KEY = {case.key: case for case in CASES}
