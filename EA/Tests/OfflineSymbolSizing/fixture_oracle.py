"""Synthetic test oracle only. Do not import this into an EA or the web runtime."""

from collections import defaultdict
from dataclasses import dataclass
import re

INSTRUMENTS = ("EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD", "AUDUSD", "NZDUSD", "XAUUSD")
FIXTURE_MODES = frozenset({"Market", "Instant"})
LOT_E6 = 1_000_000
NEW_RISK_PERCENT = 10
AGGREGATE_RISK_PERCENT = 40
PROJECTED_MARGIN_PERCENT = 70


@dataclass(frozen=True, slots=True)
class Scope:
    fixture_id: str
    currency: str


@dataclass(frozen=True, slots=True)
class Binding:
    instrument: str
    exact_name: str
    execution: str


@dataclass(frozen=True, slots=True)
class VolumeGrid:
    min_e6: int
    max_e6: int
    step_e6: int


@dataclass(frozen=True, slots=True)
class ObservedSymbol:
    instrument: str
    exact_name: str
    execution: str | None
    grid: VolumeGrid


@dataclass(frozen=True, slots=True)
class Profile:
    scope: Scope
    bindings: tuple[Binding, ...]


@dataclass(frozen=True, slots=True)
class Catalog:
    scope: Scope
    symbols: tuple[ObservedSymbol, ...]


@dataclass(frozen=True, slots=True)
class Account:
    scope: Scope
    equity_minor: int
    existing_risk_minor: int


@dataclass(frozen=True, slots=True)
class HypotheticalCosts:
    scope: Scope
    exact_name: str
    volume_e6: int
    new_loss_minor: int
    projected_used_margin_minor: int


@dataclass(frozen=True, slots=True)
class Result:
    reasons: tuple[str, ...]
    matched_fixture_name: str | None = None
    tested_volume_e6: int | None = None

    @property
    def fits_fixture(self) -> bool:
        """Only the supplied synthetic inputs fit these checks; never order permission."""
        return not self.reasons


def _whole(value: object, minimum: int = 0) -> bool:
    # bool is an int subclass in Python; it is not a fixture amount.
    return type(value) is int and value >= minimum


def _valid_scope(scope: Scope) -> bool:
    return (isinstance(scope, Scope) and isinstance(scope.fixture_id, str) and re.fullmatch(r"fixture-[a-z0-9-]{1,32}", scope.fixture_id) is not None
            and isinstance(scope.currency, str) and re.fullmatch(r"[A-Z]{3}", scope.currency) is not None)


def _valid_binding(item: Binding) -> bool:
    return (item.instrument in INSTRUMENTS and isinstance(item.exact_name, str)
            and re.fullmatch(r"[A-Za-z0-9_.-]{1,32}", item.exact_name) is not None
            and isinstance(item.execution, str) and item.execution in FIXTURE_MODES)


def _valid_grid(grid: VolumeGrid) -> bool:
    return (isinstance(grid, VolumeGrid) and all(_whole(n, 1) for n in (grid.min_e6, grid.max_e6, grid.step_e6))
            and grid.min_e6 <= grid.max_e6 and grid.min_e6 % grid.step_e6 == 0 and grid.max_e6 % grid.step_e6 == 0)


def check_fixture(
    instrument: str,
    wanted_e6: int,
    *,
    profile: Profile,
    catalog: Catalog,
    account: Account,
    costs: HypotheticalCosts | None,
) -> Result:
    """Check an explicitly valued synthetic candidate, not a search for an order size."""
    if instrument not in INSTRUMENTS:
        return Result(("unsupported_instrument",))
    if not _valid_scope(profile.scope):
        return Result(("invalid_fixture_scope",))
    if profile.scope != catalog.scope or profile.scope != account.scope:
        return Result(("fixture_scope_mismatch",))
    configured = profile.bindings
    if (len(configured) != len(INSTRUMENTS) or not all(_valid_binding(item) for item in configured)
            or set(item.instrument for item in configured) != set(INSTRUMENTS)
            or len({item.exact_name for item in configured}) != len(INSTRUMENTS)):
        return Result(("invalid_fixture_bindings",))

    by_name: dict[str, list[ObservedSymbol]] = defaultdict(list)
    for observed in catalog.symbols:
        by_name[observed.exact_name].append(observed)
    resolved: dict[str, ObservedSymbol] = {}
    for binding in configured:
        hits = by_name.get(binding.exact_name, [])
        if len(hits) != 1:
            return Result(("ambiguous_exact_symbol" if hits else "missing_exact_symbol",))
        observed = hits[0]
        if observed.instrument != binding.instrument:
            return Result(("instrument_mismatch",))
        if observed.execution != binding.execution:
            return Result(("execution_missing_or_mismatched",))
        if not _valid_grid(observed.grid):
            return Result(("invalid_volume_grid",))
        resolved[binding.instrument] = observed

    symbol = resolved[instrument]
    grid = symbol.grid
    if not _whole(wanted_e6, 1):
        return Result(("invalid_requested_volume",))
    if wanted_e6 < grid.min_e6:
        return Result(("below_minimum_volume",))
    if wanted_e6 > grid.max_e6:
        return Result(("above_maximum_volume",))
    candidate_e6 = wanted_e6 - wanted_e6 % grid.step_e6  # zero-based aligned fixture grids only

    if not (_whole(account.equity_minor, 1) and _whole(account.existing_risk_minor)):
        return Result(("invalid_account_amounts",))
    if costs is None:
        return Result(("missing_candidate_costs",))
    if (costs.scope != profile.scope or costs.exact_name != symbol.exact_name
            or not _whole(costs.volume_e6, 1) or costs.volume_e6 != candidate_e6):
        return Result(("costs_for_different_candidate",))
    if not (_whole(costs.new_loss_minor, 1) and _whole(costs.projected_used_margin_minor)):
        return Result(("invalid_candidate_costs",))

    # All amounts already in one account currency's fixture minor units. No FX,
    # price, leverage, stop placement, or linear re-scaling of costs/margin here.
    # Cross-products avoid rounding a fractional budget up to a whole minor unit.
    equity = account.equity_minor
    reasons = tuple(code for amount, limit, code in (
        (costs.new_loss_minor, NEW_RISK_PERCENT, "per_position_limit"),
        (account.existing_risk_minor + costs.new_loss_minor, AGGREGATE_RISK_PERCENT, "aggregate_risk_limit"),
        (costs.projected_used_margin_minor, PROJECTED_MARGIN_PERCENT, "projected_margin_limit"),
    ) if amount * 100 > equity * limit)
    return Result(reasons) if reasons else Result((), symbol.exact_name, candidate_e6)
