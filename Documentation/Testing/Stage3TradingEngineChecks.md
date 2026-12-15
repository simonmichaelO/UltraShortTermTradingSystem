# Stage 3 native dashboard bridge & unified trading engine — contract and evidence

**Status:** Pure offline native orchestration & telemetry bridge (`EA/Include/USTS/Integration/UstsDashboardBridge.mqh` and `EA/Include/USTS/Integration/UstsTradingEngine.mqh`). **Zero live execution (`entry_blocked = true`, `live_send_blocked = true`, `live_execution_enabled = false`), explicitly NO overall-drawdown shutdown (`overall_shutdown = false`), and uncalibrated baseline strategies (`uncalibrated_baseline = true`).** Protected `EA/Experts/TickframeFoundation.mq5` and all 44 earlier committed native headers are untouched.

## Contract

1. **Dashboard telemetry bridge, presets, alerts & safe operator controls (`UstsDashboardBridge.mqh`, Section 17)**
   - **Intensity presets (`UstsS2ApplyIntensityPreset`):** `CONSERVATIVE (0)`, `BALANCED (1)`, and `ACTIVE (2)` populate valid integer `UstsS2DynamicSizerConfig` bounds, always obeying the hard `<= 1000 bps` (10%) single-trade cap.
   - **Safe operator command state machine (`UstsS2ApplyOperatorCommand`):**
     - Supports modes `OFF (0)`, `MONITOR_ONLY (1)`, `ADVISORY (2)`, and `EMERGENCY_STOP (3)`.
     - Enforces strictly monotonic `command_id` (`<= last_command_id` rejected as replay).
     - **Permanently refuses `USTS_S2_CMD_SET_LIVE_AUTO`** (`USTS_S2_CMD_REFUSED_LIVE_LOCKED`, keeping `live_execution_enabled = false`).
     - Rejects non-emergency mode changes while latched in `EMERGENCY_STOP`.
     - `CLEAR_EMERGENCY_STOP` requires a strictly monotonic `approval_id > last_approval_id` and transitions strictly to `OFF` (never auto-resumes `ADVISORY`).
     - Supports per-instrument enable/disable toggles (`0..9`) and preset switching.
   - **Priority-preserving bounded alert queue (`UstsS2AlertQueue`, capacity `32`):**
     - Assigns monotonic `seq`, tracks `dropped_count`, and when full never drops a `CRITICAL` alert to make room for lower-severity alerts (`INFO`/`WARNING`).
   - **Canonical checksummed ASCII telemetry codec (`UstsS2EncodeDashboardTelemetry` / `UstsS2VerifyDashboardTelemetry`):**
     - Encodes fixed-schema pipe-delimited ASCII telemetry `USTS_TELEM1|...|adler32\n` including mode, preset, live-lock flag (`1`), overall-shutdown flag (`0`), equity, current/max drawdown bps, active instrument, regime, proposal-ready flag, open position actions, emergency count, and alert sequence — verified with Adler-32 checksum.

2. **Unified top-level native engine (`UstsTradingEngine.mqh`)**
   - Atomic one-shot `Configure` pre-validates all sub-configurations (advisory cycle, regime, position manager, dynamic sizer, and strategy health) before committing any state.
   - Same-thread `m_running` reentrancy guard blocks nested `Run`, `ApplyCommand`, `RecordStrategyOutcome`, and `ResumeStrategyBucket`.
   - **Management-first ordering:** Always executes `UstsS2AdvisoryCycle::Run` and `UstsS2EvaluatePositionBatch` (for EA, manual, and hedged tickets) even when operator mode is `OFF`, `MONITOR_ONLY`, or `EMERGENCY_STOP`, injecting `account_emergency = advisory.safety.emergency_required || operator.mode == EMERGENCY_STOP`.
   - **Overall drawdown tracking without shutdown:** Updates `UstsS2OverallDdState` on every cycle with valid equity, emitting warning/throttle alerts while permanently enforcing `overall_shutdown = false`.
   - **Strict advisory entry gating:** Evaluates `UstsS2EvaluateStrategies` and `UstsS2ComputeDynamicSize` only when `m_operator.mode == ADVISORY`, the active instrument is enabled, `!account_emergency`, and `advisory.advisory_ready == true`.
   - Emits verified checksummed dashboard telemetry on every configured run.

## Verified offline evidence

- Checker: `python3 EA/Tests/Stage2RecoveryOwner/check_trading_engine.py` (registered in `EA/Tests/run_offline_checks.py`).
- Result: **31 checked; 0 failed**, **21/21 compiled/executed semantic mutations caught** (9 dashboard bridge + 12 unified engine), **5 stateless fresh-process repeats** under `-Werror` + UBSan.
- Boundary: Pure offline C++17/UBSan verification only — permanently enforces `entry_blocked = true`, `live_send_blocked = true`, `live_execution_enabled = false`, `overall_shutdown = false`, and `uncalibrated_baseline = true`; not MetaEditor compilation, not broker/terminal verification, and no live execution authority.
