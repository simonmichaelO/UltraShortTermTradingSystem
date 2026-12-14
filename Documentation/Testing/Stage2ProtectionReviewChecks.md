# Independent no-send protection review — contract before implementation

## Baseline and bounded goal

Continue clean local `9c55354b35648a0e05d28770784765b0007532c9`; preserve all newer work,
protected EA, working Paper application/data, prior tests and broker/stage gates. Implement an
independent **advisory source path** for existing-position protection review, integrated into the
same recovery owner but not dependent on ready state, root/storage health or entry selection.
This is not an order sender, real protection loop, structural strategy or runtime/EA installation.

## Contract

1. A default-refusing source supplies a bounded whole-account observation: explicit scope/demo-or-
   paper/config identity, positive revision/time, completeness/connection, and up to 32 positions.
   Capacity is a diagnostic bound, not a new position limit (the approved entry limit stays five).
   Each row retains ticket, configured instrument index (0–9 or -1 for outside coverage), origin
   (manual/EA/other), side, positive quantity, executable bid/ask integer ticks, observed broker stop,
   optional qualified structural stop candidate and broker stop/freeze distances in the same ticks.
   No terminal/API/clock/file/network/broker reads; no production source is installed. Source flags
   and readback equality are not authentication or broker confirmation.
2. Caller supplies expected identity, observation time and bounded freshness allowance (1–60,000 ms,
   an input-validation bound, not an approved operational freshness policy). Reject absent/partial,
   stale/future, disconnected, wrong-scope/config/environment, invalid revision/count/quantity/side/
   prices/distances and duplicate tickets. Bounds avoid arithmetic overflow. Never silently ignore
   exposure above five or outside the ten configured instruments. Continue reviewing independent
   valid rows when another row is malformed; invalid/duplicate rows yield no stop suggestion.
3. Derive one advisory row per supplied position: keep confirmed protective stop, suggest attaching
   an available qualified candidate, suggest tightening an existing stop, or require emergency
   assessment when protection cannot be established. Never widen an existing stop; BUY stop moves
   only up and SELL stop only down. Candidate must remain on the protective side of executable bid
   (BUY) / ask (SELL), satisfy both supplied stop and freeze distances, and be no worse than an
   existing protective stop. Invalid/absent/worse candidates never remove an existing stop.
4. Missing/breached/invalid stop or unsupported exposure remains an emergency-assessment requirement
   even when an attachment is suggested: a suggestion is **not acknowledged broker protection**.
   Manual/EA/other positions are separately identified and all configured positions are reviewed,
   independent of the currently selected entry symbol. No invented emergency flatten/cancel policy,
   risk-sizing change, arbitrary fallback stop, nominal-break-even or profitability claim.
5. Require a second exact source observation before returning a reviewed report. Changed/failed
   second observation clears every suggestion; no mixed snapshots, stale report reuse or fallback.
   Output initialises fail-closed (including global emergency-assessment required on source failure),
   always blocks entry authority and never represents an actionable
   request, submission, result, or permission. No durable state, request ID, root floor or lifecycle
   generation advances. No replay/acknowledgement/restore semantics.
6. `UstsS2RecoveryOwner::ReviewProtectionOnly` always revokes local Paper intent, then invokes this
   independent path without a recovery Gate/authority/file call. It works on unopened, healthy,
   faulted, closed or diagnostic-only owners, never changes ready/fault state or restores mode,
   proofs or selection. Existing management eligibility/Off cancellation stay independent.
7. Exact-source C++17/UBSan tests cover arithmetic boundaries, both sides, all origins/instruments,
   all malformed source/row/candidate cases, independent per-row review, input immutability, second-
   read changes and owner states. Compile/execute semantic mutants and count only intended assertion
   failures. Use separate host processes to show no persisted suggestions/automatic action/replay;
   stateless review has no file-publication/death transaction to test. Preserve prior tests and run
   broad available regressions, reporting missing dependencies honestly; no network/install.
8. Update implementation/handoff/project/architecture/checklist/report; preservation/link/whitespace
   review and local commit only. No remote push, terminal/collector/probe/order/position mutation,
   EX5, credential/login, deployment, policy approval or new operator task.

## Non-goals and gates

Actual broker stop establishment, independent real-time scheduling, emergency procedure approval,
structural/volatility candidate qualification, whole-account monetary risk/margin/correlation,
production authenticated observations, native/Windows compilation and staged evidence remain open.
This diagnostic does not supply evidence to the existing entry-proof provider and never grants
entry readiness. All 10/40/70% and daily rules, T0–T2/T7, D-007 and G1/G2/G3 remain unchanged.
The protected EA remains INIT_FAILED/empty-tick. Complete product and Stage 2 remain unfinished.

## Results

Implemented from the stated baseline. New `UstsProtectionReview.mqh` is self-contained through
the existing checkpoint identity validator. The same recovery owner exposes `ReviewProtectionOnly`:
local Paper intent is revoked, then the independent source review runs with **no root Gate, file
call or ready/fault prerequisite**. No old lifecycle transition, floor, proof or acknowledgement is
changed. It does not feed or replace the existing entry-proof source and cannot grant readiness.

### Exact-source evidence

