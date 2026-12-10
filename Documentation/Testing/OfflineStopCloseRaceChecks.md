# Tickframe Stop & Close Race

**D-035 · Synthetic close/stop interleavings, no sending.** Open `LocalData/OfflineStopCloseRace/Tickframe-Stop-Close-Race.html` and select **See the restart**. The file keeps a stop proposal, its receipt, a follow-on close and the residual stop proof as separate records. It has three scenarios and 27 snapshots, with no install, terminal, server or account required.

## What races on the same residual

The fixture reads the joined [Stop Recovery](OfflineStopRecoveryChecks.md) scratch checkpoint, which itself reads the [Position Continuity](OfflinePositionContinuityChecks.md) checkpoint; both parent prefixes stay read-only and are verified separately on every append. The sell entered at **108074** in integer fixture points with **0.04 lots** filled and **0.02 lots** already closed, leaving the verified **0.02-lot residual**. The separate buy ticket still has **0.02 lots** with stop **108030**. The earlier **−$0.08 realized P/L**, **$79.80 cash**, **$105.00 equity mark** and **$0.18 entry / $0.06 exit fees** remain unchanged until a close deal actually joins. No new fill is priced or booked, and no entry is ever evaluated.

| Scenario | Fixture path | Modeled residual loss | Aggregate at $105 mark |
| --- | --- | ---: | ---: |
| Proposal meets a close | Proposal #972 (108074→108064, 0.02 lots) and receipt; close #952 observed; restart; pre-restart capture refused; fresh terminal proof books deal #963 (**0.01 @ 108070**, $0.03 fee, 0.01 withdrawn) | $0.92 fallback before the join, $0.46 after | $30.46 → $30.00 |
| Same, continued | Old-size proposal cannot rebind; old-size stop read refused; 108074 freshly re-proved on 0.01 lots | **$0.46 held** while proposal #972 stays unresolved | $30.00 |
| Close first, then re-prove | Close observed, partial deal #963 joins, restart keeps the deal not freshness, remainder verified withdrawn, 108074 re-proved, whole account joins, proposal #973 (108064, 0.01 lots) with receipt, tightened stop verified | $0.10 at 108074, **$0.00 modeled at 108064** | $29.64 → $29.54 |
| Crossed stop, outcome unknown | Explicit close books 0.01 residual; ask 108080 crosses the historical sell stop 108074; quote rebounds to 108054 | $0.46 fallback; **no fill inferred** | $30.00 |

After the joined deal the residual is **0.01 lots**, cumulative closed is **0.03 lots**, realized P/L is **−$0.10**, cash **$79.81** and exit fees **$0.09** (entry-fee shares move within the existing $0.18; $0.09 stays unallocated). The 0.01-lot residual is below the 0.02-lot fixture minimum, so a `residual_grid_review` hold stays visible in every later snapshot; it is never rounded away.

## Why a receipt, an old read or a crossing is not proof

- A proposal binds the full identity, the previously confirmed stop, the remaining size and an unused request ID; a receipt records delivery only. Neither changes the confirmed stop, open volume, cash or fees. After a restart the pending proposal and the historical stop survive, but proof freshness does not.
- A stop confirmation needs a complete current snapshot of the **current** residual, the matching applied ID and a separately observed same-second executable quote. Proposal #972 stays bound to the former 0.02-lot size: it cannot rebind to the 0.01 residual, and a snapshot of the former volume is refused (`residual_quantity_disputed`). While it is unresolved, even a fresh re-proof of 108074 does not lower the projection; a same-size tightening proposal (e.g. #973) does not hold it up.
- A quote whose executable side reaches the last confirmed stop records `quote_reached_last_stop` and infers **no** fill, no release and no P/L. A rebound alone restores nothing.
- A close joins only through matched, current, terminal proof with balanced quantities, per-deal prices and the fixed fee schedule; duplicate or reused deal IDs are refused. A pre-restart capture or a retimed revision cannot confirm the close. A receipt-only capture books nothing and releases no volume.
- The whole-account read must match both tickets, both close histories and the carried rows, and joins only after close and residual-stop evidence are current; an independent equity mark stays separate. Missing, stale, wider or mismatched evidence blocks without changing booked facts. Modeled losses are fixture estimates, **not** loss ceilings, and stops never guarantee fills.
- The race journal binds a canonical prefix of at most **192 observations / 65,536 bytes** with its own revision/digest, and re-verifies both parent prefixes (D-033 position, D-034 stop) on every append. A failed write or a sequential stale writer publishes nothing; the source prefixes remain read-only. A separate Python process reopens all three heads, restores the booked accounting (0.01 open / 0.03 closed / $79.81 / −$0.10) with no fresh stop proof, and leaves both parent files byte-identical. This single-writer fixture is not a multi-writer lock, authenticated store, Windows/power-loss validation or a real recovery protocol.

