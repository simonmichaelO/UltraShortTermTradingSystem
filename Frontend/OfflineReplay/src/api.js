import { ENGINE_VERSION, INSTRUMENTS, REASONS, SCENARIO_IDS, SOURCE, TAPE_SECONDS, TAPE_START, sameInput } from './model.js';

const PATH = '/api/v1/replay';
const signed = value => Number.isSafeInteger(value);
const int = (value, lo = 0, hi = Number.MAX_SAFE_INTEGER) => signed(value) && value >= lo && value <= hi;
const validSource = value => value?.schema_version === 1 && value.data_source === SOURCE;
const oneOf = (value, expected) => typeof value === 'string' && expected.includes(value);
const boolean = value => typeof value === 'boolean';
const boundedArray = (items, max) => Array.isArray(items) && items.length <= max;
const keyOK = value => typeof value === 'string' && /^[0-9a-f]{64}$/.test(value);
const secondOK = value => int(value, 0, TAPE_SECONDS - 1);
const sideOK = value => oneOf(value, ['buy', 'sell']);
const reasonOK = value => typeof value === 'string' && Object.hasOwn(REASONS, value);
const EXIT_REASONS = ['stop', 'objective', 'time_limit', 'drawdown', 'end_of_replay'];

function validInput(x) {
  return x && INSTRUMENTS.includes(x.instrument) && SCENARIO_IDS.includes(x.scenario) &&
    int(x.seed, 0, 2_147_483_647) && int(x.starting_equity_cents, 1_000, 10_000_000);
}

export function validConfig(x) {
  const rules = x?.limits;
  return !!(validSource(x) && x.engine_version === ENGINE_VERSION && oneOf(x.mode, ['loopback', 'arena_preview']) &&
    x.can_save_runs === (x.mode === 'loopback') && x.mt5_connection === 'not_configured' && x.real_controls_available === false &&
    validInput(x.defaults) && Array.isArray(x.instruments) && x.instruments.length === INSTRUMENTS.length &&
    INSTRUMENTS.every((i, n) => i === x.instruments[n]) && Array.isArray(x.scenarios) && x.scenarios.length === SCENARIO_IDS.length &&
    x.scenarios.every((item, n) => item?.id === SCENARIO_IDS[n] && typeof item.label === 'string' && typeof item.description === 'string') &&
    x.tape?.start_utc === TAPE_START && x.tape.duration_seconds === TAPE_SECONDS &&
    rules?.single_risk_bps === 1_000 && rules.aggregate_risk_bps === 4_000 && rules.margin_bps === 7_000 &&
    rules.drawdown_bps === 4_000 && rules.target_multiple === 16 && rules.max_runs === 100 &&
    int(rules.lookback_seconds, 1, 60) && int(rules.max_spread_points, 1, 100) && int(rules.hold_seconds, 1, 60));
}

function validSummary(s) {
  return s && int(s.starting_equity_cents, 1_000, 10_000_000) && signed(s.ending_equity_cents) && signed(s.net_cents) &&
    s.ending_equity_cents - s.starting_equity_cents === s.net_cents && int(s.modeled_fees_cents) &&
    int(s.peak_equity_cents, Math.max(s.starting_equity_cents, s.ending_equity_cents)) && int(s.max_drawdown_bps) &&
    int(s.closed_trades, 0, TAPE_SECONDS) && int(s.winning_trades, 0, s.closed_trades) && int(s.rejected_entries, 0, TAPE_SECONDS) &&
    int(s.observed_ticks, 2, TAPE_SECONDS) && int(s.missing_seconds, 0, TAPE_SECONDS) && s.observed_ticks + s.missing_seconds === TAPE_SECONDS &&
    boolean(s.drawdown_latched) && boolean(s.target_latched);
}

