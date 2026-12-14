# Native exact-root backup export — contract before implementation

## Baseline and scope

Continue clean local `main` `e11eb9e2dcf35304f511499f1326c7e4e5733cf9`. Preserve existing native
assertions/mutations, working Paper app/data/kernel, non-runnable EA, frozen deliverables and gates.
Implement a bounded immutable **derived export**, not a new authority provider or restore engine.

## Contract

1. Add a strict canonical committed-root export manifest containing exact snapshot/history/archive
   bytes, root identity/revision and all spent floors. Pending/reserved roots cannot be exported.
   Checksums detect corruption only; verification must use the independently retained current root,
   not the root claimed by a backup. No provider/key/credential is created; defaults still refuse.
2. Derive a finite object inventory from that root: current snapshot/history, every acknowledged
   original event, every archive catalogue prefix including genesis, and every sealed segment.
   Per-root scope/configuration/snapshot-generation names are generated, never caller paths. Bounds:
   at most 75 payload files + one manifest, original object limits and a 65,536-character manifest.
3. Integrate `ExportBackup` into the existing ready recovery owner. Revoke local Paper intent;
   verify current root/full original history/archive before copy; require an entirely unused target
   namespace (all final/partial names). Write/flush/close/readback/non-overwrite-publish/readback each
   canonical payload. Verify all payloads, then publish the completion manifest **last**. Verify the
   full completed export and the still-current original root/files again before returning a distinct
   BACKUP_EXPORTED result. No lifecycle COMMITTED/ack/result is reissued and no root floor advances:
   this is derivative output under the existing exclusive lease, not primary-state publication.
4. Ambiguous IO/root change, occupancy, partial files or mismatch freezes that instance; preserve
   primary files/root, no retry/overwrite/fallback/reset/repair/deletion or completion of a partial set.
   Restart does not automatically export or retry. Unused garbage outside the exact namespace is
   never scanned or adopted. Per-export bounds are not lifetime retention/quota approval.
5. Add a one-use diagnostic `VerifyRetainedBackupOnly`: acquire the independent exact current root
   and exclusive lease; verify full backup manifest/inventory solely against it; read back authority
   unchanged. It may verify after original data files are lost, but **never** loads/publishes a ready
   lifecycle, writes primary/root/backup files, advances contexts, restores mode/proofs or grants
   restore/deletion permission. It returns BACKUP_VERIFIED only, remains non-ready and must close.
   A backup's own root/checksum or older root/prefix cannot substitute for retained authority.
6. A completed manifest with missing/changed objects or a partial alias refuses. A missing manifest
   refuses even if all payloads exist. A complete set after reply loss can be independently verified
   in a new diagnostic instance, not replayed as the old export or trading acknowledgement. Missing
   primary files may not be silently repaired; an approved future restore workflow is still required.
7. Management eligibility and local Off cancellation remain independent of backup availability.
   This code is source-only, cannot send, and does not enable a runtime/EA route.
8. Execute exact-source C++17/UBSan codec/semantic/owner tests, compiling/executing mutations and
   new-process payload/manifest publication/reply-loss cases with independently retained fixture root.
   Preserve all prior tests; run broad available regressions; report counts/commands/errors/warnings.
   Keep missing frontend dependencies explicit; no network/dependency install. Update required docs
   and commit locally only after verification.

## Non-goals and gates

All export files remain in a separate generated namespace under the same test/MQL file adapter.
That is **not independent physical media, authenticated custody, encrypted backup, restore approval,
power-loss/Windows qualification or year-long retention**. Rollover beyond 64 remains blocked. Real
root/evidence providers, native protection/runtime/day/cash/bridge, strategies/risk qualification and
stage evidence remain open. No operator action/credentials or policy/gate change. No terminal/account/
quote collection, collector/probe/order/position/pending mutation, EX5, external request, purchase,
production deployment or remote push. T0–T2/T7, D-007 and G1/G2/G3 unchanged.

## Results

Implemented from the baseline above, with the following **portable source evidence only**.
The implementation is `EA/Include/USTS/Recovery/UstsBackupExport.mqh`; the existing recovery
owner exposes `ExportBackup` and fresh-instance `VerifyRetainedBackupOnly`. TFBR1 is a canonical
length-framed manifest, not a signature. Root identity/revision and all floors are retained exactly.
Inventory is derived rather than caller-supplied: at most 75 payloads plus the manifest. Default
authority/evidence providers still refuse. No runtime/data migration or new authority fields.

