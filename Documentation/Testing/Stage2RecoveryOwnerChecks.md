# Native Stage 2 recovery owner — safety contract and acceptance plan

## Baseline and scope, recorded before implementation

Repository `/home/user/UltraShortTermTradingSystem`, branch `main`, clean HEAD
`af9efc9dd67f7a78f040b10be399308faad68dbc`. Both attached review/directive files and the
current master, project record, architecture, status, handoff, checklist, operator gates and
native durable lifecycle/audit/history source and tests were inspected before editing.
No old archive, patch or snapshot is being restored. Completed Paper features are not targets.

The next coherent native slice is a **single bounded non-sending recovery transaction owner**
that makes trusted-root reservation and genesis-to-prefix history verification mandatory for
its actual lifecycle operations. Existing lower-level codecs/adapters/owners remain intact.
The new owner will not be wired to the EA scaffold or the Paper kernel.

## Trust boundary — deliberately not invented

A local checksum, file name, readback or caller's `verified=true` is not an independent root.
The native coordinator will require an injected authority interface providing exclusive leases,
atomic compare-and-reserve/commit, durable spent generation/context/ID/checkpoint floors and exact
canonical expected snapshot/history payloads independent of the mutable data namespace.
Its default implementation must refuse every request. No real credential or authority will be
provisioned, no ad-hoc cryptography introduced and no protection against deletion/rollback of
**all** local witnesses claimed. A concrete authenticated Windows authority remains a production
integration dependency; tests supply a clearly labelled independent fixture authority.

## Required ordering and invariants

1. Acquire an exact scoped authority lease; no file scan, latest guess or implicit genesis.
2. Validate authority-selected exact files and every acknowledged historical event **before**
   cold recovery can publish/write a new state, including when the recovered queue is empty.
3. Derive a bounded supported candidate from existing native lifecycle functions, never accept
   caller-edited lifecycle state as an operation. Retain all faults/daily facts/IDs/proposals.
4. Persist and independently read back an exact authority reservation (including full candidate
   identity and spent floors) **before** any local snapshot/log/index publication.
5. Use existing exact-source save and indexed-drain functions. Mandatory order for drain is
   reservation → event → index → queue-removal snapshot → authority commit/readback → output ack.
6. Verify exact published snapshot/history and the entire prefix before committing authority.
   No accepted decision/ack/diagnostic valid snapshot before the final authority readback.
7. Any lease/root/storage/history ambiguity freezes that instance; no automatic retry, fallback,
   reset, witness deletion, fault clear or pending-generation reuse. A failed reserve can itself
   be ambiguous. Known rollback never becomes an acknowledgement.
8. Explicit recovery may seal only an exactly fully published reserved pair and full event prefix;
   it must not invent/write missing local files or return a ready lifecycle/old acknowledgement.
   A separate cold open must reserve a strictly new context before further operations.
9. Management **eligibility** remains independent of entry/logging/root availability. This is not
   an actual position-management/protection loop or permission to touch any broker position.
10. Retain the Off-only boundary until proof/authorization transitions are actually implemented;
    do not expose mode/live/Paper-enable setters merely to claim a full lifecycle owner.

## Backup/retention boundary

Add exact-current-prefix backup verification against the same independent authority reference.
Verify all original event payloads, scope/configuration, snapshot/history generations and floors;
reject stale/partial/mixed prefixes without restoring state or clearing a fault. The existing
64-event history stays bounded, with no deletion/eviction/reset or unauthenticated new segment.
Authenticated segment rollover, encrypted backup custody and physical restore approval are separate
production work, not silently supplied by checksums or a fixture authority.

## Acceptance evidence to execute

- Exact `.mqh` source compiled through the existing portable C++ shim/UBSan, including the real
  lifecycle/snapshot/file/audit/history modules, not a duplicate Python reducer.
- Negative cases for every root/lease/floor/scope/revision/payload/history refusal and all supported
  operations; acknowledgement output zero and published/retained facts preserved on failure.
