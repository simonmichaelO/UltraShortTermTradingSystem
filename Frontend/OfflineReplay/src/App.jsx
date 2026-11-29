import { useCallback, useEffect, useState } from 'react';
import {
  Activity, ArrowDownRight, ArrowUpRight, AudioLines, ChevronRight, CircleHelp, Database, FlaskConical,
  Layers3, Play, Radio, Save, ShieldCheck, SlidersHorizontal, Wallet,
} from 'lucide-react';
import { loadConfig, runReplay, saveRun } from './api.js';
import { cash, parseForm, percent, sameInput, saveClock, signedCash, toForm } from './model.js';
import { ReplayChart } from './ReplayChart.jsx';
import { RunLog } from './RunLog.jsx';
import { SavedRuns } from './SavedRuns.jsx';

const PAGES = [
  { id: 'replay', label: 'Replay', icon: Activity },
  { id: 'saved-runs', label: 'Saved runs', icon: Database },
  { id: 'risk-rules', label: 'Model rules', icon: ShieldCheck },
];
const pageFromURL = () => PAGES.find(p => `#${p.id}` === window.location.hash)?.id ?? 'replay';
const scenarioFor = (config, id) => config.scenarios.find(s => s.id === id);

function Shell({ page, config, children }) {
  return <div className="shell">
    <a className="skip" href="#main">Skip to main content</a>
    <aside className="rail">
      <a className="brand" href="#replay" aria-label="Tickframe Replay"><span className="brand-icon"><AudioLines size={21} strokeWidth={2.3} /></span>
        <span><strong>Tickframe<span>.</span></strong><small>REPLAY LAB</small></span></a>
      <nav aria-label="Workspace views">
        <p className="nav-label">WORKSPACE</p>
        {PAGES.map(({ id, icon: Icon, label }) => <a key={id} href={`#${id}`} aria-current={id === page ? 'page' : undefined}>
          <Icon size={16} strokeWidth={1.9} />{label}{id === page && <ChevronRight size={13} className="nav-chevron" />}
        </a>)}
      </nav>
      <div className="rail-bottom">
        <div className="rail-status"><Radio size={16} /><div><strong>MT5 not connected</strong><span>No route to a broker</span></div></div>
        <div className="rail-version"><span>OFFLINE REPLAY</span><span>v{config?.engine_version ?? '0.8.0'}</span></div>
      </div>
    </aside>
    <div className="main-col">
      <header className="topbar">
        <div className="breadcrumbs"><span>Workspace</span><ChevronRight size={13} /><strong>{PAGES.find(p => p.id === page).label}</strong></div>
        <div className="top-right"><span className="mode-label"><span className="led" />{config?.mode === 'arena_preview' ? 'Arena preview' : config ? 'Local only' : 'Offline replay'}</span><span className="source-badge"><FlaskConical size={13} /> Synthetic data</span></div>
      </header>
      <main id="main" className="workspace" tabIndex="-1">{children}</main>
      <footer className="footer"><span>Tickframe · Offline Replay</span><span>Generated examples only · No live orders</span></footer>
    </div>
  </div>;
}

function Stats({ result }) {
  const s = result.summary;
  const cells = [
    { label: 'Ending equity', Icon: Wallet, value: cash(s.ending_equity_cents), note: `From ${cash(s.starting_equity_cents)} starting equity` },
    { label: 'Net P/L', Icon: s.net_cents < 0 ? ArrowDownRight : ArrowUpRight, value: signedCash(s.net_cents),
      tone: s.net_cents > 0 ? 'positive' : s.net_cents < 0 ? 'negative' : '', note: `After ${cash(s.modeled_fees_cents)} modeled fees` },
    { label: 'Max drawdown', Icon: ShieldCheck, value: percent(s.max_drawdown_bps),
      tone: s.drawdown_latched ? 'negative' : '', note: s.drawdown_latched ? '40% daily protection latched' : 'From the highest modeled equity' },
    { label: 'Closed trades', Icon: Layers3, value: s.closed_trades, note: `${s.winning_trades} profitable · ${s.rejected_entries} rejected entries` },
  ];
  return <section className="stats" aria-label="Completed run summary">
    {cells.map(({ label, Icon, value, note, tone }) => <article className="panel stat" key={label}>
      <div className="stat-label"><span>{label}</span><Icon size={16} /></div><strong className={tone}>{value}</strong><p>{note}</p>
    </article>)}
  </section>;
}

