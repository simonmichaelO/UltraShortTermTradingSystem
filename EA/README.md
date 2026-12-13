# MetaTrader 5 Expert Advisor

There is no runnable EA or order path. `Experts/` is reserved for the future chart-attached entry point. `Include/USTS/` namespaces modules to avoid collisions in an eventual MT5 installation. `Tests/` holds offline fixtures and verification tools.

**New Stage 2 foundation helpers:** the supplied-fact account classifier, ten-instrument
selection book and 1/5/10-second supplied-quote pipeline are now implemented with portable
checks and compile-only probes. See [foundation evidence and limitations](../Documentation/Testing/Stage2FoundationChecks.md).
The later [S2-04 recovery/events increment](../Documentation/Testing/Stage2RecoveryAndEventsChecks.md)
adds a supplied-checkpoint validator and a memory-only structured event outbox; durable native
storage and the lifecycle coordinator are still missing.
They are not wired to a terminal and do not implement position protection or order sending.
The [risk arithmetic baseline](../Documentation/Testing/RiskLimitsChecks.md) is also not execution enforcement.
Run all Python/portable-native/Backend regression checks with
`python3.13 -B EA/Tests/run_offline_checks.py` from the repository root (Python test dependencies and g++ required).

The approved first native slice is [offline symbol mapping v0.1](../Documentation/Testing/OfflineSymbolMappingChecks.md). `Include/USTS/Instruments/OfflineSymbolMap.mqh` consumes only explicit synthetic fixture records. `Tests/OfflineSymbolMapping/` contains the check script and the Arena verifier. The operator reported **0 errors, 0 warnings** when compiling the standalone handoff in MetaEditor 5.00 build 6380 on the HP. This was a compile-only check; native runtime is not verified. **Do not run the handoff or attach it to a chart.** No broker data, execution routing or account protection is implemented here.

The target EA now includes BTCUSD and ETHUSD. The separate [ten-symbol mapping v0.2](../Documentation/Testing/OfflineSymbolMappingV2Checks.md) passed 59 portable host checks and its operator-reported HP compile with **0 errors, 0 warnings**. The compiled v0.1 fixture still covers only the original eight. The separate [Python weekend eligibility fixture](../Documentation/Testing/OfflineWeekendEligibilityChecks.md) passed its first synthetic session and minimum-size checks; it is neither native runtime nor broker proof.

The [offline entry-control and paper fixture](../Documentation/Testing/OfflineEntryControlChecks.md) tests manual Off, Auto, both daily stops, a synthetic weekend checkpoint and a separate virtual ledger. It does not add a dashboard command or broker-facing code.

The [no-send safety v0.3 checkpoint](../Documentation/Testing/OfflineNoSendSafetyChecks.md) adds synthetic pending-entry reconciliation, day locks, session boundaries and stressed minimum-volume checks. All 66 portable checks passed. The operator reported **0 errors, 0 warnings** when compiling the standalone v0.3 handoff on the HP. It remains **compile only**; do not run it or repeat the checkpoint.

The [two-intent restart lab](../Documentation/Testing/OfflineRecoveryChecks.md) tests a closed scratch checkpoint, conservative reservations, how a protected fill is counted once, and fresh reconciliation, day verification and arming. It is Python fixture evidence with a separate read-only HTML walkthrough, not native persistence or a dashboard command.

The [offline paper replay](../Documentation/Testing/OfflineShadowReplayChecks.md) reuses the v0.8 fixture signal and sizing primitives. It calculates separate paper outcomes with generated quotes, entry delay and gaps; no live or demo account is used. The [optional exit-delay tests](../Documentation/Testing/OfflineExitDelayChecks.md) distinguish the trigger, the first eligible pricing observation and unresolved simulated exposure. No native paths or risk limits changed.

The [partial-close restart check](../Documentation/Testing/OfflinePartialCloseChecks.md) tests exact deal and fee accounting alongside the remaining open volume, modeled risk and margin. It uses an independent scratch file and fictional proof, not a broker adapter, native checkpoint or command path.

