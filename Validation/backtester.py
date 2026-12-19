"""Deterministic offline OHLCV backtester enforcing MasterSpecification risk & cost invariants."""
from __future__ import annotations

import csv
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Bar:
    timestamp: int
    day_id: int
    open: float
    high: float
    low: float
    close: float
    spread_points: int = 8
    volume: int = 100


@dataclass(frozen=True)
class StrategyParams:
    strategy_name: str = "Breakout Continuation"
    lookback: int = 12
    stop_mult: float = 1.4
    target_mult: float = 2.4
    risk_bps: int = 200  # 2.00% base; hard capped at 1000 bps (10%)
    max_spread_points: int = 25
    commission_bps: float = 0.7
    slippage_points: int = 2
    max_hold_bars: int = 24


@dataclass
class TradeRecord:
    strategy: str
    direction: str
    entry_bar: int
    exit_bar: int
    entry_price: float
    exit_price: float
    risk_cents: int
    gross_pnl_cents: int
    cost_cents: int
    net_pnl_cents: int
    exit_reason: str
    day_id: int


@dataclass
class BacktestResult:
    source: str
    symbol: str
    strategy: str
    starting_equity_cents: int
    ending_equity_cents: int
    trades: list[TradeRecord] = field(default_factory=list)
    daily_dd_shutdowns: int = 0
    daily_tp_hits: int = 0
    max_daily_dd_bps: int = 0
    max_overall_dd_bps: int = 0
    overall_shutdown: bool = False  # Permanently False per MasterSpecification!
    rejected_cost_entries: int = 0

    def summary(self) -> dict[str, Any]:
        n = len(self.trades)
        wins = [t.net_pnl_cents for t in self.trades if t.net_pnl_cents > 0]
        losses = [-t.net_pnl_cents for t in self.trades if t.net_pnl_cents < 0]
        gross_win = sum(wins)
        gross_loss = sum(losses)
        pf = (gross_win / gross_loss) if gross_loss > 0 else (99.0 if gross_win > 0 else 0.0)
        net = self.ending_equity_cents - self.starting_equity_cents
        expectancy = (net / n) if n > 0 else 0.0
        win_rate = (len(wins) / n) if n > 0 else 0.0
        return {
            "source": self.source,
            "symbol": self.symbol,
            "strategy": self.strategy,
            "trade_count": n,
            "win_rate": round(win_rate, 4),
            "profit_factor": round(pf, 4),
            "expectancy_cents": round(expectancy, 2),
            "starting_equity_cents": self.starting_equity_cents,
            "ending_equity_cents": self.ending_equity_cents,
            "net_pnl_cents": net,
            "daily_dd_shutdowns": self.daily_dd_shutdowns,
            "daily_tp_hits": self.daily_tp_hits,
            "max_daily_dd_bps": self.max_daily_dd_bps,
            "max_overall_dd_bps": self.max_overall_dd_bps,
            "overall_shutdown": False,
            "rejected_cost_entries": self.rejected_cost_entries,
        }


