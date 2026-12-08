# Tickframe · offline paper replay

**D-025 · Offline shadow checkpoint passed.** This slice replaces supplied paper outcomes with estimates computed from synthetic bid/ask quotes. The standalone **Paper Replay** report is read-only. It does not connect to a terminal, execute orders, change any account state or complete a deployment gate. The Offline Replay v0.8 release and the Recovery Notebook remain separate.

## What was joined — and what stayed separate

- **Paper:** one selected symbol, the unchanged v0.8 12-observation momentum rule, fresh quoted sides, one virtual position, independent cash/marks, latches and cost accounting. The rule is evaluated even when the paper slot is occupied. The report uses EURUSD; tests exercise all eight existing synthetic replay labels. This does not change the ten-symbol EA target or establish BTCUSD/ETHUSD economics.
- **Account control:** the D-022 fixture receives separately supplied fictional marks. It models Off, an explicit simulated arm, restart refusal, reconciliation without re-arming, fresh arming, and a later daily lock. A $150 peak latches at $90. A separate test latches the +1,500% target at $1,600 from $100; a pullback cannot clear it. `control_clear` means only that the fixture's entry-control checks pass, not permission or a claim that other trading gates passed. The D-024 two-intent checkpoint is not a runtime dependency.
- **Comparison:** an audit aligns the two finished traces by second. It records account state at the signal and at the paper outcome. It never passes paper P/L into the account controls or lets an account latch change the paper ledger. Grouped counts are attributed at signal time. A modeled winner is not missed live profit, and modeled losers are not evidence of losses avoided in a real account.

## Delay, costs and missing quotes

- An entry estimate requires the exact scheduled observation. An intervening missing second expires it; the model never carries it forward or fills at a stale quote. After a gap the 12-observation lookback starts again. A stop observed after a gap uses the returning quote and flags the unobserved path. Without a final quote, the harness can report an unresolved paper position and no ending mark rather than invent a close.
- An observed stop breach before the planned fill invalidates the estimate, even if price recovers. At fill time, spread, modeled loss and margin are checked again; the estimate can be reduced, never rounded up or increased above its planned size. The structural stop is unchanged. The preserved 10%/40%/70% ceilings and separate 40% daily drawdown/16× target are not new recommendations or viability evidence.
- Longs use ask to enter and bid to exit; shorts use the reverse. Adverse slippage is embedded in fill prices. Two-sided fees are charged once. The cost bridge reconciles the signal-midpoint move minus entry-delay drift, spread, slippage and fees to net. Half-cents preserve exact attribution for odd spreads. This report uses one position with an entry-delay model and immediate exit pricing when a trigger is observed. The separate [delayed exit stress check](OfflineExitDelayChecks.md) exercises positive exit delay without changing this report. Neither estimates measured broker latency, partial fills, funding or a live drawdown exit policy.

## Fixed cases in the report

Each starts with **$1,000 of virtual paper cash**, EURUSD, and a six-minute synthetic tape. Estimates are after modeled costs.

| Case | Seed | Entry delay | Closed paper P/L | Wins / losses | Observed seconds |
| --- | --- | --- | --- | --- | --- |
| Mixed, immediate | 42 | 0 s | +$116.58 | 7 / 3 | 360 / 360 |
| Same mixed tape, delayed | 42 | 2 s | +$44.64 | 6 / 4 | 360 / 360 |
| Feed gap on the planned fill | 10 | 4 s | −$6.12 | 3 / 4 | 337 / 360 |
| Wide spreads | 42 | 2 s | $0.00 | 0 / 0 | 360 / 360 |
| Price shocks | 42 | 2 s | −$207.57 | 3 / 8 | 360 / 360 |

On the mixed tape with delay, **7 of 10 closed paper trades** began from signals while the fictional account's entries were blocked, including wins and losses during the drawdown lock. The no-delay run matched the v0.8 closed-trade ledger. The $71.94 difference between the two mixed runs includes changed entries, sizes and exits; it is not just the sum of per-trade delay charges. On the gap tape, the estimate at **01:40** expired at **01:44**; no marks or fills were inserted through **02:06**. All 32 wide-spread signals were refused in the fixture; this is not another Windows prerequisite.

## Verification and reproduction

- **26 new Python tests**, including 32 symbol/scenario combinations inside the universe test, exact costs, no-look-ahead, gap and terminal faults, stale/duplicate-time rejection, both paper/account daily locks, and deterministic HTML export. All five injected regressions were caught in disposable copies: filling after a gap, reviving an invalidated plan, increasing delayed size, double-charging the entry fee, and reconciling automatically at restart.
- **165 existing backend tests** and **66 existing sizing/weekend/day-control/recovery tests** passed. The backend tests used pinned dependencies in a disposable virtual environment. Browser checks covered all five cases, keyboard navigation and reload, gap chart and audit, desktop and narrow widths (320/390/768/1024 px), a sandboxed iframe and zero network requests.
- v0.1–v0.3 compile-only handoffs, v0.8 ZIP, Recovery Notebook and Sample History database were unchanged. No new native source, broker probe, collector, account change, release or push. **Stage 1 remains open; no HP step is required.**

From a development checkout with the existing backend dependencies, on Linux/macOS:

```sh
PYTHONPATH=Backend python3 -m unittest discover -s EA/Tests/OfflineShadowReplay -v
PYTHONPATH=Backend python3 -m EA.Tests.OfflineShadowReplay.build_shadow_report LocalData/OfflineShadowReplay/new-paper-report.html
```

The exporter refuses to overwrite an existing file. No Python, Node, server or internet connection is required to **view** the exported HTML. Delivered notebook: `LocalData/OfflineShadowReplay/Tickframe-Paper-Replay.html`, SHA-256 `fadd485bdfd93e25e702e56a2bbf8ebdb575b7bcf7e28f00da63b9079b38b5c8`.

[Paper engine](../../EA/Tests/OfflineShadowReplay/shadow_runner.py) · [Account fixture](../../EA/Tests/OfflineShadowReplay/shadow_control.py) · [Read-only audit alignment](../../EA/Tests/OfflineShadowReplay/shadow_audit.py) · [Report generator](../../EA/Tests/OfflineShadowReplay/build_shadow_report.py).
