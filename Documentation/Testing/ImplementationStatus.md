# Tickframe — implementation status and completion report

## Complete offline native Stage 3 stack (47 headers) — ready for operator testing; external/gated blockers remain

All safely implementable offline native modules per `MasterSpecification.md` are now built and
mutation-verified while preserving all **41 earlier native headers** and protected
`EA/Experts/TickframeFoundation.mq5` (`INIT_FAILED`) byte-identically:
- [Market-regime intelligence & uncalibrated multi-strategy baseline](Stage3StrategyRegimeChecks.md) (`UstsRegimeEngine.mqh`, `UstsStrategyEngine.mqh`): **47 assertions, 20 compiled/executed mutations, 5 stateless repeats**.
- [Adaptive EA + manual + hedged position manager](Stage3PositionManagerChecks.md) (`UstsPositionManager.mqh`): **26 assertions, 18 compiled/executed mutations, 5 stateless repeats**.
- [Dynamic risk sizer, correlation/directional caps & cumulative drawdown tracker](Stage3DynamicSizerChecks.md) (`UstsDynamicSizer.mqh`): **23 assertions, 18 compiled/executed mutations, 5 stateless repeats** (`overall_shutdown = false` permanently enforced).
- [Dashboard telemetry bridge, safe operator controls & unified `UstsTradingEngine`](Stage3TradingEngineChecks.md) (`UstsDashboardBridge.mqh`, `UstsTradingEngine.mqh`): **31 assertions, 21 compiled/executed mutations, 5 stateless repeats**.

Fresh broad `EA/Tests/run_offline_checks.py` run: **986 units / 23 suites + 5 foundation guards +
all 37 EA scripts pass**, then **exit 1** at Backend missing `fastapi`. Permanently enforces
`entry_blocked = true`, `live_send_blocked = true`, `live_execution_enabled = false`,
`overall_shutdown = false`, and `uncalibrated_baseline = true`. Remaining work consists solely of
real external/gated operator tasks (starting with T1–T2 -> T7 Windows/MetaEditor qualification,
Stage 1 Exness terms/hedging T4–T5, Lane B G1–G3, authenticated providers, approved policies,
out-of-sample strategy calibration, and Backend/Frontend environment dependencies). No push,
install, terminal, or order action.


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


## Bottom line

**The complete trading system is NOT finished. It is not ready for demo-order testing or live
use.** This implementation increment is complete and regression-tested, but the remaining
native engine, integration and validation work below is substantial. Passing offline tests
must not be substituted for those deliverables or broker evidence.

[Completion handoff and remaining work](CompletionHandoff.md) summarises the finished offline batch
without claiming the complete trading system or native evidence is finished.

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

## Current continuation: integrated native multi-engine research

The [native decision pipeline report](NativeDecisionPipelineChecks.md) is the current source/evidence
reference. Completed M5/M3/M1 frames, optional H1, current quote measurements and completed 5/10-second
micro-context now choose among breakout, pullback and range reversion in the working Paper application.
The eight engine panels and attributed outcomes are native-source results, not prewritten UI fixtures.
Old risk/protection remains mandatory and unchanged. Restart/gaps revoke readiness without re-seeding.

New evidence: **163** exact-source assertions, **13/13** compiling mutations and **27** API/profile
integration tests. Final regression: **351** Backend tests, **16** script checkers, **986** offline
unit tests and **5** protected scaffold guards. Paper unit/browser totals are **13 / 12**, production
build passes; two dependency warnings remain. All 19 previous native headers/scaffold and supplied
payloads are unchanged, and frozen deliverable digests remain exact.

The research hierarchy and strategy rules are implemented; empirical calibration, qualified scoring/
probability, validated adaptation and the complete strategy requirements are **not** finished. The
historical warmup is generated fiction, not broker data. Native account lifecycle/execution/protection,
authenticated production bridge, packaging and staged evidence still require work. No gate is green.

## Current continuation: persisted active Paper workspace

The [durable workspace](PaperWorkspaceContinuityChecks.md) is integrated into the running application:
committed journal/head, fixed-kernel replay, startup Off/deselection, retained exposure/unresolved IDs,
idempotent current-state receipts, stale-tab refusal, pending-request handling and read-only archive
inspection. It replaces browser-only active experiment state in the opt-in Linux profile, not the
native account persistence/protection architecture. No automatic Paper/entry retry occurs on reload.

