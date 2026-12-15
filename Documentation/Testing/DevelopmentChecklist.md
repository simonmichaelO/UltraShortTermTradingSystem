# Development checklist and test plan

### Complete offline native Stage 3 orchestration stack (47 headers)

- [x] Market-regime classifier (`UstsRegimeEngine.mqh`) & 4-strategy uncalibrated baseline + hybrid order-type selector (`UstsStrategyEngine.mqh`): **47 assertions, 20 mutations, 5 repeats** ([evidence](Stage3StrategyRegimeChecks.md)).
- [x] Adaptive EA + manual + hedged position manager (`UstsPositionManager.mqh`): **26 assertions, 18 mutations, 5 repeats** ([evidence](Stage3PositionManagerChecks.md)).
- [x] Dynamic risk sizer (`<= 10%` hard cap), 10-instrument correlation/directional caps & cumulative overall-drawdown tracker (`overall_shutdown = false`) (`UstsDynamicSizer.mqh`): **23 assertions, 18 mutations, 5 repeats** ([evidence](Stage3DynamicSizerChecks.md)).
- [x] Dashboard telemetry codec (Adler-32), priority alert queue, intensity presets, safe operator command state machine refusing live `AUTO`, and unified `UstsTradingEngine.mqh`: **31 assertions, 21 mutations, 5 repeats** ([evidence](Stage3TradingEngineChecks.md)).
- [x] Fresh broad run passes **986 units / 23 suites + 5 foundation guards + all 37 EA scripts**; Backend missing `fastapi` recorded without waiver.
- [ ] External/gated operator testing: Windows T1–T2 -> T7 MetaEditor compile-only, Stage 1 Exness terms/hedging (T4–T5), Lane B G1–G3, authenticated providers, approved policies, calibrated out-of-sample strategy validation, Backend/Frontend dependencies, and user-approved GitHub push.

### End-to-end native advisory cycle (`UstsAdvisoryCycle.mqh`)

- [x] Atomic one-shot configuration and unconditional management-first sequencing across all ten feeds.
- [x] Composes micro features, M1/M3/M5/optional-H1 context, twice-read execution reliability, live-injected pending reassessment, per-strategy health, and integer pre-trade risk gating.
- [x] Strict multi-layer `advisory_ready` conjunction (no single-layer bypass) with permanent `entry_blocked = true` and `live_send_blocked = true`, plus reentrancy refusal across `Run`, `RecordStrategyOutcome`, and `ResumeStrategyBucket`.
- [x] 23 assertions, 18 compiled/executed mutation kills, and five stateless process repeats.
- [x] All 33 EA scripts freshly pass; Backend dependency failure recorded without waiver.
- [ ] External/gated blockers: Windows/MetaEditor/MT5 qualification, Stage 1 broker evidence, authenticated providers, approved policies, calibrated out-of-sample strategies, and Backend/Frontend sandbox dependencies.

[Evidence and blockers](Stage2AdvisoryCycleChecks.md). Source-level advisory orchestrator only; protected EA unchanged.

### Native M1/M3/M5/H1 context, execution reliability, pending reassessment & strategy health

- [x] Deterministic M1/M3/M5 and optional H1 completed-bar aggregation with aligned cold/gap exclusion and chunking invariance (53 assertions, 20 mutations).
- [x] Per-instrument hard spread/latency/entry-exit-partial slippage/reject/requote/modify-fail monitor with integer median spread and N-clean recovery streaks (preserving existing management).
- [x] No-send pending-order reassessment (`RETAIN`/`CANCEL_ADVISORY`/`INVALID`) for safety emergency, expiry, spread, broker suspension, setup/structure invalidation, and duplicate IDs.
- [x] Per-strategy configurable (strategy, instrument, regime) consecutive-loss, rolling-window-loss, and rolling-drawdown pausing with isolation and explicit monotone-approval resume (59 assertions, 26 mutations).
- [x] All 32 EA scripts freshly pass; Backend dependency failure recorded without waiver.
- [ ] Qualified providers, durable stream/health recovery, calibrated strategy validation, actual runtime/protection, and native Windows/MT5/broker evidence.

Reports: [multi-frame context](Stage2MultiFrameContextChecks.md) and [execution/strategy health](Stage2ExecutionHealthChecks.md). Advisory source only, never live order permission.

### Native pre-trade entry risk & sizing gate

- [x] Source-level wrapper runs management/feed/features first across ten slots; gates only the single selected instrument.
- [x] Exact integer 10%/40%/70% floored ceilings, 5-slot cap (retaining `cancel_requested` pending orders), and non-rescaled volume-grid flooring.
- [x] Twice-read entry context (39 field-level race checks), session/calendar/reliability/spread/stop/cost vetoes, and simultaneous multi-veto bitmask.
- [x] Durable snapshot checks block on `target_latched` (even non-flat), `drawdown_latched`, lifecycle/storage faults, and unresolved intents; `entry_blocked` and `live_send_blocked` stay true.
- [x] 84 assertions, 25 compiled/executed mutation kills, and five stateless process repeats.
- [x] All 30 EA scripts freshly pass; Backend dependency failure recorded without waiver.
- [ ] Qualified providers (valuation, session, calendar, reliability), calibrated strategies, actual runtime/execution, and native/broker evidence.

[Evidence and limits](Stage2EntryRiskGateChecks.md). Advisory cap-fit diagnostic only, never live order permission.

### Native completed-bucket measurements

- [x] Source-level wrapper consumes accepted ingress pulses after management/feed sequencing.
- [x] Bounded histories, cold/gap warm-up, checked momentum/path/range/structure numerators.
- [x] Replay/idle/refusal are not fresh data; no-completion quotes do not become feature signals.
- [x] 123 assertions, 20 compiled/executed mutation kills and five stateless process repeats.
- [x] All 29 EA scripts freshly pass; Backend dependency failure recorded without waiver.
- [ ] Evidence-based strategy selection/calibration and real-data/out-of-sample validation.
- [ ] Qualified providers, durable recovery, actual runtime/protection and native/broker evidence.

[Evidence and limits](Stage2MarketFeaturesChecks.md). Measurements are not calibrated strategies or entry authority.

### Ten-instrument feed/management integration

- [x] Existing management-first cycle runs before at most one round-robin ingress attempt.
- [x] One-shot exact ten-symbol/cursor configuration; fault isolation, replay/idle and fairness.
- [x] Source ordering, context checks, read-only diagnostics and reentrant-work refusal; no arming.
- [x] 275 assertions, 15 compiled/executed mutation kills and five stateless process repeats.
- [x] All 28 EA scripts freshly pass; Backend dependency failure recorded without waiver.
- [ ] Qualified native scheduler/providers and authenticated lifecycle/stream binding/recovery.
- [ ] Durable cursor/catch-up, native strategy consumption, actual protection and gated validation.

