# Tickframe · entry switch, daily stops and paper mode

**Decision D-022 · operator controls.** This is a local test of the control rules using fictional equity, clock and paper outcomes. There is no working live switch in the dashboard, native entry runtime, broker link or order path.

## What the switch will do

| Control or status | New live entries | What stays active |
| --- | --- | --- |
| **Off / Paper** | The operator requests that the EA stop opening new positions. This is not a request to flatten the account or switch off the terminal. | Existing-position and stop management as permitted by the broker; analysis and a separate paper record with permitted, healthy data. |
| **On / Auto** | A manual request to arm automated entries for the selected instrument. The EA must confirm it and can still veto any trade. | All risk caps, permissions and safeguards. The operator can request Off at any time. |
| **Auto-paused: target or daily drawdown** | New entries stop at either limit and stay locked even if equity moves back inside the boundary. Pressing On cannot clear the lock. | Management of existing positions; the drawdown emergency action is a separate policy to approve before order-capable use. Paper may continue under its own limits. |
| **Recovering / day unverified** | No new entries. A connection returning, local date change, commercial rollover, or fresh quote is not a daily reset. | Keep available protection and display missing evidence. A verified broker midnight establishes the new day; after restart or interrupted coverage, reconcile and require fresh manual arming. |

“Stop level” in this check is the existing **account-wide 40% daily drawdown from peak equity**, including floating P/L. A single position's stop-loss is separate. The daily target is unchanged: **+1,500%** of starting daily equity, i.e. **$10 → $160** at equality in the fixture. These are configured protections/targets, not forecasts or fill guarantees.

The future dashboard must distinguish **requested** from **confirmed** state. While disconnected it cannot claim Off has been applied or outstanding entry orders have been cancelled. Once supported and authorized, handle EA-owned pending entries and reconcile any race fills without disturbing existing stops. The EA, not the website, owns the final decision. The ordinary switch is not MT5's Algo Trading button or the separate emergency control.

## Paper is not broker demo or live

Use a virtual balance, positions and ledger with their own risk state. For the comparable baseline, use the same selected instrument and strategy rules as live. Evaluate valid signals even when no live order is taken, record why live didn't enter, and log paper wins, losses, rejections and data gaps. The ordinary Off switch keeps the system running; a power, terminal or data outage is a gap, not an observed market interval. Label all results **Paper / Simulated**. Future modeled fills must use side-correct prices and account for spread, fees, slippage and delay without counting the same cost twice. Don't invent fills for stale/missing data. Never let simulated profits or a paper day reset affect the actual account's latches. Real demo fills would come from a separately authorized broker demo test; this does not start one.

## What passed in Arena

- **11 tests** passed. Manual Off and Auto arm, equality at both daily stops, rejection of early/stale resets, and fail-closed checkpoint restore were checked. A $150 equity peak stopped at **$90.00**, not $90.01; a $10 start latched at **$160.00**, not $159.99.
- **Simulated weekend restart:** both stops were triggered before a fictional outage. After writing a temporary checkpoint, closing it and restoring a new model, the saved peak and both locks survived an unverified midnight, reopening and a backdated mark. A later verified fictional midnight established a new baseline; it did not arm entries. Reconciliation and a fresh arm were still necessary.
- **Separate paper results:** starting from a virtual $10, two supplied estimates gave **+$0.72** while Off and **−$0.40** after auto-stop, after the fixture's modeled costs. The paper balance ended at **$10.32**. The fictional account checkpoint and its latches did not change; unusable data and duplicate outcomes were not booked. This is arithmetic on supplied estimates, not a strategy performance result or a simulated fill engine.
- Regressions passed: **7** offline weekend tests, **23** legacy sizing tests, **46** v0.1 and **59** v0.2 portable mapping checks. Both compile-only handoffs, Offline Replay v0.8 and the Sample History database were unchanged.

## Reproduce and scope

From the project root:

```sh
python3 -m unittest discover -s EA/Tests/OfflineEntryControl -v
```

[Fixture](../../EA/Tests/OfflineEntryControl/entry_control_fixture.py) · [Tests](../../EA/Tests/OfflineEntryControl/test_entry_control_fixture.py).

The checkpoint tests validate a bounded synthetic JSON record, not production persistence, authentication, crash durability or broker time. Clock, coverage and reconciliation evidence are supplied by test cases. There is no account data, fill estimation from a live feed, pending-order execution, dashboard deployment or new HP task. Cash-flow rules, durable native recovery and the emergency action remain unproven. Stage 1 remains open; data, demo and live permissions are unchanged.
