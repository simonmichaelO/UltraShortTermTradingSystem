# Offline Replay v0.8: verification and model contract

**Scope:** one end-to-end offline release, not the native trading system or evidence of profitability. No MT5, demo scope approval, market feed, order adapter, or real credentials are used. The existing read-only Sample History SQLite copy and previews are independent. The [master specification](../MasterSpecification.md) is unchanged.

## What is runnable

- Eight canonical labels. The runner generates a six-minute, integer-point bid/ask tape using the seed and a versioned Python 3.13 model, not broker exports, the system clock, or API randomness. The displayed tape start is the fixed fictional `2026-11-17T12:00:00Z`. The same version and inputs produce the same result. A saved time is a separate, actual UTC timestamp from the PC that saved the run.
- The baseline compares the current midpoint to the previous 12 consecutive one-second observations, checks a direction threshold and a breakout, and considers candidates at elapsed seconds divisible by 5. It is only a reference rule. Gaps do not create quotes or marks; the lookback is cleared after a gap. 1/5/10-second coverage distinguishes complete, partial and empty bars, using only observed values. There is no look-ahead into later quotes.
- Longs enter at ask plus adverse slippage and exit at bid minus adverse slippage; shorts use the opposite sides. A round trip includes two modeled fees, never counted a second time in the totals. Equity includes the cost of liquidation at observed quotes. One simulated position, a structural initial stop chosen before sizing, a price objective, a 27-second holding limit on observed quotes and end-of-tape close are implemented. No pending, partial, delayed, manual or broker-confirmed fills are modeled.
- Costs, stop buffer, point values, margin amounts and lot steps are intentionally invented. Model budgets are 2.5% or 4% of entry equity depending on the prior window, inside the hard caps. All arithmetic uses cents and integer steps. Size is floored; a subminimum candidate is rejected, not rounded up. Separate caps are 10% single-entry modeled loss, 40% projected aggregate modeled loss and 70% projected total margin. The aggregate and projected-margin functions are exercised with prior exposure even though only one position is active in this release.
- 40% drawdown is measured from the **highest** modeled equity since the start, including unrealized net P/L, inclusive. A proposed entry is blocked if its immediate mark would cross the threshold. A latched drawdown vetoes further entries and, in this simulation, exits an open position on the first observed triggering quote. Gaps/slippage can lead to a loss larger than the estimated stop loss or drawdown threshold; it is not a guarantee. The `+1,500%` target latches entries at **16×** starting equity; position management continues unless another modeled exit applies. Both latches persist *within the tape*. The replay never changes the selected native defaults (roughly five positions, no separate lifetime shutdown); no broker-day transition, terminal restart recovery, or real emergency policy is implemented here.

## Golden runs (not performance evidence)

All values are generated for EURUSD, seed **42**, starting equity **$1,000.00**, engine v0.8.0:

| Scenario | Ending equity | Net P/L | Max drawdown | Closed | Rejected | Observed / scheduled quotes |
|---|---:|---:|---:|---:|---:|---:|
| Mixed session | $1,116.58 | +$116.58 | 5.48% | 10 | 0 | 360 / 360 |
| Wide spread | $1,000.00 | $0.00 | 0.00% | 0 | 32 | 360 / 360 |
| Feed gap | $1,110.30 | +$110.30 | 5.48% | 10 | 0 | 337 / 360 |
| Price shocks | $858.35 | −$141.65 | 20.53% | 12 | 1 | 360 / 360 |

Reference mixed-session result SHA-256 (canonical JSON, not the database hash): `7c7ba843cd43e2d7d64d7b044b3a1c9a27df9b9c51461563f984f55381aa7bdb`. On the $10 XAUUSD test, generated margin alone is $7.30 per 0.01 lot, above the $7 modeled cap; no trade is opened. Separate injected tape shocks verify the latches in-engine. At a $100 start and $150 peak, $90.01 does not trip drawdown; $90.00 does. At a $10 start, $159.99 does not trip the target; $160.00 does.

## API, storage and test boundaries

