# Stage 2 foundation — implemented increments and evidence

## Status

**Partial implementation, not a finished trading system.** These modules consume supplied
facts only. There is still no chart-attached production EA, broker adapter, live tick cursor,
position-protection loop, native checkpoint, or operational command bridge. No Stage 2 exit
gate is signed off. The Stage 1 account evidence remains open.

This increment extends [S2-01](Stage2AccountDetectorChecks.md) with an instrument book,
a quote-aggregation foundation, and exact-source portable checks. It does not replace the
existing offline reducers or modify any digest-pinned walkthrough.

**Subsequent S2-04 increment:** [recovery and event-outbox checks](Stage2RecoveryAndEventsChecks.md)
now add supplied-checkpoint validation, a bounded memory-only event FIFO and a joined five-header
scenario. The original counts below describe S2-01–03; current exact-source totals are **814
assertions and 28/28 mutations caught**. Durable native storage is still not implemented.

## Acceptance criteria and implementation

### S2-01 compile-only source

- [`UstsAccountDetectorCheck.mq5`](../../EA/Tests/Stage2AccountDetector/UstsAccountDetectorCheck.mq5)
  includes the existing header and exercises 24 synthetic assertions: demo/hedging approval,
  refusal precedence, unknown facts, real/contest refusal, permission and figure boundaries.
- Its Python checker now reports **94 checks, 0 failures** (the earlier 78 plus probe structure).
- The exact header and probe pass **24 assertions** in the portable C++ shim.
- Native MetaEditor compilation has **not** been performed for this new source.

### S2-02 instrument book

Source: [`UstsInstrumentManager.mqh`](../../EA/Include/USTS/Instruments/UstsInstrumentManager.mqh).

- Fixed ten canonical names, all initially unmapped and deselected.
- A caller supplies an exact broker name as an observed mapping; this module cannot verify
  that claim. No suffix guessing, normalisation, substitution or terminal discovery.
- Invalid index, empty/overlength name and duplicate broker mapping are refused before mutation.
  The 31-character bound is local input validation, not an observed broker property.
- A recorded binding is immutable within the book. An idempotent repeat succeeds, but a different
  name or an attempt to erase the binding is `MAPPING_LOCKED`. This prevents silently redirecting
  an already-selected instrument. Initialise a fresh book on account/connection context changes;
  wiring and enforcing that lifecycle is still outstanding.
- Only one observed mapping may be selected for **entry candidacy**. Failed selection leaves the
  previous selection intact; repeated selection is idempotent; clearing removes candidacy.
- Management **eligibility** remains true for all ten canonical instruments after a switch,
  clear or missing mapping. This is not an implementation of position management.
- `MayEnter` is NOT trading authorisation: arming, account scope, pending/unresolved requests,
  session, freshness, costs, portfolio risk and daily protection gates remain necessary.
- This helper does not implement the dashboard's requested/acknowledged/effective transition.
  Do not wire dashboard requests directly to `SelectActive`.

Evidence: [`check_instrument_manager.py`](../../EA/Tests/Stage2InstrumentManager/check_instrument_manager.py)
**79 checks, 0 failures**; exact-source
[`UstsInstrumentManagerCheck.mq5`](../../EA/Tests/Stage2InstrumentManager/UstsInstrumentManagerCheck.mq5)
**98 assertions, 0 failures** through the portable C++ shim.

### S2-03 supplied-quote aggregation

Source: [`UstsTickPipeline.mqh`](../../EA/Include/USTS/Data/UstsTickPipeline.mqh).

- One isolated pipeline per supplied exact symbol; 1,000 / 5,000 / 10,000 ms windows.
- Positive, nondecreasing supplied timestamps and positive bid/noncrossed ask required.
  Timestamp ties are allowed: several genuine observations may share one millisecond.
  This helper does not deduplicate terminal cursor replays.
- Bid OHLC, observed maximum spread and observation count only. No volume inference,
  order-flow estimate, executable-price guarantee or invented quotes.
- Half-open intervals: the quote exactly at the boundary belongs to the NEW forming bucket,
  not the completed bucket. Completed buckets never include future observations.
- A bucket is completed only when a successor observation arrives. No wall-clock flush and
  no claim that a last forming bucket is closed. Output keeps only the most recent completion;
  the caller must consume every accepted observation, not poll once after a batch.
- Gaps count wholly empty intervals; no synthetic OHLC is generated for them. No inference
  of market closure from a gap. Earlier missing coverage before the first tick is unknown.
