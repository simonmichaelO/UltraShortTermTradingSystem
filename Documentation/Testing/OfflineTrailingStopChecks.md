# Tickframe Adaptive Trailing

**D-036 · Synthetic adaptive trailing, no sending.** Open `LocalData/OfflineTrailingStop/Tickframe-Adaptive-Trailing.html` and select **See the first suggestion**. A trailing rule watches the same synthetic prices as the [Stop & Close Race](OfflineStopCloseRaceChecks.md) lab and *suggests* tighter stops; it can never move one. The file keeps every derived suggestion in its own ledger, separate from the proof that would have to confirm it. It has three scenarios and 23 snapshots, with no install, terminal, server or account required.

## What the rule is allowed to output

The fixture reads the joined [Stop Recovery](OfflineStopRecoveryChecks.md) scratch checkpoint, which itself reads the [Position Continuity](OfflinePositionContinuityChecks.md) checkpoint; both parent prefixes stay read-only and are re-verified on every append. The sell entered at **108074** in integer fixture points with **0.04 lots** filled and **0.02 lots** already closed, leaving the verified **0.02-lot residual** behind stop **108074**. The separate buy ticket still has **0.02 lots** with stop **108030**. The earlier **−$0.08 realized P/L**, **$79.80 cash**, **$100.00 equity mark** and **$0.18 entry / $0.06 exit fees** are unchanged, and the whole-account projection starts at **$29.74** of modeled loss on **$50.92** of margin. No new fill is priced or booked, and no entry is ever evaluated.

The distance is a fixed, validated fixture policy, not a tuned or recommended setting:

| Policy bound | Value | Effect |
| --- | ---: | --- |
| `base_trail` | 4 points | Kept between the executable price and a suggested stop. |
| `min_trail` | 4 points | Never suggest inside the executable buffer (`MIN_STOP` = 3). |
| `max_trail` | 12 points | A volatile stretch widens the *distance*, never the stop. |
| `min_gain` | 2 points | Churn gate: an improvement smaller than this is suppressed. |
| `window` | 4 prices | Executable prices considered when adapting. |

The distance is `clamp(4 + span // 2, 4, 12)` over the last four executable prices, where `span` is their range. Across the fixture grid it produces 4 points on a flat tape, 6 over a 4-point range and the 12-point ceiling from a 16-point range upward. For a sell the suggestion sits *above* the ask; for a buy, below the bid.

| Scenario | Fixture path | Confirmed stop | Modeled residual |
| --- | --- | --- | --- |
| Trail tightens, proof required | Ask 108060 suggests **108064** (gain 10) as proposal #972; receipt proves delivery only; price falls to 108054 and the distance adapts to 7, but proposals never stack; restart keeps the pending trail and the recorded path, not its freshness; a fresh quote alone still applies nothing; a verified read moves the stop; the whole account rejoins; the trail follows to **108058** | 108074 → 108064 → **108058** | $0.20 → $0.00 → **+$0.12 modeled lock, reported as $0.00 risk** |
| Retrace never widens | 108064 verified; a retracement to 108062 suggests 108069 and is refused; a quote through the trailed stop records `quote_reached_last_stop`; a rebound restores nothing and still cannot widen; re-proof restores the *same* stop | 108074 → **108064, never wider** | $0.00, or the **$0.92 fallback** while proof is stale (aggregate $30.46) |
| Churn gate and adaptive distance | A 1-point gain (target 108073) is suppressed and consumes no request ID; 2 points clears the gate as proposal #972 at **108072**; a volatile stretch widens the distance to 6, not the stop; the accepted trail verifies; the next suggestion keeps the wider spacing (distance 10 → 108070, proposal #973) | 108074 → **108072** | $0.20 → **$0.16** (aggregate $29.70) |

## Why a suggestion is not a stop

- The trailing state is **derived, never supplied**. It is recomputed from recorded quotes on every replay, so a fixture cannot inject an "already trailed" stop; a supplied `Proposal` is refused outright (`trail_proposal_must_be_derived`). A suggestion that reaches the ledger still becomes an ordinary proposal, bound to the full identity, the previously confirmed stop, the remaining size and an unused request ID.
- Only the independently verified D-034 pipeline can move the confirmed stop: a complete current snapshot of the **current** residual, the matching applied ID, and a separately observed same-second executable quote. Receipts, reported stops, crossed quotes and restarts prove nothing. While a proposal is unresolved, further prices are recorded but never stack into a second proposal, and no request ID is reused.
- **A confirmed high-water stop is never widened.** The confirmed stop *is* the high-water record: a wider or mismatched read is refused, so nothing in this slice can regress it. Across the retracement scenario three widening suggestions are refused and the count is reported, while the stop stays at 108064.
- A quote whose executable side reaches the trailed stop records `quote_reached_last_stop` and infers **no** fill, no release and no P/L; the ledger's last suggestion is cleared rather than left on screen as if it were still live. A rebound alone restores nothing, and re-proof restores the same stop, not a new one.
- A restart keeps the pending proposal and the recorded price path but **no** proof freshness. Until a fresh read joins, the residual is shown at the **$0.92 fallback** estimate and the aggregate at $30.46, with `current_stop_read_needed`, `current_account_read_needed` and `current_equity_mark_needed` all visible.
- **Locked modeled profit is never a credit against other risk.** At 108058 the residual models **+$0.12**; the review reports `modeled_lock_cents` 12 and `trailed_into_profit` true, while the residual's contribution to risk stays **$0.00** and the other three positions are untouched. A loss is never reported as a lock: `modeled_lock_cents` is floored at zero and `net_at_confirmed_cents` keeps the sign. Break-even is only "reached" once the confirmed stop is at or better than the after-cost 108064.
- Modeled losses are fixture estimates, **not** loss ceilings, and stops never guarantee fills. Whole-account and equity reads stay separate and independently gated.
- The trail journal binds a canonical prefix of at most **192 observations / 65,536 bytes** with its own revision/digest, keeps at most **32 ledger rows** and **16 history prices**, and re-verifies both parent prefixes on every append. A failed write or a sequential stale writer publishes nothing; the source prefixes remain read-only. Once 32 proposals have been accepted the budget is exhausted: the rule **stops suggesting** and records `signal_budget_exhausted` with the target it would have derived. It never starts sending. This single-writer fixture is not a multi-writer lock, authenticated store, Windows/power-loss validation or a real recovery protocol.