This slice holds one residual fixed. It does not generate trailing signals, amend stops, send or cancel closes, establish venue stop/freeze levels, evaluate or authorise entries, or race more than one position. It models a synthetic close racing synthetic stop evidence, not broker-side order interaction.

## Verification

- **21 new tests** passed, including every one of the **24** close/quote/stop/account arrival permutations (only close → quote → stop → account produces fully fresh joins) and a child-process reopen of all three journal heads. The fourteen offline Python suites total **319 tests**. **165 Backend tests** (one dependency deprecation warning) and the existing **66 portable C++ no-send checks** passed.
- Eight deliberate regressions were caught in disposable copies: applying a receipt, restoring proof freshness on restart, treating a stop crossing as executable, accepting a bad exit fee, rebinding an old-size proposal to the new residual, publishing with tampered parent prefixes, publishing as a sequential stale writer, and accepting a pre-restart close capture. The originals were restored byte-for-byte.
- Chromium (Chrome for Testing 159) verified the actual deliverable: three scenarios, 27 snapshots, gate labels, accounting, keyboard focus, reload, 320–1440 px layouts with no horizontal overflow, the script-only preview iframe and zero external requests. The export is deterministic: **213,432 bytes**, SHA-256 `172166c622052a47567569f40589fd5d4cd24271d161b31cc64ffda6b5505614`, byte-identical across builds.
- All eight prior standalone HTML reviews (Recovery Notebook, Paper Replay, Offline Workbench, Execution Workbench, Late-fill Recovery, Paired-order Review, Position Continuity, Stop Recovery) still rebuild byte-for-byte. The v0.8 release, D-029 source bundle, Sample History DB and compile-only handoffs are unchanged.

**No operator action is needed.** Private GitHub backup stays paused until the owner asks. No native runtime, `.ex5`, Windows/MetaEditor check, MT5 connection, broker access, release or deployment. This is partial offline Stage 4 evidence only; Stages 1, 4 and 6 remain open. The one-time diagnostic stays on hold and recurring Exness recording is blocked.

## Reproduce

From the repository root with Python 3.13 and the existing Backend test dependencies:

```sh
PYTHONPATH=Backend python3.13 -m unittest discover -s EA/Tests/OfflineStopCloseRace -v
PYTHONPATH=Backend python3.13 -m EA.Tests.OfflineStopCloseRace.build_review LocalData/OfflineStopCloseRace/new-review.html --check
node Frontend/OfflineStopCloseRace/check_browser.cjs LocalData/OfflineStopCloseRace/Tickframe-Stop-Close-Race.html <chromium> [capture-dir]
```

The exporter refuses to overwrite a file. [Reducer](../../EA/Tests/OfflineStopCloseRace/book.py) · [Race journal](../../EA/Tests/OfflineStopCloseRace/journal.py) · [Fixtures](../../EA/Tests/OfflineStopCloseRace/cases.py) · [Fixture tests](../../EA/Tests/OfflineStopCloseRace/test_race.py) · [Browser check](../../Frontend/OfflineStopCloseRace/check_browser.cjs).
