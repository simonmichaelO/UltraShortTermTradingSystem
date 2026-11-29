"""Invented one-second tapes and explicit coverage; never reads a real quote."""

from dataclasses import dataclass
from random import Random

from app.replay.model import Coverage, ReplayInput, TAPE_SECONDS


@dataclass(frozen=True, slots=True)
class FixtureInstrument:
    midpoint: int
    digits: int
    cents_per_point_per_step: int
    margin_cents_per_step: int
    fee_cents_per_step_side: int


# Each step is 0.01 synthetic lots. None of these are broker settings or measured costs.
INSTRUMENTS = {
    'EURUSD': FixtureInstrument(108_600, 5, 1, 92, 3),
    'GBPUSD': FixtureInstrument(127_300, 5, 1, 112, 3),
    'USDJPY': FixtureInstrument(151_500, 3, 1, 104, 3),
    'USDCHF': FixtureInstrument(88_600, 5, 1, 96, 3),
    'USDCAD': FixtureInstrument(138_200, 5, 1, 98, 3),
    'AUDUSD': FixtureInstrument(66_900, 5, 1, 85, 3),
    'NZDUSD': FixtureInstrument(60_800, 5, 1, 83, 3),
    'XAUUSD': FixtureInstrument(267_300, 2, 2, 730, 6),
}
SCENARIOS = {
    'baseline': ('Mixed session', 'Alternating direction and quieter ranges with modeled costs.'),
    'wide_spread': ('Wide spread', 'High spread blocks entries in the synthetic tape.'),
    'feed_gap': ('Feed gap', 'A missing quote window forces warm-up before new entries.'),
    'volatile': ('Price shocks', 'Larger moves and adverse fills stress modeled stops.'),
}


@dataclass(frozen=True, slots=True)
class Quote:
    second: int
    bid: int
    ask: int
    slippage: int

    @property
    def mid(self) -> int:
        return (self.bid + self.ask) // 2

    @property
    def spread(self) -> int:
        return self.ask - self.bid


def make_tape(inputs: ReplayInput) -> tuple[Quote, ...]:
    # No hash()-based seeding or wall time: stable for the versioned Python runtime.
    rng = Random(inputs.seed)
    mid = INSTRUMENTS[inputs.instrument].midpoint
    drift = (0, 4, -3, 1, -4, 3, -2, 1, 4, -3)
    tape = []
    for second in range(TAPE_SECONDS):
        shock = {74: -90, 174: 110, 273: -105}.get(second, 0) if inputs.scenario == 'volatile' else 0
        noise = rng.randint(-8, 8) if inputs.scenario == 'volatile' else rng.randint(-4, 4)
        mid += drift[second // 36] + noise + shock
        spread = rng.randint(23, 32) if inputs.scenario == 'wide_spread' else rng.randint(4, 8)
        if inputs.scenario == 'volatile' and (second % 19 == 0 or shock):
            spread += 16
        slip = rng.randint(1, 4) if inputs.scenario == 'volatile' else rng.randint(1, 2)
        if inputs.scenario == 'feed_gap' and 104 <= second < 127:
            # Model a continuously changing synthetic price but withhold these observations.
            continue
        tape.append(Quote(second, mid - spread // 2, mid + (spread - spread // 2), slip))
    return tuple(tape)


@dataclass(frozen=True, slots=True)
class Bar:
    start: int
    interval: int
    observed: int
    scheduled: int
    open_mid: int | None
    high_mid: int | None
    low_mid: int | None
    close_mid: int | None


def aggregate_bars(tape: tuple[Quote, ...], interval: int, duration: int) -> tuple[Bar, ...]:
    if interval not in (1, 5, 10) or not 2 <= duration <= TAPE_SECONDS:
        raise ValueError('Unsupported synthetic bar interval or duration.')
    buckets: list[list[int]] = [[] for _ in range((duration + interval - 1) // interval)]
    for t in tape:
        if not 0 <= t.second < duration:
            raise ValueError('Quote lies outside the synthetic tape.')
        buckets[t.second // interval].append(t.mid)
    result = []
    for i, values in enumerate(buckets):
        start = i * interval
        total = min(interval, duration - start)
        o, h, low, c = (values[0], max(values), min(values), values[-1]) if values else (None, None, None, None)
        result.append(Bar(start, interval, len(values), total, o, h, low, c))
    return tuple(result)


def tape_coverage(tape: tuple[Quote, ...], duration: int) -> tuple[Coverage, ...]:
    result = []
    for interval in (1, 5, 10):
        bars = aggregate_bars(tape, interval, duration)
        result.append(Coverage(interval_seconds=interval,
                               complete=sum(b.observed == b.scheduled == interval for b in bars),
                               partial=sum(0 < b.observed <= b.scheduled and b.observed < interval for b in bars),
                               empty=sum(b.observed == 0 for b in bars)))
    return tuple(result)
