"""Comprehensive end-to-end tests for Tickframe Operational Platform Backend (Milestone 3)."""
from __future__ import annotations

import threading
import time
from pathlib import Path

import httpx
import pytest

from app.platform.database import TickframeDatabase
from app.platform.http_server import create_http_server
from app.platform.security import totp_code
from app.platform.service import TickframePlatformService


@pytest.fixture()
def platform_env(tmp_path: Path):
    db_path = tmp_path / "tickframe.db"
    db = TickframeDatabase(db_path)
    svc = TickframePlatformService(db)
    owner = svc.create_user("owner_demo", "CorrectHorseBattery1!", role="OWNER", enable_totp=True)
    viewer = svc.create_user("viewer_demo", "ViewerPassStrong99!", role="VIEWER", enable_totp=False)
    server = create_http_server("127.0.0.1", 0, svc, max_requests_per_min=500)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield {
            "base_url": f"http://127.0.0.1:{port}",
            "db": db,
            "db_path": db_path,
            "svc": svc,
            "owner": owner,
            "viewer": viewer,
            "tmp_path": tmp_path,
        }
    finally:
        server.shutdown()
        server.server_close()


def _login(client: httpx.Client, base_url: str, username: str, password: str, totp: str | None = None) -> httpx.Response:
    body = {"username": username, "password": password}
    if totp is not None:
        body["totp_code"] = totp
    return client.post(f"{base_url}/api/v1/auth/login", json=body)


def test_auth_2fa_rbac_and_logout(platform_env):
    base = platform_env["base_url"]
    owner = platform_env["owner"]
    with httpx.Client() as client:
        assert client.get(f"{base}/api/v1/health").json()["live_trading_locked"] is True

        # Missing 2FA must fail for TOTP-enabled owner
        r_no_totp = _login(client, base, "owner_demo", "CorrectHorseBattery1!")
        assert r_no_totp.status_code == 401
        assert r_no_totp.json()["error"] == "TOTP_REQUIRED"

        # Wrong 2FA must fail
        r_bad_totp = _login(client, base, "owner_demo", "CorrectHorseBattery1!", "000000")
        assert r_bad_totp.status_code == 401

        # Valid 2FA succeeds
        code = totp_code(owner["totp_secret"])
        r_ok = _login(client, base, "owner_demo", "CorrectHorseBattery1!", code)
        assert r_ok.status_code == 200
        owner_tok = r_ok.json()["token"]

        # Viewer logs in without 2FA
        v_ok = _login(client, base, "viewer_demo", "ViewerPassStrong99!")
        assert v_ok.status_code == 200
        viewer_tok = v_ok.json()["token"]

        # Viewer cannot register devices or queue commands
        r_dev_forbid = client.post(
            f"{base}/api/v1/ea/devices",
            headers={"Authorization": f"Bearer {viewer_tok}"},
            json={"device_id": "ea-1", "label": "Demo EA", "environment": "DEMO"},
        )
        assert r_dev_forbid.status_code == 403

        r_cmd_forbid = client.post(
            f"{base}/api/v1/commands",
            headers={"Authorization": f"Bearer {viewer_tok}"},
            json={"device_id": "ea-1", "kind": "SET_PAPER_SIM"},
        )
        assert r_cmd_forbid.status_code == 403

        # Logout revokes token
        assert client.post(f"{base}/api/v1/auth/logout", headers={"Authorization": f"Bearer {owner_tok}"}).status_code == 200
        assert client.get(f"{base}/api/v1/overview", headers={"Authorization": f"Bearer {owner_tok}"}).status_code == 401