**40** new workspace tests and **8/8** executable Python mutations pass; Paper unit/browser totals are
**10 / 10**. Final full regression: **986** offline tests, **5** scaffold guards, **15** script checkers,
**324** Backend tests (two dependency deprecation warnings). Real host-process death before/after commit
and a stop/restart of the actual preview service were checked. No MT5, Windows or power-loss evidence
is implied; hashes in one database are not authenticated anti-rollback floors.

## Newest integration: working supplied-fiction Paper application

The [integrated Paper report](IntegratedPaperChecks.md) is the current application/evidence reference.
Native-source supplied ticks -> completed bars/features -> entry gates -> no-send intents -> synthetic
positions/protection -> returned dashboard state now work end to end. Off/selection/restart/uncertainty,
fault controls and hashed experiment replay are available in a responsive UI, not separate notebooks.

Final verification: 64 integration assertions, 8/8 compiling mutations, 44 new API tests, 2 new input
unit tests and 5 Chromium flows passed. The full preserved regression passed 986 offline tests,
5 scaffold guards, 14 script checkers and 284 Backend tests; old frontend tests also passed (15 + 4).
Two existing dependency deprecation warnings remain. Frozen deliverables and earlier tracked native
headers/scaffold/supplied handoff payloads are unchanged.

This portable host is not MetaEditor/MT5 evidence. It does not wire the durable lifecycle owner/audit
history into an operational native EA, implement the qualified H1/M5/M3/M1 stack, or supply verified
contracts, broker execution, an authenticated production command bridge or readiness validation.
These remain coding/integration work as well as evidence tasks. No stage/gate is signed off.

## Latest reconciliation and continuation

Read and safely applied the three attached handoff documents against the newer workspace.
[Exact target dispositions and current-run evidence](../Handoff/ReconciliationReport.md) distinguish
supplied historical audit results from tests actually rerun here. The added
`EA/Experts/TickframeFoundation.mq5` deliberately returns `INIT_FAILED` and has an empty tick
handler. It is **not** the production EA, and no existing helper was replaced to add it.
All five supplied static guards pass unchanged; T0–T2, T7 and D-007 remain in force.

Continued in a separate module with the [bounded checkpoint codec](Stage2CheckpointCodecChecks.md):
canonical ASCII, safe integer parsing, latch preservation and accidental-corruption detection.
251 portable assertions passed, including truncated/corrupted payloads and signed-long limits;
8/8 deliberate codec mutations were caught. The codec performs no file I/O or authentication.
At that increment, native disk storage and true restart recovery remained incomplete; see the later continuations below.

## Latest continuation: native checkpoint storage adapter source

Added a separate [native local-file adapter and fault harness](Stage2CheckpointStoreChecks.md).
It saves new generation-specific files without overwrite, checks write/flush/close and both
closed-file readbacks, rejects ambiguous partials and loads only an exact requested generation.
It does not change runtime authorisation, reconciliation or the trusted generation floor.

**198** storage assertions and **8/8** storage mutations passed. A separate sandbox-host filesystem
exercise wrote two generations, reopened the second in another process, independently checked bytes,
rejected all 60 strict truncations and retained the older generation unchanged. This is not native
Windows/MT5 filesystem, power-loss, locking or latency proof. The adapter is not wired into any EA.
All earlier native headers and the three supplied handoff payloads remain unchanged.

## Latest continuation: no-send intents and lifecycle fault coordination

Added [S2-05 proposal ledger/lifecycle helpers](Stage2IntentLifecycleChecks.md), separate from the
non-runnable scaffold. They retain unresolved no-send records/IDs across in-memory restarts, separate
receipts from simulated outcomes, refuse live modes and gate Paper proposal recording on explicit
recovery/storage/audit/selection prerequisites. Management eligibility has no entry-gate dependency.
Storage failures and undrained audit faults cannot be erased by mode toggles or a later successful result.

235 native-source assertions plus 31 joined storage/lifecycle assertions passed; 14 additional
mutations were caught. At that increment the ledger/flags were memory-only; full cold-process recovery
and durable intent/lifecycle journalling were not implemented. No real broker outcome, fill, stop or released risk
can be established by these helpers.

## Latest continuation: saved lifecycle snapshots and cold-process recovery

Added [TFLS1 snapshot codec, exact-generation storage and cold restore](Stage2LifecycleSnapshotChecks.md),
separately versioned from TFCP1. Explicit saves preserve proposal rows/outcomes, storage attempts/pending/
faults, audit FIFO/sequences/faults and known daily peak/latches. Cold restore advances context and starts
Off, deselected/unmapped, disconnected, unreconciled and storage/checkpoint-unverified. No authorisation
is restored, and existing target facts cannot be overwritten by a cold restore.

