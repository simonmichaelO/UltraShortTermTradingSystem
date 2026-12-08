"""One-position paper-only replay on bounded, fictional one-second observations.

Uses the v0.8 signal and risk primitives, not its runtime or archive. Account
controls are deliberately not an input. No order, adapter, clock or network I/O.
"""

from collections import deque
from dataclasses import dataclass, replace

from app.replay.engine import (BUFFERED_STOP_SLIP, HOLD_SECONDS, LOOKBACK, MAX_SPREAD_POINTS,
                               Position, exit_price, gross_cents, side_signal)
from app.replay.market import INSTRUMENTS, Quote, make_tape
from app.replay.model import ReplayInput, Side, TAPE_SECONDS
from app.replay.risk import MAX_STEPS, DayGuard, size_entry

MAX_DELAY_S = 5
RULE = 'v0.8 momentum baseline'


@dataclass(frozen=True, slots=True)
class Signal:
    second: int
    side: Side
    mid_twice: int
    stop: int
    distance: int
    budget_bps: int


@dataclass(frozen=True, slots=True)
class Opportunity:
    signal: Signal
    resolved_second: int
    outcome: str


@dataclass(frozen=True, slots=True)
class ExitObservation:
    """An observed trigger and a paper pricing constraint, not an order or a fill."""

    trigger_quote: Quote
    eligible_second: int
    reason: str
    first_stop_second: int | None
    missing_seconds: int = 0  # After trigger, while the estimate is still open.


@dataclass(frozen=True, slots=True)
class PaperTrade:
    signal_second: int
    entered_second: int
    closed_second: int
    side: Side
    steps: int
    entry_price: int
    exit_price: int
    initial_stop: int
    entry_risk_cents: int
    projected_margin_cents: int
    # Keep half-cents exact (an odd spread can put the midpoint between points).
    raw_half_cents: int  # Directional move from signal midpoint to trigger midpoint.
    delay_half_cents: int  # Entry delay only; the zero-exit-delay report is unchanged.
    exit_delay_half_cents: int
    spread_half_cents: int
    slippage_half_cents: int
    fees_cents: int
    net_cents: int
    trigger_mark_net_cents: int  # Value at trigger-side quotes, not a cash credit.
    exit_observation: ExitObservation
    crossed_gap: bool

    @property
    def exit_reason(self):
        return self.exit_observation.reason


@dataclass(frozen=True, slots=True)
class OpenPaperExposure:
    signal_second: int
    entered_second: int
    side: Side
    steps: int
    initial_stop: int
    entry_risk_cents: int
    projected_margin_cents: int
    crossed_gap: bool
    exit_observation: ExitObservation | None


@dataclass(frozen=True, slots=True)
class Mark:
    second: int
    equity_cents: int
    open_signal_second: int | None
    exit_trigger_second: int | None = None


@dataclass(frozen=True, slots=True)
class PaperRun:
    symbol: str
    duration: int
    delay_s: int
    exit_delay_s: int
    starting_cents: int
    marked_ending_cents: int | None
    cash_cents: int
    peak_cents: int
    drawdown_bps: int
    day_veto: str | None
    open_exposure: OpenPaperExposure | None
    gaps: tuple[tuple[int, int], ...]  # Half-open, including trailing and leading gaps.
    marks: tuple[Mark, ...]
    opportunities: tuple[Opportunity, ...]
    trades: tuple[PaperTrade, ...]

    @property
    def closed_net_cents(self):
        return sum(t.net_cents for t in self.trades)

    @property
    def open_signal_second(self):
        return None if self.open_exposure is None else self.open_exposure.signal_second


@dataclass(frozen=True, slots=True)
class _PendingEstimate:
    signal: Signal
    due: int
    planned_steps: int


@dataclass(frozen=True, slots=True)
class _ActiveEstimate:
    signal: Signal
    position: Position
    entry_quote: Quote
    crossed_gap: bool = False
    exit_observation: ExitObservation | None = None


def _check_tape(tape, duration, delay_s, exit_delay_s):
    if (type(duration) is not int or not 2 <= duration <= TAPE_SECONDS
            or any(type(d) is not int or not 0 <= d <= MAX_DELAY_S for d in (delay_s, exit_delay_s))
            or type(tape) is not tuple or len(tape) > duration):
        raise ValueError('A bounded fictional tape and integer entry/exit delays are required.')
    previous = -1
    for q in tape:
        if (type(q) is not Quote or any(type(v) is not int for v in (q.second, q.bid, q.ask, q.slippage))
                or not previous < q.second < duration or not 1_000 <= q.bid < q.ask <= 1_000_000
                or not 0 <= q.slippage <= 12):
            raise ValueError('Invalid or non-monotonic fictional quote.')
        previous = q.second


