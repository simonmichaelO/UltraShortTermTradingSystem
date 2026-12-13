# Integrated supplied-fiction execution lifecycle

## Delivery boundary

The Paper application now integrates `EA/Include/USTS/Execution/UstsPaperExecution.mqh` with the native-source decision/risk engine, fixed portable subprocess, strict API, immutable workspaces, durable command replay and a new **Execution** dashboard. It is not an isolated execution helper.

**The full MT5 trading system is not finished or approved for demo orders/live use.** Nothing in this report is a broker receipt, native terminal result or stage sign-off. The protected EA remains `INIT_FAILED` with an empty tick handler. No owner action is required for these automated synthetic checks.

New browser-created datasets default to `execution_profile: supplied_lifecycle`; the API retains `immediate` as its backward-compatible default. Both work with `baseline` or `multiframe_research` decision models. A workspace's profiles are creation inputs, not mutable command settings. Older source-bound workspaces and archives are preserved/frozen, never migrated, deleted, reset or silently replayed against a new source. The existing explicit separate-dataset flow retains old browser identities and pending bytes without resending them.

## Integrated behavior

| Area | Implemented supplied-fiction behavior |
|---|---|
| Requests | Market in baseline/range-reversion, stop for breakout, limit for pullback; original context, instrument, side, quantity, requested price, stop, expiry and strategy retained. Only the single selected entry instrument can propose new entries. |
| Requested vs observed vs effective | Submit/cancel/amend requests and observed outcomes have separate operation rows. A submit receipt is not a fill. A requested cancellation does not release pending quantity or risk. A trigger improvement does not change observed trigger/reserve until acknowledgement. Unobserved submit triggers are JSON null, not fabricated confirmation. |
| Pending budget | Worst-price stop risk plus the existing cost buffer, margin and up to two position slots are reserved before a request. Remaining quantities continue reserving after a partial fill, cancel request, lost reply or restart. Conservation is `requested = filled + remaining + retired`. |
| Fills | Nonce-deduplicated, original-context facts create synthetic child positions, charge the entry fee once and preserve original stop policy. All children use existing Paper marking, trailing, stop/target and exit-fee management. Child IDs remain attributable to the parent strategy through restart and closed outcomes. |
| Partial contract | At most two children per request. The first may be partial; the second must consume the remaining quantity. This is a **bounded fixture contract, not a broker guarantee**. The scheduled fiction leaves a one-second interval so the partial state is inspectable. |
| Cancel, expiry and switch | Explicit cancel, Off, selection changes, feed/spread problems, setup invalidation, entry faults, daily latches, lost first-child exposure and expiry can request cancellation. Expiry alone does not prove cancellation. A scripted cancel/fill race preserves observed fills and can report cancellation too late. |
| Unknown outcomes | Lost submit/cancel replies and restart retain uncertainty/reserves and block duplicate entries. Explicit `observe_fiction` reads only the private supplied simulation state; it is not account reconciliation. A lost reply can **never** be discarded as proof of never sent in this profile. |
| Amendments | An explicitly requested one-grid-unit trigger improvement, only for a working pending limit/stop. Stops do not widen, quantity does not grow, and risk cannot be released before the corresponding acknowledgement. This is not a complete broker cancel/replace/protection adapter. |
| Retries | Same-setup automatic resend is blocked after rejection. At most one explicit retry is allowed for a rejected parent while its setup is still current. It must re-pass current selection, mode, market, uncertainty, faults, risk/margin and slot gates. Reusing the parent or retrying its child is refused. No automatic ambiguous-outcome retry. |
| Protection independence | Existing position management runs before entry evaluation and independently of requested mode, selection, audit/storage/execution entry faults. Fresh supplied prices are still required; missing quotes do not fabricate exits. A fill that exceeds the slip cap remains exposure and latches an entry fault rather than being erased. |
| Report conflicts | Conflicting, malformed, excess-child, out-of-budget or unmatched fill reports latch a fault and unquantified-exposure hold. Up to 16 original report payloads are retained for inspection/export; overflow is counted and never clears the hold. Such reports are **not** claimed fully reconciled or safely quantified. There is no automatic repair/reset. |
| Capacity | 16 requests, 32 applied fill facts, 64 operations, 128 execution events, 16 held reports; existing five-position, 32-intent and 512-core-event limits remain. Capacity/audit failures block entries without disabling existing management. These are finite test datasets, not a lifetime production shutdown design. |
| UI | Execution request/operation/fill/held-report/event tables; venue hold and fault controls; explicit observe/cancel/improve/retry controls; one-second stepping; responsive mobile navigation. Controls affect fiction only, not MT5. |

The 10% individual / 40% aggregate / 70% margin ceilings, 40% floating-inclusive peak drawdown, 16× day-start target, default five-position cap, floor-sizing/no-minimum-round-up and restart revocation remain unchanged. The fictional core's sizing goal is not the 10% ceiling. No production risk setting was changed.

## Implementation and replay

The host still takes five bounded integers. Its internal profile integer combines the two immutable profile choices; old baseline/research values remain valid. For lifecycle runs, the wrapper suppresses only the immediate fixture's entry action while all ten supplied quotes update management/features, then evaluates execution after all instruments have current marks. Candidate construction reuses the existing native risk/decision evaluator on a temporary proposal; its immediate positions/cash effects are not applied to the real Paper state. Only separately observed supplied fills create effective exposure.

