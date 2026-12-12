# Native checkpoint storage adapter — source and fault-test evidence

## Completed scope

Added a separate native local-file adapter for the existing daily-state checkpoint codec:
[`UstsCheckpointStore.mqh`](../../EA/Include/USTS/Recovery/UstsCheckpointStore.mqh).
It is **not wired into an EA**, and no MT5 filesystem operation has been executed here.
The reconciled `TickframeFoundation.mq5` remains byte-for-byte unchanged and non-runnable.

Acceptance criteria:

- Derive bounded, local names from validated scope/environment/generation; never accept a path
  through the public save/load API or use `FILE_COMMON`.
- Refuse a stale or conflicting candidate before file I/O.
- Save only to a new generation, with no replacement/deletion of a prior published generation.
- Require exact write count, error checks, flush/close and two closed-file readbacks before
  returning a verified generation.
- On load, require the requested generation, validated scope/content and the caller's trusted
  floor. Do not infer latest generation, use partial files or silently fall back.
- Preserve known runtime state and clear output evidence on every failure.
- Verify faults using the exact adapter source, plus actual host scratch-file/separate-process
  checks, without mislabelling those results as native Windows/MT5 proof.

## Files

| File | Purpose |
|---|---|
| [`UstsCheckpointStore.mqh`](../../EA/Include/USTS/Recovery/UstsCheckpointStore.mqh) | Native adapter source; only limited local file APIs |
| [`check_checkpoint_store.py`](../../EA/Tests/Stage2CheckpointStore/check_checkpoint_store.py) | Source allowlist, exact-source host compilation, faults/mutations and separate-process tests |
| [`memory_file_shim.hpp`](../../EA/Tests/Stage2CheckpointStore/memory_file_shim.hpp) | Test-only file API model with controlled fault injection |
| [`store_faults.cpp`](../../EA/Tests/Stage2CheckpointStore/store_faults.cpp) | 198 assertions over the exact adapter with simulated I/O |
| [`host_file_shim.hpp`](../../EA/Tests/Stage2CheckpointStore/host_file_shim.hpp) | Test-only C++ host filesystem implementation of the file API surface |
| [`store_host_check.cpp`](../../EA/Tests/Stage2CheckpointStore/store_host_check.cpp) | Distinct writer/reader processes, supplied generation floor, no restored readiness |
| [`UstsCheckpointStoreCompile.mq5`](../../EA/Tests/Stage2CheckpointStore/UstsCheckpointStoreCompile.mq5) | Empty compile-only type-check source; no runtime operations |

The full regression runner was extended to include the new checker. No earlier native header,
fixture, risk setting, source test or pinned standalone walkthrough was replaced.

## Save protocol

Caller supplies a known `UstsS2RecoveryState` and candidate `UstsS2Checkpoint`. Save does not modify
that known state. The caller must establish single-writer ownership and supply the strongest known
risk state and a trusted generation floor; these are not inferred from directory contents.

1. Validate scope, supported environment and bounded context/floor. Candidate generation must be
   strictly greater than the floor. Reuse the existing recovery conflict checks on a **private copy**:
   wrong account/environment, reduced peak, cleared latch or changed day/baseline is refused.
2. Encode the candidate with the existing bounded codec.
3. Derive `tickframe_cp_<scope>_<environment>_<generation>.part` and `.cp` names in the dedicated
   terminal's local `MQL5/Files` sandbox. Refuse if either name is already occupied.
4. Open `.part` with `FILE_WRITE | FILE_BIN | FILE_ANSI`. Check the handle/error state and exact
   ASCII write count, `FileFlush` error state and `FileClose` error state.
5. Reopen `.part`, bound its byte size to 1..256, read its exact length, check read and close errors,
   and compare the full result with the encoded candidate.
6. `FileMove(partial, 0, final_name, 0)` requests publication **without overwrite**. If the operation
   fails or reports an error, return failure, even if a file may have appeared.
7. Reopen and compare the final `.cp` contents as well. Only then return `STORE_READBACK_OK` and
   the candidate generation. All unsuccessful paths leave `verified_generation = 0`.

Old published generations are never deleted or rewritten by this adapter. Ambiguous `.part` files
and failed publication outcomes are quarantined by refusing that generation, not cleaned up or
retried automatically. A partial-file existence check is not an OS lock. Final no-overwrite publication
is a separate defence, but the implementation still **requires one writer**. Native Windows rename,
locking and crash semantics remain unverified.

`STORE_READBACK_OK` is deliberately named for the evidence it supplies: API-level write/flush/close/
reopen/readback success. It is **not** proof of power-loss durability, authenticated provenance,
a persistent anti-rollback floor or restored arming permission. No atomic-write guarantee is claimed.

## Load protocol

Load resets the output first and requires a caller-selected exact positive generation at or above
the trusted floor. A `.part` at that generation blocks loading, even if `.cp` also exists. The
adapter reads only the final filename, bounds size before allocation/read, verifies close/read errors,
decodes the checksum/schema, confirms the payload generation equals the requested filename generation,
and applies the existing semantic scope/peak/latch/day/baseline checks. Only then is output published.

