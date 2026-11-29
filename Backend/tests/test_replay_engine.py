"""Golden, fault and boundary checks for the offline engine, not broker results."""

from hashlib import sha256
import json

import pytest
from pydantic import ValidationError

from app.replay.engine import LOOKBACK, replay, replay_tape
from app.replay.market import INSTRUMENTS, SCENARIOS, Quote, aggregate_bars, make_tape
from app.replay.model import ReplayInput, ReplayResult
from app.replay.risk import DayGuard, size_entry


@pytest.mark.parametrize('scenario,net,trades,rejected,ticks,dd', [
    ('baseline', 11_658, 10, 0, 360, 548),
    ('wide_spread', 0, 0, 32, 360, 0),
    ('feed_gap', 11_030, 10, 0, 337, 548),
    ('volatile', -14_165, 12, 1, 360, 2053),
])
def test_seed_42_golden_tapes(scenario, net, trades, rejected, ticks, dd):
    inputs = ReplayInput(scenario=scenario)
    a, b = replay(inputs), replay(inputs)
    assert a.model_dump_json() == b.model_dump_json()
    s = a.summary
    assert (s.net_cents, s.closed_trades, s.rejected_entries, s.observed_ticks, s.max_drawdown_bps) == (net, trades, rejected, ticks, dd)
    assert not s.drawdown_latched and not s.target_latched
    if scenario == 'wide_spread':
        assert {d.reason for d in a.decisions} == {'wide_spread'}


def test_reference_content_digest():
    r = replay(ReplayInput())
    text = json.dumps(r.model_dump(mode='json'), sort_keys=True, separators=(',', ':'))
    assert sha256(text.encode()).hexdigest() == '7c7ba843cd43e2d7d64d7b044b3a1c9a27df9b9c51461563f984f55381aa7bdb'


def test_different_seed_changes_quotes_but_not_the_clock():
    a = replay(ReplayInput(seed=22))
    b = replay(ReplayInput(seed=23))
    assert a.synthetic_start_utc == b.synthetic_start_utc
    assert a.curve != b.curve


@pytest.mark.parametrize('instrument', tuple(INSTRUMENTS))
def test_all_instruments_and_costs(instrument):
    contract = INSTRUMENTS[instrument]
    for scenario in SCENARIOS:
        inputs = ReplayInput(instrument=instrument, scenario=scenario, seed=21)
        tape = {q.second: q for q in make_tape(inputs)}
        result = replay(inputs)
        assert result.price_digits == contract.digits
        for t in result.trades:
            start, end = tape[t.opened_second], tape[t.closed_second]
            price_in, price_out = ((start.ask + start.slippage, end.bid - end.slippage) if t.side == 'buy'
                                   else (start.bid - start.slippage, end.ask + end.slippage))
            assert t.entry_points == price_in and t.exit_points == price_out
            assert t.fees_cents == 2 * contract.fee_cents_per_step_side * t.size_steps
            assert t.gross_cents == (price_out - price_in) * (1 if t.side == 'buy' else -1) * t.size_steps * contract.cents_per_point_per_step
            previous_point = next(p for p in reversed(result.curve) if p.second < t.opened_second)
            assert t.entry_risk_cents * 10 <= previous_point.equity_cents
            assert t.reserved_margin_cents * 10 <= 7 * previous_point.equity_cents


def test_ten_dollars_no_upward_lot_rounding_or_unsafe_minimum():
    r = replay(ReplayInput(instrument='XAUUSD', starting_equity_cents=1000))
    assert not r.trades and r.summary.ending_equity_cents == 1_000
    assert 'margin_cap' in {d.reason for d in r.decisions}
    assert all(d.size_steps == 0 for d in r.decisions)


@pytest.mark.parametrize('loss,open_risk,margin,used,units,why', [
    (99, 0, 699, 0, 1, 'modeled_fill'),
    (100, 300, 700, 0, 1, 'modeled_fill'),
    (101, 0, 700, 0, 0, 'single_risk'),
    (100, 301, 700, 0, 0, 'aggregate_risk'),
    (100, 300, 701, 0, 0, 'margin_cap'),
    (100, 300, 1, 700, 0, 'margin_cap'),
    (33, 0, 3, 0, 3, 'modeled_fill'),
])
def test_cent_exact_risk_boundaries(loss, open_risk, margin, used, units, why):
    result = size_entry(1_000, loss, margin, open_risk=open_risk, used_margin=used)
    assert (result.steps, result.reason, result.risk_cents, result.margin_cents) == (units, why, units * loss, units * margin)


@pytest.mark.parametrize('args,kwargs', [
    ((0, 1, 1), {}), ((1000, 0, 1), {}), ((1000, 1, 0), {}), ((1000, True, 1), {}),
    ((1000, 1, 1), {'open_risk': -1}), ((1000, 1, 1), {'used_margin': -1}),
    ((1000, 1, 1), {'entry_budget_bps': 1001}), ((1000.0, 1, 1), {}),
])
def test_invalid_risk_model_fails_closed(args, kwargs):
    r = size_entry(*args, **kwargs)
    assert r.steps == 0 and r.reason == 'invalid_model'


