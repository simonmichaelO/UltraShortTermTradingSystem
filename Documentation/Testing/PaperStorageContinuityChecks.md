# Paper storage continuity in the working application

## Scope and delivered correction

This continuation hardens the **existing durable workspace and saved-experiment archive**, behind the current API/access boundary and React workbench. It does not introduce a disconnected persistence lab or replace the native Paper reducer. Baseline: local commit `8d4fbd4`.

Review found real gaps in the previous implementation:

- A runtime SQLite connection could create a missing workspace database; schema queries then failed, but an empty file was already present. A later startup could no longer distinguish that file from a failed initialization.
- The archive used `CREATE TABLE IF NOT EXISTS`, so a missing archive table could silently be recreated. It had no equivalent process-held exclusive writer lease.
- `with sqlite3.connect(...)` commits/rolls back a connection but does **not** close it; archive operations could leave connections for garbage collection.
- The live service had no independent in-memory committed registry/inventory reference. Same-file rollback/deletion of previously acknowledged records could be accepted if the remaining history was internally consistent.

These paths are now changed in the actual Paper stores. There is no schema migration, destructive reset, archive eviction, native source change, new risk rule or production stage approval.

## Current behavior

| Case | Application behavior |
|---|---|
| First explicit use of an unused store path | Reserve a new owner-only regular file exclusively; create the **unchanged** original schema in a transaction. Keep a sibling `.writer.lock` witness. |
| Existing database | Validate exact table/column/unique-index contract, allowed objects, version and SQLite quick check; do not run repair/create statements. Archive remains version 0; workspace remains version 1. |
| Database absent with a retained writer witness | Refuse startup instead of creating another empty database. An interrupted first initialization remains a refusal, not permission to repair it automatically. |
| Runtime open | SQLite URI `mode=rw`, never runtime create mode. A separate pinned descriptor preserves the original inode while the service runs. |
| Database/lease removed or replaced | Verify path/device/inode and retained descriptor identity before operations and around commit; latch the affected store frozen. Even a byte-identical replacement is not silently accepted. |
| Aliased/special files | Refuse symlink/non-directory ancestors, symlink/hardlink/FIFO database or witness, and symlink/hardlink/special SQLite sidecars. Existing ancestors are checked **before** creating missing child directories. |
| Writer concurrency | Per-store process-held POSIX `flock` and serialized in-process transactions; a second service cannot open the same archive/workspace as another writer. |
| Existing registry/inventory changes | Compare the entire committed workspace-head registry or archive-row digest inventory with the service's last successful commit. Unexpected edits, deletion and same-inode rollback freeze the affected store. Floors advance **only after** successful commit and final identity verification. |
| Known pre-commit refusal | Roll back; no success receipt. A successful rollback of an injected operation failure does not falsely claim the request applied or needlessly erase the last valid snapshot. |
| Commit/rollback outcome unknown | Freeze the affected store. A 503 is **not** proof the transaction never committed. Preserve the request and reconcile through explicit service recovery, not a new command key. |
| File restored during the same service instance | Does not clear the latched fault or trigger any command. No HTTP reset/repair/restore endpoint exists. |
| Healthy archive reopen | Same schema and byte-exact rows; no re-seeding or migration. |
| Healthy workspace cold reopen | Existing verified native replay/restart semantics remain: commit one recovery row, retain exposure/latches/unresolved references, request Off and deselect. It does not re-arm entries. |
| Source-incompatible dataset | Remains individually frozen/preserved, distinct from whole-store file/schema continuity failure. A healthy store may contain older frozen datasets. |

All connections are explicitly closed in `finally`; writer leases and pinned descriptors close on normal lifespan exit, including failed startup cleanup. The two stores remain independent: archive failure alone does not disable a still-healthy native workspace. A workspace storage failure does not claim that an independent EA flattened, stopped protecting positions or lost broker exposure. The protected non-runnable EA scaffold is untouched.

This is **POSIX/Linux supplied-fiction persistence evidence**, not a claim of qualified Windows file custody or broker-account recovery.

## API and dashboard integration

