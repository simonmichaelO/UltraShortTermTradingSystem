# Stage 2 recovery state and structured events — S2-04

## Result and scope

**IMPLEMENTED + PORTABLY TESTED scaffolding**, not durable native persistence, native runtime
verification, or a completed Stage 2. No broker, terminal, network, file or order API is used by
these two new headers. Existing decisions and risk limits remain unchanged.

Acceptance criteria for this bounded increment:

- A supplied checkpoint can restore only validated durable facts, never authorisation or proof freshness.
- Wrong scope, invalid schema, stale generation, unverified integrity and conflicting retained
  peak/latches/baseline/day must block recovery readiness without overwriting retained facts.
- Restart/disconnection must invalidate reconciliation; no reconnect silently restores it.
- Events must have bounded storage, structured fields and scoped, ordered acknowledgements.
  Queueing must not be represented as a successful durable write.
- Overflow/write failure must not silently drop old events or heal itself when the queue drains.
- The exact native helper sources must pass portable tests, deliberate safety mutations and
  a joined scenario. Such checks are not MetaEditor compilation.

## Sources

| File | Responsibility |
|---|---|
| [`UstsRecoveryState.mqh`](../../EA/Include/USTS/Recovery/UstsRecoveryState.mqh) | Supplied-checkpoint validation and ephemeral recovery prerequisites |
| [`UstsEventQueue.mqh`](../../EA/Include/USTS/Data/UstsEventQueue.mqh) | Bounded in-memory structured audit outbox |
| [`UstsRecoveryStateCheck.mq5`](../../EA/Tests/Stage2Recovery/UstsRecoveryStateCheck.mq5) | Recovery fixture assertions; compile-only in MT5 |
| [`UstsEventQueueCheck.mq5`](../../EA/Tests/Stage2Events/UstsEventQueueCheck.mq5) | Outbox fixture assertions; compile-only in MT5 |
| [`UstsFoundationScenarioCheck.mq5`](../../EA/Tests/Stage2Foundation/UstsFoundationScenarioCheck.mq5) | All five foundation headers compiled together; joined supplied-fact scenario |
| [`check_native_sources.py`](../../EA/Tests/Stage2Foundation/check_native_sources.py) | Existing source allowlists, portable compilation, assertions and mutation checks extended |

## Recovery contract

`UstsS2InitRecovery` constructs a **fresh** instance using an opaque account alias, `demo` or
`paper` environment, a positive context and a nonnegative trusted minimum checkpoint generation.
Real-money environments are refused. Scope aliases must not contain login credentials or account
numbers. There is no authorisation field, arming method or order call.

`UstsS2RestartRecovery` clears `checkpoint_ok`, `reconciled` and `connected` even if the supplied
new context is rejected. A valid restart must strictly advance the context. It retains the known
checkpoint, peak, daily latches and anti-rollback generation floor. Context and generation counters
are locally bounded at 2,147,483,647; overflow is refused, not wrapped. This is an implementation
bound, not a new trading-risk setting.

`UstsS2RestoreCheckpoint` first spends readiness and reconciliation. It requires:

1. Known schema, positive bounded generation and positive broker day/start equity, with peak at
   least the day start. A deposit/withdrawal is not inferred from a changed baseline.
2. Exact account and environment agreement.
3. A supplied assertion that a separate storage adapter verified integrity.
4. Generation at least the trusted minimum.
5. For already retained data: same day/baseline, no lower peak and no cleared latch. Repeating
   a generation requires an identical payload; a newer generation cannot weaken retained facts.

A successful restore updates the generation floor but does not connect, reconcile or arm. A failed
restore preserves the old retained facts while invalidating recovery readiness. A checkpoint with a
new day or capital baseline is refused; this helper does not implement a reset/cash-flow policy.

`UstsS2ReconcileRecovery` accepts supplied whole-account and coverage verification only when the
account/environment, runtime context, loaded generation and broker day agree, the connection is
reported available, and unresolved-intent/unprotected-position counts are exactly zero. Negative
counts are invalid. Every failed reconciliation invalidates an earlier one. A disconnect/reconnect
cycle spends proof and requires a new reconciliation.

`UstsS2RecoveryPrerequisites` is true only for loaded, connected, reconciled state without a daily
latch. **It is not a trading gate or authorisation.** It has no verified freshness timeout, audit
health, mode selection, account classification, instrument/risk check or manual authorisation.
There is no automatic protection action; whole-account evidence is supplied, not measured here.

### Trust and lifecycle limits

- `integrity_verified`, `whole_account_verified` and `coverage_verified` are caller assertions,
  not cryptographic validation or broker evidence. No file is read or written by these helpers.
- The generation floor must come from a trustworthy retained source. A cold process supplied
  only an old checkpoint and floor zero cannot detect that a newer checkpoint once existed.
- Context uniqueness/advancement across actual process restarts must be implemented by the
  future lifecycle/storage owner. The checkpoint deliberately carries no live authorisation.
- Initialisers are constructors for new objects, not recovery/fault-reset commands. Reinitialising
  an active object would discard its retained facts. A future coordinator must enforce lifecycle
  ownership; public MQL structs are not a hostile-caller security boundary.
- The retained checkpoint is last-known state only. Current equity, peak updates, manual positions,
  stops, deals, pending orders, missed intervals and cash flows require independent native observation
  and reconciliation. This module does not reconstruct missing data.

