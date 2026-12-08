"""Export a deterministic report from the bounded fictional partial-close case."""

import argparse
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from EA.Tests.OfflinePartialClose.close_cases import FIRST, POSITION, SECOND, SEED, proof_for
from EA.Tests.OfflinePartialClose.close_ledger import PartialCloseSession, save_checkpoint


def usd(cents, signed=False):
    value = abs(cents)
    sign = '−' if cents < 0 else '+' if cents > 0 and signed else ''
    return f'{sign}${value // 100:,}.{value % 100:02d}'


def lots(millionths):
    unit, fraction = divmod(millionths, 1_000_000)
    return f'{unit}.{f"{fraction:06d}".rstrip("0").ljust(2, "0")}'


def expect(actual, wanted):
    if actual != wanted:
        raise RuntimeError(f'Fictional close case: expected {wanted!r}, got {actual!r}.')


def report_bytes():
    rows = []
    with TemporaryDirectory(prefix='tickframe-partial-report-') as tmp:
        path = Path(tmp) / 'partial.fixture.json'
        digest = save_checkpoint(path, SEED)
        session = PartialCloseSession(path, POSITION.scope, digest, 10)

        def capture(label):
            a = session.book.accounting()
            rows.append(f'| {label} | {lots(a.closed_e6)} | {lots(a.remaining_e6)} | {lots(a.working_e6)} | '
                        f'{usd(a.realized_cents, True)} | {usd(a.modeled_loss_cents)} / {usd(a.projected_margin_cents)} |')
            return a

        capture('Before any deal is confirmed')
        expect(session.advance(11), True)
        receipt = replace(proof_for(SEED, 1, 11), complete=False)
        expect(session.reconcile(receipt), 'receipt_not_accounting')
        capture('Receipt only')
        expect(session.advance(13), True)
        expect(session.reconcile(proof_for(SEED, 2, 13, (FIRST,))), 'partial_evidence_booked')
        first = capture('First verified deal')
        session = PartialCloseSession(path, POSITION.scope, session.digest, 16)
        expect(session.close_veto, 'fresh_close_proof_required')
        expect(capture('After restart: last verified snapshot'), first)
        expect(session.advance(17), True)
        bad = replace(proof_for(SEED, 3, 17, (FIRST,)), remaining_e6=0, stop_confirmed=False, stop_points=None)
        expect(session.reconcile(bad), 'inconsistent_close_proof')
        expect(capture('Unexplained zero position rejected'), first)
        expect(session.advance(18), True)
        expect(session.reconcile(proof_for(SEED, 4, 18, (FIRST, SECOND), terminal=True)), 'close_reconciled')
        final = capture('Both deals joined; original stop verified on remainder')
        expect(session.close_veto, None)
        expect(session.advance(19), True)
        expect(session.reconcile(proof_for(SEED, 5, 19, (FIRST, SECOND), terminal=True)), 'close_reconciled')
        expect(capture('Same deals reported again'), final)

        full_plan = replace(SEED, plan=replace(SEED.plan, volume_e6=POSITION.volume_e6))
        digest = save_checkpoint(path, full_plan)
        tiny = PartialCloseSession(path, POSITION.scope, digest, 10)
        expect(tiny.advance(13), True)
        fragment = replace(FIRST, volume_e6=50_000)
        expect(tiny.reconcile(proof_for(full_plan, 1, 13, (fragment,), terminal=True, withdrawn=10_000)), 'close_reconciled')
        expect(tiny.close_veto, 'residual_grid_review')
        residual = tiny.book.accounting()

    deal_rows = '\n'.join(
        f'| {leg.deal_id} | {lots(leg.volume_e6)} | {usd(leg.gross_cents, True)} | {usd(leg.entry_fee_share_cents)} | '
        f'{usd(leg.exit_fee_cents)} | {usd(leg.net_cents, True)} |'
        for leg in final.deals
    )
    return f'''# Tickframe · partial-close recovery

**D-027 · Offline, paper evidence only.** The mock close finished, but the position was not flat. The restart test used a new Python process to reload the first booked leg and the open exposure together, then record one additional verified deal without double-counting the first. Nothing was sent to, retried on, or cancelled at a broker.

## What survived the restart

One fictional EURUSD position starts at **{lots(POSITION.volume_e6)} lots**, with a pre-recorded mock close for **{lots(SEED.plan.volume_e6)} lots**. Minimum close request and volume step are **{lots(POSITION.min_e6)}** and **{lots(POSITION.step_e6)}** lots for this fixture only. These are last-verified paper records, not current account equity or broker specifications.

| Evidence | Lots closed | Lots still open | Close lots unresolved | Realized P/L | Remaining modeled loss / projected margin |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
{chr(10).join(rows)}

The restart restored the first deal (501), realized P/L and both remaining reservations, but not proof freshness. Deal 502 occurred during the gap. A fresh cumulative snapshot joined the two deals to the same close and position, with **{lots(final.working_e6)}** lots working, **{lots(final.withdrawn_e6)}** withdrawn, and **{lots(final.remaining_e6)}** still open at the original stop in the fixture. Repeating the same deal history under a newer revision changed neither the realized P/L nor the remaining reservations.

The quantity checks follow two separate totals: **closed + still open = original position**; **closed + working + withdrawn = planned close**. A receipt alone proves neither a fill nor a change to those quantities.

## After-cost P/L versus cash

| Deal | Lots closed | Gross P/L | Entry fee share | Exit fee | Net realized |
| --- | ---: | ---: | ---: | ---: | ---: |
{deal_rows}

- The **{usd(POSITION.entry_fee_cents)}** entry fee was paid in full at open. The closed legs' shares are P/L attribution, not new debits. Cumulative integer allocation leaves **{usd(final.unallocated_entry_fee_cents)}** with the open slice. Supplied executed prices are not charged a second spread or slippage adjustment.
- Paper cash is **{usd(final.cash_cents)}**: **{usd(POSITION.starting_cents)}** starting cash plus **{usd(final.realized_cents, True)}** realized P/L, less the open slice's entry cost. No floating value or equity mark is inferred.

## Refusal and remainder checks

- A planned **0.05**-lot close of **0.06** would leave **0.01**, below this fixture's **0.02** minimum. The plan is refused, not rounded into a full close. If a **separate full-close fixture** definitively reports only **0.05** executed and **0.01** withdrawn, the verified **{lots(residual.remaining_e6)}-lot** residual stays on the book with **{usd(residual.modeled_loss_cents)} / {usd(residual.projected_margin_cents)}** of modeled loss/projected margin and a grid-review veto. A step-aligned execution fragment is not itself a new request.
- Missing, stale, foreign, conflicting or incomplete close evidence does not release known exposure. A snapshot's observation time must be after the session opened and at most three fixture seconds old. It cannot omit, change or duplicate a confirmed deal, or add a deal dated within an earlier complete snapshot. These are synthetic evidence rules, not broker timing policy.
- Fully verified deal quantities can be booked even if the remainder's stop is unconfirmed. A missing or mismatched stop keeps the close-side veto in place; no stop is moved. Even a clear close-side check **does not arm Auto** or replace day, account, or reconciliation gates.
- The single scratch writer uses bounded data and an independently supplied digest. An injected replacement failure preserved the previous checkpoint. A digest is not authenticated storage or proof of power-loss durability. Residual loss and margin are proportional shares of the original model, rounded up to a cent; they are neither evidence of actual protection nor loss guarantees. Native storage, real deal histories and cross-symbol margin are outside the check.

**No HP action or MT5 session is needed. Stage 1 remains open.** Earlier compile-only handoffs and paper reports stay separate.

## Reproduce

From the project root:

```sh
python3 -m unittest discover -s EA/Tests/OfflinePartialClose -v
python3 -m EA.Tests.OfflinePartialClose.build_close_report LocalData/OfflinePartialClose/new-report.md
```

The exporter will not overwrite an existing report. [Fixture ledger](../../EA/Tests/OfflinePartialClose/close_ledger.py) · [Restart and fault tests](../../EA/Tests/OfflinePartialClose/test_close_ledger.py) · [Prior exit-delay check](../../Documentation/Testing/OfflineExitDelayChecks.md).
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
    print(f'Offline partial-close report: {args.output}\nSHA-256: {sha256(payload).hexdigest()}')


if __name__ == '__main__':
    main()
