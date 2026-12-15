# Tickframe — completion handoff

## Complete offline native Stage 3 stack (47 headers) — ready for operator testing; external/gated blockers remain

All safely implementable offline native modules per `MasterSpecification.md` are now built,
composed into `UstsTradingEngine.mqh`, and mutation-verified while preserving all **41 earlier
native headers** and protected `EA/Experts/TickframeFoundation.mq5` (`INIT_FAILED`)
byte-identically:
- [Market-regime intelligence & uncalibrated multi-strategy baseline](Stage3StrategyRegimeChecks.md) (`UstsRegimeEngine.mqh`, `UstsStrategyEngine.mqh`): **47 assertions, 20 mutations, 5 stateless repeats**.
- [Adaptive EA + manual + hedged position manager](Stage3PositionManagerChecks.md) (`UstsPositionManager.mqh`): **26 assertions, 18 mutations, 5 stateless repeats**.
- [Dynamic risk sizer, correlation/directional caps & cumulative drawdown tracker](Stage3DynamicSizerChecks.md) (`UstsDynamicSizer.mqh`): **23 assertions, 18 mutations, 5 stateless repeats** (`overall_shutdown = false` permanently enforced).
- [Dashboard telemetry bridge, safe operator controls & unified `UstsTradingEngine`](Stage3TradingEngineChecks.md) (`UstsDashboardBridge.mqh`, `UstsTradingEngine.mqh`): **31 assertions, 21 mutations, 5 stateless repeats**.

Fresh broad `EA/Tests/run_offline_checks.py` run: **986 units / 23 suites + 5 foundation guards +
all 37 EA scripts pass**, then **exit 1** at Backend missing `fastapi`. Permanently enforces
`entry_blocked = true`, `live_send_blocked = true`, `live_execution_enabled = false`,
`overall_shutdown = false`, and `uncalibrated_baseline = true`. Next operator step on Windows
(`DESKTOP-KM1S8N8`): complete T1–T2 before T7 MetaEditor compile-only verification per
`Documentation/Installation/OperatorEvidenceTasks.md`. No push, install, terminal, or order action.


## Prior end-to-end native advisory cycle — source integration complete; external/gated blockers remain

The [advisory cycle report](Stage2AdvisoryCycleChecks.md) (`UstsAdvisoryCycle.mqh`) composes the
entire guarded native source stack behind one atomic one-shot, reentrancy-guarded, management-first
orchestrator while preserving all **40 earlier native headers byte-identically**:
management-first whole-account safety/daily/audit -> ten-feed ingress -> 1s/5s/10s micro features
-> M1/M3/M5/optional-H1 multi-frame context -> twice-read execution reliability & live-injected
pending-order reassessment -> per-(strategy, instrument, regime) loss protection -> exact integer
10%/40%/70%/5-slot pre-trade risk & volume-grid gate on the single selected instrument.
Permanently enforces `entry_blocked = true` and `live_send_blocked = true`; `advisory_ready`
requires every layer clean simultaneously (with H1 strictly optional).

**23 assertions, 18 compiled/executed mutations, and five stateless process repeats pass**. Fresh
broad run: **986 units / 23 suites, five guards, and all 33 EA scripts pass**, then **exit 1** at
Backend missing `fastapi`. No package install, network request, or fresh Backend/build/browser pass.

All safely implementable offline native source wiring is now in place and verified. Remaining work
consists of real external/gated blockers: Windows/MetaEditor compilation & runtime scheduling,
Stage 1 broker/Exness terms & hedging/FIFO evidence, authenticated providers & durable media,
approved rollover/cash/emergency policies, calibrated out-of-sample strategy validation, and
Backend/Frontend environment dependencies. Full system/Stage 2 unfinished; no protected-EA,
terminal/EX5/order, risk/gate, operator task, deployment, or remote push change.


## Prior multi-timeframe context, execution quality, pending reassessment & strategy health — source only

Added two verified native source increments preserving all 37 earlier headers byte-identically:
- [Multi-timeframe completed-bar context](Stage2MultiFrameContextChecks.md) (`UstsMultiFrameContext.mqh`): aggregates accepted 10s completions into verified aligned M1/M3/M5 and optional H1 completed bars with cold/gap partial-bar exclusion, chunking invariance, checked integer metrics, and sticky atomic faults (**53 assertions, 20 compiled/executed mutations, five stateless repeats**).
- [Execution quality, pending reassessment & strategy loss protection](Stage2ExecutionHealthChecks.md) (`UstsExecutionQuality.mqh`, `UstsStrategyHealth.mqh`): per-instrument hard spread/latency/entry-exit-partial slippage/reject/requote/modify ceilings with rolling integer median spread and N-clean recovery streaks while preserving existing position management; no-send pending-order reassessment (`RETAIN`/`CANCEL_ADVISORY`/`INVALID`) with duplicate detection; and isolated per-(strategy, instrument, regime) consecutive-loss, rolling-loss, and rolling-drawdown pausing with per-strategy configurable policies and explicit monotone-approval resume (**59 assertions, 26 compiled/executed mutations, five stateless repeats**).

Fresh broad run: **986 units / 23 suites, five guards, all 32 EA scripts pass**, then **exit 1** at
Backend missing `fastapi`. Permanent `entry_blocked = true` (and `live_send_blocked = true` on
pending reassessment); no order sender, calibrated strategy, authenticated provider, durable runtime
wiring, or native/broker evidence. Full system/Stage 2 unfinished; no protected-EA, terminal/EX5/
order, risk/gate, operator task, deployment, or push change.


## Prior native pre-trade entry risk & sizing gate — advisory no-send only