`GET /api/paper/storage` is inside the existing protected Paper namespace. Secured mode requires the cookie session just like config/workspace/archive reads; it is not a public credential or maintenance endpoint. The explicit no-credential public-fiction preview exposes only synthetic status.

Each store reports `disabled`, `verified` or `frozen`, with bounded record/frozen-dataset counts when verified. This means **current file/schema/registry checks**, not full replay of every dataset, a backup or authenticated anti-rollback. No file paths, SQL errors, credentials or stored command payloads are returned in the status response. It changes no application command, entry mode, revision, request key or authority. SQLite may perform its ordinary journal recovery/locking while opening an interrupted transaction; “read-only check” refers to application behavior, not an immutable forensic disk acquisition.

The dashboard has a storage-continuity panel, an initial check and an explicit **Check storage continuity** button. No polling/retry loop is added. The panel remains available when no active snapshot can load, explains that an earlier request might have committed and distinguishes a store failure from an individually frozen dataset. A workspace-store refusal or unavailable status locks state-changing workbench controls. Refreshing the panel cannot repair a store, clear a retained pending command, create a dataset, retry commands or enable Paper.

Structured 503 storage errors preserve their store scope in the browser transport; they are not mistaken for a login/OTP error. Existing workspace request bytes remain in local storage. A failed mutation leaves the last valid snapshot visible; a browser reload reads its saved workspace identity and never switches silently to stateless evaluation or a new dataset. If the workspace cannot load, the UI reports that it is unavailable; it does not invent a current snapshot. The separately confirmed new-dataset control is disabled when whole-store continuity is unavailable. An explicit exact-request retry still refuses while the store is latched, using the original bytes—not a new idempotency key.

The status panel is a last-check observation. A healthy check is not a lease for a future write; the server repeats its own continuity checks for the actual operation.

## Executed checks

| Evidence | Final result |
|---|---|
| New storage API/native/file/process tests | **62 passed** |
| Additional cold bad-head preservation test | **1 passed** |
| New executable Python storage mutations | **10/10 detected** |
| Existing executable workspace/access mutations | **8/8 and 9/9 retained** |
| Full Backend regression | **528 passed**, two dependency deprecation warnings |
| Offline unit suites / protected scaffold guards | **986 in 23 suites / 5 passed** |
| Script checkers | **20 passed** |
| Paper JavaScript unit tests | **25 passed**, including four new storage tests |
| Chromium | **20 passed**: 14 prior application + 2 day + 3 access + 1 new destructive-file flow |
| Production frontend build | **Passed** |

The new integration suite uses real temporary SQLite databases, actual fixed native-source kernel execution, real file replacement/rename/truncation, same-inode SQLite backup rollback, aliased/special files, registry/schema edits, an independent process attempting a second archive writer, injected before/after commit uncertainty, explicit descriptor-count checks, and real process death around archive commit. Existing real process-death workspace recovery checks still pass. No network data, MT5, broker terminal or actual credentials are involved.

The archive process-death tests deliberately terminate a **disposable fixture process** before/after its SQLite commit. Reopening verifies rollback versus retained committed data without inventing an acknowledgement; they do not prove power-loss durability, filesystem/Windows behavior, an actual broker restore or application-visible archive-save idempotency. Archive saves are immutable records but do not have the workspace's command nonce contract; a lost archive-save response must not be advertised as deduplicated command execution.

Ten isolated mutated Python modules compile and execute before failing assertions: missing-store witness admission, database inode/descriptor pin, writer-witness identity, sticky fault, workspace registry floor, archive inventory floor, exact schema objects, workspace and archive uncertain-commit latches, and the independent runtime no-create SQLite open. Syntax/import/setup failures do not count. The existing head-digest mutation test was moved to a **cold malformed-head preservation** case: the new running floor correctly masked its previous in-process corruption case. The new case also asserts that no recovery row was committed before refusal, rather than merely checking a later 503.

The prior archive reopen test now closes its first service before reopening, matching the new explicit single-writer contract. A separate process test proves exclusion. Existing tamper-refusal evidence is stronger: a live archive edit now yields a latched storage 503, rather than only a per-record integrity 409. Cold source/replay mismatch remains distinct from a valid record being changed during an active service.