[Evidence and limits](Stage2FeedCycleChecks.md). Source integration is not installed runtime or broker authority.

### Bounded native quote ingress

- [x] Exact symbol/context, twice-read whole batches, contiguous supplied IDs and atomic publication.
- [x] Replay/idle produce no new ticks; gaps/changed/stale/invalid batches fault without partial publish.
- [x] Preserve every per-row completion pulse, including all 64-row batch/frame boundaries.
- [x] 136 assertions, 17 compiled/executed mutations, five stateless fresh-process repeats.
- [x] All 27 EA scripts freshly pass; Backend dependency failure recorded, not waived.
- [ ] Qualified provider/clock/symbol/grid/session source, durable cursor and catch-up scheduling.
- [ ] Mandatory native runtime/strategy integration, native platform and real-data validation.

[Evidence and limits](Stage2QuoteIngressChecks.md). No terminal ingestion, source authentication or entry authority.

### Bounded management-first coordinator

- [x] Deliver independent safety report before all persistence attempts, even with unavailable owner.
- [x] One daily update/at most one audit drain, no hidden retry or reentrant work; scope binding.
- [x] Sink refusal/emergency does not suppress daily bookkeeping; never arm entries.
- [x] 92 assertions, 15 compiled/executed mutation kills and 30 host scenarios.
- [x] All 26 EA scripts freshly pass; Backend dependency failure recorded, not waived.
- [ ] Qualified native scheduling/watchdog, trusted providers/sink and actual emergency execution.
- [ ] Verified platform/broker evidence, day/cash policy/rollover, unlimited retention and readiness.

[Contract, evidence and production limits](Stage2ManagementCycleChecks.md). No runnable-EA change.

### Durable daily-policy integration

- [x] Same recovery owner, twice-read complete evidence and post-source root/file revalidation.
- [x] Derived retained state, checkpoint-floor advance and event committed before report publication.
- [x] Invalid/changed/missing evidence persists a sticky lifecycle hold without erasing peak/latches.
- [x] 71 assertions, 16 compiled/executed mutation kills and 18 portable process scenarios.
- [x] All 25 EA scripts freshly pass; Backend dependency failure recorded without waiver.
- [ ] Qualified authority/storage/providers, verified rollover and approved cash/emergency policy.
- [ ] Mandatory native runtime scheduler and actual protection/notification execution, gated evidence.

[Evidence and production limits](Stage2DailyOwnerChecks.md). No automatic hold repair or day reset.

### Native daily policy core

- [x] Contract first; peak-equity 40% drawdown and 16× start target, sticky latches.
- [x] Overflow-safe inclusive/fractional boundaries; no unproved reset/bootstrap or cash rebasing.
- [x] 452 assertions, 21 compiled/executed mutation kills, three repeated fresh-process runs.
- [x] Fresh full runner retains all 24 EA scripts; Backend missing dependency recorded, not waived.
- [x] Durable recovery-owner integration and portable crash-window evidence for native daily state.
- [ ] Qualified production authority/storage, broker evidence and native Windows crash testing.
- [ ] Qualified broker-day/equity/cash evidence, approved rollover/cash policy and emergency execution.

[Contract/evidence and remaining integration](Stage2DailySafetyChecks.md). Pure no-send source only.

### Joined advisory whole-account safety review

- [x] Contract first; one combined source and exact second read for protection plus monetary exposure.
- [x] All origins/instruments; observed-stop risk, conservative supplied conversion/cost reservations.
- [x] Cancellation/unknown outcomes retain pending risk, margin and slots; incomplete never means zero.
- [x] Checked arithmetic and exact 10/40/70% / five-slot comparisons, no entry authority or sends.
- [x] Same recovery owner, independent of storage/root readiness; original protection tests preserved.
- [x] 405 assertions, 32 compiled/executed mutations, eight stateless fresh-process checks pass.
- [x] Prior native/offline suites and 25 JS pass; Backend/build/browser failures recorded, not waived.
- [ ] Real trusted valuation/observation sources, monetary correlation/sizing and pending reconciliation.
- [ ] Native runtime/account enforcement, day/cash/emergency/protection execution and stage evidence.

[Evidence and dependency limits](Stage2AccountSafetyChecks.md). This advisory source does not change
approved risk settings or unlock any gate. No orders/terminal/EX5, new operator task or remote push.

### Independent advisory protection review (source-only)

- [x] Contract before code; whole-account source identity/freshness/bounds and exact second read.
- [x] Per-position manual/EA/other review independent of entry selection, storage/root/ready state.
- [x] No widening, conservative broker-distance checks, no unconfirmed attachment marked protected.
- [x] Source loss/change clears suggestions and requires emergency assessment; entry never authorised.
- [x] 340 portable assertions, 25 compiled/executed mutations, seven stateless fresh-process checks.
- [x] Prior owner/proof/archive/backup and integrated native/offline regressions retained and pass.
- [ ] Fresh full Backend/build/browser qualification: dependencies missing; no install/full-pass claim.
- [ ] Qualified structural/volatility stops, real trusted observations, scheduled broker confirmation.
- [ ] Actual independent protection/emergency procedure and account-wide monetary-risk integration.

[Commands, limits and failures](Stage2ProtectionReviewChecks.md). Source-only review is not installed
position protection. Risk/stage/broker gates unchanged; no orders/terminal/EX5 or remote push.

### Bounded backup export increment (source-only)

- [x] Contract before code; derived exact-root inventory, immutable payload readbacks and manifest last.
- [x] Integrated owner export revokes Paper; final originals/root/copy checks; no root/floor advancement.
- [x] Non-ready retained-root diagnostic; no repair/restore or acknowledgement replay after reply loss.
- [x] 868 assertions, 18 compiled/executed mutations and ten process scenarios; prior native checks pass.
- [x] Broad attempt recorded honestly: 986 offline units, five guards, 21 EA scripts and 25 JS pass.
- [ ] Fresh full regression: Backend missing fastapi/pyotp; build/browser missing Vite/Playwright.
- [ ] Independent media, authenticated custody, encryption, approved restore and Windows qualification.
- [ ] Native runtime/protection/providers, retention/rollover and stage completion remain gated/open.