- Invalid, rolled-back and capacity-exhausted input leaves all state unchanged. Completion
  pulses must be consumed ONCE and only following `TICK_ACCEPTED`, never following a refusal.
- Preflight capacity checks apply to all windows before any is advanced. A new interval
  can recover from a full forming counter without overflow. Restart is deliberately cold.

Evidence: exact-source
[`UstsTickPipelineCheck.mq5`](../../EA/Tests/Stage2TickPipeline/UstsTickPipelineCheck.mq5)
**54 assertions, 0 failures** through the portable C++ shim, including immediately before/at
an interval edge, rollback, ties, gaps, no-look-ahead and atomic capacity refusal.

Not implemented: CopyTicks ingestion, tie-aware per-symbol cursors, terminal clock checks,
verified price-grid conversion, session/freshness gating, H1/M5/M3/M1 bars, persistence,
intelligence or downstream shadow signals. A cold quote pipeline cannot reconstruct a missed
equity peak or authorise trading.

## Exact-source check and mutation evidence

[`check_native_sources.py`](../../EA/Tests/Stage2Foundation/check_native_sources.py) reuses the
existing portable string/Print shim and source allowlist from the earlier symbol-mapping check.
It inlines the exact headers into their probes, removes only the MetaEditor property for C++,
and compiles with g++ C++17, warnings-as-errors and undefined-behaviour sanitisation. The only
suppressed warning is unused parameters (the management-eligibility API deliberately does not
read the selection book). This is **not MetaEditor or MT5 execution evidence**.

The check also requires all **9/9 deliberate mutations** to fail assertions:

1. Refuse the approved demo mode.
2. Accept real money by skipping its mode gate.
3. Skip the leverage figure gate.
4. Allow entries on the old/deselected instrument.
5. Restrict management eligibility to the selected instrument.
6. Allow a recorded symbol binding to redirect silently.
7. Accept a timestamp rollback.
8. Move the aggregation boundary by one millisecond.
9. Replace a real gap count with zero.

During development this exact-source check found an enum-name collision the Python mirror
could not detect. The collision was fixed; no test was removed or safety condition relaxed.
The earlier Python structural-check quoting and split-index errors were also fixed before
acceptance. A passing mirror alone is not treated as source compilation evidence.

## Reproduction

From the repository root, with Python 3.13, g++, and the existing Backend test dependencies:

```sh
python3.13 -B EA/Tests/Stage2AccountDetector/check_account_detector.py
python3.13 -B EA/Tests/Stage2InstrumentManager/check_instrument_manager.py
python3.13 -B EA/Tests/Stage2Foundation/check_native_sources.py
PYTHONPATH=Backend python3.13 -B -m pytest Backend/tests/test_risk_limits.py -q
# Full offline and Backend regression, fails on the first real failure:
python3.13 -B EA/Tests/run_offline_checks.py
sha256sum -c LocalData/DELIVERABLE-DIGESTS.sha256
```

The unified runner correctly distinguishes the 23 unittest suites from the two portable-C++
script directories. Empty unittest discovery in those two directories returns Python 3.13 exit
5; they must be verified using their actual script checkers, not counted as passing test suites.
The initial broad discovery encountered those two empty-directory exits; the completed unified
run then passed the real suites and all three older native-source script checks separately.

Full regression result: **986 offline Python tests**, old portable C++ **46 / 59 / 66** checks,
new portable mirrors **94 / 79**, new exact-source **24 / 98 / 54**, mutations **9/9**,
Backend **240 passed** (165 existing + 75 new risk tests). One dependency warning reports the
deprecated `opentelemetry._logs` API; it is not a failed assertion. Pinned manifest: **18/18 OK**.
Frontend node-only regression (including offline replay): **19 passed**. Browser rendering was
not rerun and is not included in these counts.

## Operator boundary

The `.mq5` files are **compile-only fixtures**, not attachable production EAs. Under
[T7](../Installation/OperatorEvidenceTasks.md), when its prerequisites
are met, copy the headers preserving `MQL5/Include/USTS/` paths and compile the corresponding
probe in MetaEditor. Capture source identity, terminal/MetaEditor build and the full errors and
warnings panel. **Never execute the resulting `.ex5`, attach it to a chart or enable Algo Trading.**
This document does not unlock T7 or any broker-facing action. Until such evidence exists, all new
native sources are IMPLEMENTED + PORTABLY TESTED, **not NATIVE COMPILED, DEMO VERIFIED or LIVE VERIFIED**.
