# System architecture — Stage 1 design

**Joined account safety source:** [contract and evidence](../Testing/Stage2AccountSafetyChecks.md).
A single bounded combined observation now feeds the shared protection builder and gross remaining-
stop-risk/account-margin/pending-slot review. Exact second combined read is required; suggestions
never reduce observed risk, cancellations never release reservations, unknown/overflow totals remain
incomplete. Recovery owner exposes this without root/storage/ready prerequisites; entry always stays
blocked. Supplied cash/tick/cost bounds are not an authenticated monetary provider. No installed
scheduler, order sender, real risk enforcement or stage sign-off; EA and Paper source/data preserved.

**Independent management review source:** [contract and evidence](../Testing/Stage2ProtectionReviewChecks.md).
The existing recovery owner now exposes advisory position review independently of ready/root/storage
state. It cancels local Paper intent; observes and rechecks an exact bounded whole-account snapshot;
retains every exposure; and derives monotone stop suggestions/emergency assessment per row. It sends
nothing, never confirms protection or grants readiness, and installs no loop/EA/provider. Actual stop
establishment, emergency execution, qualified structural candidates, account-risk integration and
trusted native observations remain required. Paper source/data and approval gates are unchanged.

**Bounded derived backup source update:** [contract and evidence](../Testing/Stage2BackupExportChecks.md).
The recovery owner exports exact-root-derived immutable payloads under its existing exclusive lease,
with full originals/root rechecks and manifest-last completion. No authority/floor/lifecycle advance.
One-use retained-root diagnostics can inspect without primaries but never become ready or write a
restore. Same adapter namespace is not independent media or authenticated custody. Default providers
refuse; real providers/Windows/restore/runtime/protection and stage qualification remain open.
Fresh native tests pass; Backend/build/browser are dependency-blocked, not a full regression pass.

**Status:** architecture reference; partial implementations are identified below. No operational/native/broker stage is signed off. See the [master specification](../MasterSpecification.md) for requirements and the [project record](../Decisions/ProjectRecord.md) for decisions, status and approvals. A [web preview](../../Frontend/README.md) uses prewritten fixtures and [read-only web status and sample-delivery APIs](../../Backend/README.md). The separate [Access Lab](../../Backend/AuthLab.md) tests password hashing, TOTP and sessions using synthetic, temporary identities only. A [separate local SQLite exercise](../Testing/SQLiteStorageChecks.md) saves only synthetic snapshots and has no web endpoint; the [Sample History preview](../Testing/SampleHistoryChecks.md) serves an independently verified copy read-only. The opt-in [Local Workspace](../Testing/LocalWorkspaceChecks.md) serves the dashboard and the same read API on one loopback origin. It reuses the existing synthetic DB; it does not replace the standalone previews. No production user store, EA, broker data, operational database or command protocol is implemented.


**Implemented offline slice:** [Offline Replay v0.8](../Testing/OfflineReplayChecks.md) computes reproducible synthetic results in `Backend/app/replay/`, outside all MT5 pathways. It has one open position per run and a bounded local-only SQLite archive. The separate stateless Arena profile has no storage route. That offline qualification is not the native EA architecture described below.

**Native foundation implementation (partial):** supplied account/instrument/quote helpers and
[supplied-checkpoint recovery + an in-memory event outbox](../Testing/Stage2RecoveryAndEventsChecks.md)
now have portable source tests. They do not implement native disk persistence, a chart-attached
EA, independent position protection or the operational command path described in this design.

## Root-owned archive materialisation — four fixed segments, no active rollover

[Archive segment source/evidence](../Testing/Stage2ArchiveSegmentsChecks.md) now adds TFAS1 immutable
16-event groups and a TFAC1 catalogue to the same rooted owner. Exact current/reserved catalogue
payloads and spent floor are in the independent authority contract. Reserve/readback precedes segment
→ catalogue → unchanged-state snapshot; full original history plus **all** segments/catalogue prefixes
are verified before authority commit/readback and output. Missing/partial/altered archive objects
block ordinary recovery/acceptance, including empty queues. Backup checks exact segments/catalogue
as well; Off cancellation and management eligibility stay independent. No repair/delete/eviction.

These are corruption/link checks plus an **independent authenticated-provider dependency**, not an
implemented authenticated root service. Default authority/evidence providers refuse. Explicit genesis
is mandatory; no legacy fallback or production migration. The active 64-event genesis index/original
files remain required; this materialisation does not allow event 65, active-history rollover, year-long
retention, backup encryption/copy/restore or custody approval. Native/runtime/platform integration
remains absent. No EA or actual Paper source/data is changed by the new contract.

## Proof-bound native source lifecycle — ephemeral Paper, durable Off

The [proof-lifecycle continuation](../Testing/Stage2ProofLifecycleChecks.md) extends that same rooted
owner with exact-root-bound supplied evidence, strictly monotonic same-day checkpoint advancement
and a non-sending Paper proposal path. It uses the original native reconciliation/mapping/Paper gates
on a **temporary** view; only proposal ledger + source-revision receipt are persisted through the
reserved transaction. No ephemeral mode/mapping/connection/reconciliation proof is saved. Off/Paper
are local requests only, On/Auto refuse, and mutations/faults/restart revoke intent/selection. Off
cancellation requires no storage/evidence IO; management eligibility stays independent. Every accepted
proof/proposal requires double evidence reads and final full root/history validation.