[Exact commands, failures and limitations](Stage2BackupExportChecks.md). No dependency download or
new terminal/order/EX5/operator action. Risk and broker gates unchanged; local commit only, no push.

**Status:** Stage 1 broker verification is in progress. An [offline symbol and lot-size suite](OfflineSymbolSizingChecks.md) tests synthetic boundary cases while broker and quote checks remain open. At the user’s request, the [read-only web status and sample preview](WebSampleChecks.md) and the [separate Access Lab](AuthLabChecks.md) were developed early using fixtures. The [offline SQLite storage exercise](SQLiteStorageChecks.md) verifies synthetic sample persistence and restore; the [separate Sample History view](SampleHistoryChecks.md) reads a verified copy. The [loopback-only Local Workspace](LocalWorkspaceChecks.md) adds that view to the dashboard without creating or seeding a store. None of these completes Stage 6 or bypasses any broker, safety or integration gate. The documentation and local repository are not a broker runtime validation. Items below refer to this project's code and environment, not to a vendor's claims. Record the date, version, result and sanitized evidence with each completed check.

**Implementation update:** [Stage 2 foundation increments](Stage2FoundationChecks.md) now include
supplied-fact account classification, exact-name selection and supplied-tick aggregation.
[S2-04 recovery/events scaffolding](Stage2RecoveryAndEventsChecks.md) adds supplied-checkpoint
validation and an in-memory event FIFO, not crash-consistent native persistence.
[S2-05 no-send intents/lifecycle](Stage2IntentLifecycleChecks.md) adds proposal bookkeeping and
sticky storage/audit prerequisite gates, with independent management eligibility. It is not an
execution adapter or a protection loop.
[TFLS1 snapshot/cold-restore source](Stage2LifecycleSnapshotChecks.md) now preserves explicitly saved
state across separate host processes with authority revoked; 1,068 additional assertions and 16/16
mutations passed. The [Off-only persistence owner](Stage2DurableLifecycleChecks.md) now wraps limited
no-send transitions with commit-before-publication and process-death tests (212 assertions, 10/10
mutations). The [independent audit writer/drain](Stage2DurableAuditChecks.md) now logs before committing
queue removal (234 assertions, 9/9 mutations). Full lifecycle integration, trusted context/floor
allocation and native Windows verification remain open. The [bounded history catalogue](Stage2AuditHistoryChecks.md)
now verifies up to 64 consecutive acknowledged records from genesis, including empty-queue recovery
(257 assertions, 10/10 mutations). Mandatory integration, authenticated roots and larger segmented
archives remain open; history gaps/capacity exhaustion block rather than reset.
See the [completion handoff](CompletionHandoff.md) for the final offline-batch status; no trading
readiness or stage completion is implied.
The [authoritative risk arithmetic baseline](RiskLimitsChecks.md) resolves future-code policy
values, not the persistent Stage 5 enforcement. These are portable-tested helpers only;
Stage 2 and Stage 5 remain unsigned and no operator gate is bypassed.

## Rooted archive-segment continuation — bounded source evidence

- [x] Pre-code contract and integration into existing root/owner, not another detached archive reducer.
- [x] Fixed 16-record TFAS1 / four-segment TFAC1; exact scoped prefix links, mandatory explicit genesis,
  current/previous catalogues, non-overwriting adapters and independent current/pending root/floor.
- [x] Segment → catalogue → safe snapshot → authority commit/readback before result; partial/uncertain
  publication freezes; seal-only resolution never repairs missing files or restores a prior result.
- [x] Backup checks exact original records/current catalogue/segments; no deletion/eviction/reset.
- [x] 2,138 new assertions, 18 compiled/executed mutations, normal + nine process interruption windows,
  independent zlib bytes; prior owner/proof suites retained; 986 units/23 suites, 5 guards,
  23 checkers, 528 Backend and 25 JS passed.
- [ ] Fresh build/browser unavailable (vite/playwright absent, 127); no dependency/network installation.
- [ ] Larger active-history rollover/segmented retention: 64-event bound still blocks event 65.
- [ ] Authenticated platform providers/keys/genesis/Windows custody and native/runtime integration.
- [ ] Production backup copying/encryption/restore approval, retention duration/deletion policy.

[Full contract, precise commands/window outcomes and limitations](Stage2ArchiveSegmentsChecks.md).
No stage sign-off, owner-side task or broker/runtime permission is implied.

## Proof-lifecycle continuation — source evidence only

- [x] Pre-code contract; actual rooted owner extended, not a disconnected reducer.
- [x] Canonical same-day checkpoint generation/floor advance with no rebase/peak/latch/fault loss.
- [x] Default-refusing root-bound evidence source; two identical observations + final history check.
- [x] Ephemeral local Off/Paper/one selection; original native gate; no-send proposal + source receipt
  saved before output; restart/mutation/fault revocation; Off without IO; independent management eligibility.
- [x] 173 new assertions, 17 executable semantic mutations, Paper/checkpoint each normal + five
  interruption cases; original 207-assertion owner suite retained; full 986 units/23 suites,
  5 guards/22 checkers/528 Backend + 25 JS tests passed.
- [ ] Fresh build/browser: unavailable vite/playwright (127); no dependency/network installation.
- [ ] Authenticated production evidence/root providers, genesis/custody/freshness/Windows validation.
- [ ] Actual independent protection, connected runtime, broker day/cash/commands and live authorisation.
- [ ] Authenticated archive segmentation, backup custody/restore/retention and all native stage evidence.

[Contract, source boundaries, commands and limitations](Stage2ProofLifecycleChecks.md). No operator
action or stage completion; previous sections below record earlier increments.

## Native recovery-owner continuation — partial evidence, no checked stage gate

- [x] Pre-code contract for default-refusing independent root authority, mandatory genesis-prefix
  checks, reserve-before-write / commit-before-output, explicit seal-only pending resolution.
- [x] New Off-only joined owner portable-tested: 207 assertions, 17 compiling/executing mutations,
  drain normal + 8 and restart normal + 5 death/reply-loss windows; management eligibility independent.
- [x] Exact current bounded backup-prefix verification and no-eviction/capacity refusal.
- [x] Fresh 986 offline units/23 suites, 5 protected guards, 21 script checkers, 528 Backend and 25 JS
  tests; existing native modules/Paper source/18 frozen deliverables preserved.
- [ ] Fresh frontend production build/browser run in this continuation: unavailable `vite`/`playwright`
  dependencies, exit 127; no network installation. Prior results are historical only.
- [ ] Real authenticated independently retained platform root, approved genesis provisioning,
  Windows custody/atomicity/lease qualification and global runtime integration.