The [entry risk gate report](Stage2EntryRiskGateChecks.md) connects the unchanged
`UstsMarketFeatureCycle` and durable `UstsRecoveryOwner` snapshot to an exact integer pre-trade
risk, volume-grid, and execution-condition gate (`UstsEntryRiskGate.mqh`, `UstsEntryGateCycle.mqh`).
Management runs unconditionally first on all ten monitored slots; the entry gate evaluates only the
single selected instrument against a default-refusing twice-read context source. Enforces floored
10%/40%/70% ceilings, the 5-slot cap (including `cancel_requested` pending orders), non-rescaled
volume-grid flooring, session/calendar/reliability/spread/stop/cost vetoes, and durable `target_latched`
(even while non-flat), `drawdown_latched`, and unresolved-intent checks. Permanently sets
`entry_blocked = true` and `live_send_blocked = true`; no order sender or strategy calibration.

**84 assertions, 25 compiled/executed mutations, and five stateless process repeats pass**. Fresh
broad run: **986 units / 23 suites, five guards, all 30 EA scripts pass**, then **exit 1** at Backend
missing `fastapi`. All 35 earlier native headers, old tests/fixtures, protected EA, and Paper data
preserved; only runner registration is extended. No fresh full-run/Backend/build/browser qualification,
installation, or network request.

This closes source-level pre-trade risk/sizing gate wiring, not calibrated strategy selection,
trusted provider authentication, actual runtime/emergency execution, or native/broker validation.
Full system/Stage 2 unfinished; no protected-EA, terminal/EX5/order, risk/gate, operator task,
deployment, or push change.


## Prior integrated completed-bucket measurements — no strategy or entry authority

The [market-feature report](Stage2MarketFeaturesChecks.md) connects accepted ten-feed ingress
outputs to bounded per-frame completed-bucket histories. It consumes every intermediate pulse,
discards cold/after-gap partial buckets, checks arithmetic, and measures net move/path, ranges,
prior-close true range, prior-window structure and quote counts. Replay/idle/failure are never
fresh observations; inspection is explicitly historical. No arbitrary signal score, probability,
profit estimate, entry selection or broker action is produced.

**123 assertions, 20 compiled/executed mutations and five stateless process repeats pass**. Fresh
broad run: **986 units / 23 suites, five guards, all 29 EA scripts pass**, then **exit 1** at Backend
missing `fastapi`. All earlier headers/tests and host scenarios preserved; only runner registration
is extended. No fresh full-run/Backend/build/browser qualification, installation or network request.

This closes source-level feature consumption, not strategy calibration/selection, trusted source
qualification, durable stream/feature recovery, actual runtime/emergency execution or native/broker
validation. Existing Paper research decisions stay unchanged. Full system/Stage 2 unfinished;
no protected-EA, terminal/EX5/order, risk/gate, operator task, deployment or push change.


## Prior ten-instrument feed/management coordinator — source integration only

The [feed-cycle report](Stage2FeedCycleChecks.md) connects existing independent management and
quote-ingress components. Every invocation performs management first, then at most one exact-
context round-robin feed attempt. Ten distinct stream bindings/cursor floors configure once;
failed feeds remain faulted without starving other slots. Idle/replay cannot become new ticks.
Read-only diagnostics and reentrancy refusal add no reset, entry arming or terminal interface.

**275 assertions, 15 compiled/executed mutations and five stateless process repeats pass**. Fresh
broad run: **986 units / 23 suites, five guards and all 28 EA scripts pass**, then **exit 1** at
Backend missing `fastapi`. Earlier quote/management/daily/recovery tests and host windows pass
unchanged. No fresh complete-run/Backend/build/browser qualification or package/network operation.

This closes source component wiring, not EA/runtime scheduling, authenticated providers, durable
stream-cursor recovery, strategy consumption, actual protection or platform/broker validation.
Ingestion context is supplied stream identity, not a verified lifecycle lease. Diagnostic quotes
never upgrade a failed management/persistence result to permission. Full system/Stage 2 unfinished;
no protected-EA, terminal/EX5/order, gate/risk, operator task, deployment or push change.


## Prior bounded quote ingress into native tick pipeline — supplied data only

The [quote-ingress report](Stage2QuoteIngressChecks.md) records a one-symbol, exact-context adapter
for the existing native tick pipeline. Twice-read batches of at most 64 contiguous supplied cursor
IDs publish atomically; exact replay/empty batches emit no ticks, changed replay/gaps/stale/future/
invalid data latch refusal without overwriting retained pipeline/cursor bytes. Per-row outputs
preserve intermediate bucket-completion pulses. Same-ms distinct IDs are supported, not inferred
from timestamps. Every result blocks entries; no clock/terminal/quote/provider authentication.

**136 assertions, 17 compiled/executed mutants and five stateless fresh-process repeats pass**.
Fresh broad run: **986 units / 23 suites, five guards and all 27 EA scripts pass**, then **exit 1** at
Backend missing `fastapi`. No installation/network or fresh complete-run/Backend/build/browser pass.
All old source/tests/Paper data preserved except explicit runner registration.

The ingress is not called by the protected EA/management cycle. Qualified providers, durable
cursor recovery/catch-up scheduling, native strategy/runtime integration and real validation
remain outstanding. This is not a finished intelligence engine, trusted feed or entry permission.
Full system/Stage 2 unfinished; no terminal/EX5/order, gate/risk change, deployment or push.


## Prior bounded management-first cycle — source-level integration only