The [Offline Workbench](../Documentation/Testing/OfflineWorkbenchChecks.md) integrates the mock close and verified reservations with integer portfolio cap checks. Holding both sides and an unresolved intent consumes budget even when the selected symbol differs. This is a fixed evidence walkthrough, not a native adapter.

The [mock execution fixture](../Documentation/Testing/OfflineExecutionChecks.md) checks one synthetic market, limit or stop entry at a time, including bid/ask pricing, gaps and partial fills during cancellation. A receipt or expired clock cannot release its working reserve. No integration with MT5, native persistence, broker adapter, or emergency action is included.

The [late-fill recovery fixture](../Documentation/Testing/OfflineEntryHistoryChecks.md) uses a closed scratch journal and separately supplied terminal and history observations for one mock order. Execution time and report arrival are distinct. It preserves the reserve through restart and recalls a disputed withdrawal without rebooking known deals. It does not certify broker history or implement a broker adapter.

The [paired-order account check](../Documentation/Testing/OfflinePairedOrdersChecks.md) tests two separately scoped, opposite mock orders on a shared clock and one scratch journal. It preserves distinct reservations and fees across a separate-process reopen, then requires both terminal histories, a complete account read and an independent equity mark before the hypothetical candidate can fit the fixture review. No candidate is booked, and the fixture does not arm or drive MT5.

The [entry-to-close continuity fixture](../Documentation/Testing/OfflinePositionContinuityChecks.md) derives a close’s position and cost basis from an already reconciled mock entry. The cumulative close history reduces only that position; the other order stays reserved. A shared scratch replay preserves both entries, the close and its fees through restart. No close, stop amendment or entry can be sent.

The [stop-recovery fixture](../Documentation/Testing/OfflineStopRecoveryChecks.md) uses the already reconciled residual as a read-only source. It records proposals, receipts and confirmed stops separately, retains the last verified improvement through restart, and refuses to make it current without fresh scoped evidence. It models remaining costs and has no stop amendment, trailing strategy or order path.

The [stop/close race fixture](../Documentation/Testing/OfflineStopCloseRaceChecks.md) interleaves a stop proposal with a follow-on close on that same residual, with the D-033 and D-034 prefixes read-only and re-verified on every append. Only joined terminal deals reduce open volume; receipts, old-size reads, pre-restart captures and crossed quotes prove nothing, and an old-size proposal never rebinds. It has no order path, trailing strategy or entry evaluation.

The [adaptive trailing fixture](../Documentation/Testing/OfflineTrailingStopChecks.md) is the one slice that generates trailing decisions, and it still sends nothing. It derives suggestions from recorded quotes on that same residual under a fixed validated policy — `clamp(4 + span // 2, 4, 12)` over the last four executable prices with a 2-point churn gate — so trailing state can never be supplied. A suggestion only becomes a proposal, which still needs the D-034 verification (complete current snapshot, matching applied ID, separately observed same-second quote) to move the confirmed stop. A confirmed high-water stop is never widened, a restart keeps the pending trail and the recorded path but no freshness, and locked modeled profit is reported as a lock rather than credited against other risk. It has no order path, no stop amendment and no entry evaluation.

The [two-position trailing fixture](../Documentation/Testing/OfflineMultiTrailChecks.md) widens that rule to two proved residuals under one shared account/equity proof, with both parent prefixes still read-only and re-verified on every append. Both cost bases are derived from the attested position book, never supplied, and the second is cross-checked against its entry deal before it may model anything. The anchor is sealed before the rule derives anything, so no account-wide request ID can be burned before the journal exists; afterwards a supplied proposal is refused. One quote serves both legs on opposite executable sides, the consolidated whole-account read must name both confirmed stops and waits while either leg holds an unresolved proposal, and the equity mark counts only after the account joins. Each leg's modeled loss is floored at zero before the account total is summed, so a locked gain on one leg is reported as a lock and never credited against the other's risk, margin or cash; a crossing on either leg infers no fill on either. It has no order path, no stop amendment and no entry evaluation.

