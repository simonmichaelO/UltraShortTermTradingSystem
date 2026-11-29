"""Integer-cent sizing and one synthetic day's irreversible entry latches."""

from dataclasses import dataclass

from app.replay.model import DecisionReason

BASIS = 10_000
SINGLE_BPS = 1_000
AGGREGATE_BPS = 4_000
MARGIN_BPS = 7_000
DRAWDOWN_BPS = 4_000
TARGET_MULTIPLE = 16
MAX_STEPS = 100


@dataclass(frozen=True, slots=True)
class Sizing:
    steps: int
    risk_cents: int
    margin_cents: int
    reason: DecisionReason


def size_entry(equity: int, loss_per_step: int, margin_per_step: int, *,
               open_risk: int = 0, used_margin: int = 0, entry_budget_bps: int = SINGLE_BPS) -> Sizing:
    values = (equity, loss_per_step, margin_per_step, open_risk, used_margin, entry_budget_bps)
    if (any(type(v) is not int for v in values) or min(equity, loss_per_step, margin_per_step) <= 0 or
            min(open_risk, used_margin) < 0 or not 1 <= entry_budget_bps <= SINGLE_BPS):
        return Sizing(0, 0, 0, 'invalid_model')
    constraints = (
        (equity * SINGLE_BPS // BASIS // loss_per_step, 'single_risk'),
        ((equity * AGGREGATE_BPS // BASIS - open_risk) // loss_per_step, 'aggregate_risk'),
        ((equity * MARGIN_BPS // BASIS - used_margin) // margin_per_step, 'margin_cap'),
        (equity * entry_budget_bps // BASIS // loss_per_step, 'entry_budget'),
    )
    for units, why in constraints:
        if units < 1:
            return Sizing(0, 0, 0, why)
    steps = min(MAX_STEPS, *(units for units, _ in constraints))
    return Sizing(steps, steps * loss_per_step, steps * margin_per_step, 'modeled_fill')


class DayGuard:
    """Synthetic session only: no time-based reset, real intervention or account authorisation."""

    def __init__(self, starting_equity: int):
        if type(starting_equity) is not int or starting_equity <= 0:
            raise ValueError('A positive starting equity in integer cents is required.')
        self.start = self.peak = starting_equity
        self.max_drawdown_bps = 0
        self.drawdown = self.target = False

    def would_drawdown(self, equity: int) -> bool:
        return (self.peak - equity) * BASIS >= self.peak * DRAWDOWN_BPS

    def observe(self, equity: int) -> None:
        if type(equity) is not int:
            raise ValueError('Equity must be modeled in integer cents.')
        self.peak = max(self.peak, equity)
        drop = (self.peak - equity) * BASIS
        self.max_drawdown_bps = max(self.max_drawdown_bps, drop // self.peak)
        self.drawdown |= self.would_drawdown(equity)
        self.target |= equity >= self.start * TARGET_MULTIPLE

    @property
    def entry_veto(self) -> DecisionReason | None:
        if self.drawdown:
            return 'daily_drawdown'
        if self.target:
            return 'daily_target'
        return None