The [management cycle](Stage2ManagementCycleChecks.md) invokes whole-account safety review and
its report-only sink **before** any authority read/daily commit/audit work. Independent review
remains available for unopened, closed, faulted or storage-impaired owners. A readable owner must
match supplied context before persistence. Each invocation attempts one daily update and at most
one audit drain; sink refusal or safety emergency does not suppress daily bookkeeping. Nested
calls refuse without work. No entry arming, broker operation, reset or hidden retry/drain loop.

**92 assertions, 15 compiled/executed mutations and 30 host scenarios pass**. Fresh broad run:
**986 units / 23 suites, five guards, all 26 EA scripts pass**, then **exit 1** at Backend missing
`fastapi`. No package/network operation or fresh full-run/Backend/build/browser qualification.
All earlier native headers/tests/Paper data preserved; only runner registration is extended.

This is not installed EA scheduling, a wall-clock watchdog, authenticated provider/sink, actual
notification/protection or a simultaneous safety/daily snapshot. Qualified runtime/providers,
Windows/MT5, rollover/cash/emergency policy and execution remain outstanding. Full system/Stage 2
unfinished; no terminal/EX5/order, gate/risk change, operator task, deployment or push.


## Prior durable native daily-policy owner integration — no broker runtime

The [daily owner report](Stage2DailyOwnerChecks.md) connects the native daily reducer to the
existing authority/reservation/snapshot/seal path. Peak and sticky target/drawdown checkpoint
updates share an atomic snapshot with their event; accepted reports publish only after root
readback. Missing/changed/invalid evidence instead commits a conservative sticky lifecycle hold,
preserving peak/latches/checkpoint floor. Every attempt revokes Paper; no reset or entry authority.
Sources and authority remain default-refusing contracts, not authenticated broker providers.

**71 assertions, 16 compiled/executed mutations and 18 host-process scenarios pass**. Fresh broad
run: **986 units / 23 suites, five guards and all 25 EA scripts pass**, then **exit 1** at Backend
missing `fastapi`. No fresh complete-run/Backend/build/browser claim or dependency installation.
Prior native code/tests/Paper data preserved except explicit owner/loader/runner integration.

This closes the source-level daily owner connection, not production custody, broker clock/cash
providers, verified midnight/approved cash policy, native platform qualification, runtime scheduling
or emergency execution. Full system/Stage 2 unfinished; no terminal/order/EX5, gate change or push.


## Prior native daily safety policy core — historical increment

[Daily safety contract and evidence](Stage2DailySafetyChecks.md): a pure supplied-fact reducer
implements floating-inclusive peak drawdown at 40% (equality included), the 16× start target,
sticky latches and conservative holds for missing continuity/cash coverage, scope changes and
unproved day changes. No bootstrap, reset, cash rebasing, clock provider or entry authority.
**452 assertions, 21 compiled/executed mutations and three repeated fresh-process checks pass**;
these process repeats are not durability tests. Fresh full runner: 986 units / 23 suites,
five guards and all 24 EA scripts pass, then **exit 1** at missing Backend `fastapi`.
No dependency install/network request; no fresh Backend/build/browser qualification.

At that prior checkpoint the reducer was not connected to the recovery owner, durable daily snapshots, a broker-day
provider, scheduler or emergency executor. These are required work, not completed capability.
Full system and Stage 2 unfinished; no terminal/EX5/order operation, risk/gate change or push.


## Current native continuation: joined whole-account safety review — advisory only

The [account safety report](Stage2AccountSafetyChecks.md) joins protection review with remaining
stop-risk, total account plus reserved margin, and outstanding slot reservations from **one twice-
read combined observation**. Manual/EA/other and outside-coverage exposure are retained; cancellation
requests and unknown outcomes never release reservations. Conservative supplied cash/tick/cost
bounds are explicit assumptions, not an implemented FX/broker provider. Observed stops, not tighter
suggestions, determine risk. Checked arithmetic and completeness flags prevent unknown/overflow
from appearing as complete zero exposure. Approved **10/40/70%** ceilings and **five slots** unchanged;
ceilings are not targets. Reports **always block entry authority**, even when complete and below limits.

The same recovery owner exposes `ReviewAccountSafetyOnly` independently of root/storage/ready/fault
state, revoking local Paper intent without changing persisted state or feeding the entry-proof
provider. A shared pure protection builder preserves the old review semantics and all its tests.
Fresh evidence: **405 assertions, 32 compiled/executed mutations, eight fresh-process checks**;
prior owner **207/17**, proof **173/17**, archive **2,138/18**, backup **868/18**, protection **340/25**
and their process scenarios pass. **986 offline units / 23 suites, five guards, all 23 EA scripts and
25 JS tests pass.** Full runner **exit 1**, Backend missing `fastapi`; direct Backend **exit 2 / 13
collection errors**, missing `fastapi`/`pyotp`; build/browser **127**, missing Vite/Playwright. No fresh
full-run/Backend-pass claim or dependency install. Earlier results below are historical.

Paper source/data, protected EA and old tests preserved. This is **not installed account enforcement,
authenticated account evidence, actual stop execution, dynamic sizing/correlation or a complete risk
engine**. Day/cash, real providers/conversions, pending reconciliation, independent scheduling,
emergency procedure and native/stage evidence remain open. Full product/Stage 2 unfinished; no gate/
risk change, terminal/order/EX5, new operator task, deployment, credentials or remote push.

## Prior native continuation: independent advisory protection review — no sends

The [protection review report](Stage2ProtectionReviewChecks.md) records the next management-plane
source increment. `ReviewProtectionOnly` on the existing recovery owner revokes local Paper intent
and reviews supplied whole-account positions **without root/storage/ready prerequisites**. It reviews
manual/EA/other origins across all ten configured instruments, flags missing/breached/unknown stops,
and suggests only broker-distance-constrained monotone tightening or candidate attachment. A missing
stop stays an emergency-assessment requirement even when attachment is suggested. Failed/changed
second observations clear all suggestions and retain global emergency assessment. Entry stays blocked.