The [residual scope fixture](../Documentation/Testing/OfflineResidualScopeChecks.md) models the twelve degraded conditions the gates, the sizing arithmetic, the floating figures and the specification evidence all assume, and it sends nothing. `ResidualBook` replays 105 supplied facts over one fictional trading week across sixteen fact families — clock pair, mode, authorisation, restart, reconciliation, pending, pending outcome, acknowledgement, reachability, position, stop, partial close, trail, hedge unwind, size grid and entry question — and ends armed in paper mode on arming context 2 with two protected tickets and nothing outstanding. It derives a skew as `server − local` rather than copying one, holds the tolerance inclusive at its own two-second edge, keeps `off` outranking a later `paper`, treats an authorisation as scoped and withdrawable, makes an authorised restart advance the arming context by exactly one and spend the proofs it inherited, accepts reconciliation as the only path back to armed and only when it agrees with the book, leaves a lost pending outcome and a lost acknowledgement unsettled, turns entries off while management stays on when the broker is unreachable, counts an unstopped position as unprotected so it vetoes every new entry, lets a stop only tighten, refuses a residual below its inclusive minimum or off its step rather than rounding or snapping it, freezes the trailing rule once its allowance is spent, refuses a non-zero hedge credit as netting, observes a size grid once and refuses a disputed re-read, and answers an entry question with only the first of eleven reasons in one fixed order. 123 tests, 101/101 mutations caught, a tamper-sealed journal of 106 rows and 94 proof rows that a separate process reproduces exactly. No clock is measured, no terminal is read, no instrument is priced, no order is placed and nothing is sent.

The [floating target fixture](../Documentation/Testing/OfflineFloatingTargetChecks.md) models the running figures the sizing and specification slices read, and it sends nothing. `FloatingBook` replays 62 supplied facts over one fictional **$100.00** account day: a day start proved rather than derived and never restated; a daily target accepted only as an equivalence (`target * 100 == day_start * 160`) compared as a cross-product; a candidate cost judged at a supplied stress multiplier inside 5 % of marked equity, inclusive at its own cent and re-read after every paid cost; floating profit derived from the supplied entry, side, volume and mark, floored to whole cents and refused rather than rounded; a mark outside its 3 s window or dated in the future recording nothing; a latch that is inclusive, fires once, turns new entries off while management stays on, never unlatches on a dip and is cleared only by a day roll that charges each open position its supplied swap; and six blocking reasons answered in one fixed order, so a latched day refuses even a malformed entry under `target_reached`. Every refusal names its own reason and subject in plain words, and the 24 refusals, the 32 adopted facts and the 37 counters reconcile.

The [symbol specification fixture](../Documentation/Testing/OfflineSymbolSpecificationChecks.md) models the evidence any eligibility answer rests on, and it sends nothing. `SpecificationBook` replays 138 supplied readings over the ten canonical exact names compared with no case folding or suffix guessing: a server offset measured from a paired timestamp whose advertised figure can only dispute and withdraw the derived weekday, Calendar agreement that a disagreement clears, seven specification fields per instrument kept apart as observed, advertised, absent, unavailable or never read with none defaulted, quote and trade sessions per symbol and weekday with no global switch, maintenance windows and observed closures as their own market states, a broker-server midnight as the only daily-state advance with swap rollovers, reopenings and advertised midnights refused under their own names, and the retail hedging mode plus opposite-position permission the scope gate demands. Malformed, stale and future-dated readings record nothing; everything else is recorded exactly as read and then blocks, and every refusal names its own reason and subject.