def test_bridge_v1_telemetry_command_lifecycle_and_safety(platform_env):
    base = platform_env["base_url"]
    owner = platform_env["owner"]
    db: TickframeDatabase = platform_env["db"]

    with httpx.Client() as client:
        tok = _login(client, base, "owner_demo", "CorrectHorseBattery1!", totp_code(owner["totp_secret"])).json()["token"]
        auth = {"Authorization": f"Bearer {tok}"}

        # Register DEMO device — raw secret must NOT be stored plaintext in DB
        reg = client.post(
            f"{base}/api/v1/ea/devices",
            headers=auth,
            json={"device_id": "mt5-demo-01", "label": "MT5 Demo Terminal #1", "environment": "DEMO"},
        )
        assert reg.status_code == 201
        dev_tok = reg.json()["device_token"]
        with db.connect() as conn:
            stored_hash = conn.execute("SELECT token_hash FROM devices WHERE device_id = 'mt5-demo-01'").fetchone()["token_hash"]
            assert stored_hash != dev_tok

        dev_hdrs = {
            "X-Tickframe-Protocol": "1",
            "X-Tickframe-Device-Id": "mt5-demo-01",
            "X-Tickframe-Device-Token": dev_tok,
        }

        # Protocol version mismatch rejected
        bad_proto = client.post(
            f"{base}/api/v1/bridge/heartbeat",
            headers={**dev_hdrs, "X-Tickframe-Protocol": "2"},
            json={"protocol_version": 2, "account_mode": "DEMO"},
        )
        assert bad_proto.status_code == 426

        # LIVE account permanently rejected
        live_hb = client.post(
            f"{base}/api/v1/bridge/heartbeat",
            headers=dev_hdrs,
            json={"protocol_version": 1, "account_mode": "LIVE", "overall_shutdown": False},
        )
        assert live_hb.status_code == 403
        assert live_hb.json()["error"] == "LIVE_ACCOUNT_FORBIDDEN"

        # overall_shutdown=True rejected per MasterSpecification
        bad_pol = client.post(
            f"{base}/api/v1/bridge/heartbeat",
            headers=dev_hdrs,
            json={"protocol_version": 1, "account_mode": "DEMO", "overall_shutdown": True},
        )
        assert bad_pol.status_code == 400

        # Valid DEMO heartbeat succeeds
        hb = client.post(
            f"{base}/api/v1/bridge/heartbeat",
            headers=dev_hdrs,
            json={
                "protocol_version": 1,
                "account_mode": "DEMO",
                "source": "MT5_DEMO",
                "account_alias": "demo-hedge-01",
                "hedging": True,
                "balance_cents": 1000000,
                "equity_cents": 1012500,
                "margin_cents": 150000,
                "daily_peak_cents": 1020000,
                "floating_pnl_cents": 12500,
                "daily_pnl_cents": 12500,
                "aggregate_open_risk_bps": 1200,
                "runtime_mode": 2,
                "selected_instrument": 0,
                "open_positions": 2,
                "overall_shutdown": False,
            },
        )
        assert hb.status_code == 200
        assert hb.json()["overall_shutdown"] is False

        # Telemetry with EA + manual hedged positions, trade history, strategy status & alerts
        tel_payload = {
            "protocol_version": 1,
            "message_id": 1,
            "source": "MT5_DEMO",
            "balance_cents": 1000000,
            "equity_cents": 1012500,
            "margin_cents": 150000,
            "daily_dd_bps": 73,
            "overall_dd_bps": 73,
            "symbols": [
                {"index": 0, "symbol": "EURUSD", "session_open": True, "spread_points": 8, "regime": "TREND", "bid": 1.08420, "ask": 1.08428},
                {"index": 7, "symbol": "XAUUSD", "session_open": True, "spread_points": 22, "regime": "EXPANSION", "bid": 2651.20, "ask": 2651.42},
            ],
            "positions": [
                {
                    "ticket": 9001, "instrument_index": 0, "symbol": "EURUSD", "direction": "BUY",
                    "is_manual": False, "volume_lots": 0.25, "entry_price": 1.08350, "current_price": 1.08420,
                    "sl_price": 1.08200, "tp_price": 1.08650, "unrealized_pnl_cents": 17500, "strategy_name": "Breakout Continuation",
                },
                {
                    "ticket": 9002, "instrument_index": 0, "symbol": "EURUSD", "direction": "SELL",
                    "is_manual": True, "volume_lots": 0.10, "entry_price": 1.08370, "current_price": 1.08428,
                    "sl_price": 1.08520, "tp_price": 0.0, "unrealized_pnl_cents": -5000, "strategy_name": "Manual Position",
                },
            ],
            "closed_trades": [
                {
                    "ticket": 8999, "instrument_index": 7, "symbol": "XAUUSD", "direction": "BUY",
                    "is_manual": False, "volume_lots": 0.10, "entry_price": 2645.0, "exit_price": 2650.5,
                    "realized_pnl_cents": 5500, "fees_cents": 120, "strategy_name": "Momentum Expansion", "exit_reason": "TP_HIT",
                    "opened_at": int(time.time()) - 1800, "closed_at": int(time.time()) - 600,
                }
            ],
            "alerts": [
                {"severity": "INFO", "code": "ENTRY_FILLED", "title": "Demo Position Confirmed", "detail": "Ticket 9001 confirmed on MT5_DEMO."}
            ],
        }
        t1 = client.post(f"{base}/api/v1/bridge/telemetry", headers=dev_hdrs, json=tel_payload)
        assert t1.status_code == 200 and t1.json()["duplicate_ignored"] is False

        # Duplicate message_id must be suppressed cleanly!
        t_dup = client.post(f"{base}/api/v1/bridge/telemetry", headers=dev_hdrs, json=tel_payload)
        assert t_dup.status_code == 200 and t_dup.json()["duplicate_ignored"] is True

        # SET_LIVE_AUTO permanently refused!
        r_live = client.post(
            f"{base}/api/v1/commands",
            headers=auth,
            json={"device_id": "mt5-demo-01", "kind": "SET_LIVE_AUTO", "confirmed": True},
        )
        assert r_live.status_code == 403
        assert r_live.json()["error"] == "LIVE_TRADING_LOCKED"

        # EMERGENCY_STOP requires explicit confirmation
        r_estop_unconf = client.post(
            f"{base}/api/v1/commands",
            headers=auth,
            json={"device_id": "mt5-demo-01", "kind": "EMERGENCY_STOP", "confirmed": False},
        )
        assert r_estop_unconf.status_code == 400

        # Queue SET_DEMO_CONTROLLED with idempotency key -> ACCEPTED -> DELIVERED -> CONFIRMED
        r_cmd = client.post(
            f"{base}/api/v1/commands",
            headers=auth,
            json={"device_id": "mt5-demo-01", "kind": "SET_DEMO_CONTROLLED", "confirmed": True, "idempotency_key": "idem-demo-1"},
        )
        assert r_cmd.status_code == 201
        cid = r_cmd.json()["command_id"]
        assert r_cmd.json()["status"] == "ACCEPTED"

        # Duplicate idempotency_key returns same command without duplicating
        r_cmd_dup = client.post(
            f"{base}/api/v1/commands",
            headers=auth,
            json={"device_id": "mt5-demo-01", "kind": "SET_DEMO_CONTROLLED", "confirmed": True, "idempotency_key": "idem-demo-1"},
        )
        assert r_cmd_dup.json()["command_id"] == cid

        # EA polls command -> transitions ACCEPTED -> DELIVERED + wire format
        polled = client.post(f"{base}/api/v1/bridge/commands/poll", headers=dev_hdrs, json={})
        assert polled.status_code == 200
        assert len(polled.json()["commands"]) == 1
        assert polled.json()["commands"][0]["status"] == "DELIVERED"
        assert polled.json()["wire"] == f"CMD|{cid}|9|0"

        # EA acknowledges command -> CONFIRMED
        ack = client.post(
            f"{base}/api/v1/bridge/commands/{cid}/ack",
            headers=dev_hdrs,
            json={"protocol_version": 1, "status": "CONFIRMED", "runtime_mode": 3, "error_code": 0, "detail": "DEMO_CONTROLLED active"},
        )
        assert ack.status_code == 200

        # Verify Overview, Trading, Risk, Commands, Audit views
        ov = client.get(f"{base}/api/v1/overview", headers=auth).json()
        assert ov["ea"]["connection_status"] == "CONNECTED"
        assert ov["ea"]["runtime_mode_name"] == "DEMO_CONTROLLED"
        assert ov["open_positions_count"] == 2
        assert ov["source_tag"] == "MT5_DEMO"

        tr = client.get(f"{base}/api/v1/trading", headers=auth).json()
        assert len(tr["positions"]) == 2
        assert any(p["is_manual"] == 1 for p in tr["positions"])
        assert len(tr["trade_history"]) == 1

        rk = client.get(f"{base}/api/v1/risk", headers=auth).json()
        assert rk["overall_shutdown"] is False
        assert rk["limits"]["max_single_trade_risk_bps"] == 1000
        assert rk["limits"]["daily_drawdown_shutdown_bps"] == 4000
        assert rk["limits"]["daily_profit_target_bps"] == 150000

        audit = client.get(f"{base}/api/v1/audit", headers=auth).json()["audit_events"]
        assert any(ev["outcome"] == "REFUSED_LIVE_LOCKED" for ev in audit)
        assert any(ev["action"] == "ACK_COMMAND" and ev["outcome"] == "CONFIRMED" for ev in audit)

        # Online backup & retention check
        bkp = db.backup_to(platform_env["tmp_path"] / "backup.db")
        assert bkp.exists() and bkp.stat().st_size > 0
        pruned = db.prune_retention(telemetry_max_rows=500)
        assert pruned["telemetry_pruned"] == 0