function RunSettings({ config, form, setForm, busy, onRun, pendingChange }) {
  const scenario = scenarioFor(config, form.scenario);
  function change(event) {
    setForm(draft => ({ ...draft, [event.target.name]: event.target.value }));
  }
  return <section className="panel settings" aria-labelledby="settings-heading">
    <div className="panel-head"><div className="section-name"><SlidersHorizontal size={17} /><div><h2 id="settings-heading">Replay settings</h2><p>Same settings, same result</p></div></div></div>
    <form className="settings-form" noValidate onSubmit={onRun}>
      <fieldset disabled={busy}>
        <label htmlFor="instrument">Instrument</label>
        <select id="instrument" name="instrument" value={form.instrument} onChange={change}>
          {config.instruments.map(code => <option key={code}>{code}</option>)}
        </select>
        <label htmlFor="scenario">Scenario</label>
        <select id="scenario" name="scenario" value={form.scenario} onChange={change} aria-describedby="scenario-note">
          {config.scenarios.map(s => <option key={s.id} value={s.id}>{s.label}</option>)}
        </select>
        <p className="field-note" id="scenario-note">{scenario.description}</p>
        <div className="two-fields">
          <div><label htmlFor="seed">Seed</label><input type="text" inputMode="numeric" id="seed" name="seed" value={form.seed} onChange={change} maxLength={10} /></div>
          <div><label htmlFor="equity">Starting equity</label><span className="input-group"><span aria-hidden="true">$</span><input type="text" inputMode="decimal" id="equity" name="equity" aria-label="Starting equity (USD)"
            value={form.equity} onChange={change} maxLength={9} /></span></div>
        </div>
        <button className="btn primary run-button" type="submit"><Play size={16} fill="currentColor" />{busy ? 'Working…' : 'Run replay'}</button>
        <p className="scenario-foot">{pendingChange ? 'Settings changed. Run replay to apply them.' : 'Running a replay does not save it automatically.'}</p>
      </fieldset>
    </form>
  </section>;
}

function Rules({ config }) {
  const rule = config.limits;
  const limits = [
    [`${rule.single_risk_bps / 100}%`, 'Single-entry risk', 'Estimated loss at the stop, including modeled costs. The strategy uses smaller budgets.' ],
    [`${rule.aggregate_risk_bps / 100}%`, 'Combined open risk', 'Caps projected stop risk. The sizing function is tested with prior exposure; the replay holds one position at a time.' ],
    [`${rule.margin_bps / 100}%`, 'Projected margin', 'Separate from loss. Margin is a placeholder for this model, not a prediction of a broker requirement.' ],
    [`${rule.drawdown_bps / 100}%`, 'Peak-equity drawdown', 'At or beyond the threshold, the model blocks new entries for the rest of the tape and closes an open simulated position at the observed quote.' ],
    [`${rule.target_multiple}×`, 'Daily equity target', 'Equity at 16× the start (+1,500%) latches entries off; existing simulated positions keep being managed. This is a setting, not a return forecast.' ],
  ];
  return <>
    <div className="hero"><div><p className="eyebrow"><ShieldCheck size={13} /> RISK & METHOD</p><h1>Model rules</h1>
      <p>Inspect the assumptions behind the generated tape and its entry decisions.</p></div></div>
    <section className="panel rules" aria-labelledby="rules-heading"><div className="panel-head"><div className="section-name"><ShieldCheck size={17} /><div><h2 id="rules-heading">Risk limits modeled in this release</h2><p>All evaluated against synthetic equity</p></div></div></div>
      <ul className="rule-list">{limits.map(([value, title, note]) => <li key={title}><strong className="mono">{value}</strong><div><h3>{title}</h3><p>{note}</p></div></li>)}</ul>
      <p className="rule-note">Size is floored, not rounded up; if 0.01 lots does not fit, the entry is rejected. Stops are chosen before sizing. A shock or missing quote can still produce a loss beyond the entry estimate. There is no separate lifetime shutdown.</p>
    </section>
    <section className="panel rules" aria-labelledby="method-heading"><div className="panel-head"><div className="section-name"><CircleHelp size={17} /><div><h2 id="method-heading">How to read a run</h2><p>One transparent baseline, no broker inputs</p></div></div></div>
      <div className="method">
        <p>Each six-minute tape uses a fictional UTC clock and one possible quote per second. The rule compares the current quote with the previous {rule.lookback_seconds} consecutive quotes, rejects spreads above {rule.max_spread_points} points, and exits on the stop, objective, time limit ({rule.hold_seconds} seconds on an observed quote), or end of replay. No quotes are invented inside a gap.</p>
        <p>Simulated long entries pay the ask; shorts receive the bid, with extra modeled slippage in both directions and a fee at entry and exit. Coverage counts 1-, 5-, and 10-second bars. The timeline is an inspection tool; the summary always shows the completed run.</p>
        <p>Broker-specific execution, simultaneous positions, and broker-midnight reset are outside this release. Actual orders and protection belong to the future native MQL5 EA and require separate validation.</p>
      </div>
    </section>
  </>;
}

