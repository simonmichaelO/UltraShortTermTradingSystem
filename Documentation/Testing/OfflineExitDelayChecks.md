# Tickframe · delayed exit stress

**D-026 · Paper simulation only.** An observed stop is not a fill. The replay now records *when a trigger was first seen*, *when it becomes eligible for simulated pricing*, and *which observed quote was actually used*. It does not transmit or simulate acknowledgement of a broker instruction.

## Six controlled cases

These are 26-second synthetic EURUSD tapes with the same initial paper entry. Times are elapsed fixture seconds, not MT5 or broker timestamps. **Unpriced does not mean zero loss or a flat position.**

| Case | Trigger → eligible → priced | Missing seconds while waiting | Closed paper P/L |
| --- | --- | ---: | ---: |
| Immediate reference | t=16 → t=16 → t=16 | 0 | −$40.80 |
| Delay, worse price | t=16 → t=18 → t=18 | 0 | −$67.80 |
| Delay, price rebounds | t=16 → t=18 → t=18 | 0 | −$17.40 |
| Eligible quote missing | t=16 → t=18 → t=22 | 5 | −$103.80 |
| Stop first seen after gap | t=21 → t=23 → t=23 | 0 | −$97.80 |
| No eligible quote returns | t=16 → t=18 → — | 9 | **Open; no realized exit** |

On the **same worsening tape**, the immediate and two-second cases lost **$40.80** and **$67.80** respectively after costs. Both started with the same modeled entry risk of **$39.60**; that estimate is not a cap on realized loss. The separate bounce case still closes once at the eligible quote, even though the price moves back above the stop.

### What happened in the gap case

1. The stop was observed at **t=16**. No close was booked on the trigger alone.
2. There were no quotes from **t=17 through t=21**, including the eligible second **t=18**. No price, mark, or fill was invented. The virtual position occupied its slot throughout the gap.
3. Under this paper stress assumption, the replay priced the exit at the first later quote, **t=22**: **4 seconds** beyond eligibility. The after-cost loss exceeded the entry-risk estimate by **$64.20**. The tape cannot establish what happened during those missing seconds, and the result is not an estimate of what a broker actually filled.

**When no eligible quote returned**, the open paper exposure kept its **$39.60 original loss estimate** and **$55.20 projected margin**. Cash was **$998.20** after the entry fee, with no exit fee, realized exit or ending equity mark. A quote before eligibility can support a floating mark, not a close. If the first stop is only seen after a gap, the model timestamps that observation and does not backdate it.

## Safety and accounting rules checked

- The first exit reason and eligibility time stay fixed. A later stop breach can be recorded while another exit reason is waiting, but does not create a second close. The original stop is not moved. No same-tick reopen.
- Each case uses the first valid observed bid (long) or ask (short) at or after eligibility, with supplied slippage. This is a **pricing assumption for the paper replay**, not a proposed live stop delay, retry policy, or guarantee of fill. No synthetic tape-end liquidation can bypass the delay.
- The cost bridge separates entry and exit midpoint drift, spread, slippage and fees without charging a cost twice. A change in the trigger-to-final exit value can include spread/slippage changes, not just the midpoint movement. The paper daily lock can latch while the position waits; it does not change the independent account trace or define an emergency order policy.
- Immediate-exit behavior remains the default. The earlier Paper Replay report reproduces byte-for-byte. Partial or ambiguous real exits, actual broker protection and native restart/clearing are not verified here. **Stage 1 stays open. No HP action, MT5, broker connection, chart test, or new release.**

## Reproduce

From the project root with the existing backend dependencies (Linux/macOS):

```sh
PYTHONPATH=Backend python3 -m unittest discover -s EA/Tests/OfflineExitDelay -v
PYTHONPATH=Backend python3 -m EA.Tests.OfflineExitDelay.build_exit_report LocalData/OfflineExitDelay/new-report.md
```

The exporter requires a new path and will not overwrite an existing report. [Fixed cases](../../EA/Tests/OfflineExitDelay/exit_cases.py) · [Tests](../../EA/Tests/OfflineExitDelay/test_exit_delay.py) · [Paper runner](../../EA/Tests/OfflineShadowReplay/shadow_runner.py) · [Previous paper replay](../../Documentation/Testing/OfflineShadowReplayChecks.md).