def test_entry_budget_is_lower_than_hard_cap_and_size_is_bounded():
    assert size_entry(1000, 51, 1, entry_budget_bps=500).reason == 'entry_budget'
    assert size_entry(1000, 50, 1, entry_budget_bps=500).steps == 1
    assert size_entry(10_000_000, 1, 1).steps == 100


def test_day_guard_inclusive_drawdown_and_no_recovery_reset():
    guard = DayGuard(10_000)
    guard.observe(15_000)
    guard.observe(9_001)
    assert guard.entry_veto is None
    guard.observe(9_000)
    assert guard.peak == 15_000 and guard.max_drawdown_bps == 4_000
    guard.observe(14_000)
    assert guard.entry_veto == 'daily_drawdown'


def test_day_guard_inclusive_target_and_drawdown_precedence():
    guard = DayGuard(1_000)
    guard.observe(15_999)
    assert guard.entry_veto is None
    guard.observe(16_000)
    assert guard.entry_veto == 'daily_target'
    guard.observe(12_000)
    assert guard.entry_veto == 'daily_target'
    guard.observe(9_600)
    assert guard.target and guard.entry_veto == 'daily_drawdown'


def _price_path(*, adjustment=0, at=16, skipped=range(0)):
    return tuple(Quote(t, bid, bid + 5, 1) for t in range(90) if t not in skipped
                 for bid in [108_000 + t * 4 + (adjustment if t >= at else 0)])


def test_no_signal_can_peek_into_changed_future_quotes():
    inputs = ReplayInput()
    baseline = replay_tape(inputs, _price_path())
    changed = replay_tape(inputs, _price_path(at=47, adjustment=-100))
    assert baseline.curve[:47] == changed.curve[:47]
    assert tuple(d for d in baseline.decisions if d.second < 47) == tuple(d for d in changed.decisions if d.second < 47)
    assert baseline.curve[47:] != changed.curve[47:]


@pytest.mark.parametrize('shock,latch,exit_reason,decision_reason', [
    (-4_000, 'drawdown_latched', 'drawdown', 'daily_drawdown'),
    (40_000, 'target_latched', 'objective', 'daily_target'),
])
def test_latches_apply_in_engine_at_first_observed_shock(shock, latch, exit_reason, decision_reason):
    r = replay_tape(ReplayInput(), _price_path(adjustment=shock))
    assert getattr(r.summary, latch)
    assert r.trades[0].opened_second == 15 and r.trades[0].closed_second == 16
    assert r.trades[0].reason == exit_reason and len(r.trades) == 1
    assert r.decisions[-1].reason == decision_reason


def test_gap_has_no_interpolated_marks_and_stop_can_overshoot():
    quotes = _price_path(adjustment=-200, skipped=range(16, 46))
    r = replay_tape(ReplayInput(), quotes)
    assert not any(16 <= p.second <= 45 for p in r.curve)
    t = r.trades[0]
    assert (t.opened_second, t.closed_second, t.reason) == (15, 46, 'stop')
    assert t.exit_points == next(q.bid - q.slippage for q in quotes if q.second == 46)
    assert -t.net_cents > t.entry_risk_cents
    assert all(not 16 <= d.second < 46 + LOOKBACK for d in r.decisions)


def test_1_5_10_second_bar_coverage_distinguishes_partial_and_empty():
    inputs = ReplayInput(scenario='feed_gap')
    tape = make_tape(inputs)
    r = replay(inputs)
    assert [(g.start_second, g.seconds) for g in r.gaps] == [(104, 23)]
    assert [(c.interval_seconds, c.complete, c.partial, c.empty) for c in r.coverage] == [(1, 337, 0, 23), (5, 66, 2, 4), (10, 33, 2, 1)]
    partial, empty = aggregate_bars(tape, 5, 360)[20:22]
    assert partial.start == 100 and partial.observed == 4
    assert partial.open_mid == tape[100].mid and partial.close_mid == tape[103].mid
    assert empty.observed == 0 and empty.open_mid is empty.high_mid is empty.low_mid is empty.close_mid is None


@pytest.mark.parametrize('tape', [(), (Quote(1, 1000, 1004, 1), Quote(2, 1000, 1003, 1)),
    (Quote(0, 1000, 1004, 1), Quote(0, 1000, 1004, 1)), (Quote(0, 1000, 1000, 1), Quote(1, 1000, 1003, 1)),
    (Quote(0, 1000, 1004, 1), Quote(1, 1000, 1003, -1))])
def test_restricted_internal_tape_harness_rejects_invalid_quotes(tape):
    with pytest.raises(ValueError):
        replay_tape(ReplayInput(), tape)


def test_result_validation_catches_inconsistent_summary_and_missing_coverage():
    record = replay(ReplayInput()).model_dump(mode='json')
    record['summary']['ending_equity_cents'] += 1
    with pytest.raises(ValidationError):
        ReplayResult.model_validate_json(json.dumps(record))
    record = replay(ReplayInput(scenario='feed_gap')).model_dump(mode='json')
    record['gaps'] = []
    with pytest.raises(ValidationError):
        ReplayResult.model_validate_json(json.dumps(record))