export default function App() {
  const [page, setPage] = useState(pageFromURL);
  const [attempt, setAttempt] = useState(0);
  const [config, setConfig] = useState(null);
  const [form, setForm] = useState(null);
  const [result, setResult] = useState(null);
  const [viewId, setViewId] = useState(0);
  const [saved, setSaved] = useState(null);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [busy, setBusy] = useState('loading');
  const [reload, setReload] = useState(0);

  useEffect(() => {
    const onHash = () => { if (window.location.hash !== '#main') setPage(pageFromURL()); };
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setBusy('loading');
    setError(null);
    async function boot() {
      try {
        const reply = await loadConfig(controller.signal);
        if (controller.signal.aborted) return;
        setConfig(reply);
        setForm(toForm(reply.defaults));
        const initial = await runReplay(reply.defaults, controller.signal);
        if (!controller.signal.aborted) setResult(initial);
      } catch (e) {
        if (!controller.signal.aborted) setError(e.message);
      } finally {
        if (!controller.signal.aborted) setBusy(null);
      }
    }
    boot();
    return () => controller.abort();
  }, [attempt]);

  const open = useCallback(({ run, result }) => {
    setForm(toForm(result.inputs));
    setResult(result);
    setSaved(run);
    setViewId(prev => prev + 1);
    setError(null);
    setNotice('Opened the saved result without running the engine again.');
    window.location.hash = '#replay';
    setPage('replay');
  }, []);

  async function onRun(event) {
    event.preventDefault();
    if (busy) return;
    setError(null);
    setNotice(null);
    const parsed = parseForm(form);
    if (parsed.error) return setError(parsed.error);
    setBusy('run');
    try {
      const next = await runReplay(parsed.input);
      setResult(next);
      setSaved(null);
      setViewId(prev => prev + 1);
    } catch (e) {
      setError(result ? `${e.message} The last valid result is still shown below.` : e.message);
    } finally {
      setBusy(null);
    }
  }

  const pendingChange = result && form && !sameInput(parseForm(form).input, result.inputs);
  async function onSave() {
    if (busy || !result || !config?.can_save_runs || pendingChange) return;
    setError(null);
    setNotice(null);
    setBusy('save');
    try {
      const reply = await saveRun(result.inputs);
      setSaved(reply.run);
      setNotice(reply.created ? 'Run saved to SQLite on this PC.' : 'Already saved. The original result and save time are unchanged.');
      setReload(value => value + 1);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(null);
    }
  }

  return <Shell page={page} config={config}>
    {!config ? <div className="panel empty"><h1>{error ? 'Replay unavailable' : 'Opening Tickframe…'}</h1>
      {error ? <><p role="alert">{error}</p><button type="button" className="btn primary" onClick={() => setAttempt(n => n + 1)}>Retry connection</button></> : <p role="status">Connecting to the synthetic replay service.</p>}
    </div> : page === 'saved-runs' ? <SavedRuns config={config} onOpen={open} reload={reload} working={!!busy} /> : page === 'risk-rules' ? <Rules config={config} /> : <>
      <div className="hero">
        <div><p className="eyebrow"><Activity size={14} /> SIMULATION WORKSPACE</p><h1>Offline replay</h1>
          <p>Generate a repeatable market tape and inspect how the baseline behaves after modeled costs.</p></div>
        <div className="save-area"><button type="button" className="btn secondary" disabled={!config.can_save_runs || !result || !!busy || pendingChange}
          aria-describedby={!config.can_save_runs ? 'save-mode' : undefined} onClick={onSave}><Save size={16} />{busy === 'save' ? 'Saving…' : 'Save run'}</button>
          {!config.can_save_runs && <small id="save-mode">Available on your PC</small>}</div>
      </div>
      <div className="provenance">
        <FlaskConical size={16} /><div><strong>Simulation only</strong><span> No feed connected. All quotes, fills and outcomes are generated.</span></div>
        <span className="provenance-tag mono">USD MODEL</span>
      </div>
      {error && <p className="feedback error" role="alert">{error}</p>}
      {notice && <p className="feedback success" role="status">{notice}</p>}
      {result && <>
        <div className="run-id-line" aria-label="Displayed run inputs">
          <span className="run-instrument mono">{result.inputs.instrument}</span><span>{scenarioFor(config, result.inputs.scenario).label}</span><span>Seed {result.inputs.seed}</span>
          <span className="fictional-time">Tape start: <time dateTime={result.synthetic_start_utc}>12:00 UTC (synthetic)</time></span>
          {saved && <span className="save-time">Saved: <time dateTime={saved.saved_at_utc}>{saveClock(saved.saved_at_utc)}</time></span>}
        </div>
        <Stats result={result} />
      </>}
      <div className="replay-grid">
        {result ? <ReplayChart key={viewId} result={result} /> : <div className="panel empty" role="status"><h2>{busy ? 'Generating the tape…' : 'No result to display'}</h2><p>Use Replay settings to generate a run.</p></div>}
        <RunSettings config={config} form={form} setForm={setForm} onRun={onRun} busy={!!busy} pendingChange={pendingChange} />
      </div>
      {result && <RunLog key={viewId} result={result} />}
      <div className="run-footer"><a href="#risk-rules">Read the model rules <ArrowUpRight size={13} /></a><span>Simulation results are not evidence of live performance.</span></div>
    </>}
  </Shell>;
}