Fresh portable evidence: **340 assertions, 25 compiled/executed mutations and seven fresh-process
checks**. Prior owner **207/17**, proof **173/17**, archive **2,138/18** and backup **868/18** tests/windows
pass. Broad native/offline checks and **25 JS tests** pass; the full runner exits **1** at Backend
collection (`fastapi` missing). Direct Backend pytest exits **2 / 13 collection errors** (`fastapi`/
`pyotp`); Vite/Playwright build/browser each **127**. **No full-run/Backend-pass claim**, no install.

No actual position protection, broker mutation, structural strategy, trusted observation provider,
emergency execution policy, monetary account-risk qualification or operational loop is supplied.
Same source-only owner integration is not an installed EA. Paper source/data, protected EA and old
tests preserved; all native/runtime/stage gates and approved risk settings unchanged. Full product/
Stage 2 remain unfinished. No new owner task, terminal/probe/EX5/order, external request or remote push.

## Prior native continuation: exact-root derived backup export — verification only

The [backup export report](Stage2BackupExportChecks.md) records a bounded source-only derivative
copy under the existing recovery-owner lease. Exact current root/full originals are checked before
and after copy; up to **75 immutable payloads plus a manifest published last** are read back. No
root/floor/lifecycle advance, retry, overwrite, deletion or acknowledgement replay. A fresh one-use
retained-root diagnostic can verify after primary-file loss but stays **non-ready**, writes nothing
and cannot restore or repair files. Default providers still refuse; checksums are not authentication.

Fresh evidence: **868 assertions, 18 compiled/executed semantic mutations, ten process scenarios**,
independent zlib manifest comparison. Prior owner **207/17**, proof **173/17** and archive **2,138/18**
checks/windows freshly pass. Broad runner: **986 offline units / 23 suites, five guards, all 21 EA
scripts passed**, then **exit 1** at Backend collection because `fastapi` is missing. Other Backend
mutation attempts also failed collection; direct pytest **exit 2 / 13 collection errors**, missing
`fastapi`/`pyotp`. **No fresh full-run or Backend-pass claim.** Paper JS **25 passed**; build/browser
**127** (missing Vite/Playwright). No install/network. Historical results below belong to prior runs.

Paper source/data, protected EA and prior tests preserved. Same adapter namespace is **not independent
media, authenticated custody, encryption, restore approval or Windows/power-loss qualification**.
The 64-event limit remains. Production providers, runtime/protection/day/cash/bridge, larger-history
retention and native/stage evidence remain open; complete product/Stage 2 unfinished. No gate/risk
change, terminal/orders/EX5/credentials, new operator action or remote push.

## Prior native continuation: rooted immutable archive segments — bounded, no rollover

The [archive-segment report](Stage2ArchiveSegmentsChecks.md) records the prior increment evidence.
The same recovery owner now derives immutable groups of **16 acknowledged events**, up to four
segments, and anchors their complete canonical catalogue and spent generation in the independent
root contract. Reservation/readback → segment → catalogue → unchanged-safe-state snapshot → full
verification → authority commit/readback → result. Startup, ordinary operations and explicit
pending resolution require every segment, every catalogue prefix/genesis and original full history.
Missing/altered/partial/reordered/old-prefix files freeze, even with an empty queue. Backup checks
also require the exact current catalogue and all segments. No deletion/eviction/automatic retry.

**Bounded materialisation, not production archive completion:** all original events remain required;
64-event active capacity still blocks event 65. No larger-history rollover, retention pruning, year
of tick storage, backup copying/encryption/restore or authenticated platform custody. Exact payloads
must be independently retained; Adler links are **not authentication**, providers still default to
refusal and test providers are fixtures only. Root-contract archive fields/genesis are mandatory;
no legacy-empty fallback or actual dataset migration. No EA/runtime or completed Paper source changed.
Management eligibility and local Off cancellation remain independent of archive/storage faults.

Fresh evidence: **2,138 new assertions; 18 compiling/executed mutations; normal + nine interruption/
reply-loss scenarios with independent zlib golden bytes**. Prior **207/17 owner** and **173/17 proof**
assertions/mutations retained and freshly pass. Full regression: **986 offline units / 23 suites,
5 guards, 23 script checkers, 528 Backend tests (2 dependency warnings), 25 JS tests**, exit zero.
Fresh build/browser remain unavailable (`vite`/`playwright`, 127 each); no dependency download or
historical-pass substitution. Original 22 native headers/scaffold and 18 frozen deliverables preserved;
only the two newer owner headers extended plus one new archive header. Actual Paper data untouched.

Full product and Stage 2 remain **unfinished**. Real authenticated providers/genesis/Windows custody,
independent runtime/protection/day/cash/command ownership, larger archives and native staged evidence
remain open. No new owner action, terminal/probe/collector/order/EX5, credential/login, deployment,
risk/policy/stage/demo gate change or remote push. T0–T2/T7, D-007 and G1/G2/G3 unchanged.

## Prior native increment (`8967d25`): proof-bound no-send Paper lifecycle and checkpoint advance

The [proof-lifecycle report](Stage2ProofLifecycleChecks.md) is the latest continuation evidence.
Extended the **same** rooted owner from `809415c`, not a disconnected reducer: strictly monotonic
same-day checkpoint advancement; explicit ephemeral Off/Paper request and single selection;
root-bound twice-read lifecycle evidence; original native reconciliation/mapping/Paper gates; and
proposal plus source-revision event committed together before returning a no-send candidate.
All durable snapshots remain **Off/unverified/unmapped**. Restart, changed/incomplete observations,
root faults, close and attempted mutations revoke local intent; reconnect does not restore it.
Local Off cancellation requires no healthy authority or file IO. Management eligibility is independent.

