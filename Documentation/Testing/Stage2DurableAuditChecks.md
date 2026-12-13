# Stage 2 — independent audit records and commit-before-drain

## Delivered scope

Added [`UstsDurableAudit.mqh`](../../EA/Include/USTS/Recovery/UstsDurableAudit.mqh) and [portable tests](../../EA/Tests/Stage2DurableAudit/), without changing any earlier native header or the non-runnable foundation EA.

This source adds an **independent structured event record** and a wrapper that logs the exact oldest queued event before committing its removal from the lifecycle snapshot. It is not an EA, terminal reader, account observer, broker request, protection loop or trading authorisation path. No existing owner operation automatically drains audit data; the trusted caller must invoke the wrapper explicitly.

## TFAL1 record and immutable storage

TFAL1 is separately versioned from TFLS1 lifecycle snapshots and TFCP1 daily checkpoints. It contains an opaque local account alias, `demo`/`paper`, configuration version, original audit context and the exact event sequence/time/kind/reason/instrument. There is no free-text field or credential. Supplied times and facts are not terminal observations.

Canonical ASCII uses pipe-separated unsigned decimals, Adler-32 and one LF, bounded to **512 bytes**. Parsing rejects unsupported schemas/environments, invalid scopes, padding/signs/whitespace/decimals/overflow, malformed event ranges, extra records and checksum mismatch. Signed-long timestamp/config maxima are supported; event/context counters retain the existing bounds. The checksum is accidental-corruption detection, **not authentication**.

Files are independently named:

- `tickframe_audit_<alias>_<environment>_<config>_<audit-context>_<sequence>.part`
- `tickframe_audit_<alias>_<environment>_<config>_<audit-context>_<sequence>.evt`

A new record is written to a candidate, with count/error/flush/close checked, compared by closed-file readback, published without an overwrite flag and read back again. Existing partial evidence blocks, even if a matching final file also exists. There is no deletion, overwrite, scan, latest-record selection or repair.

An existing final record is accepted idempotently **only when its complete bounded readback equals the newly encoded expected record**. Mere existence, sequence alone, scope alone or a matching checksum supplied by a file is insufficient. A same-identity/different-payload record refuses and is never replaced. This exact-match path is necessary when logging succeeded but committing queue removal or delivering the acknowledgement did not.

The adapter shares the earlier prerequisites: one externally enforced writer, private non-interfered directory and trusted lifecycle facts. Existence checks are not an atomic lock. Flush/readback does not prove Windows/MT5 ANSI semantics, native rename/locking, power-loss durability, filesystem crash consistency or bounded I/O latency. Public structs/functions are for trusted callers, not untrusted commands.

## Two-save drain protocol

`UstsS2DrainOwnedAudit` starts by clearing the output acknowledged sequence to zero. It requires a ready, non-faulted Off-only owner whose committed state is non-authorising. It then:

1. Peeks the **oldest** event and retains its original audit scope/config/context/sequence. An empty queue returns empty with no I/O or stale acknowledgement.
2. Saves/verifies that independent TFAL1 record, or verifies an exact pre-existing record.
3. Applies the existing exact-identity FIFO acknowledgement to a **candidate** state, never the published queue.
4. Saves the candidate through the commit-before-publication lifecycle owner.
5. Returns `DRAIN_COMMITTED` and the acknowledged sequence only after both saves have succeeded/read back.

Log failure freezes the owner, retains the committed queue and emits no acknowledgement. Queue-removal snapshot failure likewise freezes the owner and retains the old committed queue; the separate log remains as evidence. It may be ambiguous whether a new queue snapshot was already published. No automatic retry or fallback is attempted. A newly constructed owner can recover only through an independently trusted exact generation/context/floor decision.

The wrapper can drain retained old-context queues without relabelling their events. It **does not** clear sticky audit/lifecycle/storage faults, reset sequence/time/ID counters, change daily latches or restore authority. A logged fault remains a fault. This snapshot readback is not a broker acknowledgement or risk release.

The logging path must not become a prerequisite for real emergency protection. No such protection loop exists here; future account management must remain independent of entry/logging/UI/API availability. The current faulted owner blocks its own bookkeeping methods, not a running account-management plane.

