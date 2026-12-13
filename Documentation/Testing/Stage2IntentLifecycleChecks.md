# S2-05 — non-sending intent ledger and foundation lifecycle

## Completed scope

Implemented two new native helpers, without replacing any existing native header or modifying the
non-runnable foundation scaffold:

- [`UstsNoSendIntents.mqh`](../../EA/Include/USTS/Execution/UstsNoSendIntents.mqh)
- [`UstsFoundationLifecycle.mqh`](../../EA/Include/USTS/Recovery/UstsFoundationLifecycle.mqh)

These are **source-level, memory-only foundation components**. There is no order sender, volume/
price builder, terminal read, file operation, network call, timer, position mutation or live arming
method in either helper. A paper proposal is just an intent record, not a trade or simulated fill.
The lifecycle joins the existing recovery, event queue and instrument book through explicit gates.

Acceptance criteria: scoped/versioned monotonic request IDs; no duplicate acceptance; receipts do
not settle requests; retained unresolved records across in-memory restart; no automatic live mode;
sticky storage/audit faults; exact storage-result identity; explicit recovery/requalification;
selection-independent management eligibility; exact-source fault/mutation tests including actual
existing storage-adapter returns. No risk setting or stage gate was changed.

## No-send intent ledger

The ledger is constructed for one opaque account alias, `demo` or `paper`, positive runtime context,
config revision and supplied trusted request-ID floor. It holds at most 32 records, including retired
ones; that is a **local memory bound, not a change to the approximately-five-position default**.
There is no automatic eviction, sequence wrap or ID reset.

A proposal contains scope/environment/context/config revision, increasing request ID, positive
nondecreasing supplied observation time, kind, canonical instrument index and reference ID. Kinds:
entry, cancellation, protection and close. They label **proposals only**. An entry must have reference
zero. A cancellation must refer to an existing, unresolved entry on the same instrument; protection/
close require a positive opaque synthetic ticket reference, not a verified broker ticket.

Validation/refusal order is shape -> scope/config -> context/ID/time -> reference semantics -> capacity.
A refused proposal consumes neither a row nor the ID floor. A recorded row retains its original facts.
Direct ledger methods are trusted internal primitives, not security or entry-policy gates; the
coordinator's proposal method applies its separate paper-only prerequisites.

States are recorded, receipt-only, unresolved and **simulated reconciled**:

- A receipt, including a duplicate receipt, cannot settle an unresolved proposal.
- Simulation reconciliation requires matching scope/environment/config/current context and supplied
  verified evidence. Only outcome `1` (simulated complete) or `2` (discarded without sending) is accepted.
- Unknown/unverified outcomes leave or reopen the row as unresolved. A contradictory simulated outcome
  reopens it without erasing the previously recorded outcome; requalification must be explicit.
- Cancellation recording/reconciliation does not resolve the parent entry. Each request needs its own
  evidence. No broker fill/cancel/flat/protection or risk-reserve release is inferred from these states.
- In-memory restart advances context, keeps all IDs/rows/outcomes and labels every non-final row
  unresolved. Old-context receipts/reconciliation are refused. Final simulated rows remain recorded.
- Capacity exhaustion refuses further recording instead of forgetting IDs. Requests are bounded at
  2,147,483,647; a trusted higher starting floor is not guessed or reconstructed from broker data.

The ledger does not persist its rows, validate actual broker history, track real positions or reserve
capital. It is not the future broker-execution ledger. Reinitialising it would erase memory; its
constructor must never be used as a production reset/recovery command.

## Lifecycle and paper-proposal gates

Construction starts Off, without a verified storage result, loaded checkpoint or reconciliation.
The local mode setter records Off/Paper/On/Auto requests only. Its return is not an effective-state
acknowledgement or live authorisation. On and Auto are **always refused** by this foundation's
paper-proposal gate; no live path exists.

The fixed paper-candidacy refusal order is:

1. Invalid construction or lifecycle fault.
2. Off; then On/Auto as live-disabled.
3. Sticky storage fault; then pending storage operation.
4. Missing storage verification or mismatch with the currently retained checkpoint generation.
5. Audit queue account/environment/context/config mismatch, fault, or undrained data.
6. Existing recovery prerequisites, including connection, reconciliation and daily latches.
7. Intent-ledger scope/context/initialisation mismatch; then any unresolved ledger records.
8. Instrument is not the single selected observed mapping.

Passing means **permission to record one no-send Paper entry proposal only**. Recording it makes it
unresolved and blocks another entry proposal. Duplicate IDs still fail after simulation settlement.
This is not a full trading gate: no actual broker/account, session, quote-freshness, portfolio risk,
manual-position exposure, costs, stop-distance or signal verification is performed here.

Protection/close/cancellation proposal recording uses a separate ledger path without entry-mode,
storage, audit or recovery vetoes; entry kinds are rejected on that path. It can still fail schema,
identity, reference or bounded-capacity checks. Management **eligibility** for canonical indices remains
independent of entry gates even when proposal logging fails. No management loop, emergency policy,
permission over unrelated positions or executable broker access is implemented by that boolean.

## Storage-result and restart handling

`BeginStorageProof` withdraws prior storage verification and allocates a bounded monotonic attempt
number for an expected generation. Invalid or overlapping attempts latch a fault. `FinishStorageProof`
requires a pending operation and exact account/environment/config/context/attempt/generation tuple.
Wrong, stale, unsolicited or failed results latch a sticky fault. Later successful callbacks and
mode toggles cannot clear it. A matched success records its generation but does not restore a
checkpoint, advance a trusted durable floor, reconnect, reconcile or authorise entries.