- [ ] Supplied-proof then real native connected/reconciled/unprotected-position lifecycle/arming,
  broker checkpoint/day/cash reconciliation and independent actual protection loop.
- [ ] Authenticated archive segments/rollover, backup custody, restore approval and retention.

[Report, exact commands, limitations and remaining priority A–D work](Stage2RecoveryOwnerChecks.md).
No terminal/operator action requested; no native compilation/execution or stage sign-off implied.

## Integrated Paper implementation evidence — no stage sign-off

The [native-source Paper workbench](IntegratedPaperChecks.md) joins data/features, decisions, risk,
no-send intents, synthetic positions/protection, controls and archive replay in one application.
Portable/API/browser verification passes. This does **not** check off native operation, persistent
account lifecycle, qualified strategy, authenticated production communication, broker execution,
MT5 validation or any stage gate. T0–T2/T7, D-007 and demo G1/G2/G3 are unchanged.

The active [Paper workspace continuity](PaperWorkspaceContinuityChecks.md) now persists and replays
synthetic commands, cold-recovers Off, retains exposure/reservations and rejects stale/duplicate input.
Forty workspace tests, eight executable Python mutations and ten browser flows pass. This is not
native account recovery, authenticated anti-rollback evidence or a stage sign-off.

The [working-app storage-continuity correction](PaperStorageContinuityChecks.md) now refuses missing/
replaced stores, pins file/writer identity, validates unchanged schemas, closes SQL connections and
checks running committed registries. Dashboard storage checks preserve exact pending requests without
reset/replay. **62 new storage tests + 1 cold-head preservation case / 10 new Python mutations** pass;
final totals are **528 Backend / 25 Paper JS / 20 browser flows**. This is not Windows/native recovery,
trusted cold anti-rollback, backup/restore approval or stage sign-off. No new owner task is needed.

The [integrated Paper operator-access profile](PaperOperatorAccessChecks.md) now gates the working
Paper app with password/TOTP, persistent sessions, CSRF/origin checks, logout and fresh-enable checks.
**38 access tests / 9 Python mutations and 19 total browser flows** pass. This opt-in POSIX profile
is **not Stage 6/7 completion**, Windows/remote approval or an authenticated native bridge. The hosted
preview remains explicit public fiction; no real owner credential or provisioning task is requested.

The [supplied-clock daily-risk profile](NativePaperDayChecks.md) now integrates exact-boundary
proof, unknown coverage, preserved peak/latches, segregated unapplied capital facts and a Daily risk
view with Paper execution/replay. **77 native assertions / 11 mutations and 37 API tests** are
synthetic evidence only, not closure of broker-day verification, cash policy approval or Stage 5/7.

The [supplied-fiction execution profile](NativePaperExecutionChecks.md) is now integrated with
Paper research/baseline decisions, risk reservations, observed replies/fills, cancellation, explicit
recovery, durable replay and the Execution view. Its 137 native assertions / 12 semantic mutations,
39 API cases and 14 browser flows are synthetic evidence, **not closure of Stage 4/5/7 or a real
broker adapter**. Production native implementation and all staged proof still remain open.

The [native decision research profile](NativeDecisionPipelineChecks.md) now exercises M5/M3/M1 plus
optional H1, 1/5/10-second/tick context, three strategies and eight engine measurements in the integrated
application. Native 163 assertions/13 compiling mutations and the expanded API/browser suites pass.
Thresholds remain research hypotheses: calibration, probability, performance segmentation, bounded
validated adaptation and all native/broker evidence still prevent Stage 3/full-product sign-off.

## Stage 1 — exit checklist

- [x] Preserve the master requirements; document architecture, security boundaries and the desired risk settings without changing them.
- [x] Review official Exness demo, execution, margin, symbol, timing and legal materials, and MetaQuotes account/calendar/terminal behavior.
- [x] Prepare Windows steps, a versioned project starter and a blank inventory (now ten canonical instruments; no observed properties in the template).
- [x] **First task (operator-reported):** Windows MT5 Standard demo login matched and used read-only access with Algo Trading off; MetaEditor opened. MT5 version 5.00, build 6316. No orders or real deposit reported.
- [ ] Inspect all ten account-specific specifications and note unavailable/missing fields. Verify server offset, session availability and the Calendar tab with observed timestamps, rather than copying advertised values. Record midnight reset evidence separately from commercial swap rollover.
- [ ] For BTCUSD and ETHUSD, verify exact account names and entity availability, regular/weekend quote and trade sessions, restrictions or maintenance, and effective minimum size, size step, costs and margin. The [public crypto review and offline test plan](CryptoWeekendFeasibility.md) are not account proof. No order or automated probe is authorized for this check.
- [ ] Identify the applicable broker entity and verify the terms for automated collection and later demo order tests. Confirm pass/fail or explicit unavailability per workflow. Obtain broker clarification for ambiguous use. No collector or trading EA runs against Exness before the applicable gate.
- [ ] Confirm retail hedging mode and opposite-position permission via authoritative account evidence or a permitted, read-only MT5 diagnostic. Do not place an offsetting test order just to check Stage 1 account mode. Calendar programmatic freshness and tick throughput get further validation when the probe is permitted.
- [x] Windows Git history and private source transfer checked (operator-reported). The v0.6 private restore and later v0.7 branch/tag push are separate from local SQLite persistence.

The [offline safety-gate week](OfflineSafetyGatesChecks.md) now exercises the session, clock, latch, permission, config and audit refusal logic on supplied facts, so the remaining items below are evidence collection on the account rather than rule design. The operator previously reported eight partial FX/gold observations and Calendar visibility; neither added crypto contract has been observed on the demo. Full specification and execution-mode verification, fresh quote times, broker clock, session checks and calendar freshness are not complete. Private notes are not included here. Treat a missing supported symbol or unverified account capability as a blocker for the affected path. If broker permission blocks a native probe, continue **offline only** by explicit exception; do not mark on-broker feasibility passed. Stage 1 requires evidence, not a real-money trade. If no quotes arrive outside market hours, don't infer instrument availability or calendar health from that interval.

**Separate offline checkpoint:** [Offline Replay v0.8](OfflineReplayChecks.md) is a runnable one-position reference simulation with generated inputs and a local archive. The synthetic tape, costs and latches are test evidence only; they do not satisfy native EA, broker, data access, execution, account protection, security, demo or live acceptance.

