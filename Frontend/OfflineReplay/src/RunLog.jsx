import { useState } from 'react';
import { ListChecks } from 'lucide-react';
import { cash, clock, price, REASONS, signedCash, volume } from './model.js';

const VIEWS = [['trades', 'Trades'], ['decisions', 'Decisions'], ['coverage', 'Coverage']];
const netClass = value => value < 0 ? 'negative' : value > 0 ? 'positive' : '';
const Side = ({ value }) => <span className={`side-chip ${value}`}>{value.toUpperCase()}</span>;

function Table({ label, name, columns, children }) {
  return <div className="scroll-table" tabIndex="0" role="region" aria-label={`${label} table (scroll if needed)`}>
    <table className={name}>
      <caption className="sr-only">{label}</caption>
      <thead><tr>{columns.map(name => <th scope="col" key={name}>{name}</th>)}</tr></thead>
      <tbody>{children}</tbody>
    </table>
  </div>;
}

function Trades({ result }) {
  return result.trades.length === 0 ? <p className="log-note">No simulated positions closed in this run. Check the Decisions tab to see any entry rejections.</p> :
    <Table name="trades-table" label="Simulated trades" columns={['Open → Close', 'Side', 'Lots', 'Entry → Exit', 'Risk / Margin', 'Fees', 'Net P/L', 'Exit reason']}>
      {result.trades.map(t => <tr key={t.opened_second}>
        <td className="mono">{clock(t.opened_second)} → {clock(t.closed_second)}</td><td><Side value={t.side} /></td>
        <td className="mono">{volume(t.size_steps)}</td>
        <td className="mono">{price(t.entry_points, result.price_digits)} → {price(t.exit_points, result.price_digits)}</td>
        <td className="mono">{cash(t.entry_risk_cents)} / {cash(t.reserved_margin_cents)}</td>
        <td className="mono">{cash(t.fees_cents)}</td><td className={`mono ${netClass(t.net_cents)}`}>{signedCash(t.net_cents)}</td><td>{REASONS[t.reason]}</td>
      </tr>)}
    </Table>;
}

function Decisions({ result }) {
  return result.decisions.length === 0 ? <p className="log-note">No baseline entry signal met the setup rules in this run.</p> :
    <Table name="decisions-table" label="Modeled decisions" columns={['Tape time', 'Side', 'Outcome', 'Reason', 'Spread', 'Lots']}>
      {result.decisions.map(d => <tr key={d.second}>
        <td className="mono">{clock(d.second)}</td><td><Side value={d.side} /></td>
        <td><span className={d.outcome === 'rejected' ? 'amber-text' : 'positive'}>{d.outcome === 'rejected' ? 'Rejected' : 'Simulated fill'}</span></td>
        <td>{REASONS[d.reason]}</td><td className="mono">{d.spread_points} pt</td><td className="mono">{d.size_steps ? volume(d.size_steps) : '—'}</td>
      </tr>)}
    </Table>;
}

function Coverage({ result }) {
  return <><div className="coverage-notes">
    <p><strong>{result.summary.observed_ticks} observed</strong> / {result.duration_seconds} scheduled seconds · {result.summary.missing_seconds} missing</p>
    <p>{result.gaps.length ? result.gaps.map(g => `${clock(g.start_second)}–${clock(g.start_second + g.seconds - 1)}`).join(', ') + ' withheld. The signal needs a new 12-quote window.' :
      'No missing quotes in this synthetic tape.'}</p>
  </div>
    <Table name="coverage-table" label="Synthetic bar coverage" columns={['Interval', 'Complete', 'Partial', 'Empty']}>
      {result.coverage.map(c => <tr key={c.interval_seconds}>
        <td>{c.interval_seconds} sec</td><td className="mono">{c.complete}</td><td className="mono">{c.partial}</td><td className="mono">{c.empty}</td>
      </tr>)}
    </Table>
  </>;
}

export function RunLog({ result }) {
  const [view, setView] = useState('trades');
  return <section className="panel log-panel" aria-labelledby="log-heading">
    <div className="panel-head log-head"><div className="section-name"><ListChecks size={17} /><div><h2 id="log-heading">Run log</h2><p>Generated events, not broker executions</p></div></div>
      <div className="segmented" role="group" aria-label="Run log views">{VIEWS.map(([id, label]) => <button type="button" key={id} aria-pressed={view === id}
        onClick={() => setView(id)}>{label}{id === 'trades' && <span className="tab-count">{result.summary.closed_trades}</span>}</button>)}</div>
    </div>
    {view === 'trades' ? <Trades result={result} /> : view === 'decisions' ? <Decisions result={result} /> : <Coverage result={result} />}
  </section>;
}