export function validResult(x) {
  if (!validSource(x) || x.engine_version !== ENGINE_VERSION || x.synthetic_start_utc !== TAPE_START ||
      x.duration_seconds !== TAPE_SECONDS || !int(x.price_digits, 2, 5) || !validInput(x.inputs) || !validSummary(x.summary)) return false;
  const s = x.summary;
  if (s.starting_equity_cents !== x.inputs.starting_equity_cents || !boundedArray(x.curve, TAPE_SECONDS) ||
      x.curve.length !== s.observed_ticks || x.curve[0]?.second !== 0 || x.curve.at(-1)?.second !== TAPE_SECONDS - 1 ||
      x.curve.at(-1)?.equity_cents !== s.ending_equity_cents) return false;
  const quotes = new Map();
  const gaps = [];
  let previous = -1;
  for (const p of x.curve) {
    if (!p || !secondOK(p.second) || p.second <= previous || !signed(p.equity_cents) ||
        !int(p.bid_points, 1) || !int(p.ask_points, p.bid_points + 1)) return false;
    if (p.second > previous + 1) gaps.push({ start_second: previous + 1, seconds: p.second - previous - 1 });
    quotes.set(p.second, p);
    previous = p.second;
  }
  if (!Array.isArray(x.gaps) || x.gaps.length !== gaps.length ||
      !gaps.every((g, n) => x.gaps[n]?.start_second === g.start_second && x.gaps[n]?.seconds === g.seconds) ||
      !Array.isArray(x.coverage) || x.coverage.length !== 3 || !x.coverage.every((span, n) => {
        const interval = [1, 5, 10][n];
        return span?.interval_seconds === interval && int(span.complete) && int(span.partial) && int(span.empty) &&
          span.complete + span.partial + span.empty === TAPE_SECONDS / interval;
      })) return false;
  if (!boundedArray(x.decisions, TAPE_SECONDS) || !boundedArray(x.trades, TAPE_SECONDS) || x.trades.length !== s.closed_trades ||
      !x.decisions.every(d => d && quotes.has(d.second) && int(d.spread_points, 1) && sideOK(d.side) && reasonOK(d.reason) &&
        (d.outcome === 'simulated_fill' ? d.reason === 'modeled_fill' && int(d.size_steps, 1, 100) :
          d.outcome === 'rejected' && d.reason !== 'modeled_fill' && d.size_steps === 0)) ||
      !x.trades.every(t => t && quotes.has(t.opened_second) && quotes.has(t.closed_second) && t.closed_second > t.opened_second &&
        sideOK(t.side) && int(t.size_steps, 1, 100) && int(t.entry_points, 1) && int(t.exit_points, 1) &&
        int(t.initial_stop_points, 1) && int(t.entry_risk_cents, 1) && int(t.reserved_margin_cents, 1) &&
        signed(t.gross_cents) && int(t.fees_cents, 1) && signed(t.net_cents) && t.gross_cents - t.fees_cents === t.net_cents &&
        oneOf(t.reason, EXIT_REASONS))) return false;
  const fills = x.decisions.filter(row => row.outcome === 'simulated_fill');
  return fills.length === x.trades.length && x.decisions.length - fills.length === s.rejected_entries &&
    x.trades.every((t, n) => t.opened_second === fills[n].second && t.side === fills[n].side && t.size_steps === fills[n].size_steps) &&
    x.trades.filter(t => t.net_cents > 0).length === s.winning_trades &&
    x.trades.reduce((net, t) => net + t.net_cents, 0) === s.net_cents && x.trades.reduce((fee, t) => fee + t.fees_cents, 0) === s.modeled_fees_cents;
}

export function validRun(row) {
  return !!(keyOK(row?.run_id) && typeof row.saved_at_utc === 'string' && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{6}Z$/.test(row.saved_at_utc) &&
    Number.isFinite(Date.parse(row.saved_at_utc)) && validInput(row.inputs) && validSummary(row.summary) &&
    row.inputs.starting_equity_cents === row.summary.starting_equity_cents);
}

const MESSAGES = {
  invalid_replay_inputs: 'Those replay inputs are not valid. Check the settings and try again.',
  archive_unavailable: 'The local archive could not be opened. Saved files were not reset.',
  archive_full: 'The archive has reached 100 different runs. Back it up before starting a new archive.',
  run_not_found: 'That run is no longer in this archive. Refresh the list and try again.',
  same_origin_required: 'Open this page directly at the printed localhost address to save a run.',
};

async function request(path, validate, options = {}) {
  const { signal, ...init } = options;
  const timeout = AbortSignal.timeout(8_000);
  let result;
  try {
    result = await fetch(`${PATH}${path}`, {
      ...init, cache: 'no-store', credentials: 'omit', mode: 'same-origin', redirect: 'error',
      signal: signal ? AbortSignal.any([timeout, signal]) : timeout,
    });
  } catch {
    throw new Error('The replay service did not answer. Check that Tickframe is running and try again.');
  }
  let data;
  try {
    if (result.headers.get('content-type')?.startsWith('application/json')) data = await result.json();
  } catch {
    throw new Error('The replay service did not return readable data. Please try again.');
  }
  if (!result.ok) {
    throw new Error(typeof data?.error === 'string' && Object.hasOwn(MESSAGES, data.error) ? MESSAGES[data.error] : 'The replay service could not complete that request. Please try again.');
  }
  if (!validate(data)) throw new Error('The replay service returned unexpected data. Nothing new was displayed.');
  return data;
}

export const loadConfig = signal => request('/config', validConfig, { signal });
export const runReplay = (input, signal) => request(`/result?${new URLSearchParams(input)}`, x => validResult(x) && sameInput(input, x.inputs), { signal });
export const listRuns = signal => request('/runs', x => validSource(x) && boundedArray(x.runs, 100) &&
  (x.storage === 'sqlite' || (x.storage === 'not_created' && x.runs.length === 0)) && x.runs.every(validRun) &&
  new Set(x.runs.map(r => r.run_id)).size === x.runs.length, { signal });
export const loadRun = (id, signal) => request(`/runs/${encodeURIComponent(id)}`, x => validSource(x) &&
  validRun(x.run) && x.run.run_id === id && validResult(x.result) && sameInput(x.run.inputs, x.result.inputs) &&
  Object.keys(x.result.summary).every(k => x.result.summary[k] === x.run.summary[k]), { signal });
export const saveRun = input => request('/runs', x => validSource(x) && boolean(x.created) && validRun(x.run) && sameInput(input, x.run.inputs), {
  method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(input),
});
