# Tickframe — completion handoff

## Final status of this work batch

**The offline foundation/persistence batch is complete and regression-tested. The full trading system is not complete, not demo-order ready and not live ready.** There is still substantial permitted source work; the project is not being described as wholly blocked on the owner.

The current source now contains:

- A bounded no-send intent ledger and lifecycle prerequisite gates.
- Separate TFCP1 daily checkpoints and TFLS1 retained lifecycle snapshots, with generation-specific file adapter source.
- Cold recovery that retains IDs, unresolved proposals, simulated outcomes, counters, daily high-water/latches, pending storage and faults, while revoking runtime authority.
- A limited Off-only owner that saves supported transitions before publishing their committed result, freezes on I/O ambiguity and refuses automatic retries.
- Independent TFAL1 audit records and a log-before-queue-removal protocol. Exact existing records are verified idempotently; faults remain sticky.

These helpers are **not connected to an operational EA**. The supplied `TickframeFoundation.mq5` still returns `INIT_FAILED` and has an empty tick handler. No real account protection, native order sender or production dashboard bridge is delivered by these helpers.

## Final verification

| Verification | Result |
|---|---:|
| Offline Python suites | 986 tests / 23 suites passed |
| Supplied scaffold static guards | 5 passed, unchanged |
| Script checkers | 12 passed |
| Cumulative exact-source portable assertions | **3,043 passed** |
| Compiling deliberate safety mutations | **93/93 caught** |
| Backend tests | 240 passed; one existing dependency warning |
| Frozen standalone deliverable digests | 18/18 unchanged |
| Supplied patch payloads | 3/3 exact |
| Earlier native headers | 24 unchanged by the audit increment |

Separate-process tests cover explicit save/cold restore, five owner publication/reply-loss windows and five audit/dequeue windows. These are synthetic/portable host observations, **not Windows/MT5 compilation, broker behaviour, real market performance or power-loss durability evidence**. Frontend/browser checks were not rerun in this batch.

Reproduce the offline regression from the repository root with the existing Python 3.13, g++ and Backend test dependencies:

```sh
python3.13 -B EA/Tests/run_offline_checks.py
```

Detailed evidence: [snapshots](Stage2LifecycleSnapshotChecks.md), [persistence owner](Stage2DurableLifecycleChecks.md), [audit writer/drain](Stage2DurableAuditChecks.md). The [implementation status](ImplementationStatus.md) and [development checklist](DevelopmentChecklist.md) remain the detailed roadmap.

## Remaining work — source versus external evidence

| Area | Source work still required | Evidence/approval not supplied by offline tests |
|---|---|---|
| Trusted recovery ownership | Durable context/generation reservation; anti-rollback floor handoff; exact recovery selection; single-writer exclusion; failure repair protocol | Native Windows/MT5 crash, file/locking and restart behaviour |
| Audit completeness | Trusted acknowledged-history index, missing-record detection, authentication/integrity policy, backup/retention and bounded scheduling | Real filesystem failure/recovery and operational audit review |
| Native foundation/integration | Production lifecycle shell, bounded terminal ingestion, fresh-data/account/specification qualification and lifecycle ownership beyond current Off-only wrappers | Gated MetaEditor compile and read-only terminal/account observations |
| Intelligence/shadow | Native explainable engines, strategy/regime selection, scoring and no-send shadow integration | Real-data quality, replay/out-of-sample validation; no profitability claim from fixtures |
| Execution | Native mocked request/result/reconciliation path, duplicate/outstanding/partial/unknown outcomes and all prerequisite gates | Permission-gated broker behaviour tests only after applicable approvals |
| Risk/protection | Whole-account enforcement, actual stop verification/protection, manual/unexpected exposure, daily broker-day/cash-flow policy integration and independent emergency management | Actual account/broker constraints and approved safety tests |
| Dashboard/backend | Authenticated native control/telemetry bridge, requested/acknowledged/effective state, resilient operational storage | End-to-end security, dependency-loss and operational validation |
| Validation/readiness | Complete fault programme, independent safety review and explicit readiness criteria | Approved demo forward evidence and final live-readiness review; currently NO-GO |

No risk setting was changed: the approved ceilings, daily floating-inclusive high-water drawdown and target rules remain governed by the Master Specification. A synthetic test result is not evidence those controls are enforced on an account. A ceiling is not a sizing target.

### Required trusted floor/context handoff — design requirements, not implemented capability

1. A trusted authority must bind opaque account/environment/configuration to independently retained minimum snapshot, context, request-ID and daily checkpoint generations. File names, timestamps, checksums, local readback and an arbitrary `verified=true` flag are not that authority.
2. A restart context and every attempted snapshot generation must be reserved/spent before they can be reused by another process. Failed writes and lost replies must not roll them back. One process must hold externally verified exclusive ownership; a check-then-write filename test is not a lock.
3. Recovery must select an exact trusted generation and revalidate scope/config/floors before cold restoration. Missing, corrupt, partial, ambiguous, exhausted or unprovable state must block; no automatic latest-file/fallback/blank-account reset.
4. Published state without a delivered acknowledgement is ambiguous, not absent. The authority must distinguish attempted, published and acknowledged state, retain evidence and never resend merely because a reply was lost.
5. Audit acknowledgement needs both an exact independently verified event record and a committed queue-removal snapshot. A trusted history/index must subsequently detect missing/deleted acknowledged records; an empty queue alone cannot do so.
6. Repair/backup/restore/new broker day/capital changes need explicit authorised policies and tests. They must not silently clear daily latches, faults, IDs, spent contexts or unresolved requests.
7. Native emergency position protection must not wait for this persistence owner, dashboard, API, alert sink or a healthy entry gate. That independent management plane still requires implementation and validation.

These requirements define further permitted offline implementation and tests. They are **not a claim of a trusted allocator, authenticated catalogue, automatic history verification or operational safety today**.

## Owner/operator handoff

No new command, credential, payment or installation is needed to review this deliverable or to continue safe source work. Credentials remain exclusively on the owner's PC and must not enter chat or this workspace.

The existing operator sequence remains in [Operator Evidence Tasks](../Installation/OperatorEvidenceTasks.md): the next observation task is T1 paired clock evidence, followed by the already-issued T2 specification captures. Keep Algo Trading off. This handoff does not issue a new probe or supersede any run card. T0–T2/T7 and D-007 remain unchanged; native type-check source files are not permission to compile, attach or execute them. No `.ex5` execution is authorised.

Demo-order Lane B remains locked by G1/G2/G3 under the [guarded demo protocol](GuardedDemoOrderTestProtocol.md). No stage is signed off by synthetic evidence. No terminal/account/quote read, broker request, order, deployment, purchase or GitHub push was performed in this batch. All commits are local; no remote update is claimed.

**Do not deploy this as a finished trading system.** The next safe engineering priority is trusted recovery/floor ownership and audit-history completeness, followed by the remaining native lifecycle, protection and integration work—not an order test.
