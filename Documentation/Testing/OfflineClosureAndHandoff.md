# Project closure and handoff · D-044 close

**This is the single record of where the UltraShortTermTradingSystem (Tickframe) project stands at the close of D-044: what has been delivered and re-verified, how to re-verify all of it from a clean checkout with nothing but this repository, and — stage by stage — exactly what evidence is still missing, who can produce it, and on which machine. Nothing in this document asks anyone to run anything as a condition of the work above it being complete; the offline evidence programme is closed, and the remainder is operator-gated by design.**

## 1 · Verified closure state

Eighteen standalone, deterministic, browser-verified HTML walkthroughs are delivered under `LocalData/Offline*/`. Their SHA-256 digests are pinned machine-readably in [`LocalData/DELIVERABLE-DIGESTS.sha256`](../../LocalData/DELIVERABLE-DIGESTS.sha256) (`sha256sum -c` from the repository root reports 18/18 OK) and each rebuilds byte-for-byte from its own builder module.

| Deliverable | Bytes | Per-slice evidence |
| --- | --- | --- |
| `OfflineWorkbench/Tickframe-Offline-Workbench.html` | 576 405 | [checks](OfflineWorkbenchChecks.md) |
| `OfflineExecutionLab/Tickframe-Execution-Workbench.html` | 611 330 | [checks](OfflineExecutionChecks.md) |
| `OfflineSymbolSpecification/Tickframe-Symbol-Specification-Week.html` | 418 101 | [checks](OfflineSymbolSpecificationChecks.md) |
| `OfflineAccountProtection/Tickframe-Account-Protection-Week.html` | 348 101 | [checks](OfflineAccountProtectionChecks.md) |
| `OfflineSafetyGates/Tickframe-Safety-Gate-Week.html` | 296 821 | [checks](OfflineSafetyGatesChecks.md) |
| `OfflineMultiTrail/Tickframe-Two-Position-Trailing.html` | 299 921 | [checks](OfflineMultiTrailChecks.md) |
| `OfflineMicroAccountSizing/Tickframe-Micro-Account-Sizing-Week.html` | 273 725 | [checks](OfflineMicroAccountSizingChecks.md) |
| `OfflineCommandChannel/Tickframe-Command-Channel-Week.html` | 242 836 | [checks](OfflineCommandChannelChecks.md) |
| `OfflineFloatingTarget/Tickframe-Floating-Target-Day.html` | 213 280 | [checks](OfflineFloatingTargetChecks.md) |
| `OfflineStopCloseRace/Tickframe-Stop-Close-Race.html` | 213 432 | [checks](OfflineStopCloseRaceChecks.md) |
| `OfflineTrailingStop/Tickframe-Adaptive-Trailing.html` | 211 847 | [checks](OfflineTrailingStopChecks.md) |
| `OfflinePairedOrders/Tickframe-Paired-Order-Review.html` | 171 706 | [checks](OfflinePairedOrdersChecks.md) |
| `OfflineStopRecovery/Tickframe-Stop-Recovery.html` | 166 145 | [checks](OfflineStopRecoveryChecks.md) |
| `OfflinePositionContinuity/Tickframe-Position-Continuity.html` | 161 534 | [checks](OfflinePositionContinuityChecks.md) |
| `OfflineEntryHistory/Tickframe-Late-fill-Recovery.html` | 150 257 | [checks](OfflineEntryHistoryChecks.md) |
| `OfflineShadowReplay/Tickframe-Paper-Replay.html` | 84 808 | [checks](OfflineShadowReplayChecks.md) |
| `OfflineRecoveryLab/Tickframe-Recovery-Notebook.html` | 27 735 | [checks](OfflineRecoveryChecks.md) |
| `OfflineResidualScope/Tickframe-Residual-Scope-Week.html` | 428 431 | [checks](OfflineResidualScopeChecks.md) |