`python3.13 -B EA/Tests/Stage2RecoveryOwner/check_protection_review.py` — **exit 0**, approximately
**59.5 seconds**, **340 assertions / zero failures**, **25/25 semantic mutations** compiled, executed
and failed intended assertions, plus **seven fresh-process checks**. Actual guarded `.mqh` source is
compiled as C++17 with warnings-as-errors and UBSan through the existing finite translator. This is
not MetaEditor/MQL5/Windows evidence. Log: `/home/user/paper-runtime/protection-final.log`.

Coverage includes:

- Both sides, all ten configured instruments and all three origins. Manual positions are never
  filtered out by selected entry instrument; 32-position capacity never truncates at the five-entry
  limit. Outside-coverage exposure is retained as emergency assessment, not silently ignored.
- Canonical expected scope/config/demo-or-paper identity; complete connected observations; inclusive
  freshness boundary and invalid/stale/future timestamps. Integer tick/quantity bounds and timestamps
  up to signed-long maximum execute without UBSan overflow. Supplied freshness bounds are not a
  real trusted clock or an approved broker-data freshness policy.
- Missing, breached or invalid stops remain emergency-assessment requirements. A valid candidate for
  an unprotected row is an attachment **suggestion**, not confirmed protection. Unknown source status
  also keeps the report's global emergency-assessment flag true, even with no trustworthy rows.
- Strict monotone BUY-up / SELL-down stop suggestions. Bid/ask liquidation side, zero/breached stop,
  no candidate, stale/forward candidate, stop-distance equality and conservative **strictly beyond**
  freeze-distance boundary. Existing protective stops are kept when candidates fail; no fallback,
  widening, order, partial close, sizing, trailing strategy or break-even assertion is invented.
- Duplicate aliases invalidate **both** rows; other valid rows are still reviewed. Malformed rows
  cannot starve remaining positions. Every report starts cleared; no prior suggestion survives a
  failed/changed source. Second reads compare every active field; source bytes are not mutated.
- Owner integration on unopened, ready/Paper-requested, root-faulted, closed, unavailable-authority
  and backup-diagnostic instances. File-call/authority-call counts, exact files/root and fault state
  are unchanged; mode/selection revoke; no ready state is granted. Independent all-symbol management
  eligibility and prior Off semantics remain intact.
- Seven host invocations: review → missing source → review → changed stop → review → faulted owner
  → closed owner. Each is a fresh process with no persisted review/suggestion state and zero review
  file calls. This is a **stateless** advisory operation: no publication/commit transaction exists,
  so these are not described as crash-durability or death-window tests.

The first mutation attempt to remove `distance <= 0` survived because nonnegative freeze distance
already rejects it: that redundant mutant was **not counted**. It was replaced by an independently
observable wrong-quote-side mutation. A test edit initially asserted the wrong global emergency
value for protected KEEP rows; corrected test expectation, not production stop logic. Final 25
mutants all compile/execute and fail assertions; no compile error or non-execution is counted.

### Fresh broader regression

Command: `python3.13 -B EA/Tests/run_offline_checks.py` — final attempt approximately
**474.9 seconds**, exit **1**, no timeout. The full runner now registers **25 script checkers**
(22 EA/native, three Backend mutations).
The fresh broad attempt passes **986 offline units across 23 suites, five protected scaffold guards
and all 22 EA script checkers**, including retained owner **207/17**, proof **173/17**, archive
**2,138/18**, backup **868/18**, all their existing process scenarios, this protection suite and the
four integrated supplied-fiction kernels. **The full runner is not green**: it exits **1** when the
first Backend mutation checker cannot collect due to missing `fastapi`.

Direct `PYTHONPATH=Backend python3.13 -B -m pytest Backend -q`: **exit 2**, **13 collection errors**,
missing `fastapi`/`pyotp`. Separate attempts of the other two Backend mutation checkers each exit
**1** at collection. No fresh Backend pass/mutation-success count is claimed; historical successes
are not substituted. No package download/install or environmental workaround.

In `Frontend/`, `npm run test:paper` passes **25 tests / exit 0**; `npm run build:paper` exits **127**
(`vite: not found`); `npm run test:paper-browser` exits **127** (`playwright: not found`). No preview,
service or actual Paper data was opened/reset/restarted. Logs: `/home/user/paper-runtime/protection-`
with suffixes `full-final.log`, `backend-final.log`, `backend-mutants-final.log`, `js-final.log`,
`build-final.log`, `browser-final.log`.

### Preservation and scope limits

Preservation review against the clean stated baseline passes: **25 pre-existing native headers**
(all except the explicitly extended owner), including all **22 original headers** from `af9efc9`,
all old C++ assertion/process fixtures, protected non-runnable scaffold, **ten EA placeholders**,
tracked Backend/Frontend/LocalData and all **18 frozen standalone deliverable digests** remain exact.
**665 relative Markdown file links** resolve (anchors not independently validated); whitespace passes.
Review log `/home/user/paper-runtime/protection-review-final.log` records results and source hashes.

This is a **review integrated into the source-only owner, not installed protection**. Actual broker
confirmation/requests, ongoing independent scheduling, structural candidates, monetary whole-account
risk/margin/correlation, pending exposure reconciliation, approved emergency procedure and trusted
observations remain unimplemented/unqualified. Reports are advisory, entry-blocked and never request
or result authority. Source flags/equality do not establish authenticity; default provider refuses.
Native runtime/Windows, full project and Stage 2 remain unfinished. No risk, stage, broker or operator
gate changed; no terminal read, collector/probe, broker mutation, EX5, credential/login, deployment,
dependency install, external request or remote push.