It never scans for a newest file or falls back when the requested one is absent/corrupt. A successfully
loaded checkpoint does not change `known`, its generation floor, connection, reconciliation or manual
authorisation. The private-copy semantic check passes the recovery helper's integrity flag only to
bypass that copy's assertion gate; it exports **no authenticity or current broker evidence**.

## Fault and actual host tests

Actual commands:

```sh
python3.13 -B EA/Tests/Stage2CheckpointStore/check_checkpoint_store.py
# CHECKPOINT_STORE_FAULTS 198 checked; 0 failed
# host writer and separate host reader passed
# 60 host-file truncations + ambiguous partial + missing exact generation rejected
# prior generation bytes unchanged; 8/8 mutations caught
python3.13 -B EA/Tests/run_offline_checks.py
# full regression passed; now includes eight script checkers
sha256sum -c LocalData/DELIVERABLE-DIGESTS.sha256
# 18/18 OK
```

The source guard validates the native adapter's exact directives and permitted local file calls,
and reuses the codec/recovery source guards. It checks the empty compile-only handoff separately.
The C++ shim requires 64-bit host `long`, warnings-as-errors and undefined-behaviour sanitisation.
No MetaEditor compile or MT5 invocation occurs.

**Simulated file faults, 198 assertions:** 18 save-failure cases including invalid/open-error handle
states, short/error writes, flush failure, close failure, both readbacks' open/read/size/close failures,
content corruption, failed move and move-reported-failed-after-publication. Tests retain old bytes,
clear verified generation and leave the known floor/latches unchanged. Additional checks cover final
publication races, partial quarantine, no-overwrite, pre-I/O scope/conflict rejection and 16 load-failure
cases including empty/oversized/torn files, error responses, checksum/scope/generation/peak/latch/day
conflicts, plus no fallback and generation boundaries. Mock close behaviour does not prove native
handle recovery after a real OS error.

**Actual sandbox-host filesystem:** two generations written and closed in one C++ process, then the
exact second generation reopened in a distinct process. Python independently compares its bytes against
`zlib.adler32`. Each of the 60 strict truncations is written to the **temporary test** final file and
rejected by another process; ambiguous partial and missing-exact-generation cases are also refused.
The first generation remains byte-identical. Test cleanup/deletion affects only the temporary harness
folder, never repository/runtime data. This is Linux-host filesystem evidence, **not** native MT5,
Windows durability/permissions/locking or latency evidence.

**8/8 deliberate mutations caught:** suppress write/flush/close failures, skip candidate conflicts,
ignore partial quarantine, accept a payload under a wrong generation filename, retain stale load output,
ignore final readback mismatch, ignore read-close error and ignore the trusted load floor. The first
mutation helper initially caused unused-variable compiler errors; it was corrected to preserve variable
references so mutations must compile and fail assertions. Warnings-as-errors were not disabled and
compile failures were not counted as caught safety mutations.

Full regression: **986** offline Python tests + **5** unchanged supplied scaffold guards; **240** Backend
tests (one existing telemetry deprecation warning); old portable checks **46/59/66**; mirrors **94/79**;
foundation **814**, codec **251**, storage **198** = **1,263 exact-source assertions**;
mutations **28 + 8 + 8 = 44/44**. The separate host-process cases are not added to that assertion total.
Frontend/browser tests were not rerun for this backend/native-only increment.

## Remaining gaps and safety gates

- No runnable production EA, live tick/position integration, event-log writer, full pending/deal/stop
  ledger, durable trusted-generation/context catalogue, latest-file selection or lifecycle coordinator.
- No native Windows/MetaEditor/runtime proof. Actual broker reconciliation and permissions are unchanged.
- Native I/O is synchronous. Small bounded records do NOT guarantee bounded filesystem latency.
  File-stall timing and scheduling that cannot starve protection remain mandatory before any integration
  with a position-management loop. This adapter alone does not protect an account.
- No protection against a compromised local Windows user, symlink/reparse-point manipulation, filesystem
  rollback or malicious recomputed Adler checksum. Dedicated namespace/ACL/provenance checks remain work.
- Case-insensitive Windows filename collisions can cause a refusal; native identity tests are needed.
- There is no automatic retention/deletion policy. Disk pressure must refuse new entries, not silently
  remove safety history. Disk growth, catalogue recovery and backup consistency remain unverified.
- Callers must treat every failed/ambiguous save as a blocking audit/storage fault, retain all current
  risk latches/peaks in memory, and never continue entries from an older snapshot. This fault latch is
  a coordinator responsibility not implemented by the stateless adapter. A cold load with an obsolete
  trusted floor still cannot prove that a newer checkpoint once existed.

Next safe source work: non-sending intent interface and lifecycle fault-latch integration, including
storage-result handling and independent management eligibility. T0–T2, T7, D-007 and all order gates
remain in force. No new owner task is required for that work. Do not compile the new handoff until the
operator process permits it; never run or attach a resulting `.ex5` under a compile-only instruction.