**Not real evidence or arming:** root/evidence interfaces default to refusal; only supplied-fiction
providers exist. No authenticated provider, trusted clock/TTL, real reconciliation/protection loop,
broker-day/cash rebase, live On/Auto, complete entry-risk qualification or runtime EA connection.
Known unresolved/unprotected exposure blocks no-send entry readiness but does not prevent saving
safe checkpoint high-water/latch facts. Archive segmentation/backup custody/retention remain open.
This extends the prior Off-only source wrapper; it does not turn the full system into a runnable EA.

Fresh evidence: **173 new assertions / 17 compiled-executed semantic mutations; Paper and checkpoint
each normal + 5 death/reply-loss windows**. Prior owner **207 assertions / 17 mutations** and all
previous source/history tests remain. Full regression: **986 offline units / 23 suites, 5 scaffold
guards, 22 script checkers, 528 Backend tests (2 dependency warnings), 25 JS tests**, exit zero.
Fresh frontend build/browser attempts remain unavailable, missing `vite`/`playwright` (127 each);
no network installation or historical-pass substitution. The original 22 native headers, protected
scaffold and 18 frozen deliverables remain exact; only the two new owner/authority headers are
extended. Working Paper source/data were not changed, reset, migrated or restarted.

Full project/Stage 2 remain **unfinished**. No new owner-side action, terminal/collector/probe/order/
EX5 execution, real credentials, deployment, remote push, risk/policy/gate change or stage sign-off.
T0–T2/T7, D-007 and G1/G2/G3 unchanged. Report contains exact commands, failure windows and limits.

## Prior native increment (`809415c`): mandatory rooted recovery/history owner — partial Stage 2

The [native recovery-owner report](Stage2RecoveryOwnerChecks.md) is the latest continuation evidence;
the older Paper sections below remain historical. Work continued from clean `af9efc9` without
restoring a ZIP or changing completed Paper source. Two new source-only headers join independent
root reservations, lifecycle snapshots, queue and mandatory full genesis-to-prefix history checks.
Cold open and ordinary operations verify exact authority-selected data/history before publishing;
reserve/readback precedes local writes; root commit/readback precedes every accepted decision/ack.
Explicit pending resolution only seals a fully published exact pair, never reconstructs missing data,
returns no old acknowledgement and requires a separate new-context cold open. Faults remain sticky.

**Trust is not invented:** the default authority refuses; only test fixture providers are supplied.
A real authenticated independently retained provider, genesis provisioning, Windows custody and
anti-rollback qualification remain open. Source operations remain **Off-only**; this is not the full
connected/reconciled proof/arming/protection owner. Backup checking verifies only the exact current
bounded 64-event prefix; no automatic segment rollover, eviction/reset, restoration or retention
permission exists. Management eligibility stays independent, not an actual broker protection loop.
The old lower-level adapters remain trusted primitives; only the new owner's paths mandate this join.
No EA or production runtime is connected to it and no stage is signed off.

Fresh results: **207 new exact-source assertions / 17 compiling and executed semantic mutations;
drain normal + 8 death/reply-loss windows; restart normal + 5 windows; 986 offline units / 23 suites;
5 scaffold guards; 21 script checkers; 528 Backend tests (2 dependency warnings); 25 Paper JS tests**.
**Fresh frontend build and browser checks could not run:** snapshot lacks `vite`/`playwright`
(exit 127); no dependency installation/network request was made and historical passes are not reused
as new evidence. All **22 pre-existing native headers**, scaffold and **18 frozen deliverable digests**
match baseline. Backend, Frontend, LocalData and actual preview datasets were not edited/restarted.

The full MT5 system remains **unfinished**. Next source work: explicit proof/reconciliation lifecycle
ownership, authenticated archive-segment/custody contracts, followed by real independently retained
platform authority and gated native evidence. No new owner action, risk/policy/permission change,
terminal/collector/probe/order/EX5 execution, credential/account access, deployment or remote push.
T0–T2/T7, D-007 and G1/G2/G3 unchanged. Details, limits, commands, failures and logs are in the report.

## Current continuation: fail-closed storage in the working Paper app

The [Paper storage-continuity report](PaperStorageContinuityChecks.md) is the newest evidence reference.
The actual workspace and archive now pin file/lease identity, refuse runtime database creation,
validate their original schema, retain running committed registry/inventory floors, close every SQL
connection and freeze on disappearance/replacement or uncertain commit. A retained writer witness
prevents a missing database from silently becoming a new one on startup. No database/schema migration
or production trusted anti-rollback claim is made.

The dashboard checks storage and explains refusals without silently falling back to a new/stateless
dataset. Exact pending command bytes survive failure/reload; no command is automatically resent.
Archive failure remains separate from a healthy workspace. The existing operator access gates apply
to the new status endpoint. The hosted preview remains **PUBLIC FICTION PREVIEW**, not a secured
MT5 deployment. No owner action or real credential is required.

Evidence: **62 new storage tests + 1 cold malformed-head test; 10 new compiling/executable Python
mutations; 528 Backend tests; 986 offline units / 23 suites; 5 protected guards; 20 script checkers;
25 Paper JavaScript tests; 20 browser flows; production build passed**. Two dependency warnings
remain. All 22 prior native headers/scaffold and 18 frozen deliverables remain exact. Same-kernel
preview smoke retained six workspaces (one recovered Off/deselected, five older frozen), all 62 prior
journal rows plus one normal recovery, and an unchanged archive. No reset, migration or automatic retry.

