# Tickframe Paired-order Review

**D-032 · Two synthetic orders, one account, no order sending.** Open `LocalData/OfflinePairedOrders/Tickframe-Paired-Order-Review.html` and select **See the split**. The separate sell and buy cards show what was confirmed, what is still reserved and what was withdrawn. Choose **One restart restores both orders** in the timeline to see the same quantities after reopen. The file has three scenarios and 21 precomputed snapshots. It needs no server, terminal or account.

## What changed on the book

Both EURUSD mock orders start at **0.04 lots**. The two other fixture positions (BTCUSD and XAUUSD) contribute **$28.82 modeled loss and $47.24 margin** at every step. All table projections include a hypothetical 0.02-lot candidate, adding $10.00 loss and $20.00 margin. It is never booked. The projection basis in this table is $100 of fictional equity, first verified by a current mark at t=14.

| Fixture second | Sell: confirmed / reserved / withdrawn | Buy: confirmed / reserved / withdrawn | Projected loss / margin |
| --- | --- | --- | --- |
| 0 · both orders reserved | 0.00 / 0.04 / 0.00 | 0.00 / 0.04 / 0.00 | $42.34 / $74.60 |
| 5 · sell fill and withdrawal claim | 0.01 / 0.03 / 0.00 | 0.00 / 0.04 / 0.00 | $42.30 / $74.60 |
| 6 · sell history matches; 8 · restart | **0.01 / 0.00 / 0.03** | **0.00 / 0.04 / 0.00** | $40.80 / $71.84 |
| 11 · delayed buy report confirms its original stop | 0.01 / 0.00 / 0.03 | 0.02 / 0.02 / 0.00 | $40.76 / $71.84 |
| 13 · corrected buy history matches | 0.01 / 0.00 / 0.03 | 0.02 / 0.00 / 0.02 | $40.00 / $70.00 · blocked |
| 14 · both histories, complete account read and equity are current | 0.01 / 0.00 / 0.03 | 0.02 / 0.00 / 0.02 | $40.00 / $70.00 · fits the offline review only |

The sell execution at t=2 was reported at t=5; it keeps **$0.46 modeled loss and $0.92 margin** after its withdrawal. The buy execution at t=4 first appeared without stop proof at t=10, then confirmed two steps at t=11. It keeps **$0.72 modeled loss and $1.84 margin** after its withdrawal. The two confirmed deals booked **$0.09 in fees** once, leaving **$79.91 fictional cash** from a separate $80 starting value. Equity is not inferred from that cash. Opposite tickets do not net their risk or margin. A partial fill and its working remainder count as one linked ticket for the fixture’s slot check; a verified zero-fill withdrawal releases only its own slot. At t=14 the candidate fits the 10% individual, 40% aggregate and 70% margin caps exactly, with four slots already counted. One extra cent over an applicable limit is refused.

- **Late conflict:** a new report disputes the sell withdrawal. Only that order’s **0.03-lot remainder** returns to reserve. Neither booked deal/fee changes, and the buy’s **0.02-lot withdrawal** stays intact through another reopen. Projected loss/margin rise to **$41.50 / $72.76**.
- **Same-day drawdown:** the independent mark drops from $100 to $60, exactly at the 40% drawdown boundary. The quantities still reconcile. Restart, a rebound to $100, and refreshed proof do not clear the same-day lock. No next-day reset is modeled.

## Accounting, proof and restart are separate

