# Tickframe — integrated native-source Paper workbench

## Delivery status

**A working, end-to-end supplied-fiction Paper application is delivered. The complete trading system is not finished, demo-order ready or live ready.** This is an integration milestone, not a substitute for the master specification or stage evidence. There is still substantial permitted implementation work, not just an owner-side MT5 test.

The live preview runs the React application and FastAPI service against a fixed portable executable built from `UstsPaperSystem.mqh` and three existing native-source modules. Python does not supply an alternative strategy/risk/position engine. The executable is a C++17 compatibility host, **not an MT5 EA, EX5, or MetaEditor compilation result**.

## Newest continuation: native multi-engine research profile

The [native research decision report](NativeDecisionPipelineChecks.md) supersedes the earlier
six-second-only decision path for **new browser-created** datasets. M5 structure/M3 setup/M1 refinement,
optional H1 and current/internal quote context feed three explicit strategies; existing risk and
protection remain mandatory. The earlier baseline is preserved as a separate immutable profile.
Generated warmup is labelled fiction, forming bars are excluded and probability remains null.

The current totals are **351 Backend**, **13 Paper unit**, **12 browser** tests, **16** regression script
checkers plus the preserved offline/static suites. New native decision evidence is **163 assertions /
13 compiling mutations**. Historical tables below retain their own earlier evidence counts. No native
broker operation or empirical strategy qualification is implied.

## Current continuation: durable synthetic workspace

The [workspace continuity report](PaperWorkspaceContinuityChecks.md) describes the current running
profile: committed command journal, native replay on recovery, Off/deselection before serving restored
state, idempotent current-state receipts, stale-tab protection, no automatic entry resend and read-only
archive inspection. This is persisted synthetic continuity, **not native account recovery**.

Current verification adds **40 workspace tests**, **8/8 executable Python mutations**, **10 total Paper
unit tests** and **10 total browser flows**. Full regression now passes **324 Backend tests**, **15 script
checkers**, the preserved **986 offline tests** and **5 scaffold guards**. The earlier milestone's
verification table below is retained as its own baseline, not the current total.

## What works together

| Area | Implemented in this application |
|---|---|
| Data | Ten canonical instrument names; `SIM.` bindings; four seeded fictional tapes; bounded tick aggregation and completed one-second bars; missing-quote handling. |
| Decision path | Six completed-bar breakout, momentum, mean range, tick activity and deviation features; reason-coded gate/candidate log. This is an integration fixture, not the specified qualified strategy. |
| Controls | Off/Paper requests, exactly one selected entry instrument, separate returned request/effective gate, advance tape, restart and explicit synthetic fault controls. No live mode. |
| Paper positions | Five slots; floor-sized integer units; explicit fictional spread/fees/margin; stops that only tighten; 2R targets; marked equity and closed-trade accounting. Existing positions are managed independently of selection, Off and entry faults. |
| Risk | Inclusive 10% individual / 40% aggregate / 70% margin ceilings; prospective entry tested against post-entry fee/spread equity; 40% floating-inclusive peak drawdown and 16× day-start target latches. The fixture seeks 1% risk, not the 10% ceiling. No minimum-unit round-up. |
| Uncertainty | A lost simulated reply retains an unresolved intent and risk/margin reservation. It does not create a confirmed fill; restart does not release it. Only explicit synthetic reconciliation resolves it. |
| Restart | In-experiment context advances, mode becomes Off, entry selection and feature warmup are revoked. Existing exposure, unresolved IDs/reservations, day facts and sticky faults remain. This is not durable account recovery. |
| UI | Responsive Overview, Intelligence, Journal and Experiments; ten-instrument desktop sidebar and mobile selector; risk/positions/trades/equity; returned snapshot retained with an error on service failure. |
| Archive | Up to 32 immutable experiment rows in SQLite; bounded inputs, source/result hashes and deterministic native replay before reopening; JSON export. This is an experiment archive, not an operational audit/account ledger. |