- Compiling, executed semantic mutations that must fail assertions; compile/import failure is not
  mutation detection. Preserve every existing test and source guard.
- New-process reservation/publication/root-commit/reply-loss windows using a separately persisted
  fixture authority and existing confined host file API. Missing/partial generations stay blocked.
- Deleted/changed historical records and index/root edits must refuse through the **new owner**,
  including empty queues and ordinary reads/management operations, not just a standalone verifier.
- Backup exact-prefix, old-generation/mixed-scope/deletion/rewrite/capacity and no-eviction cases.
- Relevant regressions, full offline runner, Backend and existing frontend checks where available;
  precise commands, counts, warnings and exit codes recorded after execution.
- Frozen deliverables, protected scaffold, existing Paper source/runtime datasets and prior native
  modules preserved. Local commit only, no remote push.

Evidence will be labelled portable/Linux/offline. Stage 2 remains unsigned without native evidence;
T0–T2/T7, D-007, broker recording restrictions and G1/G2/G3 remain unchanged. No terminal/collector/
probe/order/network/EX5/EA attachment, risk-policy change, operator-task change or new owner action.

## Results

### Implemented boundary

Two new headers, with all **22 pre-existing `.mqh` headers unchanged**:

- `EA/Include/USTS/Recovery/UstsRecoveryAuthority.mqh`: bounded canonical root,
  exact current/reserved snapshot and history bytes, revision plus generation/context/intent-ID/
  checkpoint floors, strict committed/pending operation invariants, and a default-refusing virtual
  authority contract. No genesis/provision/reset method. The provider must retain its roots outside
  the mutable namespace and establish their provenance itself; the coordinator cannot authenticate
  a dishonest implementation. Exact byte equality replaces no authentication mechanism.
- `EA/Include/USTS/Recovery/UstsRecoveryOwner.mqh`: private owned state; mandatory acquire/readback;
  full local pair/prefix verification before cold open and every state operation; independent durable
  reserve/readback before writing; existing adapters and indexed drain; exact full-prefix verification
  before authority commit/readback and output publication. No generic candidate-state setter.

Supported transitions are **Off-only** cold open/context allocation; management proposal bookkeeping;
receipt bookkeeping (not settlement); verified/unverified/conflicting **simulated** outcomes; structured
queue append; explicitly healthy drained audit rebind; ordered indexed drain; exact backup-prefix
verification; and explicit seal-only resolution of a fully published pending pair. These are native
source interfaces, not an installed account lifecycle or actual protection loop. Context mismatch,
unknown/unprotected recovery facts and sticky faults remain blocking; no proof is forged to clear them.
The checkpoint floor and retained daily facts are preserved/verified, not advanced from broker facts.

Each successful ordinary transition spends one snapshot generation and two authority revisions
(reserve/commit); cold open also spends exactly one new recovery context. Drain spends an index
version and records its exact oldest event in the reservation. A root pending after an uncertain
call is never a normal startup fallback. Explicit `RecoverPublished` accepts only already present,
exact, fully verified final files; it writes no missing data and returns `SEALED_ONLY`, not a ready
owner or replayed acknowledgement. A new separately opened owner spends another context. Incomplete
publication remains frozen for independently approved future recovery work, not automatic repair.

`VerifyBackup` checks the **current** exact snapshot/index and all counted canonical event bytes
against the authority-selected prefix and original files. It neither copies/restores files nor
advances/clears anything. History capacity is still 64 from sequence one. At capacity the next
persisted event remains queued and draining freezes without reservation, eviction, reset or ack.
`MayDeleteHistory` always refuses. Segmented authenticated rollover and custody are **not implemented**.

No source was integrated into `TickframeFoundation.mq5`, the Python API, Paper kernel or UI. Existing
low-level adapters remain callable trusted primitives; their old unindexed drain is not removed, but
**there is no route to it through the new owner's public API**. Do not claim that all conceivable
native callers are globally forced through this owner, or that a production owner is installed.

### Fresh execution evidence