def paper_replay(inputs: ReplayInput, *, delay_s: int = 0, exit_delay_s: int = 0) -> PaperRun:
    """Public lab entry point: versioned synthetic quotes only."""
    return replay_paper_tape(inputs, make_tape(inputs), delay_s=delay_s, exit_delay_s=exit_delay_s)


def replay_paper_tape(inputs: ReplayInput, tape: tuple[Quote, ...], *,
                      delay_s: int = 0, exit_delay_s: int = 0, duration: int = TAPE_SECONDS) -> PaperRun:
    """Test harness also accepts constructed fault vectors; no imports of real data."""
    _check_tape(tape, duration, delay_s, exit_delay_s)
    if type(inputs) is not ReplayInput:
        raise ValueError('Use the bounded, versioned replay settings.')
    contract = INSTRUMENTS[inputs.instrument]
    fee = contract.fee_cents_per_step_side
    observed = {q.second: q for q in tape}
    history = deque(maxlen=LOOKBACK)
    guard = DayGuard(inputs.starting_equity_cents)
    cash = inputs.starting_equity_cents  # This is virtual cash, not an account mark.
    pending: _PendingEstimate | None = None
    active: _ActiveEstimate | None = None
    marks, opportunities, trades, gaps = [], [], [], []
    gap_start = None

    def marked(q):
        if active is None:
            return cash
        p = active.position
        return cash + gross_cents(p, exit_price(p.side, q), contract) - fee * p.steps

    def admit(signal, q, maximum_steps):
        # Neither queueing an estimate nor observing a later quote changes the original stop.
        if guard.entry_veto:
            return None, guard.entry_veto
        if q.spread > MAX_SPREAD_POINTS:
            return None, 'wide_spread'
        is_buy = signal.side == 'buy'
        direction = 1 if is_buy else -1
        close_side = q.bid if is_buy else q.ask
        if (close_side - signal.stop) * direction <= 0:
            return None, 'stop_crossed_before_fill'
        fill = q.ask + q.slippage if is_buy else q.bid - q.slippage
        stressed_exit = signal.stop - direction * BUFFERED_STOP_SLIP
        loss = abs(fill - stressed_exit) * contract.cents_per_point_per_step + 2 * fee
        size = size_entry(cash, loss, contract.margin_cents_per_step, entry_budget_bps=signal.budget_bps)
        if not size.steps:
            return None, size.reason
        steps = min(maximum_steps, size.steps)
        p = Position(signal.side, q.second, steps, fill, signal.stop, fill + direction * (2 * signal.distance),
                     loss * steps, contract.margin_cents_per_step * steps)
        if guard.would_drawdown(cash + gross_cents(p, exit_price(p.side, q), contract) - 2 * fee * steps):
            return None, 'entry_drawdown'
        return p, 'paper_fill'

    def record_close(current, q):
        p, signal, entry = current.position, current.signal, current.entry_quote
        exit_obs = current.exit_observation
        if exit_obs is None or q.second < exit_obs.eligible_second:
            raise RuntimeError('A paper exit needs an observed trigger and an eligible quote.')
        trigger = exit_obs.trigger_quote
        price = exit_price(p.side, q)
        direction = 1 if p.side == 'buy' else -1
        unit = p.steps * contract.cents_per_point_per_step
        raw = direction * (trigger.bid + trigger.ask - signal.mid_twice) * unit
        delay = direction * (entry.bid + entry.ask - signal.mid_twice) * unit
        exit_delay = direction * (trigger.bid + trigger.ask - q.bid - q.ask) * unit
        spread = (entry.spread + q.spread) * unit
        slip = 2 * (entry.slippage + q.slippage) * unit
        fees = 2 * fee * p.steps
        net = gross_cents(p, price, contract) - fees
        trigger_net = gross_cents(p, exit_price(p.side, trigger), contract) - fees
        if raw - delay - exit_delay - spread - slip - 2 * fees != 2 * net:
            raise RuntimeError('Paper P/L and cost attribution disagree.')
        trades.append(PaperTrade(signal.second, p.opened, q.second, p.side, p.steps, p.fill, price, p.stop, p.risk,
                                 p.margin, raw, delay, exit_delay, spread, slip, fees, net, trigger_net, exit_obs,
                                 current.crossed_gap))
        return net + fee * p.steps  # Entry fee has already been debited from cash.

    for second in range(duration):
        q = observed.get(second)
        if q is None:
            if gap_start is None:
                gap_start = second
            history.clear()
            if pending is not None:
                opportunities.append(Opportunity(pending.signal, second, 'gap_before_fill'))
                pending = None  # An estimate expires, never slides to the next observed price.
            if active is not None:
                exit_obs = active.exit_observation
                if exit_obs is not None:
                    exit_obs = replace(exit_obs, missing_seconds=exit_obs.missing_seconds + 1)
                active = replace(active, crossed_gap=True, exit_observation=exit_obs)
            continue  # No quote, fill, exit or equity mark at this second.
        if gap_start is not None:
            gaps.append((gap_start, second))
            gap_start = None

        guard.observe(marked(q))
        occupied = active is not None or pending is not None
        if active is not None:
            p = active.position
            close_side = q.bid if p.side == 'buy' else q.ask
            stop = close_side <= p.stop if p.side == 'buy' else close_side >= p.stop
            objective = close_side >= p.objective if p.side == 'buy' else close_side <= p.objective
            reason = ('stop' if stop else 'objective' if objective else
                      'time_limit' if second - p.opened >= HOLD_SECONDS else
                      'end_of_tape' if second == duration - 1 else None)
            # The first observed reason and its pricing time are not overwritten by a bounce,
            # another stop observation, a daily lock, or the end of this tape.
            exit_obs = active.exit_observation
            if exit_obs is None and reason is not None:
                exit_obs = ExitObservation(q, second + exit_delay_s, reason, second if stop else None)
                active = replace(active, exit_observation=exit_obs)
            elif exit_obs is not None and stop and exit_obs.first_stop_second is None:
                exit_obs = replace(exit_obs, first_stop_second=second)
                active = replace(active, exit_observation=exit_obs)
            # Scenario assumption only: value at the first observed quote at or after eligibility.
            # This is not a resend, a broker-confirmed exit, or a configured emergency action.
            if exit_obs is not None and second >= exit_obs.eligible_second:
                cash += record_close(active, q)
                active = None

        if pending is not None:
            signal = pending.signal
            invalidated = q.bid <= signal.stop if signal.side == 'buy' else q.ask >= signal.stop
            if invalidated:
                opportunities.append(Opportunity(signal, second, 'stop_crossed_before_fill'))
                pending = None
            elif second == pending.due:
                p, outcome = admit(signal, q, pending.planned_steps)
                opportunities.append(Opportunity(signal, second, outcome))
                if p is not None:
                    active = _ActiveEstimate(signal, p, q)
                    cash -= fee * p.steps
                pending = None

        side = side_signal(q, history)  # Observe the rule even while paper has a position.
        if side is not None:
            mids = [t.mid for t in history]
            width = max(mids) - min(mids)
            distance = max(18, min(120, width + 6))
            stop = q.bid - distance if side == 'buy' else q.ask + distance
            signal = Signal(second, side, q.bid + q.ask, stop, distance, 400 if width >= 28 else 250)
            due = second + delay_s
            if occupied:
                opportunities.append(Opportunity(signal, second, 'paper_busy'))
            elif due >= duration - 1:
                opportunities.append(Opportunity(signal, second, 'outside_entry_window'))
            else:
                p, outcome = admit(signal, q, MAX_STEPS)
                if p is not None and delay_s:
                    pending = _PendingEstimate(signal, due, p.steps)
                else:
                    opportunities.append(Opportunity(signal, second, outcome))
                    if p is not None:
                        active = _ActiveEstimate(signal, p, q)
                        cash -= fee * p.steps
        equity = marked(q)
        guard.observe(equity)
        waiting = None if active is None else active.exit_observation
        marks.append(Mark(second, equity, None if active is None else active.signal.second,
                          None if waiting is None else waiting.trigger_quote.second))
        history.append(q)

    if gap_start is not None:
        gaps.append((gap_start, duration))
    if pending is not None:
        raise RuntimeError('An estimate must be resolved or expired by the end of the tape.')
    open_fee = 0
    open_exposure = None
    if active is not None:
        p = active.position
        open_fee = fee * p.steps
        open_exposure = OpenPaperExposure(active.signal.second, p.opened, p.side, p.steps, p.stop, p.risk, p.margin,
                                          active.crossed_gap, active.exit_observation)
    if cash != inputs.starting_equity_cents + sum(t.net_cents for t in trades) - open_fee:
        raise RuntimeError('The virtual cash ledger does not reconcile.')
    final_mark = marks[-1].equity_cents if marks and marks[-1].second == duration - 1 else None
    return PaperRun(inputs.instrument, duration, delay_s, exit_delay_s, inputs.starting_equity_cents, final_mark,
                    cash, guard.peak, guard.max_drawdown_bps, guard.entry_veto, open_exposure, tuple(gaps), tuple(marks),
                    tuple(sorted(opportunities, key=lambda item: item.signal.second)), tuple(trades))
