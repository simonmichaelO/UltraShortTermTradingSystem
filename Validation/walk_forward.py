"""Rolling Walk-Forward Calibration & Out-of-Sample (OOS) Validation Harness."""
from __future__ import annotations

from dataclasses import replace
from typing import Any

from Validation.backtester import Bar, StrategyParams, TradeRecord, run_backtest


def run_walk_forward(
    bars: list[Bar],
    strategy_name: str,
    symbol: str = "EURUSD",
    source: str = "SYNTHETIC_STRESS_DATA",
    train_size: int = 300,
    test_size: int = 150,
    lookback_grid: tuple[int, ...] = (8, 12, 18),
    target_mult_grid: tuple[float, ...] = (1.8, 2.4, 3.0),
) -> dict[str, Any]:
    """Rolling train -> unseen OOS walk-forward evaluation (zero lookahead)."""
    folds: list[dict[str, Any]] = []
    oos_trades: list[TradeRecord] = []
    in_sample_pfs: list[float] = []
    oos_pfs: list[float] = []

    cursor = 0
    while cursor + train_size + test_size <= len(bars):
        train_bars = bars[cursor : cursor + train_size]
        test_bars = bars[cursor + train_size : cursor + train_size + test_size]

        best_params = StrategyParams(strategy_name=strategy_name)
        best_score = -1e18
        best_train_summary: dict[str, Any] = {}

        for lb in lookback_grid:
            for tm in target_mult_grid:
                cand = StrategyParams(strategy_name=strategy_name, lookback=lb, target_mult=tm)
                tr = run_backtest(train_bars, cand, symbol=symbol, source=source)
                s = tr.summary()
                score = s["net_pnl_cents"] if s["trade_count"] >= 3 else -1e9
                if score > best_score:
                    best_score = score
                    best_params = cand
                    best_train_summary = s

        oos_res = run_backtest(test_bars, best_params, symbol=symbol, source=source)
        oos_s = oos_res.summary()
        oos_trades.extend(oos_res.trades)
        in_sample_pfs.append(float(best_train_summary.get("profit_factor", 0.0)))
        oos_pfs.append(float(oos_s["profit_factor"]))
        folds.append(
            {
                "fold": len(folds) + 1,
                "chosen_lookback": best_params.lookback,
                "chosen_target_mult": best_params.target_mult,
                "train": best_train_summary,
                "oos": oos_s,
            }
        )
        cursor += test_size

    wins = sum(t.net_pnl_cents for t in oos_trades if t.net_pnl_cents > 0)
    losses = sum(-t.net_pnl_cents for t in oos_trades if t.net_pnl_cents < 0)
    agg_oos_pf = round((wins / losses) if losses > 0 else (99.0 if wins > 0 else 0.0), 4)
    agg_oos_net = sum(t.net_pnl_cents for t in oos_trades)
    agg_oos_exp = round(agg_oos_net / len(oos_trades), 2) if oos_trades else 0.0

    return {
        "source": source,
        "symbol": symbol,
        "strategy": strategy_name,
        "fold_count": len(folds),
        "oos_trade_count": len(oos_trades),
        "oos_net_pnl_cents": agg_oos_net,
        "oos_expectancy_cents": agg_oos_exp,
        "oos_profit_factor": agg_oos_pf,
        "avg_train_pf": round(sum(in_sample_pfs) / len(in_sample_pfs), 4) if in_sample_pfs else 0.0,
        "avg_oos_pf": round(sum(oos_pfs) / len(oos_pfs), 4) if oos_pfs else 0.0,
        "folds": folds,
        "oos_trades": oos_trades,
    }
