# Bounded management-first native cycle — contract first

## Scope and ordering

Add one source-level cycle coordinator around the existing recovery owner. A caller supplies
sources, explicit context/time and a report-only management sink. The coordinator installs no EA,
timer, terminal reader, broker sender, OS watchdog, production provider or entry permission.
It must not call RequestMode, SelectInstrument, PaperEntry or an order-capable interface.

Each non-reentrant invocation does bounded work in this order:

1. Independently review whole-account safety using the existing owner method, regardless of root,
   authority/readiness/fault state. This revokes Paper intent and uses the existing twice-read
   protections. Always deliver the report to the report-only sink before any persistence attempt.
2. Attempt one daily observation/commit via the existing daily-owner method. Management-sink
   refusal does not suppress a potentially important daily drawdown/hold update.
3. Attempt at most one audit drain, and only after a committed daily result. Failure/uncertainty
   is not retried. A refused daily observation can have committed a safety hold: its event may
   still be drained, but it is never a daily acceptance or healthy cycle.

The default sink refuses. Report delivery is not broker-side protection, alert delivery or even
acceptance by the sink unless it returns true. Daily/safety observations are separately checked
sequential views, not one atomic broker snapshot. A supplied sink must not use old suggestions
after their validity window. The cycle never upgrades either view to entry authority.

A reentrant call returns a default-refused report without any source/sink/storage calls. This is
single-thread reentrancy protection, not a cross-process/thread lock. No loop, background retry,
reset, automatic repair or hidden drain-to-empty is permitted. Even emergency safety findings,
sink refusal and ordinary Off state must not skip the independent management review/daily attempt.

After report delivery, a readable owner snapshot must match the supplied account/environment/config
before daily or audit changes are attempted. A mismatch refuses persistence for that cycle.

The final report distinguishes safety review, sink delivery, daily commit/acceptance and audit
acknowledgement. It always blocks entries and requires assessment on any incomplete/refused step.
An unavailable root cannot prevent the initial safety review/sink delivery. An audit failure
cannot erase the already-delivered management report or published daily lock. Capacity exhaustion
remains fail-closed; one cycle is not an unlimited archive or scheduling/durability guarantee.

## Required evidence

Guarded exact native source, portable assertions, compiled/executed semantic mutations, order/
call-count checks and fresh-process crash/reply-loss tests through the integrated cycle.
Preserve old tests, protected EA and Paper source/data. Do not claim Windows/MT5, broker execution,
real provider trust or installed scheduling. Full product/Stage 2 remain unfinished.

## Implemented evidence

`python3.13 -B EA/Tests/Stage2RecoveryOwner/check_management_cycle.py` — **exit 0**, about
**56 seconds**. **92 assertions / zero failures**, **15/15 successfully compiled and executed
semantic mutations** killed by intended assertion failures, and **30 fresh-process host scenarios**.
Log: `/home/user/paper-runtime/management-cycle-final.log`.

Assertions cover normal peak/lock/event integration, explicit Off state and independent management,
management delivery before any authority read or persistence write, unopened/closed/faulted/lost
root/file cases, uncertain reservation, invalid daily/cash holds, unsafe/refused safety sources,
refused/default sink, same-thread reentrancy, scope mismatch and a nonempty audit backlog. Sixty-five
repeated cycles demonstrate one-drain budgeting and fail-closed history exhaustion without losing
initial management delivery. The final report never grants entry permission.

Host scenarios run target, drawdown and hold through the coordinator. Each has normal completion,
four crash windows during the daily transaction, four during the subsequent audit transaction,
and result-delivery loss: **3 × 10 scenarios**. Every cycle-operation process emits the management-delivered marker
before the first persistence attempt, including the crashes. Fresh processes check pending roots,
exact published-candidate sealing, refusal to reconstruct missing bytes, retained daily locks/hold,
queued-versus-drained event state, Off state, rollback refusal and preserved original snapshots.

Actual guarded native headers compile as C++17/UBSan with warnings-as-errors. The report sink and
Linux file/authority implementations are supplied-fiction fixtures. This is not MetaEditor,
Windows filesystem/power-loss, broker-clock, source authentication, notification delivery or actual
position-protection evidence. The initial new assertion harness missed an existing AppendEvent
output argument; corrected only that new call before the successful run. Compiler failures are
never mutation kills.

Fresh broad run `python3.13 -B EA/Tests/run_offline_checks.py` — **exit 1**, about **809 seconds**:
**986 units / 23 suites**, **five foundation guards**, all **26 EA scripts** pass, including previous
source/mutation/process checks unchanged. The runner stops at the first Backend mutation collector,
missing `fastapi`; that mutation did not execute and is not counted as killed. No fresh full-run,
Backend or browser/build pass is claimed. Existing dependency limitations remain unresolved;
no package installation/network request occurred. Log:
`/home/user/paper-runtime/management-cycle-full-final.log`.

## Integration and limitations

This coordinator now invokes existing owner APIs in a bounded source-level sequence. It is **not
called by the protected EA**, has no actual timer/terminal ingestion/OS watchdog, and cannot prevent
a supplied callback/provider from blocking indefinitely. The bounded count of operations is not a
wall-clock latency guarantee. The reentrancy guard is neither a mutex nor a process lease.
Management sinks receive a moment-in-time report before persistence; persistence failure does not
retract an already delivered report, and report delivery is not execution of suggested protection.
Safety/daily views are not asserted simultaneous or reconciled with each other. The source
contracts and sink still require trusted production implementations. Actual emergency policy and
execution remain unimplemented/gated. No unlimited audit rollover/retention/repair is introduced.
Full system and Stage 2 remain unfinished; no gate/risk change, terminal/EX5/order, credential,
operator task, deployment or remote push.

Prior headers, fixtures and checker mutation definitions are preserved; only the existing runner
registration and documentation change. Final review verified **30 earlier native headers byte-identical**, all old tests/fixtures/checkers
unchanged except runner registration, protected EA/ten placeholders/Paper source/data preserved,
**18 frozen deliverable digests valid**, **601 relative Markdown file links resolving** (anchors
unchecked), and whitespace clean. Log: `/home/user/paper-runtime/management-cycle-review-final.log`.