All money, quotes, fills, day facts and reconciliation evidence here are supplied fiction. A synthetic grid unit is not a broker lot or contract. Profit in a seeded trend fixture says nothing about profitability. Fictional entry/exit fees are two cents per unit per side, stress allowance one additional cent per unit, and margin twenty cents per unit. These constants must not be reused as broker specifications.

### Important safety and capacity behavior

- No terminal/account/symbol collector, credentials, network feed, broker send or order API is present in the integration header or portable host. Source checks allow only reviewed includes/calls.
- Pausing the feed revokes Paper request state. Reconnecting alone supplies no fresh quote: it cannot manufacture an exit from the retained last mark. A retained equity mark is not a newly verified account balance.
- There is no daily reset control. An unverified day stays blocked; starting a distinct fictional experiment is not a broker-day rollover or recovery.
- Bounds: 64 commands, 1,800 fictional seconds, 32 intents/trades, 512 events and five open positions. Capacity faults block new entries, not old-position management; records are not silently evicted.
- API input is strict JSON with duplicate/extra-key rejection, a 32,768-byte bound and integer argument limits. Only the fixed executable can run; two evaluations at once and a six-second subprocess timeout bound service work. A changed executable is refused until service restart.
- The anonymous same-origin API/archive is for a disposable local synthetic workbench. It has no production identity/access-control system. Do not expose private data or treat it as a multi-user production deployment. Checksums detect accidental alteration; they are not authentication against an attacker who controls the host/database.

## Verification on the delivered source

| Check | Result |
|---|---:|
| New integrated native-source assertions | 64 passed |
| Deliberate compiling integration mutations | 8/8 detected |
| New native/API/archive tests | 44 passed |
| React production build | Passed |
| New capital-input unit tests | 2 passed |
| Chromium end-to-end flows | 5 passed |
| Preserved preview and replay JavaScript tests | 15 + 4 passed |

The browser flows exercise decisions/exposure, selection/Off management/restart, unresolved-result reconciliation, archive replay, mobile controls/overflow and service failure without fabricated success. Desktop and 390-pixel mobile screenshots were inspected. The API tests include malformed requests, origins, archive tampering/capacity and reconnect-without-fresh-quote behavior. These results are host/browser evidence only, not native MT5 compilation, broker-contract or strategy-quality evidence.

The regression runner includes this integration checker and the workspace mutation checker alongside all previous suites. The final run and preservation results are recorded in the project record. FastAPI/Starlette dependency deprecation warnings are reported, not hidden.

## Developer reproduction — not a new owner task

Tested platform: Linux sandbox, Python 3.13, g++ with UBSan, Node/npm and Chromium with its Linux system dependencies. Existing `Backend/requirements-auth-test.txt` and `Frontend/package-lock.json` provide the dependency baseline. No Windows installation/launcher, native MQL compilation or executable handoff is implied. Run commands separately from the repository root in an already provisioned development environment:

```sh
python3.13 -B EA/Tests/IntegratedPaper/build_kernel.py
```

```sh
npm --prefix Frontend run build:paper
```

```sh
PYTHONPATH=Backend python3.13 -m app.paper_system --kernel .paper-build/paper-kernel --archive LocalData/PaperSystem/experiments.sqlite3 --workspace LocalData/PaperSystem/workspaces.sqlite3
```

The local service defaults to loopback port 5188. The Arena preview uses an explicitly configured `0.0.0.0` listener for its proxy and a disposable synthetic archive. Generated builds, kernels, dependencies and SQLite are ignored by Git; recreate them from source rather than transferring local runtime state.

Verification commands, also separately:

```sh
python3.13 -B EA/Tests/run_offline_checks.py
```

```sh
npm --prefix Frontend run test:paper
```

```sh
npm --prefix Frontend run test:paper-browser
```

The browser runner compiles a temporary kernel and serves disposable archive/workspace databases on loopback port 5198. It does not use the preview archive or any terminal.

## Work still required for the full requested system