### Exact-source and process evidence

Command: `python3.13 -B EA/Tests/Stage2RecoveryOwner/check_backup_export.py` — exit **0**, about
**52.0 seconds**. C++17/UBSan compilation uses the actual guarded native source through the existing
finite translator and memory/POSIX fixture adapters, not an alternative implementation.

- **868 assertions, zero failures**, covering canonical manifest corruption/truncation, resealed
  semantic invalidity, pending-root refusal, the maximum 75-payload inventory, mandatory every-event/
  genesis/catalogue/segment copies, exact-root comparison, and immutable manifest-last publication.
- Occupied final/partial targets refuse; IO/readback/flush/close/publication uncertainty freezes.
  Final originals/root and completed-copy rechecks are required. Primary/root bytes/floors are not
  changed by export; Paper intent is revoked. No acknowledgement replay or ready diagnostic state.
- **18/18 semantic mutations** compiled, executed and triggered assertion failures. No failed
  compilation, missing dependency or non-executed mutant is counted as a caught mutation.
- **Ten separate-process scenarios**: normal; before first payload rename; after that rename;
  after segment rename; before manifest rename; after manifest rename (reply lost); after the
  returned export result but before normal close; during first payload write; before first payload
  open; during manifest write. Death windows use `_Exit` in a disposable POSIX fixture, not OS/power
  failure injection. Python **zlib** independently reconstructs manifest checksum/framing from the
  separately retained fixture-root fields and compares exact published/closed-partial bytes.
- New diagnostic processes reject incomplete sets and accept only complete sets, including reply
  loss and simulated primary-file loss. They write nothing and remain non-ready. Ordinary open
  still refuses missing primaries. Altered backup bytes or absent independent root refuse.

Log: `/home/user/paper-runtime/backup-final.log`. The separate fixture root is **unauthenticated**;
independent file placement in tests is not authenticated custody or independent physical media.

### Broader fresh regression and unavailable dependencies

`python3.13 -B EA/Tests/run_offline_checks.py` — **exit 1**, about **416.2 seconds**, no timeout.
Before the dependency stop: **986 offline unit tests across 23 suites, five foundation guards and
all 21 EA script checkers passed**. This includes retained owner **207 assertions / 17 mutations**,
proof **173 / 17**, archive **2,138 / 18**, their prior process windows, new backup checks, and all
four integrated supplied-fiction kernels. The full runner now registers **24 total script checkers**,
including three Backend mutation checkers; it is **not a full-run pass**.

The first Backend mutation checker stopped at collection: `fastapi` unavailable. Separate fresh
attempts of the other two Backend mutation checkers each exited **1** at collection too; **no Backend
mutation is claimed caught**. Direct `PYTHONPATH=Backend python3.13 -B -m pytest Backend -q` exited
**2**, with **13 collection errors** from missing `fastapi`/`pyotp`; no fresh Backend pass count.
Historical 528-pass evidence in the archive report is not substituted for this failed fresh attempt.

In `Frontend/`: `npm run test:paper` — **25 passed, exit 0**; `npm run build:paper` — **127**,
`vite: not found`; `npm run test:paper-browser` — **127**, `playwright: not found`. No dependency
installation, network request, server/preview restart or Paper source/data edit was used to work
around these missing tools. Logs are `/home/user/paper-runtime/backup-{full,js,build,browser}-final.log`
and `backup-backend{,-mutants}-final.log` in the same directory.

### Preservation and remaining work

Review compares against local baseline `e11eb9e`: all pre-existing native headers except the
explicitly extended recovery owner remain byte-identical, as do the protected non-runnable EA,
all ten existing EA placeholders (including the eight original ones), prior C++ assertion/process
fixtures, and tracked Backend/Frontend/LocalData. **24 pre-existing headers** are unchanged, including
all **22 original headers** from `af9efc9`. All **18 frozen deliverable digests** match and **659 relative
Markdown file links** resolve (anchors not independently validated); final whitespace check passes.
Preservation log: `/home/user/paper-runtime/backup-review-final.log`.
No push. These are source-level backup copying/verification checks, **not restore permission,
independent-media backup, native compilation, Windows durability, authenticated custody or Stage 2
completion**. The complete project and all broker/native/stage gates remain unfinished/unchanged.
