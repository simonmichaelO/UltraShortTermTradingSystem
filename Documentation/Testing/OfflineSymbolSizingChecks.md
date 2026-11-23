# Offline symbol and lot-size checks · v0.1

**Result:** 23 offline tests passed; the minimum-lot matrix covered 11 synthetic boundary vectors. This is a reference test harness, not an Expert Advisor, order approval, or a broker test. It has no market-data or trading connection. Tickframe v0.7 is unchanged.

## What the tests checked

| Case | Result |
|---|---|
| Two exact names for one canonical instrument on different fixture profiles | `EURUSD` and `EURUSDm` both work when explicitly configured for the respective fixture, even if both names are visible. The name does not determine execution mode. |
| Incomplete or ambiguous mappings | Require all eight instruments and one exact match per binding. Reject missing/duplicate aliases, an alias for the wrong instrument, a different account or currency, or missing/mismatched execution metadata. No suffix, case, or whitespace fallback. |
| A request smaller than the minimum | Reject. With a fictional 0.01-lot minimum, `0.009999` is **not** rounded up. |
| A request between steps | Floor within the validated fixture grid. With a fictional 0.01 step, `0.015005` becomes `0.01`; refuse unless the supplied loss and projected margin are for that exact floored size, alias, and account. No scaling of a different estimate. Requests beyond the fixture maximum are refused. |
| Minimum size is valid on the grid but too costly | Reject with the breached cap(s) and no returned test size. The synthetic gold example rejects 0.01 lots when its modeled loss is $1.01 against a $1 cap. |

### Synthetic $10 equity example

| Modeled amount | Cap | Below / equal / above tested |
|---|---:|---|
| Calculated loss for one new position | $1.00 (10%) | $0.99 / $1.00 / $1.01 |
| Existing modeled risk plus the candidate loss | $4.00 (40%) | $3.99 / $4.00 / $4.01 |
| Total projected used margin, including existing exposure | $7.00 (70%) | $6.99 / $7.00 / $7.01 |

With other checks satisfied, below and exact equality fit **these fixture caps**; any amount above a cap is refused. Margin is not a loss estimate. These percentages are upper limits for the model, not targets or guarantees of maximum loss. Invalid or missing amounts are not replaced with zero, and a fractional cap is not rounded up.

## Run it without MT5

From the repository root on a copy containing this release:

```sh
python3 -m unittest discover -s EA/Tests/OfflineSymbolSizing -v
```

On Windows with the existing Python 3.13 installation:

```powershell
py -3.13 -m unittest discover -s EA/Tests/OfflineSymbolSizing -v
```

No packages, login, network, sample database, or open MT5 terminal are required. Expected result: **Ran 23 tests … OK**. The unchanged backend suite also passed its 89 regression tests and dependency consistency check in the sandbox.

## Implementation and limits

- [Reference oracle](../../EA/Tests/OfflineSymbolSizing/fixture_oracle.py), [test suite](../../EA/Tests/OfflineSymbolSizing/test_checks.py), [minimum-lot vectors](../../EA/Tests/OfflineSymbolSizing/minimum_lot_cases.json). Python is used **only** to run and explain the fixtures. The future EA stays native MQL5 and should reproduce these outcomes separately in MetaEditor. Do not put these files into MT5's data folder.
- The typed fixtures use integer millionths of a lot (`10,000` = 0.01 lots), positive min/step/max and simple grids aligned to multiples of the step. Money is in one account currency's integer minor units, e.g. USD cents. Integer cross-products compare against the caps without binary-float or budget rounding. A EUR case checks same-currency arithmetic without pretending to convert other currencies.
- Loss and projected margin are supplied hypothetical values for the exact candidate. The harness does not calculate profit, conversion, stop distance, free margin, stop-out, hedging shocks or broker fills. It does not search for an order size. A passing result is not approval to send an order.
- The operator's read-only demo login, MetaEditor, eight first-pass specifications and Calendar visibility were reported separately and were not fed into these tests. Actual symbol and execution behavior, full specifications, fresh ticks, server clock/session timing, calendar freshness, account-mode permissions and broker terms remain open. No API, bridge, production control, or trading code was added. See the [Stage 1 gates](DevelopmentChecklist.md).
