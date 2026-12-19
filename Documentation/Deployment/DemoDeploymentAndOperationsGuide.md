# Tickframe — Demo Deployment, Operations & Virtual Completion Audit

**Status:** DEMO-ONLY / PRE-VALIDATION — Live trading is permanently locked (`live_trading_locked = true`, `ACCOUNT_TRADE_MODE_DEMO` hard gate in `TickframeDemo.mq5`, `403 LIVE_TRADING_LOCKED` on backend).

---

## 1. Deployment Topology (Windows MT5 Demo Host + Local or Remote Backend)

```
┌──────────────────────────────────────┐        HTTPS / HTTP (Bridge Protocol v1)        ┌─────────────────────────────────────┐
│   Windows MT5 Host (DEMO ACCOUNT)    │ ──────────────────────────────────────────────► │   Tickframe Backend + SQLite DB     │
│  • EA/Experts/TickframeDemo.mq5      │   X-Tickframe-Protocol: 1                       │  • /api/v1/bridge/heartbeat         │
│  • Hard gate: ACCOUNT_TRADE_MODE_DEMO│   X-Tickframe-Device-Id / Device-Token          │  • /api/v1/bridge/telemetry         │
│  • Hard gate: Hedging margin mode    │   /heartbeat, /telemetry, /commands/poll, /ack  │  • /api/v1/bridge/commands/*        │
│  • Local protective stops on loss    │ ◄────────────────────────────────────────────── │  • 15-table WAL SQLite + backups    │
└──────────────────────────────────────┘                                                 └──────────────────┬──────────────────┘
                                                                                                            │ /api/v1/* (Bearer + 2FA)
                                                                                                            ▼
                                                                                         ┌─────────────────────────────────────┐
                                                                                         │  Unified React Operational Console  │
                                                                                         │  • Nginx reverse proxy (:8088)      │
                                                                                         │  • Explicit DEMO / SIMULATED badges │
                                                                                         └─────────────────────────────────────┘
```

---

## 2. Quickstart — Docker Compose (Recommended)

1. Copy the environment template (never commit `.env` or real secrets):
   ```bash
   cp Deployment/.env.example Deployment/.env
   ```
2. Set `TICKFRAME_BOOTSTRAP_USER` and a strong `TICKFRAME_BOOTSTRAP_PASSWORD` (10+ characters) for initial owner creation, then remove them from `.env` after first boot.
3. Launch the backend and frontend:
   ```bash
   docker compose -f Deployment/docker-compose.yml up --build -d
   ```
4. Verify health:
   ```bash
   curl -s http://127.0.0.1:8088/api/v1/health
   ```
   Expected JSON: `{"status":"ok","environment":"DEMO_ONLY","live_trading_locked":true,"protocol_version":1}`.

---

## 3. Quickstart — Bare-Metal Local Run & Simulation

- **Run End-to-End DEMO/SIMULATED Verification:**
  ```bash
  python3 Tools/demo_simulation_runner.py
  ```
- **Start Operational Backend Directly (zero FastAPI required):**
  ```bash
  PYTHONPATH=Backend python3 -m app.platform.run_server --host 127.0.0.1 --port 8080 --db LocalData/tickframe_platform.db
  ```
- **Start Frontend Dev Server (after `cd Frontend && npm ci`):**
  ```bash
  cd Frontend && npm run dev
  ```

---

## 4. Connecting `TickframeDemo.mq5` on Windows MT5 (DEMO ONLY)

1. Copy `EA/Experts/TickframeDemo.mq5` and `EA/Include/USTS/` into your MT5 Data Folder under `MQL5/`.
2. Compile `TickframeDemo.mq5` in MetaEditor (confirm 0 errors). Keep `EA/Experts/TickframeFoundation.mq5` separate as the compile-only `INIT_FAILED` safety build.
3. In MT5 → `Tools → Options → Expert Advisors`, enable **Allow WebRequest for listed URL** and add your backend origin (e.g., `http://127.0.0.1:8080` or your TLS domain).
4. In the Tickframe Dashboard → **EA & Alerts**, register a new `DEMO` device and copy the one-time `device_token` (stored only as a SHA-256 hash on the backend; broker passwords are never stored).
5. Attach `TickframeDemo.mq5` to a **Demo Hedging** chart with `InpBridgeUrl`, `InpDeviceId`, and `InpDeviceToken`. On startup, `TickframeDemo` defaults to `OFF` (never auto-authorises active trading on restart).

---

## 5. Migrations, Backups, Retention & Recovery

- **Apply/Verify Schema Migrations:**
  ```bash
  python3 Tools/ops_db_tool.py migrate --db LocalData/tickframe_platform.db
  ```
- **Create Atomic Online Backup + SHA-256 Digest:**
  ```bash
  python3 Tools/ops_db_tool.py backup --db LocalData/tickframe_platform.db --out LocalData/backups/tickframe-$(date -u +%Y%m%dT%H%M%SZ).db
  ```
- **Prune Old Telemetry & Audit Rows:**
  ```bash
  python3 Tools/ops_db_tool.py prune --db LocalData/tickframe_platform.db --telemetry-max 50000 --audit-max 100000
  ```
- **Restore Procedure:** Stop backend container/process, copy verified backup `.db` over `TICKFRAME_DB_PATH` (removing stale `-wal`/`-shm` sidecars), run `ops_db_tool.py migrate`, restart backend, and verify `/api/v1/health`.

---

## 6. Virtual Completion Audit Matrix (Evidence-Backed)

| Component | Source Written | Implemented | Integrated | Demonstrated in Simulation | Verified on Actual Windows MT5 |
|---|---|---|---|---|---|
| Native EA Operational Runtime & Two-Phase Risk Adapter (`TickframeDemo.mq5`, `UstsExecutionAdapter.mqh`, `UstsOperationalRuntime.mqh`) | Yes | Yes (C++17 `-Werror`/UBSan, 25 assertions, 14/14 mutations, 5 repeats) | Yes | Yes | **Not yet** (requires Windows MetaEditor + MT5 Demo terminal) |
| MT5–Backend Bridge Protocol v1 (`UstsBridgeProtocol.mqh`, `BridgeProtocolV1.md`) | Yes | Yes (17 assertions, 6/6 mutations, 5 repeats) | Yes | Yes (real HTTP + disconnect/retry/replay) | **Not yet** (requires Windows MT5 `WebRequest` demo test) |
| Unified Operational Backend (`Backend/app/platform/`, 15 SQLite tables, Argon2id + TOTP 2FA, RBAC, Device Auth, Rate Limiter, Command Lifecycle) | Yes | Yes (`pytest` 5/5 tests incl. E2E) | Yes | Yes (real HTTP + SQLite) | Ready for remote/local connection |
| Unified Operational React Dashboard (`Frontend/src/OperationalApp.jsx`, `platform-api.js`) | Yes | Yes (17/17 Node tests + static syntax/import check) | Yes (`/api/v1/*` contract aligned) | API layer verified; `vite build` requires `npm ci` on networked host | Ready once built (`npm ci && npm run build` or Docker) |
| Deployment & Ops Tooling (`Deployment/`, `Tools/ops_db_tool.py`, `Tools/demo_simulation_runner.py`) | Yes | Yes (CLI migrate/backup/prune/health verified) | Yes | Yes | Ready for Docker / Windows host |
| Formal Strategy Calibration, Backtesting, OOS & Live Broker Qualification | Postponed by directive | N/A | N/A | Uncalibrated structural baselines only | **Explicitly postponed & locked** |
