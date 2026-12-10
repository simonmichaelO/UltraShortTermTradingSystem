# Tickframe Stop Recovery

**D-034 · Synthetic stop evidence, no sending.** Open `LocalData/OfflineStopRecovery/Tickframe-Stop-Recovery.html` and select **See the restart**. The file shows the last confirmed stop, last reported price and pending target separately. It has three scenarios and 18 snapshots, with no install, terminal, server or account required.

## What survived the restart

The fixture reads the joined [Position Continuity](OfflinePositionContinuityChecks.md) scratch checkpoint, not its exported HTML. The sell entered at **108074** in integer fixture points and still has **0.02 lots open** after the recorded partial close. Its separate buy ticket still has **0.02 lots** with stop **108030**. The earlier **−$0.08 realized P/L**, **$79.80 cash**, and **$0.18 entry / $0.06 exit fees** remain unchanged throughout. No new fill is priced or booked.

| Fixture event | Last confirmed sell stop | Pending / current evidence | Sell loss in projection |
| --- | ---: | --- | ---: |
| t=15 · original stop read joins | 108110 | Current proof of original stop | $0.92 |
| t=16 · entry-price proposal and receipt | 108110 | 108074 only proposed; original proof still current | $0.92 |
| t=17 · exact position and quote confirm | 108074 | Entry-price stop now verified | **$0.20** |
| t=18 · next proposal and receipt | 108074 | 108064 still pending | $0.20 |
| t=19–20 · separate reopen, old capture refused | 108074 (historical) | 108064 still pending; no current stop proof | $0.92 fallback |
| t=21 · current read matches the pending change | 108064 | Exact post-open size, stop, proposal ID and quote join | **$0.00 modeled** |
| t=22 · wider-report branch | 108064 (historical) | 108124 is reported, not adopted; current proof lost | **$1.20 fallback** |

At the independent **$100 equity** mark, the hypothetical entry’s projected aggregate loss moves from **$40.46 → $39.74 → $39.54** as the two improvements are actually verified. Its projected margin stays **$69.92** throughout. A proposal or receipt alone cannot create that reduction; after restart, the fallback applies until re-verification. Both tickets, the earlier close history, and the other fixture positions must match a current account read. The equity mark must also be current, and a retained daily lock still vetoes the candidate. Nothing is booked or armed.

## Why the entry price is not break-even

For the open 0.02-lot sell residual, the fixture allocates **$0.06** of the already paid entry fee, **$0.06** for a hypothetical exit fee, and **$0.08** for a four-point adverse execution buffer. With entry and hypothetical exit both on executable price terms, the model does not subtract spread again. A stop at the original entry price would therefore lose **$0.20** under those assumptions. The cost-adjusted stop is ten points below the sell entry (**108064**), where the projected net on **the residual only** is zero. That does not erase the earlier realized loss or guarantee a zero-loss exit. Modeled profits never offset the other ticket’s risk.

## Refusal and recovery rules

- A new proposal binds the complete fixture/order/ticket/symbol identity, previously confirmed stop, remaining size and unused request ID. It must tighten in the correct direction and sit on the safe side of the executable bid (buy position) or ask (sell position), with the three-point fixture buffer. A receipt cannot change the last confirmed stop. A current position read for the old stop can re-verify it but cannot discharge an unresolved proposal for a new stop.
- A confirmation requires a complete current snapshot of the same residual, the matching applied ID and a separately observed same-second quote. The capture is strictly after reopen, and a changed stop’s capture is after its proposal. A new revision does not make a pre-restart capture fresh. A repeated revision can’t be retimed. The fixture’s proof window is at most three elapsed synthetic seconds. A broken scoped quote cannot be replaced by an old one; a quote reaching the stop infers **no** fill. A rebound alone does not restore protection proof.
- Missing, wider, mismatched or stale evidence blocks the candidate without changing the last confirmed stop, open volume or fees. The projection reverts to at least the original sell loss estimate while protection is unconfirmed; a current wider reported price can raise that fallback. These are illustrative estimates, **not** loss ceilings for missing protection or a gap. The wider-report branch recovers only on new matching proof. There is no automatic retry, repair, stop move or emergency action.
- The stop journal binds a canonical prefix of at most **192 observations / 65,536 bytes** to the exact independently verified D-033 head. The source prefix remains read-only. The stop prefix has its own independent revision/digest. A separate Python process verifies both prefixes, restores the last confirmed stop and unresolved proposal, and demands new quote, position, account and equity evidence. A failed write or a sequential stale writer does not publish the lower estimate. This single-writer fixture is not a two-file transaction, multi-writer lock, authenticated store, Windows/power-loss validation, or a real recovery protocol.

This slice holds the settled residual quantities fixed. It does not generate trailing signals, perform stop amendments, establish venue stop/freeze levels, or handle a new close racing the stop observation. If the read implies different size, deal history, or other-account exposure, the join refuses it; no re-anchoring or live remediation policy is implemented.

## Verification

- **27 new tests** passed, including **888** directional volume/fee boundary combinations and a separate-process reopen. The thirteen offline Python suites total **298 tests**. **165 Backend tests** (one dependency deprecation warning) and the existing **66 portable C++ no-send checks** passed.
- Eleven deliberate regressions were caught in disposable copies: applying a receipt, ignoring stop costs, crediting projected profit against other risk, using the wrong quote side, accepting a wider historical stop, retaining proof through a quote crossing, dropping pending state on reopen, weak account join, missing same-second quote, ignoring the source checkpoint, and publishing after a failed write.
- Chromium verified three scenarios, keyboard navigation, reload, 320–1440 px layouts, the script-only preview iframe and zero network requests. The export is deterministic: **166,145 bytes**, SHA-256 `a85e4842c0e4ca9cb92aaa5000f0dff213923bc436167296fee9cd6817e36f4e`.
- All prior standalone reviews still rebuild byte-for-byte, as do the earlier exit-delay and partial-close reports. The v0.8 release, D-029 source bundle, Sample History DB and compile-only handoffs are unchanged.

**No operator action is needed.** Private GitHub backup stays paused until the owner asks. No native runtime, `.ex5`, Windows/MetaEditor check, MT5 connection, broker access, release or deployment. This is partial offline Stage 4 evidence only; Stages 1, 4 and 6 remain open. The one-time diagnostic stays on hold and recurring Exness recording is blocked.

## Reproduce

From the repository root with Python 3.13 and the existing Backend test dependencies:

```sh
PYTHONPATH=Backend python3.13 -m unittest discover -s EA/Tests/OfflineStopRecovery -v
PYTHONPATH=Backend python3.13 -m EA.Tests.OfflineStopRecovery.build_review LocalData/OfflineStopRecovery/new-review.html --check
```

The exporter refuses to overwrite a file. [Reducer](../../EA/Tests/OfflineStopRecovery/book.py) · [Scratch journal](../../EA/Tests/OfflineStopRecovery/journal.py) · [Fixture tests](../../EA/Tests/OfflineStopRecovery/test_stop.py) · [Browser check](../../Frontend/OfflineStopRecovery/check_browser.cjs).
