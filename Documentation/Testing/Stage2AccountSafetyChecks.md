# Joined whole-account safety review — contract before implementation

## Baseline and goal

Continue clean local `ece171f2094f296ae477b61ce056a590ea0929b9`. Preserve actual newer work,
protected non-runnable EA, Paper app/data, old assertions/mutations and all approvals/gates.
Join the independent protection review with an advisory monetary exposure/margin view in the same
recovery owner, using a single twice-read combined observation rather than unrelated snapshots.
No order sender, risk sizing strategy, source authentication or operational runtime is supplied.

## Required semantics

1. Default-refusing combined source supplies the existing complete protection observation plus
   positive floating-inclusive equity, nonnegative total account margin and one valuation per open
   position, exactly ordered/bound by ticket, quantity, stop, bid/ask already in that observation.
   Per-row valuation supplies an upward-rounded integer cash-cents upper bound for one tick times
   one atomic quantity unit, and a nonnegative cost/slippage reserve for the entire position.
   This conservative supplied conversion is not a broker/FX valuation implementation. Source must
   cover all account exposure and pending requests; flags/equality do not authenticate it.
2. Bound to 32 open and 32 pending rows. Review all manual/EA/other and configured/unconfigured
   instruments; no hiding offsetting BUY/SELL risks or excluding rows due to entry selection.
   Pending rows retain opaque positive ID, origin/instrument, positive slot reservation, nonnegative
   worst-case cash-risk/margin reservations, known/unknown state, and cancel-requested status.
   A cancellation request does not release anything, nor does an unknown outcome. No release,
   replay, acknowledgement or matching/reconciliation policy is invented. Ambiguous overlapping
   pending/position exposure is conservatively counted, not netted away.
3. Active remaining-stop risk derives from current executable liquidation bid (BUY) / ask (SELL)
   to protective observed stop, multiplied by quantity and the supplied cash/tick upper bound plus
   supplied cost reserve. Missing/breached/invalid stop, stale row, bad conversion, duplicate ticket,
   mismatched valuation binding, unsupported shape or arithmetic overflow makes risk unknown; never
   replace unknown exposure with zero. Valid other rows may still produce partial known totals,
   explicitly labelled incomplete. Attachment/tightening suggestions never reduce observed risk.
4. Compare integer cents without rounding a limit up: individual bound 10%, summed active+pending
   risk bound 40%, total account margin plus pending margin bound 70% of positive equity; review
   open-position count plus reserved slots against the existing five-slot budget. Ceilings are not
   targets; equality is within the ceiling, one cent/slot above is flagged. Pending individual
   worst-case reservation is also compared to 10%; aggregate is a gross sum, no correlation offset.
   Correlation/emergency margin, actual sizing and original-entry risk qualification remain open.
5. Values are bounded; arithmetic uses checked nonnegative addition/multiplication. Overflow refuses
   a complete total rather than wrapping/saturating or releasing reservations. Unknown/partial
   observations retain emergency assessment/entry block. Zero risk reservation may be valid but
   never cancels an unknown-state hold. The review never grants entry authority, even within limits.
6. Refactor only the common pure protection-report builder so both public reviews share identical
   per-position semantics. Existing `ReviewProtectionOnly` source calls, comparisons, counts and
   tested behaviour remain required. Combined review builds protection and risk from the same first
   observation, then demands exact equality of every active field in a second combined read.
   Changed/failed read clears ALL rows, totals and suggestions; no mixed snapshots or stale output.
7. `ReviewAccountSafetyOnly` on the existing owner revokes local Paper intent; no root Gate,
   authority/file/clock/terminal call or ready/fault prerequisite. It remains available on unopened,
   ready, root-faulted, closed and diagnostic-only owners; no lifecycle/floor/generation/ready/fault
   change or evidence feed into the existing entry-proof provider. No sender, actual protection,
   risk release, durable storage, automatic retry or policy change.
