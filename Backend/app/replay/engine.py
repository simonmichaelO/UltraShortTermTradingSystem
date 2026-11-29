"""One-position reference simulation, deterministic and independent of MT5."""

from collections import deque
from dataclasses import dataclass

from app.replay.market import FixtureInstrument, INSTRUMENTS, Quote, make_tape, tape_coverage
from app.replay.model import (Gap, ReplayDecision, ReplayInput, ReplayPoint, ReplayResult,
                              ReplaySummary, ReplayTrade, Side, TAPE_SECONDS)
from app.replay.risk import DayGuard, size_entry

LOOKBACK = 12
MAX_SPREAD_POINTS = 18
HOLD_SECONDS = 27
BUFFERED_STOP_SLIP = 4


@dataclass(frozen=True, slots=True)
class Position:
    side: Side
    opened: int
    steps: int
    fill: int
    stop: int
    objective: int
    risk: int
    margin: int


def side_signal(current: Quote, history: deque[Quote]) -> Side | None:
    """One transparent momentum baseline; the window excludes the decision quote."""
    if len(history) != LOOKBACK or current.second % 5:
        return None
    mids = [t.mid for t in history]
    net_move = mids[-1] - mids[0]
    if current.mid >= max(mids) + 2 and net_move >= 8:
        return 'buy'
    if current.mid <= min(mids) - 2 and net_move <= -8:
        return 'sell'
    return None


def exit_price(side: Side, quote: Quote) -> int:
    return quote.bid - quote.slippage if side == 'buy' else quote.ask + quote.slippage


def gross_cents(p: Position, exit_at: int, contract: FixtureInstrument) -> int:
    points = exit_at - p.fill if p.side == 'buy' else p.fill - exit_at
    return points * p.steps * contract.cents_per_point_per_step


def _validate_tape(quotes: tuple[Quote, ...]) -> None:
    if not 2 <= len(quotes) <= TAPE_SECONDS or not isinstance(quotes[0], Quote) or quotes[0].second != 0:
        raise ValueError('A bounded synthetic tape beginning at second zero is required.')
    previous = -1
    for q in quotes:
        if (not isinstance(q, Quote) or any(type(v) is not int for v in (q.second, q.bid, q.ask, q.slippage)) or
                not previous < q.second < TAPE_SECONDS or not 0 <= q.slippage <= 12 or
                not 1000 <= q.bid < q.ask <= 1_000_000):
            raise ValueError('Invalid or non-monotonic synthetic quote.')
        previous = q.second


def replay(inputs: ReplayInput) -> ReplayResult:
    return replay_tape(inputs, make_tape(inputs))


