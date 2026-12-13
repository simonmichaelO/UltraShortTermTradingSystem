# Integrated native multi-engine research decision pipeline

## Current delivery, not product sign-off

The running **Tickframe Paper workbench** now defaults new browser-created datasets to a native-source multi-timeframe research profile. It is connected to Paper entries, existing risk/protection, the durable workspace, experiment replay and the Intelligence dashboard. This is not another detached feature calculator.

**The complete MT5 product remains unfinished.** These are explainable, fixed research rules, not empirically qualified strategy thresholds, calibrated probabilities, evidence-backed adaptive learning or native broker operation. No stage is signed off. Permitted implementation work remains in addition to external evidence gates.

## Implemented pipeline

New source: `EA/Include/USTS/Intelligence/UstsDecisionPipeline.mqh`. The prior `UstsPaperSystem.mqh` and all other tracked native headers are unchanged.

| Part | Implemented behavior |
|---|---|
| M1 / M3 / M5 / H1 | Bounded completed-bar stores; M3/M5/H1 built from contiguous supplied M1 bars. M5 supplies structure, M3 setup, M1 refinement; H1 is optional context. Unknown H1 is reported as unknown, not guessed or required. |
| Completion and freshness | Future, duplicate, out-of-order, empty or malformed M1 bars refuse. Partial left-edge aggregates do not become complete frames. Runtime partial minutes are not promoted. Six M5 true ranges require seven closes; the first range includes the preceding close outside the six-bar lookback. Forming prices cannot rewrite closed structure, averages or volatility. Required stale frames block. |
| Tick intelligence | Current quote delta, change in delta and observed quote rate. Quote data do not imply true traded volume or global buying/selling flow. |
| Internal micro-context | Existing completed 1-second evaluation pulses plus completed 5/10-second movement. Missing/stale micro-context and contradictory directional movement veto the candidate. |
| Momentum | Net movement and absolute path over six completed M5 bars, combined with closed M3/M1 directional checks. |
| Volatility | Six-bar mean true-range measurement, quiet/cost-dominated and abnormal-expansion refusal. This is not a volatility forecast. |
| Statistics | Closed M5 arithmetic mean and **mean absolute deviation**. No z-score, calibrated win rate or statistical significance is invented. |
| Structure | Completed M5 high/low envelope, structural invalidation and direction-correct candidate stops. Range-reversion stops use an ATR buffer beyond the current executable side. |
| Execution-cost context | Fictional spread + round-trip fees/stress disclosed separately from the 2R target-distance gross. Target distance is not expected profit, positive expectancy or a price forecast. |
| Strategy selection | Separate breakout-continuation, trend-pullback and range-mean-reversion candidates. Known contrary H1 context and incompatible M1/M3/tick/micro-context refuse. No signal-quality score can bypass a safety veto. |
| Outcome attribution | Retained intent-ID to strategy attribution; separate closed samples, positive outcomes and net fictional P/L per instrument/strategy. Attribution survives restart. No small-sample adaptation or automatic reweighting is claimed. |
| Dashboard | Four-frame hierarchy, eight native engine panels, research gate/strategy/stop/cost context and attributed outcome table. `win_probability` is explicitly null. |

The trend-consistency ratio and deviation/expansion rules are fixed, disclosed **research hypotheses**, not thresholds justified by performance evidence. They apply only to supplied-fiction Paper experiments. The specified evidence-based weighted scoring, probability calibration, session/regime/execution segmentation, bounded validated adaptation and untouched out-of-sample qualification remain required before any production strategy is claimed complete.

## Integration and protection ordering

1. The existing native-source Paper kernel receives the supplied quote and runs mark/stop/target management independently of the entry selection, requested mode and entry faults.
2. The new wrapper suppresses only the old fixture entry evaluator while it updates the new research context.
3. A selected-instrument evaluation requires completed-bar/micro/tick compatibility, then calls the **existing** native Paper evaluator. Its mode, selection, day/latch/fault, uncertainty, floor-sizing, cost, risk, margin, position and ledger vetoes are not replaced.
4. Temporary candidate direction/stop features are restored after evaluation. Existing position stops are never widened or rebuilt from the new candidate.
5. An uncertain reply still reserves risk/margin without creating a confirmed fill. Strategy statistics never count it as a trade.
6. Restart revokes frame and micro readiness **without regenerating historical warmup**, while retaining native exposure/day/IDs/faults and strategy attribution. A data gap also invalidates frame readiness. Resuming feed or requesting Paper is not warmup proof.

The existing 10% individual / 40% aggregate / 70% margin ceilings, 40% floating-inclusive peak drawdown, 16× day-start target and default five positions are unchanged. Fictional sizing still seeks approximately 1%, not the 10% ceiling. No minimum-unit round-up or broker contract valuation is introduced.

