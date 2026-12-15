# Integrated native completed-bucket features — contract first

Consume accepted quote-ingress completions through a wrapper of the existing ten-feed management
coordinator. Existing owner/feed/ingress headers and old tests remain unchanged. No new EA/runtime,
terminal, broker, order, model/profitability claim or arbitrary trading score threshold.

One bounded feature book owns ten instruments × three native widths (1s/5s/10s), each with up to
eight observed completed buckets. Eight is a memory/sample window, not a calibrated entry threshold.
Discard the first completed bucket after cold start or a gap: its left-edge observation coverage
cannot be assumed complete. Subsequent consecutive completions build the window. Missing intervals
or inconsistent interval progression invalidate/warm up that instrument rather than fabricating
bars. Malformed/reversed completion data and arithmetic faults latch an instrument fault. Inputs
are supplied observations, not authenticated broker data or true global buy/sell volume.

At least two retained completed buckets are required for a frame's measurements: net close move,
absolute close path, observed high-low extrema, prior-window high/low excluding latest bucket,
latest-close structural break direction, quote-observation count, nominal window duration,
range sum, and true-range sum against preceding retained closes (excluding the first bucket whose
preceding close is unavailable). Expose integer numerators/counts rather than pretending a rounded
value is a calibrated probability, ATR strategy, score or expected profit. All signed arithmetic
must be checked. Nonrepresentable totals are incomplete/refused, never complete zero measurements.

Each accepted batch's per-row completion pulses must be consumed in order, not only the final
pulse. Validate capacities and widths/bucket shape before indexing; use a copy and publish the
whole feature update atomically. A supplied monotonically increasing cursor prevents duplicate
consumption. Idle/replay/refused feed outputs produce no new measurements and invalidate freshness
without erasing retained history. A fresh quote alone with no new completed buckets must not be
reported as a new feature observation. No feature output grants entry authority.

The wrapper runs the existing management-first/feed cycle before feature work and adds a
single-thread reentrancy guard. It configures streams once via the existing component; diagnostics
are read-only. Complete per-frame sample windows are not strategy suitability, provider coverage,
verified session/grid/costs or a profitable opportunity. Actual strategy selection/risk/execution,
durable stream recovery, qualified providers, runtime/platform and gated evidence remain open.

Tests: guarded exact-source C++17/UBSan, boundary/mutation checks and stateless process repeats;
previous full regression retained. No durability, Windows/MT5 or broker evidence from host shims.

## Implemented evidence

`python3.13 -B EA/Tests/Stage2RecoveryOwner/check_market_features.py` — **exit 0**, about
**67 seconds**: **123 assertions / zero failures**, **20/20 compiled and executed semantic
mutations** killed by intended assertions, and **five stateless fresh-process repeats**.
Log: `/home/user/paper-runtime/market-features-final.log`.

Coverage includes all intermediate completions, exact momentum/path/range/true-range/quote-count
numerators, prior structure excluding latest, downward/flat/equality cases, cold partial-bucket
exclusion, full eight-bucket rolling windows in all three frames, equivalent one-row versus
64-row chunking, gap warm-up, late malformed rows without partial publication, cursor rollback/
replay, no-completion quotes, historical-only inspection, signed-long exact/overflow arithmetic,
sticky per-instrument faults and diagnostic bounds. Wrapper cases rotate all ten feeds through
accepted/replay/idle output, preserve management-before-feed ordering, consume only accepted
batches, expose old measurements only as stale diagnostics after ingress failure, and refuse
nested work. All feature/outer reports block entry.

Actual guarded native source compiles as C++17/UBSan with warnings-as-errors. The sample window
and minimum two observations define measurable quantities, not a calibrated strategy threshold.
No probability, target price, expected return, buy/sell action or execution permission is produced.
Five process repeats are fixture re-executions, **not durability or process-death evidence**.
Earlier owner/management crash scenarios remain freshly passing and are not relabelled as feature
state durability.

Development-only corrections: the source guard rejected a parameter named with the MQL reserved
word `input` (renamed to `batch`); the new checker initially had an escaped-anchor syntax error and
an off-by-one expected count; two mutation forms tripped unused-variable warnings, then were
rewritten to preserve compilation. These failed/nonexecuted attempts are not counted. The final
20 mutants all compile, execute and fail intended assertions without sanitizer errors.

Fresh broad run `python3.13 -B EA/Tests/run_offline_checks.py` — **exit 1**, about **915 seconds**:
**986 units / 23 suites**, **five foundation guards**, all **29 EA scripts** pass. Earlier feed,
ingress, management, daily, recovery/protection checks and their process windows pass unchanged.
The runner then stops at the first Backend mutation collector, missing `fastapi`; that mutation
did not execute or count as killed. No fresh full-run/Backend/build/browser pass, package install
or network request claimed. Log: `/home/user/paper-runtime/market-features-full-final.log`.

## Integration and remaining requirements

`UstsMarketFeatureCycle.mqh` now composes management-first sequencing, ten-feed ingress and a
bounded completed-bucket measurement consumer without changing the earlier components. The
protected EA invokes none of these classes. Production source authentication, symbol/grid/session/
cost qualification, durable stream and feature recovery, actual timer/watchdog, emergency policy/
execution, the later [pre-trade entry risk gate](Stage2EntryRiskGateChecks.md) now checks integer caps/grid/conditions on top of these measurements, while strategy selection/calibration/out-of-sample testing, native Windows/MT5 and broker
validation remain unfinished. Existing research-only Paper decision logic is preserved and is
not asserted calibrated or silently repurposed as production strategy authority.

These measurements are not continuous global market coverage: initial/gap bucket exclusion is
conservative, and source IDs/clock are supplied assumptions. Nominal duration/quote counts are
not true traded volume or a proved market-wide rate. Stream context is not an authenticated
lifecycle lease. Inspection can return known historical samples but never fresh observations;
only newly consumed completed data can be fresh. Fault state is memory-only and cannot be cured
by later good input through this API. A new object is not proof of recovered history.

No protected-EA change, terminal/EX5/order/credential, operator task, risk/gate change, deployment
or remote push. Full product and Stage 2 remain unfinished. Final review confirmed **33 earlier native headers byte-identical**, all old tests/checkers/fixtures
unchanged except runner registration, protected EA/ten placeholders/Paper source/data preserved,
**18 frozen deliverable digests valid**, **621 relative Markdown file links resolving** (anchors
unchecked), and whitespace clean. Log: `/home/user/paper-runtime/market-features-review-final.log`.
