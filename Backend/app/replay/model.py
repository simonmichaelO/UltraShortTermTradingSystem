"""Versioned input and result contracts for the offline replay only."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

InstrumentCode = Literal['EURUSD', 'GBPUSD', 'USDJPY', 'USDCHF', 'USDCAD', 'AUDUSD', 'NZDUSD', 'XAUUSD']
ScenarioCode = Literal['baseline', 'wide_spread', 'feed_gap', 'volatile']
Side = Literal['buy', 'sell']
ExitReason = Literal['stop', 'objective', 'time_limit', 'drawdown', 'end_of_replay']
DecisionReason = Literal['modeled_fill', 'wide_spread', 'daily_drawdown', 'daily_target', 'single_risk',
                         'aggregate_risk', 'margin_cap', 'entry_budget', 'entry_drawdown', 'invalid_model']
SCHEMA_VERSION = 1
ENGINE_VERSION = '0.8.0'
DATA_SOURCE = 'synthetic_replay'
TAPE_START_UTC = '2026-11-17T12:00:00Z'
TAPE_SECONDS = 360


class ReplayModel(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, frozen=True)


class ReplayInput(ReplayModel):
    instrument: InstrumentCode = 'EURUSD'
    scenario: ScenarioCode = 'baseline'
    seed: int = Field(default=42, ge=0, le=2_147_483_647)
    starting_equity_cents: int = Field(default=100_000, ge=1_000, le=10_000_000)


class ReplayPoint(ReplayModel):
    second: int = Field(ge=0, lt=TAPE_SECONDS)
    equity_cents: int
    bid_points: int = Field(gt=0)
    ask_points: int = Field(gt=0)

    @model_validator(mode='after')
    def valid_quote(self):
        if self.ask_points <= self.bid_points:
            raise ValueError('Synthetic quotes must have a positive spread.')
        return self


class Gap(ReplayModel):
    start_second: int = Field(ge=0, lt=TAPE_SECONDS)
    seconds: int = Field(gt=0, lt=TAPE_SECONDS)


class Coverage(ReplayModel):
    interval_seconds: Literal[1, 5, 10]
    complete: int = Field(ge=0)
    partial: int = Field(ge=0)
    empty: int = Field(ge=0)


class ReplayDecision(ReplayModel):
    second: int = Field(ge=0, lt=TAPE_SECONDS)
    side: Side
    outcome: Literal['simulated_fill', 'rejected']
    reason: DecisionReason
    spread_points: int = Field(gt=0)
    size_steps: int = Field(ge=0, le=100)

    @model_validator(mode='after')
    def valid_outcome(self):
        filled = self.outcome == 'simulated_fill'
        if filled != (self.size_steps > 0) or filled != (self.reason == 'modeled_fill'):
            raise ValueError('Decision outcome, reason and size disagree.')
        return self


class ReplayTrade(ReplayModel):
    opened_second: int = Field(ge=0, lt=TAPE_SECONDS)
    closed_second: int = Field(ge=0, lt=TAPE_SECONDS)
    side: Side
    size_steps: int = Field(gt=0, le=100)
    entry_points: int = Field(gt=0)
    exit_points: int = Field(gt=0)
    initial_stop_points: int = Field(gt=0)
    entry_risk_cents: int = Field(gt=0)
    reserved_margin_cents: int = Field(gt=0)
    gross_cents: int
    fees_cents: int = Field(gt=0)
    net_cents: int
    reason: ExitReason

    @model_validator(mode='after')
    def reconciles(self):
        if self.closed_second <= self.opened_second or self.gross_cents - self.fees_cents != self.net_cents:
            raise ValueError('Quote ordering or trade cash flow does not reconcile.')
        return self


class ReplaySummary(ReplayModel):
    starting_equity_cents: int = Field(ge=1_000)
    ending_equity_cents: int
    net_cents: int
    modeled_fees_cents: int = Field(ge=0)
    peak_equity_cents: int = Field(ge=1_000)
    max_drawdown_bps: int = Field(ge=0)
    closed_trades: int = Field(ge=0)
    winning_trades: int = Field(ge=0)
    rejected_entries: int = Field(ge=0)
    observed_ticks: int = Field(gt=0, le=TAPE_SECONDS)
    missing_seconds: int = Field(ge=0, lt=TAPE_SECONDS)
    drawdown_latched: bool
    target_latched: bool


class ReplayResult(ReplayModel):
    schema_version: Literal[1] = SCHEMA_VERSION
    data_source: Literal['synthetic_replay'] = DATA_SOURCE
    engine_version: Literal['0.8.0'] = ENGINE_VERSION
    synthetic_start_utc: Literal['2026-11-17T12:00:00Z'] = TAPE_START_UTC
    duration_seconds: int = Field(ge=2, le=TAPE_SECONDS)
    price_digits: int = Field(ge=2, le=5)
    inputs: ReplayInput
    summary: ReplaySummary
    curve: tuple[ReplayPoint, ...] = Field(min_length=2, max_length=TAPE_SECONDS)
    gaps: tuple[Gap, ...] = Field(max_length=TAPE_SECONDS)
    coverage: tuple[Coverage, ...] = Field(min_length=3, max_length=3)
    decisions: tuple[ReplayDecision, ...] = Field(max_length=TAPE_SECONDS)
    trades: tuple[ReplayTrade, ...] = Field(max_length=TAPE_SECONDS)

    @model_validator(mode='after')
    def reconciles(self):
        s = self.summary
        ticks = [p.second for p in self.curve]
        if (ticks[0] != 0 or ticks[-1] != self.duration_seconds - 1 or
                any(b <= a for a, b in zip(ticks, ticks[1:])) or
                len(self.curve) != s.observed_ticks or s.missing_seconds != self.duration_seconds - len(ticks) or
                [(g.start_second, g.seconds) for g in self.gaps] != [(a + 1, b - a - 1) for a, b in zip(ticks, ticks[1:]) if b > a + 1]):
            raise ValueError('Synthetic tape coverage does not reconcile.')
        spans = []
        for interval in (1, 5, 10):
            bins = [0] * ((self.duration_seconds + interval - 1) // interval)
            for tick in ticks:
                bins[tick // interval] += 1
            spans.append((interval, bins.count(interval), sum(0 < n < interval for n in bins), bins.count(0)))
        if spans != [(c.interval_seconds, c.complete, c.partial, c.empty) for c in self.coverage]:
            raise ValueError('Bar coverage does not reconcile.')
        quotes = {p.second: p for p in self.curve}
        moments = [d.second for d in self.decisions]
        if (sorted(set(moments)) != moments or
                any(d.second not in quotes or d.spread_points != quotes[d.second].ask_points - quotes[d.second].bid_points
                    for d in self.decisions) or
                any(t.closed_second not in quotes for t in self.trades) or
                any(b.opened_second <= a.closed_second for a, b in zip(self.trades, self.trades[1:]))):
            raise ValueError('Replay events must use observed quotes without overlapping positions.')
        peak = s.starting_equity_cents
        max_dd = 0
        for p in self.curve:
            peak = max(peak, p.equity_cents)
            max_dd = max(max_dd, (peak - p.equity_cents) * 10_000 // peak)
        if (s.peak_equity_cents, s.max_drawdown_bps) != (peak, max_dd):
            raise ValueError('Peak equity or recorded drawdown does not reconcile.')
        if (s.starting_equity_cents != self.inputs.starting_equity_cents or
                s.ending_equity_cents != self.curve[-1].equity_cents or
                s.ending_equity_cents - s.starting_equity_cents != s.net_cents or
                s.net_cents != sum(t.net_cents for t in self.trades) or
                s.modeled_fees_cents != sum(t.fees_cents for t in self.trades) or
                s.closed_trades != len(self.trades) or
                s.winning_trades != sum(t.net_cents > 0 for t in self.trades) or
                s.rejected_entries != sum(d.outcome == 'rejected' for d in self.decisions) or
                [(d.second, d.side, d.size_steps) for d in self.decisions if d.outcome == 'simulated_fill'] !=
                [(t.opened_second, t.side, t.size_steps) for t in self.trades]):
            raise ValueError('Simulated positions, decisions and equity do not reconcile.')
        return self
