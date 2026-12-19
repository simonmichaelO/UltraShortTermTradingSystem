# Tickframe MT5–Backend Communication Bridge Protocol v1

**Transport:** HTTP(S) JSON using native MT5 `WebRequest` (zero external DLLs required).  
**Protocol Version:** `1` (`X-Tickframe-Protocol: 1` header and `"protocol_version": 1` JSON field).  
**Environment Boundary:** `DEMO` or `SIMULATED` only; live/real accounts are rejected by both EA and Backend.

## Authentication & Duplicate Protection

- Every bridge request sends:
  - `X-Tickframe-Device-Id`: registered EA device identifier (alias only; never raw broker login/password).
  - `X-Tickframe-Device-Token`: per-device secret token (verified against stored hash in backend DB).
  - `X-Tickframe-Protocol`: `1` (unsupported versions return HTTP `426`).
  - `X-Tickframe-Message-Id`: unique monotonic message identifier per device for idempotent duplicate suppression.

## Endpoints

1. `POST /api/v1/bridge/heartbeat` — EA liveness, account alias, DEMO/hedging status, runtime mode, balance/equity/margin, daily HWM & latches, cumulative overall DD (`overall_shutdown: false`), open position count, last error.
2. `POST /api/v1/bridge/telemetry` — Full snapshot: `source` (`MT5_DEMO` or `SIMULATED`), 10-instrument market telemetry (canonical name, broker symbol, spread, session open, freshness, regime), open positions (EA + manual + hedged), pending orders, closed trade reports, strategy status/scores, risk metrics, and structured alerts.
3. `POST /api/v1/bridge/commands/poll` — Atomically claims queued operator commands for the device (`ACCEPTED -> DELIVERED`) and returns ordered commands with monotonic `command_id`.
4. `POST /api/v1/bridge/commands/{command_id}/ack` — EA reports execution outcome (`EXECUTED`, `CONFIRMED`, or `REJECTED`), updated runtime mode, and detail note.

## Disconnection & Recovery Rules

- Network failures trigger bounded exponential retry backoff without blocking `OnTick()` local stop-loss/position protection.
- If no heartbeat succeeds within `heartbeat_timeout_msc` (default `15000 ms`):
  - EA disables new entries automatically (`DEMO_CONTROLLED -> MONITOR`).
  - EA continues local protective position management (missing-SL attachment, break-even, trailing stop, partial close, emergency exit).
  - Backend marks the EA instance `DISCONNECTED` and emits a visible dashboard alert.
- On EA restart, mode resets strictly to `OFF`; reconnect never auto-authorises execution.
