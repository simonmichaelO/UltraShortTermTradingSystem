# Native rooted archive segments — contract before implementation

## Baseline

Continue clean local `main` `8967d25031bcb2385bce527a0afe6b19ffeeff84` without ZIP/reset or
changes to completed Paper application/data or protected EA. Existing native tests remain required.

## Scope and trust contract

Implement immutable materialisation of **four segments of sixteen acknowledged events**, covering
at most the existing 64-event genesis prefix. Add a bounded canonical segment format and catalogue,
with scope/environment/configuration, ordinal/implicit exact sequence range and predecessor checksum.
Checksums are local corruption/link checks, **not authentication**. Exact entire catalogue payloads
and their committed/pending floor must be retained by the existing independent root-authority
contract. Default providers still refuse; test providers are not authenticated production custody.
No custom signing, invented credentials, same-store authentication claim or caller-true provenance.

Extend the existing source-only root contract explicitly: current/reserved archive catalogue bytes
and a spent catalogue-generation floor. Missing fields/canonical genesis/files refuse; there is no
legacy-empty fallback or data migration. This root has no installed production provider/runtime store.
Tests provision explicit empty catalogue genesis; production provisioning remains gated/unimplemented.
Existing TFLS/TFCP/TFAH/event formats and original native helpers remain unchanged.

## Required operation ordering and invariants

- Integrate archive validation into the **actual recovery owner** root load, including startup,
  empty-queue reads, Paper proof/proposal, checkpoint update, drain and pending-pair resolution.
  Exact authority-selected catalogue plus every sealed segment must exist without partial aliases,
  match canonical payloads, cover an exact prefix of the acknowledged full history and preserve links.
- `ArchiveNextSegment` derives the next sixteen rows only from the already verified acknowledged
  history; no caller payload/provenance/retention boolean. Refuse incomplete groups or more than four
  groups. Prefix segments cannot change. No event acknowledgement, queue removal or history reset.
- Spend candidate snapshot generation and catalogue floor in an independently durable root
  reservation/readback **before** local writes. Publish/read back immutable segment → new catalogue
  → unchanged-safe-state snapshot → final full verification → authority commit/readback → result.
  Failed or uncertain write/reserve/root call freezes; no retry/fallback/path scan/overwrite/repair.
- Root validation rejects archive changes in non-archive operations, regressing floors, altered
  archived rows, scope/configuration changes, gaps, reordered/missing predecessors, old prefixes and
  data-state changes hidden inside an archive-only transaction. Audit history remains mandatory too.
- Explicit seal-only recovery requires the exact fully published reserved archive/snapshot/history
  set; it must not recreate missing files, reissue an earlier result or restore ephemeral Paper mode.
- Backup verification requires exact current snapshot/history/records **and** current catalogue/all
  segments. It confers no restore, eviction or deletion permission. Retention always refuses deletion.
- Management eligibility remains independent; archive faults revoke entry intent but are not a
  position-protection loop. No terminal/quote/account reads, broker sends, orders/position changes,
  collectors, EX5, network request/dependency download, credentials, deployment or remote push.

## Explicit non-goals

This is bounded segment ownership/materialisation, **not active-history rollover**: all original
event files and the full genesis index remain required. The 64-event active limit stays fail-closed;
no arbitrary new genesis/segment reset. Larger segmented history, production authenticated providers,
Windows custody, backup copying/encryption/restore approval, retention duration enforcement and real
EA integration remain open. No production/native/demo stage sign-off or risk/mode-policy change.

## Acceptance evidence to execute

Exact guarded `.mqh` source through portable C++17/UBSan, full codec corruption/truncation and
resealed semantic invalidity tests, owner integration/exact-prefix/backup/capacity refusals, compiling
and executing semantic mutations with intended assertion failures, separate-process segment/catalogue/
snapshot/root reserve/commit/reply-loss windows, no-send guards, all existing owner/proof/native tests
and full available regressions. Keep missing frontend dependencies explicit and do not fetch them.
Update status, handoff, project record, architecture/checklist and this report; local commit only.

## Results

### Delivered source boundary

Added `EA/Include/USTS/Recovery/UstsArchiveSegments.mqh` and extended the **same**
`UstsRecoveryAuthority.mqh` / `UstsRecoveryOwner.mqh`. No new EA/runtime/collector, Python reducer,
Paper feature, SQLite schema or frontend behavior. Root/evidence providers still default to refusal.

- **TFAS1 segment:** exact scope/environment/configuration, ordinal 1..4, predecessor checksum,
  sixteen complete canonical audit-record payloads, checksum; exact implicit sequences
  `(ordinal-1)*16+1 .. ordinal*16`, monotone contexts/timestamps, bounded numeric/index fields.
- **TFAC1 catalogue:** scope/environment/configuration, count 0..4, length-framed canonical TFAS1
  payloads and outer checksum. Explicit count-zero genesis is mandatory, never inferred from absence.
  Earlier segments cannot change; cross-segment scope/config/context/time/sequence/link checks apply.
  Each object is bounded by 16,384 ASCII characters. No free-form filesystem path is accepted.
