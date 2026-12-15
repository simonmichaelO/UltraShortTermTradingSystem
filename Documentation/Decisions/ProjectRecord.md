# Living project record

| Field | Current value |
|---|---|
| Stage | Stage 1 remains open. On the HP, the operator reported a matched read-only Standard MT5 demo (5.00 build 6380), MetaEditor, eight advancing quote rows and partial specs. Account permissions, full symbol properties, trading sessions, day boundary and calendar freshness are unverified. D-020 completed the eight-symbol offline compile checkpoint only. D-021 adds two unverified crypto instruments to the target; v0.2 includes them in synthetic mapping only, with an operator-reported clean HP compile. Offline Replay v0.8 save/restart/restore are operator-confirmed on Windows; the Windows Wide spread case is unconfirmed. No Stage 1, 4 or 6 sign-off. |
| Starter version | `stage1-v0.1` (documentation and non-executable scaffold) |
| EA, API and dashboard versions | No runnable EA. Native offline symbol mapping v0.1 is an eight-symbol compile checkpoint; v0.2 is a ten-symbol synthetic fixture with an operator-reported clean HP compile. The no-send safety v0.3 synthetic fixture passed its portable checks and the operator-reported HP compile. The two-intent restart check, day restore and separate paper ledger are Python fixtures. The Recovery Notebook, Paper Replay, Offline Workbench, Execution Workbench, Late-fill Recovery Notebook, Paired-order Review, Position Continuity, Stop Recovery and Stop & Close Race are standalone HTML views, not control surfaces. Delayed exits and partial-close recovery have separate synthetic evidence. `offline-replay-v0.8` and `offline-symbol-sizing-v0.1` (synthetic only); opt-in `web-local-workspace-v0.7`; separate dashboard `web-sample-v0.4`, `web-auth-lab-v0.3.2`, offline storage `web-storage-lab-v0.5`, and Sample History `web-sample-history-v0.6`. All use synthetic data only. |
| Source control | Earlier Windows restore (`d55f065`, nine tags) and v0.7 push (`1aba03f`) were operator-reported. The v0.8 fast-forward completed; the last ref audit matched GitHub `main` and `offline-replay-v0.8` to `2ff16c5` and `offline-symbol-sizing-v0.1` to `32cdb4c`. GitHub was publicly readable at that audit. The owner has since confirmed the existing repository is now Private (operator-reported; not re-audited from Arena). No workspace remote or push for the offline source checkpoint. The HP replay test used the ZIP, not a Git checkout. |
| Requirements | [Master specification](../MasterSpecification.md), preserved separately from provisional design choices |
| Current practical task | The [account-protection week](../Testing/OfflineAccountProtectionChecks.md) passes offline on top of the [safety-gate week](../Testing/OfflineSafetyGatesChecks.md): capital movements re-base the day instead of booking profit, a day start must be proved rather than derived, a restart across midnight leaves the day unproved with no early latch reset, an install never trades on its own, an unapproved account mode or impaired dependency disarms, and none of it traps the review of an exit. No operator action is queued. The owner resumed the [source backup](../Installation/HostingAndGitHub.md#before-the-next-source-update): the closure commit `d3d097f` was transferred from a verified bundle and pushed by the operator on 2026-12-10 as a fast-forward (`2ff16c5..d3d097f main -> main`) to the existing Private repo; no force, no credentials left the operator's machine. Future transfers may continue on request without a fresh unpause. No HP action, MT5 run or compile repeat. The [Stage 1 checklist](../Testing/DevelopmentChecklist.md) remains separate; the diagnostic stays on hold and ongoing Exness recording is blocked. |

## Decisions and scope

| Record | Status | Decision |
|---|---|---|
| D-001 | Required | Native MQL5 EA is the only trading component. Python/FastAPI, React/Vite and SQLite form the local dashboard stack, with private GitHub and independently configurable dashboard/Telegram/MT5 push. |
| D-002 | Selection and management rules retained; list expanded by D-021 | Original baseline: EURUSD, GBPUSD, USDJPY, USDCHF, USDCAD, AUDUSD, NZDUSD, XAUUSD. Monitor the configured instruments, select one for new EA entries, and preserve management of existing and supported manual positions. Retail hedging with opposite-position permission required. |
| D-003 | Required | Preserve 10% per-position calculated risk, 40% aggregate risk, 70% margin, 40% daily peak-equity drawdown, +1,500% target from daily starting equity, Exness server-midnight reset, approx. five default positions, no separate lifetime shutdown. Maintain one year of detailed ticks and archive older data. |
| D-004 | Stage 1 only | Start with one Standard demo, read-only, no order path. It is an integration sample, not a live account selection. Leave the demo's MT5 Algo Trading switch off for setup. |
| D-005 | Required / design pending | Broker-side protective SL, no widening and manual authorisation after restart. Dashboard Off affects entries, not protection. Never treat a disconnected command as applied. Exact emergency policy still needs approval before order-capable operation. |
| D-006 | Provisional | First prove deterministic/statistical baselines and a loopback dashboard with bounded local mailbox. Delay ML and remote access until permission, utility, data and security requirements are evidenced. Maintain rollback and do not let model or intensity override safety. |
| D-007 | Deployment gate | Use only documented, permitted broker workflows. Applicable terms must be clarified before automated Exness collection or broker-capable tests. No stale-price/latency arbitrage or exploitation; hold ambiguous features offline. |
| D-008 | User-directed sequencing | Move a fixture-only web UI slice ahead of Windows MT5 setup. Broker rules, risk limits, auth and trading acceptance gates do not change. No real controls or private data in the hosted preview. |
| D-009 | Early web design | Serve the fixtures UI and versioned, read-only status from a single origin. Treat API availability and MT5 connectivity separately. Defer authentication, SQLite, any inbox/outbox protocol and actual trading features. |
| D-010 | Approved early web work | Build password + TOTP in an isolated, test-only lab. Keep v0.2 and its browser preferences intact. Expire lab identities; no production accounts, database, broker link or order path. |
| D-011 | Test-only compatibility | When the hosted preview does not return a setup cookie, offer a separate, opt-in tab-memory transport. Both factors and role checks remain mandatory; no change to the cookie flow, local-only lab or regular dashboard. |
| D-012 | Hosted preview default | Make tab-only sign-in the sole hosted UI path; select the profile in the served HTML and do not use the browser hostname to decide. Keep loopback cookie auth and all factor, expiry and origin checks. |
| D-013 | Approved, implemented | Deliver one immutable, reconciled account/position fixture over a same-origin read-only GET. Make delivery freshness distinct from status reachability and the fictional snapshot date. Failure without a verified sample shows no numbers or position count. Keep scenario tests browser-local and preserve the Access Lab, all broker/EA gates and locked live entries. |
| D-014 | Approved, verified locally | Save only bundled synthetic samples in a separate versioned SQLite store. Verify original values after a process restart and after restore. Keep lab copies out of Git and the hosted previews; no storage endpoint, credentials or broker connection. |
| D-015 | Approved, implemented | Show saved examples in a separate read-only Sample History service. Serve only a dedicated SQLite copy matched to the bundled synthetic examples; no fixture fallback, database downloads, writers, or production identities. |
| D-016 | User reaffirmed | Keep a private GitHub copy of clean source and release history. Test at lowest cost: current Arena preview for browser feedback, existing PC for durable SQLite testing, free disposable remote demo only if needed. Do not buy hosting or expose private data. |
| D-017 | Approved, sandbox verified | Offer one opt-in localhost workspace with separate **Sample History** and **Trade history**. Reuse the two already saved examples, no seed or write route. Preserve the standalone builds and keep MT5 disconnected. |
| D-018 | Approved offline only, tested | Build synthetic tests for exact profile-scoped symbol mappings and lot sizes at the 10%/40%/70% limits while fresh quotes and broker terms remain pending. Do not reuse actual demo properties as executable defaults or add a native order path. |
| D-019 | Offline development only, sandbox verified | Run seeded synthetic replay on the laptop/PC before any data feed is available. Keep the one-position baseline, stop and risk model in a separate offline package; use a dedicated loopback-only archive. The hosted preview has no archive access. Preserve the EA's exclusive trading ownership, user risk settings and all broker gates. Verify development before the private source update. |
| D-020 | Offline-only exception approved; HP compile passed (operator-reported) | With Stage 1 still open, implement one synthetic MQL5 symbol-mapping component and an offline compile check. The approval covers only fixture logic and local compilation, not chart attachment, account diagnostics, quote collection, orders, deployment, or a source push. Preserve D-002, D-007 and D-018. |
| D-021 | User-directed target expansion; HP compile and first offline fixture checks passed; account feasibility pending | Add BTCUSD and ETHUSD to make ten in the target EA. Support weekend crypto entry eligibility only for the user-selected instrument and when its verified account trade session and all unchanged risk and permission gates pass. No auto-switch, broker access, chart test, collection or source push is approved by this change. Keep v0.1 and replay v0.8 unchanged. See the [crypto plan](../Testing/CryptoWeekendFeasibility.md). |
| D-022 | User reaffirmed controls and independent paper mode; first synthetic checks passed | Manual Off pauses new entries, not protection. On arms Auto only after EA validation. The existing daily profit and drawdown limits automatically lock entries; neither On nor the paper ledger clears the locks. Continue permitted analysis and separate simulated P/L when not live. A verified broker reset and fresh authorisation after recovery are still required. No broker, chart, order, dashboard-command or deployment approval. See the [control report](../Testing/OfflineEntryControlChecks.md). |
| D-023 | Host checks and HP compile passed (operator-reported); no native execution | Bundle fail-closed pending-entry reconciliation, selected-symbol/session evidence, daily lock handling and exact-minimum cost checks in one synthetic native compile handoff. Keep intent state local and orders impossible. Do not treat fictional proofs as broker permissions, persisted native recovery or an applied dashboard command. See the [v0.3 report](../Testing/OfflineNoSendSafetyChecks.md). |
| D-024 | Offline two-intent restart and accounting checks passed | Preserve both mock reservations, known day latches and ID high-water mark through a closed-file restart. Do not equate Off or a receipt with cancellation. Retain ambiguous exposure, transfer an accounted protected fill once, and require definitive outcomes for both intents, a current book, a verified day and a fresh explicit arm. A read-only walkthrough is separate from dashboard control. No broker or runtime scope change. See the [recovery report](../Testing/OfflineRecoveryChecks.md). |
| D-025 | Offline shadow replay and report passed | Run one selected-symbol paper baseline over generated bid/ask quotes and align it with a separate D-022 control trace. Model entry delay, expire estimates on gaps, account for costs once, and keep paper risk and account locks independent. This extends offline evidence only; it does not change the v0.8 release, native handoffs or Stage 1 gates. See the [paper replay checks](../Testing/OfflineShadowReplayChecks.md). |
| D-026 | Paper exit-delay and missing-quote checks passed | Keep the original stop and first observed exit trigger. Only price a simulated exit at the first observed quote at or after eligibility; when none returns, keep the exposure and report no realized exit. Split entry/exit delay effects from spread, slippage and fees. Default paper replay unchanged. No live stop-delay, retry or emergency policy decision. See the [exit stress report](../Testing/OfflineExitDelayChecks.md). |
| D-027 | Offline partial-close and restart checks passed | Record mock deals only from matching cumulative close and position evidence. Preserve each booked leg, its after-cost P/L and the residual exposure through a closed-file restart; a receipt or replay changes neither. Keep below-minimum verified residuals on the book without rounding, and require fresh evidence without granting authorisation. See the [partial-close report](../Testing/OfflinePartialCloseChecks.md). |
| D-028 | Integrated Offline Workbench passed; no deployment | Carry out coding and testing in batches; hand off only the owner action required next. Ship no new release: publish one read-only workspace file for replay, multi-position fixture recovery and readiness. Keep paper and fictional account equity independent. Do not enable transport, broker tests or order sending. See the [workbench check](../Testing/OfflineWorkbenchChecks.md). |
| D-029 | Private visibility owner-confirmed; source checkpoint verified; transfer paused | Keep one clean offline source checkpoint and its existing Git history. This is not a release, trading enablement or a remote update. Do not include local data, support notes, demo settings, generated handoffs, databases or credentials. When the owner asks to resume, a transfer must target the existing Private repo and stop if its history cannot be fast-forwarded without force. See the [backup guidance](../Installation/HostingAndGitHub.md#before-the-next-source-update). |
| D-030 | Offline mock execution checks passed; Stage 4 open | Keep receipts, quote eligibility, confirmed fills and terminal withdrawal separate. Count only joined, protected mock deals; release only the verified unfilled remainder. No adapter, new release, backup transfer, order sending, or stage sign-off. See the [Execution Workbench check](../Testing/OfflineExecutionChecks.md). |
| D-031 | Offline late-fill recovery passed; no stage sign-off | Distinguish the observed execution, report arrival and fresh history after a restart. Match delayed reports to the original observed price and protective stop. Require a matching terminal notice and current history before withdrawing the remainder, and reinstate a disputed reserve without losing known fills. The journal is single-intent, local and synthetic. No trading or source transfer. See the [late-fill checks](../Testing/OfflineEntryHistoryChecks.md). |
| D-032 | Offline paired-order accounting passed; Stage 4 open | Preserve both scoped reserves and any booked positions and fees on one account view. Reopen a bounded scratch journal as a pair, discard proof freshness and require the two histories, the whole-account read and an independent equity mark separately. A projection that fits is not entry authorisation. No operator, native, broker, release or backup action. See the [paired-order checks](../Testing/OfflinePairedOrdersChecks.md). |
| D-033 | Offline entry-to-close continuity passed; Stage 4 open | Derive the position and cost basis from a joined protected mock entry. Apply only verified cumulative close deals, keep the unrelated entry reserve, and verify the residual rather than counting pre-close position size. Retain separate equity and entry vetoes, with no trading command, native runtime, release or source transfer. See the [continuity checks](../Testing/OfflinePositionContinuityChecks.md). |
| D-034 | Offline stop recovery passed; Stage 4 open | Bind a stop replay to the verified residual prefix. Preserve confirmed improvements and unresolved proposals across restart, not proof freshness. A receipt, wider report or gap cannot grant protection or imply a fill. Compute after-cost break-even without booking P/L or releasing margin. No trailing strategy, native command, deployment or transfer. See the [stop recovery checks](../Testing/OfflineStopRecoveryChecks.md). |
| D-035 | Offline stop/close race passed; Stage 4 open | Interleave a stop proposal with a follow-on close on one verified residual, with both parent prefixes read-only and separately re-verified. Only joined terminal deals reduce open volume; receipts, old-size reads and crossed quotes prove nothing. An old-size proposal never rebinds and holds the fallback while unresolved. No order path, native command, deployment or transfer. See the [race checks](../Testing/OfflineStopCloseRaceChecks.md). |
| D-036 | Offline adaptive trailing passed; Stage 4 open | Derive adaptive trailing suggestions over time on one verified residual and keep them separate from proof. A suggestion only becomes a proposal, which still needs the D-034 verification to move the confirmed stop. A confirmed high-water stop is never widened, and locked modeled profit is never credited against other risk. No order path, native command, deployment or transfer. See the [trailing checks](../Testing/OfflineTrailingStopChecks.md). |
| D-038 | Offline safety-gate week passed; Stages 1, 4 and 6 open | Put the gate families that Stage 1, 5 and 6 depend on into one running offline reducer: session mode (table versus feed, stricter always wins), clock soundness, arming permission, config bundle, audit trail, daily drawdown/target latches, backup/restore digests and fixed caps. Answer only whether a hypothetical intent may be evaluated, judge an exit on a shorter list than an entry, and keep a send intent refused before any other gate is read. Supplied fictional facts only; no broker, session, clock or account capability is verified. See the [safety-gate checks](../Testing/OfflineSafetyGatesChecks.md). |
| D-039 | Offline account protection week passed; Stages 1, 4 and 6 open | Keep the D-038 reducer and ask what happens when conditions are not clean: capital movements re-base day-start equity, target, peak and equity together and are never booked as profit or loss; a day start must be proved by a snapshot, not derived; a restart across midnight leaves the day unproved with no early drawdown reset; an install never trades on its own and only a proved arming clears the suppression; an unapproved account mode or opposite-position permission disarms; every dependency starts unknown and unknown counts as impaired. Protection stops new risk but never traps existing exposure. Supplied fictional facts only; no account, deposit, mode or dependency is verified. See the [protection checks](../Testing/OfflineAccountProtectionChecks.md). |
| D-037 | Offline two-position trailing passed; Stage 4 open | Widen the adaptive trail from one verified residual to two under one shared account/equity proof. Keep request IDs account-wide and never reused or shared, require one whole-account read to name both confirmed stops, and keep each leg's proof, freshness and fallbacks separate. A locked gain on one leg is reported as a lock and never credited against the other leg's risk, margin or cash. No order path, native command, deployment or transfer. See the [two-position checks](../Testing/OfflineMultiTrailChecks.md). |
| D-040 | Offline command channel week passed; Stages 1, 4, 6 and 7 open | Model the signed control path into the EA as its own offline reducer: one fixed validation order over schema and version, account and environment scope, arming context, HMAC signature, not-yet-valid and expiry windows, replayed and out-of-order sequence numbers, reused nonces and hard limits, with every refusal naming exactly one reason. Re-enabling trading needs fresh authorisation, a current heartbeat and an open mailbox at once; stopping never does. A refused command advances nothing, a switch is pending until reconciled and reconciliation arms nothing, a restart creates a new arming context, alert sinks are never a precondition, and requested state is kept separate from acknowledged state. Supplied fictional facts signed with a fixture key; no mailbox, dashboard, notification path or key exchange is verified. See the [command-channel checks](../Testing/OfflineCommandChannelChecks.md). |
| D-042 | Offline symbol specification week passed; Stages 1, 4 and 6 open | Model the evidence behind every eligibility answer as its own offline reducer: ten canonical exact names compared exactly; seven specification fields per instrument kept apart as observed, advertised, absent, unavailable or never read and none defaulted; a server offset measured from a paired timestamp, where an advertised figure may dispute but never win and a dispute withdraws the derived weekday; Calendar agreement that a disagreement clears; quote and trade sessions per symbol, weekday and kind with no global weekday switch; maintenance as its own market state and an observed closure kept apart from missing proof; a broker-server midnight as the only daily-state advance, with swap rollovers and reopenings refused under their own names; and the retail hedging mode plus opposite-position permission the scope gate demands. A refusal is recorded exactly as read and then blocks, while malformed, stale and future-dated readings record nothing. Supplied fictional facts only; no real specification, offset, Calendar, session, midnight, entity or permission is verified. See the [symbol specification checks](../Testing/OfflineSymbolSpecificationChecks.md). |
| D-041 | Offline micro-account sizing week passed; Stages 1, 4 and 6 open | Model the sizing arithmetic inside the EA as its own offline reducer: one synthetic $10.00 account, four percentage caps read as cross-products rather than rounded budgets, three volume grids that floor a wanted size and then judge the floor, supplied candidate costs that are never derived from a price or a stop, non-USD deposits refused and counted rather than converted, withdrawals and equity marks that move every cap, carried account-level risk that counts against the aggregate and margin caps but is never closable, a correlation sub-limit inside the aggregate, and an open position that is reported when a mark puts it over cap rather than closed, re-sized or margin-called. A refused candidate changes nothing and `fits + refused == candidates` always reconciles. Supplied fictional facts only; no account, balance, broker margin rule, lot specification or currency conversion is verified. See the [micro-account sizing checks](../Testing/OfflineMicroAccountSizingChecks.md). |
| D-043 | Offline floating target day passed; Stages 1, 4, 6 and 7 open | Model the running figures the sizing and specification slices assume as its own offline reducer: a proved day start that is never restated; a daily target accepted only as an equivalence (`target * 100 == day_start * 160`) rather than a supplied figure; a candidate cost judged at a supplied stress multiplier as a cross-product against marked equity, inclusive at its own cent and re-read after every paid cost; floating profit derived from the supplied entry, side, volume and mark, floored to whole cents and refused rather than rounded; a mark outside its 3 s window or dated in the future recording nothing; a latch that is inclusive, fires once, turns new entries off while management stays on, never unlatches on a dip and is cleared only by a day roll that charges each open position its supplied swap and advances the day by exactly one; and six blocking reasons answered in one fixed order. Supplied fictional facts only; no real floating profit, cost, swap, mark feed, clock or daily target is verified. See the [floating target checks](../Testing/OfflineFloatingTargetChecks.md). |
| D-044 | Offline residual scope week passed; Stages 1, 4, 6 and 7 open | Model the twelve degraded conditions the gates, the sizing arithmetic and the specification evidence all assume as its own offline reducer: a clock skew derived from a supplied pair and inclusive at its own two-second edge, where an unsound skew disarms; a master switch in which `off` outranks a later `paper` and there is no live mode; a scoped authorisation that is granted, withdrawn and never inferred; an authorised restart that advances the arming context by exactly one, leaves the switch unproved and spends the reconciliation and reachability proofs; a reconciliation that must agree with the book rather than overwrite it and is the only path back to armed; an outstanding pending that blocks a second intent on its own symbol; a lost pending outcome and a lost acknowledgement that each stay unsettled rather than assumed filled; a duplicate acknowledgement that never overwrites the first; an unreachable broker that turns entries off while management stays on; a position with no proved stop that vetoes every new entry; a stop that may only tighten; a residual below its inclusive minimum or off its step that is refused rather than rounded or snapped; a confirmed high-water that never regresses and a trailing allowance that freezes the rule instead of suggesting further; one hedge leg unwound against its own ticket and volume with a non-zero credit refused as netting; a size grid observed once and never replaced by a disputed re-read; and an entry question answered with only the first of eleven reasons in one fixed order. 105 supplied facts, 75 outcomes, 44 refusals, 43 adopted facts, 81 counters, 123 tests, 101/101 mutations caught, 4 025 browser proofs, deterministic 428 431-byte export. Synthetic evidence only: no real clock, acknowledgement, minimum lot, stop or hedging restriction is verified and no stage is signed off. |

## Native offline symbol mapping · v0.1

[`EA/Include/USTS/Instruments/OfflineSymbolMap.mqh`](../../EA/Include/USTS/Instruments/OfflineSymbolMap.mqh) requires eight explicit exact-name bindings in the same synthetic fixture and currency scope. It fails closed on absent or duplicate names and mismatched fixture metadata. The [test report and compile card](../Testing/OfflineSymbolMappingChecks.md) link the module to D-002, D-018 and D-020. Arena passed the source guard and **46 fixture logic checks via the portable C++ harness**, plus all **23 existing Python sizing tests**. The operator reported that the standalone `.mq5` compiled in **MetaEditor 5.00 build 6380** on the HP with **0 errors, 0 warnings**. Native runtime remains untested. No runtime adapter, runnable EA, order/sizing logic change, dashboard change, or deployment was added. All eight real demo inventory rows remain partial.

## Native offline symbol mapping · v0.2

[`OfflineSymbolMapV2.mqh`](../../EA/Include/USTS/Instruments/OfflineSymbolMapV2.mqh) requires ten exact synthetic bindings, including BTCUSD and ETHUSD, and refuses an incomplete or ambiguous profile without falling back to eight. The [v0.2 report](../Testing/OfflineSymbolMappingV2Checks.md) records **59 passed portable fixture checks**, plus separate **46 v0.1 checks and 23 Python sizing tests**. The operator reported **0 errors, 0 warnings, 1490 ms elapsed, CPU `AVX2 + FMA3`** for the v0.2 HP compile. Its MetaEditor version was not independently restated, and native runtime was not tested. The v0.1 source and handoff, replay v0.8 and Sample History remain unchanged. No broker adapter, native trade eligibility, sizing logic, executable EA or orders were added.

## Offline weekend eligibility · first fixture

The [weekend report](../Testing/OfflineWeekendEligibilityChecks.md) records **7 passing Python tests**, including a fictional Friday–Monday timeline where **5 of 20 inputs fit the fixture gates and 15 were vetoed as expected**. It checks the user-selected symbol, open versus restricted sessions, freshness, recovery/latch flags, and exact minimum-size cost boundaries at $10 equity. Session times, state flags, spread thresholds, sizes and costs are invented. This is neither a simulation of fills nor a native or broker-facing implementation. The separate D-022 fixture adds a checkpoint recovery example; partial closes, native persistence and portfolio stress remain separate.

## Offline entry control, daily stops and paper ledger

The [control report](../Testing/OfflineEntryControlChecks.md) records **11 passing Python tests**. Both daily latches and the equity peak survived a temporary closed-file restore across an unverified midnight. A verified fictional midnight reset the daily base without arming entries; reconciliation and fresh manual arming remained necessary. A separate virtual ledger booked two supplied cost-adjusted estimates without touching the account fixture. This is not a production checkpoint, live control, broker demo, or order/fill simulator. No cap or permission changed.

## Native no-send safety · v0.3

The [v0.3 report and HP run card](../Testing/OfflineNoSendSafetyChecks.md) record **66 passing portable C++ checks**, four detected in-memory regressions, and a byte-reproducible standalone source. Off remains locally protective without pretending a mock pending entry has been cancelled. A terminal proof with accounted, protected exposure is required before releasing the reservation. Verified fictional session windows and stress costs veto unsafe mock candidates, and a verified new day clears neither outstanding entries nor authorisation requirements. The operator reported **0 errors, 0 warnings, 1937 ms elapsed, CPU `AVX2 + FMA3`** for the v0.3 HP compile; the MetaEditor build was not restated. No order, native execution, live dashboard, broker data, source push or stage sign-off.

## Offline two-intent restart · Recovery Notebook

The [offline recovery report](../Testing/OfflineRecoveryChecks.md) records **25 passing Python tests**, six caught regressions and a browser-checked, static walkthrough. A new process retained BTCUSD intent 41 and ETHUSD intent 42 with **$1.43 reserved loss / $5.90 reserved projected margin**. Resolving BTCUSD transferred its protected fill to the accounted ledger once. ETHUSD still blocked Auto. With both resolved, Auto still needed a fresh matching book, a verified day free of a daily lock, and explicit arming. The scratch checkpoint and supplied evidence do not prove native persistence, an actual reconciliation or broker-side protection. No HP action, connection, dashboard command, release or source push.

## Offline paper replay · D-025

The [paper replay report](../Testing/OfflineShadowReplayChecks.md) records **26 passing new tests** plus a browser-checked standalone view. The unchanged v0.8 reference rule computed separate paper outcomes: on the fixed EURUSD mixed tape, **+$116.58** with no entry delay and **+$44.64** with a two-second model and the same quotes. Seven of ten closed trades in the delayed case originated while fictional account entries were blocked. A gap-at-fill test expired the estimate with no fabricated fill or mark; the price-shock case lost **$207.57**. Results are not actual demo/live performance. The account trace, locks and fresh-arm requirements do not depend on the paper ledger. No HP step or broker access.

## Offline delayed exit stress · D-026

The [report](../Testing/OfflineExitDelayChecks.md) records six controlled cases. On the same worsening tape, the immediate loss was **$40.80** versus **$67.80** with a two-second model. In the gap case a stop was observed at t=16 and eligible at t=18; no quote returned until t=22, when the price produced a modeled **$103.80 loss**. With no quote through the end, the virtual exposure stayed open with its original **$39.60 loss estimate and $55.20 projected margin**, not a realized fill or flat balance. **20 new tests** passed, including 32 seeded reference symbol/scenario combinations; six deliberately injected regressions were caught. All **26 D-025 tests**, **66 earlier offline Python tests** and **165 backend tests** passed. The D-025 HTML still rebuilds byte-for-byte. This is a paper pricing assumption, not evidence of broker execution or authorization to configure real exits. No HP task.

## Offline partial-close restart · D-027

The [report](../Testing/OfflinePartialCloseChecks.md) records a **0.04-lot mock close** of a **0.06-lot paper position**. A receipt moved no lots or cash. A separate Python process restored **+$0.32** from the first **0.02-lot deal** and retained **0.04 lots open**, with **$26.45 modeled loss / $36.85 projected margin**. Evidence of the second deal brought total after-cost realized P/L to **−$1.78**, with **0.02 lots** still open and **$13.23 / $18.43** retained. Replayed or inconsistent history did not book a deal or release exposure. A verified below-minimum remainder stayed on the book with a grid-review veto. **27 new tests** passed, including **184 buy/sell quantity and fee splits**; **seven deliberately injected regressions** were caught. This is one isolated fixture, not broker reconciliation, native persistence, a retry or emergency policy, or an entry gate. No HP task, deployment or release.

## Integrated Offline Workbench · D-028

The [workbench check](../Testing/OfflineWorkbenchChecks.md) records a browser-tested standalone file, **128 seeded replay combinations**, and a **ten-event** portfolio walkthrough that joins separately verified mock book and close evidence. At $100 fictional equity the hypothetical entry is initially above both aggregate caps ($43 loss / $77 margin). After one proven close leg it is exactly at **$40 / $70**, but recovery still vetoes it. Later confirmed evidence changes only the affected position or intent; the drawdown latch survives a rebound and a repeated close snapshot. **154 offline Python tests and 165 backend tests** passed. No prior release or report changed. Neither this walkthrough nor the no-send prototypes establish native runtime, broker protection, real costs or production dashboard security. The workbench’s original handoff asked for a private-repo check. The owner has now confirmed it; see D-029 for the separate source checkpoint.

## Mock order lifecycle · D-030

The [Execution Workbench check](../Testing/OfflineExecutionChecks.md) records a separate standalone build with six mock-order scenarios and 34 event snapshots. With a 0.04-lot fictional sell limit, a cancellation receipt released nothing. The later verified 0.01-lot deal booked once, and only complete cancellation evidence released 0.03 lots. The confirmed position stayed on the book with $0.46 modeled loss, $0.92 margin and a $0.03 booked fee. Expiry on a gap and missing proof of the original protective stop did not clear unresolved exposure. **30 new tests** cover quote sides, bounds, stop proof, identity, and 572 quantity splits; ten deliberately injected regressions were caught. **184 offline Python tests, 165 Backend tests and 66 earlier portable no-send checks** passed, along with the standalone Chromium check. The prior Workbench, D-029 source bundle and v0.8 release stay unchanged. This is single-intent, ordered fixture evidence only. Delayed confirmation, restart of this order and native management remain open. No GitHub, Windows, MT5 or broker action is needed.

## Late-fill recovery · D-031

The [late-fill checks](../Testing/OfflineEntryHistoryChecks.md) record a separate, standalone notebook and a verified scratch journal for one fictional order. A t=2 execution arrived at t=7 after an isolated reopen at t=6. It booked **0.01 lots** and one **$0.03 fee** only when the original stop joined at t=8. A newer flat report could not erase it. Only the corrected notice and a current history read later withdrew **0.03 lots**, keeping **$0.46** modeled loss and **$0.92** margin for the position. A second restart preserved the booked state but not proof freshness. A missing quote or a contradictory later report kept or restored the reserve. **26 new tests**, **288** arrival-order permutations, a separate-process restart, and eleven deliberate regression checks passed. The ten offline Python suites total **210 tests**, Backend **165**, and the existing portable no-send harness **66**. A browser-checked HTML export was added without changing prior releases or checkpoints. No native, broker, operator, or source transfer action.

## Paired-order account review · D-032

The [paired-order checks](../Testing/OfflinePairedOrdersChecks.md) preserve the sell’s **0.01-lot confirmed fill and 0.03-lot withdrawal** while the other order still reserves **0.04 lots**, including in a separate Python process. After the buy confirms **0.02 lots** and withdraws the remaining **0.02**, the candidate projects **$40.00 modeled loss and $70.00 margin** at $100 equity. It remains blocked until both histories and the complete account read match and an independent mark is current. The candidate is never booked; the two confirmed mock deals count **$0.09** in fees exactly once. A later sell dispute restores only its remainder. A same-day drawdown lock survives reopen and rebound. **33 new tests**, **80 interleavings** and twelve deliberate regression checks passed; eleven offline suites total **243 tests**, with **165 Backend tests** and **66 portable no-send checks**. The browser-checked export is standalone and prior exports are unchanged.

## Position continuity · D-033

The [continuity checks](../Testing/OfflinePositionContinuityChecks.md) derive a close from the reconciled sell’s **0.04-lot** protected fill. After the first **0.01-lot** exit, a separate Python process restores **0.03 lots open**, **0.01 lots still working to close** and the other order’s **0.04-lot entry reserve**. The second exit leaves **0.02 lots open**, without a second debit of the entry fee. Final net realized on the closed slice is **−$0.08**, with **$79.80 cash** and a separate **$105 equity mark**. A complete residual join is still needed after arithmetic fits. Missing residual stop proof blocks the candidate without erasing confirmed closes; a late entry conflict recalls only the disputed entry reserve. **28 new tests**, 20 interleavings and ten deliberate regression checks passed. The twelve offline suites total **271 tests**, with **165 Backend tests** and **66 portable no-send checks**. Earlier outputs remain unchanged. No action, native runtime or source transfer is queued.

## Stop recovery · D-034

The [stop recovery checks](../Testing/OfflineStopRecoveryChecks.md) use the sell’s **0.02-lot residual** from D-033. A receipt did not change the original stop. The confirmed entry-price stop at **108074** still models **$0.20 loss** on the residual. Reopening keeps that price historically and the next proposal pending, not current. Fresh matching proof joins **108064**, the after-cost zero for this fixture only. A wider report at **108124** leaves the historical improvement intact and raises the fallback to **$1.20**. A quote crossing cannot infer an exit. The other ticket, cash, booked fees, realized P/L and margin are unchanged. The separate browser export is read-only. **27 new tests**, **888 cost boundary combinations**, a child-process reopen and eleven deliberate regression checks passed; **298 offline Python, 165 Backend and 66 portable no-send checks** passed. No stage, broker, Windows, release or backup action.

## Stop/close race · D-035

The [race checks](../Testing/OfflineStopCloseRaceChecks.md) interleave a stop proposal with a follow-on close on the sell’s verified **0.02-lot residual**. Proposal #972 and its receipt change nothing; a restart keeps both records but no freshness. Fresh terminal proof books deal #963 (**0.01 lots @ 108070**) and withdraws the remainder, moving the residual to **0.01 lots**, realized P/L to **−$0.10** and cash to **$79.81**. The old-size proposal cannot rebind, old-size reads are refused, and while it stays unresolved a fresh 108074 re-proof still holds the **$0.46 fallback**; the close-first branch reaches **$0.10** at 108074 and **$0.00 modeled** at freshly verified 108064, with the below-minimum residual hold kept. A quote crossing the historical stop infers no fill; a rebound restores nothing. All 24 arrival permutations were tested; a child process reopens all three journal heads with both parent files byte-identical. **21 new tests** and eight deliberate regression checks passed; the fourteen offline suites total **319 tests**, with **165 Backend tests** and **66 portable no-send checks**. The deterministic browser-checked export leaves all eight earlier standalone reviews unchanged. No stage, broker, Windows, release or backup action.

## Adaptive trailing · D-036

The [trailing checks](../Testing/OfflineTrailingStopChecks.md) derive adaptive trailing suggestions on the sell's verified **0.02-lot residual** from D-034. The distance is a fixed validated policy — `clamp(4 + span // 2, 4, 12)` over the last four executable prices, with a 2-point churn gate — and it only ever outputs a price. An ask at **108060** suggests **108064** (gain 10) as proposal #972; the receipt proves delivery only, later prices adapt the distance to 7 but never stack a second proposal, and only a verified read moves the confirmed stop. The trail then follows to **108058**, where the residual models **+$0.12** while its risk contribution stays **$0.00**: locked profit is never a credit elsewhere. A retracement suggesting 108069 is refused and the confirmed **108064** high-water never regresses across three refusals; a quote through the trailed stop infers no fill and falls back to **$0.92** (aggregate $30.46) until re-proof, which restores the same stop. A 1-point gain is suppressed without consuming a request ID, and 2 points clears the gate at **108072** (residual $0.16, aggregate $29.70). Trailing state is recomputed from recorded quotes, so a supplied proposal is refused; after 32 accepted proposals the budget exhausts and the rule stops suggesting rather than sending. **32 new tests**, a 7,442-combination `decide()` sweep and **17/17** caught mutations passed, with two further guards mutated and confirmed inert; the fifteen offline suites total **351 tests**, with **165 Backend tests**, **66 portable no-send checks** and **46 + 59 symbol-mapping checks**. The deterministic browser-checked export (211,847 bytes) leaves all nine earlier standalone reviews byte-identical. No stage, broker, Windows, release or backup action.

## Trailing two positions · D-037

The [two-position checks](../Testing/OfflineMultiTrailChecks.md) widen the D-036 rule to two proved residuals on one tape: the sell residual **#823** (entry 108074, stop 108074) and the separately attested buy **#824** (entry deal #942 at **108056**, stop **108030**), each derived from the read-only D-033 prefix and cross-checked against the attested book before modeling anything. One quote suggests on both legs on opposite executable sides — ask 108060 gives **108064** (#972) and bid 108056 gives **108052** (#973) — from a single account-wide request-ID namespace and a single shared 32-suggestion allowance. The anchor is **sealed** before the rule may derive anything, so no ID can be burned before the journal exists and a supplied proposal is refused afterwards. Proof never crosses legs: a read carrying the other leg's target, a receipt carrying the other leg's ID, or the right price under the wrong applied ID all join nothing and drop only that leg to its fallback. The consolidated whole-account read must name **both** confirmed stops and waits while either leg holds an unresolved proposal; the equity mark counts only after the account joins. Locked profit is never a credit: at **108048** the sell models **+$0.32** yet contributes **$0.00**, and with the buy at **$0.60** the aggregate is **$29.42** — the view states the netted **$29.10** only as a refused alternative, with `netted_lock_credits_cents` always 0. A crossing on either leg is an account event: no fill, release or P/L, the other leg keeps its proof and lock, and nothing is derived until both legs are proved again. Restart keeps both stops and both pending ledgers but no freshness (**$30.46** fallbacks), and a post-restart suggestion burns request **#974** rather than trusting stale proof. **36 new tests** and **16/16** caught mutations passed, with six further guards mutated and confirmed inert; the sixteen offline suites total **387 tests**, with **165 Backend tests**, **66 portable no-send checks** and **46 + 59 symbol-mapping checks**. The deterministic browser-checked export (299,921 bytes) leaves all ten earlier standalone reviews byte-identical. No stage, broker, Windows, release or backup action.

## Offline residual scope week · D-044

The [residual scope checks](../Testing/OfflineResidualScopeChecks.md) model the twelve degraded conditions the safety gates, the sizing arithmetic, the floating figures and the specification evidence all assume, as one running offline reducer over supplied fiction: **105 supplied facts in six sections** over one fictional trading week, ending **armed in paper mode on arming context 2** with a measured skew of **−2 s**, **+$10.00 realised**, **$0.20 of costs paid**, nothing outstanding, and two protected tickets — **901 FXGOLD buy 0.01 lots** stopped at **$1 990.00** with its trail frozen at a **$2 020.00** high-water, and **910 BTCUSD sell 0.002 lots** stopped at **$3 005.00** frozen at **$3 040.00**. `ResidualBook` derives the skew as `server − local` and never copies it, holds the tolerance **inclusive at its own two-second edge** (3 s unsound and disarming, 2 s and −2 s both sound), keeps **`off` outranking a later `paper`** with no live mode at all, treats an authorisation as **scoped, withdrawable and never inferred**, makes an authorised restart **advance the arming context by exactly one, leave the switch `unproved`, and spend the reconciliation and reachability proofs** while an unauthorised one creates nothing, accepts **reconciliation as the only path back to armed** and only when it agrees with the book rather than overwriting it, blocks a second intent on any symbol with an **outstanding pending**, leaves a **lost pending outcome** and a **lost acknowledgement** unsettled rather than assumed filled, never lets a **duplicate acknowledgement** overwrite the first, turns **entries off while management stays on** when the broker is unreachable, counts a position with no proved stop as **unprotected** so it vetoes every new entry until a stop is proved, lets a stop **only tighten** (the identical figure restated is not a widening), **refuses a residual below its inclusive minimum or off its step rather than rounding or snapping it**, keeps a confirmed **high-water from ever regressing**, **freezes the trailing rule once the allowance of two is spent** instead of suggesting further, refuses a **non-zero hedge credit as netting** and unwinds one leg against its own ticket and volume, **observes a size grid once** and refuses a disputed re-read rather than adopting it, and answers an entry question with **only the first of eleven reasons in one fixed order**. The suite is **123 tests**; the mutation battery caught **101/101** injected regressions with **15** further guards verified inert; Chromium compared every rendered panel of all 105 frames cell by cell against the reducer's own replay for **4 025 browser proofs**; the export is deterministic at **428 431 bytes**, SHA-256 `ae5baf5f8fe1b7eaee9f4cf5eae1ae3705f198f0dfe0a4000921aaf9f7d08886`, and all seventeen prior deliverables still rebuild byte-for-byte (**18 of 18**). Every clock second, switch reading, authorisation, restart, reconciliation, pending, acknowledgement, ticket, stop, residual, high-water, credit and size grid is supplied fiction: no real clock, server offset, master switch, restart, reconciliation, broker acknowledgement, connection state, minimum lot, volume step, stop placement, trailing rule or hedging restriction is verified, no instrument is priced, nothing is sent, and **no stage is signed off**. Stages 1, 4, 6 and 7 remain open, and this slice adds no on-account evidence.

The [closure and handoff record](../Testing/OfflineClosureAndHandoff.md) and the pinned manifest `LocalData/DELIVERABLE-DIGESTS.sha256` consolidate this verified state — all eighteen deliverables with their digests, byte counts, suites, batteries and Chromium proofs, plus the in-repository generators that reproduce the committed browser checkers byte-for-byte — and restate, stage by stage, the operator-run evidence the open stages still require and the machine each needs. The offline-modelable queue is empty; no further slice is planned, and no operator action is a deliverable of this closure. At the owner's request after the closure, the operator-run half reopened as a task list rather than as agent work: [Operator evidence tasks](../Installation/OperatorEvidenceTasks.md) issues seven risk-ordered, read-only Windows tasks (T0 independent reproduction, T1 server offset, T2 the ten specifications, T3 crypto weekend sessions, T4 broker entity and terms, T5 hedging mode, T6 midnight reset, then T7 compile-only) with a capture drop point at `Documentation/Evidence/Stage1/`, and names the exact gates that would unlock tick capture, guarded demo order tests and the forward stages. No order, probe, collector or `.ex5` execution is issued or permitted by that list. The first operator result is in: after the owner-directed private backup push of `d3d097f` (fast-forward `2ff16c5..d3d097f`, recorded in the [hosting notes](../Installation/HostingAndGitHub.md)), T0's digest verification passed on the operator's Windows machine — [18/18 OK](../Evidence/Stage1/20261212-T0.md) against the pinned manifest, transfer integrity only; the optional Python sweep on that hardware is still outstanding. T1/T2 remain the next operator steps. Under the owner's master completion directive of 2026-12-12 the sandbox work reopened for implementation: a full [project audit](../Testing/ProjectAudit-20261212.md) re-verified the state (986 offline tests and 165 Backend tests green the same day, manifest 18/18 on both machines) and named three disclosed fixture-scale divergences from the authoritative risk numbers (1/4/7 vs 10/40/70 caps, 160% vs 1600% daily target, 10% vs 40% daily drawdown floor) to be resolved by an authoritative constants module without editing pinned deliverables. Stage 2 began with S2-01, the [account detector](../Testing/Stage2AccountDetectorChecks.md): a non-sending MQL5 classification header over supplied facts (demo + retail hedging + observed opposite-position permission is the only approved combination; fixed refusal order; real money refused at classification) with a portable mirror check — 78 checks, 0 failures. It is IMPLEMENTED + UNIT TESTED, not COMPILED (T7) and not DEMO VERIFIED (T5); no stage is signed off by it.

## Offline floating target day · D-043

The [floating target checks](../Testing/OfflineFloatingTargetChecks.md) model the running figures the sizing arithmetic and the specification evidence both assume: **62 supplied facts in six sections** over one fictional **$100.00** account day, ending flat on fixture day 4 at **$164.62** with no open position, four target latches and 290 cents of swap charged. A day start is proved rather than derived and **never restated**; the daily target is an **equivalence**, adopted only when `target * 100 == day_start * 160` and compared as a cross-product, so $159.99 and $160.01 are mismatches rather than rounding. A candidate cost is judged at a supplied stress multiplier as `cost * multiplier`, inside **5 % of marked equity**, compared as `judged * 100 > marked * 5` so no budget is rounded first, **inclusive at its own cent** (250 fits, 251 does not, at multiplier two against $100.00) and **re-read after every paid cost** — which is why the judge panel and the account panel legitimately disagree at frame 14. Floating profit is **derived** from the supplied entry, side, volume and mark, with the gap flipped for a sell before it is scaled, floored to whole cents and **refused rather than rounded** when a fraction of a cent would be needed; a mark outside its **3 s** window or dated after its arrival records nothing. The latch is inclusive at **$160.00 exactly**, fires once per day, turns **new entries off while management stays on**, never unlatches on a dip, and is cleared only by a day roll that charges each open position its supplied swap and advances the day by exactly one. Blocking reasons arrive in one fixed order (`no_day_start`, `no_target`, `target_reached`, `stressed_cost`, `symbol_already_open`, `shape`), so a latched day refuses even a malformed entry under `target_reached`, and positions are always listed in the binding order `FXGOLD, BTCUSD, ETHUSD` rather than arrival order. 24 refusals, 32 adopted facts and **37 counters** reconcile. **83 new tests** and **97/97** caught mutations passed, with sixteen further guards mutated and confirmed inert; the twenty-two offline suites total **863 tests**, with **165 Backend tests**, **66 portable no-send checks** and **46 + 59 symbol-mapping checks**. The deterministic browser-checked export (213 280 bytes, 2 035 targeted browser proofs) leaves all sixteen earlier standalone reviews byte-identical. Every opening balance, mark, entry, cost, swap and target is supplied fiction, and the five percent ceiling, the 160 percent target, the three-second mark window and the greatest multiplier of three are fixture design choices restated by the journal anchor — not broker rules or account policy — so this is **not** Stage 1, Stage 4, Stage 6 or Stage 7 sign-off evidence. No stage, broker, Windows, release or backup action.

## Offline symbol specification week · D-042

The [symbol specification checks](../Testing/OfflineSymbolSpecificationChecks.md) model what has to be *observed* before the EA may even ask an eligibility question: **138 observations in six sections** over the ten canonical exact names (the approved binding set, compared with no case folding, trimming or suffix guessing), ending on a proved broker-server Saturday with **`BTCUSD` and `ETHUSD` in scope** while the FX pairs and gold read *observed closed*. The server offset is **measured from a paired local/server timestamp** — an advertised figure that disagrees is a dispute, and a dispute withdraws the derived weekday and minute rather than picking a winner; a Calendar reading is premature before the offset, and a disagreement clears the previous agreement. Seven specification fields per instrument are kept apart as observed, advertised, absent, unavailable or never read — an advertised value is recorded exactly as read and then refused, and nothing is defaulted; quote and trade sessions belong to one symbol, one weekday and one kind, overnight windows wrap, and there is no global weekday switch; a maintenance window is its own market state, and an observed closure never shares a word with missing proof. **Only a verified broker-server midnight advances daily state**, naming the next weekday inside 60 s of the start of that server day, while a swap rollover, a maintenance reopening and an advertised midnight are each refused under their own name. The scope gate demands retail **hedging** mode *and* the opposite-position permission, and blocking reasons name their subject in one fixed order — seven missing fields are seven reasons. Malformed, stale and future-dated readings record nothing and are counted separately; everything else moves the book to exactly the value that was read and then blocks, so 43 refusals and 102 adopted readings reconcile against 43 counters. **112 new tests** and **60/60** caught mutations passed, with fifteen further guards mutated and confirmed inert; the twenty-one offline suites total **780 tests**, with **165 Backend tests**, **66 portable no-send checks** and **46 + 59 symbol-mapping checks**. The deterministic browser-checked export (418,101 bytes, 132 targeted text proofs) leaves all fifteen earlier standalone reviews byte-identical. Every name, value, session, offset, midnight, entity and permission is supplied fiction, so an in-scope verdict means the synthetic evidence is complete and fresh — not that any real account may trade the instrument — and this is **not** Stage 1, Stage 4 or Stage 6 sign-off evidence. No stage, broker, Windows, release or backup action.

## Offline micro-account sizing week · D-041

The [micro-account sizing checks](../Testing/OfflineMicroAccountSizingChecks.md) model the sizing arithmetic *inside* the EA rather than the gates around it: one synthetic **$10.00** account walked over 76 observations, of which **29 candidates were judged (17 accepted, 12 refused)** and **16 refusals** each name their own reasons. The four caps are read as **cross-products**, never as rounded budgets — `amount * 100 > equity * percent` — so at $10.00 they are exactly **$1.00** single-entry risk, **$4.00** aggregate, **$7.00** projected margin and **$3.00** correlated group risk, inclusive at each edge and refused one cent over, and the same boundaries are walked again at $20.00 and $15.00 after a deposit and a mark. A wanted volume **floors to its grid step and the floored volume is what the caps then judge**; below the minimum or above the maximum is refused under its own name, so an unsafe size is never rounded up and an oversized one never clamped. Candidate costs are **supplied, never derived**: no price, bid, ask, stop distance, spread or leverage is read, computed or re-scaled anywhere in the slice. Because three symbols at a 10 % single-entry cap can only reach 30 % of equity, the 40 % aggregate cap is unreachable from positions alone, and the fixture therefore supplies **carried account-level risk** — counted against the aggregate cap, the margin cap and its own correlation group, never closable, never a position, and refused rather than clamped when a release exceeds what is carried. A deposit in `EUR`, `GBP`, `NGN` or `BTC` is `deposit_currency_not_converted` and is counted separately from an invalid amount, with the refusal restating the supplied figure **in its own currency**; a withdrawal that would empty the account is refused. Every capital movement re-derives all four caps, and when a mark shrinks equity below an open position's risk the position is named in `over_cap`, counted once, and **left exactly as it is** — never closed, re-sized or margin-called. A refused candidate is asserted to change nothing across all sixteen refusals, and `fits + refused == candidates` reconciles because a shape problem keeps its own outcome. **95 new tests** and **152/152** caught mutations passed, with eighteen further guards mutated and confirmed inert; the twenty offline suites total **668 tests**, with **165 Backend tests**, **66 portable no-send checks** and **46 + 59 symbol-mapping checks**. The deterministic browser-checked export (273,725 bytes, 188 targeted text proofs) leaves all fourteen earlier standalone reviews byte-identical. Every equity, cost, volume, carry and capital fact is supplied fiction, so the cap percentages and the 30 % correlated sub-limit are fixture design choices rather than broker rules; no real balance, margin calculation, lot specification, session, restriction or currency conversion is verified, and this is **not** Stage 1, Stage 4 or Stage 6 sign-off evidence. No stage, broker, Windows, release or backup action.

## Offline command channel week · D-040

The [command-channel checks](../Testing/OfflineCommandChannelChecks.md) model the control path *into* the EA rather than the EA's own state: a bounded local mailbox carrying signed commands over 72 observations (43 commands: **16 applied, 25 rejected with a named reason, 2 acknowledged as pending only**), four operator requests, three sink faults, three channel faults, two switch reconciliations and one restart. Validation runs in **one fixed order** — schema and version, command kind, shape, account scope, environment scope, arming context, HMAC-SHA256 signature, not-yet-valid, expiry, replayed sequence, out-of-order sequence, reused nonce, hard limits — and every refusal names exactly one reason, so a rewritten scope field is reported as a scope refusal because scope is checked before the signature. **Re-enabling trading needs three proofs at once** (fresh authorisation, a current heartbeat, an open mailbox) while `disarm`, `shadow`, `manage_only`, `emergency_stop`, `close_position`, `amend_stop`, `config_update` and `heartbeat_ack` need none, so a broken dashboard or a degraded channel can never trap exposure already on the book. Sequence numbers and nonces are consumed **only after** authentication, expiry and every limit, so a replay, a forgery or a refused cap move cannot wedge the channel and the next honest command still takes the number it was given; replay, out-of-order and a counted gap are three different outcomes, and expiry is inclusive at exactly 5 s in both directions. **No command can move the caps.** A restart bumps the arming context, closes the mailbox, clears the heartbeat and the pending switch and returns the week to recovery, so a command signed for the old context is refused as superseded even with a valid signature. A symbol switch is receipted as **pending**, blocks everything but a heartbeat acknowledgement, and lands on disarmed whether reconciliation confirms or denies it — a confirmed switch arms nothing. Alert sinks are outputs, not preconditions: all three can go down at once and a command still applies and still arms. Requested and acknowledged stay two separate fields, and a pending switch deliberately leaves them diverged rather than agreeing by construction, so the week ends `armed` while the operator's last request was `disarm`. **73 new tests** and **103/103** caught mutations passed, with twelve further guards mutated and confirmed inert; the nineteen offline suites total **573 tests**, with **165 Backend tests**, **66 portable no-send checks** and **46 + 59 symbol-mapping checks**. The deterministic browser-checked export (242,836 bytes) leaves all thirteen earlier standalone reviews byte-identical. Every command, signature, heartbeat, sink and reconciliation fact is supplied fiction under a fixture key, so no real mailbox, `WebRequest` policy, dashboard, notification path or key exchange is verified and this is **not** Stage 1, 4, 6 or 7 evidence. No stage, broker, Windows, release or backup action.

## Offline account protection week · D-039

The [account-protection checks](../Testing/OfflineAccountProtectionChecks.md) keep the D-038 gate reducer unchanged and subclass it with five new supplied fact families, then walk the same fictional week under imperfect conditions (96 observations, 32 intents: **17 fit the review, 15 refused with a named gate**). A **capital movement re-bases** day-start equity, the target, the peak and equity by the same signed amount, so a deposit is never strategy profit and a withdrawal is never strategy loss; the drawdown floor is then measured against the re-based peak, so the week's 7.7% dip after a withdrawal does not latch while a withdrawal that deepens a real dip latches at exactly the 90% floor. A movement that would empty the day, one offered while the clock is unsound and one offered before that day's audit row are each refused, counted and proven to change nothing, and caps stay at **1/4/7%** whatever the balance. A **day start must be proved, not derived**: a derived snapshot is recorded and counted but proves nothing, a snapshot offered before the day has rolled is refused, and after a proved roll the day returns to the supplied base and waits for its own snapshot, which re-bases that day's peak rather than inheriting yesterday's. A **restart is a loss of proof, not a loss of state** — it drops arming and every freshness but keeps the records and the latches, and across midnight it leaves the day start unproved with source `missed_midnight`, so there is no early drawdown reset. An **install never trades on its own**: entries and sends stay suppressed until a proved arming succeeds, and the arming review itself is deliberately not suppressed or the suppression could never be lifted. Only retail hedging **with** opposite-position permission granted is approved; anything else disarms and names its own gate. Every dependency starts `unknown` and unknown counts as impaired, so a fresh process cannot assume a healthy dashboard, notification path, calendar, disk or network. Through all of it an **exit and a stop-amendment review still fit**: protection gates are stripped for the intents that manage exposure already on the book, and a daily latch still outweighs a fully healthy dependency set. **61 new tests** and **65/65** caught mutations passed, with four further guards mutated and confirmed inert; the eighteen offline suites total **500 tests**, with **165 Backend tests**, **66 portable no-send checks** and **46 + 59 symbol-mapping checks**. The deterministic browser-checked export (348,101 bytes) leaves all twelve earlier standalone reviews byte-identical. Every mode, dependency, movement, snapshot and startup fact is supplied fiction, so per-symbol sizing, correlated exposure, non-USD deposits and a $10 equity account remain open and this is **not** Stage 1 or Stage 4 evidence. No stage, broker, Windows, release or backup action.

## Offline safety gate week · D-038

The [safety-gate checks](../Testing/OfflineSafetyGatesChecks.md) walk six fictional server days (112 observations, 30 intents: **11 fit the review, 19 refused with a named gate**) over one supplied session table — a weekday `FXGOLD`, a weekend `BTCUSD` and an `ETHUSD` row whose windows and days differ — with day-start equity **$100.00** and a **$160.00** target. The reducer answers one question per step: may this hypothetical intent even be evaluated? A feed can only **narrow** the table, never widen it, and the disagreement is named; session evidence ages over 30 s while a quote ages over 3 s, so a proved session is never reused as a proved price. An **exit is judged on a shorter list than an entry**: latches, a missing config bundle, a missing audit row and a revoked arming permission all stop new entries but never stop the review of an exit, while an unsound clock, the session mode and a missing current quote stop both. The clock is treated as a proof — a repeated second is benign, a rollback, a leap beyond 5 s or a non-integer second makes the week unsound and disarms it until a monotonic resync, and while unsound nothing that depends on the day number is accepted. The drawdown latch fires at exactly the 10% floor ($135.00) and not one cent above, the target latches at exact equality and survives a fall, and only a proved day roll (sound clock **and** that day's audit row) clears them; a roll into a day with no audit row leaves the latches where they were (observed day 106, latched day 105) while exits keep fitting. Restores are digest-bound: a wrong digest and a day never backed up are refused and counted, and only the filed digest restores. Caps are constants of day-start equity, so an intensity level above one is counted as a **refused cap override** and moves nothing. **52 new tests** and **47/47** caught mutations passed, with three further guards mutated and confirmed inert; the seventeen offline suites total **439 tests**, with **165 Backend tests**, **66 portable no-send checks** and **46 + 59 symbol-mapping checks**. The deterministic browser-checked export (296,821 bytes) leaves all eleven earlier standalone reviews byte-identical. Every session, quote, permission and equity fact is supplied fiction, so this is the checklist's offline-only exception and **not** Stage 1 evidence. No stage, broker, Windows, release or backup action.

## Offline Replay · v0.8

The [verification report](../Testing/OfflineReplayChecks.md) records the model, generated scenarios, guard tests and the two-run Uvicorn restart/backup check. The browser inspects the actual calculation, with visible gaps and explained sizing/spread decisions. Local mode saves only explicitly requested deterministic runs to a dedicated archive; Arena mode is stateless. The [Windows guide](../Installation/OfflineReplayWindows.md) covers setup, first run, restore and the private GitHub update. Existing Sample History and its timestamps are unchanged. This milestone intentionally leaves broker execution, account mode, true tick validation and persisted native trading protection unimplemented.

### Windows operator verification

The HP run used a separate extraction of `UltraShortTermTradingSystem-OfflineReplay-0.8.zip` (release commit `2ff16c5946b5aee30b4c21a2ea528953644f2086`). Windows `Get-FileHash -Algorithm SHA256` matched `b12c9aece1e6fd65333825cd9ba1ee3b12f247e5e75b328b9e999a39522e643d` before extraction. These are operator observations and supplied PowerShell output, not a second Arena test or a Windows Git checkout verification.

- **Host:** `winver` showed Windows 11, version 22H2, build `22621.4317`; edition not reported. [Microsoft release history](https://learn.microsoft.com/en-us/windows/release-health/windows11-release-information) identifies KB5044285. The 22H2 servicing periods for [Home/Pro](https://learn.microsoft.com/en-us/lifecycle/products/windows-11-home-and-pro) and [Enterprise/Education](https://learn.microsoft.com/en-us/lifecycle/products/windows-11-enterprise-and-education) have ended. Use this host for temporary offline checks only, not continuous trading. Earlier Windows 10/MT5 observations are separate; the replay does not explain static quotes or validate the PC/broker clock.
- **Tools and setup:** `py` was initially not recognized. PowerShell found no Python Install Manager MSIX for the account, and opening the MSIX produced “cannot open app packages.” The official standalone x64 installer succeeded: `py -3.13 --version` → `Python 3.13.17`. It is the last 3.13 release with a Windows installer, not the latest 3.13 security source release. After the Node.js LTS MSI, `node --version; npm.cmd --version` → `v24.22.3` / `11.19.1`. The operator reported completing `Setup-Tickframe-Replay.cmd` and opening the replay via `Start-Tickframe-Replay.cmd` at `http://127.0.0.1:5184/`. Git and VS Code were not needed for this run.

All replay results below are synthetic EURUSD at seed 42 and $1,000 starting equity, not performance or broker evidence.

| Check | Windows operator result |
|---|---|
| Mixed session | Matched $1,116.58 ending equity, 10 closed trades, 5.48% modeled max drawdown, and +$116.58 net after $38.46 modeled fees. |
| Wide spread | Not confirmed on the HP. The Arena result (0 closed, 32 spread rejections) is a reference only for Windows. |
| Feed gap | Confirmed 337 observed of 360 scheduled seconds, 23 missing, and no quote/equity mark at the selected second in the gap. |
| Explicit save and duplicate | First save reported “Run saved to SQLite on this PC.” Duplicate kept one Feed gap row and `2026-12-02 · 16:39:08 UTC` as displayed by the PC, separate from the fixed synthetic tape start. |
| Restart | After stopping and starting the service without setup or reseeding, one Feed gap run reopened with the same settings, $1,110.30 ending equity and the original saved time. |
| Closed-file backup and restore | With the app stopped, the original and dated backup had the same SHA-256. The original was moved to a separate preservation folder and the verified copy restored without overwrite. The restored file also matched `4e8614f86cf1e281d68b51c196b5bdbaccf7e3613afeb548bd5f102856ed906d` before reopening. After launch, the one Feed gap row reopened with the same settings, $1,110.30 ending equity and original saved time. |

No MT5 link, orders, broker data or funds were used. The archive and its backup stay on the PC and out of source control. This confirms only the reported local replay checks; no native, broker, production dashboard or deployment gate is passed.

## Offline symbol and lot-size checks · v0.1

The [test report](../Testing/OfflineSymbolSizingChecks.md) records 23 Python tests and 11 golden boundary vectors. One canonical symbol can map to different, explicit exact names in two synthetic accounts; missing/ambiguous names or execution labels are rejected. The harness validates a floored candidate only with hypothetical costs for that exact size and refuses even the minimum if a modeled cap is exceeded. It is not an EA, broker-domain probe, or replacement for native regression tests. The Standard demo display observed by the operator is separate, remains provisional, and is not input to this suite.

## Local Workspace · v0.7

The [workspace checks](../Testing/LocalWorkspaceChecks.md) verified same-origin read-only navigation and both saved examples across a loopback restart, without changing the SQLite digest. Overview's delivery status and Sample History's **Available / Empty / Unavailable** states are independent. The simulated closed-trade ledger and existing previews were kept separate. **Main files:** `Backend/app/local_workspace.py`, `Backend/tests/test_local_workspace.py`, `Frontend/LocalWorkspace/` and `Frontend/playwright.local.config.js`. No changes to broker gates or operational controls.

## Sample History · v0.6

The [independent history preview](../Testing/SampleHistoryChecks.md) shows both saved records, newest first, from a dedicated verified copy of the v0.5 restored database. Selection is local and the only API action is a GET. Missing or unapproved data produce **Unavailable**, distinct from a verified empty store. The v0.4 dashboard and v0.3.2 Access Lab are unchanged. Automated tests passed. The operator confirmed the older example displayed **Equity $2,486.72**, completing the hosted selection check.

The operator reported a verified private source restore and a successful Windows loopback restart with both snapshots, no second seed. See the [hosting and backup plan](../Installation/HostingAndGitHub.md) for the separate source and runtime recovery scopes. No paid hosting is in use.

## SQLite sample storage lab · v0.5

The offline lab commits two validated account/position snapshots as one transaction. Closing and reopening in a new process preserved both records exactly; re-seeding inserted zero duplicates. A consistent SQLite backup restored both records while the original was offline. A missing, unknown or invalid store returns an error instead of fixture defaults. See the [storage report](../Testing/SQLiteStorageChecks.md) for observed results and limits.

**Main files:** `Backend/app/database/{sample_store.py,fixtures/sample_restart_v1.json}`, `Backend/app/sample_storage_lab.py`, and `Backend/tests/test_sample_storage.py`. There is no production telemetry schema, user store, public route, or dashboard integration. The v0.4 dashboard and v0.3.2 Access Lab runtimes are unchanged.

## Sample dashboard · v0.4

`GET /api/v1/sample-snapshot` provides the source for Overview account metrics, the open-position views and details, and Analytics’ Account snapshot. The example charts, watchlist, history and decisions remain bundled. There are no writes or broker dependencies. The **Delivery test** can represent normal, delayed or failed reads without a global change. The [contract](../../Backend/README.md#sample-snapshot-contract-v1) records window, validation and reply handling; the [verification handoff](../Testing/WebSampleChecks.md) records automated evidence and the operator’s confirmations of all three states in their hosted preview: **Stale** with amounts, **Unavailable** with dashes, then **Fresh** with sample amounts restored.

**Main files:** `Backend/app/{main.py,api/sample_snapshot.py,services/sample_snapshot.py,services/fixtures/sample_snapshot_v1.json}`, `Frontend/src/{services/sample-api.js,hooks/useSampleFeed.js,components/SampleFeed.jsx}`, the consuming dashboard views, and the Python, Node and Chromium tests. The v0.3.2 Access Lab service and policies, original master specification and EA scaffold are unchanged.

## Access Lab hosted default · v0.3.2

**Files updated:** `Backend/app/auth_lab.py`, `Backend/tests/test_auth_lab.py`, `Frontend/AuthLab/index.html`, `Frontend/AuthLab/src/{AuthLab.jsx,lab.css}`, `Frontend/AuthLab/tests/lab.spec.js`, `README.md`, `Backend/AuthLab.md`, `Documentation/UserGuide/AccessLab.md`, `Documentation/Testing/AuthLabChecks.md` and this record. No EA, risk, regular dashboard or lab authentication policy changes.

The second operator report still said the setup cookie was unavailable. The source of that repeated path is not confirmed. The new hosted form never calls the cookie transport; the server specifies its profile in the HTML and the build is on a fresh preview origin. The [v0.3.2 test results](../Testing/AuthLabChecks.md#hosted-default-patch--v032) were obtained locally. The operator subsequently confirmed successful sign-in and sign-out in the hosted lab.

## Access Lab cookie compatibility · v0.3.1

**Evidence:** the user reached account creation in Arena but received “This browser did not keep the test setup cookie.” The server could not confirm a cookie; the exact browser/proxy cause is unverified. Do not require the user to loosen browser protections.

**Runtime files changed:** `Backend/app/{auth_lab.py,api/lab_auth.py,security/lab.py}` and `Frontend/AuthLab/src/{AuthLab.jsx,auth-api.js,lab.css}`. **Tests updated:** `Backend/tests/test_auth_lab.py` and `Frontend/AuthLab/tests/lab.spec.js`. **Docs updated:** `README.md`, `Backend/AuthLab.md`, `Documentation/UserGuide/AccessLab.md`, `Documentation/Testing/AuthLabChecks.md`, and this record. The previous v0.3 tag and source archive remain unchanged.

The new opt-in hosted transport keeps opaque expiring handles in the current page’s memory; no need to modify cookie settings. A password challenge still cannot open the workspace. See the [patch verification](../Testing/AuthLabChecks.md#cookie-compatibility-patch--v031) and [user retry](../UserGuide/AccessLab.md#if-something-doesnt-look-right). The operator still reported a cookie error after this release; see v0.3.2 above.

## Access Lab milestone · v0.3

**Files created:** `Backend/app/auth_lab.py`, `Backend/app/api/lab_auth.py`, `Backend/app/security/{__init__,lab}.py`, `Backend/requirements-auth*.txt`, `Backend/tests/test_auth_lab.py`, `Backend/AuthLab.md`, `Frontend/AuthLab/{index.html,vite.config.js,src/,tests/lab.spec.js}`, `Frontend/playwright.auth.config.js`, `Documentation/UserGuide/AccessLab.md`, and `Documentation/Testing/AuthLabChecks.md`.

**Files updated:** root `README.md`, `Backend/README.md`, `Frontend/{README.md,package.json}`, `Documentation/Architecture/SystemDesign.md`, `Documentation/Testing/DevelopmentChecklist.md`, and this record. Existing v0.2 runtime code, master specification, MQL5 scaffold and hard risk settings are unchanged.

`app.auth_lab` serves only the dedicated UI and auth routes; `app.security.lab` verifies factors and manages one short-lived session per synthetic identity. Neither application mounts broker/web command surfaces. Workspace history is only per-test-account and in memory. See the [QA handoff](../Testing/AuthLabChecks.md) for build, test, session, origin and mobile evidence. The first hosted operator check hit a setup-cookie error; see v0.3.1 above. Never use broker or personal credentials.

## Web status milestone · v0.2

**Files created:** `Backend/app/__init__.py`, `Backend/app/api/{__init__,status}.py`, `Backend/app/main.py`, `Backend/requirements*.txt`, `Backend/tests/test_status.py`, `Frontend/src/services/status-api.js`, `Frontend/src/hooks/usePreviewStatus.js`, `Frontend/src/components/WebStatus.jsx`, `Frontend/tests/status-api.test.js`, and `Documentation/Testing/WebStatusChecks.md`.

**Files updated:** `Backend/README.md`, both front-end package metadata files, `Frontend/README.md`, `Frontend/src/{App.jsx,styles.css}`, `Frontend/src/components/Portfolio.jsx`, `Frontend/src/pages/Views.jsx`, `Frontend/playwright.config.js`, `Frontend/tests/dashboard.spec.js`, root `README.md`, this record, the design and development checklist. The master specification and native EA scaffold remain unchanged.

The status service answers `GET /api/v1/status`. The polling hook updates the Web API badge independently of the mock market data; no preference path calls the API. User browser checks and automated build/API/UI results are recorded in the [web status report](../Testing/WebStatusChecks.md). No broker or credential flow exists. The operator confirmed **Web API → Online** in the hosted preview. MT5 remains unconfigured.

## Web preview milestone

| Files created | Purpose |
|---|---|
| `Frontend/index.html`, `package.json`, `package-lock.json`, `vite.config.js`, `public/tickframe.svg` | App shell, pinned project packages, preview server configuration and vector brand asset (all within `Frontend/`). |
| `Frontend/src/main.jsx`, `App.jsx`, `styles.css` | React entry, navigation and browser-only state, responsive styles (all within `Frontend/src/`). |
| `Frontend/src/components/{ui,Shell,Charts,Portfolio,Dialogs}.jsx`, `src/pages/Views.jsx` | Shared UI, sidebar/header, chart, broker-disabled overview, position/notification drawers and workspace views. |
| `Frontend/src/services/preview-model.js`, `src/assets/fonts/` | Synthetic data, checked preferences, export and local licensed fonts. |
| `Frontend/playwright.config.js`, `tests/preview-model.test.js`, `tests/dashboard.spec.js` | Reproducible fixture/validation and browser tests (all within `Frontend/`). |
| `Documentation/Testing/WebPreviewChecks.md` | Actual test outcomes and what is not implemented. |

**Files updated:** root `README.md`, `Frontend/README.md`, `.gitignore`, `.gitattributes`, `Documentation/Architecture/SystemDesign.md`, `Documentation/Testing/DevelopmentChecklist.md` and this record. The master specification, EA and Backend are unchanged. Empty `.gitkeep` files remain as folder markers where needed. `git ls-files` lists exact tracked paths.

The shell routes to components and views, which use the fixture model; all edits are browser-local, not broker commands. Build and behaviour passed the checks in the [web verification report](../Testing/WebPreviewChecks.md). No backend, EA or cross-browser production acceptance is implied.

## Stage 1 files

| File or group | Purpose |
|---|---|
| `README.md` | Start here, package status and directory map. |
| `Documentation/MasterSpecification.md` | Supplied master requirements, for future traceability. |
| `Documentation/FeasibilityReport.md` | Official evidence vs unknowns, contract inventory, broker compliance, costs and risk. |
| `Documentation/Architecture/SystemDesign.md` | Module boundaries, trading/management/control paths, risk, security, storage. |
| `Documentation/Installation/WindowsSetup.md` | Beginner instructions, expected results and troubleshooting; local Git and remote steps when ready. |
| `Documentation/Testing/DevelopmentChecklist.md` | Current gate, ten-stage roadmap, boundary tests and demo benchmark protocol. |
| `Documentation/Testing/DemoSymbolInventory.csv` | Blank ten-symbol worksheet; no account data. |
| `Documentation/Testing/CryptoWeekendFeasibility.md` | Published BTC/ETH information, unresolved demo checks and offline acceptance cases. |
| `Documentation/Decisions/ProjectRecord.md` | This version, decisions, evidence, open issues and next work. |
| `EA/README.md`, `Backend/README.md`, `Frontend/README.md` | Identify the intended integration points; nested directories with `.gitkeep` are placeholders. |
| `Configuration/README.md`, `Backups/README.md`, `Research/README.md` | What belongs in Git vs. local only. |
| `.gitignore`, `.gitattributes` | Private/generated-file exclusions and cross-platform text conventions. |

The setup guide leads into the checklist. The checklist obtains the account evidence identified by the feasibility report. The design and later source conform to the requirements and maintain change records here.

## Evidence and open issues

- **Original starter checks (workspace):** validated the 25 master requirement sections, the original eight blank canonical inventory rows, 15 relative Markdown links/anchors, staged whitespace, and exclusion of sample private/generated paths. The blank worksheet now has ten rows under D-021. The release process also checks archive integrity and clones the Git bundle as a clean checkout. These are packaging checks, not MT5 tests.
- **Not run:** Native runtime tests, verified hedge-permission/FIFO checks, full account-specific symbol verification, calendar freshness checks, broker backtests, account benchmarks or independent review. The v0.1, v0.2 and v0.3 HP MetaEditor results are operator-reported, not Arena tests; the Arena C++ harness is not a native compile or runtime test. No independent production security review has run.
- **Stage 1 blockers:** the eight original account-specific rows remain partial; neither crypto symbol has been verified on this demo. The HP investor session showed advancing quotes and an operator-reported quote-time comparison consistent with UTC, but not verified day/session boundaries. Its visible Hedge label and the two displayed Market execution readings align with part of the relayed support guidance; exact account flags, FIFO, full specs/costs and calendar freshness remain open. The older terminal readings are separate. No live account or deposit is needed.
- **Broker-use gate (D-007):** The relayed follow-up gave a conditional answer for a one-time investor-access diagnostic serving the client’s own trading. Public terms do not resolve whether this demo-only use qualifies. Keep it on hold unless that applicability is confirmed. The answer on recurring quote/specification recording and private retention was contradictory and ended with an explicit refusal. Treat that workflow as blocked; no collector, automated archive, or alternative collection route based on this reply. Calendar permissions and order-capable testing remain unapproved. D-021 does not change these permissions. No diagnostic or broker test was run.
- **Later approval:** exact emergency actions (including unprotected manual positions), cash-flow/missing-midnight handling and any material changes to trading behavior before orders. Other unknowns include retention footprint, execution and signal thresholds, data quality, and whether any broker/account/instrument combination supports viable net performance at $10.

## Next and independent review

The v0.7 Windows build, browser view and service restart were reported; unchanged save time and both rows after restart were not separately confirmed for v0.7. The v0.8 Windows replay evidence above is separate. Keep private source backup separate from runtime data. All three offline MetaEditor compile checkpoints passed as reported. Leave the generated `.ex5` files isolated and do not run them; there is no new HP task. The two-intent restart now has closed-file Python fixture evidence only. Native persistence, live command acknowledgement and broker order/deal/position reconciliation remain unproven. The exit-delay and separate partial-close recovery checks are complete for single paper positions. The offline workbench adds fixed multi-position budget and recovery evidence. The mock execution lab covers a single ordered intent. D-031 adds separate evidence for delayed or disputed history across restart for one mock order. D-032 combines two simultaneous mock intents with a separate account read and equity observation. D-033 joins a single observed close to a verified entry and preserves the other reserve across a restart. D-034 adds one moved-stop recovery fixture on a fixed residual. D-035 adds one synthetic race between a stop proposal and a follow-on close on that same residual. D-036 derives adaptive trailing suggestions on that same residual, where a suggestion only ever becomes a proposal that still needs separate verification to move the confirmed stop. D-037 widens that rule to two proved residuals under one shared account and equity proof, with account-wide request IDs, a whole-account read that must name both confirmed stops, and no netting of one leg's locked profit against the other's risk. D-038 puts the gate families those slices each assumed into one running offline reducer — session mode, clock soundness, arming permission, config bundle, audit trail, daily latches, backup/restore digests and fixed caps — and proves that an exit is judged on a shorter list than an entry. D-040 models the signed control path into that reducer — one fixed validation order, three proofs at once to re-enable trading and none to stop, a sequence a refusal can never advance, a switch that is pending until reconciled and arms nothing either way, and a restart that creates a new arming context. D-041 models the sizing arithmetic those gates protect — four caps read as cross-products on a $10.00 account, volumes that floor to their grid step and then get judged, supplied costs that are never derived, carried account-level risk that counts against the caps but is never closable, and an over-cap position that is reported rather than acted on. D-042 models the specification evidence both the gates and that arithmetic assume — ten exact canonical names, fields observed rather than advertised, a measured offset whose advertised figure can only dispute, per-symbol per-weekday quote and trade sessions, a broker-server midnight nothing else can substitute for, and the hedging mode plus opposite-position permission the scope gate demands. D-043 models the running figures all three of those slices read — a proved day start that is never restated, a daily target that is an equivalence rather than a supplied number, a stressed cost judged as a cross-product against marked equity and re-read after every paid cost, a floating profit derived and floored to whole cents rather than rounded, and a target latch that turns new entries off while management stays on until a charged day roll clears it. D-044 models the twelve degraded conditions all four of those slices assume — a skew derived from a supplied pair and inclusive at its own edge, a master switch in which off outranks a later paper, a scoped authorisation that is withdrawable and never inferred, an authorised restart that creates a new arming context and spends every proof it inherited, a reconciliation that must agree with the book rather than overwrite it and is the only path back to armed, an outstanding pending that blocks a second intent, a lost pending outcome and a lost acknowledgement that each stay unsettled, an unreachable broker that turns entries off while management stays on, an unprotected position that vetoes every new entry, a residual below its inclusive minimum or off its step that is refused rather than rounded or snapped, a trailing allowance that freezes the rule instead of suggesting further, and one hedge leg unwound alone with a non-zero credit refused as netting. Broader account integration, multi-position or broker-backed races, trailing more than two positions, native multi-position recovery, and every real session, clock, specification and account capability behind those gates are still unverified. No live emergency action is defined. None of the synthetic evidence proves real sessions, a demo account run or native runtime. Stage 1 continues separately with the remaining on-account specification, clock, session, calendar and permission evidence those offline slices model but cannot supply. No broker-facing probe, collector or order-capable activity until applicable permissions and safety gates are satisfied. Stage 6 remains open: secure identities/config storage, recovery, permissions and independent deployment review require later work. No broker data or engine command path is enabled.

Retain `UltraShortTermTradingSystem-WebSampleHistory-0.6.zip` and the prior clean archives and Git tags. For independent review, share the tracked `Frontend/`, `Backend/` and `EA/` files (including dependency manifests, tests, assets and READMEs) plus `Documentation/` and root repository files, or the applicable portable Git bundle. Ignore `dist/`, `.venv/`, `node_modules/`, `.ex5` and generated test output. The new native source handles synthetic records only; no native trading path exists. Do not share credentials, personal or broker data, private support correspondence, or runtime database contents. The archive is not evidence of an independent review.


## Implementation continuation — Stage 2 foundation and authoritative risk baseline

The owner's instruction to finish the actual project led to these implemented, tested increments,
not a claim of system completion:

- S2-01 now has a 24-assertion compile-only `.mq5` probe and 94 portable mirror/structure checks.
- S2-02 adds a ten-canonical-instrument supplied mapping/selection book: exact immutable bindings,
  duplicate rejection, one entry candidate, and selection-independent management eligibility.
  79 Python mirror/structure checks plus 98 exact-source portable assertions passed.
- S2-03 adds supplied-quote 1/5/10-second aggregation: half-open boundaries, no future quotes,
  gap counts without fabricated bars, rollback refusal, timestamp ties and atomic counter-capacity
  refusal. 54 exact-source portable assertions passed.
- The exact-source C++ shim reuses the existing source guard and found an enum collision that the
  Python mirror missed; it was corrected before acceptance. All 9 intentional safety mutations
  were caught. C++ shim success is not MetaEditor evidence.
- `Backend/app/risk_limits.py` now encodes 10/40/70%, 40% high-water drawdown, +1500% (16x) target
  and default five positions. 75 new tests cover below/at/above boundaries, malformed inputs and
  fractional-cent budget sweeps. These are stateless predicates, not persistent latches or native
  enforcement. No risk-setting decision or pinned fixture was changed.
- `EA/Tests/run_offline_checks.py` supplies one fail-fast regression entry point, distinguishing
  unittest suites from the older C++ script checkers. Complete result: 986 offline Python tests,
  old C++ checks 46/59/66, new mirrors 94/79, new exact-source checks 24/98/54, 9/9 mutations,
  Backend 240 passed (one telemetry deprecation warning). The 18 pinned digests still match.
  Frontend node-only regression also passed 19 tests; no browser proof was rerun.

Details: [foundation checks](../Testing/Stage2FoundationChecks.md),
[risk baseline](../Testing/RiskLimitsChecks.md), and [remaining work](../Testing/ImplementationStatus.md).
Stage 2 remains partial: no production EA entry point, terminal ingestion, native protection loop,
checkpoint persistence or operational bridge. Stages 3–10 remain unaccepted. No `.ex5` was run,
terminal accessed, broker contacted or order placed. No native compile/demo/live verification is
claimed for these new sources. Operator T1/T2 remain the next read-only evidence task; this work
unlocks no broker gate. All changes are local until a separately verified GitHub transfer.


## S2-04 continuation — recovery prerequisites and structured event outbox

Implemented `UstsRecoveryState.mqh` and `UstsEventQueue.mqh` without broker, terminal, disk,
network or order calls. Recovery validates a supplied checkpoint against schema, exact scope,
asserted integrity and a trusted generation floor; it rejects reduced peaks/cleared latches,
changed day/baseline and repeated-generation conflicts. Restart spends ephemeral proofs and
retains known durable facts; the helper has no arming method. Reconciliation requires supplied
whole-account/coverage verification and no unresolved intents or unprotected positions.

The bounded 32-record memory FIFO distinguishes queued events from separately verified durable
writes. Acknowledgements bind account/environment/context/config/oldest sequence. Wrong,
unverified or duplicate acknowledgements retain data and latch an audit fault. Overflow cannot
overwrite existing records; draining cannot heal a fault. This is not durable logging, an
integrity codec or a completed lifecycle/recovery implementation. Initialisers are fresh-instance
constructors, not production fault resets. A future coordinator must enforce that ownership.

Added two compile-only probes and a joined scenario compiling all five foundation headers together.
Exact-source portable assertions now pass **24/98/54/67/544/27 = 814**; deliberate mutations caught
**28/28**. The C++ shim now explicitly requires a 64-bit `long`, matching MQL5 rather than silently
accepting narrower host semantics. Full regression passed: **986 offline Python tests**, old C++
**46/59/66**, mirror checks **94/79**, Backend **240 passed** (one dependency deprecation warning).
Pinned manifest **18/18 OK**. Frontend/browser checks were not rerun in this increment.

[Detailed contracts and limitations](../Testing/Stage2RecoveryAndEventsChecks.md) and the updated
[completion report](../Testing/ImplementationStatus.md) distinguish this safe implementation from
still-missing native disk storage, actual broker reconciliation and position protection. No stage
is signed off, risk limit changed, broker contacted, terminal accessed, `.ex5` run or order placed.
Native MetaEditor/demo/live verification for these new sources remains absent. Next safe work:
checkpoint codec/storage fault tests, then non-sending intent interface/lifecycle integration.
Existing operator tasks/gates remain unchanged; no new credential or approval is required here.


## Sandbox handoff preparation · 2026-12-12

The owner asked for the existing ZIP snapshot to be advanced in a separate working copy and packaged for reconciliation into the premium-AI workspace. A minimal Stage 2 compile-only MQL5 scaffold was added at `EA/Experts/TickframeFoundation.mq5`. It deliberately returns `INIT_FAILED`, has an empty tick handler, and contains no account, symbol, quote, network, order or position-mutation calls. A Python source guard checks those constraints in `EA/Tests/Stage2Foundation/`; this is static source verification only.

This addition does **not** pass Stage 1, unlock T7, establish a MetaEditor compile, create a runnable EA, or change any broker/collection/order permission. T0-T2 and the documented T7 gate remain in force. No existing offline fixture, release, archive, source backup or broker evidence was modified. This is a handoff-preparation change in the extracted sandbox copy, not a release or remote repository update.


## Native checkpoint storage adapter — safe source-level continuation

Added `EA/Include/USTS/Recovery/UstsCheckpointStore.mqh` using the existing checkpoint codec/recovery
semantics. Save is generation-specific, refuses occupied names, checks exact writes/flush/close,
compares a closed temporary-file readback, publishes without overwrite, and compares a final-file
readback before returning `STORE_READBACK_OK`. Load accepts only an exact supplied generation and
trusted floor; no latest-file guess, partial adoption, silent fallback or automatic deletion.
No actual recovery state, authorisation or generation floor is changed by these stateless functions.

The adapter is NOT wired to the non-runnable scaffold or any protection loop. The returned readback
status is not authenticated provenance or power-loss durability. One-writer ownership, native Windows
filesystem behaviour, trusted persistent floor/catalogue, synchronous I/O stall handling and lifecycle
fault latches remain unresolved. Private-copy semantic validation exports no integrity proof.

The [storage checker and evidence](../Testing/Stage2CheckpointStoreChecks.md) validate the exact adapter
through a simulated MQL file API: **198 assertions**, **8/8 mutations caught**. A separate actual host
scratch-file test wrote two generations, read the latest requested generation in another process,
independently verified its bytes, rejected 60 truncations/ambiguous partial/missing-file cases, and kept
the older file unchanged. These are Linux-host and mock semantics, not MT5/Windows or broker proof.
An empty compile-only handoff exists but was not compiled or run in MetaEditor.

Full regression passed: 986 offline Python + 5 supplied static scaffold tests; Backend 240 passed
(one telemetry dependency warning); old native checks 46/59/66; mirrors 94/79; exact-source assertions
814 + 251 + 198 = **1,263**, mutations 28 + 8 + 8 = **44/44**. Pinned digests 18/18 OK. All prior native
headers and supplied patch payloads remain unchanged. No frontend/browser rerun is claimed here.

No terminal, broker, order, deployment or hosting action occurred. No `.ex5` ran, no risk limit changed
and no stage gate was signed off. T0–T2, T7 and D-007 remain unchanged. Next safe work is the non-sending
intent interface and lifecycle/storage fault-latch integration. No new owner action is needed for it.


## S2-05 — no-send intent interface and lifecycle fault coordination

Implemented `UstsNoSendIntents.mqh` and `UstsFoundationLifecycle.mqh` as separate source-only helpers.
No existing native header or non-runnable scaffold was replaced. The proposal ledger binds scope,
environment, config and context; it uses a supplied monotonic ID floor, keeps retired IDs, refuses
duplicates/capacity exhaustion, and preserves outstanding rows across in-memory restart. Receipts
never settle requests. Outcomes are explicitly simulated-only; cancellation settlement does not
settle its parent. No fill, position, stop, cancellation or real risk release can be inferred.

The coordinator records local modes but offers no live authorisation. Its only pass is permission to
record a Paper entry proposal, subject to storage, audit, existing recovery, outstanding-intent and
single-instrument prerequisites. Mode toggles/successful later results cannot heal storage faults.
Storage callbacks bind scope/environment/config/context/attempt/generation. Restart sets Off, withdraws
proofs, preserves pending storage and retains undrained audit data. A drained healthy queue may rebind
only by recording and separately acknowledging its new-context restart event. Fault repair remains
explicit future work. Management eligibility is not conditioned on entry gates; it is not an actual
position-management loop or automatic emergency-action policy.

[Exact contracts and limitations](../Testing/Stage2IntentLifecycleChecks.md): 235 source assertions,
31 joined storage/lifecycle assertions and 14/14 additional mutations passed. The joined test feeds
actual existing adapter failure results through the new coordinator over its fault-model file API.
Full regression passed: 986 offline + 5 unchanged static scaffold tests, old native 46/59/66, mirrors
94/79, Backend 240; exact-source total **1,529**, mutations **58/58**. One existing telemetry dependency
warning remains. The first full run stopped at Backend collection because ephemeral dependencies were
absent; restored the unchanged `Backend/requirements-auth-test.txt` and reran the complete suite.
No tests were weakened or removed. Native type-check handoff is empty and has not run or compiled in
MetaEditor. Frontend/browser checks were not rerun for this native-only increment.

The new ledger/flags/counters are memory-only and not in the daily checkpoint codec. Constructors
must not be used to erase production state. Next safe work is a separately versioned durable
intent/lifecycle journal and cold-process recovery with trusted context/ID floors. This does not
sign off Stage 2, supply broker verification, change risk limits, unlock T7/D-007/order gates, or
alter the supplied scaffold. No terminal access, order, native EA execution, deployment or hosting
purchase occurred. No new owner action is required for the next source-level work.


## Stage 2 — separate lifecycle snapshots and cold-process restore

Added TFLS1 codec/retained-state validation and generation-specific local-file adapter source in
`UstsLifecycleSnapshot.mqh` / `UstsLifecycleSnapshotStore.mqh`. Existing native headers, TFCP1 and the
non-runnable scaffold remain unchanged. A snapshot retains daily high-water/latches, all proposal
identities/rows/simulated outcomes, storage pending/attempt/faults and audit FIFO/sequences/faults.
A supplied previous snapshot comparison prevents regressing identities/counters/faults or rewriting
overlapping audit records. Exact-generation reads refuse partial ambiguity and do not guess a fallback.

Cold restore needs a newly constructed target, trusted scope/config/provenance and snapshot/context/
ID/checkpoint floors plus a strictly advanced context. It starts Off, deselected/unmapped, disconnected,
unreconciled and storage/checkpoint-unverified. Non-final proposals remain unresolved, pending storage
becomes faulty and old-context audit rows remain pending. No live authority or broker outcome is restored.
No automatic lifecycle persistence, durable transition acknowledgement or audit append is implied by
an explicit snapshot save. External single-writer/trusted-floor ownership remains a prerequisite;
Adler-32/readback is not authentication or native Windows power-loss/crash-consistency evidence.

[Evidence and limitations](../Testing/Stage2LifecycleSnapshotChecks.md): 914 pure + 154 adapter assertions,
16/16 additional compiling mutations caught, separate host writer/reader processes, independent zlib
bytes and 174 strict truncations/partial ambiguity/missing exact-generation refusals. Older file bytes
are unchanged. Full regression passed: 986 offline + 5 supplied static tests, 10 script checkers,
Backend 240 with one existing telemetry dependency warning. Cumulative exact-source assertions 2,597,
mutations 74/74. An initial Backend collection failure from missing ephemeral FastAPI dependencies
was resolved by restoring the unchanged requirements, followed by a successful full rerun. Frozen
digests 18/18, supplied payloads 3/3 and all previous native headers remain exact. No current browser
or MetaEditor evidence is claimed; the new native compile handoff is empty and unexecuted.

Next safe work is a non-authorising commit-before-ack lifecycle owner with trusted generation/context/
floor handling and crash-window tests, then an independent durable audit writer. No owner action is
needed for offline source work. No terminal/broker/order/`.ex5`/deployment/GitHub action occurred and no
risk policy changed. T0–T2/T7, D-007, demo G1/G2/G3 and stage sign-offs remain unchanged. The complete
trading system remains unfinished and must not be deployed.


## Stage 2 — limited Off-only persistence owner and crash windows

Added `UstsDurableLifecycle.mqh` without replacing prior native headers or the scaffold. This trusted,
single-caller source owner loads an exact snapshot, cold-restores it and saves the advanced context
before open returns ready. Wrapped management proposal/receipt/simulated-outcome/event/rebind changes
are applied to a candidate, saved under the next generation and only then published. Any failed save
freezes the owner, retains committed plus pending/attempted facts and refuses retries/reopen—even if
no file was produced. Entry proposals remain unavailable; there is no mode, arming or proof setter.

Commit status is separate from operation outcome: conflicting/unverified simulated evidence and
invalid/full audit append faults are persisted without calling them successful actions. Old-context
audit append refuses; a drained healthy queue may explicitly rebind by committing its pending restart
event. No independent audit acknowledgement/drain is inferred from snapshot readback.

[Owner evidence and limits](../Testing/Stage2DurableLifecycleChecks.md): 212 exact-source assertions,
10/10 compiling assertion-failing mutations, normal host commit plus five separate-process death/
reply-loss windows around flush/publication/readback/return. Pre-publication partials refuse;
post-publication state recovers unresolved, without duplicate ID acceptance, loss of prior records
or restored authority. Explicit older generation/floor mismatches refuse and original bytes remain
unchanged. These are process-death checks, not OS crash, native Windows/MT5 or power-loss evidence.

Full regression: 986 offline + 5 unchanged supplied scaffold guards, 11 script checkers, Backend 240
passed with one existing telemetry dependency warning. Cumulative exact-source assertions **2,809**,
mutations **84/84**. A preflight found ephemeral FastAPI packages missing; restored the unchanged
Backend test requirements before the successful full run. Frozen digests 18/18, supplied payloads
3/3 and 23 prior native headers remain exact. No current frontend/browser or MetaEditor compile
is claimed; the empty native type-check handoff has not run.

This does not complete full lifecycle integration or trusted durable generation/context allocation.
External provenance, spent-context/floor ownership, exact recovery selection and one-writer exclusion
remain prerequisites. Next safe work: independent structured audit writer/commit-before-drain and
formal floor/context handoff tests. No new owner action is needed for offline source work. No terminal,
broker/order, `.ex5`, purchase, deployment or GitHub action occurred; no risk setting, T0–T2/T7, D-007,
demo G1/G2/G3 or stage sign-off changed. The trading system remains incomplete and must not be deployed.


## Stage 2 — independent structured audit writer and completion handoff

Added `UstsDurableAudit.mqh` and four portable test/handoff files without changing earlier native
headers, TFLS1/TFCP1 or the non-runnable scaffold. Separately versioned TFAL1 records bind account/
environment/config/original audit context and exact event sequence/time/kind/reason/instrument.
They are bounded, canonical, checksum-checked and immutable; partial ambiguity or conflicting payload
refuses. An existing final file is idempotent only after its full readback matches expected bytes.

Drain logs/verifies the oldest event first, then acknowledges only in a candidate queue and commits
that snapshot before emitting success/sequence. Either save failure freezes the owner, retains old
committed queue facts and emits no acknowledgement; the independent log is retained after a later
queue-save failure. Old-context events retain their identity. Sticky faults, daily latches, IDs and
non-authorising state are preserved. This is not a broker acknowledgement or an emergency-management
prerequisite, and no EA invokes the wrapper.

[Evidence](../Testing/Stage2DurableAuditChecks.md): 234 exact-source assertions, 9/9 compiling mutations,
normal completion plus five host process-death/reply-loss windows across log/queue publication,
independent zlib fixture bytes and original files unchanged. Full regression: 986 offline + 5 supplied
scaffold guards, 12 script checkers and Backend 240 passed; one existing telemetry dependency warning.
Cumulative exact-source assertions **3,043**, mutations **93/93**. Ephemeral FastAPI dependencies were
restored from the unchanged requirements after preflight. Frozen digests 18/18, supplied payloads 3/3
and 24 prior native headers remain exact. No current browser/MetaEditor evidence is claimed.

The [completion handoff](../Testing/CompletionHandoff.md) explicitly closes this offline source batch,
not the full trading system. Trusted durable generation/context/floor allocation, authenticated audit
history/index and missing-record detection, backup/retention, bounded native I/O, actual protection,
intelligence/execution/dashboard integration and real validation remain. Empty recovered queues do
not prove all historical acknowledged log files still exist. A floor/context protocol is documented
as requirements, not falsely claimed implemented. Further safe source work remains; the project is
not wholly blocked on the owner.

No terminal/account/quote read, broker/order, `.ex5`, deployment, purchase or GitHub action occurred.
No risk setting or T0–T2/T7, D-007, demo G1/G2/G3 or stage sign-off changed. No new owner command or
credential is requested. The complete system remains unfinished and must not be deployed.


## Stage 2 — bounded audit-history catalogue and recovered-prefix verification

Added `UstsAuditHistory.mqh` without changing earlier native headers or the scaffold. TFAH1 records
up to 64 consecutive expected events from sequence 1; catalogue generation equals count plus one.
Each new immutable catalogue appends one exact record and cannot rewrite earlier coverage. Exact
loads require trusted supplied identity/generation/floors/provenance; no scan, fallback or unknown-
prefix genesis is inferred. The capacity is a local data bound, not a position or risk-policy limit.

The verifier binds covered history to the queue's acknowledged prefix and reads every historical
independent `.evt` file even when the queue is empty. Exactly one pending head may already be indexed
after an interrupted acknowledgement; it must match the original context/payload. Missing/corrupt/
partial/mismatched records, rollback, overshoot and unknown prefixes refuse. Indexed draining orders
log -> new catalogue -> queue-removal snapshot before acknowledgement, freezes on failure and retains
faults/IDs/proposals/daily facts. At capacity it blocks with no eviction/reset. The older drain remains
unchanged; mandatory integration must prevent callers bypassing the new verification.

[Evidence](../Testing/Stage2AuditHistoryChecks.md): 257 exact-source assertions, 10/10 compiling mutations,
normal completion plus five host process-death/reply-loss windows and independent zlib index bytes.
New-process recovery of an empty queue detects deletion of an old acknowledged log and freezes with
zero acknowledgement. Initial portable sanitizer failure exposed unused uninitialised catalogue
booleans; added explicit production initialisation before copies and reran successfully. A mutation's
test-only indentation was fixed before counting it; compiler failure never counts as detection.
Full regression: 986 offline + 5 unchanged scaffold guards, 13 script checkers and Backend 240 passed,
one existing telemetry dependency warning. Cumulative exact-source assertions **3,300**, mutations
**103/103**. Ephemeral dependencies restored from unchanged requirements after preflight. Frozen
digests 18/18, supplied payloads 3/3 and 25 prior native headers remain exact; no current browser or
MetaEditor evidence is claimed. The empty native type-check handoff has not run.

This is bounded corruption/coverage evidence, not authenticated trust or an unlimited archive.
External trusted generation/context/floor reservation and writer exclusion, archive authentication/
segmentation/retention/backup, mandatory lifecycle integration and native Windows verification remain.
No terminal/account/quote/broker/order/`.ex5`/purchase/deployment/GitHub action occurred. No risk setting,
T0–T2/T7, D-007, demo G1/G2/G3 or stage sign-off changed. Safe source work needs no new owner task or
credential. The complete trading system remains unfinished and must not be deployed.


## Integrated native-source Paper workbench — end-to-end application milestone

Responded to the owner's request to stop shipping isolated helpers by delivering one usable
supplied-fiction application: native-source quote aggregation/features -> decision/risk gates ->
no-send intent lifecycle -> synthetic positions/stops/accounting -> responsive dashboard/control ->
experiment save/hash/replay. See the [delivery and remaining-work report](../Testing/IntegratedPaperChecks.md).
The React UI includes ten instruments, Overview/Intelligence/Journal/Experiments, Off/Paper and context
controls, bounded fault scenarios and mobile selection. FastAPI invokes a fixed UBSan-enabled portable
executable, not a Python trading-engine replacement; anonymous synthetic archives are bounded to 32.

Final verification executed on the delivered source:
- Integrated kernel **64 assertions passed**, **8/8 compiling mutations detected**.
- **44** new API/native/archive tests passed; full Backend suite **284 passed** with two dependency
  deprecation warnings (FastAPI telemetry and Starlette test client).
- Preserved **986** offline unit tests / 23 suites and **5** supplied scaffold static guards passed;
  regression runner now executes **14** script checkers, including the new integration checker.
- React production build passed; **2** new exact-cent input tests, **5** Chromium end-to-end flows and
  earlier frontend **15 + 4** tests passed. Desktop/mobile screenshots inspected. Browser launch
  dependencies were installed only in the ephemeral sandbox. An initial accessible-name locator
  mismatch was corrected with explicit UI aria labels; those failures are not counted as passes.
- Review found reconnect could otherwise permit a stale-mark manual close. Native exit/entry checks
  now require the instrument's fresh experiment timestamp; explicit native/API regression covers
  reconnect-without-a-new-quote. Restart also clears feature display values, not just warmup flags.
- **18/18** frozen deliverable digests passed. All tracked pre-integration native `.mqh` files and the
  scaffold match baseline `35ce822`; three supplied handoff payloads match byte for byte. No frozen
  artifact or prior implementation was replaced.

The live preview runs the current rebuilt kernel, API and frontend with a fresh disposable synthetic
archive. Generated executables/builds/SQLite/screenshots are not committed. Developer reproduction is
Linux-only evidence, not a tested Windows installation or MetaEditor result. No EX5 was generated or
executed. A separate empty native type-check fixture is source only and has not been run in MT5.

This does **not complete the trading product**. Native durable owner/audit/history integration,
trusted context/floor management, qualified multi-timeframe intelligence, verified contract-aware
execution/protection/day handling, authenticated dashboard bridge, packaging and staged validation
remain. Safe implementation work is still available and is not falsely attributed wholly to operator
blockers. Synthetic restart and SQLite experiment replay do not implement durable account recovery.
The 1% fictional sizing goal does not change the 10% individual ceiling; 40% aggregate/70% margin,
40% daily peak drawdown and 16× day-start target remain. No terminal/account/quote collection, broker
order, live funding, purchase, deployment or GitHub push occurred. No T0–T2/T7, D-007, demo G1/G2/G3,
risk approval or stage sign-off changed. No new owner command or credential is requested.


## Durable active Paper workspace — integrated continuity and command delivery

Continued the owner's “finish up” request in the integrated application, not another standalone helper.
The [workspace implementation/report](../Testing/PaperWorkspaceContinuityChecks.md) adds opt-in bounded
SQLite command/head history, native-source replay, commit-before-acknowledgement, expected-revision
compare-and-swap, exact idempotency receipts and process-held writer exclusion. Cold service startup
verifies and commits native restart before serving the workspace: exposure, unresolved IDs/reservations,
day/peak facts and faults survive; Paper request, selection and feature warmup do not. Old-key replay
returns current Off state after recovery, not its old authorising snapshot.

React now uses the durable routes when enabled. It persists the exact pending key/body before POST,
does not auto-resend entry commands on reload, locks conflicting controls after an ambiguous reply,
and offers exact retry or read-only refresh. Stale tabs cannot overwrite newer revisions. Archive
replay is read-only and cannot replace the active workspace. Separate datasets are retained and can
be reopened; journal export verifies the covered history. Browser-held balances are not authority.

Evidence executed on the delivered source:
- **40 workspace tests passed**, covering concurrency/idempotency, corruption/missing rows/source
  mismatch, schema/origin/identity, failed-save rollback, writer exclusion, command/recovery/workspace
  capacity and sticky uncertainty/day/fault/drawdown retention.
- **8/8 executable Python safety mutations detected**; syntax/import failures do not count. Altered
  cold-recovery mode, revision, key matching, head digest, writer lock, capacity, old receipt state and
  rollback all fail their intended semantic test. This checker is in the main regression runner.
- Two actual Linux process-death windows (before commit and after commit/before reply) recover in new
  processes without duplicate exposure or restored Paper. Separately stopped/restarted the real Uvicorn
  preview against the same DB: both an exposed workspace and an unresolved one retained facts, recovered
  Off/deselected and returned current-state duplicate receipts with no second effect.
- Paper JavaScript **10 unit tests**, Chromium **10 end-to-end flows**, responsive production build and
  inspected mobile/desktop screenshots pass. Earlier frontend **15 + 4** tests pass.
- Full regression **986** offline tests / 23 suites, **5** protected scaffold guards, **15** script
  checkers and **324** Backend tests pass; two dependency deprecation warnings remain. The native-source
  baseline still passes **64** assertions and **8/8** compiling mutations.

The host now permits 128 bounded replay actions for 64 user commands plus 64 service recoveries;
stateless public evaluation stays at 64. Archive replay accepts 128 so recovered workspaces remain
exportable/saveable. Budgets are simulation bounds, not new risk settings; at exhaustion history is
retained and further writes refuse. The simulation clock advances only on explicit commands, not
while the browser/service is absent. It is not an autonomous account management service.

Final preservation checks: **18/18** frozen hashes, all **19** tracked baseline native headers, the
protected scaffold and three supplied payloads remain byte-exact against `7969d20`. **592** relative
Markdown file links resolve; `git diff --check` passes.

The current preview uses a new opt-in workspace DB and separate synthetic archive; older archives are
preserved, not migrated or overwritten. Linux flock is mandatory; no Windows fallback/installation or
native MT5 filesystem evidence is claimed. Journal hashes/head in one SQLite DB are not authenticated
anti-rollback, trusted floor/context allocation, or coverage against whole-database replacement. Prior
TFCP1/TFLS1/TFAL1/TFAH1 ownership/audit helpers remain separate from the operational native runtime that
still needs implementation. The full trading product remains unfinished, including qualified
multi-timeframe intelligence, broker-aware execution/protection, production command authentication,
packaging and validation. Safe coding is not wholly blocked on owner-side evidence.

No terminal/account/quote collection, broker order, `.ex5` execution, live funding, purchase, migration,
deployment, GitHub push, risk-setting change or stage sign-off occurred. T0–T2/T7, D-007 and demo G1/G2/G3
are unchanged. No new owner command or credential is requested.


## Native multi-engine research decision path — integrated Paper continuation

Continued the owner's “finish it” directive with actual native-source decision integration rather
than treating persistence as project completion. Added `Intelligence/UstsDecisionPipeline.mqh` without
editing any prior native header or protected scaffold. See the [current source/evidence and gaps](../Testing/NativeDecisionPipelineChecks.md).

The new profile owns bounded completed M1/M3/M5/optional-H1 data, future/duplicate/partial/gap/freshness
refusals, current tick delta/acceleration/rate and completed 1/5/10-second context. M5 structure, M3 setup,
M1 refinement and optional known H1 context choose breakout-continuation, trend-pullback or range-mean-
reversion candidates. Mean/mean-absolute-deviation, true-range, structural stops, hypothetical target
cost context and regime labels are explainable fixed research measurements. No arbitrary score can
override a hard risk veto; no calibrated probability or evidence-backed adaptation is fabricated.

Existing Paper management runs before analysis, independent of selection/mode/entry faults. The new
wrapper only suppresses the old fixture entry evaluator, then calls the unchanged risk/intent/position
path with temporary candidate features. Stops on existing positions never widen; unresolved outcomes
remain reserved/unfilled. Intent/strategy attribution survives restart. Research warmup does not:
restart/gaps clear readiness without re-generating historical bars. Partial runtime minutes are never
promoted as complete, and invalid analysis clears a stale candidate instead of retaining its eligibility.

The host supplies explicitly labelled fictional prior M1 OHLC, aggregated by the native pipeline;
no terminal/account/history read occurs. `decision_profile` is immutable in workspace/experiment
creation. New UI datasets default to research; the earlier six-second baseline remains explicit and
is still the stateless API default. The Intelligence view now has four-frame hierarchy, eight actual
engine panels and per-instrument/strategy outcome attribution; probability is explicitly null.

Review corrected an ATR boundary: six true ranges require seven M5 closes, and the first true range
uses the preceding close outside the six-bar lookback. Dedicated assertions and a compiling mutation
cover that omission; the updated frame requirement is visible in the UI.

Final executed evidence:
- **163 exact native-source assertions passed; 13/13 compiling semantic mutations detected**, covering
  completion/future/stale data, M5/M3/M1/optional-H1, tick/micro gates, gaps, short/long stops, independent
  management, restart without re-seed, unresolved outcomes and shock protection. Compiler failures do
  not count: an initially unused-variable mutation was changed to a compiling semantic inversion.
- **27 new API/profile/workspace/archive tests passed**, including all ten selected instruments, four
  tapes, forming-bar isolation, exact archive replay and attribution retained through service recovery.
- Paper **13 unit tests / 12 Chromium flows** and responsive build pass. New browser cases inspect the
  native engine hierarchy and source-incompatible-workspace handling. Desktop/mobile screenshots were
  inspected. Earlier preview/replay JavaScript **15 + 4** tests pass.
- Full regression **986 offline unit tests / 23 suites, 5 protected scaffold guards, 16 script checkers,
  351 Backend tests passed**; two dependency deprecation warnings remain. The prior native Paper
  **64 assertions / 8 mutations** and workspace **8 mutations** also remain green.
- All **19 prior native headers**, protected scaffold and three supplied payloads remain byte-exact
  against `15ed2d6`; all **18** frozen standalone deliverable hashes remain exact. No pinned fixture
  or older implementation was replaced.

Final relative Markdown file-link check: **600 resolved, zero broken**; whitespace checks pass.
The historical fixture-closure wording in the checklist is explicitly scoped to that batch rather
than falsely claiming the remaining full-system source work is wholly operator-blocked.

The current preview was rebuilt/restarted against the retained workspace database and smoke-tested
with the new native profile. Older source-bound workspaces remain frozen/preserved, not migrated,
rewritten or reset. A startup error now offers an explicitly confirmed separate research dataset;
old browser identity/raw pending bytes are retained in a bounded reference list, never automatically
resent, and no server journal is deleted. This is not an anti-rollback repair or account reset.

This remains **research-only supplied-fiction Paper**, not a completed trading system. Thresholds
are hypotheses, not performance-qualified parameters. Probability calibration, validated scoring/
adaptation/segmentation, production native lifecycle with trusted floors/audit, broker-aware execution/
whole-account protection/day handling, authenticated production native/dashboard bridge, Windows
packaging and staged validation/readiness still need work. Safe source work is not wholly blocked on
the owner. The same 10/40/70%, 40% daily drawdown, 16× target and five-position default remain; the
fictional 1% sizing goal is not the 10% ceiling. No risk setting changed.

No terminal/collector/probe/account read, broker send/order, `.ex5` execution, real funding, purchase,
data migration, deployment or GitHub push occurred. The new empty native type-check fixture is source
only, unrun in MetaEditor/MT5. T0–T2/T7, D-007, demo G1/G2/G3 and all stage sign-offs remain unchanged.
No new owner command or credential is requested.

## Continued implementation — integrated supplied-fiction execution lifecycle

Following the owner's “continue then”, no new operator action was requested. Added the native-source
`UstsPaperExecution.mqh` wrapper and integrated it through the fixed portable host, strict immutable
API/workspace profiles, durable replay and an Execution dashboard, rather than delivering a detached
helper. Existing headers/scaffold were not edited. New browser datasets select lifecycle; old API
defaults and the original five-integer internal protocol remain compatible. Retained source-bound
histories are frozen/preserved; no reset/migration/overwrite/resend occurs.

Implemented pending market/limit/stop requests, separate observed submit/cancel/amend operations,
worst-entry risk/margin/slot reservations, two-child partial fills and fees, cancellation/expiry/
selection/Off/setup invalidation, explicit private-fiction observation of uncertain replies, original
context through restart, bounded rejected-setup retry and parent/child strategy attribution. Unknown
reply never means never sent. Observed overslip is retained exposure and an entry fault. Conflicting/
unapplied reports retain up to 16 exact payloads plus overflow counts and a non-clearable unquantified
hold; they are not claimed fully applied or reconciled. All existing management remains independent
of entry eligibility, with fresh supplied prices mandatory. No risk ceiling or setting changed.

Executed evidence: **137 native assertions; 12/12 compiling semantic mutations; 39 new integration
tests; 390 full Backend tests; 986 offline tests in 23 suites; 5 protected guards; 17 script checkers;
14 Paper JavaScript unit tests; 14 Chromium flows; frontend production build passed.** Two dependency
deprecation warnings remain. Prior native Paper 64/8, decision 163/13 and workspace 8 mutations passed.
The first mobile run exposed fifth-tab overflow; navigation was corrected, then all 14 browser flows
passed. Desktop partial-fill/mobile amendment screenshots were inspected. The full regression command
outlived its first tool wait, continued running, and ultimately wrote OFFLINE_VERIFY PASS; no duplicate
run or partial log was presented as success.

The [execution report](../Testing/NativePaperExecutionChecks.md) records behavior, replay, evidence,
reproduction and remaining scope. This is finite private fiction, not arbitrary broker partial-fill
handling, actual native/account protection/recovery, authenticated production transport or empirical
strategy qualification. Full product and stage sign-offs remain unfinished; permitted source work
remains in addition to operator evidence. T0–T2/T7, D-007 and G1/G2/G3 are unchanged. No terminal read,
probe/collector, broker request/order, `.ex5` execution, real funding, purchase, deployment, migration
or GitHub push occurred. No owner task is needed for the automated tests.

Final delivery verification: all **20 prior `.mqh` files and protected scaffold** byte-exact against
`a0f0a5d`, all **18 frozen deliverable SHA-256 checks passed**, **519 relative README/Documentation
Markdown links resolved / zero broken**, whitespace clean. Rebuilt/restarted the actual preview with
the final execution kernel and the same retained SQLite databases. API smoke confirmed one partial
child plus pending reserve; all four earlier workspaces stayed preserved/frozen. Nothing was migrated,
automatically resent, reset or deleted. The owner can inspect the new Execution view in a separate
supplied dataset, but no test action is required from them.

## Continued implementation — supplied-clock daily-risk and segregated capital facts

The owner requested continued implementation. Added `UstsPaperDay.mqh` and integrated it through
native Paper management/execution, immutable API/workspace profile, durable replay and Daily risk UI.
No existing native header/scaffold was edited. The new opt-in `boundary_replay` begins with an unknown
mid-day start/peak and establishes a baseline only at exact supplied midnight bracketed by continuous
250 ms clock evidence, all-ten fresh marks and reconciled execution/fault-free audit capacity. A proved
boundary requests Off/deselects; manual authorisation and ordinary gates remain mandatory. Restart,
missing quotes/clock, missed midnight, mapping/timestamp conflict and capacity never silently clear
old latches or invent lost peak history. Fresh-mark position management remains independent.

Architecture review confirmed external cash-flow risk treatment is explicitly deferred. Therefore no
rebasing formula from historical reducers was copied or silently approved. Supplied deposit/withdrawal
reports are nonce-deduplicated, segregated and unapplied to cash/equity/peak/target/strategy profit;
reporting latches a persistent policy hold. Restart/midnight cannot approve it. The UI discloses that
this is not complete broker cash-flow/balance reconciliation. All approved 10/40/70%, 40% peak drawdown,
16× target and five-position settings remain unchanged; no emergency flatten procedure was invented.

Executed evidence on final source: **77 exact-source native assertions / 11 compiling semantic
mutations; 37 new API/profile/archive/workspace tests; 427 full Backend tests; 986 offline unit tests
in 23 suites; 5 protected scaffold guards; 18 script checkers; 15 Paper JavaScript unit tests; 14 prior
+ 2 new = 16 Chromium flows; production frontend build passed.** Two dependency warnings remain.
Prior native execution 137/12, research 163/13, core 64/8 and workspace 8 mutations still pass. Initial
new-browser failures were selector errors (accessible combobox/composed paragraph matching), corrected
before the full browser command passed. Separate disposable browser databases preserve the 16-workspace
capacity rather than bypassing or resetting it. Desktop capital-hold/mobile missed-midnight screenshots
were inspected. Full offline regression and browser/build checks passed independently in parallel.

All **21 prior native headers plus protected scaffold** remain byte-exact against `cea15ac`; all
**18 frozen standalone digests passed**. Rebuilt/restarted the actual preview using the final day
kernel and retained SQLite databases. API smoke confirmed unknown-before-boundary, boundary Off/
deselection and capital-hold/no-profit states. All **five** earlier workspaces remained preserved/
frozen. No migration, deletion, silent replacement or old-request resend occurred. The earlier fixed
day remains the default; verified-boundary replay is explicitly selected for a separate dataset.

The [daily-risk report](../Testing/NativePaperDayChecks.md) records exact bounds, reproduction,
evidence and remaining product scope. This does not verify real broker midnight/timezones, native
Windows storage, complete 24-hour account coverage, approved cash-flow treatment, emergency protection
or the full MT5 system. Production native ownership/audit/trusted floors, broker/account/protection,
qualified strategies, authenticated bridge, packaging and staged evidence remain substantial work.
T0–T2/T7, D-007, G1/G2/G3, approvals and stage sign-offs are unchanged. No new owner action is required
for automated tests. No terminal/account/history read, collector/probe, broker send/order, `.ex5`
execution, funding, purchase, migration, deployment or GitHub push occurred.

Final documentation verification: **528 relative README/Documentation Markdown file links resolved,
zero broken; whitespace checks passed**. No source was changed after the final successful full
regression, browser/build and native-kernel smoke checks.

## Continued implementation — operator access connected to the actual Paper application

The owner requested continued work. Implemented an explicit opt-in local Paper operator-access store
and integrated it into the existing FastAPI/workspace/archive/React path, not a detached login mock.
The single locally provisioned operator uses Argon2id passphrase and TOTP challenge; authenticator
secrets are AES-GCM encrypted with a separate owner-only key. Server sessions are cookie-bound,
digest-stored, expiring/revocable and invalidated on service startup. Consumed TOTP steps, budgets and
access history persist. Fixed origin/host/peer, CSRF and bounded inputs gate authenticated mutations.
A stale 120-second verification returns 428 before applying a Paper-enable command. Off with a valid
session and logout remain available when fresh verification/audit admission is unavailable. Audit-full
logout explicitly reports that its extra access row was not retained; no silent truncation or false
logging claim. Existing native protection remains independent of web authentication.

The React access gate checks the server's profile before loading any workspace. Password/challenge/
CSRF stay memory-only and session cookie is HttpOnly. 401 hides controls but preserves browser pending
bytes. Re-login reads durable state without resending a command. A 428 keeps the live snapshot/exact
pending nonce; re-verification sends no command, and explicit retry uses the same payload/revision.
Logout revokes API access, not broker exposure/Paper state or requests already authorized in flight.
No instantaneous cross-database revocation/commit or native command authentication is claimed.

Provisioning has no HTTP endpoint/default credential; the local interactive helper refuses existing
folders, noninteractive/piped input and source-repository locations. Actual owner credentials were not
created/requested in the sandbox. Tests used disposable known fixture identities in temporary private
folders. Windows ACL/storage/recovery are deliberately refused/unvalidated. The public preview remains
explicitly PUBLIC FICTION PREVIEW with no configured real operator, no account or broker controls;
failed secured configuration cannot fall back to public mode.

Executed final evidence: **38 new integration/security tests, 9/9 compiling executable Python security
mutations, 465 full Backend tests, 986 offline tests in 23 suites, 5 protected guards, 19 script
checkers, 21 Paper JavaScript unit tests, 19 Chromium flows (14 prior + 2 day + 3 access), production
build passed**. Two dependency deprecation warnings remain. Existing native day 77/11, execution
137/12, research 163/13, core 64/8 and workspace 8 mutations retained. Browser tests exercised real
native-workspace flows, expiry/re-login, exact-request re-verification and no automatic replay. Desktop
operator-history/mobile refusal screenshots were inspected. Initial tests caught the installed OTP
library's keyword-only enrollment argument; corrected before final full regression. Standard
`cryptography==51.0.1` was pinned/installed for AES-GCM and tested; no custom encryption or security
certification claim. No owner install/task is requested by this developer dependency addition.

All **22 prior native headers plus protected scaffold** remain byte-exact against `7f21568`; all
**18 frozen standalone digests passed**. No native kernel/source changed. Reused the exact day kernel
and same SQLite files in the restarted preview, smoke-verified public-fiction status and unchanged
kernel digest. All **six** datasets were retained: **one compatible** recovered Off/deselected, with
**five** older source-bound datasets still preserved/frozen. No new source freeze, migration, deletion,
replacement or automatic resend was introduced.

The [access report](../Testing/PaperOperatorAccessChecks.md) states limitations: POSIX/single-operator
only; no actual TLS/private-tunnel proof, Windows ACL/key recovery/rotation/backups, recovery codes,
malicious-storage rollback protection, production roles or native authenticated command/telemetry
bridge. Production native lifecycle/protection/recovery/day/cash policy, qualified intelligence,
packaging and staged evidence remain unfinished. No stage/risk/policy change or new operator task;
T0–T2/T7, D-007 and G1/G2/G3 unchanged. No terminal/account read, collector/probe, broker send/order,
`.ex5` execution, real funding, purchase, migration, deployment or GitHub push occurred.

Final delivery checks: **536 relative README/Documentation Markdown links resolved / zero broken**;
whitespace clean. No source changed after the successful final regression/browser build and live
preview smoke. The commit is local; no GitHub update is claimed.

## Continued implementation — fail-closed persistence connected to the working Paper application

The owner requested continuation. Audited the actual workspace/archive path rather than adding a
new disconnected storage mock. Found that runtime SQLite could recreate a missing workspace file;
archive CREATE IF NOT EXISTS could repair a missing table; archive connections were not explicitly
closed and the archive lacked writer exclusion. Neither store had an independent running reference
for already committed registry/inventory state.

Implemented a shared POSIX file lease with retained database descriptor, no-follow regular owned
single-link file checks, unchanged ancestor/writer/database identities and sidecar alias refusals.
Existing ancestors are validated before creating missing child folders. Runtime SQLite uses URI
mode=rw, so disappearance cannot create a blank file. A retained sibling writer witness prevents
cold creation after missing-store loss. First-use files reserve exclusively; original schemas remain
unchanged and are verified exactly with quick check/columns/unique keys/allowed objects/version,
not repaired. Archive now excludes another process writer. Connections/descriptors/leases close on
exit/failure. No native source/kernel change, schema migration or archive eviction occurred.

Both stores compare running committed head/inventory references, advance them only after known commit,
and latch schema/file/registry/unknown-commit failure. Known pre-commit rollback preserves the previous
state without an acknowledgement. 503 never proves an in-flight transaction did not commit. An
archive fault remains independent of a healthy workspace. Login/Off/native protection semantics are
not replaced by these file checks. Cold whole-store rollback/deletion of every witness, malicious
same-owner races/OS compromise and trusted Windows/account backup/restore remain unproved.

Added access-protected GET storage status and a dashboard panel available even without a workspace
snapshot. It reports bounded current file/schema/registry observations, not a backup or full replay.
A workspace fault locks mutations and disables a separate blank dataset; exact pending bytes survive
reload and explicit retry uses the same body. No auto command replay, stateless fallback or repair
endpoint. Browser tests remove/restore real **disposable** files through a loopback-only fixture,
never damage the actual preview. Desktop/mobile failure screenshots were inspected.

Executed **62 new storage tests + one cold-head preservation case; 10/10 compiling/executing storage
mutations; prior workspace 8/8 and access 9/9 retained. Full 528 Backend tests, 986 offline tests in
23 suites, 5 protected scaffold guards, 20 script checkers, 25 Paper JS unit tests, 20 Chromium flows
and production build passed**. Two dependency deprecation warnings remain. Archive process-death
checks prove before/after commit rollback/retention, not power-loss/Windows/broker recovery or archive
save deduplication. A descriptor-count test confirms repeated reads close connections. Prior archive
reopen test now closes the first service to honor writer exclusion; live tamper now returns a latched
503 instead of just a per-record 409. Head-digest mutation detection uses a cold corrupted head and
also verifies no recovery write: the new running floor otherwise masks the older in-process probe.

Initial browser failures were fixture assumptions (a health read before empty-workspace creation and
missing Origin header on destructive test POSTs); fixed tests, not the origin boundary. Further review
caught bad SQLite headers failing before schema validation: that path now latches even if old bytes
are put back. The complete final regression was rerun after the source changes.

All **22 previous native headers plus protected scaffold** remain byte-exact against `8d4fbd4`; all
**18 frozen deliverable digests passed**. Restarted the existing public-fiction preview using the
exact same day kernel and SQLite paths. Smoke retained all **six** workspaces: **one compatible**
recovered Off/deselected, **five** older individually frozen preserved. All **62 pre-restart journal
rows** retain exact entry/digest bytes; only **one normal recovery row** added. Archive (zero saved
records at smoke) remained byte-exact. No source mismatch, migration, reset, replacement or auto-resend.

[Storage continuity report](../Testing/PaperStorageContinuityChecks.md) documents behavior and limits.
Full product remains unfinished: trusted floors, native independent ownership/protection/recovery/day/
cash reconciliation, authenticated native bridge, qualified strategies, Windows packaging/recovery
and staged native/demo evidence remain open. No owner task/credential, risk ceiling/policy/stage
change, terminal/account read, collector/probe, broker send/order, EX5 execution, real funding,
purchase, production deployment or GitHub push. T0–T2/T7, D-007 and G1/G2/G3 unchanged.

Final delivery checks: **546 relative README/Documentation Markdown links resolved / zero broken**;
whitespace clean. No executable source changed after the successful final regression/browser build
and actual-preview smoke. This increment is committed locally; no GitHub update is claimed.

## Native continuation — mandatory recovery-root/history coordinator (partial Stage 2)

Continued from clean local `main` `af9efc9dd67f7a78f040b10be399308faad68dbc`, the actual reviewed
workspace. The two supplied review/continuation attachments and authoritative docs were read first.
The [pre-code contract and resulting evidence](../Testing/Stage2RecoveryOwnerChecks.md) record this
source increment. No previous Paper feature was reapplied, replaced, migrated or extended.

New `UstsRecoveryAuthority.mqh` and `UstsRecoveryOwner.mqh` require an exact independently retained
root, exclusive lease, spent generation/context/ID/checkpoint floors and compare/reserve/commit
readbacks around the existing real snapshot/audit/history adapters. Complete genesis-prefix history
is mandatory through this owner's cold startup, ordinary reads/mutations, drain, backup verification
and explicit pending-pair resolution. No ack/accepted decision before authority commit/readback.
No missing file is reconstructed; fully published pending state may only be explicitly sealed and
then separately cold-opened in a newly spent context. Faults/pending storage/daily locks/unresolved
intents remain retained. Management eligibility remains independent of storage/audit/root/entry mode.

This does **not** finish recovery authority or the full lifecycle: default provider refuses; the
in-memory and separately persisted POSIX providers are **fixtures only**, not authenticated trust.
Approved genesis provisioning, Windows custody, independently retained anti-rollback provenance,
real connected/reconciled proof ownership, position protection, day/cash joining, and arming remain
open. The new source is Off-only and is not invoked by the compile-only EA or Paper application.
Underlying low-level adapters remain available trusted primitives, not globally access-controlled.
Backup verifies an exact current 64-record prefix; segmented archives/custody/restore/retention remain
open. Capacity faults instead of resetting/evicting; no future segment or provenance is fabricated.

Executed **207 new exact-source portable assertions, 17/17 compiling/executing semantic mutations,
15 new-process scenarios (two normal + 13 death/reply-loss windows)**. Full regression: **986 offline
units / 23 suites, 5 protected scaffold guards, 21 script checkers, 528 Backend tests**, plus **25
Paper JavaScript tests**, all exit zero; two dependency deprecations remain. Fresh build and browser
commands each exit **127**, missing `vite` / `playwright` in this snapshot. No dependency installation
or network request and no reuse of historical browser/build passes as new results. Prior tests remain
intact; runner now invokes the new suite. Exact source/semantic mutations use the real `.mqh` chain,
not a Python replacement or an executed `.mq5` probe. Linux process tests are not native/Windows or
power-loss/broker evidence. Report contains precise commands/window outcomes/log paths and limits.

Preserved **22 original native headers**, eight tracked placeholders and protected EA scaffold exact
against `af9efc9`; **18/18 frozen deliverable digests** match. All tracked Backend, Frontend and LocalData
unchanged; actual preview/SQLite data not touched/restarted. No source-control reset or remote push.
Local commit workflow only. Full MT5 system and Stage 2 remain unfinished; no risk/policy/stage/demo
permission or operator task changed. No terminal/account/quote collection, recurring recording,
collector/probe/order/position/pending-order change, login/credential, EX5 execution/attachment,
funding/purchase or deployment. T0–T2/T7, D-007 and G1/G2/G3 remain unchanged.

## Native proof-lifecycle continuation — supplied evidence, not installed authority

Continued clean `809415c1c41d796b8b1b3e26e127ef4e01db869e` with
[a contract written before code and resulting evidence](../Testing/Stage2ProofLifecycleChecks.md).
Extended the same rooted owner, rather than a standalone reducer, with independently supplied exact
root-bound checkpoint/reconciliation/mapping observations, double-read equality and final mandatory
root/history validation. Providers default to refusal and fixtures are not authenticated provenance.
No real provider, trusted clock/freshness, account collection or production protection was supplied.

Added strictly increasing **same-day** checkpoint generations/floors while preserving start/peak/
locks, faults and outstanding intents; day change/capital rebase/rollback/latch clear refuse. Known
unprotected/unresolved exposure blocks readiness but not persistence of safe high-water facts. Added
ephemeral explicit local Off/Paper request/one selection, original native proof/Paper gates, and
no-send entry proposal plus source-revision receipt committed together in the safe Off snapshot.
On/Auto remain disabled. All durable state stays non-authorising; no effective-mode acknowledgement
or broker command. Root faults, observed disconnect/changed evidence, attempts at durable operations,
restart and close revoke intent/selection; corrected observations never automatically request Paper.
Local Off requires no storage/root/evidence IO; management eligibility remains independent.

Evidence: **173 new assertions / 17 compiling and executed semantic mutations; 12 process scenarios
(two normal + ten death/reply-loss)**. Prior **207 owner assertions / 17 mutations** and all previous
history/snapshot/source checks preserved. Fresh full runner: **986 offline units / 23 suites, 5 guards,
22 script checkers, 528 Backend tests** (two existing dependency deprecations); **25 Paper JS tests**.
Build/browser each unavailable **127**, missing vite/playwright; no dependency download or reused
historical passes. Full run approximately 428.5 seconds, no test timeout. Real source chain compiled
through C++17/UBSan; no MetaEditor, Windows custody, power-loss or broker evidence claim.

Only the two headers introduced by `809415c` are extended; the original **22** native headers,
protected non-runnable scaffold and **18** frozen deliverables preserved. Backend/Frontend/LocalData
and actual preview data unchanged, no reset/restart/migration. Updated source guard allowlist and
full runner; existing assertions/mutations not removed. New report records coverage, actual errors,
logs and priority A/C/D limitations. Authenticated providers/genesis/Windows custody, archive segment
ownership/backup/retention, complete runtime/protection/day/cash/bridge and staged qualification
remain open. Full project unfinished, no stage signed off. Local Git only, no push or external
network/dependency request, terminal/account/quote/collector/probe/order/position/pending change,
credential/login, EX5 execution/attachment, funding/purchase, deployment or new operator task.
No risk/mode policy change; T0–T2/T7, D-007 and G1/G2/G3 remain unchanged.

## Rooted immutable archive segments — bounded materialisation, no retention/rollover approval

Continued clean local `8967d25031bcb2385bce527a0afe6b19ffeeff84`; wrote
[archive contract before code and recorded final evidence](../Testing/Stage2ArchiveSegmentsChecks.md).
New `UstsArchiveSegments.mqh` provides bounded TFAS1 groups (16 exact acknowledged records) and TFAC1
catalogue (up to four segments), predecessor links, canonical/shape/context/time/scope/config checks
and immutable non-overwriting readback adapters. Adler-32 is not authentication. The real existing
root owner now reserves/retains exact current/pending catalogue bytes and a spent catalogue floor,
then writes segment/catalogue/unchanged-safe snapshot and commits/readbacks authority before result.
No caller archive payload/provenance boolean; derives only the verified acknowledged prefix.

Every original event plus every segment/current and previous catalogue/genesis is mandatory through
root loading before startup, ordinary acceptance and explicit seal-only pending resolution. There
is no reconstruction/retry/fallback, index reset, segment eviction or deletion. Backup verification
now includes exact catalogue/segments. Management eligibility and local Off remain independent.
Default providers still refuse: production authenticated keys/roots/custody/provisioning/freshness
are not supplied. Root-source contract's archive fields/explicit genesis are required with no legacy
fallback. Test root factories/serializer were explicitly extended; no installed runtime or actual
Paper database/kernel/preview was changed, reset, migrated or restarted.

New exact-source **2,138 assertions / 18 compiling and executed semantic mutations; ten process
scenarios (normal + nine death/reply-loss)**, independent Python zlib segment/catalogue golden bytes.
Prior **207 owner / 17 mutations** and **173 proof / 17 mutations** pass with all assertions retained;
fixture setup now writes the mandatory empty genesis catalogue. Full runner **986 offline units /
23 suites, 5 protected guards, 23 script checkers, 528 Backend tests**, plus **25 JS tests** passed.
Two dependency deprecations remain; build/browser each **127**, missing vite/playwright. No external
request/install or historical-pass substitution. Full runner approximately 506.6s; no timeout.
Original **22** native headers, protected scaffold and **18** frozen deliverables preserved; all
tracked Backend/Frontend/LocalData unchanged. Runtime source uses no new terminal/order/network API.

This is **not** larger-history rollover or year-long archive implementation: the full 64-event
active prefix remains, event 65 cannot be acknowledged, and no deletion permission is granted.
Production authenticated archive/root custody, backup copying/encryption/restore approval, retention,
platform/native evidence, actual position protection/runtime/day/cash/bridge and full strategy/risk
qualification remain open. No stage/complete-product/demo/live claim. No owner task, risk/mode policy,
T0–T2/T7, D-007 or G1/G2/G3 change. No terminal/account/quote collection, collector/probe, order/
position/pending mutation, login/credentials, EX5 execution/attachment, funding/purchase, deployment,
remote push or ZIP/reset. Local commit workflow only; report records commands/failures/limits/logs.

## Exact-root derived backup export — immutable copy, not restore authority

The [backup export report](../Testing/Stage2BackupExportChecks.md) records a bounded source-only derivative
copy under the existing recovery-owner lease. Exact current root/full originals are checked before
and after copy; up to **75 immutable payloads plus a manifest published last** are read back. No
root/floor/lifecycle advance, retry, overwrite, deletion or acknowledgement replay. A fresh one-use
retained-root diagnostic can verify after primary-file loss but stays **non-ready**, writes nothing
and cannot restore or repair files. Default providers still refuse; checksums are not authentication.

Fresh evidence: **868 assertions, 18 compiled/executed semantic mutations, ten process scenarios**,
independent zlib manifest comparison. Prior owner **207/17**, proof **173/17** and archive **2,138/18**
checks/windows freshly pass. Broad runner: **986 offline units / 23 suites, five guards, all 21 EA
scripts passed**, then **exit 1** at Backend collection because `fastapi` is missing. Other Backend
mutation attempts also failed collection; direct pytest **exit 2 / 13 collection errors**, missing
`fastapi`/`pyotp`. **No fresh full-run or Backend-pass claim.** Paper JS **25 passed**; build/browser
**127** (missing Vite/Playwright). No install/network. Historical results below belong to prior runs.

Paper source/data, protected EA and prior tests preserved. Same adapter namespace is **not independent
media, authenticated custody, encryption, restore approval or Windows/power-loss qualification**.
The 64-event limit remains. Production providers, runtime/protection/day/cash/bridge, larger-history
retention and native/stage evidence remain open; complete product/Stage 2 unfinished. No gate/risk
change, terminal/orders/EX5/credentials, new operator action or remote push.

## Independent advisory protection review — not installed position protection

The [protection review report](../Testing/Stage2ProtectionReviewChecks.md) records the next management-plane
source increment. `ReviewProtectionOnly` on the existing recovery owner revokes local Paper intent
and reviews supplied whole-account positions **without root/storage/ready prerequisites**. It reviews
manual/EA/other origins across all ten configured instruments, flags missing/breached/unknown stops,
and suggests only broker-distance-constrained monotone tightening or candidate attachment. A missing
stop stays an emergency-assessment requirement even when attachment is suggested. Failed/changed
second observations clear all suggestions and retain global emergency assessment. Entry stays blocked.

Fresh portable evidence: **340 assertions, 25 compiled/executed mutations and seven fresh-process
checks**. Prior owner **207/17**, proof **173/17**, archive **2,138/18** and backup **868/18** tests/windows
pass. Broad native/offline checks and **25 JS tests** pass; the full runner exits **1** at Backend
collection (`fastapi` missing). Direct Backend pytest exits **2 / 13 collection errors** (`fastapi`/
`pyotp`); Vite/Playwright build/browser each **127**. **No full-run/Backend-pass claim**, no install.

No actual position protection, broker mutation, structural strategy, trusted observation provider,
emergency execution policy, monetary account-risk qualification or operational loop is supplied.
Same source-only owner integration is not an installed EA. Paper source/data, protected EA and old
tests preserved; all native/runtime/stage gates and approved risk settings unchanged. Full product/
Stage 2 remain unfinished. No new owner task, terminal/probe/EX5/order, external request or remote push.

## Joined whole-account safety review — consistent source, no entry or broker authority

The [account safety report](../Testing/Stage2AccountSafetyChecks.md) joins protection review with remaining
stop-risk, total account plus reserved margin, and outstanding slot reservations from **one twice-
read combined observation**. Manual/EA/other and outside-coverage exposure are retained; cancellation
requests and unknown outcomes never release reservations. Conservative supplied cash/tick/cost
bounds are explicit assumptions, not an implemented FX/broker provider. Observed stops, not tighter
suggestions, determine risk. Checked arithmetic and completeness flags prevent unknown/overflow
from appearing as complete zero exposure. Approved **10/40/70%** ceilings and **five slots** unchanged;
ceilings are not targets. Reports **always block entry authority**, even when complete and below limits.

The same recovery owner exposes `ReviewAccountSafetyOnly` independently of root/storage/ready/fault
state, revoking local Paper intent without changing persisted state or feeding the entry-proof
provider. A shared pure protection builder preserves the old review semantics and all its tests.
Fresh evidence: **405 assertions, 32 compiled/executed mutations, eight fresh-process checks**;
prior owner **207/17**, proof **173/17**, archive **2,138/18**, backup **868/18**, protection **340/25**
and their process scenarios pass. **986 offline units / 23 suites, five guards, all 23 EA scripts and
25 JS tests pass.** Full runner **exit 1**, Backend missing `fastapi`; direct Backend **exit 2 / 13
collection errors**, missing `fastapi`/`pyotp`; build/browser **127**, missing Vite/Playwright. No fresh
full-run/Backend-pass claim or dependency install. Earlier results below are historical.

Paper source/data, protected EA and old tests preserved. This is **not installed account enforcement,
authenticated account evidence, actual stop execution, dynamic sizing/correlation or a complete risk
engine**. Day/cash, real providers/conversions, pending reconciliation, independent scheduling,
emergency procedure and native/stage evidence remain open. Full product/Stage 2 unfinished; no gate/
risk change, terminal/order/EX5, new operator task, deployment, credentials or remote push.

## Autonomous continuation — native daily policy core

Owner reiterated autonomous completion rather than stopping after small increments. Existing
approval, network, terminal, order and push restrictions remain unchanged. Added the
[daily policy core](../Testing/Stage2DailySafetyChecks.md), contract before implementation: 452
assertions, 21 compiled/executed mutations, three repeated fresh-process checks. Fresh broad run
passes all 24 EA scripts, 986 offline units and five foundation guards; exits 1 at Backend missing
fastapi. No new dependencies/network, stage sign-off or installed enforcement. Recovery-owner
daily persistence, native providers/rollover and emergency integration remain required work.

## Autonomous continuation — durable native daily owner connection

Integrated [daily policy](../Testing/Stage2DailyOwnerChecks.md) with the existing no-send recovery
owner/root rather than adding a second store. Commit-before-publication now covers computed
peak/latches/checkpoint floor and the queued event; incomplete/changed sources commit a sticky
lifecycle hold. No reset/cash rebasing/bootstrap/provider or broker execution was introduced.
71 assertions, 16 compiled/executed mutation kills, 18 host scenarios pass; fresh broad run passes
986 units, five guards and all 25 EA scripts, then exits 1 at missing Backend fastapi. Original
tests and daily core preserved. No install/network, operator task, terminal/EX5/order, gate/risk
change, remote push or stage sign-off. Production custody, providers, rollover/policy, native
qualification and runtime/emergency integration remain outstanding.

## Autonomous continuation — management-first source cycle

Added a [bounded cycle](../Testing/Stage2ManagementCycleChecks.md) around the existing owner;
report-only management delivery precedes root access/daily/audit persistence. Context mismatch
refuses persistence; sink refusal/unsafe safety report does not suppress daily bookkeeping.
One daily attempt/one conditional audit drain, same-thread reentrancy refusal, no hidden retries
or entry arming. 92 assertions, 15 compiled/executed mutation kills and 30 host scenarios pass.
Fresh broad run passes 986 units, five guards and all 26 EA scripts, then exits 1 at missing
Backend fastapi. All old native source/tests/Paper data preserved. Not installed scheduling,
provider authentication, broker protection, notification or stage sign-off. No install/network,
terminal/EX5/order, operator task, deployment, risk/gate change or remote push.

## Autonomous continuation — bounded native quote ingress

Added [quote ingress](../Testing/Stage2QuoteIngressChecks.md) into the existing tick pipeline:
exact-symbol/context, twice-read batches, contiguous supplied IDs, atomic publication, replay/
idle distinction and retained per-row completion pulses. Same-ms IDs are supplied, not broker
identity proof. 136 assertions, 17 compiled/executed mutation kills and five stateless process
repeats pass. Fresh broad run: 986 units, five guards and all 27 EA scripts pass; exit 1 at missing
Backend fastapi. Original native source/tests/Paper data preserved except runner registration.
No install/network, terminal reader, order/EX5, operator task, risk/gate change or push. Qualified
providers/cursor durability, runtime/strategy integration and real validation remain unfinished.

## Autonomous continuation — ten-feed/management source wiring

Connected the [existing source components](../Testing/Stage2FeedCycleChecks.md): management first,
then one exact-context round-robin quote ingress among ten unique one-shot bindings. Local feed
faults do not starve peers; replay/idle do not create ticks or authority. 275 assertions, 15
compiled/executed mutation kills and five stateless process repeats pass. Fresh broad run passes
986 units, five guards and all 28 EA scripts; exits 1 at missing Backend fastapi. Previous native
source/tests/Paper data preserved except runner registration. Not installed scheduling, provider
trust, durable stream recovery, strategy consumption, broker protection or stage sign-off. No
package/network, terminal/EX5/order, operator task, risk/gate change, deployment or push.

## Autonomous continuation — native completed-bucket feature consumption

Added [explainable measurements](../Testing/Stage2MarketFeaturesChecks.md) behind the existing
management/feed cycle without changing prior headers or Paper decisions. Accepted completion
pulses update bounded per-frame histories; cold/gap exclusion, checked arithmetic, monotone cursor
consumption and historical-only inspection prevent replay/idle/invalid data becoming fresh signals.
123 assertions, 20 compiled/executed mutation kills and five stateless process repeats pass.
Fresh broad run passes 986 units, five guards and all 29 EA scripts; exits 1 at missing Backend
fastapi. Not calibrated strategy selection, durable feature recovery, installed runtime/protection
or native/broker evidence. No package/network, terminal/EX5/order, operator task, risk/gate change,
deployment or push; full system/Stage 2 unfinished.

## Autonomous continuation — native pre-trade entry risk & sizing gate

Added [native pre-trade entry risk & sizing gate](../Testing/Stage2EntryRiskGateChecks.md) behind
the unchanged `UstsMarketFeatureCycle` and `UstsRecoveryOwner`. Management stays unconditional and
first on all ten feeds; entry gating evaluates only the selected instrument using a twice-read
context source, exact integer 10%/40%/70%/5-slot caps, non-rescaled volume-grid flooring,
session/calendar/reliability/spread/stop/cost vetoes, and durable snapshot latch/unresolved checks.
84 assertions, 25 compiled/executed mutation kills, and five stateless process repeats pass. Fresh
broad run passes 986 units, five guards, and all 30 EA scripts; exits 1 at missing Backend `fastapi`.
Permanent `entry_blocked = true` and `live_send_blocked = true`; not calibrated strategy, order
sender, trusted provider, or native/broker evidence. No package/network, terminal/EX5/order,
operator task, risk/gate change, deployment, or push; full system/Stage 2 unfinished.

## Autonomous continuation — native multi-frame context, execution reliability, pending reassessment & strategy health

Added [M1/M3/M5/H1 completed-bar context](../Testing/Stage2MultiFrameContextChecks.md) (53
assertions, 20 mutations) and [execution-quality monitor, no-send pending-order reassessment, and
per-strategy consecutive-loss protection](../Testing/Stage2ExecutionHealthChecks.md) (59 assertions,
26 mutations), preserving all 37 prior native headers byte-identically. Fresh broad run passes 986
units / 23 suites, five guards, and all 32 EA scripts; exits 1 at missing Backend `fastapi`.
Permanent `entry_blocked = true`; no order sender, calibrated strategy, trusted provider, durable
runtime wiring, or native/broker evidence. No package/network, terminal/EX5/order, operator task,
risk/gate change, deployment, or push; full system/Stage 2 unfinished.

## Autonomous continuation — end-to-end native advisory cycle

Added [UstsAdvisoryCycle.mqh](../Testing/Stage2AdvisoryCycleChecks.md) composing all verified
native Stage 2 source subsystems without modifying any of the 40 earlier headers or the protected
EA. 23 assertions, 18 compiled/executed mutations, and five stateless process repeats pass. Fresh
broad run passes 986 units / 23 suites, five guards, and all 33 EA scripts; exits 1 at missing
Backend `fastapi`. All safely implementable offline native source wiring is complete; remaining
items are real external/gated blockers (Windows/MetaEditor, Exness Stage 1 terms/hedging,
authenticated providers, approved rollover/cash/emergency policies, out-of-sample strategy
calibration, and Backend/Frontend dependencies). No push, install, terminal, or order action.

## Autonomous continuation — complete offline Stage 3 native stack (47 headers)

Completed the four remaining safely implementable offline native modules preserving all 41 earlier
native headers and protected `EA/Experts/TickframeFoundation.mq5` (`INIT_FAILED`) byte-identically:
- [Stage3StrategyRegimeChecks.md](../Testing/Stage3StrategyRegimeChecks.md): `UstsRegimeEngine.mqh` + `UstsStrategyEngine.mqh` — 47 assertions, 20 mutations, 5 stateless repeats (`84b5b8d`).
- [Stage3PositionManagerChecks.md](../Testing/Stage3PositionManagerChecks.md): `UstsPositionManager.mqh` — 26 assertions, 18 mutations, 5 stateless repeats (`5f8b97e`).
- [Stage3DynamicSizerChecks.md](../Testing/Stage3DynamicSizerChecks.md): `UstsDynamicSizer.mqh` — 23 assertions, 18 mutations, 5 stateless repeats (`71e68e5`).
- [Stage3TradingEngineChecks.md](../Testing/Stage3TradingEngineChecks.md): `UstsDashboardBridge.mqh` + `UstsTradingEngine.mqh` — 31 assertions, 21 mutations, 5 stateless repeats.
Fresh broad `run_offline_checks.py` run passes **986 units / 23 suites + 5 foundation guards + all 37 EA scripts**, exiting 1 only at Backend missing `fastapi`. Permanently enforces `entry_blocked = true`, `live_send_blocked = true`, `overall_shutdown = false`, `uncalibrated_baseline = true`. Ready for operator-side Windows/MT5 qualification starting at T1. No push, install, terminal, or order action.