**The full MT5 project remains unfinished.** Cold whole-store rollback and deletion of every witness
remain outside this local continuity proof; trusted floors, Windows custody/recovery/backup, native
ownership/protection/day/cash reconciliation, authenticated bridge, qualified strategies, packaging
and staged validation remain open. No risk/policy/stage/demo gate, terminal/probe/EX5/order permission
or GitHub push changed. Earlier sections record previous increments, not the newest totals.

## Current continuation: operator access integrated with the working Paper app

The [Paper operator-access report](PaperOperatorAccessChecks.md) is the newest evidence reference.
An opt-in POSIX local profile now gates the actual workspace/archive/API/UI with Argon2id password,
persistent encrypted authenticator, cookie sessions, CSRF/origin checks, revocation, bounded audit/
rate limits and fresh verification before Paper-enable commands. A 428 refuses before commit; login/
re-verification never automatically resends a retained workspace request. A valid session can still
request Off without fresh two-factor verification. This is not the authenticated native MT5 bridge.

The hosted preview deliberately remains **PUBLIC FICTION PREVIEW**, with no real operator configured,
no account/credentials and no broker controls. The secured profile was tested with disposable local
credentials; it has no public enrollment or insecure fallback from failed security configuration.
Windows key custody/recovery/backup/roles, native signed commands, production hardening and external
TLS/private-network approval remain open. No real owner credential or new owner task is requested.

Evidence: **38 new access tests / 9 executable Python security mutations; 465 full Backend tests;
986 offline units / 23 suites; 5 protected guards; 19 script checkers; 21 Paper JavaScript unit tests;
19 browser flows; production build passed**. Two dependency warnings remain. All 22 prior native
headers/scaffold and 18 frozen deliverables are unchanged. The exact native kernel digest is unchanged:
actual-preview recovery retained all six datasets (one compatible recovered Off/deselected, five older
frozen), with no migration, replacement, deletion or automatic resend.

**The full MT5 project remains unfinished.** Production native ownership/recovery/protection/day/
cash-flow reconciliation, qualified strategies, signed bridge, Windows/operational packaging and
staged validation still need implementation/evidence. No risk setting, policy, stage/demo gate,
terminal/probe/EX5/order permission or GitHub push changed. Earlier sections are historical increments.

## Current continuation: supplied-clock daily-risk integration

The [daily-risk replay report](NativePaperDayChecks.md) is the newest source/evidence reference.
The opt-in immutable `boundary_replay` profile now integrates mid-day unknown baselines, exact
supplied-midnight proof, all-instrument mark freshness, unresolved-operation/fault vetoes, retained
latches/peaks, restart and missed-window handling, segregated capital facts and a Daily risk dashboard
with the working execution/API/workspace path. A genuine supplied boundary requests Off/deselection;
it never restores entry authorisation. This is fiction, not verified broker clock/day authority.

External cash-flow risk treatment remains owner-deferred. Capital reports are retained separately,
not applied as cash, strategy profit or a new baseline; a persistent policy hold blocks entries.
No rebasing formula, emergency flatten policy, risk setting or new approval is invented.

Evidence: **77 native assertions / 11 compiling mutations; 37 new integration tests; 427 full Backend
tests; 986 offline unit tests / 23 suites; 5 protected guards; 18 script checkers; 15 Paper unit tests;
16 browser flows; production frontend build passed**. Two dependency warnings remain. All 21 prior
native headers/scaffold and 18 frozen deliverable hashes remain exact. The final preview was rebuilt
against the same retained databases; all five earlier workspaces remain preserved/frozen, not migrated.

**The full MT5 product remains unfinished.** Production native ownership/recovery/protection, real
broker/session/day/cash-flow reconciliation, approved cash policy, qualified strategies, authenticated
bridge, packaging and staged validation remain. No new owner task is needed for automated tests.
No terminal/probe/collector/EX5/order, risk change, stage sign-off or GitHub push occurred. Earlier
sections below are historical increments, not the newest totals.

## Current continuation: integrated supplied-fiction execution

The [execution lifecycle report](NativePaperExecutionChecks.md) supersedes earlier increment totals.
Pending market/limit/stop requests, observed acknowledgements, up to two partial-fill children,
cancellation/expiry, trigger improvements, uncertain replies, restart holds and a bounded explicit
rejected-setup retry now work through the native-source Paper engine, strict API, immutable profiles,
durable replay and Execution dashboard. Remaining quantity retains risk, margin and position slots;
management remains independent of entry mode/selection/faults. Lost replies cannot prove never sent.
Conflicting/unapplied reports retain bounded payloads and an unquantified-exposure hold, not a repair.

Evidence: **137 native assertions / 12 compiling semantic mutations**, **39 new integration tests**;
full regression **390 Backend / 986 offline / 5 scaffold guards / 17 script checkers**; Paper
**14 unit / 14 Chromium tests**, responsive build passed. Two dependency warnings remain. All prior
native headers/scaffold, frozen deliverables and supplied payloads are unchanged. New browser datasets
default to the supplied lifecycle; API defaults remain compatible. Old datasets remain preserved/frozen.

**The complete MT5 product is unfinished.** This is bounded private fiction, not broker execution,
arbitrary real partial fills, native recovery/protection or permission to test orders. Production
native ownership/audit/trusted floors, broker/account/day/protection work, qualified intelligence,
authenticated bridge, packaging and staged validation still require implementation/evidence. No new
owner action, terminal/probe/collector/EX5/order, risk change, stage sign-off or GitHub push occurred.

## Current handoff — native multi-engine research in the Paper application

