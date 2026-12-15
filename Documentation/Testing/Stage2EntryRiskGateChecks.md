# Stage 2 native pre-trade entry risk & sizing gate — contract and evidence

**Status:** Source-level native integration only; **no order sender, broker connection, calibrated strategy, or live/demo entry permission**. Protected `EA/Experts/TickframeFoundation.mq5` is untouched and remains non-runnable (`INIT_FAILED`).

## Contract

1. **Purpose and hard non-authority boundary**
   - `EA/Include/USTS/Risk/UstsEntryRiskGate.mqh` evaluates a supplied candidate trade against every approved Stage 5 risk ceiling and pre-trade execution condition using exact integer arithmetic (`long` minor units and millionths of a lot, zero floating-point, zero ceiling rounding up).
   - `EA/Include/USTS/Integration/UstsEntryGateCycle.mqh` composes the unchanged `UstsMarketFeatureCycle` with `UstsEntryRiskGate` behind a same-thread reentrancy guard and one-shot configuration.
   - **Management runs unconditionally first** on every non-reentrant call via `UstsMarketFeatureCycle.Run(...)` across all ten instruments, even when entry evaluation is vetoed, the entry context source refuses or mutates, or persistence is unavailable.
   - Every report permanently enforces `entry_blocked = true` and `live_send_blocked = true`. A clean `advisory_fits_caps = true` (`veto_mask == 0`) is strictly a no-send pre-trade cap/condition fit diagnostic, **never** permission to transmit an order, arm live trading, or claim strategy profitability.

2. **Mandatory upstream lifecycle, safety, daily, feed, and feature prerequisites**
   - Exact scope (`UstsS2CheckpointScopeValid`), environment (`"demo"` or `"paper"`), positive `config`, `now`, and bounded freshness window `age` in `[1, 60000]` ms.
   - Management cycle must have entered, delivered whole-account safety (`management_delivered`), committed daily evidence (`daily_result == USTS_S2_OWNER_COMMITTED`), drained one audit record (`audit_result == USTS_S2_OWNER_COMMITTED && audit_ack >= 1`), and cleared `assessment_required`.
   - Whole-account safety must be `USTS_S2_PROTECTION_REVIEWED` with `!emergency_required`, `!arithmetic_fault`, `individual_breaches == 0`, `!aggregate_breach`, `!margin_breach`, `!slots_breach`, `risk_complete`, `margin_complete`, and `slots_complete`.
   - Daily policy report must satisfy `accepted && !emergency_required && !monitoring_only`.
   - Durable recovery owner readback (`owner.Read(authority, retained)`) must succeed and match `(scope, environment, config)`, with `retained.valid`, `!lifecycle_fault`, `!storage_fault`, `!storage_pending`, `recovery.has_retained`, `!recovery.retained.target_latched`, `!recovery.retained.drawdown_latched`, and `UstsS2UnresolvedIntents(retained.state.intents) == 0`. This blocks new entries even if the 16× daily target was latched while an existing position remains open (`monitoring_only == false`).
   - Selected entry instrument must be in `[0, 9]`, match the cycle's active slot (`feed.instrument == selected_instrument`), have a valid non-faulted feed status with matching exact symbol string, and have non-faulted, consumed, fresh, known completed-bucket features (`features.status == 0 && features.consumed && features.fresh` with at least one known fresh frame).

3. **Default-refusing twice-read entry context (`UstsS2EntryContextSource`)**
   - Virtual `Observe(UstsS2EntryContext &out)` defaults to clearing `out` and returning `false`.
   - The gate reads the context, validates all fields and ceilings, then performs a second read and requires exact field-for-field equality (`UstsS2SameEntryContext`). Any read failure or mutation between reads sets `source_changed` / `USTS_S2_GATE_SOURCE` veto, zeroes the floored size, and never reports `advisory_fits_caps = true`.
   - Context freshness requires `observed_msc >= 1 && observed_msc <= now && now - observed_msc <= age` and `quote_msc >= 1 && quote_msc <= observed_msc && now - quote_msc <= age`.

