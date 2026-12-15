# Ultra-short-term MT5 trading system

**Newest working application: [Integrated native-source Paper workbench](Documentation/Testing/IntegratedPaperChecks.md) · supplied-fiction only**

The new application joins a portable native-source data/decision/risk/position kernel, a bounded API,
a responsive React dashboard and hashed experiment save/replay. Its Chromium integration flows pass.
Open the running **Tickframe Paper workbench** preview in Arena. There is **no broker connection or
order capability**. The complete trading system remains unfinished; the linked report separates
working features from remaining native lifecycle, strategy, execution, security and validation work.
No new owner-side terminal action is requested.

**Latest native source continuation:** Complete offline Stage 3 native stack (**47 native `.mqh` headers**, preserving all 41 prior headers byte-identically): [market-regime intelligence & uncalibrated multi-strategy baseline](Documentation/Testing/Stage3StrategyRegimeChecks.md) (`UstsRegimeEngine.mqh`, `UstsStrategyEngine.mqh`: **47 assertions, 20 mutations**), [adaptive EA + manual + hedged position manager](Documentation/Testing/Stage3PositionManagerChecks.md) (`UstsPositionManager.mqh`: **26 assertions, 18 mutations**), [dynamic risk sizer, correlation/directional caps & cumulative drawdown tracker with `overall_shutdown=false`](Documentation/Testing/Stage3DynamicSizerChecks.md) (`UstsDynamicSizer.mqh`: **23 assertions, 18 mutations**), and [dashboard telemetry bridge, safe operator controls & unified `UstsTradingEngine`](Documentation/Testing/Stage3TradingEngineChecks.md) (`UstsDashboardBridge.mqh`, `UstsTradingEngine.mqh`: **31 assertions, 21 mutations**). Fresh broad run passes **986 units / 23 suites + 5 guards + all 37 EA scripts** before stopping at missing Backend `fastapi`. Protected EA unchanged (`INIT_FAILED`); permanently `entry_blocked=true`, `live_send_blocked=true`, `overall_shutdown=false`.

**Prior native source continuation:** [end-to-end native advisory cycle](Documentation/Testing/Stage2AdvisoryCycleChecks.md)
(`UstsAdvisoryCycle.mqh`) wires management-first whole-account safety, durable daily/owner state,
ten-feed ingress, micro and M1/M3/M5/optional-H1 context, twice-read execution reliability and
pending-order reassessment, per-strategy loss protection, and exact integer pre-trade risk gating
into one reentrancy-guarded orchestrator (**23 assertions, 18 mutations**; all **33 EA scripts**
freshly pass before the broad run stops at missing Backend `fastapi`). Protected EA unchanged; real
Windows/MT5, broker, provider, policy, and strategy-calibration gates remain open.

**Prior native source continuation:** [M1/M3/M5/H1 completed-bar context](Documentation/Testing/Stage2MultiFrameContextChecks.md)
(**53 assertions, 20 mutations**) and [execution reliability, no-send pending-order reassessment, and
per-strategy consecutive-loss protection](Documentation/Testing/Stage2ExecutionHealthChecks.md)
(**59 assertions, 26 mutations**) extend the guarded native stack with zero changes to earlier
headers or the protected EA. All **32 EA scripts** freshly pass before the broad run stops at
missing Backend dependencies. No calibrated strategy, order sender, actual runtime/protection, or
full-product completion.

**Prior native source continuation:** [integrated pre-trade entry risk & sizing gate](Documentation/Testing/Stage2EntryRiskGateChecks.md)
connects management-first whole-account safety, durable owner/daily snapshots, ten-feed ingress, and
completed-bucket features to exact integer 10%/40%/70%/5-slot ceilings, non-rescaled volume grids,
and twice-read session/calendar/reliability/spread/cost vetoes while keeping `entry_blocked` and
`live_send_blocked` permanently true. **84 assertions and 25 mutations pass**; all 30 EA scripts
pass before the broad run stops at missing Backend dependencies. No calibrated strategy, order sender,
actual runtime/protection, or full-product completion.

**Prior native source continuation:** [integrated completed-bucket measurements](Documentation/Testing/Stage2MarketFeaturesChecks.md)
consume accepted feed completions into explainable momentum/path/range/structure measurements,
with explicit warm-up, overflow and historical-versus-fresh handling. **123 assertions and 20
mutations pass**; all 29 EA scripts pass before the broad run stops at missing Backend dependencies.
No calibrated strategy, entry authority, actual runtime/protection or full-product completion.