914 pure plus 154 adapter assertions and 16/16 additional mutations passed. Separate sandbox-host
writer/reader processes proved saved-state recovery; 174 strict truncations, ambiguous partial and
missing exact-generation loads refused without changing the older file. Native MT5/Windows crash
consistency is unverified. No EA invokes this adapter; automatic transition persistence, a trusted
floor/context owner and an independently durable audit writer remain unimplemented.

## Latest continuation: Off-only commit-before-publication owner

Added the [limited persistence owner and crash-window tests](Stage2DurableLifecycleChecks.md).
It saves an advanced-context snapshot before open returns ready and publishes wrapped management
proposal/receipt/simulated-outcome/audit-queue changes only after snapshot readback. Failure freezes
the owner, retains the attempted candidate and refuses retries/reopen; no success decision is emitted.
Old-context audit appends refuse and healthy drained audit rebind is itself saved as a pending event.

212 additional exact-source assertions and 10/10 mutations passed. Separate processes test normal
commit plus five death/reply-loss windows around flush/publication/readback/return. Complete published
records recover unresolved without duplicate IDs or restored authority; partials/older floors refuse.
The owner is Off-only and not connected to an EA. Trusted context/floor allocation, independent audit
logging, bounded native I/O and full lifecycle integration remain outstanding.

## Latest continuation: independent audit writer and committed queue removal

Added the [TFAL1 audit writer/drain source](Stage2DurableAuditChecks.md). It saves and verifies the
exact oldest event as an independent immutable record, then commits its queue-removal snapshot
before returning an acknowledgement. Exact matching final records support idempotent recovery;
partials/conflicting records refuse. Logging or acknowledgement-save failures freeze the owner
without publishing queue removal or successful acknowledgement. All faults and runtime restrictions remain.

234 additional assertions and 9/9 mutations passed. Normal completion plus five process-death/reply-loss
windows prove log-before-drain ordering on the sandbox host. Full regression: 986 offline tests,
5 unchanged scaffold guards, 12 script checkers and Backend 240 passed. These are not native Windows/
MT5 or power-loss proofs. Trusted recovery allocation and audit-history completeness remain open.

## Latest continuation: bounded acknowledged-history coverage

Added [TFAH1 catalogue and history verification](Stage2AuditHistoryChecks.md), separate from earlier
native headers. It covers 64 consecutive audit sequences from genesis and reads every covered
independent record even when the recovered queue is empty. Indexed draining orders log, catalogue and
queue commits; one-ahead recovery is allowed only for the exact pending head. Missing/corrupt/partial
historical files, unknown prefixes, rewriting and capacity exhaustion refuse without resetting faults.

257 new assertions and 10/10 mutations passed. Separate-process tests cover five death/reply-loss
windows and detection of a deleted acknowledged record after empty-queue recovery. This is bounded
integrity/coverage source—not an authenticated unlimited archive, trusted counter allocator or native
MT5 evidence. No EA automatically invokes the new wrapper; older low-level drain APIs are unchanged.

## Completed foundation work

1. Added the account detector's synthetic compile-only probe.
2. Implemented the ten-instrument supplied mapping and entry-selection book.
3. Implemented supplied-quote 1/5/10-second aggregation with gap handling and no look-ahead.
4. Added exact-source portable C++ checks for all three native helpers, using the existing
   source guard and shim; required 9 deliberate safety mutations to be caught.
5. Added the authoritative risk arithmetic baseline and 75 boundary/input tests at the
   actual specification settings. Kept the historical fixture constants/digests untouched.
6. Added a fail-fast offline regression runner and updated evidence/limitations documentation.
7. Added S2-04 supplied-checkpoint recovery state: exact scope/schema/integrity/generation checks,
   retained high-water and latches, restart proof invalidation and explicit reconciliation prerequisites.
8. Added a bounded structured event FIFO: scoped ordered verified-write acknowledgements,
   sticky audit faults, overflow refusal and sequence exhaustion handling.
9. Extended portable checks to all five headers and a joined restart/switch/audit scenario.
   These remain memory-only scaffolding, not a native disk adapter or operational lifecycle owner.
10. Reconciled the non-runnable scaffold, exact supplied five-test guard and two documentation append
    sections without replacing newer work; retained all three attachments as supplied provenance.
11. Added the separate checkpoint codec, native synthetic probe and source-guarded portable checker;
    extended the regression runner without weakening earlier tests.
12. Added `EA/Include/USTS/Recovery/UstsCheckpointStore.mqh`, six files under
    `EA/Tests/Stage2CheckpointStore/`, storage evidence documentation and runner integration.
