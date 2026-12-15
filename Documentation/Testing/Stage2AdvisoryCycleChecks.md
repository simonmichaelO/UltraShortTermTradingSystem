# Stage 2 integrated native advisory cycle — contract and evidence

**Status:** End-to-end source-level native integration only; **no order sender, broker connection, calibrated strategy, or live/demo entry permission**. Protected `EA/Experts/TickframeFoundation.mq5` is untouched (`INIT_FAILED`).

## Contract

1. **Purpose and hard non-authority boundary**
   - `EA/Include/USTS/Integration/UstsAdvisoryCycle.mqh` composes every verified native Stage 2 source subsystem into one deterministic, reentrancy-guarded, management-first orchestrator without modifying any of the 40 earlier native headers:
     1. `UstsMarketFeatureCycle` (whole-account safety review & sink delivery -> durable daily safety -> single audit drain -> one round-robin ten-feed ingress slot -> 1s/5s/10s completed features),
     2. `UstsMultiFrameContext` (aligned M1/M3/M5 and optional H1 completed-bar context on the active slot's accepted ingress pulses),
     3. `UstsExecutionMonitor` & `UstsS2ReassessPendingOrders` (per-instrument hard spread/latency/slippage/reject/requote/modify ceilings with N-clean recovery + no-send pending-order reassessment across all ten live suspension states and whole-account safety emergency),
     4. `UstsStrategyHealth` (per-strategy configurable `(strategy, instrument, regime)` consecutive-loss / rolling-window-loss / rolling-drawdown pausing with explicit monotone-approval resume),
     5. `UstsS2EvaluateEntryRiskGate` (exact integer 10%/40%/70%/5-slot ceilings, non-rescaled volume-grid flooring, twice-read session/calendar/reliability/spread/stop/cost vetoes, and durable `UstsRecoveryOwner` snapshot latch/unresolved-intent checks).
   - Every report permanently enforces `entry_blocked = true` and `live_send_blocked = true`. `advisory_ready = true` is strictly an end-to-end no-send qualification diagnostic, **never** order authorization or profitability evidence.

2. **Atomic one-shot configuration**
   - `Configure(feed_cfg, exec_cfg, strat_policies[4])` validates every execution limit and every strategy policy before mutating state; rejects invalid inputs or any second call without leaving half-configured components.

3. **Unconditional management-first ordering & strict stage sequencing**
   - Same-thread reentrancy guard (`m_running`) refuses nested `Run(...)` calls with zero side effects from any callback source (quote, execution-sample, pending-order, or entry-context).
   - Every non-reentrant call runs `UstsMarketFeatureCycle.Run(...)` first, regardless of execution-source refusal, pending-order invalidity, paused strategy bucket, or entry-gate veto.
   - Multi-frame aggregation consumes accepted ingress reports (`quotes.status == 0 && selected && feed_attempted && !feed_status.fault`) using the exact feed cursor; otherwise invalidates and exposes historical M1/M3/M5/H1 state.
   - Execution monitoring uses a default-refusing twice-read `UstsS2ExecutionSampleSource` (`Observe(instrument, sample)` + exact second read `UstsS2SameExecSample`). Source refusal or mutation sets `exec_source_changed` / leaves reliability unverified without suppressing management or pending reassessment.
   - Pending-order reassessment uses a default-refusing twice-read `UstsS2PendingViewSource` (`Observe(batch)` + exact second read `UstsS2SamePendingInput`), injects the cycle's actual `safety.emergency_required` and live per-instrument `broker_suspended[10]` flags from `UstsExecutionMonitor`, and produces no-send `RETAIN` / `CANCEL_ADVISORY` / `INVALID` decisions.
   - Entry gating and strategy-health gating execute **strictly** when `selected_instrument` is in `[0, 9]` and matches the active round-robin slot (`active == selected_instrument`).

4. **Strict `advisory_ready` conjunction (no single-layer bypass)**
   - `advisory_ready` becomes `true` **only** when ALL of the following hold simultaneously:
     - `gate_attempted && gate.advisory_fits_caps && gate.veto_mask == 0`,
     - `exec_attempted && exec.reliability_ok && !exec.suspended && !exec.fault`,
     - `mf.lower_known` (M1 + M3 + M5 known — H1 remains explicitly **optional**!),
     - `strategy_checked && strategy.eligible && !strategy.paused && !strategy.fault`,
     - `pending_reassessed && !pending.emergency_assess && pending.invalid_count == 0`.
   - Any single layer failing (e.g., broker reliability suspended, strategy bucket paused, M1/M3/M5 still warming, pending emergency/invalid order, or any entry-gate veto) forces `advisory_ready = false` while keeping `entry_blocked = true` and `live_send_blocked = true`.

## Implemented evidence

`python3.13 -B EA/Tests/Stage2RecoveryOwner/check_advisory_cycle.py` — **exit 0**, about
**97 seconds**: **23 assertions / zero failures**, **18/18 compiled and executed semantic
mutations** killed by intended assertions, and **five stateless fresh-process repeats**.
Log: `/home/user/paper-runtime/advisory-cycle-final.log`.

Coverage includes:
- Atomic one-shot `Configure`: invalid execution limits and invalid strategy policies fail without half-configuring `UstsMarketFeatureCycle`, followed by one clean configuration and second-call refusal.
- Unconfigured `Run`: unconditionally delivers whole-account safety management first (`management_delivered = true`), skips advisory work, blocks entry/live-send, and refuses `RecordStrategyOutcome` / `ResumeStrategyBucket`.
- End-to-end warm-up through real durable `UstsS2RecoveryOwner` + `FixtureAuthority` + `SafetyFixture` + `DailyFixture` + `IndexedFixture`: confirms warming M1/M3/M5 blocks `advisory_ready` even when risk caps fit; non-selected slots run management/execution/pending reassessment while skipping strategy and entry gating; once M1/M3/M5 complete (`lower_known == true`, optional `h1_known == false`), `advisory_ready == true` with permanent `entry_blocked = true` and `live_send_blocked = true`.
- Independent single-layer vetoes & recoveries:
  - Broker spread breach suspends slot 0, vetoes `advisory_ready`, and injects live `broker_suspended[0] = true` into `UstsS2ReassessPendingOrders` (advising `CANCEL_ADVISORY` with `USTS_S2_PEND_REASON_RELIABILITY`); partial clean recovery (`1/2`) stays suspended; `2/2` clean observations restore `advisory_ready` and pending `RETAIN`.
  - Pausing strategy 0 (`(0, 0, 1)`) vetoes `advisory_ready` for strategy 0 while strategy 1 on the exact same slot and regime remains `advisory_ready`; explicit monotone `ResumeStrategyBucket` restores strategy 0.
  - Invalid pending order (`emergency_assess = true`), entry risk gate veto (`calendar_blackout`), second-read race on `exec_source`, and second-read race on `pending_source` each independently veto `advisory_ready`.
- All read-only diagnostics (`FeedStatus`, `FeatureState`, `MultiFrameInspect`, `ExecutionInspect`, `StrategyInspect`) verified; same-thread reentrancy guard inside `exec_source.Observe` refuses nested `Run`, `RecordStrategyOutcome`, and `ResumeStrategyBucket` with zero nested work; default-refusing base sources verified.

Development-only corrections during test construction (not counted): one initial test loop exceeded `UstsS2AuditHistory`'s 64-record fixture capacity (properly blocked by the owner/gate) before splitting into bounded owner blocks; one equivalent defense-in-depth double-configure mutant was replaced by a non-equivalent multi-frame consumption mutant; and bucket `(0, 0, 1)` was paused prior to the reentrancy test so nested `ResumeStrategyBucket` genuinely exercises `m_running`. All final 18 mutations compile, execute, and fail intended assertions.

Fresh broad run `python3.13 -B EA/Tests/run_offline_checks.py` — **exit 1**, about **1153 seconds**:
**986 units / 23 suites**, **five foundation guards**, and all **33 EA scripts** pass unchanged
(including all 30 management and 18 daily host scenarios), stopping at missing Backend `fastapi`.
No fresh full-run/Backend/build/browser pass, package install, or network request claimed.
Log: `/home/user/paper-runtime/advisory-cycle-full-final.log`.

## Remaining real external & gated blockers

`UstsAdvisoryCycle.mqh` completes the end-to-end source-level native advisory pipeline (durable
owner -> management-first safety/daily/audit -> ten-feed ingress -> 1s/5s/10s micro features ->
M1/M3/M5/optional-H1 context -> execution reliability & pending reassessment -> per-strategy loss
protection -> exact integer 10%/40%/70%/5-slot pre-trade risk gate). Everything remaining requires
real external environment, broker, data, or owner-gated work that cannot be fabricated offline:
1. **Native Windows / MetaEditor / MQL5 compilation & runtime scheduling** (`TickframeFoundation.mq5` remains intentionally non-runnable `INIT_FAILED` until gated approval).
2. **Stage 1 broker & operator evidence** (Exness terms T4, hedging/FIFO confirmation T5, full symbol/cost/session/calendar qualification, and Lane B gates G1–G3 per `GuardedDemoOrderTestProtocol.md`).
3. **Authenticated production providers & durable media** (real recovery authority custody, broker clock/equity/cash/valuation/calendar/quote/execution providers, durable stream/health recovery, and approved rollover/cash/emergency-close policies).
4. **Evidence-based strategy design, calibration & out-of-sample validation** on qualified historical/forward data.
5. **Environment-blocked Backend & Frontend suites** (Python `fastapi`/`pyotp` and Node `vite`/`playwright` unavailable in this offline sandbox; no installs or network requests performed).

No protected-EA change, terminal/EX5/order/credential action, operator task, risk/gate change,
deployment, or remote push. Full system and Stage 2 remain unfinished. Final review confirmed **40 earlier native headers byte-identical**, all old tests/checkers/fixtures
unchanged except runner registration, protected EA/ten placeholders/Paper source/data preserved,
**18 frozen deliverable digests valid**, **647 relative Markdown file links resolving** (anchors
unchecked), and whitespace clean. Log: `/home/user/paper-runtime/advisory-cycle-review-final.log`.
