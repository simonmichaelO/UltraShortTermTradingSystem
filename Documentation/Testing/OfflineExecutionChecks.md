# Tickframe Execution Workbench

**D-030 · Mock order lifecycle, no order sending.** Open `LocalData/OfflineExecutionLab/Tickframe-Execution-Workbench.html` in the workspace viewer or a browser. Choose **Inspect mock execution**, then **Partial fill · cancel race** to see a fill confirmed after a cancellation receipt. The file needs no server, installation, login, or MT5. The **Execution** view has six scenarios and 34 event snapshots. The earlier 128 market replays and portfolio recovery walkthrough remain separate views with separate fixture data.

## Observed fixture results

All six scenarios start with a fictional **0.04-lot EURUSD** intent. Amounts below are modeled USD; prices are integer points.

| Scenario | What was verified |
| --- | --- |
| Market buy | The receipt and the eligible ask at t=2 book nothing by themselves. Only the matching deal at 108070 with the original stop verifies the 0.04 lots, pays the $0.12 entry fee once, and replaces the $2.24 working loss estimate with $2.00 held loss. Projected margin remains $3.68. |
| Market buy, missing quote | No quote at t=2 and no permission to fill at t=3: the window is `[2, 3)`. The $2.24 loss reservation and $3.68 modeled margin remain until complete, matching expiry evidence accounts for all 0.04 lots as withdrawn. |
| Buy limit | Ask 108057 plus two points of adverse slippage breaches the 108058 ceiling. The later 108056 offer fits, but an unmatched 108055 confirmation books nothing. The matching deal books the full size. |
| Sell stop entry | The bid crosses the trigger at t=2, but the 108024 modeled price is below the 108033 floor. There is no quote at t=3. When the market rebounds at t=4, the trigger still reads t=2; a deal is confirmed at the observed 108048 price. The original 108099 protective stop is separate. |
| Sell limit, partial fill during cancellation | The cancellation receipt releases nothing. One step of modeled depth gives a 0.01-lot fill at 108074. The 0.03-lot working balance retains $1.50 modeled loss; the filled leg retains $0.46. Neither a replayed deal nor an all-withdrawn claim changes them. Matching terminal evidence releases the 0.03 lots only, leaving the 0.01 lots with $0.46 loss estimate, $0.92 margin and one $0.03 entry fee. |
| Missing original-stop proof | The price and quantity join, but the planned stop alone is not proof. The whole 0.04-lot reservation stays on hold even when the clock expires and a zero-fill terminal claim arrives. Zero *confirmed* fills does not establish a flat position. |

## Fixture contract and limits

- Buy pricing uses ask plus supplied adverse slippage; sell pricing uses bid minus it. Both sides have a hard price guard in this fixture. Limit entries start passive, and stop entries record the first qualifying executable-side observation without treating that trigger as a fill. Missing or malformed quotes do not carry forward a price. Pricing has the exclusive window `[eligible, expiry)`; a market plan has exactly one eligible second here. These are test rules, not MT5 or broker guarantees.
- Values are whole steps and cents: 0.01 lots per step, 2–12 steps per new request, and up to one modeled deal per quote. A confirmed fragment may be one step. Working loss uses the plan price guard; filled loss uses joined fill prices. Both include a four-point buffer and both sides' modeled fees. The entry-side fee is charged once to cash. Total modeled margin in the view covers this intent's **working + filled** quantity, not the account. The 10% individual loss, 40% aggregate loss and 70% margin checks use supplied equity at planning, independently of cash. There is no mark-to-market result, no recalculation of equity or house margin, and no protective exit here.
- Requested size equals known filled + still reserved + verified withdrawn. Deals must match the fixture order, ticket, symbol, observed quote, quantity, fee and exact original stop. A duplicate deal cannot consume the quote or book another fee. A matched priced leg without stop proof holds the reservation; the same leg can be confirmed while its local offer is still current. A cancellation receipt is not proof of withdrawal. Only a complete, current terminal record with the matching deal history and quantities can release the remainder after expiry or an observed cancellation request.
- This is an in-memory, single-intent model with supplied, ordered events. Acceptance assumes a complete terminal record after all reported fills have been joined. A new deal must use the current offer; legitimate delayed or out-of-order reports, live histories, restart of the same order, retry decisions and emergency action are **not** implemented or approved here. This does not establish broker execution, supported order types, actual fees, stop behavior, persistence, or production dashboard security.

## Verification

- **30 new tests passed**, including **572 two-deal buy/sell splits**. The tests exercise exact cap equality and one-cent refusals, both sides of the three order types, rejection of unmatched evidence, depth limits, cost conservation, exclusive expiry after a partial fill and verified withdrawal with or without an already booked deal. **184 offline Python tests** in total, **165 Backend tests**, and all **66 prior portable C++ no-send checks** passed. The Backend run reported one upstream deprecation warning; no failure.
- Ten isolated single-change regressions were caught: wrong quote side, inclusive expiry, stale quote reuse, ignoring depth, booking an eligible quote, treating a cancel receipt as withdrawal, releasing on time alone, skipping original-stop proof, failing to join terminal deal IDs, and reusing the same offer for another deal. Those changes were tested only in disposable copies.
- Chromium exercised all five views and six new timelines, keyboard navigation, reload, 320–1440 px layouts, and a sandboxed `allow-scripts` iframe. No network requests. Scripts, styles, licensed fonts and data are embedded. Two independent exports matched byte-for-byte: **611,330 bytes**, SHA-256 `c67ced6491e5d9c0780ee3c441614cc4cf3363d24810ee13aef9762b5a65f5ff`.
- D-028's HTML and reference payload still rebuild byte-for-byte. The Recovery Notebook, Paper Replay, exit-delay and partial-close exports also reproduce. The v0.8 release, D-029 source bundle, Sample History database and compile-only `.mq5` handoffs remain unchanged.

**No operator action is needed.** Private source backup remains paused until the owner asks. No GitHub access, Windows or MetaEditor test, `.ex5`, native EA, demo order, broker connection, or deployment. This is partial offline Stage 4 evidence only. Stages 1, 4 and 6 are not signed off; the one-time diagnostic remains on hold and recurring Exness recording remains blocked.

## Rebuild for development

From the repository root with Python 3.13 and the existing Backend test dependencies:

```sh
PYTHONPATH=Backend python3.13 -m unittest discover -s EA/Tests/OfflineExecutionLab -v
PYTHONPATH=Backend python3.13 -m EA.Tests.OfflineExecutionLab.build_execution_workbench LocalData/OfflineExecutionLab/new-workbench.html --check
```

`--check` runs all nine offline Python suites first. Use a new `.html` path; the exporter does not overwrite an existing file. No developer tools are needed just to view the delivered HTML.

[Lifecycle fixture](../../EA/Tests/OfflineExecutionLab/lifecycle.py) · [Fixed traces](../../EA/Tests/OfflineExecutionLab/cases.py) · [Ledger tests](../../EA/Tests/OfflineExecutionLab/test_lifecycle.py) · [Export tests](../../EA/Tests/OfflineExecutionLab/test_build_execution_workbench.py) · [Browser check](../../Frontend/OfflineExecutionLab/check_browser.cjs) · [Earlier Workbench](OfflineWorkbenchChecks.md).