These callbacks accept supplied assertions, not authenticated IPC or proof of disk persistence.
`STORE_READBACK_OK` is still only the existing adapter's API-level readback result. Tests connect
that real return value to the coordinator; native Windows durability/provenance remains unverified.

Restart explicitly sets Off, clears active entry selection and storage verification, and invokes
the existing recovery and intent restart rules. It preserves daily peak/latches and intent rows/IDs.
Pending storage stays pending and latches a fault. Undrained/faulted audit state is retained, not
reinitialised, and latches a lifecycle fault. Rejected context changes also leave the lifecycle blocked.

A separate healthy-queue rebind requires a drained, fault-free queue, matching identity/config and
strictly advanced matching recovery/intent context. It preserves sequence/timestamp history, changes
context and queues a restart-transition event. That event must itself receive a matching verified-write
acknowledgement before paper candidacy. A faulted queue cannot be silently reset/rebound. There is no
fault-clear API; a safe audited repair/recovery policy remains separate work.

After a clean in-memory restart, checkpoint restoration, connection/current reconciliation, matching
storage proof, explicit selection and Paper request, audit rebind/acknowledgement and fresh-context
settlement of outstanding simulation intents are all required before another proposal can qualify.
None of those operations arms a live route.

## Exact-source evidence

New test files under [`EA/Tests/Stage2IntentLifecycle/`](../../EA/Tests/Stage2IntentLifecycle/):
`check_intent_lifecycle.py`, `intent_lifecycle_checks.cpp`, `storage_lifecycle_join.cpp`, and an empty
`UstsIntentLifecycleCompile.mq5` type-check handoff. The latter is source only and was never compiled
or run in MetaEditor. The checker reuses existing source allowlists and the 64-bit-long C++ shim,
with warnings-as-errors and undefined-behaviour sanitisation. Pure helpers are guarded against any
file/terminal/broker API. The joined harness separately validates/inlines the existing storage source
and its simulated MQL file API; it adds no file call to the coordinator.

```sh
python3.13 -B EA/Tests/Stage2IntentLifecycle/check_intent_lifecycle.py
# INTENT_LIFECYCLE_S2 235 checked; 0 failed
# STORAGE_LIFECYCLE_JOIN 31 checked; 0 failed
# INTENT_LIFECYCLE mutations caught 14/14; NO SEND; NOT MetaEditor
python3.13 -B EA/Tests/run_offline_checks.py
# full regression passed, including nine script checkers
sha256sum -c LocalData/DELIVERABLE-DIGESTS.sha256
# 18/18 OK
```

235 assertions cover invalid proposals and ID consumption, receipts, cancellation independence,
simulation-only settlement, disputes, restart contexts, full capacity, maximum IDs, all local modes,
independent management eligibility, seven failed/mis-scoped storage callback variants, daily locks,
12 degraded prerequisite combinations, explicit audit-context rebind, pending storage across restart
and sequence exhaustion. The joined 31 assertions route flush/publication/final-readback/close failures
from the existing file adapter into the coordinator, check retained older state and management
eligibility, and prove that even a successful save cannot silently refresh recovery or create an intent.

All 14 deliberate mutations compile and fail assertions: ID reuse, treating receipt as completion,
ignoring simulated evidence, forgetting outstanding rows on restart, skipping storage/live/unresolved/
recovery gates, ignoring callback context/generation, healing storage fault on success, tying management
to entry gates, retaining mode on restart and forgetting pending I/O ambiguity. Compilation failures
are not counted as caught mutations. During harness construction, the joined C++ shim initially lacked
`IntegerToString`; the existing equivalent was supplied and the final joined check passed. No source
rule or test was removed to resolve that test-environment error.

The first complete regression attempt reached Backend collection but failed because ephemeral test
dependencies (including FastAPI) were absent. Restored them with the unchanged existing command
`python3.13 -m pip install -r Backend/requirements-auth-test.txt`, then reran the entire runner:
**986 offline Python + 5 static scaffold tests; 240 Backend passed** (one existing telemetry warning).
Old portable checks 46/59/66; mirrors 94/79; exact-source total **1,263 + 235 + 31 = 1,529**;
mutations **44 + 14 = 58/58**. Frontend/browser tests were not rerun for this native-only increment.

## Remaining work / boundaries

The new ledger, lifecycle flags and attempt/ID counters are memory-only. They are not included in the
existing daily checkpoint codec. Cold process recovery cannot reconstruct them without a separately
versioned complete snapshot/journal, trusted context/ID/generation floor and reconciliation policy.
Constructors are fresh-instance initialisers, not authorised fault erasers. Public structs are a
trusted-caller API, not a compromised-process security boundary. Supplied timestamps/proofs have no
measured freshness/expiry checks here, and there is no authenticated dashboard command transport.

No automatic event emission or durable journal is added for each proposal. Event sink acknowledgement
still relies on supplied verified-write assertions. These limits prevent treating the module as a
production risk/audit system. Actual native position protection, execution, full-account reconciliation,
manual-trade policy, lossless tick capture and strategy/intelligence integration remain incomplete.

Next safe work is a versioned durable intent/lifecycle snapshot/journal and cold-restart fault tests,
without restoring authorisation or overwriting the daily checkpoint format. Native compile/runtime
and broker evidence remain separate gated tasks. T0–T2, T7, D-007 and all order/live gates are unchanged.
No new operator task, credential, broker access or purchase is required for further source-level work.
