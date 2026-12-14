# Native proof-bound no-send lifecycle — contract before implementation

## Baseline and limits

Continue clean local `main` `809415c1c41d796b8b1b3e26e127ef4e01db869e`. Preserve the
completed Paper application/data, existing native tests, protected non-runnable EA and operator gates.
This increment extends the existing rooted owner, not another disconnected reducer or runtime.
No terminal/account/quote read, network request, dependency download, broker action or EX5 execution.

## Acceptance contract

1. Add a default-refusing independent lifecycle-evidence interface. Evidence is a bounded supplied
   record bound to the exact complete recovery root/revision, scope/environment/config/context and
   source revision. It carries canonical checkpoint bytes, ten exact symbol aliases, connected /
   whole-account / coverage observations, unresolved and unprotected counts, and an observed timestamp.
   Its provider must retain evidence independently and authenticate its origin in production. No real
   provider exists; fixture booleans are supplied-fiction observations, never authenticated provenance.
2. The actual rooted owner reads evidence twice and checks equality plus the current root/history
   before consuming it. No public caller-edited lifecycle-state setter or caller `verified=true` API.
   Every new root makes old evidence stale. No clock/TTL/native provenance claim without a provider.
3. Add canonical same-day checkpoint advancement through that evidence interface. Strictly advance
   the retained checkpoint generation/floor while preserving day/start, peak and sticky locks.
   Day change, capital rebase, lower peak, cleared latch, old generation, malformed/scope mismatch,
   provider ambiguity or root change refuse. Persist safe facts even if known unresolved/unprotected
   counts are nonzero; these must not prevent bookkeeping/protection eligibility. No fault healing.
4. Durable state remains Off/unverified/unmapped. Add explicit **ephemeral local request** Off/Paper
   and one selected index; On/Auto always refuse. Off cancellation requires no storage/evidence and
   must remain possible after failure. Request acceptance is not entry readiness or broker permission.
   Restart, disconnect/incomplete/stale/changed evidence, root fault, close and every attempted durable
   mutation revoke Paper request/selection. Reconnect never restores the request automatically.
5. For a no-send Paper entry proposal, reconstruct a temporary proof view from exact verified durable
   state and independent evidence, never persist ephemeral proof/mapping/mode. Require matching
   current checkpoint, connected complete coverage, all ten unique mappings, selected instrument,
   zero actual AND observed unresolved counts, zero unprotected positions, healthy drained current
   audit context, healthy verified storage and all existing lifecycle/daily-lock gates. Use the
   existing native Paper gate/proposal helper, not a duplicate permissive gate.
6. Persist only the new proposal ledger row plus a structured reconciliation evidence-revision event
   in the safe Off snapshot, via the existing reserve-before-write / commit-before-output path. Event
   time equals evidence/proposal observation; provider retains the exact root/source-revision record.
   No entry result before authority commit/readback. The next proposal needs fresh explicit request,
   selection, newly root-bound evidence, resolved prior proposal and drained audit. No automatic retry.
7. Management eligibility stays independent of mode/selection/evidence/storage/audit/recovery; actual
   management methods still record proposals only. No orders, fills, protection or arming invented.
8. Exact-source C++/UBSan positives/negatives and compiling/executing semantic mutations; new-process
   death windows around checkpoint and proposal reserve/publication/root commit/reply loss; preserve
   the existing root/history tests and run full available regressions. Do not count compile failure
   as mutation detection. Keep missing frontend dependencies explicit; no network installation.
9. Update implementation status, completion handoff, project record and this report with commands,
   counts, failures, warnings and remaining scope; commit locally only after verification.

This is a bounded supplied-proof **non-sending source lifecycle**, not production Stage 2 completion.
Authenticated root/evidence custody/provisioning, broker-day/cash joining, protection, archive segments,
real Windows/native evidence and demo/live authorisation remain open. T0–T2/T7, D-007, G1/G2/G3 and
all master risk/mode rules stay unchanged. No owner action is requested.

## Execution results

### Implemented in the actual rooted owner

Extended `UstsRecoveryAuthority.mqh` with bounded `UstsS2LifecycleEvidence` and default-refusing
`UstsS2LifecycleEvidenceSource`. Extended `UstsRecoveryOwner.mqh`, not the EA scaffold or Paper
application, with `AdvanceCheckpoint`, `RequestMode`, `SelectInstrument`, `PaperReadiness` and
`PaperEntry`. There is no public mutable state getter/setter, broker API, sender, data collector,
proof restoration or live-arming implementation. Existing TFLS/TFCP/TFAH/event formats are unchanged.
The 22 original pre-recovery-owner headers remain byte-exact; only the two headers introduced by
`809415c` are extended. Existing tests are retained, with their source-call guard expanded explicitly.

**Trust boundary:** no real evidence provider was implemented. `valid`, connected/coverage flags and
counts in fixtures are supplied facts, not proof of authentication. The virtual interface itself
cannot authenticate a dishonest implementation; it is a required production dependency, not a fix
for compromised roots/providers. Both root authority and evidence source default to refusal. Evidence
must be independently retained by exact pre-root and source revision in production. No user boolean,
local checksum, fixture file or successful readback is described as authenticated broker provenance.

