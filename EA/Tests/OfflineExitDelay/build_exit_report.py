"""Export the controlled exit-delay cases as a deterministic Markdown report."""

import argparse
from hashlib import sha256
from pathlib import Path

from EA.Tests.OfflineExitDelay.exit_cases import CASES, HORIZON


def usd(cents):
    amount = abs(cents)
    return f'{"−" if cents < 0 else ""}${amount // 100:,}.{amount % 100:02d}'


def report_bytes():
    runs = {case.key: case.run() for case in CASES}
    rows = []
    for case in CASES:
        run = runs[case.key]
        if len(run.trades) == 1 and run.open_exposure is None:
            trade = run.trades[0]
            exit_obs = trade.exit_observation
            priced = f't={trade.closed_second}'
            net = usd(trade.net_cents)
        elif not run.trades and run.open_exposure is not None and run.open_exposure.exit_observation is not None:
            exit_obs = run.open_exposure.exit_observation
            priced, net = '—', '**Open; no realized exit**'
        else:
            raise RuntimeError(f'Unexpected trade count for controlled case {case.key!r}.')
        times = f't={exit_obs.trigger_quote.second} → t={exit_obs.eligible_second} → {priced}'
        rows.append(f'| {case.label} | {times} | {exit_obs.missing_seconds} | {net} |')
    now = runs['immediate'].trades[0]
    late = runs['worse'].trades[0]
    gap_run = runs['missing_due']
    gap = gap_run.trades[0]
    first_missing, next_observed = gap_run.gaps[0]
    eligible = gap.exit_observation.eligible_second
    extra_wait = gap.closed_second - eligible
    unpriced = runs['unresolved']
    exposure = unpriced.open_exposure
    if unpriced.marked_ending_cents is not None or gap.closed_second != next_observed or eligible >= next_observed:
        raise RuntimeError('Controlled case no longer represents a missing eligible quote.')
    excess = abs(gap.net_cents) - gap.entry_risk_cents
    return f'''# Tickframe · delayed exit stress

**D-026 · Paper simulation only.** An observed stop is not a fill. The replay now records *when a trigger was first seen*, *when it becomes eligible for simulated pricing*, and *which observed quote was actually used*. It does not transmit or simulate acknowledgement of a broker instruction.

## Six controlled cases

These are {HORIZON}-second synthetic EURUSD tapes with the same initial paper entry. Times are elapsed fixture seconds, not MT5 or broker timestamps. **Unpriced does not mean zero loss or a flat position.**

| Case | Trigger → eligible → priced | Missing seconds while waiting | Closed paper P/L |
| --- | --- | ---: | ---: |
{chr(10).join(rows)}

On the **same worsening tape**, the immediate and two-second cases lost **{usd(abs(now.net_cents))}** and **{usd(abs(late.net_cents))}** respectively after costs. Both started with the same modeled entry risk of **{usd(now.entry_risk_cents)}**; that estimate is not a cap on realized loss. The separate bounce case still closes once at the eligible quote, even though the price moves back above the stop.

### What happened in the gap case

1. The stop was observed at **t={gap.exit_observation.trigger_quote.second}**. No close was booked on the trigger alone.
2. There were no quotes from **t={first_missing} through t={next_observed - 1}**, including the eligible second **t={eligible}**. No price, mark, or fill was invented. The virtual position occupied its slot throughout the gap.
3. Under this paper stress assumption, the replay priced the exit at the first later quote, **t={next_observed}**: **{extra_wait} seconds** beyond eligibility. The after-cost loss exceeded the entry-risk estimate by **{usd(excess)}**. The tape cannot establish what happened during those missing seconds, and the result is not an estimate of what a broker actually filled.

**When no eligible quote returned**, the open paper exposure kept its **{usd(exposure.entry_risk_cents)} original loss estimate** and **{usd(exposure.projected_margin_cents)} projected margin**. Cash was **{usd(unpriced.cash_cents)}** after the entry fee, with no exit fee, realized exit or ending equity mark. A quote before eligibility can support a floating mark, not a close. If the first stop is only seen after a gap, the model timestamps that observation and does not backdate it.

## Safety and accounting rules checked

- The first exit reason and eligibility time stay fixed. A later stop breach can be recorded while another exit reason is waiting, but does not create a second close. The original stop is not moved. No same-tick reopen.
- Each case uses the first valid observed bid (long) or ask (short) at or after eligibility, with supplied slippage. This is a **pricing assumption for the paper replay**, not a proposed live stop delay, retry policy, or guarantee of fill. No synthetic tape-end liquidation can bypass the delay.
- The cost bridge separates entry and exit midpoint drift, spread, slippage and fees without charging a cost twice. A change in the trigger-to-final exit value can include spread/slippage changes, not just the midpoint movement. The paper daily lock can latch while the position waits; it does not change the independent account trace or define an emergency order policy.
- Immediate-exit behavior remains the default. The earlier Paper Replay report reproduces byte-for-byte. Partial or ambiguous real exits, actual broker protection and native restart/clearing are not verified here. **Stage 1 stays open. No HP action, MT5, broker connection, chart test, or new release.**

## Reproduce

From the project root with the existing backend dependencies (Linux/macOS):

```sh
PYTHONPATH=Backend python3 -m unittest discover -s EA/Tests/OfflineExitDelay -v
PYTHONPATH=Backend python3 -m EA.Tests.OfflineExitDelay.build_exit_report LocalData/OfflineExitDelay/new-report.md
```

The exporter requires a new path and will not overwrite an existing report. [Fixed cases](../../EA/Tests/OfflineExitDelay/exit_cases.py) · [Tests](../../EA/Tests/OfflineExitDelay/test_exit_delay.py) · [Paper runner](../../EA/Tests/OfflineShadowReplay/shadow_runner.py) · [Previous paper replay](../../Documentation/Testing/OfflineShadowReplayChecks.md).
'''.encode('utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.output.suffix.lower() != '.md':
        parser.error('Use a .md output path.')
    payload = report_bytes()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('xb') as handle:
        handle.write(payload)
    print(f'Offline exit report: {args.output}\nSHA-256: {sha256(payload).hexdigest()}')


if __name__ == '__main__':
    main()