**Native compile-only checkpoint:** [No-send safety v0.3](OfflineNoSendSafetyChecks.md) bundles 66 portable checks for pending entries, daily locks, session boundaries and cost stress. The operator reported **0 errors, 0 warnings** on the HP. No repeat is needed. Neither these fixtures nor compilation authorize native execution, connection, broker collection or any stage sign-off.

**Offline restart fixture:** [Two-intent restart check](OfflineRecoveryChecks.md) passed in Python with a closed scratch checkpoint and supplied evidence. It does not verify native recovery, broker-side protection or a production control path. No HP action is required.

**Offline shadow fixture:** [Paper replay](OfflineShadowReplayChecks.md) accounts for generated bid/ask, entry delay and costs on a separate virtual ledger. It refuses missing-data fills and keeps the fictional account locks independent. This is not live or demo performance or a Stage 3 sign-off. The [separate paper exit check](OfflineExitDelayChecks.md) distinguishes an observed trigger, an eligible quote and a modeled close. A missing quote can leave simulated exposure open; it does not verify real stop execution or define an emergency order policy.

**Integrated offline review:** The [Offline Workbench](OfflineWorkbenchChecks.md) combines the fixed replay cases and a new cross-symbol recovery walkthrough in one file. It is not an integration with a terminal or a broker. No stage gate changes.

**Offline order lifecycle:** The [Execution Workbench](OfflineExecutionChecks.md) verifies mock market, limit and stop entry pricing, depth-limited partial fills, quote gaps and withdrawal proof for one fictional intent. It keeps a confirmed fill on the book through cancellation or expiry of the remainder. This is partial Stage 4 evidence; native management, delayed or out-of-order confirmation, retries and broker behavior remain unverified. No gate is signed off and no operator action is needed.

**Offline late-fill recovery:** The [Late-fill Recovery Notebook](OfflineEntryHistoryChecks.md) records a separate-process journal reopen, delayed protection and quote joins, rejection of stale or flat history, and reinstatement of risk reservations when newer evidence disputes a verified release. This covers supplied facts for one mock order; broker history coverage, native restart, and approval for order-capable testing remain open. No operator action is needed.

**Offline paired-order account review:** The [Paired-order Review](OfflinePairedOrdersChecks.md) checks that the two reserves remain distinct through interleaved evidence and a separate-process restart. It tests a whole-account read, separate equity freshness and a retained same-day drawdown lock. This is two-order synthetic evidence only; no candidate is booked, no operator action is needed and Stage 4 stays open.

**Offline position continuity:** The [entry-to-close check](OfflinePositionContinuityChecks.md) derives an observed partial close from a reconciled mock entry. It persists close deals, cash and residual exposure with the paired entry book, then requires fresh residual protection and a whole-account join rather than reusing the pre-close position. This does not verify native position management or authorise order-capable testing.

**Offline stop recovery:** The [stop evidence check](OfflineStopRecoveryChecks.md) tests a scoped tightening proposal, acknowledges it without booking a change, rejects stale or wider reports, and re-verifies the remaining position after restart. It includes exact after-cost break-even and a quote crossing without an inferred exit. No trailing strategy, venue stop behavior, native runtime or stage sign-off is verified.

**Offline stop/close race:** The [Stop & Close Race review](OfflineStopCloseRaceChecks.md) keeps a stop proposal, its receipt, a follow-on close and residual stop proof as separate records on one residual. Only joined deals change open volume, and a quote through the stop infers no fill. No venue stop behavior or native runtime is verified.

**Offline adaptive trailing:** The [adaptive trailing check](OfflineTrailingStopChecks.md) derives trailing suggestions on one verified residual from a fixed validated policy and only ever outputs a price. A suggestion becomes a proposal that still needs separate verification to move the confirmed stop; locked profit is never a credit, the confirmed high-water never regresses, and after the bounded allowance is spent the rule stops suggesting rather than sending. No venue stop behavior, native runtime or stage sign-off is verified.

**Offline two-position trailing:** The [two-position review](OfflineMultiTrailChecks.md) widens that rule to two proved residuals on one tape, with account-wide request IDs, one whole-account read that must name both confirmed stops, per-leg proof and freshness, and no netting of one leg's locked profit against the other's risk. Trailing more than two positions and native multi-position recovery remain unverified.

**Offline safety-gate week:** The [safety-gate review](OfflineSafetyGatesChecks.md) puts the session, clock, permission, config, audit and latch families into one running reducer over six fictional server days, and answers only whether a hypothetical intent may be evaluated. A feed can narrow the supplied table but never widen it, an exit is judged on a shorter list than an entry, an unsound clock disarms the week, latches are sticky until a proved day roll, restores are digest-bound, and caps cannot move. This is the **offline-only exception** for the session, clock and calendar items above: it exercises the refusal logic on supplied facts and verifies no broker session, specification, clock or account capability. No operator action is needed.

## Staged implementation and gates

| Stage | Deliver | What must pass before relying on it |
|---|---|---|
| 1. Feasibility and setup | Documentation, seed repository and a verified read-only demo environment. | Exit checklist or an explicit offline-only scope. |
| 2. EA foundation | Native EA skeleton, symbol and account discovery, bounded tick capture, trade-state observation and recovery scaffolding. Order interface cannot send. | Compile in MetaEditor on Windows and retain build output. Confirm all mappings, account refusal, tick cursor/gap behavior, calendar probe, logging and restarts. |
| 3. Trading intelligence | Individually tested feature engines, rule baselines, local scoring, session/regime segmentation and a shadow evaluation path. | No look-ahead, correct 1/5/10 s bars, independent engine fixtures, reproducible decisions and explainable rejections. Model changes bounded and reversible. |
| 4. Execution and position management | Simulated adapter for market/limit/stop, pending life cycle, SL/trailing, stacking, manual management, exit and partial-close behavior. | Mock or replay tests for rejections, delayed or partial fills, wrong symbol/ticket, bad volume/SL, retries and cancellation races. Keep order sending disabled while Stage 5 gates are unproven. |
| 5. Risk and account protection | Hard entry vetoes, persisted daily latches, cap arithmetic, restart recovery and approved fail-safe actions. | Boundary and fault tests; only after they pass and broker scope is clear may guarded demo order tests begin. No real order endpoint enabled by default. |
| 6. Dashboard | FastAPI + SQLite, React + Vite, login/2FA, analytics, controls and alerts with explicit data provenance. | Auth and session checks, safe defaults, guarded config edits, offline/empty/stale UI, desktop and mobile layouts. |
| 7. Integration | State sync, signed control path, dashboard-independent protection, notifications and recovery. | Deny stale/replayed commands; stop/restart API and terminal separately; verify broker acknowledgements, protection, duplicate prevention and degraded states. No notification dependency. |
| 8. Validation | Real-tick historical runs where covered, out-of-sample evidence, cost/latency stresses and sensitivity. | Freeze rules before untouched evaluation. Check data gaps, calendar time, realistic fills, uncertainty and stability, not historical return alone. |
| 9. Exness demo forward tests | Reproducible benchmarking of Standard, Pro, Zero and Raw Spread demos where available. | Broker acceptance and protection behaviors as measured below. A failure on an account is a failure, not missing data to hide. |
| 10. Live-readiness assessment | Document GO/NO-GO and reasons; deployment only if explicitly approved. | Sufficient out-of-sample and stable forward evidence, positive net expectancy after costs with understood uncertainty, acceptable stressed drawdown, validated execution/recovery, broker eligibility and no unresolved critical safety defects. It is acceptable to conclude NO-GO. |

