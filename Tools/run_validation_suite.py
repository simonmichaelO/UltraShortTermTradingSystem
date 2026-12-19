#!/usr/bin/env python3
"""CLI runner for Tickframe Offline Backtest, Walk-Forward OOS & Monte Carlo Validation Suite."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from Validation.backtester import StrategyParams, generate_synthetic_bars, load_mt5_csv
from Validation.monte_carlo import evaluate_qualification_gate, run_monte_carlo, run_stress_tests
from Validation.walk_forward import run_walk_forward

ALL_STRATEGIES = [
    "Breakout Continuation",
    "Trend Pullback",
    "Range Reversion",
    "Momentum Expansion",
]


def evaluate_all_strategies(
    csv_path: Path | None = None,
    symbol: str = "EURUSD",
    synthetic_bars: int = 1200,
    trials: int = 1000,
) -> dict[str, Any]:
    if csv_path is not None:
        bars = load_mt5_csv(csv_path)
        source = "HISTORICAL_CSV"
    else:
        bars = generate_synthetic_bars(count=synthetic_bars)
        source = "SYNTHETIC_STRESS_DATA"

    results = []
    for sname in ALL_STRATEGIES:
        wf = run_walk_forward(bars, strategy_name=sname, symbol=symbol, source=source)
        mc = run_monte_carlo(wf["oos_trades"], trials=trials)
        stress = run_stress_tests(bars, StrategyParams(strategy_name=sname), symbol=symbol, source=source)
        gate = evaluate_qualification_gate(source, wf, mc, stress)
        wf_clean = {k: v for k, v in wf.items() if k != "oos_trades"}
        results.append({"strategy": sname, "walk_forward": wf_clean, "monte_carlo": mc, "stress": stress, "qualification": gate})

    return {
        "source": source,
        "symbol": symbol,
        "bar_count": len(bars),
        "overall_shutdown_enabled": False,
        "live_trading_locked": True,
        "strategies": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Tickframe Offline Validation & Qualification Suite.")
    parser.add_argument("--csv", type=Path, default=None, help="Path to real MT5 exported OHLCV CSV")
    parser.add_argument("--symbol", default="EURUSD")
    parser.add_argument("--bars", type=int, default=1200, help="Synthetic bar count if --csv omitted")
    parser.add_argument("--trials", type=int, default=1000, help="Monte Carlo bootstrap trials")
    parser.add_argument("--out", type=Path, default=None, help="Optional JSON output report path")
    args = parser.parse_args()

    report = evaluate_all_strategies(csv_path=args.csv, symbol=args.symbol, synthetic_bars=args.bars, trials=args.trials)
    text = json.dumps(report, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
