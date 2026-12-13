# Stage 2 — bounded audit-history catalogue and verification

## Delivered scope

Added [`UstsAuditHistory.mqh`](../../EA/Include/USTS/Recovery/UstsAuditHistory.mqh) and [portable codec/store/verification/crash tests](../../EA/Tests/Stage2AuditHistory/), without modifying earlier native headers or the non-runnable EA scaffold.

This closes a **bounded coverage gap** in the earlier audit writer: a recovered empty FIFO no longer suffices when the new history verifier is used. Every indexed historical event file is read and compared with the expected full record, including records no longer in the queue. Missing, corrupt, conflicting or partial historical files refuse verification.

Coverage is deliberately **64 consecutive audit events from sequence 1**, not unlimited production history. Capacity exhaustion blocks instead of evicting, resetting sequence numbers or silently starting a new history. This is a local source/test bound, not a position/risk limit. No EA invokes the verifier or indexed drain; the old lower-level drain remains unchanged and does not automatically gain catalogue verification.

## TFAH1 format and store

The separately versioned TFAH1 catalogue contains:

- Catalogue generation, opaque account alias, `demo`/`paper`, configuration revision and count.
- Complete expected TFAL1 event identity/payload for every covered sequence, beginning at 1: original context, sequence, supplied time, kind, reason and instrument.
- Canonical unsigned decimal/pipe ASCII framing, Adler-32 and one LF, bounded to 16,384 bytes.

Generation equals count plus one: generation 1 is the explicitly constructed empty genesis catalogue, then each new record advances both generation and count. All unused rows are explicitly initialised before copying; no uninitialised host-test booleans are relied on. Parsing rechecks shape, signed-long limits, scope/environment, exact contiguous sequence, monotonic context/time, bounded count and checksum. A complete record from the catalogue can be independently compared with its `.evt` file; no free text or secret is included.

Immutable files use `tickframe_ah_<alias>_<environment>_<config>_<generation>.part` / `.idx`. Save checks a supplied predecessor, permits exactly one appended record, rejects rewriting the earlier prefix and checks write/flush/close plus candidate/final closed-file readbacks. It does not overwrite, delete, scan or infer latest/fallback generations. Existing candidates/finals refuse; catalogue-save idempotency is handled by **explicitly loading the already published exact generation**, not by guessing a successful retry.

An initial save is permitted only for empty generation 1. This is a trusted caller's explicit genesis assertion, not automatic account bootstrap. Loading requires exact scope/config/generation, supplied floor and explicit provenance verification; output validity is revoked on failure. The provenance flag is a caller assertion, **not authentication**. A stale external floor, forged catalogue and forged event files cannot be made trustworthy by Adler-32 or local readback.

## Binding catalogue to recovered queue

`UstsS2VerifyOwnedAuditHistory` requires a ready, non-faulted Off-only owner, a valid catalogue and verified supplied provenance. It binds account/environment/config to the queue and computes its acknowledged prefix as `next_sequence - pending_count - 1`.

- The catalogue must cover that entire prefix; gaps, rollback and unknown pre-genesis acknowledgement history refuse.
- It may be **exactly one pending head record ahead**, to represent a catalogue save that succeeded before queue-removal persistence/reply. That extra record must match the exact queued head and original audit context.
- It cannot run ahead of an empty queue or more than one pending record ahead.
- Each covered record must have compatible context/time, no ambiguous `.part`, and a bounded complete `.evt` readback equal to its expected canonical payload.
- Empty queues are verified too. Their previously acknowledged files are not skipped.

The verifier itself is a non-mutating predicate: false is not an automatic fault latch if called alone. `UstsS2DrainWithAuditHistory` uses it as a mandatory precondition and freezes the owner on a failed history check, even on an empty queue. A future integrated lifecycle must not treat readiness of the older owner alone as proof of verified historical coverage.

The trusted catalogue object must come from a trusted exact load/construction. In-memory verification does not reread the catalogue's own file on each call; deletion of that file is detected by the next exact load. Record checks are observations under the external single-writer/no-interference premise, not a concurrent atomic filesystem snapshot or tamper-proof retention service.

## Log → catalogue → queue transaction

The indexed wrapper clears both output attempt/acknowledgement values first. It verifies the existing catalogue/files, then:

1. Saves/verifies the independent exact oldest TFAL1 record.
2. Appends that expected record to a new immutable TFAH1 generation, reports the attempted generation and checks readback before publishing the updated catalogue object.
3. Uses the earlier exact-record audit drain to reverify the log and commit queue removal in a new TFLS1 snapshot.
4. Returns an acknowledged sequence only after the queue-removal snapshot commits.

If the catalogue is already one head ahead after trusted recovery, the wrapper reuses that matching indexed record rather than adding it again. No record is removed or guessed. Save failure freezes the owner; an old catalogue remains published if its attempted save failed, while a successfully saved catalogue stays one ahead if queue-removal persistence fails. The attempted index generation is exposed for an **external trusted reconciliation decision**, not automatic fallback/retry.

All lifecycle/storage/audit faults, unresolved proposals, original record identities, counters and daily peak/latches are retained. No mode/selection/connection/proof/arming interface is added. A verified catalogue is not an order outcome, risk release, authorisation or proof of native account protection.