- **Root:** exact current/reserved catalogue text plus catalogue-generation floor (`count+1`), and
  explicit ARCHIVE operation. Non-archive operations must retain identical archive bytes. Archive
  operations must extend exactly one segment and leave the lifecycle/history unchanged apart from
  snapshot generation. Floor equality and exact canonical prefix binding are required, not guesses.
- **Files:** `tickframe_as_{scope}_{environment}_{config}_{ordinal}.seg` and
  `tickframe_ac_{scope}_{environment}_{config}_{count+1}.cat`, plus quarantined `.part` names.
  Exclusive non-overwriting publish, write/flush/close, exact partial/final readback; no deletion API.
  Every segment **and every catalogue prefix including genesis** is required. Prior catalogues are
  deterministically derived in memory from the independently retained exact full segment prefix and
  compared to their immutable files, never reconstructed on disk. Existing original event files and
  full TFAH1 history remain required independently.

This extends an **uninstalled source authority contract**, not a production store migration. Its
required fields and explicit genesis are intentionally incompatible with omitted archive metadata.
Test genesis factories/persisted fixture serializer were updated explicitly; no legacy-empty fallback
was added and no actual Paper data/kernel was changed. Previous owner tests remain 207 assertions;
proof tests remain 173, with only fixture setup extended to create the required genesis file. Original
source guards/checkers remain active, with finite allowlists/prefixes extended for the new source.

### Actual integrated transaction

`ArchiveNextSegment` revokes ephemeral Paper request/selection, verifies the root, full acknowledged
history and complete current archive, then derives the next sixteen **acknowledged** rows only. A
partial group or fifth segment refuses without a reservation/write/eviction. A valid transaction:

1. Reserve exact next snapshot/history/catalogue and spent floors independently; read back authority.
2. Verify old archive; write/flush/close/read/publish/read exact new immutable segment.
3. Write/flush/close/read/publish/read exact new catalogue; verify all catalogue prefixes/segments.
4. Persist an otherwise unchanged safe lifecycle snapshot at the next snapshot generation.
5. Verify exact reserved snapshot/history/catalogue, every original event and every segment/prefix.
6. Commit/read back authority; only then return `COMMITTED`.

Any uncertain outcome freezes the instance. Incomplete publication stays pending; no scan/latest
choice, overwrite, missing-file reconstruction, rollback to old prefix or automatic retry. Explicit
`RecoverPublished` can seal only the exact completely published reserved set, returns **SEALED_ONLY**,
not a ready owner or replayed result, and requires a new cold-open context for further work.

The mandatory root-load path now includes archives before accepting startup, ordinary reads,
management bookkeeping, receipts, simulated outcomes, queue append/rebind/drain, Paper proof/proposal,
checkpoint update, backup or further archive operation. Local Off cancellation and instrument
management **eligibility** remain independent; neither is actual broker-position protection.

`VerifyBackup` additionally requires exact current catalogue and all segment payloads, along with
its prior exact snapshot/history/original-record inputs. It verifies originals too; it does not copy,
encrypt, restore, rotate, evict or approve deletion. `MayDeleteHistory` still always refuses.

### Fresh execution evidence

Run from repository root, npm commands from `Frontend/`.

| Command | Actual result | Exit |
|---|---|---|
| `python3.13 -B EA/Tests/Stage2RecoveryOwner/check_archive_segments.py` | **2,138 assertions, zero failures; 18/18 compiled/executed semantic mutations; normal + 9 process-death/reply-loss windows; independent zlib golden bytes** | 0 |
| `python3.13 -B EA/Tests/run_offline_checks.py` | **986 offline units / 23 suites; 5 scaffold guards; 23 script checkers; 528 Backend tests** | 0 |
| `npm run test:paper` | **25 passed** | 0 |
| `npm run build:paper` | Unavailable: **vite not found**, no fresh build | 127 |
| `npm run test:paper-browser` | Unavailable: **playwright not found**, no browser flows ran | 127 |
| `sha256sum -c LocalData/DELIVERABLE-DIGESTS.sha256` | **18/18 frozen deliverables matched** | 0 |

Full runner completed in approximately **506.6 seconds**. Backend: **528 passed, 2 warnings in 50.47s**;
existing OpenTelemetry `_logs` and Starlette/httpx TestClient deprecations. No timeout or dependency
installation/network request. Earlier browser/build passes are historical, not substituted for the
missing-tool failures here. The prior owner/proof suites freshly passed **207/17** and **173/17**
assertions/mutations respectively with all their previous interruption cases. Workspace/access/
storage mutation checkers remain **8/8**, **9/9**, **10/10**. No prior assertion/mutation removed.

Exact guarded source compiles with the existing C++17/Wall/Wextra/Werror/pedantic/UBSan/no-recovery
shim, its harmless unused-parameter exemption, 45s compilation and 10s executable limits. No
MetaEditor compilation or execution of an `.mq5`/`.ex5` file. New suite is registered in full runner.
All evidence is portable/Linux/offline/supplied-fiction, not native Windows, power loss or broker proof.