**Prior native source continuation:** [ten-feed management-first coordinator](Documentation/Testing/Stage2FeedCycleChecks.md)
connects the existing management cycle to ten independent quote ingresses, one round-robin slot
per invocation with fault isolation. **275 assertions and 15 mutations pass**; all 28 EA scripts
pass in a fresh broad run that stops at missing Backend dependencies. No EA/runtime installation,
authenticated feed, durable cursor recovery, strategy consumption or entry authority.

**Prior native source continuation:** [bounded native quote ingress](Documentation/Testing/Stage2QuoteIngressChecks.md)
feeds the existing tick pipeline with twice-read, exact-context cursor batches; replay/gaps and
partial publication are guarded and all intermediate bucket completions are retained.
**136 assertions and 17 mutations pass**; all 27 EA scripts pass in a fresh broad run that stops
at missing Backend dependencies. No terminal reader, qualified feed, durable cursor or EA wiring.

**Prior native source continuation:** [bounded management-first cycle](Documentation/Testing/Stage2ManagementCycleChecks.md)
delivers whole-account safety review before persistence, then attempts one daily update and at most
one audit drain. **92 assertions, 15 mutations and 30 host scenarios pass**; all 26 EA scripts pass
in a fresh broad run that stops at missing Backend dependencies. Source-level coordination only:
no installed timer/EA, provider trust, actual protection, entry permission or stage sign-off.

**Prior native source continuation:** [durable daily-policy owner integration](Documentation/Testing/Stage2DailyOwnerChecks.md)
connects peak/latch updates and conservative holds to the existing snapshot/root commit path.
**71 assertions, 16 mutations and 18 process scenarios pass**; all 25 EA scripts pass in a fresh
broad run, which then stops at missing Backend dependencies. Production providers, Windows/MT5
qualification, broker-day rollover and mandatory runtime/emergency execution remain unfinished.

**Prior native source continuation:** [native daily safety policy core](Documentation/Testing/Stage2DailySafetyChecks.md)
adds overflow-safe peak drawdown/target latches and conservative continuity/cash/day holds.
**452 assertions and 21 mutations pass.** All 24 EA scripts pass in a fresh broad run, which then
fails at missing Backend dependencies. This pure core is not installed daily enforcement; durable
owner integration, trusted providers, rollover and emergency execution remain open.

**Prior native source continuation:** [joined whole-account safety review](Documentation/Testing/Stage2AccountSafetyChecks.md)
composes protection, remaining-stop risk, margin and pending reservations from one rechecked view.
**405 assertions, 32 mutations and eight fresh-process checks pass.** No risk release on a cancel
request or unknown outcome; no entry permission or broker mutation. Prior native checks and 25 JS
tests pass, but fresh Backend/build/browser remain dependency-blocked. Paper source/data and EA preserved.

**Prior native source continuation:** [independent advisory protection review](Documentation/Testing/Stage2ProtectionReviewChecks.md)
adds an all-instrument/manual-position review path that remains available when recovery/storage is
faulted. **340 assertions, 25 mutations and seven fresh-process checks pass.** Stop suggestions never
send or confirm broker protection. Paper source/data preserved; native/offline and 25 JS tests pass,
but fresh Backend/build/browser remain dependency-blocked. **Not an installed EA or stage sign-off.**

**Prior native source continuation:** [exact-root derived backup export](Documentation/Testing/Stage2BackupExportChecks.md)
adds immutable manifest-last copying and a non-ready retained-root diagnostic, not restore/repair
or independent-media custody. **868 assertions, 18 mutations and ten process scenarios passed.**
The native/offline and 25 JS checks pass; fresh Backend/build/browser checks are dependency-blocked,
so this is **not a full regression pass**. Default providers refuse; no EA or Paper source/data change.

**Prior native source continuation:** [root-owned archive segments](Documentation/Testing/Stage2ArchiveSegmentsChecks.md)
adds immutable 16-event groups/catalogues, mandatory exact-prefix verification and backup checks to
the same recovery owner. **Bounded to the existing 64 events: no rollover, deletion or authenticated
production custody.** Default providers refuse; EA and working Paper source/data remain untouched.

**Previous native source continuation:** [proof-bound no-send lifecycle](Documentation/Testing/Stage2ProofLifecycleChecks.md)
adds same-day checkpoint advancement and ephemeral local Paper proposals to the same recovery owner.
Proofs are never restored/persisted as authority; default providers refuse. **Not a runnable EA,
authenticated broker evidence, full protection loop or project completion.** Paper source/data preserved.