The [native decision pipeline](NativeDecisionPipelineChecks.md) now integrates closed M5 structure,
M3 setup, M1 refinement, optional H1 and current/internal quote behavior into three research strategies.
Eight native engine panels, immutable profile selection, attributed outcomes and the existing durable
workspace/risk/protection path work together. Source-incompatible datasets remain preserved/frozen;
only an explicit action creates a distinct Off dataset, retaining the former browser reference/pending
request without resending it. A different dataset is not a repair or account reset.

Final evidence: **163** native assertions / **13/13** compiling semantic mutations; **27** new API
integration tests; **351** full Backend tests; **13** Paper unit tests / **12** Chromium flows; responsive
production build; **986** offline + **5** scaffold guards + **16** script checkers. Two dependency
warnings remain. The prior native Paper 64 assertions/8 mutations and workspace 8 mutations still pass.
All prior native headers, protected scaffold, frozen deliverables and supplied handoff payloads remain
unchanged. This is portable/Linux/browser evidence only, not native MT5 compilation.

**The complete trading project remains unfinished.** Research rules are not empirical strategy
qualification or calibrated probability. Production native lifecycle/execution/protection, authenticated
control/telemetry, operational packaging and staged validation still require source/integration work
and external evidence. No operator order/probe/EX5/terminal task, risk approval or stage sign-off changed.
The earlier handoffs below describe their own historical increments, not the newest totals.

## Current handoff — durable active Paper workspace

The running preview now also includes [persisted Paper continuity](PaperWorkspaceContinuityChecks.md):
commit-before-acknowledgement, verified command journal, fixed-kernel cold recovery to Off/deselected,
retained exposure/unresolved reservations, exact-request retry and stale-tab refusal. Browser reload
does not automatically resend an entry command. Archived experiments are read-only inspections, not
active-workspace restores. Separate datasets remain retained; no silent eviction/reset is available.

Verification: **40** new workspace tests, **8/8** executable Python mutations, **10** Paper unit tests,
**10** Chromium flows; full **986** offline + **5** scaffold guards + **15** script checkers + **324**
Backend tests passed. Two dependency warnings remain. Before/after-commit process death and actual
preview-service restart were verified on Linux with supplied fiction. Source and frozen preservation
checks remain part of the handoff. A new synthetic DB is used; earlier preview archives are retained.

This is **not** completion of native durable account recovery, qualified strategy, broker execution,
authenticated production control or staged validation. The full trading system is still unfinished.
No order, terminal action, Windows installation, migration, deployment or new owner task is authorised.
The earlier sections below are historical evidence for their own increments, not the current totals.

## Newest handoff — integrated Paper workbench

A functioning [native-source Paper application](IntegratedPaperChecks.md) now supersedes the earlier
standalone-only application status. It integrates supplied quotes/features, decisions/risk, no-send
intents, synthetic positions, independent management, dashboard controls and saved-experiment replay.
The running Arena preview is named **Tickframe Paper workbench**. It is not a broker application.

Final checks: 64 new native-source assertions / 8 compiling mutations; 44 new API tests; React build;
2 new input tests and 5 browser flows. Full preserved regression: 986 offline tests + 5 scaffold guards,
14 script checkers and 284 Backend tests; earlier frontend 15 + 4 tests passed. Two dependency warnings
remain. All 18 frozen deliverable hashes, earlier tracked native headers/scaffold and three supplied
handoff documents are unchanged.

**The complete project is still unfinished.** In particular, prior durable native lifecycle helpers
are not connected to this kernel, the specified qualified intelligence/production control bridge is
not delivered, and broker-aware execution/protection and staged native/demo validation remain. The
linked report lists the gaps; they are not described as only owner-side blockers. No terminal action,
credential, order, risk change or gate approval is requested. The earlier handoff below remains a
historical record of its own batch, not a claim that the new UI lacks browser verification.

## Earlier offline-foundation handoff — historical work batch

**The current offline foundation/persistence source is regression-tested. The full trading system is not complete, not demo-order ready and not live ready.** There is still substantial permitted source work; the project is not being described as wholly blocked on the owner.

The current source now contains:

- A bounded no-send intent ledger and lifecycle prerequisite gates.
- Separate TFCP1 daily checkpoints and TFLS1 retained lifecycle snapshots, with generation-specific file adapter source.
- Cold recovery that retains IDs, unresolved proposals, simulated outcomes, counters, daily high-water/latches, pending storage and faults, while revoking runtime authority.
- A limited Off-only owner that saves supported transitions before publishing their committed result, freezes on I/O ambiguity and refuses automatic retries.
- Independent TFAL1 audit records and a log-before-queue-removal protocol. Exact existing records are verified idempotently; faults remain sticky.
- A TFAH1 catalogue covering up to 64 consecutive audit events from sequence 1. The new verifier checks acknowledged files even after queue removal; the indexed drain saves log, catalogue and queue in that order. Gaps, unknown prehistory and capacity exhaustion refuse rather than inventing coverage.

These helpers are **not connected to an operational EA**. The supplied `TickframeFoundation.mq5` still returns `INIT_FAILED` and has an empty tick handler. No real account protection, native order sender or production dashboard bridge is delivered by these helpers.

## Final verification

| Verification | Result |
|---|---:|
| Offline Python suites | 986 tests / 23 suites passed |
| Supplied scaffold static guards | 5 passed, unchanged |
| Script checkers | 13 passed |
| Cumulative exact-source portable assertions | **3,300 passed** |
| Compiling deliberate safety mutations | **103/103 caught** |
| Backend tests | 240 passed; one existing dependency warning |
| Frozen standalone deliverable digests | 18/18 unchanged |
| Supplied patch payloads | 3/3 exact |
| Earlier native headers | 25 unchanged by the history increment |

