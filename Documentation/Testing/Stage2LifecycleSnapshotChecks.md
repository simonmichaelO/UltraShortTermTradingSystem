# Stage 2 — lifecycle snapshots and cold-process recovery

## Delivered scope

Added separate source helpers, without changing any earlier native header or the non-runnable EA:

- [`UstsLifecycleSnapshot.mqh`](../../EA/Include/USTS/Recovery/UstsLifecycleSnapshot.mqh): bounded TFLS1 codec, retained-state checks, comparison with a supplied previous snapshot and non-authorising cold restore.
- [`UstsLifecycleSnapshotStore.mqh`](../../EA/Include/USTS/Recovery/UstsLifecycleSnapshotStore.mqh): generation-specific save/exact-load adapter source.
- [Portable tests](../../EA/Tests/Stage2LifecycleSnapshot/): exact-source C++ assertions, file-fault model, separate host writer/reader processes and an empty future native type-check handoff.

**This proves an explicitly saved snapshot can survive a separate sandbox-host process and be restored without runtime authority. It does not implement automatic persistence of every lifecycle transition.** The existing lifecycle/event/intent helpers remain memory-only unless a caller explicitly saves them. No production EA owns or invokes this adapter. TFCP1 daily checkpoint files and their existing tests remain unchanged.

## Format and retained facts

TFLS1 is canonical ASCII, pipe-separated unsigned decimal fields, an Adler-32 checksum and one final LF. Input/output is bounded to 16,384 bytes; the parser checks numeric overflow and rejects padding, signs, whitespace, decimals, excess fields, unsupported versions and malformed structure. The checksum detects accidental corruption, **not authenticity or provenance**.

The snapshot includes:

- Snapshot generation; opaque local account alias; `demo`/`paper` environment; runtime context and configuration revision.
- Trusted checkpoint generation floor, whether daily facts are known, retained daily generation/day key/day-start/peak cents and target/drawdown latches.
- Lifecycle/storage faults, storage pending flag, last attempt and expected generation.
- Intent ID/time high-water marks and all up to 32 rows, including simulated-final rows: original context/ID/time/kind/instrument/reference, receipt/unresolved/final state and simulated outcome. No ID/row eviction or reuse.
- Audit context, sequence/time high-water marks, sticky audit fault and the complete pending FIFO in logical order. Physical ring offsets are normalised, not treated as identity.

The validator rechecks cross-component scope/config/context, daily shapes, monotonic row IDs/times/contexts, cancellation parent/instrument relationships, outcome ranges and contiguous audit sequence/time/shape. A decoded snapshot is not a broker confirmation. Retained outcomes remain **simulated**, never fills, protection, cancellations or released real risk.

Mode, authorisation, selection, mappings, quotes, connection/reconciliation/checkpoint proofs, storage verification and freshness are **not encoded**. Daily peak/latches are preserved as supplied known facts, not observed account equity. No day reset, cash-flow rebasing, clock/calendar proof, risk-setting change or midnight inference is added.

## Save/load contract

Files use a separate namespace:

- `tickframe_ls_<alias>_<environment>_<generation>.part`
- `tickframe_ls_<alias>_<environment>_<generation>.ls`

Save requires a valid snapshot, generation strictly above the supplied floor and compatibility with a supplied previous snapshot, if present. Comparison rejects scope/config changes, context/ID/time/attempt/sequence regression, removed intent rows, changed proposal identities, changed known simulated outcomes, reduced daily peak or cleared latches/faults. Overlapping queued event sequences cannot be rewritten or resurrect previously acknowledged prefixes. No new day or changed capital baseline is accepted by this comparison.

A missing previous snapshot (`valid=false`) is a **caller assertion of first save**, not independently verified bootstrap provenance. A previous snapshot and floors must come from a trusted owner, not from arbitrary user-edited files. The comparison is not a full transition replay: an omitted audit prefix still needs an independently verified acknowledgement; a changed pending flag still needs a valid completion. Snapshots do not authenticate those transitions.

The adapter refuses an occupied candidate/final path, writes the bounded candidate, checks count/error/flush/close, compares a closed-file readback, publishes without an overwrite flag and compares a second closed-file readback. Failure returns verified generation zero. Existing partial/final evidence is retained; no delete, overwrite, directory scan, latest-generation guessing or fallback is provided.

Load requires exact scope/environment/config/generation and a supplied generation floor. It refuses an accompanying partial file, invalidates the output on failure and checks decoded identity against the requested filename. It never silently chooses an older good file. It does not update runtime proofs or acknowledge/drain audit rows. A successful snapshot save is not itself an independently verified audit-log append or storage callback.

**Prerequisites/limits:** one externally enforced writer, a private local directory with no interfering writer, trusted generation/context/ID/checkpoint floors and trusted record provenance. Existence checks plus file moves are not an atomic reservation/lock across competing processes. There is no native mutex, authenticated manifest, trusted context allocator, catalogue, transaction journal, bounded-latency scheduler, retention policy or fault-repair interface. Synchronous file operations can block. File flush/readback is not proof of power-loss durability, filesystem crash consistency, native ANSI-byte behaviour or Windows/MT5 rename/locking behaviour.