**Current native continuation:** [mandatory recovery-root/history owner](Documentation/Testing/Stage2RecoveryOwnerChecks.md)
joins bounded Off-only recovery transactions with reserve-before-write, full genesis-prefix checks
and commit-before-ack. **Source-only partial Stage 2**: default authority refuses; real authenticated
platform custody, full proof/protection lifecycle and archive segmentation remain unfinished.
Paper source/data preserved. No EA attachment, broker access or new owner-side action.

**Current continuity update:** the active [Paper workspace](Documentation/Testing/PaperWorkspaceContinuityChecks.md)
is now journalled before acknowledgement, survives browser/service restarts, rejects stale/duplicate
commands, and recovers Off without losing supplied exposure or unresolved reservations. Ten Chromium
flows and the full regression pass. This is synthetic continuity, not operational MT5 account recovery.

**Newest continuity correction:** [fail-closed Paper storage](Documentation/Testing/PaperStorageContinuityChecks.md)
prevents missing/replaced stores from silently creating new data, adds running registry/inventory
checks and dashboard storage status, and preserves pending requests without automatic replay.
No schema migration, trusted cold anti-rollback, Windows recovery or production-completion claim.

**Newest access integration:** [local Paper operator login](Documentation/Testing/PaperOperatorAccessChecks.md)
adds an opt-in password/authenticator/session/CSRF boundary to the working app. **The hosted preview
remains explicitly public fiction**, not a provisioned secured deployment or authenticated MT5 bridge.
No real credentials are needed in chat or for current automated tests.

**Newest daily-risk integration:** [supplied-clock boundary replay](Documentation/Testing/NativePaperDayChecks.md)
adds proved-vs-unknown daily baselines, preserved locks through restart/outage, separate unapplied capital
reports and a Daily risk view. It is opt-in fiction, **not broker day authority or approved cash rebasing**.

**Newest integrated Paper increment:** [pending/partial execution lifecycle](Documentation/Testing/NativePaperExecutionChecks.md)
connects requested/observed/fill/cancel/amend/unknown/retry state to native-source risk, durable replay and
an inspectable Execution dashboard. **Simulation only; full MT5 product unfinished; no broker sending.**

**Newest decision implementation:** [native multi-engine research](Documentation/Testing/NativeDecisionPipelineChecks.md)
now connects completed M5 structure, M3 setup, M1 refinement, optional H1 context and current/internal
1/5/10-second quote analysis to three research strategies, the existing risk/protection path and
attributed outcomes. New datasets default to this profile; the old baseline remains explicit. The
24-hour warmup history is labelled **generated fiction**, probabilities remain unavailable and no
strategy or trading stage is qualified by the synthetic tests. Source-incompatible older datasets
stay preserved/frozen; an explicit separate-dataset action never silently repairs or resets them.

**Preserved earlier release: Tickframe Offline Replay v0.8 · synthetic data only**

**Earlier standalone build:** [Tickframe Residual Scope Week](Documentation/Testing/OfflineResidualScopeChecks.md) proves the twelve degraded conditions every other offline slice assumes, on one fictional trading week of **105 supplied facts**: a clock skew derived as `server − local` and inclusive at its own two-second edge, where an unsound skew disarms the week; a master switch in which `off` outranks a later `paper` and there is no live mode; an authorisation that is scoped, withdrawable and never inferred; an authorised restart that advances the arming context by exactly one, leaves the switch unproved and spends the reconciliation and reachability proofs; a reconciliation that must agree with the book rather than overwrite it and is the only path back to armed; an outstanding pending that blocks a second intent on its own symbol; a lost pending outcome and a lost acknowledgement that each stay unsettled rather than assumed filled; an unreachable broker that turns entries off while management stays on; a position with no proved stop that vetoes every new entry; a stop that may only tighten; a residual below its inclusive minimum or off its step that is refused rather than rounded or snapped; a confirmed high-water that never regresses and a trailing allowance that freezes the rule instead of suggesting further; and one hedge leg unwound alone, with a non-zero credit refused as netting. **123 tests**, **101/101 mutations caught** and **4 025 Chromium proofs** over a deterministic **428 431-byte** export. Every figure is supplied fiction: no real clock, acknowledgement, minimum lot, stop or hedging restriction is verified and no stage is signed off.

