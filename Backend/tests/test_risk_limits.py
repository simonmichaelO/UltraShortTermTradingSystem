"""Boundary tests for the authoritative risk ceilings (audit task 8.2).

Every limit is tested immediately below, exactly at, and immediately above its
boundary, in whole integer cents, matching the directive's requirement for
numerical boundary tests. The checklist's own cases are re-walked at the
AUTHORITATIVE scale: $10 start / $160 target (x16) and peak $150 / floor $90
(40% daily drawdown).
"""

import pytest

from app.risk_limits import (
    AGGREGATE_RISK_PERCENT,
    DAILY_DRAWDOWN_PERCENT,
    DAILY_TARGET_MULTIPLE,
    DAILY_TARGET_PERCENT,
    DEFAULT_MAX_SIMULTANEOUS_POSITIONS,
    MARGIN_UTILISATION_PERCENT,
    PER_ENTRY_RISK_PERCENT,
    daily_target_cents,
    drawdown_floor_cents,
    drawdown_threshold_reached,
    fits_aggregate_risk,
    fits_margin_utilisation,
    fits_per_entry_risk,
    minimum_lot_is_tradeable,
    positions_within_default,
    target_reached,
)


def test_constants_match_master_specification():
    assert PER_ENTRY_RISK_PERCENT == 10
    assert AGGREGATE_RISK_PERCENT == 40
    assert MARGIN_UTILISATION_PERCENT == 70
    assert DAILY_DRAWDOWN_PERCENT == 40
    assert DAILY_TARGET_PERCENT == 1500
    assert DAILY_TARGET_MULTIPLE == 16
    assert DEFAULT_MAX_SIMULTANEOUS_POSITIONS == 5


# --- per-entry risk: 10% of equity -------------------------------------------

def test_per_entry_below_at_above():
    equity = 100_000            # $1,000.00
    assert fits_per_entry_risk(9_999, equity)     # $99.99 below cap
    assert fits_per_entry_risk(10_000, equity)    # exactly 10% fits (inclusive)
    assert not fits_per_entry_risk(10_001, equity)


def test_per_entry_small_equity_cross_product_exact():
    # equity 3 cents: cap is 0.3 cents; 0 fits, 1 cent does not, no rounding up
    assert fits_per_entry_risk(0, 3)
    assert not fits_per_entry_risk(1, 3)


def test_per_entry_rejects_bad_inputs():
    with pytest.raises(ValueError):
        fits_per_entry_risk(100, 0)
    with pytest.raises(ValueError):
        fits_per_entry_risk(-1, 100)
    with pytest.raises(TypeError):
        fits_per_entry_risk(10.0, 100)
    with pytest.raises(TypeError):
        fits_per_entry_risk(True, 100)


# --- aggregate risk: 40% of equity -------------------------------------------

def test_aggregate_below_at_above():
    equity = 100_000
    assert fits_aggregate_risk(39_999, equity)
    assert fits_aggregate_risk(40_000, equity)
    assert not fits_aggregate_risk(40_001, equity)


# --- margin utilisation: 70% of equity ---------------------------------------

def test_margin_below_at_above():
    equity = 100_000
    assert fits_margin_utilisation(69_999, equity)
    assert fits_margin_utilisation(70_000, equity)
    assert not fits_margin_utilisation(70_001, equity)


# --- minimum lot: refuse, never round ----------------------------------------

def test_minimum_lot_over_cap_is_no_trade():
    equity = 1_000              # $10.00; per-entry cap = $1.00
    assert minimum_lot_is_tradeable(99, equity)       # one cent below cap
    assert minimum_lot_is_tradeable(100, equity)      # exactly at cap
    assert not minimum_lot_is_tradeable(101, equity)  # one cent over: NO TRADE


def test_no_rounding_path_exists():
    import app.risk_limits as mod
    forbidden = [n for n in dir(mod) if "round" in n.lower() or "adjust" in n.lower()
                 or "fit_lot" in n.lower()]
    assert forbidden == []


# --- daily target: +1500% = 16x day start ------------------------------------

def test_target_multiple():
    assert daily_target_cents(1_000) == 16_000      # $10 -> $160 checklist case
    assert daily_target_cents(10_000) == 160_000    # $100 -> $1,600