The evidence interface defaults to refusal. Booleans in fixtures are supplied facts, not authenticated
provenance. Actual root/evidence provider, clock/freshness qualification, broker-day/cash/protection/
execution ownership and larger-history rollover/archive custody remain unimplemented. This does not connect the EA or
modify the working Paper app, implement the full entry-risk engine or sign off native stages.

## Implemented native recovery transaction boundary — not installed production authority

[The recovery owner source/report](../Testing/Stage2RecoveryOwnerChecks.md) now joins the existing
Off-only snapshot/queue/audit/history adapters under one private bounded coordinator. Exact
independently retained root → full local prefix verification → durable reservation/readback →
local files (event → index → queue-removal snapshot for drain) → full exact verification → authority
commit/readback → accepted output. Every ordinary owner operation rechecks history even with an
empty queue. An explicitly resolved fully published pending pair is sealed-only, never a ready
owner or replayed acknowledgement; a separate restart spends a new context. No local repair/fallback.

The authority interface defaults to refusal. Fixture implementations are **not authenticated
provenance**; actual independently retained provider, genesis/custody/Windows lease/atomicity and
anti-rollback qualification are missing. No source is called by the EA or working Paper application.
The old trusted low-level primitives are unchanged and not made globally inaccessible. The new
owner has no generic state setter or effective-mode/live-arming API; its newer local Paper request
is ephemeral as described above. Management eligibility remains independent;
actual protection/reconciliation/lifecycle proof ownership is still unimplemented. Exact current
backup-prefix verification confers no deletion/restore authority; the 64-event bound freezes rather
than evicts/resets. Authenticated segment chaining, rollover, retention and backup custody remain open.

## Ownership of decisions

| Component | Owns | Does not own |
|---|---|---|
| Windows MT5 + native MQL5 EA | Ten account-scoped instrument feeds, local signals and shadow trades, all broker actions, whole-account entry protection, per-position management and recovery. | Browser authentication or remote reporting. |
| Python / FastAPI local service | Authenticated dashboard API, validated control requests, message bridge, SQLite and analytics, Telegram delivery and audit. | Trading credentials, decision deadlines or broker orders. |
| React / Vite dashboard | Monitoring, configuration requests, explicit authorisation, alerts and analytics. | Direct orders or a guarantee of protection while unreachable. |
| Broker | Actual orders, deals and confirmed server-side SL/TP where supported. | EA trailing/logic, same-price fills or reconstruction of a missed equity peak. |

The broker adapter holds feed mapping, contract and execution constraints, margin and calendar integration. Strategies depend on shared features and capabilities, not on the string `Exness`. Windows is the first deployment; remote access and PostgreSQL are later options, not Stage 1 dependencies.

## Market, signal and order path