def load_mt5_csv(csv_path: str | Path) -> list[Bar]:
    """Load real MT5-exported OHLCV CSV (timestamp/date,open,high,low,close[,spread,volume])."""
    bars: list[Bar] = []
    with Path(csv_path).open("r", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for idx, row in enumerate(reader):
            ts = int(row.get("timestamp", idx * 60))
            day_id = int(row.get("day_id", ts // 86400))
            bars.append(
                Bar(
                    timestamp=ts,
                    day_id=day_id,
                    open=float(row["open"]),
                    high=float(row["high"]),
                    low=float(row["low"]),
                    close=float(row["close"]),
                    spread_points=int(row.get("spread_points", 8)),
                    volume=int(row.get("volume", 100)),
                )
            )
    return bars


def generate_synthetic_bars(count: int = 1200, base_price: float = 1.08500, seed: int = 42) -> list[Bar]:
    """Deterministic multi-regime synthetic stress bars (TREND/RANGE/EXPANSION/WHIPSAW).
    Explicitly synthetic — NEVER claim real broker edge from synthetic bars.
    """
    bars: list[Bar] = []
    price = base_price
    x = seed & 0x7FFFFFFF
    for i in range(count):
        # Deterministic LCG PRNG for 100% repeatable runs
        x = (1103515245 * x + 12345) & 0x7FFFFFFF
        u = (x / 0x7FFFFFFF) - 0.5
        regime = (i // 150) % 4
        if regime == 0:  # Trend up
            drift = 0.00010 + u * 0.00055
            sp = 8
        elif regime == 1:  # Range mean-reversion
            drift = -0.15 * (price - base_price) + u * 0.00045
            sp = 9
        elif regime == 2:  # Volatility expansion down
            drift = -0.00014 + u * 0.00095
            sp = 14
        else:  # Whipsaw chop
            drift = (0.00035 if i % 2 == 0 else -0.00035) + u * 0.00050
            sp = 12
        o = price
        c = max(0.10, round(o + drift, 5))
        wick = abs(u) * 0.00045 + 0.00010
        h = round(max(o, c) + wick, 5)
        lo = round(min(o, c) - wick, 5)
        ts = 1_760_000_000 + i * 60
        bars.append(Bar(timestamp=ts, day_id=ts // 86400, open=o, high=h, low=lo, close=c, spread_points=sp, volume=100))
        price = c
    return bars


def _atr(bars: list[Bar], idx: int, period: int) -> float:
    start = max(1, idx - period + 1)
    trs = []
    for k in range(start, idx + 1):
        b, prev = bars[k], bars[k - 1]
        trs.append(max(b.high - b.low, abs(b.high - prev.close), abs(b.low - prev.close)))
    return sum(trs) / len(trs) if trs else 0.0005


def _signal_direction(bars: list[Bar], i: int, p: StrategyParams) -> int:
    """Return +1 (BUY), -1 (SELL), or 0 (FLAT) using ONLY bars[0..i] (zero lookahead)."""
    lb = max(5, p.lookback)
    if i < lb + 1:
        return 0
    window = bars[i - lb : i]
    hi = max(b.high for b in window)
    lo = min(b.low for b in window)
    cur = bars[i]
    prev = bars[i - 1]
    sma = sum(b.close for b in window) / len(window)

    if p.strategy_name == "Breakout Continuation":
        if cur.close > hi:
            return 1
        if cur.close < lo:
            return -1
    elif p.strategy_name == "Trend Pullback":
        if cur.close > sma and prev.close < prev.open and cur.close > prev.high:
            return 1
        if cur.close < sma and prev.close > prev.open and cur.close < prev.low:
            return -1
    elif p.strategy_name == "Range Reversion":
        rng = max(1e-6, hi - lo)
        if cur.low <= lo + 0.1 * rng and cur.close > cur.open:
            return 1
        if cur.high >= hi - 0.1 * rng and cur.close < cur.open:
            return -1
    elif p.strategy_name == "Momentum Expansion":
        atr = max(1e-6, _atr(bars, i - 1, lb))
        body = cur.close - cur.open
        if body > 1.35 * atr:
            return 1
        if body < -1.35 * atr:
            return -1
    return 0


def run_backtest(
    bars: list[Bar],
    params: StrategyParams,
    symbol: str = "EURUSD",
    source: str = "SYNTHETIC_STRESS_DATA",
    starting_equity_cents: int = 1_000_000,
    point: float = 0.00001,
    spread_multiplier: float = 1.0,
    slippage_multiplier: float = 1.0,
    reject_every_n: int = 0,
) -> BacktestResult:
    """Execute deterministic backtest enforcing all MasterSpecification risk limits."""
    # Hard risk ceiling: max single trade risk = 10% (1000 bps)
    effective_risk_bps = min(max(10, params.risk_bps), 1000)
    res = BacktestResult(
        source=source,
        symbol=symbol,
        strategy=params.strategy_name,
        starting_equity_cents=starting_equity_cents,
        ending_equity_cents=starting_equity_cents,
        overall_shutdown=False,
    )
    if len(bars) < params.lookback + 5:
        return res

    equity = starting_equity_cents
    overall_peak = equity
    cur_day = bars[0].day_id
    day_start = equity
    day_peak = equity
    daily_dd_latched = False
    daily_tp_latched = False

    open_pos: dict[str, Any] | None = None
    entry_attempts = 0

    for i in range(params.lookback + 1, len(bars)):
        bar = bars[i]
        # Trading-day reset (server day boundary)
        if bar.day_id != cur_day:
            cur_day = bar.day_id
            day_start = equity
            day_peak = equity
            daily_dd_latched = False
            daily_tp_latched = False

        # Manage open position first (SL/TP/Time exit)
        if open_pos is not None:
            d = open_pos["dir"]
            hit_sl = (bar.low <= open_pos["sl"]) if d == 1 else (bar.high >= open_pos["sl"])
            hit_tp = (bar.high >= open_pos["tp"]) if d == 1 else (bar.low <= open_pos["tp"])
            timed_out = (i - open_pos["entry_bar"]) >= params.max_hold_bars
            if hit_sl or hit_tp or timed_out:
                slip = params.slippage_points * slippage_multiplier * point
                if hit_sl:
                    exit_px = open_pos["sl"] - d * slip
                    reason = "SL"
                elif hit_tp:
                    exit_px = open_pos["tp"]
                    reason = "TP"
                else:
                    exit_px = bar.close - d * slip
                    reason = "TIME"
                price_delta = d * (exit_px - open_pos["entry_price"])
                r_mult = price_delta / max(1e-9, open_pos["stop_dist"])
                gross_cents = int(round(open_pos["risk_cents"] * r_mult))
                cost_cents = open_pos["cost_cents"]
                net_cents = gross_cents - cost_cents
                equity = max(100, equity + net_cents)
                res.trades.append(
                    TradeRecord(
                        strategy=params.strategy_name,
                        direction="BUY" if d == 1 else "SELL",
                        entry_bar=open_pos["entry_bar"],
                        exit_bar=i,
                        entry_price=open_pos["entry_price"],
                        exit_price=exit_px,
                        risk_cents=open_pos["risk_cents"],
                        gross_pnl_cents=gross_cents,
                        cost_cents=cost_cents,
                        net_pnl_cents=net_cents,
                        exit_reason=reason,
                        day_id=bar.day_id,
                    )
                )
                open_pos = None

        # Update daily HWM & overall diagnostic DD (overall_shutdown ALWAYS remains False!)
        if equity > day_peak:
            day_peak = equity
        if equity > overall_peak:
            overall_peak = equity
        daily_dd_bps = int(((day_peak - equity) * 10000) // day_peak) if day_peak > 0 and equity < day_peak else 0
        overall_dd_bps = int(((overall_peak - equity) * 10000) // overall_peak) if overall_peak > 0 and equity < overall_peak else 0
        res.max_daily_dd_bps = max(res.max_daily_dd_bps, daily_dd_bps)
        res.max_overall_dd_bps = max(res.max_overall_dd_bps, overall_dd_bps)

        if daily_dd_bps >= 4000 and not daily_dd_latched:
            daily_dd_latched = True
            res.daily_dd_shutdowns += 1
        if day_start > 0 and (equity - day_start) * 10000 // day_start >= 150000 and not daily_tp_latched:
            daily_tp_latched = True
            res.daily_tp_hits += 1

        # New entry evaluation (blocked on daily DD shutdown or daily TP latch; NEVER overall shutdown)
        if open_pos is None and not daily_dd_latched and not daily_tp_latched:
            eff_spread_pts = int(round(bar.spread_points * spread_multiplier))
            if eff_spread_pts > params.max_spread_points:
                res.rejected_cost_entries += 1
                continue
            sig = _signal_direction(bars, i, params)
            if sig != 0:
                entry_attempts += 1
                if reject_every_n > 0 and (entry_attempts % reject_every_n) == 0:
                    continue
                atr = max(5 * point, _atr(bars, i, params.lookback))
                stop_dist = atr * params.stop_mult
                spread_px = eff_spread_pts * point
                slip_px = params.slippage_points * slippage_multiplier * point
                # Refuse trades where transaction costs overwhelm stop distance (>35%)
                if (spread_px + slip_px) > 0.35 * stop_dist:
                    res.rejected_cost_entries += 1
                    continue
                risk_cents = (equity * effective_risk_bps) // 10000
                if risk_cents < 100:
                    continue
                cost_ratio = (spread_px + slip_px) / stop_dist + (params.commission_bps / 10000.0)
                cost_cents = max(1, int(round(risk_cents * cost_ratio)))
                entry_px = bar.close + sig * (spread_px * 0.5 + slip_px)
                open_pos = {
                    "dir": sig,
                    "entry_bar": i,
                    "entry_price": entry_px,
                    "sl": entry_px - sig * stop_dist,
                    "tp": entry_px + sig * (atr * params.target_mult),
                    "stop_dist": stop_dist,
                    "risk_cents": risk_cents,
                    "cost_cents": cost_cents,
                }

    res.ending_equity_cents = equity
    res.overall_shutdown = False
    return res