## Event-outbox contract

The 32-slot FIFO stores sequence, supplied observation timestamp, event kind, numeric reason code
and canonical index (`-1` for account-wide, otherwise `0..9`). Account/environment/context/config
version belong to the queue envelope and must accompany the event when a future adapter writes it.
No free-form payload or automatic terminal/user identifier is collected. The reason-code vocabulary
still needs a versioned cross-module registry before production use.

- Positive nondecreasing supplied timestamps; ties allowed. Unknown kind, negative reason and
  invalid index refuse the append and latch an audit fault. These timestamps are not a measured
  clock or proof of broker freshness. Clock-domain changes need a separate policy.
- Sequence starts at one. Appending consumes a sequence only when space exists and input is valid.
- A full queue refuses the new event and retains all existing events. The audit fault is sticky.
  The rejected event itself is not retained; no lossless-history claim is made.
- Peek is non-destructive and clears its output when empty, avoiding stale-output reuse.
- Acknowledgement requires exact account, environment, runtime context, config version and oldest
  sequence, plus a separately supplied verified-durable-write assertion. A receipt with the wrong
  identity/order or an unverified write removes nothing and latches an audit fault.
- Draining cannot clear a fault. A healthy FIFO can wrap repeatedly without reusing sequence numbers.
  Exhausted sequences refuse further appends; there is no wraparound.
- `EventsDrained` means ready + empty + no detected fault only. A freshly constructed empty queue
  satisfies it; it proves neither filesystem health nor that a checkpoint exists. It must never be
  used as the sole persistence/entry gate.
- An audit fault does not prevent attempts to queue and drain later records. It must prevent new
  entries in a future integrated gate, never position management. That operational gate is not yet wired.

The queue owns no disk writer, encryption, hash chain, crash-consistent sequence store, background
worker or notification sink. Pending in-memory events can be lost on process death. Fault recovery
requires an explicit, later reconciliation policy; no unsafe automatic healing is implemented.

## Exact-source tests

The existing C++ shim inlines the exact headers/probes, validates source directives and allowed
calls, compiles with warnings-as-errors and undefined-behaviour sanitisation, then checks summaries.
A width assertion now refuses a C++ host where `long` is not 64-bit, because MQL5 `long` is 64-bit.
This shim requires a compatible host (the current Linux sandbox qualifies); it must not silently
substitute narrower Windows C++ integer semantics. Native Windows MetaEditor evidence is separate.

Actual outcomes:

| Probe | Assertions passed |
|---|---:|
| Existing account detector | 24 |
| Existing instrument book | 98 |
| Existing quote pipeline | 54 |
| New recovery state | 67 |
| New structured event FIFO | 544 |
| Joined five-header scenario | 27 |
| **Total exact-source assertions** | **814** |

Event tests include capacity below/at/above, ordered acknowledgement, failed-write retention,
cross-account/environment/config/context rejection, duplicate acknowledgement, timestamp rollback,
sequence exhaustion, sticky faults and 100 healthy append/peek/ack/drain cycles across ring wraps.
Recovery tests include exact generation floor, lower/newer generations, repeated-generation payload
conflict, missing integrity/scope/day/baseline, independent target and drawdown locks, peak boundaries,
restart context, connection loss, missing coverage, pending intents and unprotected positions.

The joined scenario compiles all five headers together, distinguishes event writes from checkpoint
restoration and checkpoint restoration from reconciliation, then checks instrument switch/restart,
cold quote state, missing coverage, old context and a target lock. Management **eligibility** remains
independent; these assertions do not prove actual protection or executable broker access.

**28/28 deliberate safety mutations caught**, including all nine earlier foundation mutations
and nineteen new changes: skipping integrity/floor gates, dropping either latch, weakening readiness
locks, preserving reconciliation after a restore attempt, reusing contexts, ignoring unresolved or
unprotected counts, inferring a new day, accepting wrong-scope/order/unverified write acknowledgements,
healing faults by draining, and accepting timestamp rollback.

## Reproduction and evidence labels

```sh
python3.13 -B EA/Tests/Stage2Foundation/check_native_sources.py
# Full offline/native-portable/Backend regression:
python3.13 -B EA/Tests/run_offline_checks.py
sha256sum -c LocalData/DELIVERABLE-DIGESTS.sha256
```

The `.mq5` sources are compile-only handoffs subject to the existing
[T7 operator gates](../Installation/OperatorEvidenceTasks.md). **Never run an `.ex5`, attach these
fixtures to a chart or enable Algo Trading.** No gate is unlocked by this increment.

None of the new native sources is MetaEditor-compiled, native-runtime-tested, DEMO VERIFIED or
LIVE VERIFIED. The next safe work is a native checkpoint codec/storage adapter with torn-write,
corruption, disk-failure and restart tests, plus a non-sending intent interface and lifecycle
coordinator. Stage 2 is still partial. No operator credential, broker access or purchase is needed
for the next sandbox-safe implementation work.


## Subsequent safe continuation

The [checkpoint codec](Stage2CheckpointCodecChecks.md) now implements the bounded daily-state
envelope with 251 portable assertions and 8 additional caught mutations. It does not replace
the trust requirements above or implement filesystem durability. The reconciled compile-only
foundation scaffold remains non-runnable; its five supplied source tests also pass unchanged.