13. Added `EA/Include/USTS/Execution/UstsNoSendIntents.mqh`,
    `EA/Include/USTS/Recovery/UstsFoundationLifecycle.mqh`, four files under
    `EA/Tests/Stage2IntentLifecycle/`, S2-05 evidence documentation and runner integration.
14. Added separate lifecycle snapshot/adapter headers, five files under
    `EA/Tests/Stage2LifecycleSnapshot/`, snapshot evidence and the tenth script checker.
15. Added `UstsDurableLifecycle.mqh`, four files under `EA/Tests/Stage2DurableLifecycle/`,
    owner/crash evidence and the eleventh script checker.
16. Added `UstsDurableAudit.mqh`, four files under `EA/Tests/Stage2DurableAudit/`,
    independent audit/drain evidence, completion handoff and the twelfth checker.
17. Added `UstsAuditHistory.mqh`, four files under `EA/Tests/Stage2AuditHistory/`,
    bounded-history evidence and the thirteenth script checker.

### Files changed

- Native helpers: `EA/Include/USTS/Instruments/UstsInstrumentManager.mqh`,
  `EA/Include/USTS/Data/UstsTickPipeline.mqh`.
- Probes: `UstsAccountDetectorCheck.mq5`, `UstsInstrumentManagerCheck.mq5`,
  `UstsTickPipelineCheck.mq5` under the corresponding `EA/Tests/Stage2*/` directories.
- Checkers: existing account-detector checker extended; new instrument checker,
  `EA/Tests/Stage2Foundation/check_native_sources.py`, `EA/Tests/run_offline_checks.py`.
- Risk baseline: `Backend/app/risk_limits.py`, `Backend/tests/test_risk_limits.py`.
- Recovery/events: `EA/Include/USTS/Recovery/UstsRecoveryState.mqh`,
  `EA/Include/USTS/Data/UstsEventQueue.mqh`, probes under `EA/Tests/Stage2Recovery/` and
  `EA/Tests/Stage2Events/`, and `EA/Tests/Stage2Foundation/UstsFoundationScenarioCheck.mq5`.
- Codec: `EA/Include/USTS/Recovery/UstsCheckpointCodec.mqh` and
  `EA/Tests/Stage2CheckpointCodec/{UstsCheckpointCodecCheck.mq5,check_checkpoint_codec.py}`.
- Handoff: three exact patch files, original attachments and reconciliation report under
  `Documentation/Handoff/`, supplied documentation append sections; full target list in that report.
- Evidence/status: this report, `Stage2CheckpointCodecChecks.md`, `Stage2RecoveryAndEventsChecks.md`, `Stage2FoundationChecks.md`, `RiskLimitsChecks.md`, updated
  `Stage2AccountDetectorChecks.md`, EA/Backend READMEs, DevelopmentChecklist and ProjectRecord.

## Tests actually run

| Check | Actual outcome | What it does not establish |
|---|---:|---|
| Existing offline Python suites | 986 tests passed across 23 suites | No broker or terminal behaviour |
| Backend, including 75 new risk tests | 240 passed | No native risk enforcement |
| Existing portable native checks | 46 / 59 / 66 passed | Not a new MetaEditor build |
| Account mirror + probe structure | 94 passed | Not exact-source execution by itself |
| Instrument mirror + structure | 79 passed | Not actual broker mappings |
| Exact-source C++ fixture assertions | Existing 3,043 + bounded audit history 257: **3,300 passed** | Not MQL5 runtime equivalence |
| Deliberate safety mutations | Existing 93/93 + history 10/10: **103/103 caught** | Not exhaustive verification |
| Storage host-process exercises | Daily checkpoint: 60 strict truncations; lifecycle snapshot: 174. Both use separate writer/reader processes and refuse partial ambiguity/missing exact generation | Not native Windows/MT5 durability or timing |
| Owner crash/reply-loss exercise | Normal commit plus 5 separate-process death/reply-loss windows passed; failed/ambiguous outcomes never acknowledged as successful | Not OS crash or native disk durability |
| Audit/dequeue crash exercise | Normal completion plus 5 process-death/reply-loss windows passed, independent zlib fixture bytes match | Not a complete historical audit index or native disk proof |
| Catalogue/recovery exercise | Normal completion + 5 process-death/reply-loss windows; empty-queue historical deletion detected in new processes | Not authenticated/unlimited historical retention or native storage |
| Supplied compile-only scaffold source guards | **5 passed**, exact supplied tests unchanged | Static text only; scaffold not compiled |
| Frontend node-only tests, including replay | **19 passed**, rerun during reconciliation | Browser proof not rerun |
| Frozen deliverable digests | 18/18 OK | Transfer integrity only |

