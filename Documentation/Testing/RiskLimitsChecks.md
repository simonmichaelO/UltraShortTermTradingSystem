# Authoritative risk-limit baseline checks

## Purpose and scope

The [audit](ProjectAudit-20261212.md) identified three fixture-scale differences from the
[Master Specification](../MasterSpecification.md). This increment supplies a new arithmetic
baseline at the authoritative values without changing those historical fixtures or their
pinned HTML deliverables. It is not Stage 5 enforcement and signs off no trading gate.

Source: [`Backend/app/risk_limits.py`](../../Backend/app/risk_limits.py).
Tests: [`Backend/tests/test_risk_limits.py`](../../Backend/tests/test_risk_limits.py).

| Requirement | Baseline | Boundary behaviour |
|---|---|---|
| Individual calculated trade risk | 10% of equity maximum | At cap fits; one cent above refuses |
| Aggregate open risk | 40% of equity maximum | At cap fits; one cent above refuses |
| Margin utilisation | 70% of equity maximum | At cap fits; one cent above refuses |
| Daily drawdown | 40% below intraday equity high-water | At or below the 60%-of-peak floor triggers the threshold predicate |
| Daily target | +1500% of starting daily equity | Target equity = 16 times start; inclusive at target |
| Simultaneous positions | Default 5 | 4/5 within default; 6 outside default; no override implemented |
| Minimum legal lot | Its calculated risk must fit | Over-cap minimum means NO TRADE; no round-up path |

These percentages are hard ceilings, not sizing targets or evidence of affordability. The
approximately-five position default is not a new immutable risk ceiling: allowing more requires
the justification and controls in the specification, which this baseline does not implement.
No owner risk setting was changed.

## Arithmetic and acceptance

All money inputs are nonnegative integer minor units (called cents in this baseline); reference
equity/day start/peak must be positive. Booleans, floats, strings and missing values are refused
rather than coerced. A future multi-currency caller must verify the account's minor-unit scale
and conversion itself; this module does not supply exchange rates or broker valuation.

Risk comparisons use cross-products, never rounded budgets. `drawdown_floor_cents` is only a
rounded **display** helper; enforcement must use `drawdown_threshold_reached`, which uses the
exact cross-product. Tests cover immediately below, at and above each numeric boundary,
including fractional-cent budgets. An additional sweep checks equities 1 through 500 cents.
The target-percent and target-multiple definitions are explicitly required to agree.

Specification examples are re-walked at their correct scale:

- $10.00 day start -> $160.00 target equity, not $16.00.
- $150.00 intraday equity peak -> $90.00 drawdown floor, not $135.00.
- $10.00 equity -> $1.00 per-entry ceiling, $4.00 aggregate, $7.00 margin.
- If the minimum legal lot's supplied risk is $1.01 on $10.00 equity, refuse it.

## Observed test result

```sh
PYTHONPATH=Backend python3.13 -B -m pytest Backend/tests/test_risk_limits.py -q
# 75 passed
```

Full Backend regression: **240 passed**, including the 165 existing tests. The pinned walkthrough
manifest remains **18/18 OK**. No pinned fixture was rescaled or rebuilt.

## What is NOT implemented

These are **stateless threshold predicates**, not persistent daily latches. No positions are
read, counted or priced; callers supply amounts. This does not yet implement native EA risk
checks, manual-position inclusion, whole-account snapshots, fees/slippage estimation, lot-grid
sizing, cash-flow rebasing, sticky target/drawdown latches, high-water persistence, restart
suppression, verified server-day reset or configured emergency position protection.

The module is not wired into the API, dashboard or an execution path. Legacy fixture-scale
constants remain intentionally isolated and disclosed; they must not be imported as production
policy. Before Stage 5, native constants need parity checks against this baseline, plus stateful
boundary/recovery tests and the operator evidence gates. A returned True is never authorisation
to trade and does not establish that the account can afford a legal size.
