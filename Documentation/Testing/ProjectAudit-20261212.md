# Tickframe project audit — 2026-12-12

Ordered by the owner's master directive of 2026-12-12, §16. Everything below was re-verified in the
workspace today, not recalled: the manifest check, both test sweeps and every quoted constant were
re-run or re-read from source during this audit.

## 1. What currently exists

- **Repository:** `/UltraShortTermTradingSystem`, branch `main`, clean working tree, 25 commits,
  no remote configured in this sandbox (by design). GitHub private repo is at `d3d097f`; the
  sandbox is two documentation-only commits ahead (`82d2435`, `9331438`) which ride the next bundle.
- **Native (MQL5):** `EA/Include/USTS/` carries the offline check headers
  (`Instruments/OfflineSymbolMap{,V2}.mqh`, `Risk/OfflineEntryGate.mqh`,
  `Recovery/OfflineEntryReconcile.mqh`), three check programs under `EA/Tests/`
  (`OfflineNoSendSafetyCheck.mq5`, `OfflineSymbolMapCheck{,V2}.mq5`) and three archived
  compile-check sources under `LocalData/OfflineNativeCompile/`. **`EA/Experts/` is empty** —
  the production EA entry point does not exist yet. `USTS/{Data,Execution,Intelligence,
  PositionManagement,Strategies}/` are empty scaffold folders.
- **Offline evidence programme (closed, D-030…D-044):** 23 Python reducer suites + 2 portable C++
  check directories under `EA/Tests/Offline*/`; 18 standalone browser-verified walkthroughs under
  `LocalData/Offline*/`; the pinned digest manifest `LocalData/DELIVERABLE-DIGESTS.sha256`;
  mutation batteries; tamper-evident journals; in-repo browser-check generators.
- **Backend:** FastAPI app (`Backend/app/`) with status API, replay engine, offline replay,
  sample storage/history/snapshot labs, auth lab, local workspace; SQLite sample store;
  165 pytest tests.
- **Frontend:** React + Vite app (`Frontend/src/`) with Shell/Views/Charts/Portfolio/SampleFeed/
  WebStatus components, preview-model service, sample-feed hooks; three Playwright configs
  (local/history/auth); plus the 18 generated walkthrough front-ends and the project overview page.
- **Documentation:** MasterSpecification, SystemDesign, ProjectRecord (living decision log),
  DevelopmentChecklist, 20+ per-slice checks docs, closure/handoff record, operator evidence task
  list (T0–T7), locked guarded demo order test protocol, hosting/GitHub notes, Stage 1 evidence
  drop point with the first operator record (`20261212-T0.md`, 18/18 OK on the operator PC).

## 2. What is genuinely functional (re-verified today)

| Check | Result today | Label |
| --- | --- | --- |
| `sha256sum -c LocalData/DELIVERABLE-DIGESTS.sha256` (sandbox) | 18/18 OK | OFFLINE VERIFIED |
| Same check on operator PC (T0 evidence) | 18/18 OK | OFFLINE VERIFIED (independent hardware) |
| 23 offline Python suites | **986 tests, 0 failures** | UNIT TESTED / SIMULATED inputs |
| Backend pytest | **165 passed** | UNIT TESTED |
| Private GitHub push `2ff16c5..d3d097f` | fast-forward, operator-run | DONE |

Previously verified at closure and **not re-run today** (browser toolchain in `/tmp` does not
survive sandbox sessions): Chromium proofs 4,025 (ResidualScope) + 2,035 (FloatingTarget),
mutation batteries 101/101+15/15 and 97/97+16/16, portable C++ checks 66/46/59, rebuild-all
MATCH=18, generators reproducing committed checkers byte-for-byte. Restoring the toolchain and
re-running them is a queued sandbox task, not an operator task.

## 3. What is simulation, fixture or prototype

**All** trading-logic evidence is synthetic: every offline slice is a Python (or portable C++)
reducer over *supplied fictional facts* — fixture clocks, fixture sessions, fixture quotes,
fixture equity. Nothing anywhere in the repo has touched a broker, a terminal, a real tick or a
real account. The Backend/Frontend are prototypes over sample fixtures (`sample_*`, preview-model,
AuthLab) with no live MT5 data path. The `.mq5` check programs are test harnesses, never compiled
here (no MetaEditor in this environment) — their native compile evidence does not exist yet.
Labels: offline slices = SIMULATED + UNIT TESTED; walkthroughs = OFFLINE VERIFIED presentation
artifacts; Backend/Frontend = IMPLEMENTED + UNIT TESTED prototypes; native EA = **not started**;
nothing is COMPILED, DEMO VERIFIED or LIVE VERIFIED.

## 4. What is incomplete

- **Stage 2 (native EA foundation):** entry point, account detector, instrument manager, tick
  processing, state persistence, recovery scaffolding — none exist as production code. Only the
  offline check headers exist.
- **Stage 3 (intelligence):** no engines; empty `USTS/Intelligence/` and `USTS/Strategies/`.
- **Stage 4 (execution):** richly *modelled* offline (execution lab, paired orders, stop/close
  race, residual scope, command channel) but no sending or simulated-adapter implementation
  exists as EA code.
- **Stage 5 (risk):** modelled offline (safety gates, account protection, floating target) with
  the numerical divergences itemised in §10; no production constants module or EA enforcement.
- **Stage 6 (dashboard):** prototype with honest empty/stale states, but no EA-facing telemetry,
  no WebSocket layer, no command channel wired to a real endpoint.
- **Stage 7–10:** not started (integration, backtesting, demo forward, GO/NO-GO).