def test_disconnect_timeout_and_rate_limit(platform_env):
    base = platform_env["base_url"]
    owner = platform_env["owner"]
    db: TickframeDatabase = platform_env["db"]
    with httpx.Client() as client:
        tok = _login(client, base, "owner_demo", "CorrectHorseBattery1!", totp_code(owner["totp_secret"])).json()["token"]
        auth = {"Authorization": f"Bearer {tok}"}
        reg = client.post(
            f"{base}/api/v1/ea/devices",
            headers=auth,
            json={"device_id": "mt5-timeout-01", "label": "Timeout Test EA", "environment": "SIMULATED"},
        ).json()
        dev_hdrs = {
            "X-Tickframe-Protocol": "1",
            "X-Tickframe-Device-Id": "mt5-timeout-01",
            "X-Tickframe-Device-Token": reg["device_token"],
        }
        client.post(
            f"{base}/api/v1/bridge/heartbeat",
            headers=dev_hdrs,
            json={"protocol_version": 1, "account_mode": "SIMULATED", "source": "SIMULATED", "overall_shutdown": False},
        )
        # Backdate last_heartbeat_at by 60s to trigger timeout detection
        with db.connect() as conn:
            conn.execute("UPDATE ea_instances SET last_heartbeat_at = ? WHERE device_id = 'mt5-timeout-01'", (int(time.time()) - 60,))
        ov = client.get(f"{base}/api/v1/overview", headers=auth).json()
        assert ov["ea"]["connection_status"] == "DISCONNECTED"
        alerts = client.get(f"{base}/api/v1/alerts", headers=auth).json()["alerts"]
        assert any(a["code"] == "EA_DISCONNECTED" for a in alerts)