Backend emitted one dependency deprecation warning for `opentelemetry._logs`; no assertion
failed. An initial broad unittest invocation hit the two C++ script directories and returned
empty-discovery exit 5. The finished unified runner correctly runs those script checks
separately and passed the complete regression. Native-source testing also caught and corrected
an instrument enum-name collision before acceptance.

Reproduce: `python3.13 -B EA/Tests/run_offline_checks.py`, from the repo root with Python 3.13,
g++ and `Backend/requirements-auth-test.txt` dependencies installed. Details and individual
commands: [foundation evidence](Stage2FoundationChecks.md), [risk evidence](RiskLimitsChecks.md),
and [recovery/events evidence](Stage2RecoveryAndEventsChecks.md),
and [codec evidence](Stage2CheckpointCodecChecks.md), [storage evidence](Stage2CheckpointStoreChecks.md), and [intent/lifecycle evidence](Stage2IntentLifecycleChecks.md), and [snapshot evidence](Stage2LifecycleSnapshotChecks.md) and [owner/crash evidence](Stage2DurableLifecycleChecks.md), and [audit/drain evidence](Stage2DurableAuditChecks.md), and [history evidence](Stage2AuditHistoryChecks.md).

## Incomplete work, in roadmap order

| Stage | Honest state / required completion |
|---|---|
| 1 — feasibility/preparation | Account-specific specifications, broker clock/day/session evidence, permissions and hedging verification remain open. |
| 2 — native EA foundation | Helpers partially implemented. Event FIFO and supplied-checkpoint recovery helpers now exist. Checkpoint file adapter source now exists with mocked/host tests only. Still needs native storage verification, mandatory authenticated/segmented audit-history integration, trusted catalogue/floor and native restart recovery, a full lifecycle owner beyond the Off-only wrapped transitions, integration shell/production EA entry point, bounded per-symbol terminal ingestion, lifecycle/context handling and MetaEditor compile evidence. |
| 3 — intelligence + shadow | Independent intelligence engines, explainable scoring, strategy/regime selection, higher-timeframe inputs and native no-send shadow integration remain to implement and validate. |
| 4 — execution | Existing synthetic reducers are reference evidence, not a production adapter. Native simulated execution/reconciliation must precede any permission-gated broker testing. |
| 5 — risk/protection | Arithmetic baseline exists; native whole-account enforcement, persistent daily latches/peak, manual positions, stop protection, unresolved outcomes and emergency-policy integration remain. |
| 6 — dashboard | React/FastAPI prototypes use fixtures; production authentication, state-confirmed controls, live telemetry and operational persistence remain. |
| 7 — integration | No operational native EA/API/dashboard bridge or end-to-end fault/recovery proof exists. |
| 8 — validation | Synthetic/replay tests are not account-data backtests, out-of-sample strategy validation or profitability evidence. |
| 9 — demo forward | Not started; real permissions, account gates and validated native safety implementation are prerequisites. |
| 10 — live-readiness | **NO-GO — incomplete software and insufficient evidence.** This is not the final independent readiness review and authorises nothing. |

## Blockers versus safe work

**Safe work remains and is not being presented as operator-blocked:** trusted recovery generation/
context/floor ownership, mandatory history verification, authenticated archive roots and segmentation/
backup/retention tests. Bounded genesis-to-prefix record verification now exists and detects missing
acknowledged logs after empty-queue recovery. No EA invokes it, no unlimited archive is implemented
and supplied floors/provenance still need independent trust. Native Windows crash consistency and
safe scheduling remain unverified. No broker credentials or hosting purchase are needed for source work.

**Cannot be completed here:** native MetaEditor compilation; actual terminal/account observations;
applicable broker-use permission; real session/day-transition verification; permission-gated
broker behaviour tests and eventual forward-validation evidence. Those require the owner's
Windows/MT5 access. Synthetic fixtures cannot fill these gaps.

## What is needed from the owner

No new task or credential is requested by this increment. The existing next operator task
remains **T1 paired clock observation**, followed by the already-issued first T2 specification
captures under the [read-only run card](../Installation/OperatorEvidenceTasks.md). Keep Algo
Trading off. Do not run any new probe, attach an EA or place an order. New compile-only probes
remain subject to T7's prerequisites; their presence is not permission to execute them.

## Delivery and safety

Changes are in the local repository; no GitHub update is claimed. No terminal was accessed,
no broker-facing network request was made, no `.ex5` was executed, no order was placed and no
risk ceiling was changed. These helpers do not yet protect an account. Do not deploy them as
if they were a finished trading system.
