# Integrated supplied-clock daily-risk replay

## Status and authority

The Paper workbench now integrates `EA/Include/USTS/Risk/UstsPaperDay.mqh` with the native-source execution/risk/management path, strict API, immutable workspace inputs, durable replay and a **Daily risk** dashboard. It is not a detached day calculator. It is also **not a completed MT5 product, verified broker clock, production day authority, or stage sign-off**.

No owner action is needed for these automated synthetic tests. Keep Algo Trading off. No terminal read, collector/probe, `.ex5` execution or order is requested or performed.

`day_profile: boundary_replay` is opt-in at experiment/workspace creation and requires `execution_profile: supplied_lifecycle`. The previous `legacy` fixed-fictional-day profile remains the API and new-browser default, preserving earlier fixture behavior. In the Experiments view, **Daily boundary model → Verified-boundary replay** creates a separate dataset. The UI automatically selects the required execution lifecycle for this choice. Choosing immediate execution returns the daily model selection to legacy. A profile cannot be changed through a command on an existing dataset.

## Rules implemented without changing approved risk limits

- The supplied clock starts one minute before a fictional server midnight. A mid-day installation has **no proved day-start baseline or full-day peak**. Existing provisional baseline numbers cannot enable entries.
- A new daily baseline requires two accepted supplied-clock observations, exactly 250 ms apart in both monotonic observation time and server time, bracketing **exact midnight**. The first observation landing at midnight, a late report, a Windows/local-clock inference, reconnect, maintenance or elapsed time alone is insufficient.
- All ten supplied quotes must be fresh at the boundary. Current marked equity, including open floating P/L and booked fees, becomes the new day-start and peak; existing positions and their stops are retained.
- Outstanding pending quantity, uncertain requests, unobserved operations, unmatched-report holds, entry audit/storage/execution faults or unavailable audit/history capacity prevent baseline adoption. Failed adoption does not clear previous daily latches or rewrite the old day key.
- A verified supplied boundary clears **day-specific** target/drawdown latches, requests **Off** and clears entry selection. It never arms entries. Fresh manual selection/Paper authorisation and all normal entry gates are still required.
- The **40% peak-equity daily drawdown**, **16× day-start target**, **10/40/70% individual/aggregate/margin ceilings**, floor-sizing/no-round-up and default five-position limit are unchanged. Daily latches remain sticky when equity recovers or an On request is made. No lifetime shutdown or new emergency flatten policy is introduced.
- Clock/quote coverage loss, same-day restart and explicit withdrawal of day proof retain the last observed baseline/peak/latches, withdraw day authority, and block entries. Reconnect does not fill missing equity history. A later trustworthy supplied boundary may establish a fresh day; a missed boundary cannot be reconstructed from current equity.
- Forward/backward server jumps, disputed mapping version and stale/future observation timestamps latch a clock conflict. There is no automatic conflict-repair or reset command.
- Existing stop/target/trailing management continues on fresh supplied marks independently of daily authority, clock availability, entry mode, selection and entry faults. No missing quote fabricates an exit.

This uses a finite **fiction contract**, not a production broker calendar implementation. In particular, the exact 250 ms cadence, mapping version 1 and fixed supplied origin are fixture inputs, not proposed real-terminal timing requirements or verified timezone/DST facts.

## Cash-flow policy deliberately remains unapproved

The architecture defers agreement on the external cash-flow adjustment rule before order-capable testing. This increment does **not** choose or copy a rebasing formula from historical offline reducers, change the target formula, or assume that a generic “continue” approves a risk policy.

`report_deposit` and `report_withdrawal` retain separate bounded supplied facts, with nonce, direction, integer cents and observation time. They are **unapplied reports**, not an actual deposit/withdrawal or reconciled account balance. Cash, equity, day-start, peak, target and strategy realised P/L do not change. A persistent policy hold withdraws entry authority; restart and midnight cannot approve that policy. Exact duplicates do not double-count; conflicting reports and capacity exhaustion fail closed. The UI explicitly distinguishes reported capital from trading P/L and discloses that the model balance remains unapplied pending policy agreement.

This is an honest unresolved state, not completed deposit-currency/cash-flow accounting. Real broker balance/deal reconciliation, cash-flow-neutral return methodology and the approved risk-baseline adjustment still need implementation/approval.

## Persistence and inspection