### Required risk and recovery cases for later stages

- At $10 equity, check below/equal/above the modeled $1 single-entry risk, $4 aggregate risk and $7 projected margin boundaries. The model must round volume down or reject; an unsafe minimum lot must never be rounded up. Test non-USD deposit currencies and adding risk while a previous symbol still has positions.
- Day start $100, later peak $150: compare equity immediately above $90 to $90 and below. Test floating P/L, costs, missed or mid-day startup snapshots, restart around midnight, clock skew, day transitions with no ticks, preservation of latches, and no early drawdown reset. Separately test $10 start and $160 target equality; new entries remain off after the target even if equity falls while positions are managed. Verify explicitly authorised restart and policy precedence. Test capital movements per the policy agreed before Stage 5; never silently count a deposit as strategy profit.
**Offline account protection:** The [account-protection week](OfflineAccountProtectionChecks.md) now carries offline fixture evidence for part of the two bullets above and the install/mode/dependency bullet below: missed and mid-day startup snapshots (proved versus derived), a restart around midnight with no ticks, clock skew, a day transition with no audit row, preservation of latches with no early drawdown reset, capital movements that re-base day-start equity, target, peak and equity together so a deposit is never counted as strategy profit, no cap override via intensity after a balance change, no entry on install or restart until a proved arming, no entry on an unapproved account mode or opposite-position permission, malformed settings refused by name, and independent management of existing exposure when the API, UI, Telegram, calendar, disk or network is impaired. It is a Python reducer over supplied fictional facts: it verifies no real account mode, deposit, withdrawal, balance, dependency or native restart, and it does not pass a stage gate. Still uncovered: explicitly authorised restart and policy precedence, BTC/ETH minimum and residual sizes, and any on-account confirmation of a real floating profit, cost model or stressed cost (modelled separately below).

**Offline micro-account sizing:** The [micro-account sizing week](OfflineMicroAccountSizingChecks.md) now carries offline fixture evidence for the whole of the first bullet above and for the correlated-exposure part of the Friday–Monday bullet below: $10 equity judged below, at and above the modeled $1 single-entry, $4 aggregate and $7 projected-margin boundaries with each cap inclusive at its own edge and refused one cent over, the same boundaries re-walked at $20.00 and $15.00 after a deposit and an equity mark, volumes that round **down** to the grid step and are then judged at that floor so an unsafe minimum lot is never rounded up and an oversized one never clamped, below-minimum and above-maximum volumes refused under their own names, candidate costs supplied rather than derived from any price, stop, spread or leverage, non-USD deposits (`EUR`, `GBP`, `NGN`, `BTC`) refused and counted separately from an invalid amount with the figure restated in its own currency, a withdrawal that would empty the account refused, risk added while another symbol still holds a position judged against the whole book, carried account-level risk counted against the aggregate and margin caps but never closable, a 30 % correlated sub-limit inside the aggregate over a `crypto` group of two symbols, and an open position that a mark pushes over its cap reported and counted but never closed, re-sized or margin-called. A refused candidate is asserted to change nothing across all sixteen refusals and `fits + refused == candidates` reconciles. It is a Python reducer over supplied fictional facts: the cap percentages are fixture design choices, not broker rules, and it verifies no real balance, equity, broker margin calculation, lot or step specification, currency conversion, session or restriction, and it does not pass a stage gate. Still uncovered: real broker minimum and residual sizes for BTC/ETH, any on-account confirmation of a real floating profit or stressed cost (modelled separately below), and any verification that a real account's margin, contract size or step matches the supplied grid.

**Offline floating target:** The [floating-target day](OfflineFloatingTargetChecks.md) now carries offline fixture evidence for the *floating P/L, cost and daily-target* half of the second bullet above — not the on-account evidence that bullet still requires: one fictional **$100.00** day proved rather than derived and never restated; a daily target accepted only as an **equivalence** (`target * 100 == day_start * 160`), compared as a cross-product, so $159.99 and $160.01 are mismatches rather than rounding, and equality re-walked at five scales down to **$10.00 start / $16.00 target**; a candidate cost judged at a supplied stress multiplier from 1 to 3 as `cost * multiplier` inside **5 % of marked equity**, compared as `judged * 100 > marked * 5` so no budget is rounded first, **inclusive at its own cent** (250 fits, 251 is refused, at multiplier two against $100.00) and **re-read after every paid cost**, because paying a cost lowers the marked equity the next candidate is judged against; floating profit **derived** from the supplied entry, side, volume and mark with the gap flipped for a sell before it is scaled, floored to whole cents and **refused rather than rounded** when a fraction of a cent would be needed, with the refusal naming the signed gap and volume in words; a mark fresh inside a **3 s** window inclusive at its own edge, while a stale mark, a mark dated after its arrival, a mark for a symbol with no position and a negative or non-whole mark each record nothing under their own name; a close that realises **exactly the last floating figure**, pays its own supplied cost, drops the mark and removes the position, so a realised loss is booked at the figure it was derived from and never as its absolute size; a target latch that is **inclusive at $160.00 exactly**, fires once per day, turns **new entries off while management stays on** — including an entry whose stressed cost is tiny — **never unlatches on a dip** below the target, and is cleared only by a day roll that **charges each open position its supplied swap in cents**, advances the fixture day by **exactly one** and does not re-arm the latch, so the next day has to reach the equivalent target again on its own marks; six blocking reasons answered in **one fixed order** (`no_day_start`, `no_target`, `target_reached`, `stressed_cost`, `symbol_already_open`, `shape`), which is why a latched day refuses even a malformed entry under `target_reached`; positions always listed in the binding order `FXGOLD, BTCUSD, ETHUSD` rather than arrival order; a premature roll, target or entry named as premature rather than wrong; and a fault injection that empties the derived answers without touching the book. A refusal is recorded exactly as read and then blocks, while a malformed, stale or future-dated reading records nothing and is counted in its own bucket, so the 24 refusals, the 32 adopted facts and the 37 counters reconcile across 62 supplied facts in six sections. It is a Python reducer over supplied fictional facts: the five percent ceiling, the 160 percent target, the three-second mark window, the greatest stress multiplier of three and the three-instrument binding set are fixture design choices restated by the journal anchor, it verifies no real floating profit, spread, commission, swap, margin, contract size, mark feed, clock, day boundary or daily target, and it does not pass a stage gate. Still uncovered: a real account's floating profit and cost model, its actual swap charges and day boundary, the capital-movement policy agreed before Stage 5, explicitly authorised restart and policy precedence, and real BTC/ETH minimum and residual sizes.

