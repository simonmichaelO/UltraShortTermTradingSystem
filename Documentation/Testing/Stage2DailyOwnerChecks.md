# Durable daily-policy integration — contract first

## Contract

Integrate the native daily reducer into the existing no-send recovery owner. Do not create a
second root, new bootstrap/reset API, or weaken old recovery tests. The existing independently
retained authority/root, reservation, snapshot publication and seal/readback protocol owns writes.
Production authority, clock and broker-equity providers remain absent and default-refusing.

The daily source receives the exact current root and supplies a whole observation. Read it twice;
compare every field exactly and revalidate authority/files before committing. Derive starting
state only from the committed retained checkpoint, scope/config, event timestamp high-water and
sticky lifecycle fault. No caller-supplied peak/start/latches. Same day only; no cash rebasing.

For valid stable observations, compute the native reducer, increment the retained checkpoint
floor by one, preserve baseline/day, update peak/latches, and enqueue an account-wide checkpoint
event in the same lifecycle snapshot. Report accepted only after independent reserve, local
publication, seal and exact root readback succeed. Revoke local Paper requests on every attempt.
A complete under-limit report still blocks entry and preserves independent management eligibility.

Missing/changed/invalid observations commit a conservative sticky lifecycle fault and refusal
event, preserving checkpoint peak/latches/floor. Report emergency/hold, never accepted. Failure to
persist or verify freezes the owner and keeps report refused/emergency. No silent retry after an
uncertain outcome. A lifecycle fault is deliberately broader than a daily hold; no repair API is
added. Use the retained timestamp for refusal events, not invalid/untrusted supplied time.

No daily update is allowed to bootstrap, clear a prior lifecycle fault, reset day/start/target/
drawdown, or write around an unavailable root/authority. Independent protection-review APIs stay
available even if daily persistence is unavailable. Sources are contracts, not authenticated
account observations; this does not install an EA or make broker evidence real.

## Required evidence

Actual guarded source compilation, portable assertions, executed semantic mutants and fresh host
process death/reply-loss windows including pending-root recovery. Old tests and fixtures preserved.
Native Windows/MT5/filesystem durability, midnight/cash policy, providers and emergency execution
remain separate unfinished requirements.

## Implemented evidence

`python3.13 -B EA/Tests/Stage2RecoveryOwner/check_daily_owner.py` — **exit 0**, about
**53 seconds**: **71 assertions / zero failures**, **16/16 compiled and executed semantic mutants**
killed by intended assertion failures, plus **18 host scenarios**. Log:
`/home/user/paper-runtime/daily-owner-final.log`.

- Valid observed peaks, exact 40% drawdown and 16× target update retained checkpoint generation
  and the same snapshot's event queue; every attempt revokes local Paper requests.
- Missing/default source, both read failures, invalid scope/config/day/time/equity, cash changes,
  coverage/continuity loss and all ten second-read field changes commit a sticky lifecycle hold.
- Subsequent good observations cannot clear the persisted hold. Prior target/drawdown latches
  survive a cash-policy hold. Source-induced authority changes and local-file loss fail revalidation
  before any candidate write. Unopened owner does not call the source or write.
- Definite and uncertain reservation/commit results never expose an accepted report on failure.
  The independently retained pending/committed floor remains spent where publication occurred.
- Target, drawdown and hold each run normally and die at reservation, before/after snapshot
  publication, after independent root commit and after result delivery: **3 × 6 scenarios**.
  Pending roots cannot be opened normally. Exact published candidates can be sealed; missing
  candidates cannot be reconstructed. Fresh-process verification retains peak/latches/hold,
  Off state and management eligibility. Snapshot rollback is rejected without recovery writes.

These are actual guarded headers compiled as C++17 with UBSan and warnings-as-errors, using
explicit Linux test-only file/authority shims. They are **not** power-loss, physical-media,
Windows/MT5, broker-clock, source-authentication or installed-EA evidence.

Fresh broad regression `python3.13 -B EA/Tests/run_offline_checks.py` — **exit 1**, about
**762 seconds**: **986 units / 23 suites**, **five foundation guards**, and all **25 EA scripts**
pass. Original owner/proof/archive/backup/protection/account-safety checks and process windows,
plus the original daily reducer's 452 assertions / 21 mutations pass unchanged. The full runner
then stops at Backend workspace mutation collection, missing `fastapi`. That Backend mutation
did not execute; no full regression or fresh Backend/build/browser pass is claimed. No package
installation or external request was made. Log: `/home/user/paper-runtime/daily-owner-full-final.log`.

Development-only failed attempts: expected assertion count initially off by one; host fixture
initially included memory-only setup; rollback probe initially targeted the previous rather than
current post-restart generation. Corrected the new harness only, then ran the final suite and
fresh broad regression. Nonexecuted/failed harness attempts are not counted as mutation kills.

## Preservation and remaining work

The only earlier native header changed is `UstsRecoveryOwner.mqh` (new include and method).
The original daily core, other headers, old fixtures/assertions/checker mutation definitions,
protected non-runnable EA, ten placeholders, Backend/Frontend/Paper source and LocalData are
preserved. The existing loader's finite source whitelist and runner registration are extended;
no old test is removed or weakened. Final review confirmed **29 earlier headers exact except the owner**, original owner mutation
definitions AST-identical, all old tests exact except finite loader/runner changes, **18 frozen
deliverable digests valid**, and **595 relative Markdown file links resolving** (anchors unchecked).
Whitespace review passes. Log: `/home/user/paper-runtime/daily-owner-review-final.log`.

This is **source-level durable owner integration, not installed daily enforcement**. Authority and
observation providers still default-refuse. Authenticated independent custody/anti-rollback,
qualified Windows storage and broker-day/equity/cash providers, verified rollover, owner-approved
cash/emergency policies, mandatory runtime scheduling and real account-protection execution
remain unfinished. The broad sticky lifecycle hold has no reset/repair API; recovery is not
permitted to silently clear it. Queue/history capacity remains bounded and exhaustion blocks.
No terminal/account reads, EX5/MT5 runs, orders, credentials, deployment, risk/gate change or push.
Full system and Stage 2 remain unfinished.