Tests cover every segment/catalogue truncation and byte corruption, canonical roundtrip, valid numeric
outer-checksum mismatch, resealed malformed/overflow/noncanonical/semantic fields, framed lengths,
wrong scope/configuration, gaps/reordering/predecessor/context/time violations, consistent malicious
local rechain versus original history, immutable append, explicit/missing genesis, incomplete groups,
all four groups and fifth refusal, original events still required, exact/old/missing/reordered backup,
missing/changed/partial current or previous catalogue/segment, all ordinary owner paths, spent-floor/
operation/state mismatch, authority reserve/readback/commit ambiguity, open/short-write/write-error/
flush/open-error/publish/reply-loss/raced destination, candidate path occupancy, no retries and handles
closed. Archived 64 events do **not** permit acknowledging event 65 or clearing a fault.

Eighteen mutations each compile, execute, exit one and print intended failed assertions: skipped
segment/catalogue checksums, sequence, predecessor link or context boundary; rewritten prefix;
ignored original-history binding; bypassed owner archive verification; ignored exact file bytes or
partial quarantine; overwritten candidate partial; ignored flush failure; ignored archive floor;
hidden lifecycle change in archive operation; archive change in ordinary operation; ignored uncertain
seal; omitted backup catalogue identity or segment bytes. Compile/import/setup failures do not count.
Early development exposed a surviving outer-checksum mutant (other guards masked it), a mutant-only
unused-variable warning, and a flush mutant masked by later snapshot flush refusal. Added isolated
checksum/adapter assertions and a compiling semantics-preserving mutant form; no production guard
was weakened and final 18/18 is after successful compilation/execution only.

### Separate-process ordering and exact bytes

The existing independently persisted **fixture-only** POSIX authority is in a different disposable
directory from mutable files. It has locking/sync but is **not authenticated custody** and cannot
resist rollback/deletion of that fixture root itself. Preparation uses real exact-source event/index/
snapshot/genesis writers with 32 acknowledged synthetic events. After cold open, an archive reservation
spends **snapshot 5, context 3, archive floor 2, root revision 4 pending / 5 committed**.

| Point | New-process outcome |
|---|---|
| 0 normal | Segment/catalogue/snapshot/root committed before result |
| 1 after independent reserve | Missing local objects; normal open and explicit seal refuse |
| 2 before segment move | Segment partial quarantined; no repair |
| 3 after segment move | Missing catalogue/snapshot; no fallback |
| 4 before catalogue move | Catalogue partial quarantined |
| 5 after catalogue move | Missing snapshot; no reconstruction |
| 6 before snapshot move | Snapshot partial quarantined |
| 7 after snapshot move | Explicit seal-only succeeds **without local writes**, then separate cold open |
| 8 after authority commit | Cold recovery accepts exact committed facts, restores no Paper intent/result |
| 9 after returned result / lost response | Same; no automatic replay/retry |

Python independently constructs TFAS1 and TFAC1 bytes and computes zlib Adler-32; published/partial
objects match those golden bytes. Completed cases cold-open, append segment two without changing
segment one, then delete segment one while original event/index files remain healthy: a new process
refuses before any recovery snapshot/root write. Original genesis snapshot remains byte-exact.
These are ten scenarios (one normal + nine interruptions), not sudden-power-loss/Windows evidence.

Logs in `/home/user/paper-runtime/`: `archive-final.log`, `archive-full-final.log`,
`archive-js-final.log`, `archive-build-final.log`, `archive-browser-final.log`,
`archive-review-final.log`. The latter records source digests, exact preservation and link checks.

### Remaining scope — bounded archive ownership is not project completion

Priority C now has executable segment/catalogue ownership and exact-prefix backup contracts **within
this 64-event bound**, integrated into the recovery owner. It does **not** implement rollover beyond
64, active-prefix pruning/reset, a year of tick retention, production authenticated archive roots,
encrypted backup copying/custody/restore approval or deletion policy. Those cannot be replaced by
checksums, supplied booleans or an unauthenticated local witness. A real root/evidence provider,
approved genesis/keys/Windows custody, runtime integration, independent actual position protection,
broker day/cash reconciliation, command bridge, strategy/risk qualification and native staged evidence
remain open. Full product/Stage 2 remain **unfinished**; no stage/demo/live sign-off.

No owner task, risk/mode-policy or broker permission change. Ten instruments/one selected entry/
independent management, 10/40/70% ceilings, 40% peak drawdown, 16× day-start target, five-position
default, T0–T2/T7, D-007 and G1/G2/G3 unchanged. No terminal/account/quote collection, recurring
recording, collector/probe/order/position/pending mutation, EX5 execution/attachment, credentials/
login, funding/purchase, dependency download, external request, production deployment or remote push.
No reset/old ZIP; actual Paper source/data/kernel/preview were not changed or restarted. Local Git only.

Final review: **564 relative README/Documentation Markdown links resolved, zero broken file targets**
(anchors not separately validated); whitespace check exit zero. All 22 original headers, protected
scaffold, original 207/173 assertions and both prior 17-mutation definitions remain exact; only
explicit archive-genesis fixture setup/persistence changed. All 18 frozen digests matched. Source
hashes are in `archive-review-final.log`; no executable source changed after the full regression.