Run from the repository root unless indicated; all successful native compilation used g++ C++17,
`-Wall -Wextra -Werror -pedantic`, UBSan with no sanitizer recovery, the existing harmless
unused-parameter exemption, 45-second compile / 10-second executable limits. No compile-only `.mq5`
probe was compiled in MetaEditor or executed. The source guard explicitly allowlists directives and
calls in both new headers and their empty `OnStart` type-check probe; it imports the unchanged guards
for the real underlying source, not a duplicate reducer.

| Command | Actual result | Exit |
|---|---|---|
| `python3.13 -B EA/Tests/Stage2RecoveryOwner/check_recovery_owner.py` | **207 assertions, zero failures; 17/17 semantic mutations; drain normal + 8 death/reply-loss windows; restart normal + 5 windows** | 0 |
| `python3.13 -B EA/Tests/run_offline_checks.py` | **986 offline unit tests / 23 suites; 5 scaffold guards; 21 script checkers; 528 Backend tests**; includes new owner and every old native/Paper mutation checker | 0 |
| `cd Frontend && npm run test:paper` | **25 JavaScript tests passed** | 0 |
| `cd Frontend && npm run build:paper` | **Not available**: `vite: not found`; no build produced in this continuation | 127 |
| `cd Frontend && npm run test:paper-browser` | **Not available**: `playwright: not found`; no browser flows executed in this continuation | 127 |
| `sha256sum -c LocalData/DELIVERABLE-DIGESTS.sha256` | **18/18 frozen deliverables matched** | 0 |
| Exact `git show af9efc9:<path>` byte comparisons | **22 prior native headers**, their 8 tracked placeholder files and protected scaffold matched; all tracked Backend/Frontend/LocalData unchanged | 0 |

The full runner took approximately **389.5 seconds** and finished normally. Its Backend phase
reported **528 passed, 2 warnings in 52.44s**: OpenTelemetry `_logs` deprecation and Starlette's
`httpx` TestClient deprecation. No new test timeout or dependency installation. Frontend dependency
folders are absent in this workspace snapshot. No registry/network request was made to restore them;
the prior committed build/browser passes remain **historical**, not fresh verification here.

Full logs retained outside the repository under `/home/user/paper-runtime/`:
`recovery-owner-final.log`, `recovery-owner-full-final.log`, `recovery-owner-js-final.log`,
`recovery-owner-build-final.log`, `recovery-owner-browser-final.log` and
`recovery-owner-review-final.log`. They contain actual output, including missing-tool errors.

### What the tests establish

`EA/Tests/Stage2RecoveryOwner/owner_checks.cpp` executes the real joined headers using the existing
memory file shim and a separately held **test-only** authority object. It tests default provider
refusal before file IO, mandatory exact roots/floors/scope/environment/configuration/revision,
exclusive scoped lease, committed-before-decision management/receipt/simulated outcomes, retained
unresolved requests/outcomes/daily locks/pending storage/faults, stale audit contexts, healthy versus
faulted rebind, empty drain and capacity, exact/missing/modified/old/reordered backup inputs, deleted
acknowledged history through all eight state-reading/operation paths, cold mutation/deletion/partial/
index refusal before recovery writes, running root rollback, reserve/commit/readback ambiguity,
closed handles, and management eligibility independent of root/storage/entry authority.

Seventeen mutants **each compiled and executed**, exited one and printed a failed intended assertion:
inconsistent generation floor, ignored context/ID/checkpoint floor or revision, skipped mandatory
prefix checks, skipped reservation, ignored uncertain reservation, skipped root commit, ignored
uncertain commit, early management decision, early drain ack, ignored backup snapshot/record bytes,
permitted eviction, management tied to ready state, and a seal-only owner incorrectly made ready.
Compile/setup failures are not counted. Earlier development runs exposed a warning in fixture
formatting, an incorrect test expectation that a retained lifecycle fault could rebind, and an
insufficient standalone invariant assertion masked by later cold-floor checks. The tests/fixtures
were corrected; the retained fault and floor protections were **not** weakened. A later host-hook
formatting warning was fixed before the successful final runs.