The supplied day book retains day key, coverage reason, clock conflict, daily realised starting floor, prior snapshots, daily latches, segregated capital facts and evidence events. Existing SQLite command replay reproduces these facts through the fixed source-bound native subprocess. Service recovery appends restart and revokes same-day coverage/entry authorisation rather than silently restoring it. Duplicate command receipts return current state without repeating capital facts or entry effects. Source-incompatible datasets are preserved/frozen, not migrated or reset.

Bounds are **16 prior-day snapshots, 16 capital facts, 64 daily evidence events**, in addition to existing execution/core bounds. Exhaustion blocks entries and preserves retained records. This is not unlimited native audit retention or production account durability. The main fixture remains bounded to 1,800 supplied seconds, so it does not claim a full real 24-hour validation; native boundary tests supply explicit later-day observations and preserve unknown intervening coverage.

The Daily risk view shows usable baseline vs unproved history, supplied clock/day, retained peak, day realised trading P/L, coverage/clock/policy reasons, separate capital reports, prior snapshots and evidence journal. Desktop capital-hold and mobile missed-midnight flows were exercised and screenshots inspected. Unproved history is labelled **INCOMPLETE**, not promoted to a verified high-water record.

## Executed evidence on delivered code

| Check | Result |
|---|---|
| Exact native-source daily-risk assertions | **77 passed** |
| Compiling semantic mutations | **11/11 detected** |
| New API/profile/archive/workspace tests | **37 passed** |
| Full Backend regression | **427 passed**, two dependency deprecation warnings |
| Offline unit suites | **986 tests / 23 suites passed** |
| Protected scaffold guards | **5 passed** |
| Script checkers | **18 passed** |
| Paper JavaScript unit tests | **15 passed** |
| Chromium browser flows | **14 existing + 2 day/capital = 16 passed** |
| Production frontend build | **Passed** |
| Prior native execution / research / core checks | **137/12**, **163/13**, **64/8** assertions/mutations retained |
| Workspace semantic mutations | **8/8 retained** |

Native cases include exact/incomplete/missed boundaries; local-clock-only refusal; all five clock fault types; fresh/stale marks; original latches through equity recovery/restart; next verified day; capital segregation/dedup/conflict/overflow; pending/unknown/fault/capacity refusal without latch clearing; open floating exposure and independent management. Mutations compile before failing semantic assertions; compile errors do not count as detection.

The first new browser runs failed on test selectors (label-vs-role lookup and exact text inside composed paragraphs); selectors were corrected to the actual accessible combobox/paragraphs. The final complete browser command passed. Existing and new browser suites use separate disposable servers/databases so the production 16-workspace retention limit is not bypassed or reset to accommodate tests.

Full developer reproduction from repository root in the provisioned Linux environment:

```sh
python3.13 -B EA/Tests/run_offline_checks.py
```

```sh
npm --prefix Frontend run test:paper
```

```sh
npm --prefix Frontend run build:paper
```

```sh
npm --prefix Frontend run test:paper-browser
```

The new empty `EA/Tests/IntegratedPaper/UstsPaperDayCompile.mq5` is source-only. It is not permission to compile/attach/run a probe. Portable C++/UBSan and Linux/browser results are not MetaEditor, Windows persistence, real broker midnight or native account-protection evidence.

## Preservation and preview

All **21 prior native `.mqh` files and the protected scaffold** remain byte-exact against `cea15ac`. All **18 frozen standalone deliverable digests passed**. Relative README/Documentation Markdown file links: **528 resolved, zero broken**; whitespace checks passed. The actual preview was rebuilt/restarted using the final day kernel and the same retained SQLite databases. Its API smoke confirmed pre-boundary refusal, boundary-to-Off/deselection and segregated capital without invented profit. All **five** earlier workspaces remained preserved/frozen; no migration, deletion, replacement or automatic resend occurred.

## Full-product work still open

Production native lifecycle/execution/protection/audit/recovery ownership and trusted floors; verified account/session/calendar/timezone/day/cash-flow handling and whole-account/manual exposure; qualified intelligence/probability/scoring/adaptation; authenticated native/API/dashboard command and telemetry bridge; operational security/storage/retention/notifications and Windows packaging; native/staged/demo-forward/readiness evidence all still require work. Safe implementation remains in addition to external evidence gates.

No stage is signed off, no risk setting changed, and T0–T2/T7, D-007 and demo G1/G2/G3 remain unchanged. No terminal/history read, collector/probe, broker send/order, `.ex5` execution, funding, purchase, migration, deployment or GitHub push occurred. The full project remains unfinished.
