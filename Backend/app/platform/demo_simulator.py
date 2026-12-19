"""Continuous background SIMULATED EA loop for live local dashboard evaluation."""
from __future__ import annotations

import math
import threading
import time
from typing import Any

from app.platform.database import CANONICAL_INSTRUMENTS
from app.platform.service import TickframePlatformService

BASE_PRICES = {
    "EURUSD": 1.08420,
    "GBPUSD": 1.26850,
    "USDJPY": 153.420,
    "USDCHF": 0.88150,
    "USDCAD": 1.39410,
    "AUDUSD": 0.65320,
    "NZDUSD": 0.59140,
    "XAUUSD": 2652.40,
    "BTCUSD": 91450.0,
    "ETHUSD": 3185.0,
}


class LiveDemoSimulator:
    """Runs a SIMULATED EA device in-process through the real Bridge Protocol v1 service."""

    def __init__(self, service: TickframePlatformService, device_id: str = "sim-live-ea-01", interval_sec: float = 2.0):
        self.service = service
        self.device_id = device_id
        self.interval_sec = interval_sec
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.device_token: str = ""

    def start(self) -> None:
        reg = self.service.register_device(
            self.device_id, "Tickframe Live SIMULATED EA", environment="SIMULATED", actor_username="simulator"
        )
        self.device_token = reg["device_token"]
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=3.0)

    def _run(self) -> None:
        device = self.service.authenticate_device(self.device_id, self.device_token, protocol_version=1)
        runtime_mode = 2  # PAPER_SIM default for live interactive preview (never LIVE)
        selected_inst = 0
        balance_cents = 1_000_000
        daily_peak = balance_cents
        msg_id = 0
        step = 0
        regimes = ["TREND", "RANGE", "EXPANSION", "QUIET"]
        positions: list[dict[str, Any]] = [
            {
                "ticket": 5001,
                "instrument_index": 0,
                "symbol": "EURUSD",
                "direction": "BUY",
                "is_manual": False,
                "volume_lots": 0.20,
                "entry_price": 1.08390,
                "current_price": 1.08420,
                "sl_price": 1.08240,
                "tp_price": 1.08700,
                "unrealized_pnl_cents": 6000,
                "strategy_name": "Breakout Continuation",
                "opened_at": int(time.time()) - 600,
            },
            {
                "ticket": 5002,
                "instrument_index": 7,
                "symbol": "XAUUSD",
                "direction": "SELL",
                "is_manual": True,
                "volume_lots": 0.10,
                "entry_price": 2653.50,
                "current_price": 2652.40,
                "sl_price": 2660.00,
                "tp_price": 0.0,
                "unrealized_pnl_cents": 1100,
                "strategy_name": "Manual Position",
                "opened_at": int(time.time()) - 1200,
            },
        ]

        while not self._stop.is_set():
            step += 1
            try:
                polled = self.service.poll_commands(device)
                for cmd in polled["commands"]:
                    k = cmd["kind_name"]
                    if k == "SET_OFF":
                        runtime_mode = 0
                    elif k == "SET_MONITOR":
                        runtime_mode = 1
                    elif k == "SET_PAPER_SIM":
                        runtime_mode = 2
                    elif k == "SET_DEMO_CONTROLLED":
                        runtime_mode = 3
                    elif k == "SET_INSTRUMENT":
                        selected_inst = int(cmd["arg_int"])
                    elif k == "EMERGENCY_STOP":
                        runtime_mode = 0
                    elif k == "CLEAR_EMERGENCY":
                        runtime_mode = 2
                    self.service.ack_command(
                        device,
                        int(cmd["command_id"]),
                        {
                            "protocol_version": 1,
                            "status": "CONFIRMED",
                            "runtime_mode": runtime_mode,
                            "error_code": 0,
                            "detail": f"SIMULATED EA applied {k}",
                        },
                    )

                quotes = []
                for idx, sym, broker_sym, _ in CANONICAL_INSTRUMENTS:
                    base = BASE_PRICES[sym]
                    wave = math.sin((step + idx) * 0.35) * (base * 0.0006)
                    bid = round(base + wave, 5 if base < 10 else 2)
                    spread_pts = 7 + ((step + idx) % 6) * 2
                    pt = 0.00001 if base < 10 else (0.01 if base < 5000 else 1.0)
                    ask = round(bid + spread_pts * pt, 5 if base < 10 else 2)
                    quotes.append(
                        {
                            "index": idx,
                            "symbol": broker_sym,
                            "session_open": True,
                            "spread_points": spread_pts,
                            "regime": regimes[(step // 3 + idx) % len(regimes)],
                            "bid": bid,
                            "ask": ask,
                        }
                    )

                floating = 0
                for pos in positions:
                    q = quotes[pos["instrument_index"]]
                    pos["current_price"] = q["bid"] if pos["direction"] == "BUY" else q["ask"]
                    sign = 1 if pos["direction"] == "BUY" else -1
                    scale = 100000 if pos["instrument_index"] < 7 else 100
                    pos["unrealized_pnl_cents"] = int(sign * (pos["current_price"] - pos["entry_price"]) * scale)
                    floating += pos["unrealized_pnl_cents"]

                equity = balance_cents + floating
                daily_peak = max(daily_peak, equity)
                dd_bps = int(((daily_peak - equity) * 10000) // daily_peak) if daily_peak > 0 and equity < daily_peak else 0

                self.service.ingest_heartbeat(
                    device,
                    {
                        "protocol_version": 1,
                        "account_mode": "SIMULATED",
                        "source": "SIMULATED",
                        "account_alias": "sim-hedge-live-preview",
                        "hedging": True,
                        "balance_cents": balance_cents,
                        "equity_cents": equity,
                        "margin_cents": 120000,
                        "daily_peak_cents": daily_peak,
                        "floating_pnl_cents": floating,
                        "daily_pnl_cents": equity - 1_000_000,
                        "aggregate_open_risk_bps": 850,
                        "overall_dd_bps": dd_bps,
                        "runtime_mode": runtime_mode,
                        "selected_instrument": selected_inst,
                        "open_positions": len(positions),
                        "overall_shutdown": False,
                    },
                )
                msg_id += 1
                self.service.ingest_telemetry(
                    device,
                    {
                        "protocol_version": 1,
                        "message_id": msg_id,
                        "source": "SIMULATED",
                        "balance_cents": balance_cents,
                        "equity_cents": equity,
                        "margin_cents": 120000,
                        "daily_dd_bps": dd_bps,
                        "overall_dd_bps": dd_bps,
                        "symbols": quotes,
                        "positions": positions,
                    },
                )
            except Exception:
                pass
            self._stop.wait(self.interval_sec)
