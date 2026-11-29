import { useEffect, useState } from 'react';
import { ArrowUpRight, Database, FolderOpen, RefreshCw } from 'lucide-react';
import { listRuns, loadRun } from './api.js';
import { cash, saveClock, signedCash } from './model.js';

export function SavedRuns({ config, onOpen, reload, working }) {
  const [attempt, setAttempt] = useState(0);
  const [list, setList] = useState({ state: 'loading' });
  const [opening, setOpening] = useState(null);
  const [openError, setOpenError] = useState(null);
  const [openId, setOpenId] = useState(null);

  useEffect(() => {
    if (!config.can_save_runs) return;
    const controller = new AbortController();
    setList({ state: 'loading' });
    listRuns(controller.signal).then(reply => {
      if (!controller.signal.aborted) setList({ state: 'ready', ...reply });
    }, error => {
      if (!controller.signal.aborted) setList({ state: 'error', reason: error.message });
    });
    return () => controller.abort();
  }, [config, attempt, reload]);

  useEffect(() => {
    if (!openId) return;
    const controller = new AbortController();
    loadRun(openId, controller.signal).then(detail => {
      if (!controller.signal.aborted) onOpen(detail);
    }, error => {
      if (!controller.signal.aborted) {
        setOpenError(error.message);
        setOpenId(null);
        setOpening(null);
      }
    });
    return () => controller.abort();
  }, [openId, onOpen]);

  return <>
    <div className="hero">
      <div><p className="eyebrow"><Database size={13} /> LOCAL ARCHIVE</p><h1>Saved runs</h1>
        <p>Reopen the exact synthetic result. Saving a duplicate keeps its original timestamp.</p></div>
      {config.can_save_runs && <button type="button" className="btn secondary" disabled={list.state === 'loading' || !!opening}
        onClick={() => { setOpenError(null); setAttempt(value => value + 1); }}><RefreshCw size={15} /> Refresh list</button>}
    </div>
    {!config.can_save_runs ? <div className="panel empty"><Database size={24} /><h2>Saving is local only</h2>
      <p>This preview can generate simulations, but it cannot read or write a run archive. Use the Windows release to save your runs.</p>
      <a className="btn secondary" href="#replay">Back to replay</a></div> :
      list.state === 'loading' ? <div className="panel empty" role="status"><h2>Loading saved runs…</h2></div> :
      list.state === 'error' ? <div className="panel empty" role="alert"><h2>Archive unavailable</h2><p>{list.reason}</p></div> :
      list.runs.length === 0 ? <div className="panel empty"><FolderOpen size={26} /><h2>No saved runs yet</h2>
        <p>{list.storage === 'not_created' ? 'The SQLite file is created when you save your first run.' : 'This archive is empty.'}</p>
        <a className="btn primary" href="#replay">Go to replay</a></div> :
      <section className="panel archive" aria-labelledby="archive-heading">
        <div className="panel-head"><div className="section-name"><Database size={17} /><div><h2 id="archive-heading">Replay archive</h2><p>{list.runs.length} of {config.limits.max_runs} saved runs · stored on this PC</p></div></div></div>
        {openError && <p className="feedback error" role="alert">{openError}</p>}
        <ul className="archive-list">
          {list.runs.map(row => <li className="archive-row" key={row.run_id}>
            <div className="archive-name"><strong>{row.inputs.instrument}</strong><span>{config.scenarios.find(s => s.id === row.inputs.scenario).label} · Seed {row.inputs.seed}</span></div>
            <div className="archive-stat"><span>Ending equity</span><strong className="mono">{cash(row.summary.ending_equity_cents)}</strong></div>
            <div className="archive-stat"><span>Net P/L</span><strong className={`mono ${row.summary.net_cents < 0 ? 'negative' : row.summary.net_cents > 0 ? 'positive' : ''}`}>{signedCash(row.summary.net_cents)}</strong></div>
            <div className="archive-stat"><span>Saved at</span><time className="mono" dateTime={row.saved_at_utc}>{saveClock(row.saved_at_utc)}</time></div>
            <button type="button" className="btn secondary" disabled={working || !!opening} onClick={() => {
              setOpenError(null); setOpening(row.run_id); setOpenId(row.run_id);
            }}>{opening === row.run_id ? 'Opening…' : 'Open run'}<ArrowUpRight size={14} /></button>
          </li>)}
        </ul>
      </section>}
  </>;
}
