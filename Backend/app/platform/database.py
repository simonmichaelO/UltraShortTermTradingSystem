"""Unified relational SQLite database, migrations, indexes, retention & backups."""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any

CANONICAL_INSTRUMENTS = [
    (0, "EURUSD", "EURUSD", 2),
    (1, "GBPUSD", "GBPUSD", 2),
    (2, "USDJPY", "USDJPY", 3),
    (3, "USDCHF", "USDCHF", 2),
    (4, "USDCAD", "USDCAD", 5),
    (5, "AUDUSD", "AUDUSD", 5),
    (6, "NZDUSD", "NZDUSD", 5),
    (7, "XAUUSD", "XAUUSD", 0),
    (8, "BTCUSD", "BTCUSD", 1),
    (9, "ETHUSD", "ETHUSD", 1),
]

MIGRATIONS: list[tuple[int, str]] = [
    (
        1,
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            applied_at INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('OWNER','OPERATOR','VIEWER')),
            totp_secret TEXT,
            totp_enabled INTEGER NOT NULL DEFAULT 0,
            active INTEGER NOT NULL DEFAULT 1,
            created_at INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS sessions (
            session_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
            token_hash TEXT NOT NULL UNIQUE,
            expires_at INTEGER NOT NULL,
            revoked_at INTEGER,
            client_ip TEXT NOT NULL DEFAULT '',
            created_at INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);

        CREATE TABLE IF NOT EXISTS devices (
            device_id TEXT PRIMARY KEY,
            label TEXT NOT NULL,
            token_hash TEXT NOT NULL,
            environment TEXT NOT NULL CHECK(environment IN ('DEMO','SIMULATED')),
            active INTEGER NOT NULL DEFAULT 1,
            created_at INTEGER NOT NULL,
            last_seen_at INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS trading_accounts (
            account_alias TEXT PRIMARY KEY,
            device_id TEXT NOT NULL REFERENCES devices(device_id) ON DELETE CASCADE,
            environment TEXT NOT NULL CHECK(environment IN ('DEMO','SIMULATED')),
            source_tag TEXT NOT NULL CHECK(source_tag IN ('MT5_DEMO','SIMULATED')),
            hedging_enabled INTEGER NOT NULL DEFAULT 1,
            balance_cents INTEGER NOT NULL DEFAULT 0,
            equity_cents INTEGER NOT NULL DEFAULT 0,
            margin_cents INTEGER NOT NULL DEFAULT 0,
            floating_pnl_cents INTEGER NOT NULL DEFAULT 0,
            daily_pnl_cents INTEGER NOT NULL DEFAULT 0,
            daily_peak_cents INTEGER NOT NULL DEFAULT 0,
            daily_drawdown_bps INTEGER NOT NULL DEFAULT 0,
            daily_dd_latched INTEGER NOT NULL DEFAULT 0,
            daily_tp_latched INTEGER NOT NULL DEFAULT 0,
            aggregate_open_risk_bps INTEGER NOT NULL DEFAULT 0,
            margin_util_bps INTEGER NOT NULL DEFAULT 0,
            overall_dd_bps INTEGER NOT NULL DEFAULT 0,
            overall_max_dd_bps INTEGER NOT NULL DEFAULT 0,
            overall_shutdown INTEGER NOT NULL DEFAULT 0 CHECK(overall_shutdown = 0),
            updated_at INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS ea_instances (
            device_id TEXT PRIMARY KEY REFERENCES devices(device_id) ON DELETE CASCADE,
            account_alias TEXT NOT NULL DEFAULT '',
            ea_version TEXT NOT NULL DEFAULT '1.0.0',
            protocol_version INTEGER NOT NULL DEFAULT 1,
            connection_status TEXT NOT NULL DEFAULT 'DISCONNECTED',
            runtime_mode INTEGER NOT NULL DEFAULT 0,
            selected_instrument INTEGER NOT NULL DEFAULT 0,
            open_positions INTEGER NOT NULL DEFAULT 0,
            heartbeat_timeout_ms INTEGER NOT NULL DEFAULT 15000,
            last_heartbeat_at INTEGER NOT NULL DEFAULT 0,
            last_error TEXT NOT NULL DEFAULT '',
            updated_at INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS instrument_configs (
            instrument_index INTEGER PRIMARY KEY CHECK(instrument_index >= 0 AND instrument_index < 10),
            canonical_symbol TEXT NOT NULL UNIQUE,
            broker_symbol TEXT NOT NULL,
            correlation_group INTEGER NOT NULL,
            enabled INTEGER NOT NULL DEFAULT 1,
            session_open INTEGER NOT NULL DEFAULT 1,
            spread_points INTEGER NOT NULL DEFAULT 0,
            max_spread_points INTEGER NOT NULL DEFAULT 20,
            regime TEXT NOT NULL DEFAULT 'WARMING',
            bid REAL NOT NULL DEFAULT 0.0,
            ask REAL NOT NULL DEFAULT 0.0,
            updated_at INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS telemetry_records (
            telemetry_id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT NOT NULL REFERENCES devices(device_id) ON DELETE CASCADE,
            message_id INTEGER NOT NULL,
            source_tag TEXT NOT NULL CHECK(source_tag IN ('MT5_DEMO','SIMULATED')),
            equity_cents INTEGER NOT NULL,
            balance_cents INTEGER NOT NULL,
            margin_cents INTEGER NOT NULL,
            daily_dd_bps INTEGER NOT NULL,
            overall_dd_bps INTEGER NOT NULL,
            open_positions INTEGER NOT NULL,
            payload_json TEXT NOT NULL,
            recorded_at INTEGER NOT NULL,
            UNIQUE(device_id, message_id)
        );
        CREATE INDEX IF NOT EXISTS idx_telemetry_dev_time ON telemetry_records(device_id, recorded_at DESC);

        CREATE TABLE IF NOT EXISTS positions (
            ticket INTEGER PRIMARY KEY,
            device_id TEXT NOT NULL REFERENCES devices(device_id) ON DELETE CASCADE,
            instrument_index INTEGER NOT NULL,
            symbol TEXT NOT NULL,
            direction TEXT NOT NULL CHECK(direction IN ('BUY','SELL')),
            is_manual INTEGER NOT NULL DEFAULT 0,
            source_tag TEXT NOT NULL CHECK(source_tag IN ('MT5_DEMO','SIMULATED')),
            volume_lots REAL NOT NULL,
            entry_price REAL NOT NULL,
            current_price REAL NOT NULL,
            sl_price REAL NOT NULL DEFAULT 0.0,
            tp_price REAL NOT NULL DEFAULT 0.0,
            unrealized_pnl_cents INTEGER NOT NULL DEFAULT 0,
            strategy_name TEXT NOT NULL DEFAULT 'Unattributed',
            opened_at INTEGER NOT NULL,
            updated_at INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_positions_dev ON positions(device_id);

        CREATE TABLE IF NOT EXISTS trade_history (
            trade_id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket INTEGER NOT NULL,
            device_id TEXT NOT NULL REFERENCES devices(device_id) ON DELETE CASCADE,
            instrument_index INTEGER NOT NULL,
            symbol TEXT NOT NULL,
            direction TEXT NOT NULL CHECK(direction IN ('BUY','SELL')),
            is_manual INTEGER NOT NULL DEFAULT 0,
            source_tag TEXT NOT NULL CHECK(source_tag IN ('MT5_DEMO','SIMULATED')),
            volume_lots REAL NOT NULL,
            entry_price REAL NOT NULL,
            exit_price REAL NOT NULL,
            realized_pnl_cents INTEGER NOT NULL,
            fees_cents INTEGER NOT NULL DEFAULT 0,
            strategy_name TEXT NOT NULL DEFAULT 'Unattributed',
            exit_reason TEXT NOT NULL DEFAULT 'CLOSED',
            opened_at INTEGER NOT NULL,
            closed_at INTEGER NOT NULL,
            UNIQUE(device_id, ticket, closed_at)
        );
        CREATE INDEX IF NOT EXISTS idx_trades_closed ON trade_history(closed_at DESC);

        CREATE TABLE IF NOT EXISTS alerts (
            alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT NOT NULL DEFAULT '',
            severity TEXT NOT NULL CHECK(severity IN ('INFO','WARNING','URGENT','CRITICAL')),
            code TEXT NOT NULL,
            title TEXT NOT NULL,
            detail TEXT NOT NULL,
            instrument_index INTEGER NOT NULL DEFAULT -1,
            ticket INTEGER NOT NULL DEFAULT 0,
            acknowledged INTEGER NOT NULL DEFAULT 0,
            created_at INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_alerts_created ON alerts(created_at DESC);

        CREATE TABLE IF NOT EXISTS commands (
            command_id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT NOT NULL REFERENCES devices(device_id) ON DELETE CASCADE,
            user_id INTEGER NOT NULL REFERENCES users(user_id),
            kind INTEGER NOT NULL,
            kind_name TEXT NOT NULL,
            arg_int INTEGER NOT NULL DEFAULT 0,
            arg_bool INTEGER NOT NULL DEFAULT 0,
            payload_json TEXT NOT NULL DEFAULT '{}',
            status TEXT NOT NULL CHECK(status IN ('ACCEPTED','DELIVERED','EXECUTED','CONFIRMED','REJECTED')),
            idempotency_key TEXT UNIQUE,
            created_at INTEGER NOT NULL,
            delivered_at INTEGER,
            completed_at INTEGER
        );
        CREATE INDEX IF NOT EXISTS idx_commands_dev_status ON commands(device_id, status, command_id);

        CREATE TABLE IF NOT EXISTS command_acks (
            ack_id INTEGER PRIMARY KEY AUTOINCREMENT,
            command_id INTEGER NOT NULL REFERENCES commands(command_id) ON DELETE CASCADE,
            device_id TEXT NOT NULL REFERENCES devices(device_id) ON DELETE CASCADE,
            status TEXT NOT NULL CHECK(status IN ('EXECUTED','CONFIRMED','REJECTED')),
            runtime_mode INTEGER NOT NULL DEFAULT 0,
            error_code INTEGER NOT NULL DEFAULT 0,
            detail TEXT NOT NULL DEFAULT '',
            ack_at INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_acks_cmd ON command_acks(command_id);

        CREATE TABLE IF NOT EXISTS risk_events (
            event_id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT NOT NULL DEFAULT '',
            event_type TEXT NOT NULL,
            severity TEXT NOT NULL CHECK(severity IN ('INFO','WARNING','URGENT','CRITICAL')),
            metric_bps INTEGER NOT NULL DEFAULT 0,
            limit_bps INTEGER NOT NULL DEFAULT 0,
            detail TEXT NOT NULL,
            created_at INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_risk_events_time ON risk_events(created_at DESC);

        CREATE TABLE IF NOT EXISTS audit_events (
            audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
            actor_type TEXT NOT NULL,
            actor_id TEXT NOT NULL,
            action TEXT NOT NULL,
            target TEXT NOT NULL,
            outcome TEXT NOT NULL,
            detail_json TEXT NOT NULL DEFAULT '{}',
            created_at INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_audit_time ON audit_events(created_at DESC);

        CREATE TABLE IF NOT EXISTS app_settings (
            setting_key TEXT PRIMARY KEY,
            value_json TEXT NOT NULL,
            updated_by TEXT NOT NULL,
            updated_at INTEGER NOT NULL
        );
        """,
    )
]

DEFAULT_SETTINGS: dict[str, Any] = {
    "risk_limits": {
        "max_single_trade_risk_bps": 1000,
        "max_aggregate_open_risk_bps": 4000,
        "max_margin_utilization_bps": 7000,
        "daily_drawdown_shutdown_bps": 4000,
        "daily_profit_target_bps": 150000,
        "default_max_simultaneous_positions": 5,
        "overall_drawdown_shutdown_enabled": False,
        "include_manual_positions_in_risk": True,
        "hedging_required": True,
    },
    "strategy_status": [
        {
            "id": 0,
            "name": "Breakout Continuation",
            "enabled": True,
            "regime_fit": ["TREND", "EXPANSION"],
            "setup_score": 0,
            "status": "IDLE",
            "explanation": "Uncalibrated structural baseline awaiting qualified breakout alignment.",
        },
        {
            "id": 1,
            "name": "Trend Pullback",
            "enabled": True,
            "regime_fit": ["TREND"],
            "setup_score": 0,
            "status": "IDLE",
            "explanation": "Uncalibrated structural baseline awaiting M1 pullback in M5 trend.",
        },
        {
            "id": 2,
            "name": "Range Reversion",
            "enabled": True,
            "regime_fit": ["RANGE"],
            "setup_score": 0,
            "status": "IDLE",
            "explanation": "Uncalibrated structural baseline awaiting range boundary rejection.",
        },
        {
            "id": 3,
            "name": "Momentum Expansion",
            "enabled": True,
            "regime_fit": ["EXPANSION"],
            "setup_score": 0,
            "status": "IDLE",
            "explanation": "Uncalibrated structural baseline awaiting 1s+5s expansion impulse.",
        },
    ],
    "environment_policy": {
        "mode": "DEMO_ONLY",
        "live_trading_locked": True,
        "restart_auto_authorize": False,
        "paper_off_flattens_positions": False,
    },
}


class TickframeDatabase:
    """Thread-safe SQLite store with versioned migrations, retention & backups."""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.migrate()

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        return conn

    def migrate(self) -> None:
        now = int(time.time())
        with self.connect() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "version INTEGER PRIMARY KEY, applied_at INTEGER NOT NULL)"
            )
            applied = {
                row["version"]
                for row in conn.execute("SELECT version FROM schema_migrations").fetchall()
            }
            for version, sql in MIGRATIONS:
                if version not in applied:
                    conn.executescript(sql)
                    conn.execute(
                        "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
                        (version, now),
                    )
            for idx, canon, broker, grp in CANONICAL_INSTRUMENTS:
                conn.execute(
                    "INSERT OR IGNORE INTO instrument_configs "
                    "(instrument_index, canonical_symbol, broker_symbol, correlation_group, updated_at) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (idx, canon, broker, grp, now),
                )
            for key, value in DEFAULT_SETTINGS.items():
                conn.execute(
                    "INSERT OR IGNORE INTO app_settings (setting_key, value_json, updated_by, updated_at) "
                    "VALUES (?, ?, 'system', ?)",
                    (key, json.dumps(value), now),
                )

    def prune_retention(self, telemetry_max_rows: int = 5000, audit_max_rows: int = 10000) -> dict[str, int]:
        with self.connect() as conn:
            cur1 = conn.execute(
                "DELETE FROM telemetry_records WHERE telemetry_id NOT IN "
                "(SELECT telemetry_id FROM telemetry_records ORDER BY telemetry_id DESC LIMIT ?)",
                (telemetry_max_rows,),
            )
            cur2 = conn.execute(
                "DELETE FROM audit_events WHERE audit_id NOT IN "
                "(SELECT audit_id FROM audit_events ORDER BY audit_id DESC LIMIT ?)",
                (audit_max_rows,),
            )
            return {"telemetry_pruned": cur1.rowcount, "audit_pruned": cur2.rowcount}

    def backup_to(self, dest_path: str | Path) -> Path:
        dest = Path(dest_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as src, sqlite3.connect(str(dest)) as dst:
            src.backup(dst)
        return dest
