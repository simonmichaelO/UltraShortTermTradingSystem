export const INSTRUMENTS = ['EURUSD', 'GBPUSD', 'USDJPY', 'USDCHF', 'USDCAD', 'AUDUSD', 'NZDUSD', 'XAUUSD'];
export const SCENARIO_IDS = ['baseline', 'wide_spread', 'feed_gap', 'volatile'];
export const TAPE_START = '2026-11-17T12:00:00Z';
export const TAPE_SECONDS = 360;
export const ENGINE_VERSION = '0.8.0';
export const SOURCE = 'synthetic_replay';
const usd = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 2 });

export const cash = cents => usd.format(cents / 100);
export const signedCash = cents => cents > 0 ? `+${cash(cents)}` : cash(cents);
export const percent = bps => `${(bps / 100).toFixed(2)}%`;
export const price = (value, digits) => (value / 10 ** digits).toFixed(digits);
export const clock = second => `${String(Math.floor(second / 60)).padStart(2, '0')}:${String(second % 60).padStart(2, '0')}`;
export const saveClock = value => `${value.slice(0, 10)} · ${value.slice(11, 19)} UTC`;
export const volume = size => (size / 100).toFixed(2);

export const REASONS = Object.freeze({
  modeled_fill: 'Modeled fill', wide_spread: 'Spread over limit', daily_drawdown: 'Drawdown latched',
  daily_target: 'Daily target latched', single_risk: 'Single risk cap', aggregate_risk: 'Combined risk cap',
  margin_cap: 'Margin cap', entry_budget: 'No size within entry budget', entry_drawdown: 'Entry mark crosses drawdown limit',
  invalid_model: 'Invalid sizing model', stop: 'Stop', objective: 'Price objective', time_limit: 'Time limit',
  drawdown: 'Drawdown protection', end_of_replay: 'End of tape',
});

export function parseForm(form) {
  if (!INSTRUMENTS.includes(form.instrument) || !SCENARIO_IDS.includes(form.scenario)) {
    return { error: 'Select a listed instrument and scenario.' };
  }
  if (!/^[0-9]{1,10}$/.test(form.seed) || Number(form.seed) > 2_147_483_647) {
    return { error: 'Seed must be a whole number from 0 to 2,147,483,647.' };
  }
  if (!/^[0-9]{1,6}(?:\.[0-9]{1,2})?$/.test(form.equity)) {
    return { error: 'Enter starting equity in USD, with up to two decimal places.' };
  }
  const [dollars, fraction = ''] = form.equity.split('.');
  const starting_equity_cents = Number(dollars) * 100 + Number(fraction.padEnd(2, '0'));
  if (starting_equity_cents < 1_000 || starting_equity_cents > 10_000_000) {
    return { error: 'Starting equity must be from $10 to $100,000.' };
  }
  return { input: { instrument: form.instrument, scenario: form.scenario, seed: Number(form.seed), starting_equity_cents } };
}

export function toForm(input) {
  return { instrument: input.instrument, scenario: input.scenario, seed: String(input.seed), equity: (input.starting_equity_cents / 100).toFixed(2) };
}

export const sameInput = (a, b) => a != null && b != null && a.instrument === b.instrument && a.scenario === b.scenario &&
  a.seed === b.seed && a.starting_equity_cents === b.starting_equity_cents;

export function segmentsOf(points) {
  const segments = [];
  let lastSecond = -2;
  for (const point of points) {
    if (point.second !== lastSecond + 1) segments.push([]);
    segments.at(-1).push(point);
    lastSecond = point.second;
  }
  return segments;
}
