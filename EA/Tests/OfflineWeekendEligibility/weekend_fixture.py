"""No-send test oracle for a fictional Friday–Monday timeline, not EA logic."""

from dataclasses import dataclass
from enum import Enum

from EA.Tests.OfflineSymbolSizing.fixture_oracle import (
    AGGREGATE_RISK_PERCENT, INSTRUMENTS, NEW_RISK_PERCENT, PROJECTED_MARGIN_PERCENT,
    Scope, VolumeGrid,
)

CANONICAL = INSTRUMENTS + ("BTCUSD", "ETHUSD")
SCOPE = Scope("fixture-weekend-v1", "USD")
# Test knobs only; not quotes, product terms, or recommended EA settings.
MAX_AGE_SECONDS = 3
MAX_SPREAD_TICKS = 8


class Mode(Enum):
    OPEN = "open"
    CLOSED = "session_closed"
    CLOSE_ONLY = "close_only"
    QUOTE_ONLY = "quote_only"
    MAINTENANCE = "maintenance"
    UNKNOWN = "session_unknown"


@dataclass(frozen=True, slots=True)
class Evidence:
    full_mapping: bool
    session_verified: bool
    calendar_healthy: bool
    day_verified: bool
    reconciled: bool
    manually_armed: bool
    daily_latched: bool


@dataclass(frozen=True, slots=True)
class MinimumCost:
    scope: Scope
    symbol: str
    at_s: int
    volume_e6: int
    modeled_loss_cents: int
    projected_used_margin_cents: int


@dataclass(frozen=True, slots=True)
class Case:
    scope: Scope
    selected: str
    symbol: str
    mode: Mode
    at_s: int
    quote_s: int | None
    spread_ticks: int
    evidence: Evidence
    equity_cents: int
    existing_risk_cents: int
    grid: VolumeGrid
    candidate_e6: int
    cost: MinimumCost | None


def whole(value: object, minimum: int = 0) -> bool:
    return type(value) is int and value >= minimum


def rejection_reasons(case: Case) -> tuple[str, ...]:
    """An empty tuple only means these supplied hypothetical gates fit, never an order."""
    if case.scope != SCOPE or case.symbol not in CANONICAL or case.selected not in CANONICAL:
        return ("unsupported_fixture",)
    if case.symbol != case.selected:
        return ("not_selected",)

    evidence = case.evidence
    if evidence.full_mapping is not True:
        return ("mapping_unverified",)
    if evidence.session_verified is not True or not isinstance(case.mode, Mode):
        return ("session_unknown",)
    if case.mode is not Mode.OPEN:
        return (case.mode.value,)
    if not (whole(case.at_s) and whole(case.quote_s) and whole(case.spread_ticks)):
        return ("quote_missing_or_invalid",)
    if not 0 <= case.at_s - case.quote_s <= MAX_AGE_SECONDS:
        return ("quote_stale_or_future",)
    if case.spread_ticks > MAX_SPREAD_TICKS:
        return ("spread_too_wide",)

    for state, code in (
        (evidence.calendar_healthy, "calendar_unverified"),
        (evidence.day_verified, "broker_day_unverified"),
        (evidence.daily_latched is False, "daily_latch_active_or_unknown"),
        (evidence.reconciled, "reconciliation_pending"),
        (evidence.manually_armed, "not_armed"),
    ):
        if state is not True:
            return (code,)

    grid = case.grid
    if (not isinstance(grid, VolumeGrid)
            or not all(whole(n, 1) for n in (grid.min_e6, grid.max_e6, grid.step_e6))
            or grid.min_e6 > grid.max_e6 or grid.min_e6 % grid.step_e6 or grid.max_e6 % grid.step_e6):
        return ("invalid_volume_grid",)
    if not whole(case.candidate_e6, 1):
        return ("invalid_volume",)
    if case.candidate_e6 < grid.min_e6:
        return ("below_minimum_volume",)
    if case.candidate_e6 != grid.min_e6:
        return ("only_minimum_modeled",)
    if not (whole(case.equity_cents, 1) and whole(case.existing_risk_cents)):
        return ("account_amounts_invalid",)
    cost = case.cost
    if cost is None:
        return ("cost_missing",)
    if (cost.scope != case.scope or cost.symbol != case.symbol or not whole(cost.at_s)
            or cost.at_s != case.at_s or not whole(cost.volume_e6, 1) or cost.volume_e6 != case.candidate_e6):
        return ("cost_for_different_candidate",)
    if not (whole(cost.modeled_loss_cents, 1) and whole(cost.projected_used_margin_cents)):
        return ("cost_invalid",)

    # Loss and total margin are independently supplied; no inferred leverage,
    # stop change, exposure netting, or floating-point budget rounding.
    return tuple(code for amount, limit, code in (
        (cost.modeled_loss_cents, NEW_RISK_PERCENT, "per_position_limit"),
        (case.existing_risk_cents + cost.modeled_loss_cents, AGGREGATE_RISK_PERCENT, "aggregate_risk_limit"),
        (cost.projected_used_margin_cents, PROJECTED_MARGIN_PERCENT, "projected_margin_limit"),
    ) if amount * 100 > case.equity_cents * limit)
