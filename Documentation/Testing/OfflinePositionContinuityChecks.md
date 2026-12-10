# Tickframe Position Continuity

**D-033 · Entry-to-close evidence on two mock tickets.** Open `LocalData/OfflinePositionContinuity/Tickframe-Position-Continuity.html` and select **See the restart**. The sell ticket has one booked exit and **0.03 lots still open**. The other order is not a position yet: its full **0.04-lot entry reserve** is still on the account. The file contains three scenarios and 18 snapshots; no install, terminal or server is needed.

## One ticket shrinks; the other reserve stays

This is a new fictional tape, not a change to the [Paired-order Review](OfflinePairedOrdersChecks.md). The sell order originally requested 0.05 lots. A matched execution confirms 0.04 lots at 108074, then current entry history verifies withdrawal of the remaining 0.01. The separate buy order starts with 0.04 lots reserved. Two other fixture positions contribute $28.82 modeled loss and $47.24 margin throughout.

| Fixture second | Cumulative sell entry | Sell still open | Sell closed / close still working | Buy entry reserve | Projected account loss / margin¹ |
| --- | ---: | ---: | ---: | ---: | ---: |
| 6 · sell entry withdrawal verified | 0.04 | 0.04 | 0.00 / no close | 0.04 | $42.18 / $74.60 |
| 7–8 · observed 0.02-lot close linked; receipt only | 0.04 | 0.04 | 0.00 / 0.02 | 0.04 | $42.18 / $74.60 |
| 9 · first exit confirmed | 0.04 | 0.03 | 0.01 / 0.01 | 0.04 | $41.72 / $73.68 |
| 10–11 · reopen; old capture refused | 0.04 | 0.03 | 0.01 / 0.01 | 0.04 | $41.72 / $73.68 |
| 12 · second exit joins cumulative proof | 0.04 | 0.02 | 0.02 / 0.00 | 0.04 | $41.26 / $72.76 · blocked |
| 14 · buy fill and withdrawal verified; residual book joins | 0.04 | 0.02 | 0.02 / 0.00 | 0.00 | $40.46 / $70.92 · fits the offline review |

¹ Lots are in separate ledgers. Projected figures include a hypothetical 0.02-lot entry adding $10.00 modeled loss and $20.00 margin. The $105 fictional equity basis yields $10.50/$42.00/$73.50 caps; its independent mark becomes current at t=12. The candidate is never booked. At t=12 the numbers fit, but the unresolved buy reserve still blocks the review. At t=14 a read that repeats the pre-close sell size (0.04) also fails. Only a current join sees the buy’s 0.02-lot fill and withdrawal of its other 0.02, while counting just 0.02 lots open on the sell. Opposite positions are not netted.

## Cost and protection checks

| Exit deal | Lots | Gross P/L | Entry fee attributed | Exit fee paid | Net realized |
| --- | ---: | ---: | ---: | ---: | ---: |
| 961 · executed t=8, joined t=9 | 0.01 | +$0.17 | $0.03 | $0.03 | +$0.11 |
| 962 · executed t=11, joined t=12 | 0.01 | −$0.13 | $0.03 | $0.03 | −$0.19 |

Net realized P/L on the closed slice is **−$0.08**. At the final joined account read there are **$0.18 entry fees** and **$0.06 exit fees** paid, with **$0.12** of the already paid entry fees attributed to the open lots. The $80 starting cash ends at **$79.80**; allocating the entry fee to P/L is not a second debit. The projection uses the $105 equity mark, not cash or the close P/L. The supplied exit prices are mock execution facts, not a prediction, quote-derived execution or guarantee of price. The sell’s modeled open loss falls from $1.84 to $0.92 and its margin from $3.68 to $1.84; no close amount is subtracted until evidence joins.

- **Missing residual stop:** booked exits remain in the ledger, but the 0.02-lot sell remainder stays on the book without verified protection. A read with the right amounts cannot clear that veto. Later evidence of the exact original stop can join without repeating a fee. Modeled risk is not a limit on an unprotected loss.
- **Late sell entry conflict:** a conflicting scoped report recalls only the 0.01-lot withdrawn sell entry remainder. The 0.02 lots already closed, P/L, fees and unrelated buy reserve are unchanged. The hold persists on reopen.
- **Other boundaries:** a same-day drawdown lock blocks the candidate but does not discard separately supplied close facts. A completed full exit frees only the linked position slot. A step-aligned 0.01-lot residual below the fixture’s 0.02-lot request minimum stays on the book for review, not rounded away.