**Offline residual scope:** The [residual-scope week](OfflineResidualScopeChecks.md) now carries offline fixture evidence for the *modelled* half of the degraded-state questions the Off/Paper, restart, acknowledgement and protection bullets below raise — not the on-account evidence those bullets still require: **105 supplied facts in six sections** over one fictional week, ending armed in paper mode on arming context 2 with a measured skew of −2 s, +$10.00 realised, $0.20 of costs paid, nothing outstanding and two protected tickets. A clock skew is **derived as `server − local` and never copied**, and the tolerance is **inclusive at its own two-second edge** — 3 s is unsound, disarms the week and is refused with the figure it measured named in words, while 2 s and −2 s are both sound — because a skewed clock cannot date a latch or a day roll. **`off` outranks a later `paper`**, so a paper reading offered while the switch is off is refused and the switch stays off, and there is no live mode in this slice at all. An authorisation is **scoped to `restart`, `entry_test` or `unwind`, withdrawable, and never inferred from a success**; an authorised restart **advances the arming context by exactly one, leaves the master switch `unproved`, disarms and spends the reconciliation and reachability proofs**, an unauthorised one disarms without creating anything, and a restart reason outside the pinned vocabulary records nothing at all. **Reconciliation is the only fact that can re-arm**, it must **agree with the book rather than overwrite it** (a disagreement is refused and the book is left alone), and an agreement only re-arms while the mode is paper, the clock is sound and the broker is reachable. One **outstanding pending blocks a second intent on its own symbol**; a **`lost` pending outcome leaves the pending outstanding rather than assumed filled**; a **fill becomes an unprotected position** carrying the pending's own facts and vetoes every new entry until a stop is proved; a **duplicate acknowledgement never overwrites the first** and a **lost acknowledgement leaves its request unresolved**. An **unreachable broker turns entries off while management stays on**, reachability is never inferred from a success, and an unknown state never adopts `reachable`. A stop **may only tighten** — the wrong side of the entry and a wider figure are each refused under their own subject, while restating the identical stop is not a widening. A partial-close **residual below its minimum is refused, never rounded up, and the minimum is inclusive**; a residual **off its step is refused, never snapped down**; a close of the whole volume removes the position and its trail. The **confirmed high-water never regresses**, a suggestion above its own high-water is refused and spends no allowance, and once the **allowance of two** is spent the rule **freezes instead of suggesting** — a frozen trail still adopts a higher high-water, and a suggestion is only ever a price, never a moved stop. **One hedge leg is unwound against its own ticket and volume**, a **non-zero credit is refused as netting** so one leg may never net the other, and a fully unwound leg leaves no trail state behind. A **size grid is observed once and remembered**, a minimum that is not a whole number of its own steps is malformed, and **a disputed re-read is refused rather than adopted**. An entry question is answered against **all eleven reasons in one fixed order** and reports **only the first that holds**; it is never an order. **123 tests**, **101/101 mutations caught** with 15 further guards verified inert, **4 025 Chromium proofs** comparing every rendered panel of all 105 frames cell by cell against the reducer's own replay, and a deterministic **428 431-byte** export (SHA-256 `ae5baf5f8fe1b7eaee9f4cf5eae1ae3705f198f0dfe0a4000921aaf9f7d08886`). Every clock second, switch reading, authorisation, restart, reconciliation, pending, acknowledgement, ticket, stop, residual, high-water, credit and size grid is supplied fiction: no real clock, server offset, master switch, restart, position or pending reconciliation, broker acknowledgement, connection state, minimum lot, volume step, stop placement, trailing rule or hedging restriction is verified, no instrument is priced, nothing is sent, and **no stage is signed off**. No operator action is needed.

**Closure and handoff (historical offline fixture batch):** The [closure and handoff record](OfflineClosureAndHandoff.md) consolidates the verified state of all eighteen standalone deliverables — digests pinned machine-readably in `LocalData/DELIVERABLE-DIGESTS.sha256` (18/18 `sha256sum -c` OK), 23 offline suites totalling 986 tests, the mutation batteries, the portable C++ checks and the Chromium proofs, with the checker generators kept inside the repository so any committed browser check can be regenerated and compared byte-for-byte — and then lists, stage by stage, the exact evidence each open stage still needs and on which machine. That fixture evidence programme was closed; its remaining observation tasks are operator-gated, but the current full-system source/integration work is not complete or wholly blocked on the owner. No operator action was a deliverable of that historical fixture closure. At the owner's request, the operator-gated half is now issued as the [operator evidence task list](../Installation/OperatorEvidenceTasks.md): seven read-only Windows tasks plus a compile-only task, each with its gate, capture spec and drop point at `Documentation/Evidence/Stage1/`; the four unchecked boxes above map to T2, T3, T4 and T5, and no task places an order, runs a probe or a collector, or executes a compiled `.ex5`.

