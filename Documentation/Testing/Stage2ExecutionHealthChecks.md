# Stage 2 native execution-quality, pending-order reassessment & strategy loss protection — contract and evidence

**Status:** Source-level native monitoring and advisory modules only; **no order sender, broker connection, calibrated strategy thresholds, or live/demo entry permission**. Protected `EA/Experts/TickframeFoundation.mq5` is untouched (`INIT_FAILED`).

## Contract

1. **Execution-quality & broker-reliability monitor (`EA/Include/USTS/Execution/UstsExecutionQuality.mqh`)**
   - One-shot `Configure(config)` binds explicit per-instrument hard ceilings for all ten instruments:
     - `max_spread_ticks` (>= 0; never unlimited),
     - separate hard slippage ceilings `max_entry_slippage_ticks`, `max_exit_slippage_ticks`, `max_partial_slippage_ticks` (>= 0),
     - `max_latency_msc` (>= 1),
     - `max_consecutive_rejects`, `max_consecutive_requotes`, `max_consecutive_mod_fails` (>= 0),
     - `recovery_clean_required` in `[1, 32]`.
   - Tracks a bounded rolling window (`USTS_S2_EQ_WINDOW = 16`) of observed spreads per instrument and computes an exact deterministic integer median spread (`sorted[n / 2]`, zero floating-point).
   - `ObserveExecution(index, sample, report)`:
     - Validates monotone `sample.sequence` and `sample.observed_msc`. Exact duplicate `sequence == last_sequence` returns replay (`status = 2`) without incrementing recovery streaks. Rollback or malformed negative/out-of-range fields latch a sticky per-instrument `fault = true` (`suspended = true`, `alert_required = true`).
     - Any reliability breach (disconnect, spread > hard ceiling, latency > hard ceiling, entry/exit/partial slippage > its hard ceiling, consecutive rejects/requotes/modify failures > ceiling) immediately sets `suspended = true`, resets `clean_streak = 0`, sets `alert_required = true`, and records all breached bits in `suspend_reason_mask`.
     - Existing position management stays permanently enabled (`manage_existing = true`) and live entry authority stays permanently blocked (`entry_blocked = true`).
     - Resumption from suspension (`!fault`) requires `recovery_clean_required` consecutive clean observations within every hard ceiling; a single clean observation never resumes when `recovery_clean_required > 1`.
   - `Inspect(index, report)` provides read-only diagnostics without altering streaks or rolling history.

2. **No-send pending-order reassessment evaluator (`UstsS2ReassessPendingOrders`)**
   - Evaluates up to `USTS_S2_EQ_PENDING_CAP = 32` supplied pending-order views against `now_msc`, `safety_emergency`, and per-instrument `broker_suspended[10]`.
   - Always enforces `entry_blocked = true` and `live_send_blocked = true`; never transmits modifications or cancellations.
   - Detects invalid fields and duplicate `order_id`s (`USTS_S2_PEND_INVALID`, setting `emergency_assess = true`).
   - Advises cancellation (`USTS_S2_PEND_CANCEL_ADVISORY`) with complete reason bitmask for safety emergency, expiry (`now_msc >= expiry_msc`), spread deterioration (`spread_ticks > max_spread_ticks`), broker suspension, setup invalidation (`!setup_valid`), or opposing market structure (`structure_direction != 0 && structure_direction != direction`).
   - Advises retention (`USTS_S2_PEND_RETAIN`) only when all conditions are valid and clean; counts and records every row decision.

3. **Strategy-level consecutive-loss protection (`EA/Include/USTS/Intelligence/UstsStrategyHealth.mqh`)**
   - Supports up to `USTS_S2_STRAT_MAX = 4` independent strategies across `10` instruments and `4` market regimes (`160` isolated buckets), with **per-strategy configurable policies** (`ConfigureStrategy`, one-shot per strategy) rather than one hardcoded threshold across all strategies.
   - Policy parameters per strategy: `max_consecutive_losses` in `[1, 20]`, `window_size` in `[2, 16]`, `max_window_losses` in `[1, window_size]`, and `max_window_drawdown_cents` in `[1, USTS_S2_STRAT_CASH_MAX]` (explicit operator-approved resume is always required; no silent auto-unlatch).
   - `RecordOutcome(outcome, report)` requires `outcome.verified == true`, monotone `outcome_id`, valid `(strategy, instrument, regime)`, and bounded `pnl_cents`. Duplicate `outcome_id` returns replay (`status = 2`) without double-counting. Unverified outcomes, rollback IDs, or arithmetic overflow latch a sticky bucket `fault = true` and pause the bucket atomically.
   - Triggers bucket pause (`paused = true`, complete `pause_reason_mask`) when consecutive losses reach `max_consecutive_losses`, rolling window losses reach `max_window_losses`, or rolling cumulative window net loss reaches `max_window_drawdown_cents`.
   - **Isolation:** Pausing `(strategy s, instrument i, regime r)` never pauses healthy strategies `(s2 != s, i, r)` or other instruments/regimes.
   - Explicit `ResumeBucket(strategy, instrument, regime, approval_id)` requires strictly increasing `approval_id > last_approval_id` and `!fault`; resets streak/window while preserving lifetime audit counters (`total_trades`, `total_losses`, `pause_count`), and never clears a sticky `fault`.
   - Every report permanently enforces `entry_blocked = true`.