## 5. What is blocked by operator or broker evidence

Per `Documentation/Installation/OperatorEvidenceTasks.md`: T1 server offset, T2 ten symbol
specifications (T0 done), T3 crypto sessions (Saturday), T4 broker entity/terms (**master gate** —
no collector/probe/capture before it records permission), T5 hedging mode (G2), T6 midnight reset,
T7 MetaEditor compile-only. The guarded demo order protocol stays LOCKED until G1 (T4) + G2 (T5) +
G3 (already green). Stage 1 checklist rows 11–14 are all operator-gated. No sandbox action can
substitute for any of them, and synthetic evidence signs off nothing.

## 6. What the passing tests actually prove

The 986 offline tests prove **reducer semantics on supplied facts**: gate precedence, latch
behaviour, tighten-only stops, refusal naming, cross-product comparisons, restart/recovery
semantics, journal tamper-evidence. The 165 Backend tests prove API/storage/auth-lab behaviour
against fixtures. The C++ checks prove pure symbol-mapping/no-send logic portably. Mutation
batteries prove the tests are load-bearing (101/101, 97/97 caught). **None of it proves any
broker, terminal, account, session, clock or execution behaviour.** Every checks doc says so
explicitly, and this audit confirms those disclaimers match the code.

## 7. Current Git and workspace condition

Clean tree at `9331438`; GitHub private repo current at `d3d097f` (delta = 2 docs commits, no
code). The previously noted dirty files (SystemDesign.md, HostingAndGitHub.md, workbench) were
committed in `d3d097f`. Python deps reinstalled today (`Backend/requirements-auth-test.txt`);
sandbox `/tmp` browser toolchain lost between sessions (restorable on request); operator PC now
holds a working clone at `~/Documents/UltraShortTermTradingSystem` tracking GitHub.

## 8. Exact next development tasks, priority order (all sandbox-safe)

1. **Stage 2 foundation, first increment:** `USTS/Data/UstsAccountDetector.mqh` — pure,
   non-sending account/mode classification (hedging vs netting, opposite-position permission,
   margin mode, currency, leverage) taking supplied inputs, returning named verdicts, mirroring
   the OfflineEntryGate style; plus a portable C++ check so the logic is testable before T7
   compile. **Started this session.**
2. **Authoritative risk-constants module:** one Python source of truth encoding the Master
   Specification numbers (10/40/70, daily DD 40% from intraday high-water, target = 16× day
   start, ≈5 simultaneous positions) with below/at/above boundary tests for every limit — the
   module Stage 5 enforcement must import, without touching pinned deliverables.
3. Stage 2 remaining increments: instrument manager shell, tick pipeline scaffolding, logging,
   state-persistence and recovery scaffolding, non-sending order interface.
4. Stage 3 intelligence engines as independent offline-testable components (momentum, volatility,
   structure, regime), each with explainable outputs and shadow evaluation.
5. Restore the browser toolchain and re-run the committed Chromium proofs (verification hygiene).
6. Stage 6/7 increments only after Stage 2/3 components exist to integrate.

## 9. Tasks requiring the owner

Unchanged from the issued runbook: **Session 1** (T1 clock pair + T2 specifications for EURUSD,
GBPUSD, XAUUSD, read-only, Algo Trading off), then the remaining seven symbols, T3 on a Saturday,
T4/T5 desk answers, T6 one evening, T7 MetaEditor compile-only once Stage 2 sources land (I will
say exactly when). Evidence → `Documentation/Evidence/Stage1/`.

## 10. Discrepancies between source code and authoritative documentation

All three are **fixture-scale divergences**, disclosed in their checks docs as "fixture design
choices"/"supplied facts", but they must be named because the real Stage 5 implementation has to
use the Master Specification numbers, not the fixture numbers:

| # | Where | Fixture value | Authoritative value (MasterSpecification / directive §7 / checklist) |
| --- | --- | --- | --- |
| 1 | `OfflineSafetyGates/gates.py` `CAPS=(1,4,7)`; same constants reused by `OfflineAccountProtection` | 1% / 4% / 7% | 10% per-entry / 40% aggregate / 70% margin. Note `OfflineMicroAccountSizing` (10/40/70) and `OfflineWorkbench` (`{'single':10,'loss':40,'margin':70}`) **do** carry the authoritative numbers — the slices are inconsistent with each other. |
| 2 | `OfflineFloatingTarget/floating.py` `TARGET_PERCENT=160` | daily target = 1.6× day start (+60%) | +1500% ⇒ target = **16×** day start. The checklist's own "$10 start / $160 target equality" is 16×, but the fixture's re-walk used "$10.00 / $16.00" (1.6×) and the checks doc quotes the checklist case as if identical — a documentation conflation on top of the numeric divergence. |
| 3 | `OfflineSafetyGates`/`OfflineAccountProtection` drawdown floor | 10% from intraday peak ($150 → $135) | 40% from intraday high-water ($150 → $90 — the checklist's own "$90" case). |

Rule *shapes* are unaffected: caps are parameters, the target rule is an equivalence
cross-product, the DD rule is a floor comparison against the re-based peak — so the logic already
tested remains valid when the constants are set to the authoritative values. **No pinned
deliverable will be edited** (their digests are frozen); task 8.2 creates the authoritative
constants module, and a later slice will re-walk the same gate semantics at 10/40/70, 16× and 40%
with below/at/above boundary rows. No other code-vs-documentation conflicts found: symbols,
timeframes, safety model (Off/Paper/On/Auto), evidence-label discipline and the gate structure in
the checklist all match the directive.