def test_target_inclusive_boundary():
    day_start = 1_000
    assert not target_reached(15_999, day_start)
    assert target_reached(16_000, day_start)
    assert target_reached(16_001, day_start)


def test_target_rejects_bad_day_start():
    with pytest.raises(ValueError):
        daily_target_cents(0)
    with pytest.raises(ValueError):
        daily_target_cents(-100)


# --- daily drawdown: 40% from intraday high-water ----------------------------

def test_drawdown_floor_checklist_case():
    peak = 15_000               # $150 peak -> $90 floor, the checklist's own case
    assert drawdown_floor_cents(peak) == 9_000


def test_drawdown_below_at_above():
    peak = 15_000
    assert not drawdown_threshold_reached(9_001, peak)   # one cent above floor: no latch
    assert drawdown_threshold_reached(9_000, peak)       # exactly at floor: latch (inclusive)
    assert drawdown_threshold_reached(8_999, peak)


def test_drawdown_uses_peak_not_day_start():
    # day start $100, peak $150: floor is 40% off the PEAK ($90), not off $100
    assert drawdown_floor_cents(15_000) == 9_000
    assert not drawdown_threshold_reached(9_500, 15_000)
    assert drawdown_threshold_reached(9_000, 15_000)


def test_drawdown_floor_integer_exact():
    # peak of 1 cent: floor is 0.6 cents -> 0 by floor division; latch at 0 only
    assert drawdown_floor_cents(1) == 0
    # cross-product truth: 0*100 <= 1*60 -> latched at zero equity
    assert drawdown_threshold_reached(0, 1)
    assert not drawdown_threshold_reached(1, 1)


# --- simultaneous positions ---------------------------------------------------

def test_positions_ceiling():
    assert positions_within_default(0)
    assert positions_within_default(4)
    assert positions_within_default(5)
    assert not positions_within_default(6)


def test_positions_rejects_bad_input():
    with pytest.raises(ValueError):
        positions_within_default(-1)
    with pytest.raises(TypeError):
        positions_within_default(2.0)


@pytest.mark.parametrize("fn", [fits_per_entry_risk, fits_aggregate_risk,
                                fits_margin_utilisation, minimum_lot_is_tradeable])
@pytest.mark.parametrize("bad", [-1, 1.5, True, "100", None])
def test_each_risk_helper_refuses_invalid_amount(fn, bad):
    with pytest.raises((TypeError, ValueError)):
        fn(bad, 1000)


@pytest.mark.parametrize("fn", [fits_per_entry_risk, fits_aggregate_risk,
                                fits_margin_utilisation, minimum_lot_is_tradeable])
@pytest.mark.parametrize("bad", [-1, 0, 1.5, True, "100", None])
def test_each_risk_helper_refuses_invalid_equity(fn, bad):
    with pytest.raises((TypeError, ValueError)):
        fn(1, bad)


@pytest.mark.parametrize("fn", [drawdown_floor_cents, daily_target_cents])
@pytest.mark.parametrize("bad", [-1, 0, 1.5, True, "100", None])
def test_daily_reference_must_be_positive_integer(fn, bad):
    with pytest.raises((TypeError, ValueError)):
        fn(bad)


def test_all_small_equities_obey_exact_risk_cross_products():
    # Independent integer thresholds over fractional-cent budget boundaries.
    for equity in range(1, 501):
        for fn, percent in ((fits_per_entry_risk, 10), (fits_aggregate_risk, 40),
                            (fits_margin_utilisation, 70)):
            ceiling = equity * percent // 100
            assert fn(ceiling, equity)
            assert not fn(ceiling + 1, equity)
        floor = equity * 60 // 100
        assert drawdown_threshold_reached(floor, equity)
        assert not drawdown_threshold_reached(floor + 1, equity)
        assert drawdown_floor_cents(equity) == floor
        target = equity * 16
        assert not target_reached(target - 1, equity)
        assert target_reached(target, equity)


def test_target_percentage_and_multiple_agree():
    assert 100 + DAILY_TARGET_PERCENT == 100 * DAILY_TARGET_MULTIPLE
