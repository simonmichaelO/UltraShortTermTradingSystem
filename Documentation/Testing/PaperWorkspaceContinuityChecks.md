# Durable Paper workspace — delivery and verification

## Status

The running **Tickframe Paper workbench** now uses a persisted active workspace rather than only transient browser experiment inputs. Its controls, native-source reducer, SQLite command journal, recovery behavior and UI have been integrated and tested together.

**This closes a synthetic-application continuity gap, not the production native-account recovery requirement. The complete MT5 trading system is still unfinished and must not be deployed or used for orders.** The native lifecycle owner/snapshot/audit/history helpers are still not wired into an operational EA. There is no broker connection, terminal collector or sending capability.

## Current profile extension

The [native multi-engine research profile](NativeDecisionPipelineChecks.md) is now an immutable creation
input carried through this same workspace journal and verified replay. Current totals are 351 Backend,
13 Paper unit and 12 browser tests; the tables below document the earlier continuity baseline. Research
frame readiness is revoked on recovery without re-generating history, while outcome attribution remains.
The new source digest freezes older source-bound workspaces rather than migrating/resetting them. The
UI offers an explicit separate-dataset action and retains old browser identity/pending bytes without
automatic resend. Old server histories are not deleted or repaired by creating a distinct dataset.

## Implemented behavior

- **Persistence before acknowledgement:** successful synthetic transitions are replayed through the fixed kernel and committed to SQLite before the API returns success. The browser stores only a workspace ID and the exact pending request, not authoritative positions or balances.
- **No automatic entry retry:** page reload reads the persisted workspace. It does not automatically resend an unacknowledged Paper/entry request. Other state-changing controls stay locked until the operator explicitly retries that exact request or refreshes the durable state.
- **Idempotent commands:** each request has a random key, expected revision and bounded action batch. A repeated key with identical contents returns a duplicate receipt without appending another transition. Different contents under the same key are refused.
- **Stale-tab protection:** the command's expected revision must equal the verified journal head. Two conflicting requests against one revision cannot both commit. Refresh is a read, not evidence that an earlier request was never sent.
- **Cold service recovery:** startup verifies each journal and deterministically reproduces its head through the native-source kernel. It then appends and commits a native `restart` transition before serving that workspace. This retains synthetic exposure, stop levels, IDs, unresolved reservations, costs, day/peak facts and sticky faults, but requests **Off**, clears entry selection and resets feature warmup.
- **Current-state duplicate receipts:** a pre-recovery duplicate returns the current recovered Off state, never the old successful Paper-authorising snapshot. The receipt separately identifies the original committed revision.
- **Independent management in the supplied simulation:** after recovery, advancing the fictional tape while Off still manages the retained positions. No browser or service runs an autonomous clock or live protection loop; missing quotes never manufacture exits.
- **Corruption refusal:** missing journal rows, altered entries/results, invalid source identity, head/chain mismatches, unknown schema or corrupt existing SQLite freeze/refuse rather than initialise a blank workspace or choose an older snapshot. A source upgrade does not silently rewrite old workspaces.
- **Writer exclusion:** a process-held nonblocking Linux `flock` beside the database refuses a second service writer. The lock-file's existence is not the lock; process death releases the held lock. There is deliberately no untested Windows locking fallback.
- **Retained datasets:** up to 16 distinct synthetic workspaces may be created explicitly. Starting another dataset does not delete or reset the former one. The Experiments view can reopen retained workspaces and export a verified command journal.
- **Archive isolation:** saved-experiment replay is now read-only inspection. Its old Paper-request state cannot replace the active workspace or enable controls. A visible Return to active workspace action reads the durable state again.

## Storage and bounds

Source: `Backend/app/paper_workspace.py`; API integration: `Backend/app/paper_system.py`; browser client: `Frontend/PaperSystem/src/workspace-client.js`.

The version-1 SQLite journal stores immutable entries containing identity, revision, prior digest, request and complete native replay result. A separately updated head row anchors the expected sequence and digest in the same database transaction. Reads check the whole bounded chain and compare the native-rebuilt head result. A failed transaction rolls back; an ambiguous lost reply is resolved with the same request key, not a new command.

Limits are explicit: 16 workspaces, 64 user commands per workspace, up to eight actions per command request, 64 service-recovery restarts and 1,800 supplied seconds. Native replay accepts at most 128 actions to accommodate the separate user/recovery budgets; public stateless evaluation retains its original 64-action bound. Saved-experiment import/replay accepts up to 128 actions so recovered workspaces can be archived. Five positions, 32 intent/trade rows and 512 native events remain unchanged.

