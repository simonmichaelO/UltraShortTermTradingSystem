# Native daily safety policy — contract and evidence

## Contract recorded before implementation

This increment implements a pure, no-I/O daily-policy reducer, not a clock provider, persistent
store, scheduler, emergency executor or entry authority. Existing Paper day logic stays unchanged.
The Master Specification requires floating-inclusive peak equity, a latched 40% peak drawdown,
a latched 16× starting-equity target, and verified broker-server midnight. Cash-flow rebasing
remains owner-deferred; deposits/withdrawals or incomplete cash coverage block policy progression.

The caller supplies independently established day identity, positive starting/peak equity and
prior sticky latches. The reducer cannot establish that provenance: restoring caller bytes is
not authenticated recovery. Unknown state cannot bootstrap from a mid-day observation. It accepts
only same-day, strictly increasing complete supplied observations with matching account/config,
verified cash coverage and explicitly supplied continuity. Any failure sticks a policy hold,
preserves previous peak/latches and does not reset the day. No reset/re-arm API is provided.
Verified midnight rollover requires a separate, future durable protocol; incrementing a day ID
is not permission to clear latches. Existing target/drawdown latches survive recovery and holds.

At equity <= 60% of peak, including exact and fractional-cent boundaries, latch drawdown and
request emergency assessment. At equity >= 16× starting equity, latch target. Arithmetic must
remain safe at signed-long bounds. Equity includes floating P/L and costs as a supplied contract,
not an independently verified fact. Drawdown requires emergency assessment, not an invented close
policy. Target requires continued management; flat target state requests monitoring only. Every
result blocks entry authority. Neither complete state nor no latch can arm an entry.

Tests must compile actual guarded source with UBSan/warnings-as-errors, exercise rejection, sticky
state, exact/fractional boundaries and max arithmetic, and kill successfully executed semantic
mutations. No MT5, terminal, network, orders, native-platform or persistence evidence is implied.

## Evidence

`python3.13 -B EA/Tests/Stage2DailySafety/check_daily_safety.py` exits **0**:
**452 assertions / zero failures**, **21/21 successfully compiled and executed semantic mutants**
fail the intended assertions, and three repeated fresh-process runs agree. These repeats do not
exercise persisted state or process-death windows. Exact guarded native header, C++17, UBSan and
warnings-as-errors; no MQL5/Windows compilation claim. Log:
`/home/user/paper-runtime/daily-safety-final.log`.

Fresh broad run `python3.13 -B EA/Tests/run_offline_checks.py` takes about **672 seconds**, exits **1**:
all 23 offline unittest suites (986 units), five foundation guards and all **24 EA script checks**
pass, including prior owner/proof/archive/backup/protection/account-safety tests and mutations.
It then stops at Backend workspace mutation collection: missing `fastapi`; that mutant did not
execute and is not counted as killed. No complete-run or fresh Backend/frontend qualification
claimed. Existing build/browser dependency failures remain unresolved; no installation or network
request was made. Log: `/home/user/paper-runtime/daily-safety-full.log`.

The initial daily checker found a nonunique hold-mutation anchor; the anchor was narrowed to the
rejection branch before the successful final run. The nonexecuted attempt is not counted.

## Integration remaining

The later [daily owner integration](Stage2DailyOwnerChecks.md) now invokes this unchanged reducer
from the recovery owner with snapshot commit-before-publication and portable process-death tests.
No EA invokes the owner. Authenticated production custody/storage and qualified supplied
broker-time/equity/cash observations remain required. Rollover, cash-flow policy approval, independent
scheduling, notification and emergency execution remain open. Until these exist, this module
cannot enforce the daily rule on an account. Full product and Stage 2 remain incomplete.

All pre-existing headers, test fixtures/checkers (except the runner registration), protected EA,
Backend/Frontend/Paper source and data remain byte-identical to the preceding local commit.
No risk setting, gate, order/terminal/EX5 operation, operator task or remote push changed.
