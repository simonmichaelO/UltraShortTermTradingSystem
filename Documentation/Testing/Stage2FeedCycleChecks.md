# Ten-instrument feed/management coordinator — contract first

Connect the existing quote ingress and management-first cycle without changing their semantics.
The protected EA remains non-runnable. No terminal/clock/network/order/timer API or production
provider is introduced. This is caller-invoked source integration, not installed scheduling.

A cold-only configuration supplies ten unique exact fictional-or-qualified symbol names, opaque
account/environment/config, an ingestion-stream context and ten independently supplied cursor floors. Reject duplicate,
missing/oversized symbol names, invalid scope/environment/config/context/floors. Configuration is
one-shot even when invalid; no reset/reconnect/reconfigure/automatic cursor repair API is added.
Supplied floors and names are not authenticated broker/recovery evidence.

Every non-reentrant call invokes the existing management-first cycle before any feed selection
or quote read, including before cold configuration or with failed ingress state. Feed failure
must never suppress whole-account management. After management, matching feed scope/environment/
config permits at most one round-robin instrument attempt. A source explicitly selects that
instrument, then the existing ingress performs its two-read exact symbol/context/cursor checks.
Selection refusal faults only that feed. Already faulted feeds do not read a source. Advance the
round-robin index on every scheduled slot, including faults, idle and replay, so one unavailable
instrument cannot starve the other nine. No entry-instrument selection or automatic trading occurs.

Report management and quote results separately; quotes do not make management atomic/current or
turn its delivered report into broker protection. Read-only diagnostics expose each feed's symbol,
cursor, last timestamp and fault, never a reset handle. Nested calls return refused/no-work outputs.
Bound operation count, not callback latency; no thread/process-lock or deadline guarantee.

Tests must preserve earlier headers/tests and compile exact guarded new source. Cover ten slots,
fault/replay/idle handling, context binding, one-shot configuration, management-before-feed ordering,
unavailable persistence, rejected/reentrant providers and instrument isolation. Compile/execute
semantic mutants and repeat fresh processes without claiming durable cursor recovery. Existing
full regression limits and all operator/broker gates remain unchanged. Full system unfinished.

## Implemented evidence

`python3.13 -B EA/Tests/Stage2RecoveryOwner/check_feed_cycle.py` — **exit 0**, about **43 seconds**:
**275 assertions / zero failures**, **15/15 compiled and executed semantic mutations** killed by
intended assertion failures, and **five stateless fresh-process repeats**. Log:
`/home/user/paper-runtime/feed-cycle-final.log`.

Coverage includes three complete ten-instrument rotations (new data, exact replay, idle), exact
symbol/status/cursor isolation, one-shot setup and invalid setup variants, duplicate/empty/oversized
names, supplied cursor floors, bad scope/environment/config, default source refusal, per-feed
selection/read/change/misbinding faults across two complete rotations each, faulted-feed no-read,
refused sink with continued diagnostic analysis, read-only diagnostic bounds and reentrant quote
providers. Ordering checks require a new management delivery before each quote-source selection.
One scenario combines successful durable daily/audit commits, quote ingress and explicit Off state
through the complete source coordinator. No entry selection/arming API is called.

Actual guarded coordinator, ingress, tick pipeline, management cycle and owner sources compile
as C++17/UBSan with warnings-as-errors. Mutations cover entry blocking, nested work, reconfiguration,
duplicate mappings, cursor floors, tenth-slot starvation, failed-slot retry/fairness, context
checks, quote-before-management ordering, duplicate batch processing, stuck reentrancy guard and
hidden feed faults. Five process repeats re-run fixtures; **they are not durable cursor, process-
death or installed scheduler evidence**. Earlier management/daily host crash windows are retained
and freshly pass; no new feed process-death claim is made.

Fresh broad run `python3.13 -B EA/Tests/run_offline_checks.py` — **exit 1**, about **736 seconds**:
**986 units / 23 suites**, **five foundation guards**, all **28 EA scripts** pass. The original quote
ingress 136/17, management cycle 92/15 plus 30 host scenarios, daily owner 71/16 plus 18 host
scenarios and earlier recovery/protection checks pass unchanged. The runner then stops at the
first Backend mutation collector, missing `fastapi`. That mutation did not execute or count as
killed. No fresh full regression, Backend/build/browser pass, package installation or network
request is claimed. Log: `/home/user/paper-runtime/feed-cycle-full-final.log`.

## Integration limits

This closes the source-level connection between management-first sequencing and ten independent
quote ingresses, **not the protected EA's runtime wiring**. Calls must still be driven by a
qualified native scheduler. Quote source selection is a pure supplied-data interface, not MT5
SymbolSelect or any terminal read. It and quote observations default-refuse. Ingestion context
is externally supplied stream identity, not an authenticated lifecycle lease or restart proof;
production recovery must bind them explicitly. Quotes may continue as diagnostics with unavailable
persistence or refused management delivery, but never upgrade either outcome to safety or entry
permission. Feed/management/daily observations are sequential, not a coherent atomic broker view.

There is no persisted ingress cursor, catch-up recovery, trusted quote/time/grid/session/mapping
provider, actual notification/protection executor, wall-clock watchdog, calibrated strategy or
profitability evidence. The later [completed-feature wrapper](Stage2MarketFeaturesChecks.md) consumes quote completions
into explainable measurements; calibrated native strategy selection remains unfinished. No
reconnect repair, reset or mutable diagnostic handle is supplied. Qualified platform/provider/
recovery/runtime/strategy integration and real gated validation remain required. Full product and
Stage 2 unfinished; no terminal/EX5/order/credential, operator task, risk/gate change, deployment
or remote push. Final review confirmed **32 earlier native headers byte-identical**, every old test/checker/fixture
unchanged except runner registration, protected EA/ten placeholders/Paper source/data preserved,
**18 frozen deliverable digests valid**, **614 relative Markdown file links resolving** (anchors
unchecked), and whitespace clean. Log: `/home/user/paper-runtime/feed-cycle-review-final.log`.
