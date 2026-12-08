# Tickframe · partial-close recovery

**D-027 · Offline, paper evidence only.** The mock close finished, but the position was not flat. The restart test used a new Python process to reload the first booked leg and the open exposure together, then record one additional verified deal without double-counting the first. Nothing was sent to, retried on, or cancelled at a broker.

## What survived the restart

One fictional EURUSD position starts at **0.06 lots**, with a pre-recorded mock close for **0.04 lots**. Minimum close request and volume step are **0.02** and **0.01** lots for this fixture only. These are last-verified paper records, not current account equity or broker specifications.

| Evidence | Lots closed | Lots still open | Close lots unresolved | Realized P/L | Remaining modeled loss / projected margin |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Before any deal is confirmed | 0.00 | 0.06 | 0.04 | $0.00 | $39.67 / $55.27 |
| Receipt only | 0.00 | 0.06 | 0.04 | $0.00 | $39.67 / $55.27 |
| First verified deal | 0.02 | 0.04 | 0.02 | +$0.32 | $26.45 / $36.85 |
| After restart: last verified snapshot | 0.02 | 0.04 | 0.02 | +$0.32 | $26.45 / $36.85 |
| Unexplained zero position rejected | 0.02 | 0.04 | 0.02 | +$0.32 | $26.45 / $36.85 |
| Both deals joined; original stop verified on remainder | 0.04 | 0.02 | 0.00 | −$1.78 | $13.23 / $18.43 |
| Same deals reported again | 0.04 | 0.02 | 0.00 | −$1.78 | $13.23 / $18.43 |

The restart restored the first deal (501), realized P/L and both remaining reservations, but not proof freshness. Deal 502 occurred during the gap. A fresh cumulative snapshot joined the two deals to the same close and position, with **0.00** lots working, **0.00** withdrawn, and **0.02** still open at the original stop in the fixture. Repeating the same deal history under a newer revision changed neither the realized P/L nor the remaining reservations.

The quantity checks follow two separate totals: **closed + still open = original position**; **closed + working + withdrawn = planned close**. A receipt alone proves neither a fill nor a change to those quantities.

## After-cost P/L versus cash

| Deal | Lots closed | Gross P/L | Entry fee share | Exit fee | Net realized |
| --- | ---: | ---: | ---: | ---: | ---: |
| 501 | 0.02 | +$0.40 | $0.05 | $0.03 | +$0.32 |
| 502 | 0.02 | −$2.00 | $0.06 | $0.04 | −$2.10 |

- The **$0.17** entry fee was paid in full at open. The closed legs' shares are P/L attribution, not new debits. Cumulative integer allocation leaves **$0.06** with the open slice. Supplied executed prices are not charged a second spread or slippage adjustment.
- Paper cash is **$998.16**: **$1,000.00** starting cash plus **−$1.78** realized P/L, less the open slice's entry cost. No floating value or equity mark is inferred.

## Refusal and remainder checks

- A planned **0.05**-lot close of **0.06** would leave **0.01**, below this fixture's **0.02** minimum. The plan is refused, not rounded into a full close. If a **separate full-close fixture** definitively reports only **0.05** executed and **0.01** withdrawn, the verified **0.01-lot** residual stays on the book with **$6.62 / $9.22** of modeled loss/projected margin and a grid-review veto. A step-aligned execution fragment is not itself a new request.
- Missing, stale, foreign, conflicting or incomplete close evidence does not release known exposure. A snapshot's observation time must be after the session opened and at most three fixture seconds old. It cannot omit, change or duplicate a confirmed deal, or add a deal dated within an earlier complete snapshot. These are synthetic evidence rules, not broker timing policy.
- Fully verified deal quantities can be booked even if the remainder's stop is unconfirmed. A missing or mismatched stop keeps the close-side veto in place; no stop is moved. Even a clear close-side check **does not arm Auto** or replace day, account, or reconciliation gates.
- The single scratch writer uses bounded data and an independently supplied digest. An injected replacement failure preserved the previous checkpoint. A digest is not authenticated storage or proof of power-loss durability. Residual loss and margin are proportional shares of the original model, rounded up to a cent; they are neither evidence of actual protection nor loss guarantees. Native storage, real deal histories and cross-symbol margin are outside the check.

**No HP action or MT5 session is needed. Stage 1 remains open.** Earlier compile-only handoffs and paper reports stay separate.

## Reproduce

From the project root:

```sh
python3 -m unittest discover -s EA/Tests/OfflinePartialClose -v
python3 -m EA.Tests.OfflinePartialClose.build_close_report LocalData/OfflinePartialClose/new-report.md
```

The exporter will not overwrite an existing report. [Fixture ledger](../../EA/Tests/OfflinePartialClose/close_ledger.py) · [Restart and fault tests](../../EA/Tests/OfflinePartialClose/test_close_ledger.py) · [Prior exit-delay check](../../Documentation/Testing/OfflineExitDelayChecks.md).
