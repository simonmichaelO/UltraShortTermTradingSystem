"""Authoritative account-risk ceilings — baseline for new implementation.

Every number here is taken from ``Documentation/MasterSpecification.md`` (the
"Selected maximum/target" lines) and the owner's master directive §7 of
2026-12-12, NOT from any offline fixture. The audit
(``Documentation/Testing/ProjectAudit-20261212.md`` §10) records that three
pinned fixture slices carry deliberately scaled design values (1/4/7 caps,
x1.6 target, 10% drawdown floor); those deliverables stay frozen and untouched.
This new module is not wired to execution or the dashboard. Future native
constants must be checked for parity before use. It supersedes no pinned fixture.

Semantics (all integer cents, all comparisons by cross-product so no budget is
ever rounded first, all boundaries inclusive — matching the house latch rules):

* per-entry calculated trade risk: <= 10% of equity, a ceiling not a target;
* aggregate open risk: <= 40% of equity;
* margin utilisation: <= 70% of equity (~30% free margin preserved);
* daily profit target: +1500% of starting daily equity, i.e. marked equity
  reaching 16x the day start latches the day (new entries off, management on,
  never unlatches on a dip);
* daily drawdown: 40% from the intraday equity HIGH-WATER mark including
  floating P/L; the floor survives restarts and resets only on a verified
  broker-server day transition;
* default simultaneous positions: approximately 5 (ceiling 5 absent explicit
  documented justification);
* a minimum lot whose risk exceeds the permitted cap is REJECTED, never
  rounded up or down into compliance — the correct result is NO TRADE.

These functions are STATELESS threshold predicates, not a daily-state machine.
They do not persist peaks, latch flags, reconcile cash flows or reset broker days.
Callers must implement and test those separately before trading.

These are hard ceilings. Nothing here converts them into routine targets, and
changing any constant requires identifying the affected specification section
and obtaining the owner's approval (directive §7).
"""

from __future__ import annotations

# --- authoritative constants (MasterSpecification, directive §7) -------------

PER_ENTRY_RISK_PERCENT = 10
AGGREGATE_RISK_PERCENT = 40
MARGIN_UTILISATION_PERCENT = 70
DAILY_DRAWDOWN_PERCENT = 40          # from the intraday high-water mark
DAILY_TARGET_PERCENT = 1500          # +1500% of starting daily equity
DAILY_TARGET_MULTIPLE = 16           # equivalent: target equity = 16 x day start
DEFAULT_MAX_SIMULTANEOUS_POSITIONS = 5


def _require_int_cents(name: str, value: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer number of cents, got {value!r}")
    if value < 0:
        raise ValueError(f"{name} must be non-negative, got {value}")


def _require_positive(name: str, value: int) -> None:
    _require_int_cents(name, value)
    if value == 0:
        raise ValueError(f"{name} must be positive, got {value}")


# --- risk ceilings -----------------------------------------------------------

def fits_per_entry_risk(risk_cents: int, equity_cents: int) -> bool:
    """True when risk*100 <= equity*PER_ENTRY_RISK_PERCENT (inclusive)."""
    _require_int_cents("risk_cents", risk_cents)
    _require_positive("equity_cents", equity_cents)
    return risk_cents * 100 <= equity_cents * PER_ENTRY_RISK_PERCENT


def fits_aggregate_risk(aggregate_risk_cents: int, equity_cents: int) -> bool:
    """True when aggregate*100 <= equity*AGGREGATE_RISK_PERCENT (inclusive)."""
    _require_int_cents("aggregate_risk_cents", aggregate_risk_cents)
    _require_positive("equity_cents", equity_cents)
    return aggregate_risk_cents * 100 <= equity_cents * AGGREGATE_RISK_PERCENT


def fits_margin_utilisation(used_margin_cents: int, equity_cents: int) -> bool:
    """True when used*100 <= equity*MARGIN_UTILISATION_PERCENT (inclusive)."""
    _require_int_cents("used_margin_cents", used_margin_cents)
    _require_positive("equity_cents", equity_cents)
    return used_margin_cents * 100 <= equity_cents * MARGIN_UTILISATION_PERCENT


def minimum_lot_is_tradeable(min_lot_risk_cents: int, equity_cents: int) -> bool:
    """A minimum lot exceeding the per-entry cap is REFUSED, never rounded.

    Checks the risk ceiling only; True is NOT trading authorisation.
    Costs and minimum volume must be independently verified by the caller.
    Returns False (meaning NO TRADE) when even the smallest legal size risks
    more than the per-entry ceiling. There is deliberately no function here
    that adjusts a lot size to fit: rounding into compliance is forbidden.
    """
    return fits_per_entry_risk(min_lot_risk_cents, equity_cents)


# --- daily target ------------------------------------------------------------

def daily_target_cents(day_start_cents: int) -> int:
    """Target equity = day start x 16 (+1500%), exact integer arithmetic."""
    _require_positive("day_start_cents", day_start_cents)
    return day_start_cents * DAILY_TARGET_MULTIPLE


def target_reached(marked_equity_cents: int, day_start_cents: int) -> bool:
    """Inclusive at the exact cent: 16x day start latches, one cent below does not."""
    _require_int_cents("marked_equity_cents", marked_equity_cents)
    return marked_equity_cents >= daily_target_cents(day_start_cents)


# --- daily drawdown ----------------------------------------------------------

def drawdown_floor_cents(peak_equity_cents: int) -> int:
    """Display-only integer floor of peak x (100 - 40) / 100.

    The peak is the intraday equity high-water mark INCLUDING floating P/L,
    re-based by capital movements per the account-protection semantics. The
    floor survives restarts; only a verified server day transition clears it.
    This helper does not persist state; use drawdown_threshold_reached for comparisons,
    not this rounded display value.
    """
    _require_positive("peak_equity_cents", peak_equity_cents)
    return peak_equity_cents * (100 - DAILY_DRAWDOWN_PERCENT) // 100


def drawdown_threshold_reached(equity_cents: int, peak_equity_cents: int) -> bool:
    """True when equity*100 <= peak*(100-DAILY_DRAWDOWN_PERCENT) (inclusive)."""
    _require_int_cents("equity_cents", equity_cents)
    _require_positive("peak_equity_cents", peak_equity_cents)
    return equity_cents * 100 <= peak_equity_cents * (100 - DAILY_DRAWDOWN_PERCENT)


# --- position count ----------------------------------------------------------

def positions_within_default(count: int) -> bool:
    """Default simultaneous-position ceiling; more requires documented justification."""
    if isinstance(count, bool) or not isinstance(count, int):
        raise TypeError(f"count must be an int, got {count!r}")
    if count < 0:
        raise ValueError(f"count must be non-negative, got {count}")
    return count <= DEFAULT_MAX_SIMULTANEOUS_POSITIONS
