# Bounded supplied-quote ingress — contract first

One instance owns one exact mapped symbol, opaque scope/environment/config/context and supplied
cursor floor. Construction is cold setup, never automatic recovery/resynchronisation. This is a
pure supplied-data adapter for the existing native tick pipeline, not a CopyTicks reader, trusted
clock, symbol mapper, durable cursor store or broker connection. The protected EA stays unchanged.

A source defaults to refusal. Each call reads a bounded batch twice and compares all active fields
exactly before publishing anything. At most 64 rows; each row has supplied contiguous cursor ID,
timestamp and bid/ask integer grid units. The source must qualify those cursor IDs; MT5 timestamps
are not asserted unique IDs. Same-ms distinct contiguous IDs are allowed. Reject negative/out-of-
order/future timestamps, invalid quotes, stale final quote, missing/changed context, gaps, duplicate
IDs, oversized counts, impossible cursor arithmetic and source failure/change. On any such fault,
retain previously committed pipeline/cursor bytes and latch ingress fault. No inferred reset,
reconnect repair or new entries. Error reports expose no completion pulses.

Exact replay of the last committed batch yields replay, not ticks or completion pulses. Changed
bytes under the same cursor are a fault, not a correction. Empty stable batches with unchanged
cursor yield idle, no pulses and no fake bucket completion; malformed empty batches fault. Fresh
rows are applied to a copy of the existing pipeline and published together only after the entire
batch validates and every push succeeds. Any failure preserves pipeline/cursor/cache atomically.
Consume report pulses only after ACCEPTED; retained pipeline bytes are not fresh output after
idle/replay/refusal. Read each accepted batch's completed outputs once.

The report must not lose intermediate bucket-completion pulses when a batch crosses multiple
boundaries: provide up to 64 per-row outputs, each containing all three completed/skipped flags
and completed buckets. No synthetic missing quotes or global buy/sell-volume claims. Freshness
and sequence equality are supplied-fact checks, not authentication or cross-process exclusivity.
Every report blocks entry authority. In-memory atomicity is not crash durability. Real tick source,
clock/session/grid qualification, cold recovery and mandatory runtime/strategy integration remain
unfinished. Tests compile exact guarded headers with UBSan, assert edge cases and kill executed
semantic mutants; fresh-process repeats are not persistence evidence.

## Implemented evidence

`python3.13 -B EA/Tests/Stage2QuoteIngress/check_quote_ingress.py` — **exit 0**, about **15 seconds**:
**136 assertions / zero failures**, **17/17 compiled and executed semantic mutants** killed by
intended assertion failures, plus **five fresh-process repeats**. These repeats are stateless
fixture re-executions, not cursor persistence or crash-durability evidence. Log:
`/home/user/paper-runtime/quote-ingress-final.log`.

Coverage: exact suffix/context binding for all ten configured instrument names using fictional
symbols; invalid cold setup without source calls; both source-read failures; every active field
changed on the second read including capacity; replay/changed replay; empty batches; source cursor
gaps and per-row ID holes; same-ms distinct IDs; stale/future/reversed/invalid rows; exact freshness
equality; count 64 with all 63 intermediate one-second completions and longer-frame boundaries;
missing intervals counted without fabrication; exact signed-long maximum cursor/time/price;
cursor-overflow refusal; existing pipeline invalid-width/capacity rejection with no partial publish.
Sticky ingress faults do not heal from later good input. Error reports are fully scrubbed.

Actual guarded ingress and existing tick-pipeline headers compile as C++17/UBSan with warnings-as-
errors. One development mutation that bypassed batch equality initially reached UBSan rather than
an intended assertion. It was **not counted**. Both batch counts are now independently bounded
before comparison/arithmetic as defense in depth; the final 17 mutants compile and execute and
fail intended assertions without UBSan errors. The original pipeline source remains unchanged.

Fresh broad run `python3.13 -B EA/Tests/run_offline_checks.py` — **exit 1**, about **846 seconds**:
**986 units / 23 suites**, **five foundation guards**, all **27 EA scripts** pass, including earlier
source/mutation/process evidence unchanged. The runner stops at the first Backend mutation
collector, missing `fastapi`; that mutant did not execute or count as killed. No fresh complete-run,
Backend/build/browser qualification claimed. No package installation/network request occurred.
Log: `/home/user/paper-runtime/quote-ingress-full-final.log`.

## Limits and remaining integration

This component invokes the existing tick pipeline. The later
[ten-feed coordinator](Stage2FeedCycleChecks.md) now sequences it after management review;
**the protected EA still invokes neither component**. The supplied sequence IDs must come from a qualified
provider capable of representing distinct same-ms records, not guessed uniqueness from an MT5
timestamp. Exact replay and idle never assert current quote freshness or new signal output.
Freshness is only a supplied-time comparison, not verified broker/session evidence. A new
instance/floor cannot authenticate recovery or establish complete historical coverage. Recalling
the initializer is not an authorised way to recover a failed feed.

Runtime ingestion/catch-up scheduling, trusted clock/symbol/grid/session/data providers, durable
cursor/replay recovery, production intelligence/strategy integration and out-of-sample validation
remain unfinished. No probabilities, calibrated signal thresholds, global volume, entry authority,
actual trading opportunity or profitability is inferred. Sources default-refuse; the EA stays
non-runnable. No terminal/EX5/order/credential, operator task, risk/gate change, deployment or push.
Full system and Stage 2 remain unfinished.

Prior headers/tests/checkers/fixtures and Paper source/data are preserved; only runner registration
and documentation are extended. Final review confirmed **31 earlier native headers byte-identical**, every old test/fixture/checker
unchanged except runner registration, protected EA/ten placeholders/Paper source/data preserved,
**18 frozen deliverable digests valid**, **607 relative Markdown file links resolving** (anchors
unchecked), and whitespace clean. Log: `/home/user/paper-runtime/quote-ingress-review-final.log`.
