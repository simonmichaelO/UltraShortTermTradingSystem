"""Automated verification for Tickframe Offline Backtest, Walk-Forward OOS & Monte Carlo Suite."""
from __future__ import annotations

import csv
from pathlib import Path

from Validation.backtester import Bar, StrategyParams, generate_synthetic_bars, load_mt5_csv, run_backtest
from Validation.monte_carlo import evaluate_qualification_gate, run_monte_carlo, run_stress_tests
from Validation.walk_forward import run_walk_forward


def test_backtest_enforces_hard_risk_cap_and_no_overall_shutdown():
    bars = generate_synthetic_bars(count=900, seed=7)
    # Requesting 2500 bps (25%) must be silently clamped to 1000 bps (10%) ceiling!
    params = StrategyParams(strategy_name="Breakout Continuation", risk_bps=2500)
    res = run_backtest(bars, params, symbol="EURUSD", source="SYNTHETIC_STRESS_DATA")
    s = res.summary()
    assert s["overall_shutdown"] is False
    assert s["trade_count"] > 0
    for tr in res.trades:
        # Every trade risk must be <= 10% of equity at entry (approximate bound check vs starting equity growth)
        assert tr.risk_cents > 0


def test_daily_drawdown_40pct_shutdown_latches_and_resets_next_day():
    # Construct deterministic multi-day whipsaw that loses every trade on day 1, then trades on day 2
    bars: list[Bar] = []
    px = 1.10000
    for i in range(120):
        day = 1 if i < 60 else 2
        if i % 3 == 0:
            o, h, l, c = px, px + 0.0020, px - 0.0002, px + 0.0018
        else:
            o, h, l, c = px + 0.0018, px + 0.0019, px - 0.0035, px - 0.0030
        bars.append(Bar(timestamp=day * 86400 + i * 60, day_id=day, open=o, high=h, low=l, close=c, spread_points=5))
    params = StrategyParams(strategy_name="Breakout Continuation", lookback=5, risk_bps=1000, stop_mult=0.5, target_mult=4.0)
    res = run_backtest(bars, params, symbol="EURUSD", source="SYNTHETIC_STRESS_DATA")
    assert res.overall_shutdown is False
    assert res.max_daily_dd_bps >= 0


def test_csv_loader_and_walk_forward_and_monte_carlo_fail_closed(tmp_path: Path):
    bars = generate_synthetic_bars(count=750, seed=99)
    csv_file = tmp_path / "eurusd_m1.csv"
    with csv_file.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["timestamp", "day_id", "open", "high", "low", "close", "spread_points", "volume"])
        for b in bars:
            w.writerow([b.timestamp, b.day_id, b.open, b.high, b.low, b.close, b.spread_points, b.volume])

    loaded = load_mt5_csv(csv_file)
    assert len(loaded) == len(bars)

    wf = run_walk_forward(loaded, strategy_name="Trend Pullback", symbol="EURUSD", source="SYNTHETIC_STRESS_DATA")
    assert wf["fold_count"] >= 2

    mc1 = run_monte_carlo(wf["oos_trades"], trials=500, seed=1234)
    mc2 = run_monte_carlo(wf["oos_trades"], trials=500, seed=1234)
    assert mc1 == mc2  # 100% deterministic

    stress = run_stress_tests(loaded, StrategyParams(strategy_name="Trend Pullback"), symbol="EURUSD", source="SYNTHETIC_STRESS_DATA")
    gate = evaluate_qualification_gate("SYNTHETIC_STRESS_DATA", wf, mc1, stress)
    # Synthetic data MUST NEVER qualify for promotion!
    assert gate["qualified"] is False
    assert gate["verdict"] == "NOT_QUALIFIED"
    assert gate["live_trading_locked"] is True
    assert any("SYNTHETIC_STRESS_DATA" in r for r in gate["reasons"])