The process fixture persists its root separately from the confined mutable files using a test-only
POSIX file lock, replace+file/directory sync and exact root serialization. That is **not authenticated
root storage** and does not resist rollback/deletion of the fixture root itself. All host processes
are disposable; no actual Paper runtime database is opened by this new suite.

| Death point | Drain fixture outcome | Restart fixture outcome |
|---|---|---|
| 0: normal return | Exact root committed, output ack 1 | Context 3 committed |
| 1: after authority reservation | Pending spent generation 5; missing pair refuses seal/open | Pending generation 4/context 3; refuses seal/open |
| 2: after event publication | Pending; no index/snapshot reconstruction | Not used |
| 3: before index move | Partial index quarantined; no fallback | Not used |
| 4: after index publication | Pending; missing snapshot refuses seal/open | Not used |
| 5: before snapshot move | Partial snapshot quarantined; no fallback | Partial snapshot quarantined; no fallback |
| 6: after snapshot publication | Explicit seal succeeds with **no local writes**, owner not ready | Same; separate cold open spends context 4 |
| 8: after authority commit | New process accepts committed exact prefix, never reissues old ack | New process spends context 4 |
| 9: after result / lost response | Same committed-prefix behavior | New process spends context 4 |

The suite runs **15 process scenarios**: two normal plus 13 induced death/reply-loss cases. Spent
root generation/context/ID/revision values are checked in fresh processes. Incomplete publication
refuses normal open without changing data. Fully published resolution writes only the authority;
old original snapshots stay exact. Completed drain cases finish to an empty queue, then delete an
acknowledged first event: a fresh ordinary open refuses **before any snapshot or root write**.
These are Linux process-death tests, not sudden power loss, MT5, Windows or broker observations.

### Priority closure and remaining work — no false completion

- **A, recovery authority: partial.** Coordinator now owns deterministic candidate allocation,
  mandatory independent reservations, monotonic spent floors, readback and rollback refusal relative
  to the retained root. A real authenticated provider, approved genesis provisioning, independently
  retained anti-rollback witness/key custody and Windows persistence/lease qualification are **open**.
  No caller boolean or same-store checksum is claimed to supply them. Default operation is refusal.
- **B, mandatory history: implemented within this new bounded owner.** Full genesis-prefix validation
  is in cold open, ordinary operations, backup checks, publication and explicit pending resolution;
  commit-before-output ordering and exact death tests are present. It is not yet an installed EA path.
- **C, archive: partial.** Exact current-prefix backup verification and no-deletion/capacity refusal
  are executable contracts. Authenticated segment-root chaining, rollover, retention approval,
  backup custody and restore approval/implementation remain **open**. No sequence reset/eviction.
- **D, full lifecycle: partial.** Listed non-sending transitions are integrated, but **Off-only** remains
  intentional. No native arming, connected/reconciled proof owner, broker checkpoint/day/cash update,
  terminal ingestion, unprotected-position protection loop or production execution owner is supplied.
  Independent management eligibility is not actual account protection. These require further work.

Next safe source work is the explicit supplied-proof lifecycle/reconciliation owner and authenticated
segment contracts, without mutating current data or treating an arbitrary `true` as provenance.
No new operator action is requested. Stage 1/2/5/6 remain unsigned. The full product is **unfinished**;
T0–T2/T7, D-007, 10/40/70% ceilings, 40% daily peak drawdown, 16× start target, five-position default,
ten instruments, one selected new-entry instrument with independent management, and G1/G2/G3 are
unchanged. No terminal/account/quote read, recurring collector/probe, order/position/pending-order
change, EX5 execution/attachment, account login/credential, funding/purchase, remote push, risk-policy
change or production deployment occurred. No old ZIP was applied; completed Paper features preserved.

Final documentation/preservation review: **552 relative README/Documentation Markdown links resolved,
zero broken file targets** (anchors not separately validated); `git diff --check` exit zero. New
source/checker SHA-256 values and the 18 individual frozen matches are in
`recovery-owner-review-final.log`. No executable source changed after the successful full regression.
