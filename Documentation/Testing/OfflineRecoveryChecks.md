# Tickframe · two-intent restart check

**D-024 · Offline milestone passed.** A new Python process reopened a closed scratch checkpoint with both unresolved intents, their individual reservations and the partial-fill and withdrawal quantities already observed. It could not arm. The **Recovery Notebook** is a read-only HTML walkthrough of 13 generated events. It is not a live dashboard, a new MT5 handoff or an order interface.

## The fictional case

| Event | Unresolved IDs | Reserved loss / projected margin | Accounted open loss / projected margin | Result |
| --- | --- | --- | --- | --- |
| Restart after an Off receipt | BTCUSD 41, ETHUSD 42 | $1.43 / $5.90 | No confirmed fill | After Off was requested, Auto is refused on restart. The receipt and a contradictory empty working list do not settle either intent. |
| BTCUSD fill races Off | 41, 42 | $1.43 / $5.90 | Fill observed but not confirmed protected | Keep the full reservations; do not add a second risk charge for the same intent. |
| Fresh terminal proof for BTCUSD | 42 | $0.65 / $2.50 | $0.48 / $2.20 | Position 901 is now accounted for once. Tracked total: $1.13 / $4.70. ETHUSD still blocks Auto, even with a fresh day and a matching book. |
| Definitive no-fill withdrawal for ETHUSD | None | $0.00 / $0.00 | $0.48 / $2.20 | Zero pending is not flat. A complete, fresh book proof must still match the protected BTCUSD exposure. |
| Book agrees; earlier daily drawdown lock remains | None | $0.00 / $0.00 | $0.48 / $2.20 | Off is confirmed in the fixture; an Auto request cannot bypass the lock. |
| Verified fictional midnight, fresh book, explicit arm | None | $0.00 / $0.00 | $0.48 / $2.20 | The day reset alone cannot arm. A fresh arm is accepted only after all fixture checks agree. IDs 41 and 42 stay retired. |

The paper example goes from a virtual $10 to $10.32 using two supplied estimates, net of fixture costs. Recording a paper result leaves the recovery checkpoint byte-for-byte unchanged. This is not a market replay, a forecast, or data from a broker demo account.

## Verification

- **25 Python tests passed**, including the subprocess restart and deterministic/export checks. Missing, malformed, oversized, wrong-scope and valid-but-old files fail closed when the independent expected checkpoint head is absent or does not match. A failed replacement leaves the old file and reservations intact; the failed session cannot arm.
- A receipt, unknown ID, incomplete book, duplicate or fresher-numbered but old/backdated/future proof cannot remove a tracked reservation. Fill/withdrawal quantities cannot move backward. A definitive terminal proof must account for the initial volume, leave zero working volume and identify any open fill with matching quantity and confirmed protection. A position ID cannot be counted under both intents. A claimed complete book cannot omit, duplicate or alter an accounted exposure.
- Book and day evidence must be newer than the fixture's restart time and current in its supplied day and three-second evidence window. Restart and evidence expiry revoke arming. With midnight unverified, both daily locks and the known peak persist; verified midnight neither removes outstanding intents nor replaces reconciliation or explicit arming.
- The tests detected all six injected regressions in disposable source copies: arming with one unresolved intent, accepting an unprotected fill, accepting pre-restart evidence, accepting a rolled-back checkpoint, ignoring joined position identity, and arming without a verified day.
- Chromium verified the standalone walkthrough offline: navigation and keyboard use, reload, 320/390/768/1024 px layouts, a sandboxed iframe and zero network requests. It only reads embedded, generated frames.
- Unchanged regressions passed: **41** Python sizing/weekend/day-and-paper tests and **171** portable MQL-shim checks (46 v0.1, 59 v0.2, 66 v0.3). The v0.1–v0.3 `.mq5` handoffs, replay v0.8 ZIP and Sample History database matched their recorded hashes. The v0.3 HP compile is complete as reported; none of the three handoffs was run.

## Reproduce locally

From the repository root, using Python 3:

```sh
python3 -m unittest discover -s EA/Tests/OfflineRecoveryLab -v
python3 -m EA.Tests.OfflineRecoveryLab.build_recovery_lab LocalData/OfflineRecoveryLab/Tickframe-Recovery-Notebook.html
```

The exporter refuses to overwrite an existing file. Open the generated HTML in a normal browser or use Arena’s file preview. There is no setup, account, server, or package install required to view it. SHA-256 of the delivered notebook: `585cd971df76f45c57c96d41ae9e2994e2034b9157f9b2a67c1d352d2001afa5`.

[Fixture ledger](../../EA/Tests/OfflineRecoveryLab/recovery_ledger.py) · [Restart and refusal tests](../../EA/Tests/OfflineRecoveryLab/test_recovery_ledger.py) · [Event generator](../../EA/Tests/OfflineRecoveryLab/build_recovery_lab.py) · [Optional Chromium smoke test](../../Frontend/OfflineRecoveryLab/check_browser.cjs).

## Limits

The test harness supplies the expected revision and digest separately from the restored file. The hash is a content/integrity check, not authenticated storage; if the expected head can also be rolled back, this check cannot detect it. Single writer, test-provided clock/coverage and evidence, and at most one open fill position per settled intent. No shared-store atomicity, power-loss durability, position-change or closing model, native persistence, broker order/deal/position join, correlated exposure model or measured costs are claimed. The tracked amounts are not verified account-wide risk or real symbol specifications.

No broker connection, account diagnostic, collector, executable EA, command path, release or source push. **Stage 1 stays open and no HP action is required.**