Project-wide totals re-verified at closure: **23 offline Python suites, 986 tests, 0 failures**; **165 Backend tests**; the portable C++ checks **66/0, 46/0, 59/0** (no-send guard and symbol mapping v0.1/v0.2 — portable harnesses, *not* MetaEditor compiles); the D-044 mutation battery **101/101 caught with 15 excluded guards re-confirmed inert**; the D-043 battery **97/97 with 16 inert**; and Chromium proofs against the two most recent published files — **4 025 proofs** for the residual-scope week and **2 035 proofs** for the floating-target day — each comparing every rendered panel of every frame cell by cell against the reducer's own replay, with zero external requests. Earlier slices' proof counts are recorded in their own checks documents above.

The browser-proof pipeline is itself inside the repository: [`Frontend/OfflineResidualScope/gen_check_browser.py`](../../Frontend/OfflineResidualScope/gen_check_browser.py) and [`Frontend/OfflineFloatingTarget/gen_check_browser.py`](../../Frontend/OfflineFloatingTarget/gen_check_browser.py) re-derive every expectation in Python from each reducer's `cases.payload()` (never from a previous browser run) and emit the committed checkers — re-running either generator reproduces its committed `check_browser.cjs` **byte-for-byte**, which is how the committed checkers are known to be current. [`dump_page.cjs`](../../Frontend/OfflineResidualScope/dump_page.cjs) beside each generator is the exploration dumper used while authoring a slice.

## 2 · Re-verify from a clean checkout

Everything below runs from the repository root with Python 3.13 and the existing Backend test dependencies; no terminal, broker, server, account, network access or operator action is involved.

```sh
python3.13 -m pip install -r Backend/requirements-auth-test.txt

# every offline Python suite (23 suites, 986 tests)
for d in EA/Tests/Offline*/; do PYTHONPATH=Backend python3.13 -B -m unittest discover -s "$d" -q; done

# the two C++ check harnesses (portable, not MetaEditor)
PYTHONPATH=Backend python3.13 -B EA/Tests/OfflineNoSendSafety/check_offline_no_send.py
PYTHONPATH=Backend python3.13 -B EA/Tests/OfflineSymbolMapping/check_offline_mapping.py
PYTHONPATH=Backend python3.13 -B EA/Tests/OfflineSymbolMapping/check_offline_mapping_v2.py

# Backend auth/dashboard tests
PYTHONPATH=Backend python3.13 -B -m pytest Backend -q

# mutation batteries (each restores and hash-verifies its sources afterwards)
PYTHONPATH=Backend python3.13 -B -m EA.Tests.OfflineResidualScope.mutation_battery
PYTHONPATH=Backend python3.13 -B -m EA.Tests.OfflineFloatingTarget.mutation_battery

# determinism: every deliverable must rebuild byte-identical and match the pinned manifest
sha256sum -c LocalData/DELIVERABLE-DIGESTS.sha256

# browser proofs against the published files (any Chromium; pass its path or set TICKFRAME_CHROME)
NODE_PATH=<playwright-core node_modules> node Frontend/OfflineResidualScope/check_browser.cjs \
  LocalData/OfflineResidualScope/Tickframe-Residual-Scope-Week.html <chromium-binary>
NODE_PATH=<playwright-core node_modules> node Frontend/OfflineFloatingTarget/check_browser.cjs \
  LocalData/OfflineFloatingTarget/Tickframe-Floating-Target-Day.html <chromium-binary>

# regenerate a committed checker from its generator and prove it unchanged
PYTHONPATH=Backend python3.13 -B Frontend/OfflineResidualScope/gen_check_browser.py /tmp/rs.cjs \
  LocalData/OfflineResidualScope/Tickframe-Residual-Scope-Week.html && cmp /tmp/rs.cjs \
  Frontend/OfflineResidualScope/check_browser.cjs
```

Session-scoped scratch (the Chromium install, dumps, captures) lives outside the repository by design and is **not** needed for any of the above except the two browser-proof lines, which need any Chromium plus `playwright-core`.

## 3 · What is still open, and the exact evidence each open item needs