This slice holds one residual fixed and only ever outputs a price. It does not amend, arm, schedule, send or cancel a stop, establish venue stop/freeze levels, evaluate or authorise entries, trail more than one position, or optimise the policy bounds. It models a synthetic trailing rule racing synthetic stop evidence, not broker-side order interaction.

## Verification

- **32 new tests** passed, including an exhaustive sweep of **7,442** `decide()` combinations asserting that every proposal strictly improves on the confirmed stop, stays at least `MIN_STOP` from the executable and is never equal to the confirmed stop; a 32-proposal run that exhausts the budget inside the journal and clock bounds; a 40-quote run that holds the ledgers at 32 rows and 16 prices; nine malformed policies; and a child-process reopen of all three journal heads. The fifteen offline Python suites total **351 tests**. **165 Backend tests** (one dependency deprecation warning), the **66 portable C++ no-send checks** and the **46 + 59 symbol-mapping checks** passed.
- A persistent mutation battery ([`mutation_battery.py`](../../EA/Tests/OfflineTrailingStop/mutation_battery.py)) injected **17** deliberate regressions into disposable copies and caught **17/17**: allowing a widening suggestion, dropping the churn gate, measuring the trail on the wrong side, suggesting from a stale quote, removing the distance clamp, recording a held decision with no observed price, letting a suggestion confirm the stop directly, accepting a supplied proposal, leaving a stale suggestion shown after a crossing, unbounding the history, never exhausting the proposal budget, reporting a locked loss as a credit, inverting the break-even comparison, not counting widen refusals, dropping the last decision's outcome, not naming the residual, and publishing as a sequential stale writer. Two further guards — the restart `opened_s` re-sync and `load()`'s recorded-parent-head comparison — were mutated and confirmed **inert**, because the parent reducer's own freshness gate and the canonical re-encode check refuse the same inputs first; they are kept as documented defense in depth. The originals were restored and hash-verified, and the baseline re-ran green.
- Chromium (Chrome for Testing 159) verified the actual deliverable: three scenarios, 23 snapshots, the derived ledger, the trail chart, gate labels, accounting, keyboard focus, reload, 320–1440 px layouts with no horizontal overflow, the script-only preview iframe and zero external requests. A scrubber asserted that no reducer code or `null`/`undefined`/`NaN` reaches the rendered text. The export is deterministic: **211,847 bytes**, SHA-256 `8b09ed6fad58ed9d2dab8ef622fda12ea54a7601cb286bf0d3ac70810e6b2e56`, byte-identical across builds.
- All nine prior standalone HTML reviews (Recovery Notebook, Paper Replay, Offline Workbench, Execution Workbench, Late-fill Recovery, Paired-order Review, Position Continuity, Stop Recovery, Stop & Close Race) still rebuild byte-for-byte. The v0.8 release, D-029 source bundle, Sample History DB and compile-only handoffs are unchanged.

**No operator action is needed.** Private GitHub backup stays paused until the owner asks. No native runtime, `.ex5`, Windows/MetaEditor check, MT5 connection, broker access, release or deployment. This is partial offline Stage 4 evidence only; Stages 1, 4 and 6 remain open. The one-time diagnostic stays on hold and recurring Exness recording is blocked.

## Reproduce

From the repository root with Python 3.13 and the existing Backend test dependencies:

```sh
PYTHONPATH=Backend python3.13 -m unittest discover -s EA/Tests/OfflineTrailingStop -v
PYTHONPATH=Backend python3.13 -m EA.Tests.OfflineTrailingStop.mutation_battery
PYTHONPATH=Backend python3.13 -m EA.Tests.OfflineTrailingStop.build_review LocalData/OfflineTrailingStop/new-review.html --check
node Frontend/OfflineTrailingStop/check_browser.cjs LocalData/OfflineTrailingStop/Tickframe-Adaptive-Trailing.html <chromium> [capture-dir]
```

The exporter refuses to overwrite a file, and `--check` runs all fifteen suites first. [Trailing rule](../../EA/Tests/OfflineTrailingStop/policy.py) · [Reducer](../../EA/Tests/OfflineTrailingStop/book.py) · [Trail journal](../../EA/Tests/OfflineTrailingStop/journal.py) · [Fixtures](../../EA/Tests/OfflineTrailingStop/cases.py) · [Fixture tests](../../EA/Tests/OfflineTrailingStop/test_trailing.py) · [Browser check](../../Frontend/OfflineTrailingStop/check_browser.cjs).