Separate-process tests cover explicit save/cold restore, five owner publication/reply-loss windows five audit/dequeue windows and five log/catalogue/queue windows, including new-process detection of deleted acknowledged records with an empty queue. These are synthetic/portable host observations, **not Windows/MT5 compilation, broker behaviour, real market performance or power-loss durability evidence**. Frontend/browser checks were not rerun in this batch.

Reproduce the offline regression from the repository root with the existing Python 3.13, g++ and Backend test dependencies:

```sh
python3.13 -B EA/Tests/run_offline_checks.py
```

Detailed evidence: [snapshots](Stage2LifecycleSnapshotChecks.md), [persistence owner](Stage2DurableLifecycleChecks.md), [audit writer/drain](Stage2DurableAuditChecks.md) and [bounded history](Stage2AuditHistoryChecks.md). The [implementation status](ImplementationStatus.md) and [development checklist](DevelopmentChecklist.md) remain the detailed roadmap.

## Remaining work — source versus external evidence

| Area | Source work still required | Evidence/approval not supplied by offline tests |
|---|---|---|
| Trusted recovery ownership | Durable context/generation reservation; anti-rollback floor handoff; exact recovery selection; single-writer exclusion; failure repair protocol | Native Windows/MT5 crash, file/locking and restart behaviour |
| Audit completeness | Bounded catalogue/record verification now exists; still needs mandatory lifecycle integration, authenticated root, archive segmentation, backup/retention and bounded scheduling | Real filesystem failure/recovery and operational audit review |
| Native foundation/integration | Production lifecycle shell, bounded terminal ingestion, fresh-data/account/specification qualification and lifecycle ownership beyond current Off-only wrappers | Gated MetaEditor compile and read-only terminal/account observations |
| Intelligence/shadow | Native explainable engines, strategy/regime selection, scoring and no-send shadow integration | Real-data quality, replay/out-of-sample validation; no profitability claim from fixtures |
| Execution | Native mocked request/result/reconciliation path, duplicate/outstanding/partial/unknown outcomes and all prerequisite gates | Permission-gated broker behaviour tests only after applicable approvals |
| Risk/protection | Whole-account enforcement, actual stop verification/protection, manual/unexpected exposure, daily broker-day/cash-flow policy integration and independent emergency management | Actual account/broker constraints and approved safety tests |
| Dashboard/backend | Authenticated native control/telemetry bridge, requested/acknowledged/effective state, resilient operational storage | End-to-end security, dependency-loss and operational validation |
| Validation/readiness | Complete fault programme, independent safety review and explicit readiness criteria | Approved demo forward evidence and final live-readiness review; currently NO-GO |

No risk setting was changed: the approved ceilings, daily floating-inclusive high-water drawdown and target rules remain governed by the Master Specification. A synthetic test result is not evidence those controls are enforced on an account. A ceiling is not a sizing target.

### Required trusted floor/context handoff — design requirements, not implemented capability

1. A trusted authority must bind opaque account/environment/configuration to independently retained minimum snapshot, context, request-ID and daily checkpoint generations. File names, timestamps, checksums, local readback and an arbitrary `verified=true` flag are not that authority.
2. A restart context and every attempted snapshot generation must be reserved/spent before they can be reused by another process. Failed writes and lost replies must not roll them back. One process must hold externally verified exclusive ownership; a check-then-write filename test is not a lock.
3. Recovery must select an exact trusted generation and revalidate scope/config/floors before cold restoration. Missing, corrupt, partial, ambiguous, exhausted or unprovable state must block; no automatic latest-file/fallback/blank-account reset.
4. Published state without a delivered acknowledgement is ambiguous, not absent. The authority must distinguish attempted, published and acknowledged state, retain evidence and never resend merely because a reply was lost.
5. Audit acknowledgement needs both an exact independently verified event record and a committed queue-removal snapshot. A trusted history/index must subsequently detect missing/deleted acknowledged records; an empty queue alone cannot do so.
6. Repair/backup/restore/new broker day/capital changes need explicit authorised policies and tests. They must not silently clear daily latches, faults, IDs, spent contexts or unresolved requests.
7. Native emergency position protection must not wait for this persistence owner, dashboard, API, alert sink or a healthy entry gate. That independent management plane still requires implementation and validation.

The bounded catalogue now supplies explicit verification of its covered records, but no EA automatically invokes it; older low-level drain APIs remain unchanged. These requirements define further permitted offline work, **not a claim of a trusted allocator, authenticated/unlimited archive or operational safety today**.

## Owner/operator handoff

No new command, credential, payment or installation is needed to review this deliverable or to continue safe source work. Credentials remain exclusively on the owner's PC and must not enter chat or this workspace.

The existing operator sequence remains in [Operator Evidence Tasks](../Installation/OperatorEvidenceTasks.md): the next observation task is T1 paired clock evidence, followed by the already-issued T2 specification captures. Keep Algo Trading off. This handoff does not issue a new probe or supersede any run card. T0–T2/T7 and D-007 remain unchanged; native type-check source files are not permission to compile, attach or execute them. No `.ex5` execution is authorised.

Demo-order Lane B remains locked by G1/G2/G3 under the [guarded demo protocol](GuardedDemoOrderTestProtocol.md). No stage is signed off by synthetic evidence. No terminal/account/quote read, broker request, order, deployment, purchase or GitHub push was performed in this batch. All commits are local; no remote update is claimed.

**Do not deploy this as a finished trading system.** The next safe engineering priority is trusted recovery/floor ownership and mandatory authenticated/segmented audit-history integration, followed by the remaining native lifecycle, protection and integration work—not an order test.
