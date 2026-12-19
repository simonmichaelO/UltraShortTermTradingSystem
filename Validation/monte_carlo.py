"""Monte Carlo Bootstrap Resampling, Cost/Slippage Stress Tests & Fail-Closed Qualification Gate."""
from __future__ import annotations

import random
from typing import Any

from Validation.backtester import Bar, StrategyParams, TradeRecord, run_backtest


def run_monte_carlo(
    trades: list[TradeRecord],
    starting_equity_cents: int = 1_000_000,
    trials: int = 1000,
    seed: int = 20261219,
) -> dict[str, Any]:
    """Deterministic bootstrap permutation of realized trade PnLs."""
    if not trades:
        return {
            "trials": trials,
            "trade_count": 0,
            "median_ending_equity_cents": starting_equity_cents,
            "p05_ending_equity_cents": starting_equity_cents,
            "p95_max_drawdown_bps": 0,
            "p99_max_drawdown_bps": 0,
            "prob_profitable": 0.0,
        }

    rng = random.Random(seed)
    pnls = [t.net_pnl_cents for t in trades]
    n = len(pnls)
    end_equities: list[int] = []
    max_dds: list[int] = []
    profitable = 0

    for _ in range(trials):
        eq = starting_equity_cents
        peak = eq
        worst_dd = 0
        for _ in range(n):
            pnl = pnls[rng.randrange(n)]
            eq = max(100, eq + pnl)
            if eq > peak:
                peak = eq
            dd = int(((peak - eq) * 10000) // peak) if peak > 0 else 0
            if dd > worst_dd:
                worst_dd = dd
        end_equities.append(eq)
        max_dds.append(worst_dd)
        if eq > starting_equity_cents:
            profitable += 1

    end_equities.sort()
    max_dds.sort()
    return {
        "trials": trials,
        "trade_count": n,
        "median_ending_equity_cents": end_equities[trials // 2],
        "p05_ending_equity_cents": end_equities[max(0, int(trials * 0.05))],
        "p95_max_drawdown_bps": max_dds[min(trials - 1, int(trials * 0.95))],
        "p99_max_drawdown_bps": max_dds[min(trials - 1, int(trials * 0.99))],
        "prob_profitable": round(profitable / trials, 4),
    }


def run_stress_tests(bars: list[Bar], params: StrategyParams, symbol: str, source: str) -> dict[str, Any]:
    """Adversarial friction stress scenarios: 2x spread, 3x slippage, 10% fill rejections."""
    base = run_backtest(bars, params, symbol=symbol, source=source).summary()
    spread_2x = run_backtest(bars, params, symbol=symbol, source=source, spread_multiplier=2.0).summary()
    slip_3x = run_backtest(bars, params, symbol=symbol, source=source, slippage_multiplier=3.0).summary()
    reject_10pct = run_backtest(bars, params, symbol=symbol, source=source, reject_every_n=10).summary()
    return {
        "baseline": base,
        "spread_2x": spread_2x,
        "slippage_3x": slip_3x,
        "fill_reject_10pct": reject_10pct,
    }


def evaluate_qualification_gate(
    source: str,
    wf_summary: dict[str, Any],
    mc_summary: dict[str, Any],
    stress_summary: dict[str, Any],
) -> dict[str, Any]:
    """Fail-closed qualification verdict. NEVER qualifies synthetic data for live/forward promotion."""
    reasons: list[str] = []
    if source != "HISTORICAL_CSV":
        reasons.append(f"Data source is '{source}' (only real broker HISTORICAL_CSV may qualify).")
    if wf_summary["oos_trade_count"] < 200:
        reasons.append(f"Insufficient OOS sample size ({wf_summary['oos_trade_count']} < 200 trades).")
    if wf_summary["oos_profit_factor"] < 1.25:
        reasons.append(f"OOS profit factor below threshold ({wf_summary['oos_profit_factor']} < 1.25).")
    if wf_summary["oos_expectancy_cents"] <= 0:
        reasons.append(f"Non-positive OOS expectancy ({wf_summary['oos_expectancy_cents']} cents).")
    if stress_summary["spread_2x"]["expectancy_cents"] <= 0:
        reasons.append("Strategy turns negative under 2x spread stress test.")
    if mc_summary["p95_max_drawdown_bps"] > 3500:
        reasons.append(f"Monte Carlo P95 drawdown exceeds 35% ({mc_summary['p95_max_drawdown_bps']} bps).")

    qualified = len(reasons) == 0
    return {
        "verdict": "QUALIFIED_FOR_DEMO_FORWARD" if qualified else "NOT_QUALIFIED",
        "qualified": qualified,
        "live_trading_locked": True,
        "reasons": reasons,
    }
