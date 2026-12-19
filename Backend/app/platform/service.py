"""Operational Tickframe backend service: Auth/2FA, Device Bridge v1, Risk/Trading/Commands & Audit."""
from __future__ import annotations

import json
import sqlite3
import time
from typing import Any

from app.platform.database import TickframeDatabase
from app.platform.security import (
    COMMAND_ROLES,
    generate_token,
    generate_totp_secret,
    hash_password,
    hash_token,
    verify_password,
    verify_token_hash,
    verify_totp,
)

CMD_KIND_MAP = {
    "SET_OFF": 1,
    "SET_MONITOR": 2,
    "SET_PAPER_SIM": 3,
    "SET_LIVE_AUTO": 4,
    "SET_PRESET": 5,
    "SET_INSTRUMENT": 6,
    "EMERGENCY_STOP": 7,
    "CLEAR_EMERGENCY": 8,
    "SET_DEMO_CONTROLLED": 9,
}

RUNTIME_MODE_NAMES = {
    0: "OFF",
    1: "MONITOR_ONLY",
    2: "PAPER_SIM",
    3: "DEMO_CONTROLLED",
}


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


class TickframePlatformService:
    def __init__(self, db: TickframeDatabase, session_ttl_seconds: int = 8 * 3600):
        self.db = db
        self.session_ttl_seconds = session_ttl_seconds

    def _audit(
        self,
        conn: sqlite3.Connection,
        actor_type: str,
        actor_id: str,
        action: str,
        target: str,
        outcome: str,
        detail: dict[str, Any] | None = None,
    ) -> None:
        conn.execute(
            "INSERT INTO audit_events (actor_type, actor_id, action, target, outcome, detail_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (actor_type, str(actor_id), action, target, outcome, json.dumps(detail or {}), int(time.time())),
        )

    # ---------------- Users, 2FA & Sessions ----------------
    def create_user(
        self,
        username: str,
        password: str,
        role: str = "OWNER",
        enable_totp: bool = False,
    ) -> dict[str, Any]:
        uname = username.strip()
        if len(uname) < 3 or role not in ("OWNER", "OPERATOR", "VIEWER"):
            raise ApiError(400, "INVALID_USER", "Invalid username or role.")
        try:
            pw_hash = hash_password(password)
        except ValueError as exc:
            raise ApiError(400, "WEAK_PASSWORD", str(exc)) from exc
        totp_secret = generate_totp_secret() if enable_totp else None
        now = int(time.time())
        try:
            with self.db.connect() as conn:
                cur = conn.execute(
                    "INSERT INTO users (username, password_hash, role, totp_secret, totp_enabled, active, created_at) "
                    "VALUES (?, ?, ?, ?, ?, 1, ?)",
                    (uname, pw_hash, role, totp_secret, 1 if enable_totp else 0, now),
                )
                uid = cur.lastrowid
                self._audit(conn, "SYSTEM", "bootstrap", "CREATE_USER", uname, "OK", {"role": role, "totp": enable_totp})
        except sqlite3.IntegrityError as exc:
            raise ApiError(409, "USER_EXISTS", "Username already exists.") from exc
        return {
            "user_id": uid,
            "username": uname,
            "role": role,
            "totp_enabled": enable_totp,
            "totp_secret": totp_secret,
        }

    def login(self, username: str, password: str, totp_code: str | None = None, client_ip: str = "") -> dict[str, Any]:
        now = int(time.time())
        with self.db.connect() as conn:
            user = conn.execute(
                "SELECT * FROM users WHERE username = ? AND active = 1", (username.strip(),)
            ).fetchone()
            if not user or not verify_password(user["password_hash"], password):
                self._audit(conn, "USER", username.strip(), "LOGIN", "session", "DENIED", {"reason": "bad_credentials"})
                conn.commit()
                raise ApiError(401, "INVALID_CREDENTIALS", "Invalid username or password.")
            if user["totp_enabled"]:
                if not totp_code or not verify_totp(user["totp_secret"], totp_code):
                    self._audit(conn, "USER", user["username"], "LOGIN", "session", "DENIED", {"reason": "bad_totp"})
                    conn.commit()
                    raise ApiError(401, "TOTP_REQUIRED", "Valid 6-digit 2FA code required.")
            raw_token = generate_token(32)
            expires_at = now + self.session_ttl_seconds
            conn.execute(
                "INSERT INTO sessions (user_id, token_hash, expires_at, client_ip, created_at) VALUES (?, ?, ?, ?, ?)",
                (user["user_id"], hash_token(raw_token), expires_at, client_ip, now),
            )
            self._audit(conn, "USER", user["username"], "LOGIN", "session", "OK", {"ip": client_ip})
            return {
                "token": raw_token,
                "expires_at": expires_at,
                "user": {
                    "user_id": user["user_id"],
                    "username": user["username"],
                    "role": user["role"],
                    "totp_enabled": bool(user["totp_enabled"]),
                },
            }

    def authenticate_session(self, raw_token: str | None) -> dict[str, Any]:
        if not raw_token:
            raise ApiError(401, "UNAUTHENTICATED", "Missing bearer session token.")
        now = int(time.time())
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT s.session_id, s.expires_at, s.revoked_at, u.user_id, u.username, u.role, u.totp_enabled "
                "FROM sessions s JOIN users u ON u.user_id = s.user_id "
                "WHERE s.token_hash = ? AND u.active = 1",
                (hash_token(raw_token),),
            ).fetchone()
            if not row or row["revoked_at"] is not None or row["expires_at"] < now:
                raise ApiError(401, "INVALID_SESSION", "Session expired or revoked.")
            return dict(row)

    def logout(self, raw_token: str) -> dict[str, Any]:
        now = int(time.time())
        with self.db.connect() as conn:
            conn.execute("UPDATE sessions SET revoked_at = ? WHERE token_hash = ?", (now, hash_token(raw_token)))
            self._audit(conn, "USER", "session", "LOGOUT", "session", "OK")
        return {"logged_out": True}

    def setup_totp(self, user: dict[str, Any]) -> dict[str, Any]:
        secret = generate_totp_secret()
        with self.db.connect() as conn:
            conn.execute("UPDATE users SET totp_secret = ?, totp_enabled = 0 WHERE user_id = ?", (secret, user["user_id"]))
            self._audit(conn, "USER", user["username"], "SETUP_TOTP", user["username"], "PENDING")
        uri = f"otpauth://totp/Tickframe:{user['username']}?secret={secret}&issuer=Tickframe"
        return {"totp_secret": secret, "otpauth_uri": uri, "totp_enabled": False}

    def enable_totp(self, user: dict[str, Any], code: str) -> dict[str, Any]:
        with self.db.connect() as conn:
            row = conn.execute("SELECT totp_secret FROM users WHERE user_id = ?", (user["user_id"],)).fetchone()
            if not row or not row["totp_secret"]:
                raise ApiError(400, "TOTP_NOT_INITIALIZED", "Run /api/v1/auth/2fa/setup first.")
            if not verify_totp(row["totp_secret"], code):
                self._audit(conn, "USER", user["username"], "ENABLE_TOTP", user["username"], "DENIED")
                conn.commit()
                raise ApiError(400, "INVALID_TOTP", "Invalid 6-digit verification code.")
            conn.execute("UPDATE users SET totp_enabled = 1 WHERE user_id = ?", (user["user_id"],))
            self._audit(conn, "USER", user["username"], "ENABLE_TOTP", user["username"], "OK")
        return {"totp_enabled": True}

    def disable_totp(self, user: dict[str, Any], password: str) -> dict[str, Any]:
        with self.db.connect() as conn:
            row = conn.execute("SELECT password_hash FROM users WHERE user_id = ?", (user["user_id"],)).fetchone()
            if not row or not verify_password(row["password_hash"], password):
                raise ApiError(401, "INVALID_CREDENTIALS", "Current password verification failed.")
            conn.execute("UPDATE users SET totp_enabled = 0, totp_secret = NULL WHERE user_id = ?", (user["user_id"],))
            self._audit(conn, "USER", user["username"], "DISABLE_TOTP", user["username"], "OK")
        return {"totp_enabled": False}

    def change_password(self, user: dict[str, Any], current_password: str, new_password: str) -> dict[str, Any]:
        now = int(time.time())
        with self.db.connect() as conn:
            row = conn.execute("SELECT password_hash FROM users WHERE user_id = ?", (user["user_id"],)).fetchone()
            if not row or not verify_password(row["password_hash"], current_password):
                raise ApiError(401, "INVALID_CREDENTIALS", "Current password is incorrect.")
            try:
                new_hash = hash_password(new_password)
            except ValueError as exc:
                raise ApiError(400, "WEAK_PASSWORD", str(exc)) from exc
            conn.execute("UPDATE users SET password_hash = ? WHERE user_id = ?", (new_hash, user["user_id"]))
            # Revoke all existing sessions for safety on password rotation
            conn.execute("UPDATE sessions SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL", (now, user["user_id"]))
            self._audit(conn, "USER", user["username"], "CHANGE_PASSWORD", user["username"], "OK")
        return {"password_changed": True, "sessions_revoked": True}

    def list_users(self, actor: dict[str, Any]) -> dict[str, Any]:
        if actor["role"] != "OWNER":
            raise ApiError(403, "FORBIDDEN", "Only OWNER may list users.")
        with self.db.connect() as conn:
            rows = [
                dict(r)
                for r in conn.execute(
                    "SELECT user_id, username, role, totp_enabled, active, created_at FROM users ORDER BY user_id ASC"
                ).fetchall()
            ]
        return {"users": rows}

    def set_user_active(self, actor: dict[str, Any], target_user_id: int, active: bool) -> dict[str, Any]:
        if actor["role"] != "OWNER":
            raise ApiError(403, "FORBIDDEN", "Only OWNER may manage users.")
        if target_user_id == actor["user_id"] and not active:
            raise ApiError(400, "SELF_DISABLE_FORBIDDEN", "Cannot deactivate your own OWNER account.")
        now = int(time.time())
        with self.db.connect() as conn:
            cur = conn.execute("UPDATE users SET active = ? WHERE user_id = ?", (1 if active else 0, target_user_id))
            if cur.rowcount == 0:
                raise ApiError(404, "USER_NOT_FOUND", "User not found.")
            if not active:
                conn.execute("UPDATE sessions SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL", (now, target_user_id))
            self._audit(conn, "USER", actor["username"], "SET_USER_ACTIVE", f"user:{target_user_id}", "OK", {"active": active})
        return {"user_id": target_user_id, "active": active}

    def rotate_device_token(self, actor: dict[str, Any], device_id: str) -> dict[str, Any]:
        if actor["role"] != "OWNER":
            raise ApiError(403, "FORBIDDEN", "Only OWNER may rotate device tokens.")
        new_secret = generate_token(32)
        with self.db.connect() as conn:
            cur = conn.execute(
                "UPDATE devices SET token_hash = ?, active = 1 WHERE device_id = ?",
                (hash_token(new_secret), device_id),
            )
            if cur.rowcount == 0:
                raise ApiError(404, "DEVICE_NOT_FOUND", "Device not found.")
            self._audit(conn, "USER", actor["username"], "ROTATE_DEVICE_TOKEN", device_id, "OK")
        return {"device_id": device_id, "device_token": new_secret}

    def revoke_device(self, actor: dict[str, Any], device_id: str) -> dict[str, Any]:
        if actor["role"] != "OWNER":
            raise ApiError(403, "FORBIDDEN", "Only OWNER may revoke devices.")
        now = int(time.time())
        with self.db.connect() as conn:
            cur = conn.execute("UPDATE devices SET active = 0 WHERE device_id = ?", (device_id,))
            if cur.rowcount == 0:
                raise ApiError(404, "DEVICE_NOT_FOUND", "Device not found.")
            conn.execute(
                "UPDATE ea_instances SET connection_status = 'DISCONNECTED', last_error = 'Device revoked by OWNER', updated_at = ? WHERE device_id = ?",
                (now, device_id),
            )
            self._audit(conn, "USER", actor["username"], "REVOKE_DEVICE", device_id, "OK")
        return {"device_id": device_id, "active": False}

    # ---------------- Device Registration & Auth ----------------
    def register_device(
        self,
        device_id: str,
        label: str,
        environment: str = "DEMO",
        actor_username: str = "system",
    ) -> dict[str, Any]:
        did = device_id.strip()
        env = environment.upper().strip()
        if not did or env not in ("DEMO", "SIMULATED"):
            raise ApiError(400, "INVALID_DEVICE", "Only DEMO or SIMULATED devices may be registered.")
        raw_secret = generate_token(32)
        now = int(time.time())
        with self.db.connect() as conn:
            conn.execute(
                "INSERT INTO devices (device_id, label, token_hash, environment, active, created_at, last_seen_at) "
                "VALUES (?, ?, ?, ?, 1, ?, 0) "
                "ON CONFLICT(device_id) DO UPDATE SET label=excluded.label, token_hash=excluded.token_hash, "
                "environment=excluded.environment, active=1",
                (did, label.strip() or did, hash_token(raw_secret), env, now),
            )
            conn.execute(
                "INSERT OR IGNORE INTO ea_instances (device_id, connection_status, runtime_mode, updated_at) "
                "VALUES (?, 'DISCONNECTED', 0, ?)",
                (did, now),
            )
            self._audit(conn, "USER", actor_username, "REGISTER_DEVICE", did, "OK", {"environment": env})
        return {
            "device_id": did,
            "label": label.strip() or did,
            "environment": env,
            "device_token": raw_secret,
            "note": "Store device_token securely on the MT5 host; it is not stored in plaintext.",
        }

    def authenticate_device(self, device_id: str | None, device_token: str | None, protocol_version: int = 1) -> dict[str, Any]:
        if protocol_version != 1:
            raise ApiError(426, "UNSUPPORTED_PROTOCOL", "Bridge protocol version 1 is required.")
        if not device_id or not device_token:
            raise ApiError(401, "DEVICE_AUTH_REQUIRED", "Missing device credentials.")
        with self.db.connect() as conn:
            dev = conn.execute(
                "SELECT * FROM devices WHERE device_id = ? AND active = 1", (device_id.strip(),)
            ).fetchone()
            if not dev or not verify_token_hash(dev["token_hash"], device_token):
                raise ApiError(401, "INVALID_DEVICE_TOKEN", "Invalid device id or token.")
            return dict(dev)

    # ---------------- Bridge Protocol v1 Endpoints ----------------
    def ingest_heartbeat(self, device: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
        if payload.get("protocol_version") != 1:
            raise ApiError(426, "UNSUPPORTED_PROTOCOL", "Protocol version 1 required.")
        account_mode = str(payload.get("account_mode", "")).upper()
        if account_mode not in ("DEMO", "SIMULATED"):
            raise ApiError(403, "LIVE_ACCOUNT_FORBIDDEN", "Only DEMO or SIMULATED accounts are permitted.")
        if payload.get("overall_shutdown") is True:
            raise ApiError(400, "INVALID_POLICY", "overall_shutdown must remain false per specification.")
        source_tag = str(payload.get("source", "SIMULATED" if account_mode == "SIMULATED" else "MT5_DEMO"))
        if source_tag not in ("MT5_DEMO", "SIMULATED"):
            raise ApiError(400, "INVALID_SOURCE", "source must be MT5_DEMO or SIMULATED.")

        now = int(time.time())
        did = device["device_id"]
        alias = str(payload.get("account_alias", f"{did}-acct"))[:64]
        bal = int(payload.get("balance_cents", 0))
        eq = int(payload.get("equity_cents", 0))
        margin = int(payload.get("margin_cents", 0))
        daily_peak = max(int(payload.get("daily_peak_cents", eq)), eq)
        daily_pnl = int(payload.get("daily_pnl_cents", eq - bal))
        floating_pnl = int(payload.get("floating_pnl_cents", eq - bal))
        daily_dd_bps = int(((daily_peak - eq) * 10000) // daily_peak) if daily_peak > 0 and eq < daily_peak else 0
        margin_util_bps = int((margin * 10000) // eq) if eq > 0 else 0
        agg_risk_bps = int(payload.get("aggregate_open_risk_bps", 0))
        overall_dd_bps = max(0, int(payload.get("overall_dd_bps", 0)))
        runtime_mode = int(payload.get("runtime_mode", 0))
        sel_inst = int(payload.get("selected_instrument", 0))
        open_pos = int(payload.get("open_positions", 0))
        hedging = 1 if payload.get("hedging", True) else 0
        dd_latched = 1 if payload.get("daily_dd_latched", False) else 0
        tp_latched = 1 if payload.get("daily_tp_latched", False) else 0
        last_err = str(payload.get("last_error", ""))[:256]

        with self.db.connect() as conn:
            conn.execute("UPDATE devices SET last_seen_at = ? WHERE device_id = ?", (now, did))
            prev_acct = conn.execute(
                "SELECT overall_max_dd_bps FROM trading_accounts WHERE account_alias = ?", (alias,)
            ).fetchone()
            overall_max = max(overall_dd_bps, prev_acct["overall_max_dd_bps"] if prev_acct else 0)
            conn.execute(
                """
                INSERT INTO trading_accounts (
                    account_alias, device_id, environment, source_tag, hedging_enabled,
                    balance_cents, equity_cents, margin_cents, floating_pnl_cents, daily_pnl_cents,
                    daily_peak_cents, daily_drawdown_bps, daily_dd_latched, daily_tp_latched,
                    aggregate_open_risk_bps, margin_util_bps, overall_dd_bps, overall_max_dd_bps,
                    overall_shutdown, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                ON CONFLICT(account_alias) DO UPDATE SET
                    device_id=excluded.device_id, environment=excluded.environment, source_tag=excluded.source_tag,
                    hedging_enabled=excluded.hedging_enabled, balance_cents=excluded.balance_cents,
                    equity_cents=excluded.equity_cents, margin_cents=excluded.margin_cents,
                    floating_pnl_cents=excluded.floating_pnl_cents, daily_pnl_cents=excluded.daily_pnl_cents,
                    daily_peak_cents=excluded.daily_peak_cents, daily_drawdown_bps=excluded.daily_drawdown_bps,
                    daily_dd_latched=excluded.daily_dd_latched, daily_tp_latched=excluded.daily_tp_latched,
                    aggregate_open_risk_bps=excluded.aggregate_open_risk_bps, margin_util_bps=excluded.margin_util_bps,
                    overall_dd_bps=excluded.overall_dd_bps, overall_max_dd_bps=excluded.overall_max_dd_bps,
                    overall_shutdown=0, updated_at=excluded.updated_at
                """,
                (
                    alias, did, account_mode, source_tag, hedging,
                    bal, eq, margin, floating_pnl, daily_pnl,
                    daily_peak, daily_dd_bps, dd_latched, tp_latched,
                    agg_risk_bps, margin_util_bps, overall_dd_bps, overall_max, now,
                ),
            )
            conn.execute(
                """
                INSERT INTO ea_instances (
                    device_id, account_alias, ea_version, protocol_version, connection_status,
                    runtime_mode, selected_instrument, open_positions, last_heartbeat_at, last_error, updated_at
                ) VALUES (?, ?, ?, 1, 'CONNECTED', ?, ?, ?, ?, ?, ?)
                ON CONFLICT(device_id) DO UPDATE SET
                    account_alias=excluded.account_alias, ea_version=excluded.ea_version,
                    connection_status='CONNECTED', runtime_mode=excluded.runtime_mode,
                    selected_instrument=excluded.selected_instrument, open_positions=excluded.open_positions,
                    last_heartbeat_at=excluded.last_heartbeat_at, last_error=excluded.last_error,
                    updated_at=excluded.updated_at
                """,
                (did, alias, str(payload.get("ea_version", "1.0.0")), runtime_mode, sel_inst, open_pos, now, last_err, now),
            )
        return {"ok": True, "server_time": now, "connection_status": "CONNECTED", "overall_shutdown": False}

    def ingest_telemetry(self, device: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
        if payload.get("protocol_version") != 1:
            raise ApiError(426, "UNSUPPORTED_PROTOCOL", "Protocol version 1 required.")
        source_tag = str(payload.get("source", ""))
        if source_tag not in ("MT5_DEMO", "SIMULATED"):
            raise ApiError(400, "INVALID_SOURCE", "Telemetry source must be explicitly MT5_DEMO or SIMULATED.")
        msg_id = int(payload.get("message_id", 0))
        if msg_id < 1:
            raise ApiError(400, "INVALID_MESSAGE_ID", "Positive monotonic message_id required.")
        now = int(time.time())
        did = device["device_id"]
        with self.db.connect() as conn:
            try:
                conn.execute(
                    "INSERT INTO telemetry_records "
                    "(device_id, message_id, source_tag, equity_cents, balance_cents, margin_cents, "
                    "daily_dd_bps, overall_dd_bps, open_positions, payload_json, recorded_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        did, msg_id, source_tag,
                        int(payload.get("equity_cents", 0)),
                        int(payload.get("balance_cents", 0)),
                        int(payload.get("margin_cents", 0)),
                        int(payload.get("daily_dd_bps", 0)),
                        int(payload.get("overall_dd_bps", 0)),
                        len(payload.get("positions", [])),
                        json.dumps(payload),
                        now,
                    ),
                )
            except sqlite3.IntegrityError:
                return {"ok": True, "duplicate_ignored": True, "message_id": msg_id}

            # Update 10-instrument market telemetry
            for sym in payload.get("symbols", []):
                idx = int(sym.get("index", -1))
                if 0 <= idx < 10:
                    conn.execute(
                        "UPDATE instrument_configs SET broker_symbol=?, session_open=?, spread_points=?, "
                        "regime=?, bid=?, ask=?, updated_at=? WHERE instrument_index=?",
                        (
                            str(sym.get("symbol", "")),
                            1 if sym.get("session_open", True) else 0,
                            int(sym.get("spread_points", 0)),
                            str(sym.get("regime", "WARMING")),
                            float(sym.get("bid", 0.0)),
                            float(sym.get("ask", 0.0)),
                            now,
                            idx,
                        ),
                    )

            # Sync current open positions for this device (EA + manual + hedged tickets kept separate)
            if "positions" in payload:
                conn.execute("DELETE FROM positions WHERE device_id = ?", (did,))
                for p in payload["positions"]:
                    conn.execute(
                        "INSERT INTO positions "
                        "(ticket, device_id, instrument_index, symbol, direction, is_manual, source_tag, "
                        "volume_lots, entry_price, current_price, sl_price, tp_price, unrealized_pnl_cents, "
                        "strategy_name, opened_at, updated_at) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            int(p["ticket"]), did, int(p.get("instrument_index", 0)), str(p["symbol"]),
                            str(p["direction"]).upper(), 1 if p.get("is_manual", False) else 0, source_tag,
                            float(p["volume_lots"]), float(p["entry_price"]), float(p["current_price"]),
                            float(p.get("sl_price", 0.0)), float(p.get("tp_price", 0.0)),
                            int(p.get("unrealized_pnl_cents", 0)), str(p.get("strategy_name", "Unattributed")),
                            int(p.get("opened_at", now)), now,
                        ),
                    )

            # Append any closed trades
            for tr in payload.get("closed_trades", []):
                conn.execute(
                    "INSERT OR IGNORE INTO trade_history "
                    "(ticket, device_id, instrument_index, symbol, direction, is_manual, source_tag, "
                    "volume_lots, entry_price, exit_price, realized_pnl_cents, fees_cents, "
                    "strategy_name, exit_reason, opened_at, closed_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        int(tr["ticket"]), did, int(tr.get("instrument_index", 0)), str(tr["symbol"]),
                        str(tr["direction"]).upper(), 1 if tr.get("is_manual", False) else 0, source_tag,
                        float(tr["volume_lots"]), float(tr["entry_price"]), float(tr["exit_price"]),
                        int(tr["realized_pnl_cents"]), int(tr.get("fees_cents", 0)),
                        str(tr.get("strategy_name", "Unattributed")), str(tr.get("exit_reason", "CLOSED")),
                        int(tr.get("opened_at", now)), int(tr.get("closed_at", now)),
                    ),
                )

            # Update strategy monitor statuses if reported
            if "strategies" in payload and isinstance(payload["strategies"], list):
                conn.execute(
                    "INSERT INTO app_settings (setting_key, value_json, updated_by, updated_at) "
                    "VALUES ('strategy_status', ?, ?, ?) "
                    "ON CONFLICT(setting_key) DO UPDATE SET value_json=excluded.value_json, updated_by=excluded.updated_by, updated_at=excluded.updated_at",
                    (json.dumps(payload["strategies"]), did, now),
                )

            # Record alerts & risk events
            for al in payload.get("alerts", []):
                sev = str(al.get("severity", "INFO")).upper()
                if sev not in ("INFO", "WARNING", "URGENT", "CRITICAL"):
                    sev = "INFO"
                conn.execute(
                    "INSERT INTO alerts (device_id, severity, code, title, detail, instrument_index, ticket, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        did, sev, str(al.get("code", "NOTICE")), str(al.get("title", "Alert")),
                        str(al.get("detail", "")), int(al.get("instrument_index", -1)),
                        int(al.get("ticket", 0)), now,
                    ),
                )
            for re_ev in payload.get("risk_events", []):
                sev = str(re_ev.get("severity", "WARNING")).upper()
                if sev not in ("INFO", "WARNING", "URGENT", "CRITICAL"):
                    sev = "WARNING"
                conn.execute(
                    "INSERT INTO risk_events (device_id, event_type, severity, metric_bps, limit_bps, detail, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        did, str(re_ev.get("event_type", "RISK")), sev,
                        int(re_ev.get("metric_bps", 0)), int(re_ev.get("limit_bps", 0)),
                        str(re_ev.get("detail", "")), now,
                    ),
                )
        return {"ok": True, "duplicate_ignored": False, "message_id": msg_id}

    def poll_commands(self, device: dict[str, Any]) -> dict[str, Any]:
        now = int(time.time())
        did = device["device_id"]
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM commands WHERE device_id = ? AND status = 'ACCEPTED' ORDER BY command_id ASC LIMIT 10",
                (did,),
            ).fetchall()
            commands = []
            wire_lines = []
            for r in rows:
                conn.execute(
                    "UPDATE commands SET status = 'DELIVERED', delivered_at = ? WHERE command_id = ?",
                    (now, r["command_id"]),
                )
                item = {
                    "command_id": r["command_id"],
                    "kind": r["kind"],
                    "kind_name": r["kind_name"],
                    "arg_int": r["arg_int"],
                    "arg_bool": bool(r["arg_bool"]),
                    "payload": json.loads(r["payload_json"]),
                    "status": "DELIVERED",
                }
                commands.append(item)
                wire_lines.append(f"CMD|{r['command_id']}|{r['kind']}|{r['arg_int']}")
        return {"protocol_version": 1, "commands": commands, "wire": "\n".join(wire_lines)}

    def ack_command(self, device: dict[str, Any], command_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        status = str(payload.get("status", "")).upper()
        if status not in ("EXECUTED", "CONFIRMED", "REJECTED"):
            raise ApiError(400, "INVALID_ACK_STATUS", "ACK status must be EXECUTED, CONFIRMED, or REJECTED.")
        now = int(time.time())
        did = device["device_id"]
        runtime_mode = int(payload.get("runtime_mode", 0))
        error_code = int(payload.get("error_code", 0))
        detail = str(payload.get("detail", ""))[:256]
        with self.db.connect() as conn:
            cmd = conn.execute(
                "SELECT * FROM commands WHERE command_id = ? AND device_id = ?", (command_id, did)
            ).fetchone()
            if not cmd:
                raise ApiError(404, "COMMAND_NOT_FOUND", "Command not found for this device.")
            conn.execute(
                "UPDATE commands SET status = ?, completed_at = ? WHERE command_id = ?",
                (status, now, command_id),
            )
            conn.execute(
                "INSERT INTO command_acks (command_id, device_id, status, runtime_mode, error_code, detail, ack_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (command_id, did, status, runtime_mode, error_code, detail, now),
            )
            if status in ("EXECUTED", "CONFIRMED"):
                conn.execute(
                    "UPDATE ea_instances SET runtime_mode = ?, updated_at = ? WHERE device_id = ?",
                    (runtime_mode, now, did),
                )
            self._audit(
                conn, "DEVICE", did, "ACK_COMMAND", f"command:{command_id}", status,
                {"runtime_mode": runtime_mode, "error_code": error_code, "detail": detail},
            )
        return {"ok": True, "command_id": command_id, "status": status}

    # ---------------- Operator Commands & Controls ----------------
    def queue_command(
        self,
        user: dict[str, Any],
        device_id: str,
        kind_name: str,
        arg_int: int = 0,
        arg_bool: bool = False,
        confirmed: bool = False,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        if user["role"] not in COMMAND_ROLES:
            raise ApiError(403, "FORBIDDEN", "Insufficient role permissions for operator commands.")
        kname = kind_name.upper().strip()
        if kname not in CMD_KIND_MAP:
            raise ApiError(400, "UNKNOWN_COMMAND", f"Unsupported command kind: {kind_name}")
        # Permanently refuse live trading activation!
        if kname == "SET_LIVE_AUTO":
            with self.db.connect() as conn:
                self._audit(conn, "USER", user["username"], "QUEUE_COMMAND", device_id, "REFUSED_LIVE_LOCKED", {"kind": kname})
            raise ApiError(403, "LIVE_TRADING_LOCKED", "Live trading activation is permanently locked in DEMO-ONLY mode.")
        if kname == "EMERGENCY_STOP" and not confirmed:
            raise ApiError(400, "CONFIRMATION_REQUIRED", "Emergency stop requires explicit confirmed=true.")
        if kname == "SET_INSTRUMENT" and not (0 <= arg_int < 10):
            raise ApiError(400, "INVALID_INSTRUMENT", "Instrument index must be between 0 and 9.")

        now = int(time.time())
        kind_int = CMD_KIND_MAP[kname]
        with self.db.connect() as conn:
            dev = conn.execute("SELECT device_id FROM devices WHERE device_id = ? AND active = 1", (device_id,)).fetchone()
            if not dev:
                raise ApiError(404, "DEVICE_NOT_FOUND", "Target EA device not registered.")
            if idempotency_key:
                existing = conn.execute(
                    "SELECT * FROM commands WHERE idempotency_key = ?", (idempotency_key,)
                ).fetchone()
                if existing:
                    return dict(existing)
            cur = conn.execute(
                "INSERT INTO commands (device_id, user_id, kind, kind_name, arg_int, arg_bool, payload_json, status, idempotency_key, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, 'ACCEPTED', ?, ?)",
                (
                    device_id, user["user_id"], kind_int, kname, int(arg_int),
                    1 if arg_bool else 0, json.dumps({"confirmed": confirmed}), idempotency_key, now,
                ),
            )
            cid = cur.lastrowid
            self._audit(
                conn, "USER", user["username"], "QUEUE_COMMAND", f"{device_id}:cmd:{cid}", "ACCEPTED",
                {"kind": kname, "arg_int": arg_int, "arg_bool": arg_bool},
            )
            row = conn.execute("SELECT * FROM commands WHERE command_id = ?", (cid,)).fetchone()
            return dict(row)

    # ---------------- Dashboard Query Views ----------------
    def _refresh_connection_timeouts(self, conn: sqlite3.Connection, now: int) -> None:
        stale = conn.execute(
            "SELECT device_id, last_heartbeat_at, heartbeat_timeout_ms FROM ea_instances "
            "WHERE connection_status = 'CONNECTED' AND last_heartbeat_at > 0"
        ).fetchall()
        for row in stale:
            timeout_sec = max(5, int(row["heartbeat_timeout_ms"]) // 1000)
            if (now - int(row["last_heartbeat_at"])) > timeout_sec:
                conn.execute(
                    "UPDATE ea_instances SET connection_status = 'DISCONNECTED', last_error = 'Heartbeat timeout', updated_at = ? "
                    "WHERE device_id = ?",
                    (now, row["device_id"]),
                )
                conn.execute(
                    "INSERT INTO alerts (device_id, severity, code, title, detail, created_at) "
                    "VALUES (?, 'URGENT', 'EA_DISCONNECTED', 'EA Connection Lost', "
                    "'Heartbeat timed out; new entries disabled while local position protection remains active.', ?)",
                    (row["device_id"], now),
                )

    def get_overview(self) -> dict[str, Any]:
        now = int(time.time())
        with self.db.connect() as conn:
            self._refresh_connection_timeouts(conn, now)
            acct = conn.execute("SELECT * FROM trading_accounts ORDER BY updated_at DESC LIMIT 1").fetchone()
            ea = conn.execute("SELECT * FROM ea_instances ORDER BY updated_at DESC LIMIT 1").fetchone()
            instruments = [
                dict(r) for r in conn.execute("SELECT * FROM instrument_configs ORDER BY instrument_index ASC").fetchall()
            ]
            unread_alerts = conn.execute("SELECT COUNT(*) AS c FROM alerts WHERE acknowledged = 0").fetchone()["c"]
            open_pos_count = conn.execute("SELECT COUNT(*) AS c FROM positions").fetchone()["c"]
            acct_d = dict(acct) if acct else {
                "account_alias": "unconnected-demo",
                "environment": "DEMO",
                "source_tag": "SIMULATED",
                "hedging_enabled": 1,
                "balance_cents": 0,
                "equity_cents": 0,
                "margin_cents": 0,
                "floating_pnl_cents": 0,
                "daily_pnl_cents": 0,
                "daily_peak_cents": 0,
                "daily_drawdown_bps": 0,
                "daily_dd_latched": 0,
                "daily_tp_latched": 0,
                "aggregate_open_risk_bps": 0,
                "margin_util_bps": 0,
                "overall_dd_bps": 0,
                "overall_max_dd_bps": 0,
                "overall_shutdown": 0,
            }
            ea_d = dict(ea) if ea else {
                "device_id": "",
                "connection_status": "DISCONNECTED",
                "runtime_mode": 0,
                "selected_instrument": 0,
                "open_positions": 0,
                "last_heartbeat_at": 0,
                "last_error": "",
            }
            ea_d["runtime_mode_name"] = RUNTIME_MODE_NAMES.get(int(ea_d.get("runtime_mode", 0)), "OFF")
            return {
                "server_time": now,
                "environment": "DEMO_ONLY",
                "live_trading_locked": True,
                "source_tag": acct_d.get("source_tag", "SIMULATED"),
                "account": acct_d,
                "ea": ea_d,
                "active_instruments": [i for i in instruments if i["enabled"]],
                "instruments": instruments,
                "open_positions_count": open_pos_count,
                "unread_alerts": unread_alerts,
                "system_health": "HEALTHY" if ea_d.get("connection_status") == "CONNECTED" else "DEGRADED_DISCONNECTED",
            }

    def get_trading_activity(self) -> dict[str, Any]:
        with self.db.connect() as conn:
            positions = [dict(r) for r in conn.execute("SELECT * FROM positions ORDER BY opened_at DESC").fetchall()]
            trades = [dict(r) for r in conn.execute("SELECT * FROM trade_history ORDER BY closed_at DESC LIMIT 100").fetchall()]
            return {"positions": positions, "trade_history": trades}

    def get_strategies(self) -> dict[str, Any]:
        with self.db.connect() as conn:
            row = conn.execute("SELECT value_json FROM app_settings WHERE setting_key = 'strategy_status'").fetchone()
            ea = conn.execute("SELECT selected_instrument FROM ea_instances ORDER BY updated_at DESC LIMIT 1").fetchone()
            instruments = [
                dict(r) for r in conn.execute("SELECT * FROM instrument_configs ORDER BY instrument_index ASC").fetchall()
            ]
            return {
                "strategies": json.loads(row["value_json"]) if row else [],
                "selected_instrument": ea["selected_instrument"] if ea else 0,
                "instruments": instruments,
                "uncalibrated_baseline": True,
            }

    def get_risk(self) -> dict[str, Any]:
        with self.db.connect() as conn:
            lim_row = conn.execute("SELECT value_json FROM app_settings WHERE setting_key = 'risk_limits'").fetchone()
            acct = conn.execute("SELECT * FROM trading_accounts ORDER BY updated_at DESC LIMIT 1").fetchone()
            events = [dict(r) for r in conn.execute("SELECT * FROM risk_events ORDER BY created_at DESC LIMIT 50").fetchall()]
            limits = json.loads(lim_row["value_json"]) if lim_row else {}
            limits["overall_drawdown_shutdown_enabled"] = False
            return {
                "limits": limits,
                "account": dict(acct) if acct else None,
                "risk_events": events,
                "overall_shutdown": False,
            }

    def get_ea_instances(self) -> dict[str, Any]:
        now = int(time.time())
        with self.db.connect() as conn:
            self._refresh_connection_timeouts(conn, now)
            rows = conn.execute(
                "SELECT e.*, d.label, d.environment, d.last_seen_at "
                "FROM ea_instances e JOIN devices d ON d.device_id = e.device_id "
                "ORDER BY e.updated_at DESC"
            ).fetchall()
            items = []
            for r in rows:
                d = dict(r)
                d["runtime_mode_name"] = RUNTIME_MODE_NAMES.get(int(d["runtime_mode"]), "OFF")
                items.append(d)
            return {"instances": items}

    def get_alerts(self, limit: int = 50) -> dict[str, Any]:
        with self.db.connect() as conn:
            rows = [dict(r) for r in conn.execute("SELECT * FROM alerts ORDER BY alert_id DESC LIMIT ?", (limit,)).fetchall()]
            return {"alerts": rows}

    def acknowledge_alert(self, user: dict[str, Any], alert_id: int) -> dict[str, Any]:
        with self.db.connect() as conn:
            cur = conn.execute("UPDATE alerts SET acknowledged = 1 WHERE alert_id = ?", (alert_id,))
            if cur.rowcount == 0:
                raise ApiError(404, "ALERT_NOT_FOUND", "Alert not found.")
            self._audit(conn, "USER", user["username"], "ACK_ALERT", f"alert:{alert_id}", "OK")
        return {"ok": True, "alert_id": alert_id}

    def get_commands(self, limit: int = 50) -> dict[str, Any]:
        with self.db.connect() as conn:
            cmds = [dict(r) for r in conn.execute("SELECT * FROM commands ORDER BY command_id DESC LIMIT ?", (limit,)).fetchall()]
            acks = [dict(r) for r in conn.execute("SELECT * FROM command_acks ORDER BY ack_id DESC LIMIT ?", (limit,)).fetchall()]
            return {"commands": cmds, "acks": acks}

    def get_audit_logs(self, limit: int = 100) -> dict[str, Any]:
        with self.db.connect() as conn:
            rows = [dict(r) for r in conn.execute("SELECT * FROM audit_events ORDER BY audit_id DESC LIMIT ?", (limit,)).fetchall()]
            return {"audit_events": rows}

    def update_instrument_symbol(self, user: dict[str, Any], index: int, broker_symbol: str, enabled: bool) -> dict[str, Any]:
        if user["role"] not in COMMAND_ROLES:
            raise ApiError(403, "FORBIDDEN", "Insufficient role.")
        if not (0 <= index < 10) or not broker_symbol.strip():
            raise ApiError(400, "INVALID_INSTRUMENT", "Invalid instrument index or symbol.")
        now = int(time.time())
        with self.db.connect() as conn:
            conn.execute(
                "UPDATE instrument_configs SET broker_symbol = ?, enabled = ?, updated_at = ? WHERE instrument_index = ?",
                (broker_symbol.strip(), 1 if enabled else 0, now, index),
            )
            self._audit(
                conn, "USER", user["username"], "UPDATE_INSTRUMENT", f"inst:{index}", "OK",
                {"broker_symbol": broker_symbol.strip(), "enabled": enabled},
            )
            row = conn.execute("SELECT * FROM instrument_configs WHERE instrument_index = ?", (index,)).fetchone()
            return dict(row)

    def toggle_strategy(self, user: dict[str, Any], strategy_id: int, enabled: bool) -> dict[str, Any]:
        if user["role"] not in COMMAND_ROLES:
            raise ApiError(403, "FORBIDDEN", "Insufficient role.")
        now = int(time.time())
        with self.db.connect() as conn:
            row = conn.execute("SELECT value_json FROM app_settings WHERE setting_key = 'strategy_status'").fetchone()
            items = json.loads(row["value_json"]) if row else []
            found = None
            for st in items:
                if int(st.get("id", -1)) == strategy_id:
                    st["enabled"] = bool(enabled)
                    if not enabled:
                        st["status"] = "DISABLED_BY_OPERATOR"
                    elif st.get("status") == "DISABLED_BY_OPERATOR":
                        st["status"] = "IDLE"
                    found = st
                    break
            if found is None:
                raise ApiError(404, "STRATEGY_NOT_FOUND", f"Strategy {strategy_id} not found.")
            conn.execute(
                "UPDATE app_settings SET value_json = ?, updated_by = ?, updated_at = ? WHERE setting_key = 'strategy_status'",
                (json.dumps(items), user["username"], now),
            )
            self._audit(
                conn, "USER", user["username"], "TOGGLE_STRATEGY", f"strategy:{strategy_id}", "OK",
                {"enabled": bool(enabled), "name": found.get("name")},
            )
            return found

    def get_metrics(self) -> dict[str, Any]:
        now = int(time.time())
        with self.db.connect() as conn:
            self._refresh_connection_timeouts(conn, now)
            connected_eas = conn.execute("SELECT COUNT(*) AS c FROM ea_instances WHERE connection_status = 'CONNECTED'").fetchone()["c"]
            total_eas = conn.execute("SELECT COUNT(*) AS c FROM ea_instances").fetchone()["c"]
            open_positions = conn.execute("SELECT COUNT(*) AS c FROM positions").fetchone()["c"]
            total_trades = conn.execute("SELECT COUNT(*) AS c FROM trade_history").fetchone()["c"]
            pending_cmds = conn.execute("SELECT COUNT(*) AS c FROM commands WHERE status IN ('ACCEPTED','DELIVERED')").fetchone()["c"]
            confirmed_cmds = conn.execute("SELECT COUNT(*) AS c FROM commands WHERE status = 'CONFIRMED'").fetchone()["c"]
            unread_alerts = conn.execute("SELECT COUNT(*) AS c FROM alerts WHERE acknowledged = 0").fetchone()["c"]
            telemetry_rows = conn.execute("SELECT COUNT(*) AS c FROM telemetry_records").fetchone()["c"]
            acct = conn.execute("SELECT equity_cents, daily_drawdown_bps, overall_shutdown FROM trading_accounts ORDER BY updated_at DESC LIMIT 1").fetchone()
            return {
                "server_time": now,
                "environment": "DEMO_ONLY",
                "live_trading_locked": True,
                "overall_shutdown": False,
                "connected_eas": connected_eas,
                "total_eas": total_eas,
                "open_positions": open_positions,
                "closed_trades": total_trades,
                "pending_commands": pending_cmds,
                "confirmed_commands": confirmed_cmds,
                "unread_alerts": unread_alerts,
                "telemetry_records": telemetry_rows,
                "equity_cents": acct["equity_cents"] if acct else 0,
                "daily_drawdown_bps": acct["daily_drawdown_bps"] if acct else 0,
            }

    def export_trades_csv(self) -> str:
        import csv
        import io

        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "trade_id", "ticket", "device_id", "symbol", "direction", "is_manual",
            "source_tag", "volume_lots", "entry_price", "exit_price",
            "realized_pnl_cents", "fees_cents", "strategy_name", "exit_reason", "opened_at", "closed_at",
        ])
        with self.db.connect() as conn:
            for r in conn.execute("SELECT * FROM trade_history ORDER BY closed_at DESC").fetchall():
                writer.writerow([
                    r["trade_id"], r["ticket"], r["device_id"], r["symbol"], r["direction"], r["is_manual"],
                    r["source_tag"], r["volume_lots"], r["entry_price"], r["exit_price"],
                    r["realized_pnl_cents"], r["fees_cents"], r["strategy_name"], r["exit_reason"], r["opened_at"], r["closed_at"],
                ])
        return buf.getvalue()

    def export_audit_csv(self) -> str:
        import csv
        import io

        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["audit_id", "actor_type", "actor_id", "action", "target", "outcome", "detail_json", "created_at"])
        with self.db.connect() as conn:
            for r in conn.execute("SELECT * FROM audit_events ORDER BY audit_id DESC").fetchall():
                writer.writerow([
                    r["audit_id"], r["actor_type"], r["actor_id"], r["action"],
                    r["target"], r["outcome"], r["detail_json"], r["created_at"],
                ])
        return buf.getvalue()