4. **Pre-trade market, calendar, reliability, spread, stop, and cost vetoes**
   - **Session:** `session_verified && session_mode == USTS_S2_SESSION_OPEN && session_start_msc >= 1 && session_end_msc > session_start_msc && observed_msc >= session_start_msc && observed_msc < session_end_msc`.
   - **Calendar:** `calendar_verified && !calendar_blackout`. Unavailable or stale calendar vetoes new entries while existing position management continues.
   - **Broker reliability:** `reliability_ok && max_rejects >= 0 && consecutive_rejects >= 0 && consecutive_rejects <= max_rejects && max_latency_msc >= 1 && latency_msc >= 0 && latency_msc <= max_latency_msc && max_slippage_ticks >= 0 && slippage_ticks >= 0 && slippage_ticks <= max_slippage_ticks`.
   - **Spread:** `max_spread_ticks >= 0 && spread_ticks >= 0 && spread_ticks <= max_spread_ticks` (hard instrument ceiling; never unlimited).
   - **Protective stop & costs:** `min_stop_ticks >= 1 && stop_distance_ticks >= min_stop_ticks`; `stop_loss_cents >= 1`, `spread_cents >= 0`, `slippage_cents >= 0`, `fees_cents >= 0`, `expected_gross_cents >= 1`; checked sum `roundtrip_cost_cents = spread_cents + slippage_cents + fees_cents` must be strictly less than `expected_gross_cents`.

5. **Exact integer volume grid and non-rescaled valuation**
   - Millionths of a lot (`10000` = `0.01` lot): `min_lot_e6 >= 1`, `step_lot_e6 >= 1`, `max_lot_e6 >= min_lot_e6`, `min_lot_e6 % step_lot_e6 == 0`, `max_lot_e6 % step_lot_e6 == 0`.
   - `requested_lot_e6 >= min_lot_e6` (below-minimum is **never** rounded up) and `requested_lot_e6 <= max_lot_e6`.
   - Floored size: `floored_lot_e6 = (requested_lot_e6 / step_lot_e6) * step_lot_e6`.
   - Supplied valuation must match that exact floored size (`valuation_lot_e6 == floored_lot_e6`). No linear rescaling of another size's risk or margin estimate is permitted.

6. **Approved hard risk, margin, and position-limit ceilings (MasterSpecification)**
   - `equity_cents == safety.equity_cents` with `equity_cents` in `[1, USTS_S2_SAFETY_CASH_MAX]`.
   - Checked integer risk sum: `candidate_risk_cents = stop_loss_cents + spread_cents + slippage_cents + fees_cents` (never reduced by any suggested stop).
   - **Individual trade risk (10% ceiling):** `candidate_risk_cents <= UstsS2SafetyCeiling(equity_cents, 10)` (exact floor; equality permitted, +1 cent vetoed).
   - **Aggregate open risk (40% ceiling):** checked `safety.risk_cents + candidate_risk_cents <= UstsS2SafetyCeiling(equity_cents, 40)` (includes all open + pending positions including cancel-requested orders).
   - **Margin utilisation (70% ceiling):** `candidate_margin_cents >= 1`, `margin_stress_cents >= 0`, checked `safety.margin_cents + candidate_margin_cents + margin_stress_cents <= UstsS2SafetyCeiling(equity_cents, 70)`.
   - **Simultaneous position cap (5 slots):** `candidate_slots == 1`, checked `safety.slots + candidate_slots <= 5` (margin headroom alone never waives the 5-slot cap).
   - All applicable vetoes are accumulated in `veto_mask` so multiple simultaneous breaches are reported transparently rather than hidden behind a single error code.

## Implemented evidence

`python3.13 -B EA/Tests/Stage2RecoveryOwner/check_entry_gate.py` — **exit 0**, about
**97 seconds**: **84 assertions / zero failures**, **25/25 compiled and executed semantic
mutations** killed by intended assertions, and **five stateless fresh-process repeats**.
Log: `/home/user/paper-runtime/entry-gate-final.log`.