1. **Ingest:** One execution owner per account. Map the ten configured symbols with exact, unique account-scoped bindings; market-closed is a session state, not a missing mapping. `OnTick` only fires for the attached chart and events can coalesce; use bounded, per-symbol reads from the terminal tick buffer and timestamp-aware cursors, including ties. Track observed gaps and stale quotes; do not assert capture of every upstream tick. Warm up without blocking order management, then build in-memory 1/5/10-second aggregates with empty intervals marked. Compute M5 structure, M3 setup, M1 refinement and optional H1 context without leaking future bar data. See [OnTick](https://www.mql5.com/en/docs/event_handlers/ontick) and [CopyTicks](https://www.mql5.com/en/docs/series/copyticks).
2. **Evaluate:** Independently test tick, momentum, volatility, statistical, structure, execution, strategy-performance and regime engines. A candidate carries its strategy, intended side, invalidation price, estimated available move, expected cost and decision version. Hard gates veto any rank or score. Start with transparent rules and statistically testable baselines. Adapt only within offline-validated bounds, with logged changes, sufficient sample size, shadow validation and rollback. No online AI API. Broker-facing ML is optional and held until terms and results justify it.
3. **Check and execute:** Require retail hedging mode and opposite-position permission. Validate the full ten-symbol mapping, then check the selected instrument’s trade mode, session and quote freshness, daily state, measured execution conditions, account-wide risk and projected margin. Use executable bid/ask and account-currency calculations, with commission, funding where relevant, and slippage buffers; do not double-count spread if using executable prices. Round volume down to the broker grid. Reject below-minimum volume; never shrink a valid structural stop to force an entry. Check volume steps, partial-fill and residual volume, tick size, stop/freeze levels, session, expiry and filling modes. Select market/limit/stop based on measured behaviour and broker capability. Reconcile order, deal and position as distinct records. Acknowledged submission is not a fill. Record request IDs, stage, outcome and all rejection codes; never blindly retry an ambiguous submission.
4. **Protect and exit:** Prefer a broker-side stop in the initial request and verify the actual position has valid protection. No unverified unprotected entry path. Strategy-specific exits and partial closes consider invalidation, momentum, costs, net profit and remaining opportunity. For every ticket, improve or preserve its protective stop, never widen it. Account for both sides of the trade and costs when computing effective break-even, without promising a zero-loss fill. Manual positions on the configured instruments enter management and risk calculations and have distinct attribution. For a manual trade without a stop, attempt protection when possible, alert and follow the approved emergency policy if it cannot be protected. Other exposure still counts for account-level risk; management permission does not extend to unrelated trades by implication.

## Live modes and control requests

- Disabled new entries, shadow, armed, managing-only, emergency and recovery are distinct conditions. **Dashboard Off** means no new entries; it does not turn off EA position management. MT5's own Algo Trading switch also disables EA-driven protective modifications and closes. Once an approved EA manages positions, the dashboard's Off/emergency controls and native EA fallback must not be confused with that terminal switch. During Stage 1, leave Algo Trading off because there is no EA to manage anything.
- One instrument can generate new EA entries; scopes for managing positions and assessing exposure are broader. On a switch, disarm old entries, request cancellation of old EA-owned entry orders, and reconcile pending/in-flight broker orders before arming the new instrument. Show **switch pending** until confirmed. A pending server order can race cancellation or trigger during an outage. Use protective stops and broker-held expiry if proven, reserve risk for pending/in-flight entries, and handle race fills as existing positions; never represent an unconfirmed switch as applied. For symbols without safe expiry/cancel behaviour, the affected pending route is not eligible.
- Stops/slippage: broker-confirmed protections can work after disconnection, but gaps, market closures, broker constraints or outages may delay actions or cause fills beyond modeled losses. A stop is not a guarantee of execution at the stop price. The requested maximum slippage is an entry/reliability gate and post-fill breach threshold where the venue cannot enforce a bound. If a strategy requires a guaranteed entry price bound, it cannot use an order route that has no enforceable bound. Slippage does not justify ignoring protective exits.
- Do not silently carry authorisation across EA/terminal restart. Reconcile from broker state plus durable account-scoped checkpoints; recover known stops, trailing ownership, pending orders, deals, equity and loss latches. Require fresh manual authorisation for new entries. Provide native monitoring/entry-pause access even without the dashboard. If MT5 or the broker link is down, the EA cannot send amendments, cancellations or closes. UI shows last heartbeat, snapshot age and command acknowledgement; it must not report “stopped/flat” merely because an operator clicked a button.

### Operator entry switch and paper ledger

D-022 defines **Off / Paper** as a request to pause new entries while maintaining position protection independently. **On / Auto** requests fresh arming for the selected instrument; the EA validates it and may refuse it. Display operator intent, acknowledged effective state, and blocking reason separately. An automatically locked daily target or drawdown stays locked even if the account moves back inside the threshold. An ordinary On request is not a configuration change and cannot reset any latch. A verified new broker day clears day-specific state, not the need for reconciliation and fresh manual arming after recovery. Keep account risk observation and management independent of manual entry enablement. Use only the approved emergency policy for any forced exits; ordinary Off is not an emergency flatten.

When no live entry is taken, evaluate valid opportunities for a **Paper / Simulated** ledger if permitted, healthy inputs are available. Use the same selected instrument and strategy rules for the comparable baseline. Apply deterministic cost/latency assumptions, distinguish live vetoes from paper outcomes, and retain losers, winners, rejections and gaps. Keep its virtual balance, drawdown, stops, reset state and accounting separate from both broker demo and broker live. Never turn a paper result into a live mark, order request or authorisation. No feed means a reported gap, not a made-up result. The first [offline recovery and ledger fixture](../Testing/OfflineEntryControlChecks.md) tests these boundaries. The [offline shadow replay](../Testing/OfflineShadowReplayChecks.md) computes paper outcomes from generated bid/ask quotes, with an independently computed account-control trace joined only for reporting. Neither adds a dashboard command or native runtime. The [exit-delay stress fixture](../Testing/OfflineExitDelayChecks.md) distinguishes observed stop triggers from modeled pricing and keeps unresolved paper exposure during missing quotes, without a live stop or emergency policy.

The [partial-close recovery fixture](../Testing/OfflinePartialCloseChecks.md) is independent of paper replay and account control. A joined position and immutable mock deal history account for the executed slice, while the open slice retains its volume and modeled exposure. A terminal close request is not evidence of a flat position. The scratch-file restart restores those facts together, not proof freshness, broker protection or authority to enter.

The separate [mock execution lab](../Testing/OfflineExecutionChecks.md) tests the entry side for one synthetic intent. It distinguishes a receipt, an eligible executable-side quote, a matched protected deal, and a terminal record that accounts for all filled and withdrawn steps. A cancel receipt or expiry does not release a reserve. Verified withdrawal removes only the unfilled remainder, not a position already on the book. The fixture uses ordered evidence, not asynchronous broker history, and does not define a retry, emergency action, transport or native runtime.

The [late-fill recovery lab](../Testing/OfflineEntryHistoryChecks.md) extends this offline evidence in a separate single-intent journal. Join delayed reports to their original recorded price and protection, then compare the terminal claim to a complete, current history and position read. Reopening preserves accounting but resets proof freshness. A late contradiction can restore the reserve without erasing a confirmed fill or fee. There is no automatic dispute resolution. The scratch journal does not establish native persistence, broker history coverage or the account-wide readiness gate.

The [paired-order lab](../Testing/OfflinePairedOrdersChecks.md) reuses the single-order join on two predeclared opposite EURUSD orders. Scope evidence independently and keep both modeled exposures in one account projection. A terminal outcome for one order cannot free the other. A complete account read checks both outcomes plus the other fixture positions; matching both histories alone, or fitting the caps, is not a complete account read. Equity and the day latch are separate from the cash/fee ledger. One bounded scratch replay restores both orders, but every proof must become current again. This read-only fixture grants no arming or entry authorisation and does not establish native or broker recovery.

The [position continuity lab](../Testing/OfflinePositionContinuityChecks.md) derives one close from the first order’s joined protected fill rather than a second position seed. Keep cumulative entry fills distinct from the open residual, and reconcile immutable close deals with that residual before reducing its modeled risk. The other order’s reserve is independent. Keeping costs and cash on the journal does not mark equity, and verifying quantities without the remaining stop does not permit a candidate. This is a bounded fixture for observed facts, with no inference of a broker close, stop change or authority to act.

The [stop-recovery lab](../Testing/OfflineStopRecoveryChecks.md) binds one protected residual to the verified position prefix. A recorded proposal or receipt cannot move the verified stop. Match a separate current read to the ticket, size, applied ID and executable quote; never replace the confirmed stop with a wider report. A missing, crossed or contradictory stop leaves exposure and booked accounting in place with a review veto. Model fees and a buffer for the open residual, not as a realized exit. Reopen with historical protection and pending facts, not current proof or authority. This does not implement trailing signals, live stop amendments, stop/close race handling or emergency behavior.

### Weekend eligibility and recovery

BTCUSD and ETHUSD are the planned crypto CFD additions. Use verified per-symbol quote sessions, trade sessions and permissions, not a global weekday switch or a presumed 24/7 feed. Only the user-selected instrument can pass the new-entry gate. Block new entries on maintenance, close-only, quote-only, stale quotes, unverified sessions or any other existing veto, including calendar health. A correctly closed, unexposed FX/gold symbol is not itself a reason to block a selected, eligible crypto symbol. Unknown account exposure or protection state still blocks new risk. Keep management, including the reporting of unavailable actions, independent of entry selection.

Use the same persisted account risk latches during weekends. Maintenance or reopening is not a daily reset; only a verified broker-server midnight can advance daily state. On an outage or restart, require reconciliation and fresh manual arming as applicable; do not infer missing marks or a completed broker action. Qualify weekend and weekday results separately, with minimum/residual volume, fee and margin checks and correlated BTC/ETH exposure. See the [offline test plan](../Testing/CryptoWeekendFeasibility.md).

## Selected risk requirements (not revised)

| Rule | Requirement |
|---|---|
| Per new position | At most **10%** of current equity in calculated loss at stress-adjusted stop. Dynamic sizing may use less. |
| Aggregate exposure | At most **40%** of equity in modeled aggregate open risk before adding exposure. Include manual positions, correlated exposure, pending/in-flight risks and any newly unhedged side. Do not offset stops as if a hedge cannot unwind. |
| Margin | Projected used margin at most **70%** of equity, also checking free margin, stop-out and margin shocks. `OrderCalcMargin` is standalone; combine current exposure, broker preflight where available and stressed scenarios. |
| Daily drawdown | Latch at or beyond **40%** down from the highest observed equity for the broker day, including floating P/L. With a $150 peak, act at $90 or below. No early reset. |
| Daily target | **+1,500%** of starting daily equity: threshold is **16×** starting equity, with equity reflecting realized and floating results and booked costs. Latch entries off at target even if equity later falls; continue management, then monitor when flat. Resume only after next verified daily reset or explicitly authorised config change, and never override a higher-priority protection. |
| Position limit and compounding | Default position limit around **five**; increases are conditional on justified equity, risk, margin and execution. Recalculate size from updated equity, not from last trade win. |
| Lifetime drawdown | Track and display; **no separate lifetime shutdown**. |

Observe and persist day key, start equity, high-water equity, latches and coverage quality using broker time. Exness's **00:00 server** reset is an application boundary, separate from commercial rollover and swap. Poll for new broker data; do not infer a new broker day from the Windows clock alone. When a mid-day first install, data loss or disconnected rollover prevents verifying start/peak, retain known state, mark the missing window and block new entries until a trustworthy boundary/baseline is established. Do not fabricate missing equity. London and New York session DST rules are separate from server time; use versioned time-zone mappings. Agreement on external cash flows and the exact emergency action is deferred to before order-capable testing. Deposits must not be reported as strategy profit.

## Local communication and security

**Proposed for prototype:** use a bounded, versioned local mailbox under the dedicated terminal's `MQL5/Files` sandbox, consumed asynchronously by Python. The local dashboard communicates with FastAPI; the backend translates permitted requests into mailbox messages. This avoids putting MT5's synchronous [`WebRequest`](https://www.mql5.com/en/docs/network/webrequest) inside the execution loop. Even a timer callback in the same EA can stall its handling of other events. Stage 2/7 must measure file stall risk and validate file atomicity on Windows before choosing the final transport. Use per-environment/account namespaces, independent bounded queues and file size limits, temporary-to-ready file handoff, separate command and telemetry channels, restricted Windows file permissions and a separate provisioned command authentication key. Keep the last known safe local configuration when the API is down; continue existing protection without acknowledgements.

- Start with API bound to **loopback** (this PC only). Responsive design does not imply phone network access. For later phone/remote control, explicitly approve an authenticated private tunnel/VPN and TLS; do not expose the raw API port to the Internet. No browser-origin or unauthenticated bypass.
- Plan Argon2id password hashing, authenticator-app two-factor (TOTP), securely protected TOTP secrets and one-time recovery codes, rate limiting, login history, expiring server-side sessions, secure cookies on TLS, and request-origin/CSRF protection. Require appropriate permissions and confirmation/re-authentication to arm or change sensitive config. Emergency protection is accessible to an already authenticated operator without a fresh login; it is logged and still requires EA acknowledgement. Verify Windows and application permissions separately.
- EA validates schema/version, account/environment scope, command authentication, expiry, sequence/idempotency and hard limits. Use receipt and applied/rejected status; a replay or out-of-order command cannot re-enable trading. Restart creates a new arming context. Treat a compromised Windows account as outside the protective boundary of a file mailbox. No credentials in `.mq5` inputs, repository, source, screenshots or logs. Prefer an audited standard message-authentication implementation and test vectors, not ad hoc encryption.
- Dashboard, Telegram and MT5 push are independent, configurable alert sinks; they can be unavailable and must not block protection. Tag alerts as broker demo, broker real or shadow, and show staleness. MT5 and Telegram outbound credentials/config are provisioned separately. Default to no externally sent account-identifying details.

## Data and auditing

Use SQLite migrations and transactional writes behind a persistence layer. The v0.5 local exercise verifies a first versioned schema, transactional sample writes, reopen and backup restoration. It is not the production telemetry schema or a decision on the PostgreSQL migration path. Record timestamps with source/time-zone evidence, quote/bid/ask context, events and reason codes, costs, account/environment labels, data health, applied config version, and strategy/model version. Distinguish **actual real**, **actual demo**, **shadow**, and **estimated** values, including estimated missed opportunities and losses avoided; ratios with small samples should be suppressed or labelled insufficient.

- Buffer ticks in bounded batches. Checkpoint critical protection state independently of the database and write decisions with deduplicating IDs. Treat every *evaluated candidate* (not every quote) as an auditable row. Rebuild dashboard state from reconciled broker events after an outage.
- Keep one year of detailed ticks with observed-coverage metadata; accumulate and backfill only when broker data are available. Benchmark bulk-ingest storage, using partitioned tick chunks and SQLite metadata if measured throughput calls for it. Archive older chunks with compression, checksums and a tested restore. Keep decision/trade/strategy/account records indefinitely subject to capacity and backups. Report disk pressure, data loss or retention gaps; never silently pretend history exists. If safety/audit data cannot be persisted, keep protection running and disallow new entries until safe.
- Use tested encrypted backups, including a transactionally consistent database snapshot. A private repo is for source and clean fixtures, not broker quotes, account records, logs, backups or secrets.


## Implemented supplied-fiction integration boundary

The [integrated Paper workbench](../Testing/IntegratedPaperChecks.md) executes reviewed `.mqh` source
in a fixed C++17 compatibility host. The native-source kernel owns its synthetic quote aggregation,
features, entry gates, integer-unit sizing, no-send intent ledger, positions, stops and day latches.
FastAPI accepts bounded experiment descriptions and invokes only that fixed executable; React
renders returned snapshots and requests synthetic transitions. An acknowledged API response is not a
broker acknowledgement. A SQLite experiment plus deterministic replay is not durable native account
recovery, and its result/source hashes are not authenticated archive roots.

The runtime is deliberately separate from `TickframeFoundation.mq5`, which remains non-runnable.
Prior durable owner/snapshot/audit/history modules are preserved but not wired into this kernel.
One-second breakout fixtures and fictional fees/contracts are integration inputs, not qualified
H1/M5/M3/M1 intelligence or account specifications. Operational EA ownership, independent native
management/recovery, authenticated commands and verified broker execution remain requirements.
No new deployment or stage authority is conferred by this application.


### Opt-in durable synthetic workspace

`paper_workspace.py` adds versioned bounded SQLite command history and a head digest to the Paper
application, not to the production EA. Requests carry an idempotency key, expected revision and up
to eight actions. The service verifies history and invokes the fixed native-source reducer before
committing inputs/results and acknowledging. Native-source replay owns state; Python is the journal
coordinator, not a parallel risk/strategy engine. Cold startup commits a native restart before serving
restored state. Old successful requests return current recovered state with a separate original-receipt
revision, preventing an old Paper snapshot being mistaken for current authority.

The browser retains identity/pending request only; page load never automatically resends an entry
request. SQLite transactions and a Linux process-held writer lock coordinate this single-host supplied
simulation. Same-database chain/head hashes are corruption checks, not an authenticated root or trusted
anti-rollback floor. Exact source mismatch, missing history and exhausted budgets refuse without blank
reset. The [continuity report](../Testing/PaperWorkspaceContinuityChecks.md) records bounds and tests.
Native account durability, broker-day authority, actual independent emergency management and Windows
file/locking validation remain separate. Saved experiments open read-only, not into the active control
context. No native operational command bridge or production authentication is added by these routes.


### Native multi-engine research profile

The [decision pipeline](../Testing/NativeDecisionPipelineChecks.md) adds reviewed pure `.mqh` logic
for bounded M1/M3/M5/H1 completion, freshness and gap qualification, current tick/micro-context,
structure/momentum/volatility/mean-deviation measurements and three strategy candidates. H1 is optional.
The wrapper runs existing position management first, suppresses the old fixture entry evaluator, and
then invokes the unchanged risk/intent/position evaluator only through the new research gates. Eight
UI panels and attributed outcomes use native-source results. No Python decision/risk substitute,
calibrated probability, broker contract or learned strategy is introduced.

The portable host supplies explicit fictional prior M1 history; the source module itself neither
reads nor invents broker data. Runtime forming bars never rewrite completed inputs. Restart/gaps
invalidate frame readiness without regenerating warmup. Profiles are immutable per dataset and
source-bound journals refuse mismatches; a separately confirmed new dataset is not an account repair.
Empirical qualification, the complete strategy/performance/adaptation requirements and production
native lifecycle/execution/protection/control integration remain open. No trading gate is unlocked.

## Supplied-fiction execution integration — not the production transport

The [Paper execution wrapper](../Testing/NativePaperExecutionChecks.md) consumes the existing
native decision/risk candidate without applying its immediate fixture fill. It reserves worst-entry
risk, margin and two potential child slots before request creation, then observes separate supplied
submit/cancel/amend replies and nonce-deduplicated fills. Partial fills transfer quantity from pending
to exposure, with exact fees and unchanged native management; cancellation requests do not release it.
Uncertain operations survive restart with entry Off/deselected. Conflicting reports create a retained,
unquantified hold rather than inferred flatness. The fixture supports at most two fills per request;
this finite contract is not a broker-fill-policy guarantee or full operational execution architecture.

Immutable `execution_profile` selects immediate or supplied lifecycle at experiment/workspace creation;
legacy API defaults remain. The host/API/workspace/Execution UI share native-source results and exact
command replay. Strategy outcomes resolve child IDs back to their parent. The older generic intent
ledger must be interpreted with the explicit execution operation book, not used to label a cancellation
as never sent. No broker transport, protection confirmation, trusted account reconciliation, new EA
entry point or operational authorisation is added. All production gates and risk settings remain.

## Supplied-clock Paper daily-risk integration

The [daily-risk wrapper](../Testing/NativePaperDayChecks.md) adds an immutable opt-in boundary replay
around the Paper execution owner. Mid-day initial state is unknown; only contiguous explicit supplied
observations bracketing exact midnight, fresh marks for all ten instruments and reconciled execution
can establish day-start/peak. The boundary requests Off/deselection, retains positions/stops and never
arms entries. Gaps/restart revoke same-day coverage but retain known baseline/peak/latches. Unresolved
operations, clock contradictions and audit capacity fail closed without clearing previous locks.
This exact-cadence/mapping fixture does not establish production timezone, calendar or broker authority.

The cash-flow adjustment rule remains deferred as specified above. Reports retain separate original
capital facts and trigger an entry hold; no cash, equity, peak, target or strategy-profit rebasing occurs.
Midnight/restart cannot approve that policy. The native/API/workspace/UI all retain this distinction.
Production deal/balance/currency reconciliation and an approved cash-flow-neutral risk method remain
required; no historical fixture formula or general continuation is treated as owner approval.

## Integrated local Paper operator-access profile

The [Paper access implementation](../Testing/PaperOperatorAccessChecks.md) now protects the actual
Paper API/workspace/archive and UI in an explicit opt-in POSIX local profile. Local-only provisioning,
Argon2id password, AES-GCM-encrypted TOTP, durable consumed-code counter, HttpOnly sessions, fixed-origin/
CSRF checks, revocation/rate limits and fresh verification before Paper-enable requests are implemented.
401 hides controls; 428 retains the exact pending workspace bytes until explicit retry. Off remains
available to a valid authenticated session without fresh verification. Login/logout/re-verification
do not claim native order state, disarm an EA, cancel an in-flight command or restore entry authority.

The public-fiction preview remains deliberately separate and labelled, with no configured real
operator. A configured secured store fails closed; it never silently becomes anonymous. Native mailbox
signing/sequence/context trust is still required: HTTP authentication does not authenticate an EA.
Windows ACL/recovery/backup/identity lifecycle, production multi-role isolation, malicious-storage
anti-rollback, deployment hardening and approved TLS/private-network evidence remain unimplemented/
unvalidated. No actual account or credential belongs in the public-fiction profile or the sandbox.

## Fail-closed Paper store continuity

The [storage-continuity implementation](../Testing/PaperStorageContinuityChecks.md) now covers both
existing stores, including the archive rather than only the durable workspace. A shared POSIX file
lease pins database/lock identities and a retained descriptor; runtime SQLite uses `mode=rw`, not
create mode. Missing database beside a retained writer witness refuses cold startup. Existing exact
schemas/versions/unique indexes are validated without CREATE/repair statements or data migration.
Both stores serialize transactions and close connections; archive now also excludes another writer.

The coordinator keeps a process-local committed workspace-head registry and archive inventory,
checking it before each transaction and advancing only after known commit. Local schema/registry/
file identity faults and uncertain commit latch the affected store; a 503 never proves never applied.
Rollback known to succeed retains earlier state. Native replay remains the reducer. A healthy
workspace remains independent of an archive failure; no web storage failure claims native positions
are flat, protected or cancelled.

The protected `GET /api/paper/storage` reports bounded file/schema/registry observations, not full
replay or restore authority. Dashboard checks do not retry commands, create/reset datasets or change
mode. Exact browser pending bytes survive failure/reload. Source-incompatible datasets remain a
separate per-dataset freeze; the actual six retained datasets were not migrated or overwritten.

This is not a trusted checkpoint floor. Process-local references cannot prove a self-consistent cold
rollback, and an unused path cannot reveal loss if every witness/reference was also deleted. Same-owner
malicious filesystem races, OS compromise, Windows custody, authenticated backup/restore and native
account durability remain open. No HTTP repair/reset endpoint or production deployment approval.

## Native daily policy core (source only)

The [daily policy reducer](../Testing/Stage2DailySafetyChecks.md) accepts supplied known day state
and complete same-day observations. It preserves sticky target/drawdown latches, raises holds on
uncertainty, and never authorises entry or resets a day. There is no recovery-owner/runtime call
yet; authenticated durable state and provider integration are explicitly outstanding. This does
not supersede broker-time, cash policy or emergency execution approval requirements.

## Durable daily-policy owner connection (source only)

[Daily owner integration](../Testing/Stage2DailyOwnerChecks.md) derives reducer state exclusively
from the retained checkpoint and event timestamp high-water. A twice-read exact observation plus
post-source root/file verification precedes the existing reserve/publish/seal protocol. Valid
updates advance checkpoint floor and enqueue an event in the same snapshot; invalid evidence
persists a sticky lifecycle fault without changing retained daily values. Report acceptance is
withheld until commit/readback. This supersedes the prior unconnected-core status, not the absence
of qualified platform/providers/runtime. Broad lifecycle holds are intentionally nonrepairable
by this API. Independent protection review remains available outside persistence readiness.

## Bounded management-first cycle (source only)

[Management-cycle integration](../Testing/Stage2ManagementCycleChecks.md) sequences the existing
owner's independent account-safety review/report sink, root-context check, daily update and one
conditional audit drain. It does not require a ready root before report delivery. Reentrant calls
refuse without work; ordinary calls never request an entry mode. Reports identify delivery versus
commit versus audit acknowledgement, not executed protection. This source class is not wired to
the protected EA or an OS/terminal scheduler. Callback operation counts are bounded; callback
latency, production provenance, actual protection and all qualified platform/runtime evidence
remain open. Sequential safety/daily views are not one atomic account snapshot.

## Bounded supplied-quote ingress (source only)

[Quote ingress](../Testing/Stage2QuoteIngressChecks.md) owns one exact-symbol pipeline and supplied
cursor. Two whole batch reads must agree before a copy of the existing tick pipeline is advanced.
All rows must succeed before pipeline/cursor/replay-cache publication. Per-row snapshots preserve
every completion pulse across a bounded batch. Replay/idle carry no new signal input. Faults latch
without automatic resync, reconnect repair or fabricated quotes. This memory-only adapter is not
wired into the protected EA or coordinator; terminal cursor identity/provenance, durable recovery,
verified time/grid/session providers and native runtime/strategy integration remain required.

## Ten-instrument feed/management source integration

[Feed-cycle integration](../Testing/Stage2FeedCycleChecks.md) owns ten quote-ingress instances and
a bounded round-robin index. Existing management-first sequencing runs before one feed slot,
regardless of feed readiness/fault. One-shot exact configuration, per-feed sticky faults and
read-only status prevent automatic cursor lowering or reconnect repair. Stream context remains
supplied identity, not a verified owner lease. Quote analysis may continue as diagnostic output
when persistence is unavailable; no output upgrades entry authority. This class is not called by
the protected EA and does not supply a terminal reader, durable stream recovery, qualified timer,
strategy consumer or actual emergency executor. Those remain separate required integrations.

## Integrated completed-bucket measurements (source only)

The [feature wrapper](../Testing/Stage2MarketFeaturesChecks.md) composes the unchanged management/
feed cycle with ten bounded three-frame histories. First cold/gap completions are excluded and
all remaining per-row pulses are consumed atomically. Integer measurements distinguish momentum,
path, observed range and true range using preceding closes, prior structure, quote counts and
nominal duration. Historical inspection never reports fresh data. The eight-bucket memory bound
and two-sample definability condition are not calibrated entry thresholds. No production strategy
or model authority is asserted. Native runtime, durable recovery, trusted sources/costs, approved
emergency execution and real-data validation remain required.

## Native pre-trade entry risk & sizing gate (source only)

The [entry risk gate](../Testing/Stage2EntryRiskGateChecks.md) layers exact integer pre-trade cap
and condition checks (`UstsEntryRiskGate.mqh`, `UstsEntryGateCycle.mqh`) on top of the unchanged
`UstsMarketFeatureCycle` and durable `UstsRecoveryOwner`. Every cycle runs management-first across
all ten monitored feeds; entry gating executes only for the single selected instrument against a
default-refusing twice-read context source. Enforces exact floored 10%/40%/70% caps, the 5-slot
limit (retaining `cancel_requested` pending slots), non-rescaled volume flooring, session/calendar/
reliability/spread/stop/cost vetoes, and durable `target_latched`/`drawdown_latched`/unresolved-intent
checks. Permanent `entry_blocked = true` and `live_send_blocked = true`; no order sender or
calibrated strategy authority is asserted.

## Native M1/M3/M5/H1 context, execution reliability & strategy health (source only)

- [Multi-frame completed-bar context](../Testing/Stage2MultiFrameContextChecks.md) (`UstsMultiFrameContext.mqh`) aggregates consecutive 10s completions into aligned M1, M3, M5, and optional H1 completed bars with cold/gap partial-bar exclusion, checked integer metrics, and sticky atomic faults.
- [Execution quality & pending reassessment](../Testing/Stage2ExecutionHealthChecks.md) (`UstsExecutionQuality.mqh`) tracks per-instrument hard spread/latency/entry-exit-partial slippage/reject/requote/modify ceilings, rolling integer median spread, and N-clean recovery streaks while keeping existing management active, alongside a no-send pending-order reassessment advisor.
- [Strategy-level loss protection](../Testing/Stage2ExecutionHealthChecks.md) (`UstsStrategyHealth.mqh`) enforces per-strategy configurable policies across isolated `(strategy, instrument, regime)` buckets on verified reconciled outcomes, with explicit monotone-approval resume and no silent auto-unlatch.

All three modules permanently keep `entry_blocked = true` and assert no live order permission,
calibrated thresholds, authenticated providers, or native Windows/MT5/broker evidence.

## End-to-end native advisory cycle (source only)

[UstsAdvisoryCycle.mqh](../Testing/Stage2AdvisoryCycleChecks.md) composes all verified native
Stage 2 source modules behind atomic one-shot configuration and same-thread reentrancy protection:
management-first safety/daily/audit -> ten-feed ingress -> 1s/5s/10s micro features -> M1/M3/M5/
optional-H1 context -> twice-read execution reliability & live-injected pending-order reassessment
-> isolated per-(strategy, instrument, regime) loss protection -> exact integer 10%/40%/70%/5-slot
pre-trade risk gating on the single selected instrument. Permanently blocks live entry/sending;
real Windows/MT5/broker/provider/strategy-calibration gates remain required before runnable EA work.

## Complete offline native Stage 3 orchestration stack (source only)

Six additional pure-integer native modules complete the safely buildable offline orchestration layer
without modifying any earlier header or the protected EA (47 committed native headers total):
- [Market-regime & multi-strategy baseline](../Testing/Stage3StrategyRegimeChecks.md) (`UstsRegimeEngine.mqh`, `UstsStrategyEngine.mqh`): deterministic `WARMING/TREND/RANGE/QUIET/EXPANSION` classifier, 4 independent uncalibrated baseline strategies (Breakout Continuation, Trend Pullback, Range Reversion, Momentum Expansion) with `UstsS2StrategyHealth` filtering, optional H1 conflict veto, opposing-direction conflict veto, exact cross-product R:R selection, and Section 11 hybrid `MARKET/LIMIT/STOP` order-type selection.
- [Adaptive position manager](../Testing/Stage3PositionManagerChecks.md) (`UstsPositionManager.mqh`): independent advisory management for EA, manual, and simultaneous hedged BUY+SELL tickets — missing-SL structural/volatility attachment + urgent manual alert, emergency & intelligent exit, grid-safe partial profit-taking without uncloseable sub-min stubs, and strictly one-way break-even/trailing respecting broker `stop_level` and `freeze_level`.
- [Dynamic risk sizer & overall drawdown tracker](../Testing/Stage3DynamicSizerChecks.md) (`UstsDynamicSizer.mqh`): `<= 10%` (`1000 bps`) hard risk ceiling, adaptive equity/volatility/loss/drawdown sizing, 10-instrument gross correlation-group and directional-concentration caps (no hedge netting), floor-only on-grid lot sizing with free-margin bound, and cumulative lifetime overall-drawdown tracking explicitly keeping `overall_shutdown = false`.
- [Dashboard bridge & unified trading engine](../Testing/Stage3TradingEngineChecks.md) (`UstsDashboardBridge.mqh`, `UstsTradingEngine.mqh`): intensity presets, replay-guarded operator command state machine permanently refusing live `AUTO`, priority-preserving alert queue, Adler-32 checksummed ASCII telemetry codec (`USTS_TELEM1|...`), and top-level management-first `UstsS2TradingEngine` orchestrator (`entry_blocked = true`, `live_send_blocked = true`, `overall_shutdown = false`, `uncalibrated_baseline = true`).