The [micro-account sizing fixture](../Documentation/Testing/OfflineMicroAccountSizingChecks.md) models the sizing arithmetic those gates protect, and it sends nothing. `SizingBook` walks one synthetic $10.00 account over 76 supplied observations and reads all four caps as **cross-products** — `amount * 100 > equity * percent` — so $1.00 of single-entry risk, $4.00 aggregate, $7.00 projected margin and $3.00 correlated group risk are each inclusive at their own edge and refused one cent over, with no budget ever rounded to a whole cent before the comparison. A wanted volume floors to its grid step and the *floored* volume is what the caps then judge; below the minimum is `below_minimum_volume` and above it is `above_maximum_volume`, so an unsafe lot is never rounded up and an oversized one never clamped. Candidate costs are supplied as whole cents and are never re-scaled, halved, defaulted or derived from a price, stop, spread or leverage. Carried account-level risk counts against the aggregate cap, the margin cap and its own correlation group but is never closable and never appears as a position, and an over-sized release is refused rather than clamped. A deposit outside `USD` is refused as `deposit_currency_not_converted` and counted separately from an invalid amount, because the fixture has no FX rate to guess one with; a withdrawal that would empty the account is refused. Every capital movement re-derives all four caps, and when a mark shrinks equity below an open position's risk the position is named in `over_cap`, counted once, and left exactly as it is — never closed, re-sized or margin-called. A refused candidate changes nothing, `fits + refused == candidates` always reconciles, the review contains no price, stop, leverage, ticket or broker word, and the journal re-opens in a fresh process only if its digests, its vocabulary and its replayed review all still agree.

The [command-channel fixture](../Documentation/Testing/OfflineCommandChannelChecks.md) models the control path into that reducer rather than the reducer's own state, and it sends nothing. `ChannelBook` walks one bounded local mailbox week over 72 supplied observations and validates every signed command in one fixed order — schema and version, kind, shape, account scope, environment scope, arming context, HMAC-SHA256 signature, not-yet-valid, expiry, replayed sequence, out-of-order sequence, reused nonce, hard limits — so each of the 25 refusals names exactly one reason. Sequence numbers and nonces are consumed only after every one of those checks, which is what makes a refused command unable to wedge the next honest one, and a gap is counted rather than filled in. Re-enabling trading needs fresh authorisation, a current heartbeat and an open mailbox simultaneously; `disarm`, `shadow`, `manage_only`, `emergency_stop`, `close_position`, `amend_stop`, `config_update` and `heartbeat_ack` need none of them, so a broken dashboard can never trap exposure already on the book. No command can move the caps. A restart bumps the arming context, closes the mailbox and returns the week to recovery, so a command signed for the old context is superseded even with a valid signature; a symbol switch is receipted as pending and lands on disarmed whether reconciliation confirms or denies it; and alert sinks are outputs, never preconditions. Requested and acknowledged stay two separate fields, and the journal re-opens in a fresh process only if its digests, its vocabulary and its replayed review all still agree.

The [account-protection fixture](../Documentation/Testing/OfflineAccountProtectionChecks.md) subclasses that reducer unchanged and adds five supplied fact families for the conditions a clean session never shows. A capital movement re-bases day-start equity, the target, the peak and equity by the same signed amount, so a deposit is never strategy profit and a withdrawal is never strategy loss, and the drawdown floor is then measured against the re-based peak. A day start must be proved by a snapshot rather than derived, and a proved roll returns the day to the supplied base and waits for its own snapshot. A restart drops arming and every freshness but keeps the records and the latches; across midnight it also leaves the day unproved, so there is no early drawdown reset. An install never trades on its own, and only a proved arming clears the suppression — the arming review itself is deliberately not suppressed, or it could never be lifted. Protection gates are stripped from the exit and stop-amendment intents, so none of this traps the position already on the book.

The [safety-gate fixture](../Documentation/Testing/OfflineSafetyGatesChecks.md) is the slice that decides whether anything may be evaluated at all, and it sends nothing. One reducer walks six fictional server days over a supplied session table and answers a single question per step, naming every closed gate: session mode (the stricter of the table and the feed always wins, and a disagreement is reported), clock soundness (a rollback, a leap or a non-integer second disarms the week until a monotonic resync), the arming permission, the config bundle, the audit trail, the daily drawdown and target latches, digest-bound backup/restore and fixed caps. An exit is deliberately judged on a shorter list than an entry, so a latch, a missing audit row or a revoked permission stops new risk without trapping the position already on the book. Every fact is supplied fiction: no broker session, specification, clock or account capability is verified.