## Tests actually run

From the repository root, with Python 3.13 and g++ using a 64-bit host `long`:

```sh
python3.13 -B EA/Tests/Stage2AuditHistory/check_audit_history.py
python3.13 -B EA/Tests/run_offline_checks.py
sha256sum -c LocalData/DELIVERABLE-DIGESTS.sha256
```

**257 exact-source assertions passed**, joining the real catalogue, independent audit writer, Off-only owner, snapshot adapter and FIFO source over the confined simulated file API. Coverage includes:

- Codec roundtrip, all strict truncations/single-byte corruptions of the small fixture, resealed malformed numeric/semantic fields, full 64-record capacity and signed-long maxima.
- Two sequential indexed drains; exact original contexts/instrument encoding; verification of acknowledged records after the queue empties.
- Missing/corrupt/oversized/different resealed payload/ambiguous historical record rejection, including an old record rather than just the latest one.
- Untrusted provenance with no I/O; empty drain still reads history; rollback/overshoot, unknown acknowledged genesis prefix and changed expected record refusal.
- 19 catalogue open/write/flush/close/size/read/corruption/publish/racing-destination failure points, verified generation zero and closed handles.
- Five joined index/queue-save failures: no acknowledgement, retained queue, correct old versus newly committed catalogue and frozen-owner retry refusal.
- Exact-load floor/partial quarantine, no overwrite, append-only predecessor comparison, contiguous sequence/generation checks and no history eviction at capacity.

**10/10 compiling mutations were caught by assertion failures**: skipped checksum, rewriting an earlier catalogue record, bypassing historical verification on empty queues, ignored payload mismatch/partial quarantine/coverage floor/provenance, ignoring index-save failure, early catalogue publication and acknowledgement despite queue-save failure. Compiler rejection is not counted as caught mutation.

The first portable run exposed uninitialised booleans in unused catalogue rows during structure copying. Added explicit production initialisation and reran under the existing undefined-behaviour sanitizer. A test-only mutation initially failed `-Werror` for indentation; fixed its syntax before counting it. Final results contain no sanitizer/compiler failure.

### Independent-process tests

Normal completion plus five process-death/reply-loss windows cover:

| Window | Verified behaviour |
|---|---|
| After event log publication, before catalogue save | Exact existing log can be verified and newly indexed before dequeue |
| Before catalogue publication | Partial index retained; exact attempted generation and stale-floor fallback refuse |
| After catalogue publication, before queue save | Exact loaded one-ahead catalogue matches pending head; recovery commits removal without duplicate index record |
| After queue-snapshot publication | Already removed head is not logged/indexed/acknowledged twice |
| After successful indexed drain, reply lost | Same retained state and no duplicate prefix acceptance |

The harness loads explicit catalogue/snapshot generations and supplied floors in new processes, independently checks literal TFAH1 bytes with Python `zlib.adler32`, retains original snapshot bytes and checks no restored authority or lost proposal/daily facts. After successful recovery it drains the remaining record, restarts with an empty queue and verifies the history. It then deletes the **first acknowledged `.evt`**, starts another process and confirms verification refuses and the indexed wrapper freezes with zero acknowledgement. No automatic trusted-floor allocation is claimed.

These are process-death/host filesystem tests, **not OS/device loss, native Windows/MT5 rename/locking/ANSI, concurrent-writer or power-loss durability evidence**.

### Full regression and preservation

- **986 offline Python tests** across 23 suites, **5 unchanged supplied scaffold guards**, **13 script checkers** and **240 Backend tests** passed.
- Older portable native counts 46/59/66 and mirrors 94/79 remain passing.
- Cumulative exact-source assertions: **3,043 + 257 = 3,300**; mutations: **93 + 10 = 103/103**.
- **18 frozen digests**, **3 supplied patch payloads** and **25 earlier native headers** remain byte-identical.
- One existing telemetry dependency deprecation warning remains. Ephemeral FastAPI test dependencies were restored from the unchanged requirements after preflight; no tests/dependency declarations were weakened.
- No current frontend/browser or MetaEditor compile is claimed. The empty native type-check handoff is unexecuted.

## Remaining work and gates

This is bounded integrity/coverage source, not an authenticated unlimited archive. Signed/MAC-root provenance, durable context/generation/floor reservation, single-writer exclusion, exact recovery-generation selection, archive segmentation/retention/backup and native scheduling/storage verification remain outstanding. It cannot adopt already acknowledged but unknown prehistory by silently declaring a new genesis. A production migration/recovery policy needs explicit trustworthy evidence and approval where applicable.

Earlier low-level APIs remain unchanged; callers could bypass this new wrapper. Exclusive trusted ownership and eventual mandatory lifecycle integration remain requirements. Emergency position protection must remain independent of entry/logging availability; it is not implemented here.

No terminal/account/quote read, broker request/order, `.ex5` execution, deployment, purchase or GitHub push occurred. No risk setting or T0–T2/T7, D-007, demo G1/G2/G3 or stage sign-off changed. No new owner PC task or credential is needed for safe source work. The system remains unfinished and must not be deployed.
