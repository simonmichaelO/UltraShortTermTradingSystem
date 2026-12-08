# Tickframe · first offline weekend eligibility check

**Result: 7 Python tests passed.** All **20** decision points in a fictional Friday-to-Monday timeline matched their expected outcome: **5 fit the supplied fixture checks; 15 were vetoed. No trades were placed or simulated.** The [10-symbol HP compile](OfflineSymbolMappingV2Checks.md) is separate evidence. This Python test does not execute or call the native mapper or MT5.

## What happened in the test

| Fictional scenario | Observed result |
| --- | --- |
| FX closed while EURUSD was selected; BTCUSD open at the same time | Both vetoed: EURUSD's session was closed, and BTCUSD was not selected. No automatic switch. |
| BTCUSD manually selected, open, fresh, and within the modeled caps | Passed the fixture checks, without requiring a fresh quote for the unrelated closed FX symbol. |
| Maintenance, quote-only, or close-only | No new entry, even when the supplied quote was fresh. |
| Reopening with stale quotes, positions not reconciled, no fresh arm, or wide spread | Each condition independently vetoed an entry. |
| New broker day not verified or a daily latch still active | New entries stayed off. The model checks these supplied states, not the mechanism that determines or persists them. |
| ETHUSD selected on Sunday, with particular minimum-order costs | At $10 equity, equality at $1.00 loss, $4.00 aggregate modeled risk and $7.00 total projected margin passed. $1.01 loss on a BTCUSD case, $4.01 aggregate modeled risk, and $7.01 projected margin vetoed their respective cases. |
| EURUSD explicitly selected again on Monday and its session open | Passed the fixture checks under the new selection. |

Extra assertions reject missing or future quotes, unknown sessions and mapping state, missing or misplaced cost estimates, and a volume below the minimum. The test compares integer cents without rounding a fractional budget up. It tests only the **exact supplied minimum lot**; it neither searches for a size nor rounds up or alters a stop. Margin is a separate input, not modeled loss. The minimums, quote age, spread, times, account states and costs are all invented, not Exness specifications or recommended settings.

## Reproduce and limits

From the project root, using Python 3.13 or later:

```sh
python3 -m unittest discover -s EA/Tests/OfflineWeekendEligibility -v
```

[`weekend_fixture.py`](../../EA/Tests/OfflineWeekendEligibility/weekend_fixture.py) evaluates typed in-memory cases; [`test_weekend_fixture.py`](../../EA/Tests/OfflineWeekendEligibility/test_weekend_fixture.py) contains the timeline and independent expected results. Regressions also passed: 59 v0.2 portable checks, 46 v0.1 portable checks and 23 pre-existing sizing tests. Neither compile handoff, replay v0.8 nor the Sample History database changed.

Data-driven weekend session boundaries, durable native day/latch recovery, partial-close and residual volumes, and BTC/ETH portfolio exposure under stressed costs remain open. A separate [synthetic entry-control fixture](OfflineEntryControlChecks.md) now checks a temporary checkpoint round trip and the operator switch. This fixture receives verified/unverified flags as inputs; it does not discover sessions or calendar data, persist state, value correlations, or prove broker behavior. There is no chart attachment, market-data collection, live configuration, order path or new HP task. Stage 1 remains open and all broker permissions are unchanged.