def replay_tape(inputs: ReplayInput, quotes: tuple[Quote, ...]) -> ReplayResult:
    """Restricted reference harness: the HTTP app never accepts an input tape."""
    _validate_tape(quotes)
    contract = INSTRUMENTS[inputs.instrument]
    history: deque[Quote] = deque(maxlen=LOOKBACK)
    opened: Position | None = None
    trades, decisions, curve, gaps = [], [], [], []
    cash = inputs.starting_equity_cents
    guard = DayGuard(cash)
    fee = contract.fee_cents_per_step_side
    last: Quote | None = None
    last_second = quotes[-1].second

    def marked(q: Quote) -> int:
        if opened is None:
            return cash
        return cash + gross_cents(opened, exit_price(opened.side, q), contract) - fee * opened.steps

    for q in quotes:
        if last is not None and q.second > last.second + 1:
            gaps.append(Gap(start_second=last.second + 1, seconds=q.second - last.second - 1))
            history.clear()  # Never fill a missing quote or borrow one from the future.
        last = q
        guard.observe(marked(q))
        position_was_open = opened is not None
        if opened is not None:
            close_side_quote = q.bid if opened.side == 'buy' else q.ask
            stop = close_side_quote <= opened.stop if opened.side == 'buy' else close_side_quote >= opened.stop
            target = close_side_quote >= opened.objective if opened.side == 'buy' else close_side_quote <= opened.objective
            reason = ('drawdown' if guard.drawdown else 'stop' if stop else 'objective' if target else
                      'time_limit' if q.second - opened.opened >= HOLD_SECONDS else
                      'end_of_replay' if q.second == last_second else None)
            if reason:
                price = exit_price(opened.side, q)
                gross = gross_cents(opened, price, contract)
                cash += gross - fee * opened.steps  # Entry fee was charged at entry.
                trades.append(ReplayTrade(
                    opened_second=opened.opened, closed_second=q.second, side=opened.side,
                    size_steps=opened.steps, entry_points=opened.fill, exit_points=price,
                    initial_stop_points=opened.stop, entry_risk_cents=opened.risk, reserved_margin_cents=opened.margin,
                    gross_cents=gross, fees_cents=2 * fee * opened.steps,
                    net_cents=gross - 2 * fee * opened.steps, reason=reason,
                ))
                opened = None

        # No new entries on the final quote or simultaneous close-and-reopen at the same timestamp.
        side = None if position_was_open or q.second == last_second else side_signal(q, history)
        if side is not None:
            veto = guard.entry_veto or ('wide_spread' if q.spread > MAX_SPREAD_POINTS else None)
            steps = 0
            if veto is None:
                mids = [p.mid for p in history]
                width = max(mids) - min(mids)
                distance = max(18, min(120, width + 6))  # Chosen from structure before sizing.
                direction = 1 if side == 'buy' else -1
                fill = q.ask + q.slippage if side == 'buy' else q.bid - q.slippage
                stop = (q.bid if side == 'buy' else q.ask) - direction * distance
                stressed_exit = stop - direction * BUFFERED_STOP_SLIP
                loss = abs(fill - stressed_exit) * contract.cents_per_point_per_step + 2 * fee
                budget = 400 if width >= 28 else 250  # Uses less than the ceiling; synthetic-only settings.
                size = size_entry(cash, loss, contract.margin_cents_per_step, entry_budget_bps=budget)
                steps = size.steps
                veto = size.reason
                if steps:
                    objective = fill + direction * (2 * distance)
                    candidate = Position(side, q.second, steps, fill, stop, objective, size.risk_cents, size.margin_cents)
                    entry_mark = cash + gross_cents(candidate, exit_price(side, q), contract) - 2 * fee * steps
                    if guard.would_drawdown(entry_mark):
                        steps, veto = 0, 'entry_drawdown'
                    else:
                        opened = candidate
                        cash -= fee * steps
            decisions.append(ReplayDecision(second=q.second, side=side,
                                            outcome='simulated_fill' if steps else 'rejected',
                                            reason=veto, spread_points=q.spread, size_steps=steps))
        equity = marked(q)
        guard.observe(equity)
        curve.append(ReplayPoint(second=q.second, equity_cents=equity, bid_points=q.bid, ask_points=q.ask))
        history.append(q)

    if opened is not None:
        raise RuntimeError('A completed replay must finish flat in the simulation.')
    duration = last_second + 1
    summary = ReplaySummary(
        starting_equity_cents=inputs.starting_equity_cents, ending_equity_cents=cash,
        net_cents=cash - inputs.starting_equity_cents, modeled_fees_cents=sum(t.fees_cents for t in trades),
        peak_equity_cents=guard.peak, max_drawdown_bps=guard.max_drawdown_bps, closed_trades=len(trades),
        winning_trades=sum(t.net_cents > 0 for t in trades), rejected_entries=sum(d.outcome == 'rejected' for d in decisions),
        observed_ticks=len(quotes), missing_seconds=duration - len(quotes),
        drawdown_latched=guard.drawdown, target_latched=guard.target,
    )
    return ReplayResult(duration_seconds=duration, price_digits=contract.digits, inputs=inputs, summary=summary,
                        curve=tuple(curve), gaps=tuple(gaps), coverage=tape_coverage(quotes, duration),
                        decisions=tuple(decisions), trades=tuple(trades))