## Implemented evidence

`python3.13 -B EA/Tests/Stage2RecoveryOwner/check_execution_health.py` — **exit 0**, about
**15 seconds**: **59 assertions / zero failures**, **26/26 compiled and executed semantic
mutations** killed by intended assertions, and **five stateless fresh-process repeats**.
Log: `/home/user/paper-runtime/exec-health-final.log`.

Coverage includes:
- `UstsExecutionMonitor`: one-shot configuration rejecting invalid ceilings/recovery counts, unconfigured refusal, rolling 16-sample spread window with exact integer median (`sorted[n/2]`), exact ceiling pass vs +1 suspension across all nine breach conditions (disconnect, spread, latency, entry/exit/partial-close slippage, consecutive rejects, requotes, modify failures), permanent `manage_existing = true` and `entry_blocked = true`, multi-tick clean recovery streak (`3/3`) that ignores duplicate sequence replays and resets on breach, sticky faults on malformed/rollback inputs that never self-heal, and ten-instrument isolation.
- `UstsS2ReassessPendingOrders`: permanent `entry_blocked = true` and `live_send_blocked = true`, per-row advisory retention vs cancellation with complete reason bitmasks (safety emergency, exact expiry boundary, wide spread, per-instrument broker suspension, setup invalidation, opposing structure), duplicate `order_id` and invalid-field detection raising `emergency_assess = true`, and oversized-batch refusal.
- `UstsS2StrategyHealth`: distinct per-strategy one-shot policies (proving no forced universal streak threshold), consecutive-loss streak pause, independent rolling window loss-count pause, independent rolling window net-drawdown pause, breakeven `counted_as_loss` handling, duplicate `outcome_id` replay protection, cross-(strategy, instrument, regime) isolation, no auto-unlatch on later winning trades, explicit strictly-monotone `approval_id` `ResumeBucket` preserving lifetime audit counters, and sticky faults on unverified outcomes or rollback IDs that `ResumeBucket` cannot clear.

Development-only corrections during test construction (not counted): adding control-flow keywords to the new source-guard call allowlist, making one duplicate mutation anchor unique across the two headers, and re-pausing a resumed strategy bucket so reused `approval_id` rejection is exercised while paused. All final 26 mutations compile, execute, and fail intended assertions.

Fresh broad run `python3.13 -B EA/Tests/run_offline_checks.py` — **exit 1**, about **1078 seconds**:
**986 units / 23 suites**, **five foundation guards**, and all **32 EA scripts** pass unchanged,
stopping at missing Backend `fastapi`. Log: `/home/user/paper-runtime/exec-health-full-final.log`.

## Integration limits

Both headers are pure guarded native MQL5 modules operating on supplied observations/reconciled
outcomes. They are **not** wired into protected `TickframeFoundation.mq5`, contain **no** order
sender, terminal read, or broker connection, and do **not** provide calibrated thresholds,
authenticated execution/outcome feeds, durable recovery, or native Windows/MT5/broker validation.
No protected-EA, terminal/EX5/order, risk/gate, operator task, deployment, or remote push change.
Full system and Stage 2 remain unfinished. Final review confirmed **37 earlier native headers byte-identical**, all old tests/checkers/fixtures
unchanged except runner registration, protected EA/ten placeholders/Paper source/data preserved,
**18 frozen deliverable digests valid**, **641 relative Markdown file links resolving** (anchors
unchecked), and whitespace clean. Log: `/home/user/paper-runtime/exec-health-review-final.log`.
