# Stage 2 — Off-only commit-before-publication lifecycle owner

## Delivered scope

Added [`UstsDurableLifecycle.mqh`](../../EA/Include/USTS/Recovery/UstsDurableLifecycle.mqh) and [portable owner/crash tests](../../EA/Tests/Stage2DurableLifecycle/), separately from the existing native headers and non-runnable EA scaffold.

The new owner wraps a **limited set of no-send bookkeeping transitions**. It copies the last committed state, applies a transition to a candidate, saves a new TFLS1 generation through the existing adapter and only then publishes the new committed view and decision. It remains **Off-only**: no entry selection, mapping, connection/reconciliation/storage proof, mode change, arming, order, price/volume builder or terminal observation API exists here.

This is source-level commit-before-publication with portable filesystem tests, **not native MT5/Windows or power-loss durability evidence**. No EA invokes the owner. It does not automatically persist every transition of the complete trading system.

## Ownership and open protocol

`UstsS2InitDurableLifecycle` constructs a fresh instance only. It must never be used to repair a faulted/live owner. Public structs and supplied booleans are not a security boundary; one trusted, non-concurrent caller must exclusively own the object and file namespace.

Open requires an exact existing generation and trusted scope/environment/configuration, snapshot/context/request-ID/checkpoint floors, explicit provenance verification and a strictly newer runtime context. It:

1. Rejects reused/faulted owners and unverified provenance; it does not invent a blank account or bootstrap an empty store.
2. Loads the exact supplied snapshot. No directory scan, latest-generation inference or older fallback.
3. Uses the existing cold-restore contract to revoke authority, preserve daily facts/IDs/outcomes/faults, mark non-final proposals unresolved and retain old-context audit/pending storage.
4. Saves the advanced-context state as the following snapshot generation.
5. Returns ready/committed only after the save adapter's successful closed-file readback.

The local `ready` bit is temporarily set inside the synchronous open call to reuse the internal commit primitive; no concurrent/reentrant reader is permitted. External callers may observe readiness only after the operation returns.

The owner tracks last committed generation, attempted generation, pending candidate, last store result and a sticky owner fault. A failed save freezes the owner, retains the old committed snapshot plus attempted candidate, publishes no successful transition decision and refuses retries/reopen on that instance—even if the injected failure clears or no file was created. Read-only diagnostic output validity is revoked while frozen. Pending state is retained for diagnosis, never acknowledged as committed by the reader.

After a failed save, a final file may already exist. That is an **ambiguous acknowledgement**, not permission to retry or conclude nothing happened. An independently trusted recovery decision must select the exact generation, preserve spent floors/contexts and use a new instance. Older partial/final files are not removed or overwritten. Generation exhaustion blocks and faults instead of wrapping.

## Wrapped transitions

| Operation | Contract |
|---|---|
| Management proposal record | Cancellation/protection/close proposal bookkeeping only; uses existing ledger validation. ENTRY is refused, including when a caller would otherwise label it Paper. This owner has no fresh Paper prerequisite path. |
| Intent receipt | Exact scope/environment/config/context/ID validation; receipt is persisted but never treated as final settlement. |
| Simulated outcome | Uses the existing explicitly simulated reconciliation. Unverified/conflicting evidence can make a row unresolved; that changed refusal state is saved too. Prior known simulated outcomes are retained. |
| Queue event | Appends only in the current runtime audit context; old-context queues must not misattribute new events. Invalid/full/exhausted append faults are saved, not called successful appends. |
| Healthy drained audit rebind | Uses the existing explicit rebind helper and saves a pending new-context restart event. Refuses nonempty/faulty queues; does not drop or acknowledge anything. |
| Read committed snapshot | Diagnostic copy of a ready, non-authorising committed state, not a capability; it can become stale after the next operation. |

The outer `USTS_S2_DURABLE_COMMITTED` result means **the candidate state, including a possible refusal/fault, was saved/read back**. The separate decision says whether the ledger/event operation was accepted, unverified, conflicting, invalid or full. Neither result is an order receipt, broker outcome, risk release or independent audit-log acknowledgement. On an I/O failure, accepted decisions are not emitted. Refusals with no state change can return a diagnostic reason without writing.

The internal `UstsS2CommitOwnedState` primitive is for trusted wrappers, not an untrusted command API. It checks the candidate is Off, unmapped/deselected, disconnected, unreconciled and storage/checkpoint-unverified, then delegates retained-state compatibility and file checks to the previous snapshot adapter. The wrappers, not arbitrary caller-edited candidates, own transition semantics. Existing source helpers must not also mutate an externally shared copy behind this owner.

Known storage/lifecycle/audit faults may still be retained while management *proposal bookkeeping* proceeds; this is intentional and is not authority to send, manage an unrelated position or add risk. Entries remain unavailable. There is no fault-clear, audit acknowledgement/drain, daily reset, cash-flow policy, generation-floor setter or mode setter.

## Tests actually run

From the repository root with Python 3.13, 64-bit-host g++ and existing Backend test requirements installed:

```sh
python3.13 -B EA/Tests/Stage2DurableLifecycle/check_durable_lifecycle.py
python3.13 -B EA/Tests/run_offline_checks.py
sha256sum -c LocalData/DELIVERABLE-DIGESTS.sha256
```

**212 exact-source owner assertions passed.** These join the real lifecycle/ledger, TFLS1 codec and snapshot adapter source with the existing confined simulated file API. They cover:

- Open saves the advanced context before returning ready; published proposal bytes match the saved generation.
- Receipts remain non-final; simulated results remain simulated; conflicting/unverified outcomes persist unresolved state without erasing known outcomes.
- 19 open/write/flush/close/size/read/corruption/publish/racing-destination failure points: no candidate publication or successful decision, old committed generation/rows retained, pending generation retained, handles closed and no retry after a fault.
- Eight unsafe open/reuse scenarios, with a second open permanently blocked; untrusted open performs no file I/O.
- Candidate mode/storage/connection/reconciliation/checkpoint/selection/mapping proofs cannot be imported. Counter exhaustion cannot wrap.
- Entry/duplicate/stale/mis-scoped transitions refuse without I/O.
- Old-context queue appends refuse; faulty/nonempty audit cannot rebind; healthy rebind saves a pending restart event; queued records survive; full-capacity append retains all 32 rows and commits the overflow fault.

**10/10 compiling mutations were caught by assertion failures:** accepting failed readback, reusing a failed owner, exposing candidates before save, skipping the restart save, emitting success on I/O failure, bypassing initial provenance/no-I/O refusal, allowing a live mode candidate, appending in an old audit context, skipping rebind persistence and making receipts final. Compile rejection is not counted as caught mutation.

### Separate-process crash windows

A confined POSIX host shim injects immediate process death, without destructor cleanup, at five points around a proposal commit. The baseline generation 3 and advanced-context generation 4 are saved before the proposal attempts generation 5. Every recovery uses a **new process and explicit trusted generation/floor inputs**.

| Window | Observed host result |
|---|---|
| After candidate flush, before close | Partial retained; exact generation 5 recovery refuses |
| Immediately before rename/publication | Partial retained; exact generation 5 recovery refuses |
| Immediately after rename, before final readback | Complete generation 5 recoverable, despite no success reply |
| After final readback close, before owner publication | Complete generation 5 recoverable, despite no success reply |
| After successful owner return, before reply delivery | Complete generation 5 recoverable; lost reply does not permit duplicate ID acceptance |

A normal no-crash commit is tested too. Post-publication recovery saves generation 6, retains the proposal's original context/ID as unresolved, refuses duplicate IDs even under the new context, preserves prior simulated results, daily latches/high-water and all storage/audit facts, and never restores runtime authority. Every scenario refuses older generation 4 under supplied floor 5. Original generation 3 bytes remain unchanged. No test claims the shim updates a trusted external floor automatically.

These are application process-death/reply-loss checks on a sandbox filesystem, **not OS crash, storage-device loss, Windows rename/locking, native ANSI, concurrent-writer or MT5 scheduling evidence**.

### Full regression and preservation

- 23 offline Python suites: **986 tests passed**.
- Supplied non-runnable scaffold guard: **5 tests passed**, unchanged.
- **11 script checkers passed**; older portable native checks 46/59/66 and mirrors 94/79 retained.
- Backend: **240 passed**, one existing telemetry dependency warning.
- Cumulative exact-source assertions: **2,597 + 212 = 2,809**; mutations: **74 + 10 = 84/84**.
- All **18 frozen digests**, **3 supplied patch payloads** and **23 earlier native headers** remain byte-identical.

A dependency preflight found ephemeral FastAPI packages absent. Restored the unchanged `Backend/requirements-auth-test.txt` before running the complete regression successfully; no tests or dependency declarations were changed to bypass this. No current frontend/browser rerun is claimed. The empty native type-check handoff has not been compiled in MetaEditor or executed.

## Outstanding work and unchanged gates

This increment supplies a limited persistence owner, **not a trusted durable generation/context allocator**. Trusted provenance, spent-context reservation, anti-rollback floors, exact recovery-generation selection and single-writer exclusion remain external prerequisites; a stale caller-supplied floor is not made trustworthy by local readback. No automatic retry, fallback, fault repair or reset is implemented. File I/O remains synchronous and unbounded in latency.

Safe next work includes an independent durable structured audit writer and commit-before-drain acknowledgements, plus a formal floor/context handoff protocol and more integration/crash-window tests. Full native trading lifecycle ownership, Paper/entry qualification, account-wide protection, native Windows verification and production integration remain incomplete.

No terminal/account/quote read, broker request, order, `.ex5` execution, deployment, purchase or GitHub push occurred. The EA scaffold remains `INIT_FAILED` with an empty tick handler. Risk settings, Stage 1 evidence, T0–T2/T7, D-007 and demo G1/G2/G3 remain unchanged; no stage is signed off. No new owner PC task or credential is needed for continued offline source work. The system is **not ready to deploy or trade**.
