# MetaTrader 5 Expert Advisor

There is no runnable EA or order path. `Experts/` is reserved for the future chart-attached entry point. `Include/USTS/` namespaces modules to avoid collisions in an eventual MT5 installation. `Tests/` holds offline fixtures and verification tools.

The approved first native slice is [offline symbol mapping v0.1](../Documentation/Testing/OfflineSymbolMappingChecks.md). `Include/USTS/Instruments/OfflineSymbolMap.mqh` consumes only explicit synthetic fixture records. `Tests/OfflineSymbolMapping/` contains the check script and the Arena verifier. The operator reported **0 errors, 0 warnings** when compiling the standalone handoff in MetaEditor 5.00 build 6380 on the HP. This was a compile-only check; native runtime is not verified. **Do not run the handoff or attach it to a chart.** No broker data, execution routing or account protection is implemented here.

The target EA now includes BTCUSD and ETHUSD. The separate [ten-symbol mapping v0.2](../Documentation/Testing/OfflineSymbolMappingV2Checks.md) passed 59 portable host checks and its operator-reported HP compile with **0 errors, 0 warnings**. The compiled v0.1 fixture still covers only the original eight. The separate [Python weekend eligibility fixture](../Documentation/Testing/OfflineWeekendEligibilityChecks.md) passed its first synthetic session and minimum-size checks; it is neither native runtime nor broker proof.

The [offline entry-control and paper fixture](../Documentation/Testing/OfflineEntryControlChecks.md) tests manual Off, Auto, both daily stops, a synthetic weekend checkpoint and a separate virtual ledger. It does not add a dashboard command or broker-facing code.

The [no-send safety v0.3 checkpoint](../Documentation/Testing/OfflineNoSendSafetyChecks.md) adds synthetic pending-entry reconciliation, day locks, session boundaries and stressed minimum-volume checks. All 66 portable checks passed. The operator reported **0 errors, 0 warnings** when compiling the standalone v0.3 handoff on the HP. It remains **compile only**; do not run it or repeat the checkpoint.

The [two-intent restart lab](../Documentation/Testing/OfflineRecoveryChecks.md) tests a closed scratch checkpoint, conservative reservations, how a protected fill is counted once, and fresh reconciliation, day verification and arming. It is Python fixture evidence with a separate read-only HTML walkthrough, not native persistence or a dashboard command.

The [offline paper replay](../Documentation/Testing/OfflineShadowReplayChecks.md) reuses the v0.8 fixture signal and sizing primitives. It calculates separate paper outcomes with generated quotes, entry delay and gaps; no live or demo account is used. The [optional exit-delay tests](../Documentation/Testing/OfflineExitDelayChecks.md) distinguish the trigger, the first eligible pricing observation and unresolved simulated exposure. No native paths or risk limits changed.

The [partial-close restart check](../Documentation/Testing/OfflinePartialCloseChecks.md) tests exact deal and fee accounting alongside the remaining open volume, modeled risk and margin. It uses an independent scratch file and fictional proof, not a broker adapter, native checkpoint or command path.

The [Offline Workbench](../Documentation/Testing/OfflineWorkbenchChecks.md) integrates the mock close and verified reservations with integer portfolio cap checks. Holding both sides and an unresolved intent consumes budget even when the selected symbol differs. This is a fixed evidence walkthrough, not a native adapter.

[Offline symbol and lot-size checks](../Documentation/Testing/OfflineSymbolSizingChecks.md) in `Tests/OfflineSymbolSizing/` remain synthetic Python reference tests only. Their sizing logic and risk limits are unchanged and have not been ported in this slice.