Each evidence record is bounded and binds the **entire exact current root**, not just a generation.
It includes canonical checkpoint bytes, source revision 1..2,147,483,647, positive supplied observation
time, ten exact aliases, complete connected/whole-account/coverage observations and nonnegative
unresolved/unprotected counts. Observation time cannot precede the durable event/intent timestamp
floors. It is **not a trusted clock or TTL**; real freshness and observation identity need the future
provider. Two evidence observations must be identical; the final check rereads the authority and
entire history so an intervening root change or acknowledged-file deletion refuses before output.

`AdvanceCheckpoint` only advances an already retained same-day checkpoint: strictly higher checkpoint
generation/floor, same scope/environment/day/start, nondecreasing peak and no cleared daily latch.
It cannot initialise a missing baseline, infer midnight, rebase cash or heal a storage/lifecycle
fault. Connected complete coverage is required, but known outstanding/unprotected exposure does
**not** prevent saving safe high-water/latch facts. The snapshot is persisted Off, disconnected,
unreconciled, unmapped and checkpoint-unverified via the existing independently reserved transaction.

`RequestMode` accepts only **local** Off/Paper intent; it is not an effective-state acknowledgement.
`SelectInstrument` retains one index only, not an observed mapping. Actual mappings are freshly
supplied by the evidence source when checking readiness. All ten must be nonempty, bounded and
unique through the original native mapping helper. On/Auto always refuse. Local Off cancellation
needs neither authority nor file IO, including after failure. Restart, observed disconnect/incomplete/
stale/changed evidence, root fault, close and attempted durable operations revoke intent/selection.
There is no background observer: a disconnect is acted on when the source is checked, not by an
unimplemented terminal event loop. Corrected evidence/reconnect never re-requests Paper automatically.

The temporary Paper view uses the **existing** native restore/reconciliation/mapping and Paper
proposal gates. Exact root readback proves the retained checkpoint payload is in the selected TFLS
file; that is the only storage readback asserted in the temporary view. No fictitious async storage
callback or checkpoint file is invented. Sticky storage faults/pending attempts, lifecycle/audit
faults, old audit context/undrained queue, daily locks, missing selection, actual unresolved ledger
rows, inconsistent observed counts and any unprotected count still block. This gate is limited to
no-send proposal bookkeeping: it is **not full strategy, sizing, account-permission or entry safety
qualification**. The separate integrated Paper application is not modified or enabled by this API.

`PaperEntry` requires proposal scope/config/context/selection/kind/ID and timestamp matching the
fresh evidence. It uses `UstsS2ProposePaperEntry` on that temporary view, then copies **only the
intent ledger** into the safe durable state and appends a reconciliation event whose reason is the
source revision. The provider is contractually responsible for retaining that exact pre-root/revision
evidence; the event is a reference, not an authenticated evidence archive or backup. Both row/event
are saved in one reserved snapshot; no candidate result before authority commit/readback. Successful
or uncertain mutation spends the local request. The next proposal needs fresh explicit request/
selection, exact new-root evidence, resolved prior intent and a drained queue. Management eligibility
remains independent of all these entry/persistence planes and is still not actual position protection.

### Fresh evidence and commands

Commands below ran from the repo root except the npm commands from `Frontend/`.

| Command | Actual result | Exit |
|---|---|---|
| `python3.13 -B EA/Tests/Stage2RecoveryOwner/check_proof_lifecycle.py` | **173 exact-source assertions / zero failures; 17/17 compiled and executed semantic mutations; 12 new-process scenarios** | 0 |
| `python3.13 -B EA/Tests/run_offline_checks.py` | **986 offline units / 23 suites; 5 scaffold guards; 22 script checkers; 528 Backend tests**; includes all prior root/history checks and new proof suite | 0 |
| `npm run test:paper` | **25 passed** | 0 |
| `npm run build:paper` | Unavailable: `vite: not found`; no fresh build | 127 |
| `npm run test:paper-browser` | Unavailable: `playwright: not found`; no browser flows ran | 127 |
| `sha256sum -c LocalData/DELIVERABLE-DIGESTS.sha256` | **18/18** preserved | 0 |

Full runner completed in approximately **428.5s**; Backend reported **528 passed, 2 warnings in
53.43s**. The same OpenTelemetry `_logs` and Starlette/httpx TestClient dependency deprecations remain.
No dependency installation, registry request, compiler/native terminal run or timeout occurred.
Compilation uses the real guarded `.mqh` chain with C++17, Wall/Wextra/Werror/pedantic, the existing
unused-parameter exemption and UBSan/no recovery; 45s compilation and 10s execution limits. The
existing empty `.mq5` compile probe is source-guarded only, not compiled/run in MT5. This is portable
Linux/supplied-fiction evidence, not MQL5/Windows/broker validation.

