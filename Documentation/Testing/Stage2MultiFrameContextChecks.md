# Stage 2 native multi-timeframe completed-bar context (M1/M3/M5/H1) — contract and evidence

**Status:** Source-level native intelligence measurement module only; **no calibrated trading signal, probability, profitability claim, or order/entry authority**. Protected `EA/Experts/TickframeFoundation.mq5` is untouched (`INIT_FAILED`).

## Contract

1. **Purpose and non-authority boundary**
   - `EA/Include/USTS/Intelligence/UstsMultiFrameContext.mqh` deterministically aggregates accepted completed 10-second buckets from `UstsS2IngressReport` (`windows[2]`, `width_msc = 10000`) into verified completed bars across four higher timeframes for ten independent instruments:
     - Frame 0: **M1** (`6 × 10s = 60,000 ms`)
     - Frame 1: **M3** (`18 × 10s = 180,000 ms`)
     - Frame 2: **M5** (`30 × 10s = 300,000 ms`)
     - Frame 3: **H1** (`360 × 10s = 3,600,000 ms`, explicitly **optional** higher-timeframe context per MasterSpecification)
   - Every report permanently enforces `entry_blocked = true`. Bounded retention (`USTS_S2_MF_BARS = 8` completed bars per frame) and minimum two bars for definability are finite memory/measurement bounds, **never** calibrated strategy parameters or entry thresholds.

2. **Strict left-edge / cold-start / post-gap partial-bar exclusion**
   - Just like `UstsCompletedFeatures`, the very first completed 10s bucket after cold start or any gap is discarded to prime the stream (`primed = false -> true`), because its left edge cannot be proved covered.
   - Higher-frame bar formation for frame `f` (`span` consecutive 10s slots) starts **strictly** on an aligned boundary (`interval_number % span == 0`). Consecutive 10s buckets arriving mid-bar while no forming bar is active are ignored without publishing partial bars.
   - A completed higher-frame bar is retained **only** when all `span` consecutive 10s slots (`0 .. span - 1`) have been observed without gaps.
   - Any gap detected on the 10-second stream (`windows[2].skipped_now > 0` or `interval_number - last_10s > 1`) clears all four higher-frame forming and retained windows for that instrument so every frame re-warms cleanly with zero fabricated bars; sub-10s pauses inside an unbroken 10s sequence do not spuriously wipe higher-timeframe bars, while shape and validity of all three ingress windows are still strictly validated.

3. **Monotone cursor, replay, inspection, and atomic fault latching**
   - Consumes every accepted row in `batch.outputs[0 .. batch.count - 1]` in exact order.
   - `cursor == state.cursor` returns status `2` (replay) without modifying retained bars or emitting fresh data.
   - `Inspect(index, report)` returns historical state (`status = 3`, `consumed = false`, `fresh = false`, every `frames[f].fresh = false`).
   - Invalid batch status/bounds/entry_blocked, cursor rollback (`cursor < state.cursor`), wrong window widths, non-monotone/reversed intervals, malformed buckets, or checked signed arithmetic overflow latch a sticky per-instrument `fault = true` with **atomic copy/publish** (prior committed state and cursor remain untouched).

4. **Explainable checked-integer measurements and optional H1 context**
   - Each frame with `count >= 2` sets `known = true` and computes exact signed-`long` measurements: `net` (latest close minus oldest close), `path` (sum of `|close[k] - close[k-1]|`), `high`, `low`, `prior_high`, `prior_low` (excluding latest bar), `structure` (`+1` / `-1` / `0`), `observations` (checked tick sum), `nominal_msc` (`samples * width_msc`), `range_sum`, `true_range_sum` (against preceding retained close, excluding bar 0), and `max_spread`.
   - `lower_known` is `true` iff M1, M3, and M5 are all `known` — independent of H1.
   - `h1_known` is `frames[3].known`; `h1_bias` is `+1` if `h1_known && frames[3].net > 0`, `-1` if `h1_known && frames[3].net < 0`, else `0`.
   - Chunking invariance: delivering the exact same consecutive 10s completions in single-row batches or multi-row batches (up to 64 rows) produces byte-identical completed bars and measurements.

## Implemented evidence

`python3.13 -B EA/Tests/Stage2RecoveryOwner/check_multiframe_context.py` — **exit 0**, about
**17 seconds**: **53 assertions / zero failures**, **20/20 compiled and executed semantic
mutations** killed by intended assertions, and **five stateless fresh-process repeats**.
Log: `/home/user/paper-runtime/multiframe-final.log`.

Coverage includes:
- Cold-start partial-bar exclusion both mid-bar (interval `1`) and directly on an aligned M1 boundary (interval `6`), discarding the first 10s completion and waiting for the next verified aligned boundary.
- Exact M1 explainable integer measurements (`net`, `path`, `high`, `low`, `prior_high`, `prior_low`, `structure`, `observations`, `nominal_msc`, `range_sum`, `true_range_sum`, `max_spread`), distinct `range_sum` vs preceding-close `true_range_sum`, and rolling 8-bar cap.
- `lower_known` (M1 + M3 + M5) becoming `true` independently of optional H1 (`h1_known == false`, `h1_bias == 0`), followed by full H1 completion (`720+` consecutive 10s buckets across 64-row batches) verifying directional `h1_bias` (`+1`/`-1`/`0`) in both `Consume` and historical `Inspect`.
- Byte-identical chunking invariance comparing 1-row batches versus 64-row batches across 100 consecutive 10s observations.
- 10s gap clearing all four frames and cleanly re-warming without fabricating bars; no-completion quotes consumed without marking frames fresh; cursor replay returning status `2`; 13 late malformed/rollback variants and checked arithmetic overflow latching atomic sticky per-instrument faults; ten-instrument isolation and out-of-range bounds.

Development-only corrections during test construction (not counted): one initial checker harness pulled an unrelated recovery helper before switching to the minimal expect helper; one mutation (`skip cold 10s priming`) initially survived because cold-start tests only began mid-bar — fixed by adding the aligned-boundary cold-start assertion (interval `6`), after which all 20 mutations compiled, executed, and failed intended assertions.

Fresh broad run `python3.13 -B EA/Tests/run_offline_checks.py` — **exit 1**, about **1078 seconds**:
**986 units / 23 suites**, **five foundation guards**, and all **32 EA scripts** pass unchanged,
stopping at missing Backend `fastapi`. Log: `/home/user/paper-runtime/exec-health-full-final.log`.

## Integration limits

`UstsMultiFrameContext.mqh` provides deterministic multi-timeframe completed-bar aggregation and
explainable integer metrics on supplied ingress outputs. It is **not** wired into protected
`TickframeFoundation.mq5`, emits **no** calibrated strategy signal, probability, or entry
authority (`entry_blocked = true` always), and does **not** prove durable recovery or native
MT5/Windows execution. Final review confirmed **37 earlier native headers byte-identical**, all old tests/checkers/fixtures
unchanged except runner registration, protected EA/ten placeholders/Paper source/data preserved,
**18 frozen deliverable digests valid**, **641 relative Markdown file links resolving** (anchors
unchecked), and whitespace clean. Log: `/home/user/paper-runtime/exec-health-review-final.log`.
