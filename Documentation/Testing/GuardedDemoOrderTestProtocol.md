# Guarded demo order test protocol · LOCKED

**STATUS: LOCKED — DO NOT EXECUTE. This protocol is pre-specified so that the first order-capable demo session is fully designed before anyone is tempted to improvise one. It becomes executable only when all three gates below are recorded in `Documentation/Evidence/Stage1/`; until then it is design, exactly as the Stage 5 row requires ("only after they pass and broker scope is clear may guarded demo order tests begin").**

| Gate | What must be on file | State at issue |
| --- | --- | --- |
| G1 | T4 records that the applicable broker terms **permit demo order testing**, quoting the clause | open |
| G2 | T5 records the accounting mode and the opposite-position permission from an authoritative source | open |
| G3 | The Stage 5 boundary and fault tests are green in-repo (account-protection and safety-gate suites and their batteries) | **green since the D-044 closure** |

Additionally, T0–T2 must have landed first: the observed specifications are what make this protocol's edges real (minimum lot, step, stop level) instead of guessed. A session run before its gates is not evidence; it is an unrecorded order.

## Purpose

Measure **broker acceptance and protection behaviour** on the demo account and compare it, field by field, with what the offline reducers already refuse or accept: entry shape and caps (`OfflineMicroAccountSizing`, `OfflineSafetyGates`), stop tightening and wrong-side refusals (`OfflineResidualScope`), residual minimum and step on partial close (`OfflineResidualScope`, `OfflinePartialClose`), requested-versus-acknowledged (`OfflineExecutionLab`, `OfflineCommandChannel`). A broker refusal that matches a modelled refusal confirms the model; a broker behaviour the model does not name becomes a new fixture row, labelled OBSERVED.

## Standing bounds for every session

- **Operator-clicked, manual.** No EA attached, no script, no automation, no collector — Stage 4's simulated adapter and Stage 2's native skeleton are not part of this protocol.
- **Algo Trading off** for the whole session, as in every prior read-only login.
- **One symbol per session:** the one with the smallest observed minimum lot. **At most four orders**, each at exactly the observed minimum lot, market orders only, no pendings.
- **Inside the symbol's observed trade session** (from T2/T3), with the spread recorded before the first order and again after the last.
- **End flat.** The session closes what it opened; nothing is left overnight.
- **Demo funds only.** A live account is never in scope for this protocol.
- Credentials stay on the operator's machine. What enters the repository is the sanitised record below.

## The sequence

Each step lists the action, the modelled expectation to compare against, and the fields to record.

1. **O1 pre-session.** Screenshot Market Watch for the chosen symbol with the server clock visible. Record: server time, UTC, spread in points, symbol's observed min lot / step / stop level from the T2 inventory row.
2. **O2 one market buy at the observed minimum lot.** Modelled expectation: accepted; margin used within the modelled cap for the recorded equity. Record: request time, deal ticket, executed volume, executed price, distance from the quoted mid in points, margin used as shown.
3. **O3 protection, twice.** (a) Place a stop at a distance **greater** than the observed stop level, on the correct side of entry: expected accepted; record the stop as acknowledged. (b) Attempt a stop **inside** the observed stop level: expected broker refusal; record the terminal's message verbatim. Compare both against the reducer's tighten-only and wrong-side rules; the broker's stop-level refusal is a separate, additional reason the model does not currently name — record it as a candidate reason, do not merge it.
4. **O4 partial close at the grid edge.** Close enough volume that the residual equals exactly the observed minimum lot: expected accepted. If the observed step is smaller than the minimum, attempt one residual off-step afterwards: expected refusal; record verbatim. Compare with the residual minimum-inclusive and off-step refusals.
5. **O5 full close.** Expected flat, no position, no pending. Record the terminal's realised figure and compare with the sum of the recorded partial and close figures.
6. **O6 opposite position — only if G2 recorded permission.** While nothing else is open: one market sell at minimum lot on the same symbol, then close it. If G2 recorded a prohibition, skip O6 entirely and note "skipped, permission absent". Record acceptance or refusal verbatim either way.

## Abort conditions — stop the session, record, report

- Any execution whose price lands further from the quoted price than the recorded spread plus five points.
- Any acceptance the model refuses, or any refusal the model accepts, that is not a documented broker reason recorded verbatim.
- Any terminal state the operator cannot explain (unknown dialog, disconnected mid-order, a position that appears without a recorded deal).
- Anything beyond four orders, any volume above the minimum lot, any pending order, any second symbol: these are protocol violations, not tests.

## After the session

One Markdown summary plus sanitised screenshots and the deal-history export (account number and login cropped) into `Documentation/Evidence/Stage1/<date>-O-session.md`. I then diff observed against modelled, write the observed-evidence slice with every row labelled OBSERVED, and move the Stage 5 checklist row only after at least one clean session per bound above. A session that aborts under the conditions above is a complete, valuable result and is recorded as such.

## What this protocol never authorises

Automated order placement, an attached EA, tick capture or any collector (separately gated by T4), netting or hedging strategies beyond O6's single observation, martingale or averaging behaviour, live funds, and any execution outside the symbol's observed session. Nothing in it signs off a stage by itself: Stage 9's forward benchmarks and Stage 10's GO/NO-GO remain separate, later, operator-run stages.
