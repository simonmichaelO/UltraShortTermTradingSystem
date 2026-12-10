# Tickframe Offline Workbench

**D-028 · Standalone, synthetic, read-only.** Open `LocalData/OfflineWorkbench/Tickframe-Offline-Workbench.html` in the workspace viewer or a browser. There is no install, server, login, or MT5 session to start. The four views combine an overview, a market replay explorer, a risk/recovery timeline, and a record of what still needs evidence. This is a working offline review tool, not a release of the EA or the production dashboard.

## Market replay

The file contains **128 precomputed runs**: eight v0.8 reference symbols × four generated tapes × two entry delays × two exit delays. All use seed 42 and start at $1,000 of virtual cash. The explorer lets you change presets and inspect any second of the tape. It displays realized P/L separately from marked equity and unpriced exposure. The separate six-case exit stress table preserves the trigger, eligibility and priced times without inserting missing quotes.

- EURUSD, Mixed: the unchanged no-delay reference is **$1,116.58 ending paper equity**, **+$116.58 realized** and **10 closes**. With two-second entry delay and immediate exits, realized P/L is **+$44.64** on the same generated tape. This is not measured execution latency or a model-selection exercise.
- EURUSD, Feed gap, two-second entry and exit delays: **337/360 observations**, **−$41.34 realized**, **$951.62 last paper mark**, **$957.34 cash**, and **0.44 modeled lots still open**. The plot breaks across seconds 104–126 inclusive, and the inspector cannot show an equity mark there.
- EURUSD, Wide spread: all **32 signals vetoed** on the fixed delayed-entry case; not a data error or a cue to raise limits. BTCUSD/ETHUSD remain in the ten-instrument EA target, not the eight-symbol replay universe.

## Portfolio recovery

A different fixed case uses a **$100 fictional account mark**. The fresh and restored records come from the existing [entry recovery](OfflineRecoveryChecks.md) and [partial-close recovery](OfflinePartialCloseChecks.md) fixtures. The original EURUSD long's modeled loss/margin estimates are $9/$21 in this case, not the reservations from D-027's separate standalone example. The short EURUSD ticket, a BTCUSD position and an unresolved XAUUSD intent also count toward both caps. Nothing is netted between opposing positions, and no candidate is ever booked.

| Evidence | Projected loss / margin with candidate | Result |
| --- | ---: | --- |
| Restored book or receipts only | $43 / $77 | Above $40 / $70; receipts do not release risk. |
| First $0.32 leg booked; then restart or rejected flat snapshot | $40 / $70 | Exact boundary fits both caps, but close and book evidence still block the candidate. |
| Second leg verified | $37 / $63 | Total realized −$1.78, 0.02 lots of the long still open; other positions unchanged. The XAUUSD intent still counts. |
| Confirmed withdrawal | $30 / $53 | Removes only the XAUUSD reservation. A current book and fresh mock arm are separate requirements. |
| 40% drawdown, then equity rebounds | $30 / $53 on rebound | The budgets fit again, but the daily lock survives repeat close evidence and a fresh mock arm request. |

The day mark is supplied separately from the closed-leg P/L and the paper replay. The two fixture checkpoints are independent, not an atomic multi-file broker ledger. No mode in the UI can send orders, set a real stop or arm the terminal.

## Verification

- **154 offline Python tests** (15 new) and **165 Backend tests** passed. New checks cover all 128 replay configurations, exact cap equality and one-cent refusals, duplicate exposures, cross-symbol/hedged accounting, uncertain receipts, restart, and day-lock isolation.
- Chromium passed all four views; scenario and delay changes; range-slider gap inspection; the ten-event walkthrough; keyboard, reload and 320–1440 px layout checks. The file worked in an `allow-scripts` sandbox with zero network requests. Licensed fonts, styles, scripts and data are embedded.
- The v0.8 ZIP, Sample History, and all three compile-only handoffs were unchanged. Recovery Notebook, Paper Replay, exit-delay and partial-close reports still rebuild byte-for-byte. No Git push, server deployment, MetaEditor repeat, or native execution. Stage 1 and Stage 6 are not signed off, the diagnostic is on hold, and recurring Exness recording is blocked.

### Rebuild for development

From the repository root, with the project's existing backend test dependencies (Python 3.13):

```sh
PYTHONPATH=Backend python3.13 -m EA.Tests.OfflineWorkbench.build_workbench LocalData/OfflineWorkbench/new-workbench.html --check
```

`--check` runs the offline Python suites before export; the exporter refuses to replace an existing file. Viewing the exported file needs neither Python nor Node. The delivered build is **576,405 bytes**, SHA-256 `ce0e6a221f7c5e2411167cd22d45bceb9db0425496a12a19277a58a5b782ec5f`.

[Generator](../../EA/Tests/OfflineWorkbench/build_workbench.py) · [Portfolio case](../../EA/Tests/OfflineWorkbench/portfolio_case.py) · [Verification tests](../../EA/Tests/OfflineWorkbench/test_workbench.py) · [Browser check](../../Frontend/OfflineWorkbench/check_browser.cjs).

## Operator handoff

The exported Readiness view records the original handoff: verify repository privacy before updating source. The owner has since confirmed **Private** and paused the [source backup](../Installation/HostingAndGitHub.md#before-the-next-source-update). Do not resume it until the owner asks. The delivered workbench bytes are unchanged; the [Execution Workbench](OfflineExecutionChecks.md) is a separate file. No HP, broker or account task is needed.