1. **Operational native lifecycle integration:** connect the retained snapshot/owner/audit/history protocol to a native runtime; trusted context/generation/floor allocation, writer exclusion, authenticated archive roots, bounded I/O and independent recovery/management. The earlier durable helpers are not wired into this Paper kernel. Replaying a saved experiment is not account continuity or restoration of authority.
2. **Specified intelligence and validation:** actual H1/M5/M3/M1 decision pipeline, multi-timeframe/session/news/market-quality integration, evidence-backed selection/probability/calibration and strategy evaluation. The one-second breakout fixture does not fulfill these requirements.
3. **Broker-aware protection/execution:** verified ten-symbol contract/session/lot/cost/margin behavior; persistent verified broker-day handling; native independent protection, execution/reconciliation, pending/partial/uncertain outcomes and all required race/failure paths. Synthetic outcomes must never become broker confirmations.
4. **Production control/data boundary:** authenticated native/dashboard command acknowledgement and effective-state bridge, deployment/security/recovery/retention/observability and Windows packaging. This anonymous experiment service must not be promoted into that role.
5. **Required evidence:** operator-gated MetaEditor/MT5 verification and staged shadow/demo tests, qualified performance/robustness/latency results and readiness review. No synthetic test signs off any stage.

The supplied `EA/Experts/TickframeFoundation.mq5` remains unchanged, returns `INIT_FAILED` and has an empty tick handler. T0–T2/T7, D-007 and demo G1/G2/G3 remain unchanged. No terminal reads, automated probes, EX5 execution, broker orders, live funding, purchase, deployment, GitHub push or stage sign-off occurred in this milestone. No risk-setting change or new owner command is requested.

## Subsequent integrated supplied execution profile

The [execution lifecycle increment](NativePaperExecutionChecks.md) extends the same app/replay path
with immutable `execution_profile`, pending reserves, observed operations, partial children,
cancellation/unknown/restart/retry checks and an Execution dashboard. Old defaults are compatible;
old source-bound histories are preserved/frozen, not migrated or repaired. See that report for newer
suite totals and explicit bounded-fixture/production limitations. This does not change any gate.

## Subsequent supplied-clock day integration

The [daily-risk increment](NativePaperDayChecks.md) adds an opt-in immutable day profile to this
same native execution/workspace path. Exact supplied midnight and fresh reconciled marks are required;
restart/missing coverage never silently restores authority. Capital reports remain unapplied under
an explicit policy hold; no risk-policy approval or stage completion is implied. See that report
for current suite totals and production limitations; older dataset profiles remain compatible.

## Subsequent integrated operator-access profile

The [local Paper access report](PaperOperatorAccessChecks.md) adds an opt-in password/authenticator/
session/CSRF boundary ahead of the existing actual workspace/archive/native subprocess. Auth expiry
and fresh-verification refusal preserve the exact pending request without automatically resending it.
No kernel/source digest change or new data migration is introduced. Public fiction remains explicitly
separate; production native command authentication and Windows/deployment/recovery remain open.

## Subsequent storage-continuity correction in the working app

The [Paper storage report](PaperStorageContinuityChecks.md) supersedes prior storage implementation
and regression totals. Runtime `mode=rw`, retained file/lease descriptors, exact schema checks,
per-process committed registry/inventory references and explicit connection closure now protect both
workspace and archive. Archive now excludes another writer and never repairs an existing schema.
Missing database beside a retained writer witness refuses startup; runtime faults and uncertain
commit freeze the affected store. No migration/reset/restore endpoint or trusted cold-rollback claim.

Storage status is inside the same access boundary. The dashboard preserves last state/exact pending
bytes; mobile reload sends no command and does not create a blank/stateless replacement. Final totals:
**528 Backend / 986 offline / 5 scaffold guards / 20 scripts / 25 Paper JS / 20 browser / build passed**,
with two dependency warnings. Same native kernel and six retained datasets preserved (one compatible
Off/deselected, five prior frozen). No new owner task, risk change, native/demo approval or GitHub push.