8. Exact-source portable C++17/UBSan tests, threshold/overflow/unknown/duplicate/cancellation/side/
   origin/coverage/second-read cases and owner integration; mutations count only after compilation,
   execution and intended assertion failure. Fresh-process stateless checks are not crash-durability
   tests. Preserve prior suites, attempt broad regression and report dependency failures honestly.
   Update implementation/handoff/project/architecture/checklist/report, review preservation/links/
   whitespace and commit locally only. No network/dependency install, push, broker action or EX5.

## Limits and gates

This is supplied-fiction source review, not installed account enforcement or authenticated market/
account evidence. Real monetary conversion/cost bounds, cash-flow treatment, broker-day/latches,
correlation, pending-to-position matching, emergency procedure, independent scheduling and actual
protection/runtime/providers remain open. No real/demo orders, terminal collection, credentials,
deployment or operator action. Approved 10/40/70%, daily rules, 16× target, five slots and ten-symbol
scope unchanged. T0–T2/T7, D-007, G1/G2/G3 stay locked as applicable; complete project/Stage 2 unfinished.

## Results

Implemented from the stated baseline. New `UstsAccountSafetyReview.mqh` supplies the joined
observation/report and default-refusing source. The existing owner now exposes
`ReviewAccountSafetyOnly`: revoke local Paper intent, then review independently of root/storage/
ready/fault state. It sends nothing and changes no lifecycle generation, root floor or proof.

The existing protection review now uses a common **pure report builder**. Its original 340 assertions,
25 mutation definitions and seven process checks are unchanged and freshly pass. The joined view
uses that same builder on its first combined observation, derives monetary totals from the observed
stops (not tighter suggestions), and only returns the report after a second exact combined read.
This is composition, not a caller-supplied report or a substitute for the entry-proof provider.

### New exact-source evidence

`python3.13 -B EA/Tests/Stage2RecoveryOwner/check_account_safety.py` — **exit 0**, about **95.0 seconds**;
**405 assertions / zero failures**, **32/32 compiled and executed semantic mutations**, and **eight
fresh-process checks**. Actual guarded native headers compile as C++17/UBSan with warnings-as-errors
through the existing finite translator. No MetaEditor, EX5, Windows or broker evidence is claimed.
Log: `/home/user/paper-runtime/safety-final.log`.

Coverage includes:

- All ten instruments plus outside coverage, both sides, manual/EA/other origins; gross addition,
  not BUY/SELL netting. Both 32-position and 32-pending capacities are exercised beyond the entry
  budget. Outside configured coverage remains a protection-assessment hold even with valued risk.
- Positive bounded floating-inclusive equity, account margin, exact ticket/quantity/observed-stop/
  bid/ask valuation binding, timestamp and supplied upper conversion/cost bounds. Missing, extra,
  mismatched, stale or invalid valuations never create complete zero-risk exposure. Other known
  rows retain explicitly incomplete gross totals; source bytes remain unchanged. Partial totals
  sum supplied conservative estimates; they are not proved lower bounds on actual loss.
- Original observed remaining-stop risk, integer multiplication by quantity and supplied cash/tick
  upper bound, plus whole-position cost reserve. Suggested attachments/tighter stops do not lower
  that risk; no proposed stop is counted as broker-confirmed. Unknown stop/risk retains assessment.
- All pending origins/instruments, cancel-requested rows, unknown outcomes (including zero cash
  reservations), invalid/duplicate pending IDs and unproved pending coverage. No cancellation or
  uncertainty frees risk/margin/slots. Duplicate aliases are excluded as unknown, not silently
  adopted; other valid rows remain counted. Conservative overlap with broker margin/positions is
  not netted or deduplicated without an independently proved reconciliation policy.
- Active and pending individual **10%**, gross **40%**, account-plus-reserved margin **70%**, and
  **five-slot** thresholds; equality and one-cent/slot above; fractional cents round the ceiling
  down. These are approved ceilings, not a sizing target or dynamic risk model. A complete view
  below all ceilings still has **entry_blocked=true**.
- Signed-long add/multiply exact maxima, explicit overflow refusal, distance×quantity and
  conversion multiplication overflow, cost addition overflow and aggregate overflow. Overflow
  keeps totals incomplete rather than wrapping/saturating into apparent safety; known row amounts
  can remain reported while aggregate completeness is false.