**Previous build:** [Tickframe Floating Target Day](Documentation/Testing/OfflineFloatingTargetChecks.md) proves the running figures the sizing and specification slices both read, on one fictional **$100.00** account day: a day start proved rather than derived and never restated; a daily target accepted only as an equivalence (`target * 100 == day_start * 160`) and compared as a cross-product, so $159.99 and $160.01 are mismatches rather than rounding; a candidate cost judged at a supplied stress multiplier inside 5 % of marked equity, inclusive at its own cent and re-read after every paid cost; floating profit derived from the supplied entry, side, volume and mark, floored to whole cents and refused rather than rounded; a mark outside its 3 s window or dated in the future recording nothing; and a target latch that turns new entries off while management stays on, never unlatches on a dip and is cleared only by a day roll that charges each open position its supplied swap. [Tickframe Symbol Specification Week](Documentation/Testing/OfflineSymbolSpecificationChecks.md) proves what has to be observed before an eligibility question may be asked: ten canonical exact names compared exactly, seven specification fields per instrument observed rather than advertised with absent, unavailable and never-read kept apart, a server offset measured from a paired timestamp whose advertised figure can dispute but never win, Calendar agreement that a disagreement clears, quote and trade sessions per symbol and weekday with no global switch, maintenance windows and observed closures as their own states, a broker-server midnight that no swap rollover or reopening substitutes for, and the retail hedging mode plus opposite-position permission the scope gate demands. [Tickframe Micro-Account Sizing Week](Documentation/Testing/OfflineMicroAccountSizingChecks.md) models the sizing arithmetic *inside* the EA on one synthetic **$10.00** account: four percentage caps read as cross-products rather than rounded budgets, walked below, at and one cent above each edge and re-walked at $20.00 and $15.00 after a deposit and an equity mark; volumes that round down to their grid step and are then judged at that floor, so an unsafe minimum lot is never rounded up and an oversized one never clamped; candidate costs supplied rather than derived from any price, stop or leverage; non-USD deposits refused and counted rather than converted; carried account-level risk counted against the aggregate and margin caps but never closable; and an open position that a mark pushes over its cap reported rather than closed, re-sized or margin-called. A refused candidate changes nothing, and [Tickframe Command Channel Week](Documentation/Testing/OfflineCommandChannelChecks.md) models the signed control path *into* the EA as its own offline reducer: one fixed validation order over schema, account and environment scope, arming context, HMAC signature, expiry, sequence and hard limits, with every refusal naming exactly one reason. Re-enabling trading needs fresh authorisation, a current heartbeat and an open mailbox at once; stopping never does. A refused command advances nothing, a symbol switch is pending until reconciled and arms nothing either way, a restart creates a new arming context, alert sinks are never a precondition, and requested state stays separate from acknowledged state. The [Account Protection Week](Documentation/Testing/OfflineAccountProtectionChecks.md) keeps the gate reducer and asks what happens when conditions are not clean: capital movements re-base the day instead of booking profit, a day start must be proved rather than derived, a restart across midnight leaves the day unproved with no early latch reset, an install never trades on its own, and an unapproved account mode or impaired dependency disarms — while an exit review still fits. [Tickframe Safety Gate Week](Documentation/Testing/OfflineSafetyGatesChecks.md) puts the session, clock, permission, config, audit and latch gates into one running offline reducer and walks six fictional server days, answering only whether a hypothetical intent may be evaluated. A feed can narrow the supplied session table but never widen it, an exit is judged on a shorter list than an entry, an unsound clock disarms the week, latches hold until a proved day roll, restores are digest-bound and caps cannot move. It is the checklist's offline-only exception for the session/clock items and verifies no broker session, clock or account capability. [Tickframe Two-Position Trailing](Documentation/Testing/OfflineMultiTrailChecks.md) widens the adaptive trail from one verified residual to two under one shared account/equity proof: request IDs are account-wide and never reused or shared, one whole-account read must name both confirmed stops, each leg keeps its own proof and fallbacks, and a locked gain on one leg is never credited against the other's risk. It builds on [Adaptive Trailing](Documentation/Testing/OfflineTrailingStopChecks.md), [Stop & Close Race](Documentation/Testing/OfflineStopCloseRaceChecks.md), [Stop Recovery](Documentation/Testing/OfflineStopRecoveryChecks.md) and [Position Continuity](Documentation/Testing/OfflinePositionContinuityChecks.md). No install, terminal or account is needed. Earlier walkthroughs and the v0.8 release stay separate and unchanged.