## Tests actually run

From the repository root with Python 3.13 and 64-bit-host g++:

```sh
python3.13 -B EA/Tests/Stage2DurableAudit/check_durable_audit.py
python3.13 -B EA/Tests/run_offline_checks.py
sha256sum -c LocalData/DELIVERABLE-DIGESTS.sha256
```

**234 exact-source assertions passed**, joining the real owner/snapshot/store/ledger/FIFO source through the confined simulated file API:

- Canonical roundtrip, every strict truncation and single-byte corruption of the fixture, resealed malformed numeric/semantic fields, bounds and signed-long maxima.
- Independent immutable save; exact existing record is idempotent without another write; conflicting payload refuses without overwrite; partial ambiguity wins over a matching final.
- 19 open/write/flush/close/size/read/corruption/publish/racing-destination failures; no verified success and no leaked handles.
- Five existing-record verification failures; none accepted merely because a final file exists.
- Log-before-dequeue snapshot publication, empty no-I/O drain, retained faults/proofs, six joined log/snapshot failure cases, frozen-owner refusal and an exact existing log still requiring a separate queue snapshot commit.

**9/9 compiling mutations were caught by assertion failures**: omitted checksum/write/close checks, accepting final existence without matching contents, ignoring partial ambiguity, continuing after log failure, acknowledging despite queue-snapshot failure, wrong acknowledged sequence and stale acknowledgement output. Compiler failure is not counted as caught mutation.

### Independent processes and crash windows

The confined POSIX host shim tests normal completion and immediate process death at five windows:

| Window | Observed result |
|---|---|
| After audit candidate flush | Audit partial remains; attempted recovery cannot drain it |
| After final audit readback close, before queue acknowledgement | Log exists but queue remains pending; new-process recovery verifies exact log bytes, then commits queue removal |
| Before queue-snapshot publication | Log plus partial queue snapshot retained; ambiguous exact generation refuses |
| After queue-snapshot publication, before final readback | New-process exact recovery retains the already drained queue; no duplicate acknowledgement |
| After successful drain return, before reply delivery | Lost reply does not cause duplicate log or queue removal |

Original snapshot bytes remain unchanged. Recoveries preserve all proposal rows/IDs/simulated outcomes, daily peak/latches and storage/audit faults, and remain Off/unmapped/disconnected/unverified. Older generation selection under a newer supplied floor refuses. Independent literal TFAL1 fixture bytes plus Python `zlib.adler32` match the actual host log. The harness does not automatically derive/update trusted external floors.

These are application process-death/reply-loss tests, **not OS/storage-device crashes or native MT5 evidence**.

### Full regression and preservation

- **986 offline Python tests** across 23 suites, **5 unchanged supplied scaffold guards**, **12 script checkers** and **240 Backend tests** passed.
- Older portable native counts 46/59/66 and mirror checks 94/79 passed unchanged.
- Cumulative exact-source assertions: **2,809 + 234 = 3,043**. Mutations: **84 + 9 = 93/93**.
- All **18 frozen digests**, **3 supplied patch payloads** and **24 earlier native headers** remain byte-identical.
- One existing telemetry dependency warning remains. Ephemeral FastAPI dependencies were absent at preflight; restored the unchanged Backend test requirements before the full successful run. No test/dependency declaration was weakened.
- No current frontend/browser or MetaEditor compile is claimed. The new native type-check handoff is empty and unexecuted.

## Remaining limits

An independently stored record is not a complete tamper-evident history/catalogue. No chain/MAC, trusted acknowledged-history index, missing/deleted historical-record scan, backup/retention policy or external durable generation/context allocator is implemented. In particular, an empty recovered queue does not by itself prove that every historically acknowledged `.evt` still exists. These gaps must be closed before production integration.

See the [completion handoff](CompletionHandoff.md) for outstanding source work, the trusted floor/context requirements and unchanged operator gates. No terminal access, broker/order, `.ex5`, deployment, purchase or GitHub action occurred. Risk settings and T0–T2/T7, D-007, demo G1/G2/G3 and stage sign-offs are unchanged. The complete system remains **unfinished and not safe to deploy**.