The development checklist's ten-stage gate table is unchanged: **Stages 1, 4, 6 and 7 remain open**, and Stages 2, 3, 5, 8, 9 and 10 were never started here. Each open item below is gated on evidence this sandbox cannot produce — a Windows machine with MT5/MetaEditor, a real tick feed, or the demo account itself. The offline slice named in the last column already models the *rule* side of the item; the missing half is observation, not logic.

| Open item | Evidence required | Produced on | Modelled offline by |
| --- | --- | --- | --- |
| Stage 1 — ten account-specific specifications | Each instrument's specification read from the terminal with **observed timestamps**: server offset, session availability, Calendar tab, midnight-reset evidence kept separate from commercial swap rollover | Windows MT5, read-only demo login | [symbol specification week](OfflineSymbolSpecificationChecks.md) |
| Stage 1 — BTCUSD / ETHUSD on this account | Exact account names, entity availability, regular **and weekend** quote/trade sessions, maintenance windows, effective minimum size, size step, costs and margin | Windows MT5, read-only; no order, no probe | [crypto weekend review](CryptoWeekendFeasibility.md) + specification week |
| Stage 1 — broker entity and collection terms | The applicable broker entity identified and the terms for automated collection and later demo order tests confirmed pass/fail or explicitly unavailable per workflow | Broker documentation / support, read-only | no collector exists or may exist until this clears |
| Stage 1 — hedging mode and opposite positions | Retail hedging mode and opposite-position permission from authoritative account evidence or a permitted read-only diagnostic — **not** an offsetting test order | Windows MT5, read-only | [safety-gate week](OfflineSafetyGatesChecks.md) scope gate |
| Stage 2 — EA foundation | Native EA skeleton compiling **in MetaEditor on Windows** with retained build output; mappings, account refusal, tick cursor/gap behaviour, calendar probe, logging and restarts confirmed | Windows + MetaEditor | compile-only handoffs (portable C++ checks are not this) |
| Stage 3 — trading intelligence | Look-ahead-free engines on **real 1/5/10 s bars**, independent engine fixtures, reproducible decisions, explainable rejections | Real tick data + the native engines | [shadow replay](OfflineShadowReplayChecks.md) |
| Stage 5 — risk and account protection | Boundary and fault tests passed **and broker scope clear** before any guarded demo order test; no real order endpoint enabled by default | This repository + the Stage 1 broker item | [account-protection week](OfflineAccountProtectionChecks.md), [safety-gate week](OfflineSafetyGatesChecks.md) |
| Stage 8 — validation | Real-tick historical runs where covered, out-of-sample evidence, cost/latency stresses, sensitivity | Real tick history | [offline replay v0.8](OfflineReplayChecks.md) is synthetic tape only |
| Stage 9 — demo forward tests | Reproducible benchmarking on the Standard/Pro/Zero/Raw Spread demos where available; a failure on an account is a failure | Broker demo accounts | nothing — forward tests are irreducibly on-account |
| Stage 10 — live-readiness | The GO/NO-GO document on the evidence above; NO-GO is an acceptable conclusion | All of the above | nothing |

## 4 · Standing boundaries

- **No synthetic evidence signs off a stage.** Every figure in every deliverable is supplied fiction; each checks document ends with what its slice does *not* prove.
- **Nothing prices an instrument, reads a terminal, measures a real clock, converts a currency, places an order or sends anything.** The 66 portable C++ no-send checks re-assert this on every run.
- **No operator action is a deliverable of this closure.** The table in §3 records what evidence the open stages need; obtaining it is the operator's decision and schedule, not a condition of the work above being complete.
- **No native runtime, no `.ex5`, no Windows/MetaEditor check, no MT5 connection, no broker access, no release and no deployment** were performed or are requested here.
- **The private GitHub backup stays paused until the owner asks.** What to share for independent review is listed in [ProjectRecord](../Decisions/ProjectRecord.md): the tracked `Frontend/`, `Backend/`, `EA/`, `Documentation/` and root files, never credentials, private correspondence or runtime database contents.

The agent-executable programme is closed: the offline-modelable queue is empty, and this document, the pinned manifest and the in-repository generators are the handoff. Any future slice would need a new checklist item to model, not a re-walk of these twelve.
