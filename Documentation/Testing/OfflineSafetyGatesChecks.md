# Offline Safety Gate Week

**D-038 · Session, clock, permission, config, audit and latch gates over one synthetic week, no sending.** Open `LocalData/OfflineSafetyGates/Tickframe-Safety-Gate-Week.html` and select **See the week refused**. The [weekend eligibility oracle](CryptoWeekendFeasibility.md) and the [entry-control latch check](OfflineEntryControlChecks.md) each answered one narrow question with supplied facts; this slice puts those same gate families into **one running reducer** that walks six fictional server days and answers a single question per step: *may this hypothetical intent even be evaluated?* It has 112 observations in six sections, 30 recorded intents (**11 fit the review, 19 refused with a named gate**), and needs no install, terminal, server or account.

## What the week is made of

Everything is supplied fiction: one server offset (**UTC+3**), one session table, and a monotone fixture clock that is deliberately *not* the server clock.

| Symbol | Table weekdays (Mon=0) | Table windows | Role in the week |
| --- | --- | --- | --- |
| `FXGOLD` | 0–4 | whole day | The weekday instrument: proved, narrowed to close-only, put into maintenance, closed for the weekend, reopened Monday with a stale quote. |
| `BTCUSD` | 0–6 | whole day | The weekend instrument: the only symbol whose table stays open on Saturday, and the one carried through the outage. |
| `ETHUSD` | 0–4 and 6 | 01:00–23:00 | The disagreement case: an open feed reported against a closed table row, and a window that closes before midnight. |

Day-start equity is **$100.00** and the day target **$160.00** — the checklist's own $100/$160 equality case. Caps are restated as supplied facts (**1% per entry, 4% aggregate, 7% projected margin**) and are never derived from anything the week observes.

## The six sections and what each one proves

| Section | Fixture path | Answer proved |
| --- | --- | --- |
| 1 Wednesday, everything proved | Clock, permission, config bundle, audit row, three feeds, three quotes, an equity mark, an entry review, an arming review, an intensity level and a send intent | With every proof present an entry review **fits** and the week can be **armed**; a review asked before any feed exists is refused for `session_evidence_stale`; a **send** intent is refused before any other gate is read, because the fixture has no send path at all. |
| 2 Friday close-out and maintenance | The terminal reports `close_only` while the table still says open, then `maintenance` | The stricter reading wins and the disagreement is named (`feed_disagrees_with_table`). An entry review is refused; an **exit review still fits** in close-only; once the feed reports maintenance the quote itself is refused and even the exit review is refused. |
| 3 Saturday, the weekend split and the latches | Table closed for FX/gold, an open crypto feed against a closed ETHUSD row, then equity walked $150.00 → $135.01 → $134.00 → $160.00 → $150.00 | Weekend crypto entry fits **on synthetic facts only**; a closed symbol is refused. The drawdown latch fires at exactly the 10% floor ($135.00) and not one cent above it, blocks entries, and **does not block exits**. The target latches at exact equality and stays latched when equity falls back. |
| 4 Outage across the Sunday boundary | A clock leap before any resync, then a resync, an audit row, the day roll, a backup and three restores | While the clock is unsound the week is **disarmed**, and quotes, backups and the day roll are all refused. A restore is refused for a wrong digest, refused for a day never backed up, and accepted only with the digest the backup really filed. |
| 5 Monday reopen, then the config and permission attacks | Reopen with Friday's quote still on the book, then revocation, then three malformed config bundles, then intensity level 3 | A stale quote refuses the entry review until a current one arrives. Revoking the arming permission **disarms immediately** and names its own gate. Duplicate keys, missing keys and a hash mismatch are each named separately; a clean bundle clears the gate again. An intensity level above one is counted as a **refused cap override** and the caps do not move. |
| 6 Tuesday with no audit row | A day roll with no audit row for the day it enters | The roll is refused, entries and stop amendments are refused for `audit_missing_for_day`, and the latches stay where the last proved day left them (observed day **106**, latched day **105**). An **exit review still fits** once a current quote exists: losing the audit trail stops new risk, it does not stop managing the risk already on the book. |

## Why the gates are shaped this way

- **An exit is judged on a shorter list than an entry.** Closing exposure is refused only by an unsound clock, an unavailable journal, the session mode itself and a missing current quote. Latches, a missing config bundle, a missing audit row and a revoked arming permission all stop new entries but never stop the review of an exit — otherwise a protection would trap the position it was meant to protect.
- **A session fact can only narrow the table, never widen it.** The effective mode is `stricter(table, feed)`; an open feed against a closed table row still reads closed, and the disagreement is reported rather than averaged away. Session evidence ages over **30 s**, a quote over **3 s**, so a proved session cannot be reused as a proved price.
- **Nothing is armed on an assumption.** Entries and arming require *current* session evidence; a table-only reading is marked unproved and refused. Arming additionally needs the permission, a fully open session, the config bundle and the audit row at the same instant, and any clock fault or day roll drops it.
- **The clock is a proof, not a reading.** A repeated second is benign; a rollback, a leap beyond **5 s** or a non-integer second makes the week unsound until a monotonic resync arrives. While unsound, nothing that depends on the day number — quotes, backups, day rolls, restores, intents — is accepted.
- **Latches are sticky and only a proved day roll clears them.** The peak never follows equity down, the drawdown latch fires at `equity × 100 ≤ peak × 90`, the target latch fires at exact equality and survives a fall, and a roll needs both a sound clock and an audit row for the day it enters. A mark belonging to an unrolled day is refused rather than silently booked.
- **Caps are constants of the fixture.** They come from day-start equity alone; an intensity level, a session fact or an equity mark cannot widen them, and an attempt is counted.
- **Recovery is digest-bound.** A backup files the latched day's state under that day with a digest of its own contents; a restore needs that day, that digest and a sound clock. Two of the three restores in the week are refused and counted.