At a journal/recovery budget limit the workspace refuses further writes rather than erasing history or resetting counters. At the finite experiment command/time limit, further tape advancement is unavailable; this is a bounded simulation, not an indefinitely running management service. API memory/process/time bounds and strict same-origin JSON validation remain in force.

**Trust limits:** hashes and a head in the same SQLite database detect covered local corruption; they do not authenticate the history against an attacker, prove an independently trusted anti-rollback floor, detect replacement/deletion of the entire database, or constitute Windows/MT5 power-loss evidence. This is an anonymous synthetic-only service, not the authenticated production bridge. Native TFCP1/TFLS1/TFAL1/TFAH1 storage and emergency account management remain separate requirements. No broker acknowledgement, day proof, volume, cost or stop is inferred from these records.

## Verification executed

| Verification | Result |
|---|---:|
| New workspace API/state/recovery tests | **40 passed** |
| Deliberate executable Python safety mutations | **8/8 detected** |
| Paper browser/input unit tests | **10 passed** |
| Chromium end-to-end flows, including original five | **10 passed** |
| React production build | Passed |
| Full Backend regression | **324 passed**, two dependency deprecation warnings |
| Preserved offline suites | **986 passed / 23 suites** |
| Protected scaffold static guards | **5 passed** |
| Full regression script checkers | **15 passed** |
| Existing preview/replay JavaScript suites | **15 + 4 passed** |
| Integrated native-source baseline | **64 assertions passed; 8/8 compiling mutations detected** |

The new API tests exercise idempotency, payload/key conflicts, stale and concurrent tabs, corruption/gaps/tail deletion, source mismatch, schema/origin/identity refusal, writer exclusion, no acknowledgement on save failure, budgets/capacity, drawdown and unresolved/fault/day retention. Two **actual host-process death** cases terminate before commit and after commit/before reply; new processes recover without duplicated exposure or restored Paper mode. These are Linux host-process observations, not MT5 or power-loss evidence.

Mutation checks alter cold-recovery mode, revision enforcement, key/payload matching, head digest, writer lock, command capacity, old-state receipt handling and rollback. Each altered Python module compiles and executes; import/syntax failures are not counted as detections. The regression runner includes this checker.

The ten real-browser flows cover original decisions/Off/restart/uncertainty/archive/mobile/outage behavior plus refresh persistence, lost-reply idempotency, stale tabs/read-only archive, no automatic resend after reload, retained datasets and journal download. Updated desktop/mobile screenshots were inspected.

The running Uvicorn preview was also stopped and restarted against the **same** database. One exposed workspace and one unresolved workspace retained their facts, returned Off/deselected with incremented context, and rejected duplicate effects through current-state duplicate receipts. Preview storage contains supplied fiction only. Earlier preview archives were preserved separately, not migrated or overwritten.

Preservation checks: all **18** frozen deliverable digests, **19** tracked baseline native headers,
the protected scaffold and three supplied handoff payloads are unchanged against `7969d20`. **592**
relative Markdown file links resolve; whitespace checks pass.

## Developer reproduction, not an owner task

The workspace is opt-in with `--workspace`. In the already provisioned Linux developer environment, build the kernel/frontend using the [integrated Paper guide](IntegratedPaperChecks.md), then start the loopback service with:

```sh
PYTHONPATH=Backend python3.13 -m app.paper_system --kernel .paper-build/paper-kernel --archive LocalData/PaperSystem/experiments.sqlite3 --workspace LocalData/PaperSystem/workspaces.sqlite3
```

Use separate commands for verification:

```sh
python3.13 -B EA/Tests/run_offline_checks.py
```

```sh
npm --prefix Frontend run test:paper
```

```sh
npm --prefix Frontend run test:paper-browser
```

The browser runner uses a temporary database and kernel, not preview/owner data. Dependencies, generated executables/builds/screenshots, SQLite and lock files are not committed. No Windows installation or launcher is claimed tested. No new operator command or installation is requested.

## Remaining full-system work and gates

The qualified H1/M5/M3/M1 intelligence/validation stack, broker contract-aware native execution/protection, verified broker-day/cash-flow handling, durable native lifecycle with trusted floors and authenticated history, production authentication/command telemetry bridge, Windows packaging and staged validation remain. Safe source work is not described as wholly blocked on the owner.

The protected `TickframeFoundation.mq5` remains unchanged and non-runnable (`INIT_FAILED`, empty tick). No terminal read, collector, probe, `.ex5` execution, broker order, live funding, purchase, migration, deployment, GitHub push, risk-setting change or stage sign-off occurred. T0–T2/T7, D-007 and demo G1/G2/G3 remain unchanged. Synthetic workspaces must not be promoted into broker/account authority.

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