## How the evidence joins

- A close observation links only to the first order’s **single confirmed protected entry deal**, with a fresh, verified terminal entry outcome at handoff. The close position’s identity, volume, price, original stop and cost basis come from that ledger, not a second position seed. Unlinked, wrong-ticket, pre-terminal or off-grid observations cannot start the fixture close. After handoff, the legacy entry-only position view cannot overwrite the current residual; late scoped deal or notice contradictions can still hold the entry reserve.
- Cumulative close proof must balance both **filled = open + closed** and **planned close = closed + still working + withdrawn**; original entry quantity separately equals **filled + reserved + entry withdrawn**. A revised close read cannot rewrite, omit or backdate an already accounted deal. Additional IDs cannot be booked both for entry and for exit. An observation, receipt, expiry or stale read is not a fill.
- The residual account read joins both tickets, entry and exit deal IDs, close quantities, protection and the other fixture positions. The handoff's entry amounts are historical; the residual is joined from current close proof, not from pretending the old entry snapshot still describes an open position. The other entry history, residual proof, account read and equity must independently be current. A same-day latch still blocks the candidate even after rebound. No broker rollover or emergency policy is modeled.
- One canonical scratch prefix binds the pair, close and evidence revisions to a separately supplied digest and record count. It is limited to 192 observations and 65,536 bytes. A separate process restored the first exit, both entries/reserves and their fees, then booked only the second exit. Reopening clears freshness. A failed replacement preserves prior bytes and shows a hold; the failing writer’s view does not publish a newly smaller position. This is single-writer QA, not a concurrent lock, authenticated broker data, a durable native store or power-loss validation.

## Verification

- **28 new tests**, 20 entry/close/reopen interleavings and an independent-process restart passed. The twelve offline Python suites total **271 tests**. The **165 Backend tests** (one dependency deprecation warning) and **66 portable C++ no-send checks** passed. Ten deliberately injected regressions were caught: stale captured proof, ignored residual stop, weak account join, double fee debit, duplicate deal ID, reducing from a receipt, losing the buy reserve, retaining the pre-close risk row, rewriting a close, and publishing a failed write.
- Chromium verified all scenarios, keyboard navigation, reload, layouts from 320 to 1440 px, and an `allow-scripts` preview iframe with zero network requests. The export builds byte-for-byte twice: **161,534 bytes**, SHA-256 `5c02e8f13786a0137f6a955fc39304f7e39d854121d047cb90c61257b9adce52`.
- The Paired-order Review, Late-fill Recovery Notebook, Execution Workbench, Offline Workbench, Recovery Notebook, Paper Replay, and exit-delay and partial-close outputs still rebuild byte-for-byte. v0.8, the D-029 source bundle, compile-only handoffs and Sample History are unchanged.

**No operator action is needed.** No MT5, broker access, Windows verification, new `.ex5`, release or deployment. No arming, orders or close commands. GitHub backup is still paused until the owner asks. Stage 1, 4 and 6 remain open. The read-only diagnostic remains on hold; recurring Exness recording is blocked.

## Reproduce locally

From the repository root with Python 3.13 and the existing Backend test dependencies:

```sh
PYTHONPATH=Backend python3.13 -m unittest discover -s EA/Tests/OfflinePositionContinuity -v
PYTHONPATH=Backend python3.13 -m EA.Tests.OfflinePositionContinuity.build_review LocalData/OfflinePositionContinuity/new-review.html --check
```

The exporter requires a new `.html` path. [Reducer](../../EA/Tests/OfflinePositionContinuity/book.py) · [Scratch journal](../../EA/Tests/OfflinePositionContinuity/journal.py) · [Continuity tests](../../EA/Tests/OfflinePositionContinuity/test_continuity.py) · [Browser check](../../Frontend/OfflinePositionContinuity/check_browser.cjs).