## Verification

- **52 new tests** passed: the supplied week facts and every journal row shape; the session reading (stricter-of-two, windows, weekdays, table-only, stale feed, the two different freshness windows); clock soundness and its consequences; latch boundaries including the one-cent case and target equality; permission, config and intensity gates; the intent gate bundles including the exit exemption; a full replay asserting the exact gate list for **all 30 intents**; the end-state review, fault injection and proof rows; and journal persistence with twelve distinct tamper attacks, each pinned to the message its own guard produces. The seventeen offline Python suites total **439 tests**. **165 Backend tests** (one dependency deprecation warning), the **66 portable C++ no-send checks** and the **46 + 59 symbol-mapping checks** passed.
- A persistent mutation battery ([`mutation_battery.py`](../../EA/Tests/OfflineSafetyGates/mutation_battery.py)) injected **47** deliberate regressions into disposable copies and caught **47/47**: preferring the looser session fact, letting a feed widen a session, ignoring the table's windows or weekdays, session evidence that never ages, an unproved table treated as proved, accepting a clock leap or rollback, keeping the week armed while unsound, accepting quotes while unsound or in a closed session, a backwards resync, an exit judged on the entry gates, an exit needing a fully open session, a stale or inverted quote accepted, a send intent judged like any other, an exclusive or 5% drawdown floor, a peak that follows equity down, a target that unlatches, a mark from another day, a day roll without audit or without resetting latches, revocation that keeps the week armed, an unknown permission state, each of the three config failures accepted, a missing audit row that blocks nothing, an intensity level that lifts the caps, caps that move with intensity, a backup taken while unsound, a restore that skips the digest or invents a backup, every journal digest and staleness check, an unknown symbol, an inverted session window, a target below day-start equity, a non-positive price, and a fixture week that drops its maintenance refusal. Three further guards — `load()`'s replayed-symbol-name comparison, `_anchor`'s unmatched-feed cross-check and the backup-day list inside the audit proof row — were mutated and confirmed **inert**; they are kept as documented defense in depth. The originals were restored and hash-verified, and the baseline re-ran green.
- Chromium verified the actual deliverable: 112 observations and six sections, every frame's counter, outcome, gate badges and intent badge compared against the reducer's own replay, 44 targeted text proofs, section navigation, pager, arrow keys, jump select, reload, 320–1440 px layouts with no horizontal overflow, the script-only preview iframe and zero external requests. A scrubber asserted that no reducer code or `null`/`undefined`/`NaN` reaches the rendered text. The export is deterministic: **296,821 bytes**, SHA-256 `497340a95adce7446d8b8a51ed37eb86f09d4b2da20a7c52cd47900152b97113`, byte-identical across builds.
- All eleven prior standalone HTML reviews still rebuild byte-for-byte. The v0.8 release, D-029 source bundle, Sample History DB and compile-only handoffs are unchanged.

## What this does not prove

The session table, the server offset, the quotes, the permissions, the config bundle, the audit rows and every equity mark are **supplied fiction**. Nothing here verifies an Exness symbol specification, a real trading session, a server clock, a calendar, an account mode, a hedging permission or a broker maintenance window, and none of it is Stage 1 evidence. The reducer answers whether a hypothetical intent may be *evaluated*; it never prices, sizes, schedules, sends, amends or cancels anything, and a "fits the review" answer is not an approval. Stage 1 remains open on the operator side: the ten account-specific specifications, the two crypto instruments, the day/session boundaries and the account flags are still unverified, and this fixture is explicitly the offline-only exception the checklist allows when a native probe is not permitted.

**No operator action is needed.** Private GitHub backup stays paused until the owner asks. No native runtime, `.ex5`, Windows/MetaEditor check, MT5 connection, broker access, release or deployment. Stages 1, 4 and 6 remain open. The one-time diagnostic stays on hold and recurring Exness recording is blocked.

## Reproduce

From the repository root with Python 3.13 and the existing Backend test dependencies:

```sh
PYTHONPATH=Backend python3.13 -m unittest discover -s EA/Tests/OfflineSafetyGates -v
PYTHONPATH=Backend python3.13 -m EA.Tests.OfflineSafetyGates.mutation_battery
PYTHONPATH=Backend python3.13 -m EA.Tests.OfflineSafetyGates.build_review LocalData/OfflineSafetyGates/new-review.html --check
node Frontend/OfflineSafetyGates/check_browser.cjs LocalData/OfflineSafetyGates/Tickframe-Safety-Gate-Week.html <chromium> [capture-dir]
```

The exporter refuses to overwrite a file, and `--check` discovers and runs every offline suite first. [Gates](../../EA/Tests/OfflineSafetyGates/gates.py) · [Journal](../../EA/Tests/OfflineSafetyGates/journal.py) · [Fixture week](../../EA/Tests/OfflineSafetyGates/cases.py) · [Fixture tests](../../EA/Tests/OfflineSafetyGates/test_safety_gates.py) · [Browser check](../../Frontend/OfflineSafetyGates/check_browser.cjs).