[Offline symbol and lot-size checks](../Documentation/Testing/OfflineSymbolSizingChecks.md) in `Tests/OfflineSymbolSizing/` remain synthetic Python reference tests only. Their sizing logic and risk limits are unchanged and have not been ported in this slice.


## Compile-only foundation handoff

`Experts/TickframeFoundation.mq5` is a minimal Stage 2 compile-only scaffold prepared in the 2026-12-12 sandbox handoff. It intentionally refuses to load (`INIT_FAILED`) and contains no broker/account reads, quote collection, network requests, order sending or position changes. It is not a runnable EA.

Its Python static guard is in `Tests/Stage2Foundation/`. That guard is not a MetaEditor compile. Follow `Documentation/Installation/OperatorEvidenceTasks.md`: T0-T2 must land before T7 is issued. Never attach or execute the compiled `.ex5`.


## Checkpoint storage adapter source

The [native storage adapter and fault tests](../Documentation/Testing/Stage2CheckpointStoreChecks.md)
add generation-specific local save/load source and separate mock/host-file tests. This adapter is
not wired to any EA. Readback checks are not Windows/MT5 durability, power-loss or latency proof.
The compile-only foundation and operator gates remain unchanged; never attach or run its `.ex5`.


## No-send intents and local lifecycle

The [S2-05 source/evidence](../Documentation/Testing/Stage2IntentLifecycleChecks.md) adds a bounded
in-memory proposal ledger and Paper-only proposal coordinator. Receipts are not settlements; storage
faults block candidacy; restarts retain unresolved records and withdraw proofs. On/Auto remain
unavailable for entries. Management eligibility remains independent, but no position-protection loop
or actual broker action is implemented. Explicit saved snapshots are added separately below.


## Lifecycle snapshots and cold restore

The [TFLS1 source/evidence](../Documentation/Testing/Stage2LifecycleSnapshotChecks.md) adds a separately
versioned complete retained-state snapshot and exact-generation file adapter. Separate host processes
prove explicit save/load/cold restore while starting Off, deselected, disconnected and unverified.
It is not wired into an EA and does not make every lifecycle transition durable. Trusted floor/context
ownership, commit-before-ack integration, an independent audit writer and Windows/MT5 storage evidence
remain outstanding. The supplied non-runnable scaffold and every operator/order gate are unchanged.


## Off-only persistence owner

The [limited commit-before-publication owner](../Documentation/Testing/Stage2DurableLifecycleChecks.md)
wraps management proposal bookkeeping, receipts, simulated outcomes and audit queue/rebind changes.
It saves before publishing successful decisions, freezes on I/O ambiguity and refuses entry proposals.
Separate-process death/reply-loss tests do not establish Windows/MT5 or power-loss durability. No EA
invokes it. Trusted generation/context/floor allocation, independent audit logging and full native
lifecycle integration remain open. No mode/arming interface or change to operator gates is added.


## Independent audit records and batch handoff

The [TFAL1 audit writer/drain](../Documentation/Testing/Stage2DurableAuditChecks.md) logs the exact
oldest pending event before committing its queue removal. Partial/conflicting records refuse;
matching complete records are verified idempotently after an ambiguous acknowledgement. No faults,
IDs or authorisation are reset. This remains source-only and is not a complete historical audit index.
The [completion handoff](../Documentation/Testing/CompletionHandoff.md) separates finished offline
work from remaining recovery ownership, audit completeness, native integration and operator evidence.
The complete trading system is not finished or safe to deploy; no order/probe gate changed.


## Bounded acknowledged audit history

The [TFAH1 catalogue/verifier](../Documentation/Testing/Stage2AuditHistoryChecks.md) covers up to 64
consecutive event sequences from genesis. It checks the full expected independent files even after
the FIFO is empty; indexed draining saves log, catalogue then queue. Unknown prehistory, partials,
missing/conflicting records and capacity exhaustion refuse with no eviction/reset. This is source-only;
no EA invokes it and older lower-level APIs remain unchanged. External trusted provenance/floors,
authenticated roots, archive segmentation and native storage/integration still need implementation
or evidence. No operator, risk or order gate is changed.