| Surface | Behavior |
|---|---|
| `GET /api/v1/replay/config` | Declares version, `synthetic_replay` provenance, allowed inputs and limits, `mt5_connection: not_configured`, and `real_controls_available: false`. The server picks `loopback` or `arena_preview`. |
| `GET /api/v1/replay/result` | Pure calculation. The only allowed fields are `instrument`, `scenario`, `seed` (0–2,147,483,647) and `starting_equity_cents` (1,000–10,000,000). Missing fields use defaults; duplicates, bad types, unknown instruments/settings and invalid ranges are rejected. Time series cannot be submitted. |
| `GET /api/v1/replay/runs` and `…/runs/{run_id}` | Local mode only; preserve stored result/time without regeneration or writes. Missing archive is an explicit empty state; malformed/inaccessible/unknown version is unavailable, not silently replaced. |
| `POST /api/v1/replay/runs` | Local mode only; exact same origin + bounded JSON with all four valid input fields. The server computes the result from those fields. It never stores user-supplied fills, quotes, totals, paths or order messages. A new run returns 201; a repeat returns 200 and the original timestamp. Full archive returns 409, with no eviction. |
| Frontend | Bundled HTML/assets and same-origin API only; API responses are no-store. The local app requires loopback peer and Host, no forwarding headers, and cannot be framed. Arena mode is stateless, works with the preview Host, and has **no** archive, auth, order, or database-download routes. Neither mode provides production authentication. |

The local SQLite file is in a distinct `LocalData/OfflineReplay` folder, schema `TFR1` / `user_version=1`, with one STRICT table. Saves are atomic, append-only, bounded to 100 runs, and keyed by the versioned replay's content hash. Reads verify identity, schema, bounded payloads, checksum, parsed result and time. The checksum is an integrity check, not protection against someone with permission to edit the file. Copy the closed file for backup; don't share or expose the app. The app does not perform auto-migration, user management, analytics on real accounts, or trade communication.

## Verification performed in Arena

| Check | Result |
|---|---|
| Backend | **165 Python tests passed** (76 added here; 89 prior). Includes actual loopback HTTP → two saves → stop → new process → same rows/timestamps/full results → closed-file copy and reopen; SHA-256 matched before and after. Also exercised distinct/missing/corrupt/full archives, simultaneous duplicate saves and rollback on first-write failure. |
| Engine | Golden runs, all eight instruments, side-correct prices and cost arithmetic, no look-ahead on future quote changes, gap at a stop, latched shock/target, low-equity rejections, and invalid tape/input checks. Additional sweep exercised 480 seed/symbol/scenario/equity combinations. |
| New UI | **4 Node and 9 Chromium tests passed**. Includes default, same-seed rerun, price/equity and playback controls, missing quote inspection, explained rejections, invalid input/API recovery, explicit save and reopen, no archive routes in preview mode, and widths 320–1440 px. |
| Existing Sample History | Still served on 5178; both existing rows and save times were retained, SQLite SHA-256 `90c305de2517cc196c90104ffe13cfd5ed15f08dc5670c63e865f0b233b4d9ea` unchanged. No restart, migration or reseed. |
| Windows & hosted acceptance | See [Windows operator verification](../Decisions/ProjectRecord.md#windows-operator-verification) for the later local run, archive checks and outstanding Windows Wide spread confirmation. Arena mode was exercised in Chromium and via preview-shaped Host requests to the origin. Raw proxy access or a separate hosted operator browser click is not claimed as a test. |

## Reproduce tests

For a development checkout, install Python 3.13, Node with npm, and run:

```sh
# From the project root on Linux/macOS:
python3.13 -m venv Backend/.venv
Backend/.venv/bin/python -m pip install -r Backend/requirements-auth-test.txt
(cd Backend && .venv/bin/python -m pytest -q && .venv/bin/python -m pip check)
Backend/.venv/bin/python -m unittest discover -s EA/Tests/OfflineSymbolSizing -q
cd Frontend
npm ci
npm run build:replay
npm test
npm run test:replay
npx playwright install chromium
npm run test:replay-browser
```

On Windows the same tests use `py -3.13 -m venv Backend\.venv`, `Backend\.venv\Scripts\python.exe`, `npm.cmd` and `npx.cmd`. For pytest, change into `Backend` first. The Playwright suite starts two test servers on `127.0.0.1:5190` and `5191`, using a disposable temp folder instead of any operator archive. Ensure those ports are free; it will not reuse existing listeners. Set `REPLAY_TEST_PYTHON` to a specific interpreter path only if your test environment is elsewhere. Chromium system dependencies may be required on Linux. For regular use, follow the [Windows run card](../Installation/OfflineReplayWindows.md); the automated tests are not required to run the release.

Native MQL5 compilation, broker permissions and quote/clock/calendars, hedging account verification, persisted live protection, realistic backtests, demo execution and live approval remain independent gates. Nothing in this report grants permission to cross them.
