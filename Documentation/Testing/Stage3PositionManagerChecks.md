# Stage 3 native adaptive position manager — contract and evidence

**Status:** Pure advisory position-management planner (`EA/Include/USTS/PositionManagement/UstsPositionManager.mqh`). **Zero broker mutation, zero order sending (`live_send_blocked = true`, `advisory_only = true`)**. Protected `EA/Experts/TickframeFoundation.mq5` is untouched (`INIT_FAILED`).

## Contract

1. **Non-authority boundary**
   - `UstsS2EvaluatePositionBatch` consumes integer position snapshots and market/safety context, producing deterministic advisory actions per ticket. Every report permanently sets `advisory_only = true` and `live_send_blocked = true`.

2. **EA + Manual + Hedging independence (Sections 12, 13, 15)**
   - Manages up to `USTS_S2_PM_MAX_POSITIONS (32)` independent positions (`is_manual == false` or `is_manual == true`) per cycle.
   - Simultaneous hedged `BUY` and `SELL` tickets on the same `instrument` are evaluated strictly per ticket — never netted, merged, or cancelled against each other.
   - Invalid ticket snapshots (`ticket <= 0`, bad `instrument`, bad `direction`, non-positive prices/volume, `min_volume_units < 1`, `step_volume_units < 1`, `volume_units < min_volume_units`, or `volume_units % step_volume_units != 0`) are rejected with `USTS_S2_PM_ACTION_INVALID` and increment `invalid_count`.

3. **Missing or invalid stop-loss protection (Sections 12 & 15)**
   - Any position with `!has_sl` or a stop on the wrong side of current close price (`BUY: sl >= close_price`, `SELL: sl <= close_price`) is classified as unprotected (`missing_sl_count++`).
   - Computes an integer protective stop using `max(min_stop_ticks, max(stop_level_ticks, atr_ticks))`, optionally tightening to supplied structural `support_price`/`resistance_price` only when still legal and at least `min_stop_ticks` & `stop_level_ticks` away from `close_price`.
   - If the position is already in emergency loss (`unrealized_pnl_cents <= -emergency_loss_cents`), account safety is in emergency (`account_emergency`), or no legal positive stop price exists, escalates to `USTS_S2_PM_ACTION_EMERGENCY_EXIT` (`alert_urgent = true`).
   - Otherwise emits `USTS_S2_PM_ACTION_ATTACH_SL` (`alert_urgent = true` for manual positions).

4. **Emergency & intelligent exit management (Section 13)**
   - `account_emergency` or `unrealized_pnl_cents <= -emergency_loss_cents` escalates immediately to `USTS_S2_PM_ACTION_EMERGENCY_EXIT` (`alert_urgent = true`).
   - Losing/flat time-stop (`max_hold_sec > 0 && hold_sec >= max_hold_sec && unrealized_pnl_cents <= 0`) or adverse momentum invalidation (`momentum_against && profit_ticks <= 0 && (-profit_ticks) >= early_exit_loss_ticks`) emits `USTS_S2_PM_ACTION_EXIT`.

5. **Grid-safe partial profit-taking (Section 13)**
   - Eligible when `!partial_taken` and `profit_ticks >= partial_trigger_ticks`.
   - Floors `close_units = floor((volume_units * partial_close_bps) / 10000 / step_volume_units) * step_volume_units` using overflow-safe integer arithmetic.
   - **No uncloseable stub invariant:** Emits a partial close **only** if `close_units >= min_volume_units` **and** `remaining = volume_units - close_units >= min_volume_units` **and** `remaining % step_volume_units == 0`. Otherwise skips partial close (`USTS_S2_PM_NOTE_PARTIAL_SKIPPED_GRID`) and falls through to trailing/break-even protection.

6. **Strictly one-way break-even & trailing stop (Section 12)**
   - Respects broker `freeze_level_ticks`: if existing `sl_price` is within `freeze_level_ticks` of `close_price` (`|close_price - sl_price| <= freeze_level_ticks` when `freeze_level_ticks > 0`), modification is withheld (`USTS_S2_PM_NOTE_FROZEN`).
   - Evaluates break-even (`profit_ticks >= breakeven_trigger_ticks`) and volatility trailing (`profit_ticks >= trail_start_ticks`), choosing the tightest favourable stop that stays at least `stop_level_ticks` from `close_price` and strictly improves `sl_price` in the favourable direction by at least `trail_step_ticks` (never widens a stop).
   - Combines cleanly with partial close as `USTS_S2_PM_ACTION_PARTIAL_AND_TRAIL` when both trigger legally on the same cycle.

## Verified offline evidence

- Checker: `python3 EA/Tests/Stage2RecoveryOwner/check_position_manager.py` (registered in `EA/Tests/run_offline_checks.py`).
- Result: **26 checked; 0 failed**, **18/18 compiled/executed semantic mutations caught**, **5 stateless fresh-process repeats** under `-Werror` + UBSan.
- Boundary: Pure advisory planner verified in portable C++17 only — no broker modification, no `OrderSend`/`CTrade`, no MetaEditor compilation claim.