- Every active combined field is changed separately on the second observation (44 variants), plus
  first/second read failure, invalid caller context/envelope and missing whole-account coverage.
  Changed/uncertain reads clear every row, total and nested protection suggestion, leaving entry
  blocked and emergency assessment required. Observation equality is not authentication.
- Owner integration on unopened, healthy/Paper-requested, root-faulted, closed, absent-authority
  and retained-backup-diagnostic instances. Exact files/root, I/O/provider call counts, ready/fault
  state and independent management eligibility are preserved; local mode/selection revoke.
- Eight fresh host invocations: review → missing → review → changed conversion → unknown pending
  cancel → review → faulted → closed. No report survives across processes, no review file calls or
  automatic actions. These **stateless checks are not death-window/power-loss durability evidence**.

Initial harness issues were corrected without weakening the safety tests: a new local variable
name collided with an old mutation's text anchor (renamed only the new initializer parameter);
a test intended to cross signed-long overflow was a few cents below the boundary (corrected the
fixture); and a cancellation mutant triggered a compiler indentation warning (fixed the mutant's
bracing). None of those failed/non-executed attempts was counted as a caught mutation. Final 32
mutants all compile, execute and produce the intended assertion failure.

### Fresh broader regression and dependency limits

`python3.13 -B EA/Tests/run_offline_checks.py` — **exit 1**, approximately **674.8 seconds**, no timeout.
Before the dependency stop, **986 offline units / 23 suites, five protected scaffold guards and all
23 EA script checkers pass**, including owner **207/17**, proof **173/17**, archive **2,138/18**,
backup **868/18**, protection **340/25**, their original process scenarios and the integrated
supplied-fiction decision/execution/day kernels. The runner now registers **26 total script
checkers**, including three Backend mutation scripts. This is **not a full regression pass**.

The first Backend mutation script stops at collection (`fastapi` missing). Independent attempts
of access/storage mutation scripts each exit **1** at collection. Direct
`PYTHONPATH=Backend python3.13 -B -m pytest Backend -q` exits **2**, **13 collection errors** from
missing `fastapi`/`pyotp`. No fresh Backend test/mutation pass count or historical-pass substitution.

In `Frontend/`: `npm run test:paper` — **25 passed / exit 0**;
`npm run build:paper` — **127**, missing Vite; `npm run test:paper-browser` — **127**, missing
Playwright. No dependency install or version update. Existing preview/services and actual Paper
data were not opened, reset or restarted. Logs under `/home/user/paper-runtime/`: `safety-full-final.log`,
`safety-backend-final.log`, `safety-backend-mutants-final.log`, `safety-js-final.log`,
`safety-build-final.log`, `safety-browser-final.log`.

### Preservation and unfinished work

Preservation review against the stated baseline passes: **25 pre-existing headers** remain exact,
including all **22 original headers** from `af9efc9`; only the shared protection-builder extraction
and explicit owner extension alter earlier headers. Every prior C++ assertion/process fixture and
old mutation definition is preserved. The protected non-runnable EA, **ten EA placeholders**, tracked
Backend/Frontend/LocalData and all **18 frozen deliverable digests** are unchanged. **671 relative
Markdown file links** resolve (anchors not independently validated), and whitespace passes. Review
results and source hashes: `/home/user/paper-runtime/safety-review-final.log`.

No production observation/FX provider, actual remaining-risk guarantee under gaps, monetary
correlation model, dynamic sizing, original-entry risk qualification, free-margin/stop-out or
emergency-margin qualification, pending-to-fill reconciliation, day/cash policy, operational
scheduler or actual broker protection/enforcement is supplied. The source assumes supplied
upper-bound conversions/reserves; their correctness is **not** established by tests or equality.
Defaults refuse, entry proof remains separate/ungranted, all approved risk settings/stage/broker
gates remain unchanged. Full project/Stage 2 unfinished; no new operator task, terminal/broker/
EX5/credential/deployment action, dependency installation or remote push.