Coverage includes:
- Full end-to-end clean cycle through `UstsS2EntryGateCycle` with real durable `UstsS2RecoveryOwner`, `FixtureAuthority`, `SafetyFixture`, `DailyFixture`, `IndexedFixture` and `EntryContextFixture`; exact floored lot, projections, and caps with `entry_blocked = true` and `live_send_blocked = true`.
- Ten-instrument monitoring / one-selected-instrument isolation: management, feed, and features run on all ten slots while entry context observation occurs strictly on the single selected slot (and zero times when `-1`).
- Exact $10.00 equity (`100`/`400`/`700` cents, 5 slots) and fractional-cent `$10.09` (`100`/`403`/`706` cents — never rounded up) boundary checks at exact equality and +1 cent; 6th slot vetoed even with full risk/margin headroom; `cancel_requested` pending orders retain slots, risk, and margin.
- Real durable 40% daily drawdown latch vetoing entry via `UstsS2RecoveryOwner`.
- Exact integer volume grid checks: below-minimum never rounded up, between-step flooring only when `valuation_lot_e6 == floored_lot_e6`, mismatched valuation refused without rescaling, above-maximum and unaligned grids refused.
- All individual pre-trade vetoes (session verified/open/half-open window, calendar verified/blackout, broker reliability/rejects/latency/slippage, spread ceiling, stop minimum distance, round-trip cost strictly below expected gross) and simultaneous multi-veto bitmask reporting.
- All upstream lifecycle vetoes (management delivery, audit acknowledgement, safety completeness/emergency, daily monitoring-only, durable snapshot `target_latched` even while non-flat, `drawdown_latched`, unresolved pending intents, stale historical features, wrong active instrument, unopened owner still delivering management first).
- Default-refusing `UstsS2EntryContextSource`, first/second read failures, and all 39 field-by-field second-read mutation races triggering `source_changed` and clearing `floored_lot_e6`.
- Checked signed arithmetic overflow refusal across cost, candidate risk, and projected margin without sanitizer errors, plus same-thread reentrancy refusal inside `entry_source.Observe`.

Development-only corrections during test construction (not counted): one initial checker harness typo (`run_binary` vs `owner.store.run`), one test fixture setup that fed `$10` equity against `$160` seeded peak (which properly triggered the real 40% daily drawdown — preserved as a dedicated real-drawdown test), one copied fixture counter reset (`s.calls=0`), and two unbalanced-parenthesis mutation anchors rewritten to compile cleanly. All final 25 mutations compile, execute, and fail intended assertions.

Fresh broad run `python3.13 -B EA/Tests/run_offline_checks.py` — **exit 1**, about **1009 seconds**:
**986 units / 23 suites**, **five foundation guards**, and all **30 EA scripts** pass unchanged
(including earlier feature, feed, ingress, management, daily, safety, protection, owner, proof,
archive, and backup checks plus all 30 management and 18 daily host scenarios). Stops at the first
Backend mutation collector due to missing `fastapi`. No fresh full-run/Backend/build/browser pass,
package install, or network request claimed. Log: `/home/user/paper-runtime/entry-gate-full-final.log`.

## Integration limits

`UstsEntryGateCycle.mqh` closes the source-level connection from management-first whole-account
review, durable daily/owner state, ten-feed ingress, and completed-bucket features into a strict
integer pre-trade risk and sizing gate. It is **not** wired into protected `TickframeFoundation.mq5`,
contains **no** order sender or live entry authority, and does **not** calibrate strategy signals,
authenticate broker/valuation/calendar/session providers, or prove native MT5/Windows execution.
Five stateless repeats are fixture re-executions, not durable runtime crash proof.

No protected-EA change, terminal/EX5/order/credential operation, operator task, risk/gate change,
deployment, or remote push. Full product and Stage 2 remain unfinished. Final review confirmed **35 earlier native headers byte-identical**, all old tests/checkers/fixtures
unchanged except runner registration, protected EA/ten placeholders/Paper source/data preserved,
**18 frozen deliverable digests valid**, **628 relative Markdown file links resolving** (anchors
unchecked), and whitespace clean. Log: `/home/user/paper-runtime/entry-gate-review-final.log`.