## Cold restore contract

Use `UstsS2InitColdTarget` only to construct a **new** target, never to reset an active owner. The caller supplies trusted scope/environment/config, minimum snapshot/context/request-ID/checkpoint generations, explicit provenance verification and a strictly advanced runtime context. Context allocation must also be trusted across processes; the helper cannot know whether an external process already spent a context.

Restore refuses malformed, stale, mis-scoped, untrusted or reused targets. Refusal withdraws ephemeral proofs, deselects entry and latches a lifecycle fault without replacing existing retained target facts. Success:

1. Starts **Off**, deselected and unmapped, disconnected, unreconciled, checkpoint-unverified and storage-unverified.
2. Advances recovery and ledger context; preserves original proposal identities and retained ID/time counters.
3. Converts non-final proposals to unresolved; retains simulated-final rows/outcomes.
4. Preserves storage attempt/expected/pending and every sticky fault. Pending I/O becomes a storage fault, never a recovered successful callback.
5. Retains the pending audit queue in its original context. A nonempty or faulty audit queue latches the lifecycle fault. A healthy drained queue still needs the existing explicit rebind/acknowledgement path.
6. Retains daily high-water/latches. Neither restart nor file integrity proves the broker day or authorises a reset.

No callback from the previous context becomes current. Management *eligibility* remains independent from entry gates; no actual management/protection loop or permission over unrelated positions is implemented. Public structs and supplied booleans are not security boundaries; a future lifecycle owner must prevent reinitialisation, forged provenance and rollback.

## Tests actually run

Run from the repository root with Python 3.13 and g++ (64-bit host `long`):

```sh
python3.13 -B EA/Tests/Stage2LifecycleSnapshot/check_lifecycle_snapshot.py
python3.13 -B EA/Tests/run_offline_checks.py
sha256sum -c LocalData/DELIVERABLE-DIGESTS.sha256
```

New results:

| Check | Result |
|---|---:|
| Exact-source codec/semantic/cold-restore assertions | **914 passed** |
| Exact-source adapter over simulated file API | **154 passed** |
| Additional compiling safety mutations | **16/16 caught by assertion failures** |
| Separate host processes | Writer saves generations 2/3; reader restores generation 3 safely |
| Independent expected bytes | Literal fixture plus Python `zlib.adler32` matches host file |
| Host strict truncations | **174/174 refused** |
| Ambiguous partial / missing exact generation | Refused; older file remains byte-identical |

The pure tests include full 32-intent/32-event capacity, large signed-long timestamps/references, every strict truncation and single-character corruption of the small fixture, resealed semantic malformations, noncanonical numbers, stale/mis-scoped/provenance failures, reused-target refusal, retained simulated outcomes and withdrawn runtime proofs. Fault tests cover 19 write/open/flush/close/size/read/corruption/publish/racing-destination failures and 10 load refusal cases; they check generation-zero failure, closed handles and no overwrite of failed-attempt evidence. A restored state is saved again with a new snapshot generation without granting runtime proof.

Mutation checks change checksum, trusted floors, provenance, active-target refusal, restored mode/connection, storage-fault retention, unresolved-intent recovery, write/readback error handling, partial quarantine and output invalidation. All mutations compile and fail assertions; compiler rejection is not counted as a caught mutation.

Full regression: **986 offline Python tests across 23 suites**, **5 unchanged supplied scaffold guards**, **10 script checkers**, **240 Backend tests** passed. Cumulative exact-source assertions: **1,529 + 1,068 = 2,597**; mutations: **58 + 16 = 74/74**. Older portable native counts 46/59/66 and mirror checks 94/79 also pass. One existing telemetry dependency deprecation warning remains. Initial Backend collection failed because ephemeral FastAPI dependencies were absent; restored the unchanged `Backend/requirements-auth-test.txt`, then reran the full runner successfully. No tests or dependency declarations were weakened.

All 18 frozen deliverable digests, the three supplied patch payloads and all prior native headers were checked unchanged. No current frontend/browser rerun is claimed.

## Remaining work and unchanged gates

Next safe source work is a trusted non-authorising lifecycle owner: explicit commit-before-ack transitions, generation/context/floor ownership and crash-window tests, plus a durable structured audit writer. These must not mistake a snapshot save for a broker action, transition acknowledgement or authorisation. Native Windows storage evidence, bounded I/O scheduling and integration remain outstanding.

The empty `UstsLifecycleSnapshotCompile.mq5` has **not** been compiled in MetaEditor or executed. Its presence grants no operator permission. `TickframeFoundation.mq5` still returns `INIT_FAILED` with an empty tick handler. No terminal read, `.ex5` execution, broker request, order, risk change, deployment or GitHub push occurred. T0–T2/T7, D-007 and demo G1/G2/G3 remain unchanged; no stage is signed off. No new credential, purchase, PC task or approval is needed for continued offline source work. The trading system is still incomplete and must not be deployed.
