# Tickframe · no-send safety fixture v0.3

**Status: 66 local fixture checks passed; HP MetaEditor compilation passed as reported by the operator.** This is one bundled compile-only handoff. It exercises the existing ten-symbol mapper with new synthetic entry safeguards. It is **not a chart EA, dashboard switch, broker diagnostic, order adapter, or demo trading test**. No cap, broker permission or stage sign-off changed.

## What v0.3 checks

| Area | Result in the portable harness |
| --- | --- |
| **Off, unresolved entries and reconciliation** | Off blocks new entries locally. If acknowledgement is missing or a mock intent is still outstanding, the fixture does not report confirmed Off. A receipt, empty working list, old revision, or rollover cannot release the reserved loss and projected margin. Partial results must reconcile to the original amount. If a fill races Off, retain the reservation until definitive terminal evidence and the filled exposure/protection are accounted for. Settling the book does not silently re-arm; the old intent ID cannot be reused. |
| **Weekend eligibility and cost stress** | A selected, exactly mapped crypto fixture can fit its verified open interval. The end is exclusive; a quote from before reopening is not accepted even if it is recent. Quote-only, close-only, maintenance, stale data, wide spreads and unverified calendar block new entries. At $10 equity, loss after supplied spread/slippage/fees, aggregate risk and stressed projected margin must still fit **$1 / $4 / $7**. No rounding up, tightening stops or dropping an unsafe residual on a partial close. |
| **Daily profit/drawdown** | $159.99 does not trigger a $160 target from a $10 start; $160.00 does. A $160 peak triggers the 40% drawdown at $96.00, not $96.01. A date flip or backdated mark cannot clear either lock. Verified fictional midnight clears the daily locks only; unresolved entries still block arming, and the new day needs its own reconciliation and explicit arm. |

[Reconciliation fixture](../../EA/Include/USTS/Recovery/OfflineEntryReconcile.mqh) · [Entry gate](../../EA/Include/USTS/Risk/OfflineEntryGate.mqh) · [66 cases](../../EA/Tests/OfflineNoSendSafety/OfflineNoSendSafetyCheck.mq5).

The C++ shim ran the same source with warnings-as-errors and undefined-behavior checks. Four separate in-memory mutations were detected: accepting a receipt as terminal, accepting a duplicate revision, including the closed session boundary, and ignoring stressed margin. Regression checks also passed: **46** v0.1 and **59** v0.2 portable mapping checks plus **41** Python tests (23 sizing, 7 weekend, 11 daily/paper). The two earlier handoffs, Offline Replay v0.8 and the Sample History database are unchanged.

These are invented session windows, prices, volumes, costs and reconciliation proofs. v0.3 has only one mock outstanding intent and in-memory state; it does not prove native persistence, actual cancellation, broker protection, acknowledgement authenticity or broker clock. The [paper ledger](OfflineEntryControlChecks.md) remains a separate offline fixture; no dashboard control or live/paper feed was added. Stage 1 remains open. The [later Python restart fixture](OfflineRecoveryChecks.md) tests two saved mock intents outside this handoff.

## HP run card — compile only

**Completed; no repeat needed.** The operator reported `0 errors, 0 warnings, 1937 ms elapsed, cpu='AVX2 + FMA3'` on the HP. The MetaEditor build was not restated for this compile. It was not an execution or broker test. The original steps are retained below for reference.

1. Save **`Tickframe-NoSendSafety-0.3-CompileCheck.mq5`** in a new folder such as **`Downloads\Tickframe-CompileCheck-v0.3`**, outside the MT5 data folder. It is standalone and does not replace v0.1 or v0.2.
2. Leave **MT5 closed**. In **MetaEditor**, go to **File → Open**, select the new v0.3 file and click **Compile** (or press **F7**).
3. Report the **Errors** tab summary. Target: **`0 errors, 0 warnings`**. If it fails, send the first message and line number without folder paths or account details.

Leave any generated `.ex5` in that folder. **Do not run it, attach it to a chart, use Strategy Tester, or enable Algo Trading.** No sign-in, installation or additional MT5 check is needed.

SHA-256: `77155b4487cc71f241d4651389dead8aaaecaddc37c6d283fb850bf5685080b5`.

From the repository root, reproduce the portable checks with `python3 EA/Tests/OfflineNoSendSafety/check_offline_no_send.py`. Add `--handoff <new-path.mq5>` to generate a new copy after the checks; the exporter refuses overwrite. There has been no release or source push.
