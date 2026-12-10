# Tickframe Late-fill Recovery Notebook

**D-031 · Synthetic entry recovery, no order sending.** Open `LocalData/OfflineEntryHistory/Tickframe-Late-fill-Recovery.html` and choose **Fill reports after restart**. The event **Verified history releases only the remainder** shows the result. The notebook has three scenarios and 26 snapshots. It needs no server, installation, account, or MT5. The earlier [Execution Workbench](OfflineExecutionChecks.md) stays unchanged; its ordered, same-second fixture serves as this lab’s pricing model.

## What the lab observed

The main case uses a fictional **0.04-lot EURUSD sell limit**. Loss and margin are modeled USD, not capital-at-risk guarantees.

| Fixture second | Evidence | Accounting result |
| --- | --- | --- |
| 2–5 | Quote saved at 108074 for one step. A cancellation request, its receipt, and a notice claiming all lots were withdrawn follow. The claimed cutoff is t=4. | Zero confirmed fills; all **0.04 lots** still reserved with **$2.00** modeled loss and **$3.68** margin. |
| 6 | A fresh session reopens the closed journal. A read captured at t=5 is rejected. | The saved t=2 price and full reservation survive. Reopening supplies no fresh history. |
| 7 | A report of a t=2 execution arrives, without verified initial protection. | The 0.01-lot leg is recorded but not booked. No fee is charged and no reserve is released. |
| 8 | The same execution matches the original protective stop, 108110. | **0.01 lots confirmed**, **0.03 still reserved**, one **$0.03** entry fee. Held loss estimate **$0.46** plus **$1.50** in working loss; total modeled margin **$3.68**. |
| 9–10 | A fresh but flat history read omits the confirmed deal. It fails the join. A corrected terminal notice then accounts for the deal. | Neither the flat read nor the corrected notice on its own moves the reserve. |
| 11–15 | Current history covers the cutoff and joins the deal, position and stop. The deal is replayed, then the journal is reopened again. | Only **0.03 lots** are verified withdrawn. The **0.01-lot position**, **$0.46** modeled loss, **$0.92** margin and **$0.03** fee survive. The second reopen keeps historical accounting but does not make proof fresh. |

- **Missing execution quote:** a market order has no quote in its only eligible second. A later same-order report with a plausible price cannot supply the missing observation. The **0.04-lot reserve, $2.24 modeled loss and $3.68 margin** stay on review hold; a flat read cannot lift it.
- **Late conflict after release:** a separate buy-limit case initially verifies zero fills and withdraws all 0.04 lots. A later report for the same order disputes that result. The lab restores the full reserve (**$1.52 modeled loss, $3.68 margin**), does not book a disputed fee, and keeps the hold on reopen. If a position was already verified, the hold preserves its booked volume and fee and restores only the previously withdrawn remainder.

## Evidence rules and limits

- Distinguish **execution**, **first report**, **confirmation**, **history capture**, and **reopen** times. An old execution can book after expiry or cancellation only when its original observed price, offer size, fees, scope, order and ticket join. There is no quote backfill or second use of a quote’s modeled liquidity. The terminal cutoff is exclusive.
- A terminal notice and a separate complete history read are different fixture records. Withdrawal needs a current capture strictly after this session opened, covering the cutoff and matching the known deals, zero working quantity, and the reported remaining position and stop. A report from an already-seen history revision cannot be made fresh by changing its arrival time. Current history can expose an unproved leg or an unexplained position, but it cannot erase that evidence or book a fee by itself. Known scoped contradictions can hold or restore the reserve. The model has no automatic dispute clearing, flattening, cancellation command, or retry.
- The scratch journal stores a bounded, replayed event prefix (at most 192 observations and 65,536 bytes), not independently edited balance totals. It must match an independently passed revision and digest, and a seed for the exact fixture order. A failed replacement leaves the old bytes in place; the failing writer reports a hold, not a newly verified outcome. This is single-writer QA. Neither a digest nor the supplied evidence proves authenticated storage, multi-writer safety, Windows persistence, power-loss durability, or a real broker history.
- This is one intent and a fixed cost model. The [two-intent account gate](OfflineRecoveryChecks.md) is still separate. No claim that the model can value an unobserved or unprotected deal, recover a real fill, open a new position, or verify a demo account. No account or release gate changes.

## Verification

- **26 new tests** passed, including a separate Python process reopening the journal and booking the late leg, and **288 buy/sell permutations** of two deals, a notice and a receipt. Checks also cover cutoff equality, the original stop, duplicate and conflicting records, history omissions, stale capture, unjoined position quantity, wrong binding, damaged bytes, sequential stale writers and a failed replacement.
- **210 offline Python tests**, **165 Backend tests** (one dependency deprecation warning), and the **66** existing portable C++ no-send checks passed. Eleven deliberately injected regressions in disposable copies were caught, including early release from a notice, forgetting execution time, stale capture, missing stop proof, incomplete coverage, dropped history evidence, ignored unexplained quantity, ignored recall, inclusive cutoff, ignored checkpoint digest and publishing a failed write.
- Chromium passed all three scenarios, keyboard navigation, reload, 320–1440 px layouts and a sandboxed `allow-scripts` iframe with zero network requests. The HTML exports twice byte-identically: **150,257 bytes**, SHA-256 `63c8bc20b61ac4e311663bfa53ed43d187a59ea990d4e33bca9cf0f3698f06e7`.
- The original Workbench, Execution Workbench, Recovery Notebook, Paper Replay, exit-delay and partial-close outputs still rebuild byte-for-byte. The D-029 source bundle, v0.8 release, Sample History database and compile-only handoffs are unchanged.

**No operator action is needed.** Private source backup remains paused until the owner asks. No MT5, native EA, Windows repeat, `.ex5`, broker connection, deployment or GitHub transfer. This is partial offline Stage 4 evidence; Stages 1, 4 and 6 are not signed off. The one-time diagnostic is still on hold and recurring Exness recording is blocked.

## Developer reproduction

From the repository root with Python 3.13 and the existing Backend test dependencies:

```sh
PYTHONPATH=Backend python3.13 -m unittest discover -s EA/Tests/OfflineEntryHistory -v
PYTHONPATH=Backend python3.13 -m EA.Tests.OfflineEntryHistory.build_notebook LocalData/OfflineEntryHistory/new-notebook.html --check
```

The exporter runs the ten offline Python suites with `--check`, requires a new `.html` path and never overwrites an existing deliverable. No developer tools are needed to view the exported notebook.

[Reducer](../../EA/Tests/OfflineEntryHistory/model.py) · [Scratch journal](../../EA/Tests/OfflineEntryHistory/journal.py) · [Walkthrough cases](../../EA/Tests/OfflineEntryHistory/cases.py) · [Restart and history tests](../../EA/Tests/OfflineEntryHistory/test_history.py) · [Browser check](../../Frontend/OfflineEntryHistory/check_browser.cjs).