The API implements no duplicate strategy or execution engine in Python. New actions are strict bounded integers (`execution_fault_next`, `cancel_pending`, `amend_pending`, `observe_fiction`, `hold_venue`, `cancel_all_pending`, `retry_rejected`), accepted only with the lifecycle profile. Replay persists exact profile/actions and digest-bound results. Service recovery appends restart, requests Off, deselects, invalidates research readiness and marks unfinished execution operations unknown. It does not restore entry authorisation. Duplicate command receipts return current verified state without repeating the effects.

The older generic intent ledger has only recorded/receipt/unresolved/simulated-done/never-sent vocabulary. Cancellation and rejection are therefore described by the explicit execution book, **not falsely labelled never sent** in that older ledger. The execution book and its operation rows must be inspected together. This is not the final production durable-order schema.

## Executed evidence

- **137 exact-source native lifecycle assertions passed.** Quantity/risk/margin/slot conservation; requested vs observed facts; duplicate and conflicting reports; fees; both order directions and all three types; untouchable limit/stop; cancellation and expiry; partials; lost submit/cancel replies; original context through restart; rejection/retry bounds; capacity failures; overslip retention and management with Off/changed selection/faults.
- **12/12 compiling semantic mutations detected.** Altered reservations, premature cancellation release, missing fees/dedup/context, automatic unknown fill, premature amendment effect, lost-cancel release, omitted slot budget, excess partial child, slip fault and retry reuse all compile and then fail assertions. Compile errors do not count.
- **39 API/profile/workspace/archive integration tests passed**, including all ten selected instruments, both decision models across four tapes, partial cancellation/race, lost acknowledgements, strict input boundaries, immutable profiles, exact archive replay, service recovery and idempotent duplicate receipts.
- **14 Paper JavaScript unit tests and 14 Chromium flows passed; production frontend build passed.** Desktop partial-fill and mobile observed-amendment screenshots were inspected. The first mobile run found navigation overflow after the fifth tab; the responsive navigation was fixed and the complete browser suite rerun successfully.
- Full regression: **986 offline unit tests across 23 suites, 5 protected-scaffold guards, 17 script checkers, 390 Backend tests passed**. Two dependency deprecation warnings remain. Prior **64/8** native Paper assertions/mutations, **163/13** native research assertions/mutations and **8** workspace mutations remain green.

Reproduce in the provisioned Linux development environment from repository root:

```sh
python3.13 -B EA/Tests/run_offline_checks.py
```

```sh
npm --prefix Frontend run test:paper
```

```sh
npm --prefix Frontend run build:paper
```

```sh
npm --prefix Frontend run test:paper-browser
```

Final preservation checks: **20 prior `.mqh` files plus the protected scaffold byte-exact against
`a0f0a5d`; all 18 frozen deliverable digests passed**. Relative README/Documentation Markdown file
links: **519 checked, zero broken**; whitespace checks passed. The actual preview was rebuilt and
restarted with the final execution kernel against the same retained databases. Its API smoke returned
one partial child and the exact remaining reserve; all four pre-existing workspaces remained frozen
and retained. No history was migrated or reset. The source-bound old-workspace UI offers only the
existing explicitly confirmed separate-dataset path, never automatic replacement or resend.

`EA/Tests/IntegratedPaper/UstsPaperExecutionCompile.mq5` is an empty source-only compile handoff, **not** permission to compile, attach or execute it. Portable C++/UBSan evidence is not MetaEditor, Windows crash consistency, broker-fill-policy, latency, native stop confirmation or account protection evidence.

## Still required for the full product

This does not implement arbitrary broker partial-fill streams, order/deal history reconciliation, exchange/broker fill policies, real stop/freeze levels, requotes, protection acknowledgement or emergency close orchestration. Unknown private simulation state is not a trusted external source. Report-hold overflow intentionally remains unresolved, not repaired.

Still open: production native durable execution/lifecycle/audit/recovery ownership with independent trusted floors; complete broker/account/session/day/cash-flow/manual-position handling and whole-account protection; qualified strategy/scoring/probability/adaptation; authenticated native/API/dashboard command/telemetry bridge; packaging, operational/security/retention and notification work; native Windows, staged evidence, demo-forward and readiness validation. Safe implementation remains in addition to external gates.

No terminal/account/history read, collector, probe, broker send, order, `.ex5` execution, real funding, purchase, migration, deployment or GitHub push occurred. T0–T2/T7, D-007, G1/G2/G3, risk approvals and stage sign-offs are unchanged. Keep Algo Trading off; no new owner testing task is requested by this increment.

## Subsequent supplied-clock day integration

The [daily-risk increment](NativePaperDayChecks.md) adds an opt-in immutable day profile to this
same native execution/workspace path. Exact supplied midnight and fresh reconciled marks are required;
restart/missing coverage never silently restores authority. Capital reports remain unapplied under
an explicit policy hold; no risk-policy approval or stage completion is implied. See that report
for current suite totals and production limitations; older dataset profiles remain compatible.