The **prior root-owner suite remains 207 assertions / 17 mutations**, drain normal + 8 and restart
normal + 5 death/reply-loss windows. No prior assertions or mutations were removed. The existing
workspace/access/storage mutation checkers remain 8/8, 9/9 and 10/10 respectively.

New test inputs include every evidence scope/context/config/revision/shape/count/coverage failure,
monotonic time refusal, duplicate/missing/overlong aliases, all ten selected instruments, second-read
failure/change and concurrent root/history changes, default provider refusal, retained storage/
pending/lifecycle/audit/daily-lock refusals, stale audit context, exact proposal identity/time, no ID
reuse, checkpoint rollback/day/cash/peak/latch refusal, checkpoint update with outstanding unsafe
exposure, retained storage fault, explicit Off without IO, single selection and revocation after
close/refused rebind/empty drain. After simulation resolves an intent and the queue drains, a fresh
explicit request can record another no-send proposal; receipt alone never settles it.

Seventeen mutants each compile successfully and then exit one with failed assertions: ignored exact
evidence root, connection, whole-account, coverage, revision bound, timestamp floor, second-read
equality, persisted-checkpoint equality, known unprotected exposure; invented symbol bindings;
On/Auto requests accepted; retained Paper request after mutation; early proposal acknowledgement;
identical checkpoint accepted as advancement; skipped final root/history gate; ignored proposal time;
and removed evidence receipt. Compilation/import/setup failures do not count. Development runs found
a fixture formatting warning and two initially redundant coverage mutations masked by native
reconciliation checks; checkpoint negatives were added to test the independent coverage gate there.
No production safety gate was weakened to make a mutant fail.

The host suite runs **Paper and checkpoint each normal + five death/reply-loss cases** (12 scenarios,
ten induced failures) using the existing separately persisted **fixture** authority outside mutable
files. Each workflow starts at root generation 6/context 3 after a real cold open, audit rebind and
indexed drain. Reservation spends snapshot 7: Paper spends ID 1 with checkpoint floor 7; checkpoint
advances the floor to 8 with ID 0. Exact root revision is 8 pending / 9 committed.

| Point | Both workflows' new-process outcome |
|---|---|
| 0, normal | Exact root committed before accepted result |
| 1, after authority reservation | Missing candidate files: normal open and explicit seal both refuse |
| 5, before snapshot move | Partial candidate quarantined; no fallback/reconstruction |
| 6, after snapshot publication | Explicit seal-only succeeds **without local file writes**; separate cold open required |
| 8, after authority commit | Restart accepts exact committed facts, not old Paper request/selection/result |
| 9, after returned result / lost reply | Same; no auto resend or readiness restoration |

New-process cold verification preserves checkpoint floor/peak or the proposal as **unresolved**;
all ephemeral proof/mode/selection is absent. Deleting acknowledged genesis history on the Paper
path, or replacing a current checkpoint snapshot with old bytes, refuses before any recovery root
or snapshot write. Original genesis file bytes stay exact. This is process interruption, not sudden
power loss, authenticated storage, malicious-owner race resistance or Windows filesystem evidence.

Logs under `/home/user/paper-runtime/`: `proof-final.log`, `proof-full-final.log`, `proof-js-final.log`,
`proof-build-final.log`, `proof-browser-final.log`, `proof-review-final.log`. Historical frontend build/
browser results are not reused as new passes. Actual preview processes/databases were not restarted,
opened by the new suite, reset or migrated. All tracked Backend/Frontend/LocalData remain unchanged.

### Remaining scope

This advances priority D beyond only Off proposal wrappers to an integrated **ephemeral supplied-proof
Paper** path and same-day checkpoint ownership, while keeping every durable snapshot non-authorising.
It does not complete priority A's real authenticated provider/genesis/key custody, priority C's
segmented archive/backup/retention, or the full native runtime/protection/recovery/day/cash/command
bridge. Actual protection of unprotected exposure is not implemented by refusing entries. No live
arming, terminal ingestion, real provider freshness, risk/strategy qualification or broker permission
is inferred. Stage 1/2/5/6 remain unsigned; full product is **unfinished**. Next source work includes
authenticated-segment contracts/exact-prefix ownership while production providers and native evidence
remain gated. No additional owner action or credentials are needed for these source tests.

No change to ten instruments/one selected entry/independent management, 10/40/70% ceilings, 40% daily
peak drawdown, 16× day-start target, five-position default, T0–T2/T7, D-007, G1/G2/G3 or operator tasks.
No terminal/account/quote collection, collector/probe, recurring broker recording, order/position/
pending-order mutation, login/credential, EX5 execution/attachment, funding/purchase, production
deployment, remote request/push or source reset/old ZIP restoration occurred. Local commit only.

Final preservation review: **558 relative README/Documentation Markdown links resolved / zero broken
file targets** (anchors not separately validated); whitespace check exit zero. The review log records
individual frozen matches, byte-exact original owner tests/fixtures/probe, preserved original native
headers/scaffold, and source SHA-256 values. No executable source changed after the full regression.