def test_rate_limiter_enforces_429(tmp_path: Path):
    db = TickframeDatabase(tmp_path / "rl.db")
    svc = TickframePlatformService(db)
    server = create_http_server("127.0.0.1", 0, svc, max_requests_per_min=3)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with httpx.Client() as client:
            codes = [client.get(f"http://127.0.0.1:{port}/api/v1/health").status_code for _ in range(5)]
            assert codes[:3] == [200, 200, 200]
            assert 429 in codes[3:]
    finally:
        server.shutdown()
        server.server_close()


def test_security_management_exports_metrics_and_live_simulator(tmp_path: Path):
    from app.platform.demo_simulator import LiveDemoSimulator

    static_dir = Path(__file__).resolve().parents[1] / "app/platform/static"
    db = TickframeDatabase(tmp_path / "mgmt.db")
    svc = TickframePlatformService(db)
    svc.create_user("boss", "BossStrongPass99!", role="OWNER", enable_totp=False)
    server = create_http_server("127.0.0.1", 0, svc, static_dir=static_dir, max_requests_per_min=500)
    port = server.server_address[1]
    base = f"http://127.0.0.1:{port}"
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    sim = LiveDemoSimulator(svc, device_id="sim-live-test", interval_sec=0.2)
    sim.start()
    try:
        time.sleep(0.5)
        with httpx.Client(timeout=10.0) as client:
            # Zero-build standalone UI served at /
            ui = client.get(f"{base}/")
            assert ui.status_code == 200 and "Tickframe Operational Console" in ui.text

            tok = _login(client, base, "boss", "BossStrongPass99!").json()["token"]
            auth = {"Authorization": f"Bearer {tok}"}

            # Self-service TOTP 2FA setup -> enable -> disable
            setup = client.post(f"{base}/api/v1/auth/2fa/setup", headers=auth).json()
            assert setup["otpauth_uri"].startswith("otpauth://totp/Tickframe:boss")
            assert client.post(f"{base}/api/v1/auth/2fa/enable", headers=auth, json={"totp_code": "000000"}).status_code == 400
            assert client.post(
                f"{base}/api/v1/auth/2fa/enable", headers=auth, json={"totp_code": totp_code(setup["totp_secret"])}
            ).status_code == 200
            assert client.post(
                f"{base}/api/v1/auth/2fa/disable", headers=auth, json={"password": "BossStrongPass99!"}
            ).status_code == 200

            # Create & deactivate an OPERATOR user
            created = client.post(
                f"{base}/api/v1/users",
                headers=auth,
                json={"username": "op1", "password": "OperatorPass123!", "role": "OPERATOR"},
            )
            assert created.status_code == 201
            op_id = created.json()["user_id"]
            assert len(client.get(f"{base}/api/v1/users", headers=auth).json()["users"]) == 2
            assert client.put(f"{base}/api/v1/users/{op_id}/active", headers=auth, json={"active": False}).status_code == 200
            assert _login(client, base, "op1", "OperatorPass123!").status_code == 401

            # Strategy toggle + Metrics + CSV exports
            st_off = client.put(f"{base}/api/v1/strategies/0", headers=auth, json={"enabled": False}).json()
            assert st_off["enabled"] is False
            metrics = client.get(f"{base}/api/v1/metrics", headers=auth).json()
            assert metrics["live_trading_locked"] is True and metrics["connected_eas"] >= 1
            trades_csv = client.get(f"{base}/api/v1/export/trades.csv", headers=auth).json()
            assert "source_tag" in trades_csv["csv"]
            audit_csv = client.get(f"{base}/api/v1/export/audit.csv", headers=auth).json()
            assert "TOGGLE_STRATEGY" in audit_csv["csv"]

            # Device token rotate & revoke
            reg = client.post(
                f"{base}/api/v1/ea/devices",
                headers=auth,
                json={"device_id": "rot-ea-1", "label": "Rotate Test", "environment": "DEMO"},
            ).json()
            old_tok = reg["device_token"]
            rot = client.post(f"{base}/api/v1/ea/devices/rot-ea-1/rotate", headers=auth).json()
            assert rot["device_token"] != old_tok
            # Old token rejected, new token accepted
            assert client.post(
                f"{base}/api/v1/bridge/heartbeat",
                headers={"X-Tickframe-Protocol": "1", "X-Tickframe-Device-Id": "rot-ea-1", "X-Tickframe-Device-Token": old_tok},
                json={"protocol_version": 1, "account_mode": "DEMO", "overall_shutdown": False},
            ).status_code == 401
            assert client.post(
                f"{base}/api/v1/bridge/heartbeat",
                headers={"X-Tickframe-Protocol": "1", "X-Tickframe-Device-Id": "rot-ea-1", "X-Tickframe-Device-Token": rot["device_token"]},
                json={"protocol_version": 1, "account_mode": "DEMO", "overall_shutdown": False},
            ).status_code == 200
            # Revoke permanently blocks even the rotated token
            assert client.post(f"{base}/api/v1/ea/devices/rot-ea-1/revoke", headers=auth).status_code == 200
            assert client.post(
                f"{base}/api/v1/bridge/heartbeat",
                headers={"X-Tickframe-Protocol": "1", "X-Tickframe-Device-Id": "rot-ea-1", "X-Tickframe-Device-Token": rot["device_token"]},
                json={"protocol_version": 1, "account_mode": "DEMO", "overall_shutdown": False},
            ).status_code == 401

            # Password rotation revokes prior session token
            assert client.post(
                f"{base}/api/v1/auth/password",
                headers=auth,
                json={"current_password": "BossStrongPass99!", "new_password": "BossNewStrongPass77!"},
            ).status_code == 200
            assert client.get(f"{base}/api/v1/overview", headers=auth).status_code == 401
            assert _login(client, base, "boss", "BossNewStrongPass77!").status_code == 200
    finally:
        sim.stop()
        server.shutdown()
        server.server_close()