Tickframe Offline Replay runs a seeded six-minute market simulation, shows the quoted tape, equity, decisions and coverage, and can save the exact results on your PC. All quotes, risk calculations and fills are synthetic. The existing v0.7 Local Workspace and its read-only **Sample History** database stay separate. Neither app connects to MT5, places orders or clears any native trading gate.

## Offline Replay v0.8 reference

The integrated Paper workbench needs no operator action. These are separate v0.8 reference instructions.

1. Use the [Offline Replay Windows guide](Documentation/Installation/OfflineReplayWindows.md) to set up and start v0.8. No feed, MT5 or GitHub account is required to run it. After the one-time setup, use `Start-Tickframe-Replay.cmd` and open `http://127.0.0.1:5184/` on the same PC.
2. Try **Mixed session**, **Wide spread**, **Feed gap** or **Price shocks**, then inspect the timeline and run log. In local mode, use **Save run** and **Saved runs**. The Arena version generates examples but has no archive routes. See the [model and QA notes](Documentation/Testing/OfflineReplayChecks.md) for expected results, API behavior and gaps in coverage.
3. The [private source backup](Documentation/Installation/HostingAndGitHub.md#before-the-next-source-update) is paused until the owner asks to resume. Replay SQLite backups remain separate from Git source; neither a source bundle nor a push copies them.
4. Existing [Local Workspace](Documentation/Installation/LocalWorkspaceWindows.md), [Sample History](Documentation/Testing/SampleHistoryChecks.md), [dashboard](Frontend/README.md), [Access Lab](Documentation/UserGuide/AccessLab.md) and [offline lot-size checks](Documentation/Testing/OfflineSymbolSizingChecks.md) remain available as separate milestones.
5. The [Stage 1 checklist](Documentation/Testing/DevelopmentChecklist.md), [feasibility report](Documentation/FeasibilityReport.md) and [Windows demo setup guide](Documentation/Installation/WindowsSetup.md) describe what still needs broker evidence. The offline release does not test accounts, MT5 execution, calendars, quote times or an order path.

## Project reference

- [Master specification](Documentation/MasterSpecification.md) — the supplied requirements, kept separately from engineering proposals.
- [Architecture](Documentation/Architecture/SystemDesign.md) — ownership, market/decision path, risk, communication, storage and security.
- [Living project record](Documentation/Decisions/ProjectRecord.md) — current status, versions, decisions, open issues, files and review instructions.
- [Offline two-intent restart check](Documentation/Testing/OfflineRecoveryChecks.md) — local fixture evidence and a read-only Recovery Notebook; not part of replay v0.8 or an MT5 runtime.
- [Offline paper replay](Documentation/Testing/OfflineShadowReplayChecks.md) — after-cost paper estimates on generated quotes, with an independent entry-control trace. No account, server or order path.
- [Delayed exit stress](Documentation/Testing/OfflineExitDelayChecks.md) — six controlled paper cases for stops, uncertain fills and missing quotes; no deployment changes.
- [Partial-close restart check](Documentation/Testing/OfflinePartialCloseChecks.md) — a synthetic close ledger keeps realized P/L and the open remainder together across restart; no broker or native execution.
- [Blank ten-symbol inventory](Documentation/Testing/DemoSymbolInventory.csv) — worksheet; it contains no market observations.
- [BTCUSD, ETHUSD and weekend test plan](Documentation/Testing/CryptoWeekendFeasibility.md) — planned EA expansion; not part of release v0.8 or the already compiled mapping v0.1.

## Repository layout

| Path | Purpose |
|---|---|
| `EA/Experts/`, `EA/Include/USTS/`, `EA/Tests/` | Native MQL5 entry point, module namespaces, test fixtures. Aligned with the MT5 data folder, not another EA runtime. |
| `Backend/app/`, `Backend/tests/` | Replay engine, local archive and API, alongside the independent read-only previews, sample storage and test authentication. |
| `Frontend/` | React + Vite; `OfflineReplay/`, `LocalWorkspace/`, `SampleHistory/` and `AuthLab/` each have separate builds. |
| `Documentation/` | Requirements, research, installation, user guide, stage checks and decisions. |
| `Configuration/` | Safe examples and schemas only; no secrets or runtime config in Stage 1. |
| `Backups/`, `Research/` | Instructions and clean study plans; keep private data and archives out of Git. |

Empty module directories have `.gitkeep` markers so Git preserves the structure. The **UltraShortTermTradingSystem-OfflineReplay-0.8.zip** handoff includes a clean source tree and a portable Git bundle with `main` and the milestone tags. Runtime SQLite, dependencies, generated builds and private files are not packaged.