- **Order history moves only the matched order.** Route by fixture scope, order, ticket and symbol on one synthetic observation clock. A receipt, expired window, missing stop or notice alone cannot free a reserve. D-031’s saved-price and exclusive-cutoff joins apply independently to each order. A late contradiction restores the disputed order’s withdrawn reserve, not the other order’s, unless a storage or account-identity fault makes the shared book untrustworthy. An ID that would be staged on both orders is refused before publishing the second booking; both remainders are then held for review, with already confirmed fills and fees preserved. There is no automatic dispute clearing. Shared synthetic quotes model two opposite sides only, not competing same-side depth or real hedge behavior.
- **The account read does not create fills or withdrawals.** It must cover both scoped order records, including filled/working/withdrawn quantities, confirmed deal IDs and stops, plus the exact other fixture positions. The fixture uses a fixed row order. Omissions, duplicates, stale revisions and mismatches cannot establish a current join. Both histories must already be independently terminal and current. A changed order view invalidates the earlier account join. A separate equity mark and both daily locks still apply even if every number fits.
- **Reopening restores accounting, not proof freshness.** Quantities, deals, fees and the same-day latch are reconstructed from one canonical scratch prefix (at most 192 observations and 65,536 bytes), checked against an independently supplied revision/digest and exact fixture seed. Order histories, whole-account read and equity mark each require their own post-open evidence; in this fixture they remain current for at most three elapsed synthetic seconds. A separate Python process restored both orders before it booked only the late buy deal. A failed replacement leaves prior bytes and head unchanged and shows a conservative hold, not a newly reduced reserve. The stale-writer guard is sequential; this is not a concurrent lock, a durable head protocol, authenticated storage or Windows/power-loss validation.

## Verification

- **33 new tests**, **80 cross-order interleavings**, and a separate-process reopen passed. Tests include cross-order misrouting, duplicate deal claims, exact cap and slot boundaries, read and revision freshness, bounded/corrupt checkpoints, a stale writer, and an injected replacement failure. **243 offline Python tests** across eleven suites, **165 Backend tests** (one dependency deprecation warning), and **66 portable C++ no-send checks** passed.
- Twelve deliberately injected regressions in disposable copies were caught: cross-order release, weak account join, stale history, global ID reuse, cash as equity, excluding the opposite reserve, lost day latch, arithmetic-only clearance, failed-write publication, sequential stale overwrite, cached histories after restart, and a stale join after new order evidence.
- Chromium verified all three scenarios, keyboard navigation, reload, 320–1440 px layouts, and the `allow-scripts` preview iframe with zero network requests. Exact rebuild: **171,706 bytes**, SHA-256 `d0afdef4b61433a4dd706afaaf6df77bd57869d21b86bcb194a2c4e03354ab44`.
- The [Late-fill Recovery Notebook](OfflineEntryHistoryChecks.md), Execution Workbench, Offline Workbench, Recovery Notebook, Paper Replay, exit-delay and partial-close outputs still rebuild byte-for-byte. The v0.8 release, D-029 bundle, Sample History database and compile-only handoffs were not changed.

**No operator action is needed.** Private source backup remains paused. No orders, MT5, broker connection, Windows or native verification, new `.ex5`, release or deployment. This is bounded synthetic Stage 4 evidence, not stage sign-off; Stages 1, 4 and 6 remain open. The diagnostic is still on hold and recurring Exness recording is blocked.

## Developer reproduction

From the repository root with Python 3.13 and the existing Backend test dependencies:

```sh
PYTHONPATH=Backend python3.13 -m unittest discover -s EA/Tests/OfflinePairedOrders -v
PYTHONPATH=Backend python3.13 -m EA.Tests.OfflinePairedOrders.build_review LocalData/OfflinePairedOrders/new-review.html --check
```

`--check` runs the eleven offline Python suites. Export requires a new `.html` path and refuses to overwrite. The [browser check](../../Frontend/OfflinePairedOrders/check_browser.cjs) takes an HTML path and a local Chromium executable; it uses `playwright-core`.

[Paired reducer](../../EA/Tests/OfflinePairedOrders/book.py) · [Scratch journal](../../EA/Tests/OfflinePairedOrders/journal.py) · [Walkthrough cases](../../EA/Tests/OfflinePairedOrders/cases.py) · [Paired tests](../../EA/Tests/OfflinePairedOrders/test_book.py).