**Offline symbol specification:** The [symbol-specification week](OfflineSymbolSpecificationChecks.md) now carries offline fixture evidence for the *modelled* half of the four specification and account bullets above — not the on-account evidence those bullets still require: the ten canonical exact names compared with no case folding, trimming or suffix guessing; seven specification fields per instrument kept apart as observed, advertised, absent, unavailable or never read, none defaulted; a server offset measured from a paired local/server timestamp whose advertised figure can dispute but never win, a dispute withdrawing the derived weekday; a Calendar reading refused as premature before any offset and whose disagreement clears the previous agreement; quote and trade sessions per symbol, per weekday and per kind with overnight windows wrapping and no global weekday switch; maintenance windows as their own market state and an observed closure never sharing a word with missing proof; a broker-server midnight as the only fact that advances daily state, inside its own 60 s window, with swap rollovers, maintenance reopenings and advertised midnights refused under their own names; and the retail hedging mode plus opposite-position permission the scope gate demands, each refusal naming which half is missing. Refusals are recorded exactly as read and then block, while malformed, stale and future-dated readings record nothing and are counted separately, so the 43 refusals, the 102 adopted readings and the 43 counters reconcile; blocking reasons are reported in one fixed order with per-field and per-session subjects. It is a Python reducer over supplied fictional facts: it verifies no real specification, offset, Calendar, session, maintenance window, midnight, swap charge, entity, terms, account mode or permission, and it does not pass a stage gate. Still uncovered: everything the four bullets require on the account, plus real weekend restrictions and effective minimum size, step, costs and margin for BTC/ETH, and any reconciliation of a supplied grid against a real account.

**Offline command channel:** The [command-channel week](OfflineCommandChannelChecks.md) now carries offline fixture evidence for the Stage 7 "signed control path" row above and for the requested-versus-acknowledged part of the Off/Paper bullet below: stale and replayed commands denied under separate names, a reused nonce denied even under a fresh sequence number, expiry and not-yet-valid windows inclusive at their own edges, another account, another environment, an unknown schema or version and a superseded arming context each refused by name, a wrong signature refused after scope but before any limit, no command able to move the caps, an emergency stop that latches until it is explicitly cleared with fresh authorisation, a symbol switch acknowledged only as pending and cleared to disarmed whether confirmed or denied, a restart that creates a new arming context and carries no authorisation across, a closed or degraded mailbox that keeps the last acknowledged state instead of guessing, every alert sink down at once with a command still applying, and requested state kept separate from acknowledged state at every step. A refused command never advances the sequence, so it cannot wedge the next honest one. It is a Python reducer over supplied fictional facts signed with a fixture key: it verifies no real mailbox, `MQL5/Files` bound, `WebRequest` policy, dashboard, notification path, authentication scheme or key exchange, and it does not pass a stage gate. Still uncovered: broker acknowledgements, duplicate prevention and degraded states on a real terminal, stopping the API and the terminal separately, and any notification-independence claim on running software.

- Test a simulated Friday–Monday with the selected crypto instrument open and FX/gold closed, maintenance with a quote-only/close-only feed, reopen with stale quotes, and an outage across broker midnight. Test BTC/ETH minimum and residual order sizes, correlated exposure and stressed costs separately. These do not change any production gate.
- Verify [Off / Paper and On / Auto](OfflineEntryControlChecks.md): a manual request cannot overrule a daily latch; preserve locks across an unverified weekend midnight; require reconciliation and fresh arming after recovery. Check requested versus acknowledged state, outstanding pending entries, and continued protection. Paper P/L and risk state stay separate from the trading account; data gaps cannot generate fills. The passing Python fixture is not native recovery or a dashboard gate.
- Check positions without SL (manual and unexpected broker outcomes), size-step partial close, minimum residual size, buy/sell trailing monotonicity and freeze constraints. Check closing/unwinding either hedge leg under HMR, lost acknowledgements, outstanding orders when pausing/switching and side effects when the broker is unreachable. A disconnected tester cannot claim a close or amendment it has not confirmed.
- The [offline partial-close check](OfflinePartialCloseChecks.md) covers confirmed lots, after-cost realized P/L and retained exposure on one fictional position across a restart. A receipt, unmatched position or duplicate deal changes none of those values. The fixture refuses a planned below-minimum remainder and retains one if definitively observed. This does not verify actual fill policy, protection, or native recovery, and does not pass a stage gate.
- Verify no new real-account entry on install or restart, no trades on unapproved account modes, safe behavior when settings are malformed, no cap override via intensity, and independent management if the API, UI, Telegram, calendar, disk or network is impaired. Test backup/restore of daily state and detection of missing audit data. The refusal logic for every one of these now has offline fixture evidence in the [safety-gate week](OfflineSafetyGatesChecks.md) (backup/restore digests, missing audit data, intensity versus caps) and the [account-protection week](OfflineAccountProtectionChecks.md) (install and restart suppression, unapproved account modes, malformed settings, impaired dependencies). What remains is verification against the real account and the native runtime, which no synthetic fixture can supply.

## Exness demo benchmark protocol

1. **Observation first.** Establish server/account type, MT5 build, currency, leverage, actual symbol capabilities, and clock/calendar provenance. Record access that is not available. With authorised collection, measure age and coverage of quotes, Bid/Ask spread in points and account-currency terms, and gaps per instrument across comparable sessions. Windows terminal, no orders, then offline spread/cost replay.
2. **Comparable forward runs.** Only on demo and after broker and safety approval, run the same locked EA/config, account currency, comparable leverage, virtual equity/risk budgets and observation windows across available accounts. Version the setup, record execution modes (including Pro mode if selectable), and match observations or stratify by symbol, session, volatility, news and side. Each instance still allows only one selected entry instrument; rotate instruments and retain all-account exposure checks. Allow “no legal size” as a valid result at $10-equivalent equity. Separately run explicit safety fixtures on demo when appropriate, including opposite tickets, broker-confirmed stop, partial close, cancel/replace and restart. Keep fixture metrics apart from strategy results.
3. **Measure orders as well as profits.** For each request record its intended pricing benchmark, client request time, response/retcode, fills and their times/prices/volumes, deposit-currency fees, margin before/after and stop confirmation. Report rates with denominators for fill, rejection, partial fill and requote, plus median and tail latencies/spreads/slippage. Use a monotonic client clock for request timing; do not claim pure server processing time. Tie slippage to side-correct entry, exit and partial-close reference prices. Derive realized P/L from broker deals and fee ledger to avoid double-counting costs embedded in fill prices or booked at open.
4. **Compare evidence, not advertised spreads.** Use net expectancy (average net result per strategy trade), drawdown, sample counts and uncertainty by instrument, strategy, regime and session. Treat related trades as clustered so sample counts don't imply independent evidence. Predefine evaluable coverage and uncertainty standards before looking at final results. Stress test spread, commissions, fill probability, latency and adverse slippage with replay and clearly separate estimates/shadow from actual demo broker executions.
5. **Report and decide.** Retain a reproducible, sanitized benchmark summary. Determine whether any suitable account qualifies only from consistently usable fills, affordable minimum size and validated net performance. A lack of sufficient data or a failure of any safety test means “not ready,” and demo does not demonstrate that real accounts would fill identically. Do not add real capital to make a test pass.