## Historical data and profile boundary

The host explicitly generates **24 hours of fictional M1 OHLC** to exercise the hierarchy immediately. Those supplied bars are aggregated by the same native pipeline; they are not broker observations, backfilled market data or an account/session/calendar proof. The response labels `history_source=supplied_fiction_24h_M1_fixture`. Runtime prices remain supplied fiction. Signal/statistical inputs use completed bars; quote pressure is separately marked current quote data.

`decision_profile` is an immutable experiment/workspace creation input:
- `multiframe_research`: current browser default, with the new native pipeline.
- `baseline`: preserved earlier six-second fixture for explicit comparison; still the stateless API default for compatibility.

The API accepts neither a live profile nor caller-supplied probability. A command cannot change the workspace's model or secretly reseed history. The fixed portable host protocol now has five header integers: initial cents, scenario, seed, action count and profile (0 baseline / 1 research). It is a developer protocol, not an operator terminal task.

This changes the source digest. Earlier source-bound workspaces/archives are **preserved**, not migrated, reset or silently reinterpreted. A frozen/unavailable earlier workspace shows an explicit **Start separate research dataset** action. Only after confirmation does it create a distinct Off dataset; the previous identity/raw pending request are retained in bounded browser references and never automatically resent. No server history is deleted. This does not repair an account or satisfy anti-rollback recovery.

The synthetic clock and existing 1,800-second/64-user-command budgets remain. Conservative post-restart/gap M5 warmup can outlast that bounded experiment. A separate dataset is not a repair/reset of the previous one. H1 remains optional; no fresh H1 data are fabricated to resume trading.

## Executed verification

| Check | Result |
|---|---:|
| New exact native-source assertions | **163 passed** |
| New compiling semantic mutations | **13/13 detected** |
| New native-profile/API/workspace/archive tests | **27 passed** |
| Full Backend suite | **351 passed**, two dependency deprecation warnings |
| Paper JavaScript unit tests | **13 passed** |
| Chromium end-to-end flows | **12 passed** |
| Responsive React production build | Passed |
| Preserved offline unit tests | **986 / 23 suites passed** |
| Protected scaffold static guards | **5 passed** |
| Full regression script checkers | **16 passed** |
| Earlier native Paper baseline | **64 assertions / 8 compiling mutations passed** |
| Workspace semantic mutations | **8/8 detected** |
| Earlier preview/replay JavaScript | **15 + 4 passed** |

Native cases cover exact aggregation/completion boundaries, malformed/future data, required/stale frames, optional/contrary H1, M1/M3/micro/tick disagreements, short and long stop sides, distinct strategies, forming-bar isolation, gap invalidation, restart without reseed, independent protection, unknown outcomes and shock drawdown. Thirteen altered modules compile and then fail intended semantic assertions. An initial mutation that merely made a variable unused was corrected to a compiling semantic mutation; compilation failure was not counted as detection.

API/browser checks exercise all ten selected instruments, four tapes, exact archived replay, immutable profile, null probability, strategy attribution through service recovery, native closed-frame panels, source-incompatible workspace handling and all prior continuity/failure/mobile flows. Full regression was rerun on the delivered source. Desktop and mobile screenshots were inspected. The current preview was rebuilt/restarted and its native research route smoke-tested; old source-bound workspaces remain frozen/preserved.

Reproduction, from the repository root in the already provisioned Linux developer environment:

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

No new dependencies or owner-side command is requested. The separate empty `UstsDecisionPipelineCompile.mq5` is a guarded **source-only** type-check handoff, not a permission to compile, attach or execute it. Portable C++/UBSan evidence is not MetaEditor/MT5 compilation or behavior.

## Full-product work still open

- Production native lifecycle/owner/audit/history wiring with independently trusted floors/context and authenticated recovery.
- Verified account/contract/session/calendar/clock/day/cash-flow handling, whole-account/manual exposure and independent native protection.
- Native broker-aware execution/reconciliation, pending/partial/cancel/retry races and all required fail-safe behaviors.
- Empirically qualified scoring/probability/strategy/adaptation and complete validation data/coverage.
- Authenticated production native/dashboard command and telemetry bridge, operational security/storage/retention/notifications, Windows packaging and operator-gated validation/demo/readiness evidence.

No broker collector, terminal/account read, order send, `.ex5` execution, purchase, data migration, deployment or GitHub push occurred. The protected scaffold remains byte-exact, non-runnable (`INIT_FAILED`, empty tick). T0–T2/T7, D-007, demo G1/G2/G3, risk approvals and all stage sign-offs are unchanged. No synthetic rule, fill, probability field or saved workspace is account authority.
