# Stage 3 native dynamic risk sizer & overall drawdown tracker — contract and evidence

**Status:** Pure integer advisory risk-sizing & cumulative drawdown engine (`EA/Include/USTS/Risk/UstsDynamicSizer.mqh`). **Zero order sending (`advisory_only = true`, `live_send_blocked = true`) and explicitly NO permanent overall-drawdown shutdown (`overall_shutdown = false`) per MasterSpecification Section 14.** Protected `EA/Experts/TickframeFoundation.mq5` is untouched (`INIT_FAILED`).

## Contract

1. **Non-authority & no-overall-shutdown invariants**
   - Every sizing report permanently sets `advisory_only = true`, `live_send_blocked = true`, and `overall_shutdown = false`.
   - `UstsS2OverallDrawdownTracker` tracks lifetime peak equity, current cumulative drawdown (`drawdown_cents`, `drawdown_bps`), historical worst drawdown (`max_drawdown_bps`), and advisory warning/throttle flags — and **permanently enforces `overall_shutdown = false`** (never imposes an unauthorized permanent account shutdown).

2. **Hard 10% single-trade ceiling & adaptive compounding (Section 14)**
   - Config validation enforces `1 <= min_risk_bps <= base_risk_bps <= max_risk_bps <= 1000` (`10.00%` hard cap), `max_total_risk_bps` in `1..5000`, `max_group_risk_bps` in `1..max_total_risk_bps`, `max_directional_risk_bps` in `1..max_total_risk_bps`, and explicit correlation group mapping `group_of_instrument[10]` in `0..5`.
   - Sizes from **current equity** (never blind fixed lot increases):
     - Setup quality (`0..10000`) scales smoothly within `[min_risk_bps, max_risk_bps]` only when not in drawdown or loss streak.
     - Elevated volatility (`vol_scale_bps > 10000`) scales risk inversely (`risk_bps = (risk_bps * 10000) / vol_scale_bps`).
     - Loss streaks (`consecutive_losses * loss_step_bps`) and active cumulative drawdown (`dd_throttle_bps`) step risk down toward `min_risk_bps`.
   - Final `effective_risk_bps` is strictly clamped to `[min_risk_bps, max_risk_bps]` and `<= 1000`.

3. **10-instrument correlation-group & directional concentration caps**
   - Consumes gross non-negative open risk across all 10 instruments (`open_buy_risk_cents[10]`, `open_sell_risk_cents[10]`) without netting BUY against SELL.
   - Enforces three simultaneous integer headroom budgets:
     - Portfolio total cap: `total_open_risk_cents + candidate_risk <= floor(equity * max_total_risk_bps / 10000)`.
     - Correlation-group cap: `group_open_risk_cents + candidate_risk <= floor(equity * max_group_risk_bps / 10000)`.
     - Directional-group cap: `group_dir_open_risk_cents + candidate_risk <= floor(equity * max_directional_risk_bps / 10000)`.
   - Candidate risk budget is trimmed down to the minimum remaining headroom (never increased); if any budget is exhausted (`<= 0`), emits veto bit(s) and `volume_units = 0`.

4. **Exact integer floor-only on-grid lot calculation & free-margin bound**
   - Computes `risk_per_step_cents = stop_distance_ticks * tick_value_cents_per_step` with overflow check.
   - Floors `steps = min(risk_budget_cents / risk_per_step_cents, max_volume_units / step_volume_units)` and, when `margin_per_step_cents > 0`, also floors against `free_margin_cents / margin_per_step_cents`.
   - Never rounds up; verifies `volume_units >= min_volume_units`, `volume_units % step_volume_units == 0`, and `actual_risk_cents <= risk_budget_cents`.

## Verified offline evidence

- Checker: `python3 EA/Tests/Stage2RecoveryOwner/check_dynamic_sizer.py` (registered in `EA/Tests/run_offline_checks.py`).
- Result: **23 checked; 0 failed**, **18/18 compiled/executed semantic mutations caught**, **5 stateless fresh-process repeats** under `-Werror` + UBSan.
- Boundary: Pure integer advisory sizer & cumulative drawdown tracker verified in portable C++17 only; permanently enforces `overall_shutdown = false`, `advisory_only = true`, and `live_send_blocked = true`.
