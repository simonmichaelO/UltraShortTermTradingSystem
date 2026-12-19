#!/usr/bin/env python3
"""Milestone 5: Complete End-to-End DEMO/SIMULATED Platform Runner.

Drives real compiled native EA Operational Runtime + Bridge Protocol v1 state
against the real Tickframe Operational Backend HTTP server & SQLite database.
Explicitly labeled SIMULATED throughout; never touches any real broker.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "Backend"))

from app.platform.database import CANONICAL_INSTRUMENTS, TickframeDatabase
from app.platform.http_server import create_http_server
from app.platform.security import totp_code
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


def run_native_ea_sim_step() -> dict[str, Any]:
    """Verify native EA runtime + Bridge Protocol v1 headers execute in C++17."""
    cmd = [sys.executable, str(REPO_ROOT / "EA/Tests/Stage2RecoveryOwner/check_bridge_protocol.py")]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    return {
        "native_bridge_verified": proc.returncode == 0,
        "summary": proc.stdout.strip().splitlines()[:2] if proc.stdout else [],
    }


def build_sim_quotes(step: int) -> list[dict[str, Any]]:
    quotes = []
    regimes = ["TREND", "RANGE", "EXPANSION", "QUIET"]
    for idx, sym, broker_sym, _ in CANONICAL_INSTRUMENTS:
        base = BASE_PRICES[sym]
        wave = math.sin((step + idx) * 0.45) * (base * 0.0008)
        bid = round(base + wave, 5 if base < 10 else 2)
        spread_pts = 8 + (idx % 5) * 3
        point = 0.00001 if base < 10 else (0.01 if base < 5000 else 1.0)
        ask = round(bid + spread_pts * point, 5 if base < 10 else 2)
        quotes.append(
            {
                "index": idx,
                "symbol": broker_sym,
                "session_open": True,
                "spread_points": spread_pts,
                "regime": regimes[(step + idx) % len(regimes)],
                "bid": bid,
                "ask": ask,
            }
        )
    return quotes


def run_end_to_end_simulation(
    db_path: Path | None = None,
    steps: int = 8,
    verify_native: bool = True,
) -> dict[str, Any]:
    tmp_ctx = tempfile.TemporaryDirectory() if db_path is None else None
    resolved_db = db_path if db_path is not None else Path(tmp_ctx.name) / "sim_platform.db"

    db = TickframeDatabase(resolved_db)
    svc = TickframePlatformService(db)
    owner = svc.create_user("sim_owner", "SimOwnerPassStrong1!", role="OWNER", enable_totp=True)
    server = create_http_server("127.0.0.1", 0, svc, max_requests_per_min=1000)
    port = server.server_address[1]
    base_url = f"http://127.0.0.1:{port}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    report: dict[str, Any] = {
        "source": "SIMULATED",
        "environment": "DEMO_ONLY",
        "live_trading_locked": True,
        "native_check": run_native_ea_sim_step() if verify_native else {"skipped": True},
        "scenarios": {},
    }

    try:
        with httpx.Client(timeout=15.0) as client:
            # 1. Authenticated login with 2FA TOTP
            login_resp = client.post(
                f"{base_url}/api/v1/auth/login",
                json={
                    "username": "sim_owner",
                    "password": "SimOwnerPassStrong1!",
                    "totp_code": totp_code(owner["totp_secret"]),
                },
            )
            assert login_resp.status_code == 200
            auth = {"Authorization": f"Bearer {login_resp.json()['token']}"}

            # 2. Register SIMULATED EA device
            dev = client.post(
                f"{base_url}/api/v1/ea/devices",
                headers=auth,
                json={"device_id": "sim-ea-01", "label": "Tickframe E2E Simulator EA", "environment": "SIMULATED"},
            ).json()
            dev_hdrs = {
                "X-Tickframe-Protocol": "1",
                "X-Tickframe-Device-Id": "sim-ea-01",
                "X-Tickframe-Device-Token": dev["device_token"],
            }

            # Simulated EA runtime state
            runtime_mode = 0  # OFF on startup (never auto-live!)
            selected_inst = 0
            balance_cents = 1_000_000  # $10,000.00 simulated
            daily_peak_cents = balance_cents
            positions: list[dict[str, Any]] = [
                {
                    "ticket": 7001,
                    "instrument_index": 0,
                    "symbol": "EURUSD",
                    "direction": "BUY",
                    "is_manual": True,
                    "volume_lots": 0.10,
                    "entry_price": 1.08400,
                    "current_price": 1.08420,
                    "sl_price": 1.08250,
                    "tp_price": 0.0,
                    "unrealized_pnl_cents": 2000,
                    "strategy_name": "Manual Position",
                    "opened_at": int(time.time()) - 900,
                }
            ]
            closed_trades: list[dict[str, Any]] = []
            msg_seq = 0
            confirmed_commands: list[str] = []

            # Queue realistic operator command sequence
            live_attempt = client.post(
                f"{base_url}/api/v1/commands",
                headers=auth,
                json={"device_id": "sim-ea-01", "kind": "SET_LIVE_AUTO", "confirmed": True},
            )
            report["scenarios"]["live_refusal"] = {
                "status_code": live_attempt.status_code,
                "error": live_attempt.json().get("error"),
            }

            queued_plan = [
                (1, "SET_PAPER_SIM", 0, True),
                (2, "SET_INSTRUMENT", 7, True),  # Switch active entry instrument to XAUUSD
                (3, "SET_DEMO_CONTROLLED", 0, True),
                (6, "EMERGENCY_STOP", 0, True),
                (7, "CLEAR_EMERGENCY", 0, True),
            ]

            for step in range(1, steps + 1):
                for plan_step, kind, arg_int, conf in queued_plan:
                    if plan_step == step:
                        qc = client.post(
                            f"{base_url}/api/v1/commands",
                            headers=auth,
                            json={
                                "device_id": "sim-ea-01",
                                "kind": kind,
                                "arg_int": arg_int,
                                "confirmed": conf,
                                "idempotency_key": f"sim-{step}-{kind}",
                            },
                        )
                        assert qc.status_code == 201

                # EA polls commands -> executes -> sends explicit CONFIRMED ACK
                polled = client.post(f"{base_url}/api/v1/bridge/commands/poll", headers=dev_hdrs, json={}).json()
                for cmd_obj in polled["commands"]:
                    k = cmd_obj["kind_name"]
                    if k == "SET_PAPER_SIM":
                        runtime_mode = 2
                    elif k == "SET_DEMO_CONTROLLED":
                        runtime_mode = 3
                    elif k == "SET_INSTRUMENT":
                        selected_inst = int(cmd_obj["arg_int"])
                    elif k == "EMERGENCY_STOP":
                        runtime_mode = 0
                    elif k == "CLEAR_EMERGENCY":
                        runtime_mode = 2
                    ack = client.post(
                        f"{base_url}/api/v1/bridge/commands/{cmd_obj['command_id']}/ack",
                        headers=dev_hdrs,
                        json={
                            "protocol_version": 1,
                            "status": "CONFIRMED",
                            "runtime_mode": runtime_mode,
                            "error_code": 0,
                            "detail": f"SIMULATED EA applied {k}",
                        },
                    )
                    assert ack.status_code == 200
                    confirmed_commands.append(k)

                quotes = build_sim_quotes(step)
                # Open a simulated EA position when in DEMO_CONTROLLED on XAUUSD (step 4)
                if step == 4 and runtime_mode == 3:
                    xau = quotes[selected_inst]
                    positions.append(
                        {
                            "ticket": 7002,
                            "instrument_index": selected_inst,
                            "symbol": xau["symbol"],
                            "direction": "BUY",
                            "is_manual": False,
                            "volume_lots": 0.15,
                            "entry_price": xau["ask"],
                            "current_price": xau["bid"],
                            "sl_price": round(xau["ask"] - 6.0, 2),
                            "tp_price": round(xau["ask"] + 12.0, 2),
                            "unrealized_pnl_cents": -330,
                            "strategy_name": "Breakout Continuation",
                            "opened_at": int(time.time()),
                        }
                    )
                # Close simulated EA position at step 5 with profit + fees
                new_closed = []
                if step == 5:
                    for pos in list(positions):
                        if pos["ticket"] == 7002:
                            positions.remove(pos)
                            realized = 8400
                            fees = 180
                            balance_cents += realized - fees
                            tr = {
                                "ticket": 7002,
                                "instrument_index": pos["instrument_index"],
                                "symbol": pos["symbol"],
                                "direction": pos["direction"],
                                "is_manual": False,
                                "volume_lots": pos["volume_lots"],
                                "entry_price": pos["entry_price"],
                                "exit_price": round(pos["entry_price"] + 5.60, 2),
                                "realized_pnl_cents": realized,
                                "fees_cents": fees,
                                "strategy_name": pos["strategy_name"],
                                "exit_reason": "SIMULATED_TP_PARTIAL",
                                "opened_at": pos["opened_at"],
                                "closed_at": int(time.time()),
                            }
                            new_closed.append(tr)
                            closed_trades.append(tr)

                # Update floating P/L for open positions (including manual position still protected!)
                floating = 0
                for pos in positions:
                    q = quotes[pos["instrument_index"]]
                    pos["current_price"] = q["bid"]
                    delta = int((pos["current_price"] - pos["entry_price"]) * (100000 if pos["instrument_index"] < 7 else 100))
                    pos["unrealized_pnl_cents"] = delta
                    floating += delta
                equity_cents = balance_cents + floating
                daily_peak_cents = max(daily_peak_cents, equity_cents)
                daily_dd_bps = int(((daily_peak_cents - equity_cents) * 10000) // daily_peak_cents) if daily_peak_cents > 0 else 0

                # Send Heartbeat
                hb = client.post(
                    f"{base_url}/api/v1/bridge/heartbeat",
                    headers=dev_hdrs,
                    json={
                        "protocol_version": 1,
                        "account_mode": "SIMULATED",
                        "source": "SIMULATED",
                        "account_alias": "sim-hedge-demo-01",
                        "hedging": True,
                        "balance_cents": balance_cents,
                        "equity_cents": equity_cents,
                        "margin_cents": 85000 * len(positions),
                        "daily_peak_cents": daily_peak_cents,
                        "floating_pnl_cents": floating,
                        "daily_pnl_cents": equity_cents - 1_000_000,
                        "aggregate_open_risk_bps": 450 * len(positions),
                        "overall_dd_bps": daily_dd_bps,
                        "runtime_mode": runtime_mode,
                        "selected_instrument": selected_inst,
                        "open_positions": len(positions),
                        "overall_shutdown": False,
                    },
                )
                assert hb.status_code == 200

                # Send Telemetry + test duplicate message_id suppression on step 4
                msg_seq += 1
                tel_body = {
                    "protocol_version": 1,
                    "message_id": msg_seq,
                    "source": "SIMULATED",
                    "balance_cents": balance_cents,
                    "equity_cents": equity_cents,
                    "margin_cents": 85000 * len(positions),
                    "daily_dd_bps": daily_dd_bps,
                    "overall_dd_bps": daily_dd_bps,
                    "symbols": quotes,
                    "positions": positions,
                    "closed_trades": new_closed,
                    "strategies": [
                        {
                            "id": 0, "name": "Breakout Continuation", "enabled": True,
                            "regime_fit": ["TREND", "EXPANSION"], "setup_score": 74 if step % 2 == 0 else 41,
                            "status": "QUALIFIED" if step == 4 else "WATCHING",
                            "explanation": "SIMULATED uncalibrated baseline tracking M1/M5 expansion on selected instrument.",
                        },
                        {
                            "id": 1, "name": "Trend Pullback", "enabled": True,
                            "regime_fit": ["TREND"], "setup_score": 52, "status": "WATCHING",
                            "explanation": "SIMULATED uncalibrated baseline monitoring pullback depth.",
                        },
                        {
                            "id": 2, "name": "Range Reversion", "enabled": True,
                            "regime_fit": ["RANGE"], "setup_score": 30, "status": "IDLE",
                            "explanation": "SIMULATED uncalibrated baseline waiting for range regime.",
                        },
                        {
                            "id": 3, "name": "Momentum Expansion", "enabled": True,
                            "regime_fit": ["EXPANSION"], "setup_score": 68, "status": "WATCHING",
                            "explanation": "SIMULATED uncalibrated baseline measuring 1s+5s thrust.",
                        },
                    ],
                }
                t_res = client.post(f"{base_url}/api/v1/bridge/telemetry", headers=dev_hdrs, json=tel_body)
                assert t_res.status_code == 200 and t_res.json()["duplicate_ignored"] is False
                if step == 4:
                    dup_res = client.post(f"{base_url}/api/v1/bridge/telemetry", headers=dev_hdrs, json=tel_body)
                    report["scenarios"]["duplicate_suppression"] = dup_res.json()["duplicate_ignored"] is True

            # 3. Disconnect & Reconnect Scenario
            with db.connect() as conn:
                conn.execute("UPDATE ea_instances SET last_heartbeat_at = ? WHERE device_id = 'sim-ea-01'", (int(time.time()) - 45,))
            ov_disc = client.get(f"{base_url}/api/v1/overview", headers=auth).json()
            assert ov_disc["ea"]["connection_status"] == "DISCONNECTED"

            # Reconnect with fresh heartbeat
            reconn = client.post(
                f"{base_url}/api/v1/bridge/heartbeat",
                headers=dev_hdrs,
                json={
                    "protocol_version": 1,
                    "account_mode": "SIMULATED",
                    "source": "SIMULATED",
                    "account_alias": "sim-hedge-demo-01",
                    "hedging": True,
                    "balance_cents": balance_cents,
                    "equity_cents": balance_cents + 2000,
                    "margin_cents": 85000,
                    "daily_peak_cents": daily_peak_cents,
                    "runtime_mode": runtime_mode,
                    "selected_instrument": selected_inst,
                    "open_positions": len(positions),
                    "overall_shutdown": False,
                },
            )
            assert reconn.status_code == 200
            ov_final = client.get(f"{base_url}/api/v1/overview", headers=auth).json()
            tr_final = client.get(f"{base_url}/api/v1/trading", headers=auth).json()
            rk_final = client.get(f"{base_url}/api/v1/risk", headers=auth).json()
            al_final = client.get(f"{base_url}/api/v1/alerts", headers=auth).json()
            au_final = client.get(f"{base_url}/api/v1/audit", headers=auth).json()

            report["scenarios"]["commands_confirmed"] = confirmed_commands
            report["scenarios"]["disconnect_detected"] = ov_disc["ea"]["connection_status"] == "DISCONNECTED"
            report["scenarios"]["reconnected"] = ov_final["ea"]["connection_status"] == "CONNECTED"
            report["scenarios"]["manual_position_preserved_on_emergency_stop"] = any(
                p["is_manual"] == 1 and p["ticket"] == 7001 for p in tr_final["positions"]
            )
            report["scenarios"]["closed_trades_recorded"] = len(tr_final["trade_history"])
            report["scenarios"]["overall_shutdown_false"] = rk_final["overall_shutdown"] is False
            report["scenarios"]["disconnect_alert_created"] = any(a["code"] == "EA_DISCONNECTED" for a in al_final["alerts"])
            report["scenarios"]["audit_event_count"] = len(au_final["audit_events"])
            report["scenarios"]["final_source_tag"] = ov_final["source_tag"]
            report["passed"] = (
                report["scenarios"]["live_refusal"]["status_code"] == 403
                and report["scenarios"]["duplicate_suppression"] is True
                and report["scenarios"]["disconnect_detected"] is True
                and report["scenarios"]["reconnected"] is True
                and report["scenarios"]["manual_position_preserved_on_emergency_stop"] is True
                and report["scenarios"]["closed_trades_recorded"] == 1
                and report["scenarios"]["overall_shutdown_false"] is True
                and report["scenarios"]["disconnect_alert_created"] is True
                and report["scenarios"]["final_source_tag"] == "SIMULATED"
                and (not verify_native or report["native_check"]["native_bridge_verified"] is True)
            )
    finally:
        server.shutdown()
        server.server_close()
        if tmp_ctx is not None:
            tmp_ctx.cleanup()
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Tickframe Milestone 5 End-to-End DEMO/SIMULATED Runner.")
    parser.add_argument("--db", type=Path, default=None, help="Optional persistent SQLite DB path")
    parser.add_argument("--steps", type=int, default=8)
    parser.add_argument("--skip-native", action="store_true")
    args = parser.parse_args()
    result = run_end_to_end_simulation(db_path=args.db, steps=args.steps, verify_native=not args.skip_native)
    print(json.dumps(result, indent=2))
    return 0 if result.get("passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