The new browser flow removes real disposable archive/workspace files through an isolated loopback-only test fixture. It proves an archive fault leaves workspace commands usable; a workspace fault denies an entry-bearing request; exact request bytes survive; putting files back does not clear the live latch; a mobile reload produces **zero Paper POSTs**; the separate-dataset control is disabled; and a later explicit retry uses the exact original body and still refuses. Desktop and 390-pixel mobile failure screenshots were inspected. The fixture's file-damage endpoint lives only in `Backend/tests/serve_paper_storage_browser.py`, never in the production app/CLI. No real preview database was damaged for a test.

Initial browser test failures were test-harness issues: the initial health read preceded empty-workspace creation, so the test now explicitly refreshes before asserting the record count; fixture POSTs also needed the same Origin header enforced for every other mutation. The production origin policy was **not weakened**. Additional source review found that a bad SQLite header could fail before schema validation; that path now latches too, even when the old bytes are subsequently put back. The complete regression was rerun after these changes.

Developer reproduction, from repository root in the provisioned Linux environment:

```sh
python3.13 -B EA/Tests/run_offline_checks.py
```

```sh
npm --prefix Frontend run build:paper
```

```sh
npm --prefix Frontend run test:paper
```

```sh
npm --prefix Frontend run test:paper-browser
```

These are developer tests, **not new tasks for the owner**.

## Preserved runtime and source

All **22 prior native `.mqh` headers and `TickframeFoundation.mq5`** are byte-exact against `8d4fbd4`. All **18 frozen deliverable hashes pass**. **546 relative README/Documentation Markdown file links resolve, zero broken**, and whitespace checks pass. No native kernel input/source format changed. The hosted preview was restarted on the same exact `paper-kernel-day-final` digest, same archive and same workspace SQLite paths.

The actual-preview smoke retained **six** datasets: **one compatible** recovered Off/deselected and **five previously frozen** remained frozen. All **62 pre-restart journal rows** retain their exact entry/digest bytes; just **one normal recovery row** was added. The existing archive had zero saved records and remained byte-exact. Storage health reports six workspaces/five individually frozen and an available empty archive. There was no new source freeze, schema/data migration, replacement, deletion, seeding or automatic request resend.

The preview still explicitly reports **PUBLIC FICTION PREVIEW**, no configured operator and no broker capability. It is not an authenticated deployment. Real operator credentials remain only for an eventual approved owner-machine setup; none are needed here.

## Important remaining limits

- **Not trusted anti-rollback:** the running head/inventory floors exist only in process memory. A self-consistent cold whole-store rollback is not detected. A same-owner attacker or compromised OS can defeat advisory locks, race path checks or alter the process. Inode checks are not cryptographic account authority.
- **Not a magic lost-data detector:** if both a database and every witness/reference are deleted before a cold start, an unused path is indistinguishable from lost history. Trusted out-of-band provisioning/manifests and operational recovery remain required before production. Do not delete a witness or use another path to “fix” missing storage.
- **No restore approval/workflow:** no repair/reset/migration/automatic snapshot replacement endpoint was introduced. Merely restarting is not proof a disputed store is trustworthy. Backup custody, authenticated restore validation, key rotation, recovery procedures and operator permissions remain open.
- **No native account persistence integration:** this is still the supplied-fiction workspace/archive coordinator. Windows ACL/locking/fsync/crash behavior, actual independent EA durability/audit/reconciliation, native command authentication and broker state joining remain separate production requirements.
- **No performance sign-off:** quick checks/replay and serialized bounded stores are not measured production throughput/latency guarantees.

The full MT5 product remains unfinished. Risk ceilings remain ceilings, not sizing targets; the deferred capital policy, production ownership/protection/recovery/day evidence, qualified strategies, authenticated bridge, packaging and staged native/demo validation are still open. No stage/risk/policy change, terminal/account read, collector/probe, broker send/order, `.ex5` execution, real funding, purchase, deployment or GitHub push occurred. T0–T2/T7, D-007 and G1/G2/G3 remain unchanged.
