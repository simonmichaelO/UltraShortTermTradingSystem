import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  Bell,
  Cpu,
  Download,
  KeyRound,
  LayoutDashboard,
  Lock,
  LogOut,
  RefreshCw,
  ShieldAlert,
  Sliders,
  TrendingUp,
} from 'lucide-react';
import {
  formatBps,
  formatMoneyCents,
  getStoredToken,
  platformApi,
  setStoredToken,
} from './services/platform-api.js';

const TABS = [
  { id: 'overview', label: 'Main Overview', icon: LayoutDashboard },
  { id: 'trading', label: 'Trading Activity', icon: Activity },
  { id: 'strategies', label: 'Strategies', icon: TrendingUp },
  { id: 'risk', label: 'Risk Dashboard', icon: ShieldAlert },
  { id: 'ea', label: 'EA & Alerts', icon: Cpu },
  { id: 'controls', label: 'Controls & Audit', icon: Sliders },
  { id: 'security', label: 'Security & Users', icon: KeyRound },
];

function Gauge({ label, valueBps, limitBps, color = '#38bdf8', subtitle }) {
  const pct = limitBps > 0 ? Math.min(100, (Number(valueBps || 0) / limitBps) * 100) : 0;
  const barColor = pct >= 85 ? '#ef4444' : pct >= 60 ? '#f59e0b' : color;
  return (
    <div style={{ marginBottom: 12 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13 }}>
        <span>{label}</span>
        <strong>
          {formatBps(valueBps)} / {formatBps(limitBps)}
        </strong>
      </div>
      <div className="tf-bar">
        <div style={{ width: `${pct}%`, background: barColor }} />
      </div>
      {subtitle && <div className="tf-kpi-sub">{subtitle}</div>}
    </div>
  );
}

export default function OperationalApp() {
  const [token, setToken] = useState(getStoredToken);
  const [user, setUser] = useState(null);
  const [tab, setTab] = useState('overview');
  const [loginForm, setLoginForm] = useState({ username: '', password: '', totp_code: '' });
  const [authError, setAuthError] = useState('');
  const [statusMsg, setStatusMsg] = useState('');
  const [errorMsg, setErrorMsg] = useState('');
  const [loading, setLoading] = useState(false);

  const [overview, setOverview] = useState(null);
  const [trading, setTrading] = useState({ positions: [], trade_history: [] });
  const [strategies, setStrategies] = useState({ strategies: [], selected_instrument: 0, instruments: [] });
  const [risk, setRisk] = useState({ limits: {}, account: null, risk_events: [], overall_shutdown: false });
  const [eaInstances, setEaInstances] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [commands, setCommands] = useState({ commands: [], acks: [] });
  const [auditEvents, setAuditEvents] = useState([]);
  const [metrics, setMetrics] = useState(null);
  const [usersList, setUsersList] = useState([]);

  // Confirmation modal for EMERGENCY_STOP & security forms
  const [pendingAction, setPendingAction] = useState(null);
  const [confirmWord, setConfirmWord] = useState('');
  const [newDeviceForm, setNewDeviceForm] = useState({ device_id: '', label: '', environment: 'DEMO' });
  const [createdDeviceToken, setCreatedDeviceToken] = useState(null);
  const [totpSetup, setTotpSetup] = useState(null);
  const [totpVerifyCode, setTotpVerifyCode] = useState('');
  const [pwForm, setPwForm] = useState({ current_password: '', new_password: '' });
  const [newUserForm, setNewUserForm] = useState({ username: '', password: '', role: 'OPERATOR' });

  const loadAll = useCallback(async () => {
    if (!token) return;
    try {
      const [meRes, ov, tr, st, rk, eas, al, cmds, aud, met] = await Promise.all([
        platformApi.me({ token }),
        platformApi.overview({ token }),
        platformApi.trading({ token }),
        platformApi.strategies({ token }),
        platformApi.risk({ token }),
        platformApi.eaInstances({ token }),
        platformApi.alerts({ token }),
        platformApi.commands({ token }),
        platformApi.audit({ token }),
        platformApi.metrics({ token }),
      ]);
      setUser(meRes.user);
      setOverview(ov);
      setTrading(tr);
      setStrategies(st);
      setRisk(rk);
      setEaInstances(eas.instances || []);
      setAlerts(al.alerts || []);
      setCommands(cmds);
      setAuditEvents(aud.audit_events || []);
      setMetrics(met);
      if (meRes.user?.role === 'OWNER') {
        const uRes = await platformApi.listUsers({ token }).catch(() => ({ users: [] }));
        setUsersList(uRes.users || []);
      }
      setErrorMsg('');
    } catch (err) {
      if (err.status === 401) {
        setStoredToken('');
        setToken('');
        setUser(null);
      } else {
        setErrorMsg(err.message || 'Backend connection error.');
      }
    }
  }, [token]);

  useEffect(() => {
    if (!token) return;
    loadAll();
    const timer = setInterval(loadAll, 2500);
    return () => clearInterval(timer);
  }, [token, loadAll]);

  async function handleLogin(e) {
    e.preventDefault();
    setAuthError('');
    setLoading(true);
    try {
      const res = await platformApi.login(loginForm.username, loginForm.password, loginForm.totp_code);
      setStoredToken(res.token);
      setToken(res.token);
      setUser(res.user);
      setLoginForm({ username: '', password: '', totp_code: '' });
    } catch (err) {
      setAuthError(err.message || 'Authentication failed.');
    } finally {
      setLoading(false);
    }
  }

  async function handleLogout() {
    try {
      await platformApi.logout({ token });
    } catch {
      // Clear local session regardless.
    }
    setStoredToken('');
    setToken('');
    setUser(null);
  }

  async function submitCommand(kind, arg_int = 0, confirmed = true) {
    const targetDevice = overview?.ea?.device_id || eaInstances[0]?.device_id;
    if (!targetDevice) {
      setErrorMsg('No EA device registered yet.');
      return;
    }
    try {
      const res = await platformApi.queueCommand(
        {
          device_id: targetDevice,
          kind,
          arg_int,
          confirmed,
          idempotency_key: `${kind}-${arg_int}-${Date.now()}`,
        },
        { token },
      );
      setStatusMsg(`Command #${res.command_id} (${res.kind_name}) queued [${res.status}]. Waiting for EA confirmation.`);
      setErrorMsg('');
      await loadAll();
    } catch (err) {
      setErrorMsg(err.message || 'Command failed.');
    }
  }

  async function handleExportCsv(kind) {
    try {
      const res = kind === 'trades'
        ? await platformApi.exportTradesCsv({ token })
        : await platformApi.exportAuditCsv({ token });
      const blob = new Blob([res.csv], { type: 'text/csv;charset=utf-8' });
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = res.filename || `tickframe-${kind}.csv`;
      a.click();
    } catch (err) {
      setErrorMsg(err.message || 'CSV export failed.');
    }
  }

  async function handleRegisterDevice(e) {
    e.preventDefault();
    try {
      const res = await platformApi.registerDevice(
        newDeviceForm.device_id,
        newDeviceForm.label,
        newDeviceForm.environment,
        { token },
      );
      setCreatedDeviceToken(res);
      setNewDeviceForm({ device_id: '', label: '', environment: 'DEMO' });
      await loadAll();
    } catch (err) {
      setErrorMsg(err.message || 'Failed to register device.');
    }
  }

  if (!token) {
    return (
      <div className="tf-login-wrap">
        <form className="tf-login-card" onSubmit={handleLogin}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
            <h1 style={{ margin: 0, fontSize: 22 }}>Tickframe</h1>
            <span className="tf-pill warn">DEMO-ONLY</span>
          </div>
          <p style={{ color: 'var(--muted)', fontSize: 13, marginTop: 0 }}>
            Authenticated operator dashboard. Live-money execution is permanently locked during this stage.
          </p>
          {authError && <div className="tf-alert-box">{authError}</div>}
          <div style={{ marginBottom: 12 }}>
            <label className="tf-kpi-label">Username</label>
            <input
              className="tf-input"
              value={loginForm.username}
              onChange={(e) => setLoginForm({ ...loginForm, username: e.target.value })}
              required
              autoComplete="username"
            />
          </div>
          <div style={{ marginBottom: 12 }}>
            <label className="tf-kpi-label">Password</label>
            <input
              className="tf-input"
              type="password"
              value={loginForm.password}
              onChange={(e) => setLoginForm({ ...loginForm, password: e.target.value })}
              required
              autoComplete="current-password"
            />
          </div>
          <div style={{ marginBottom: 16 }}>
            <label className="tf-kpi-label">2FA TOTP Code (if enabled)</label>
            <input
              className="tf-input"
              placeholder="6-digit code"
              value={loginForm.totp_code}
              onChange={(e) => setLoginForm({ ...loginForm, totp_code: e.target.value })}
              inputMode="numeric"
            />
          </div>
          <button className="tf-btn primary" type="submit" disabled={loading} style={{ width: '100%', justifyContent: 'center' }}>
            {loading ? 'Signing in...' : 'Sign In'}
          </button>
        </form>
      </div>
    );
  }

  const acct = overview?.account || {};
  const ea = overview?.ea || {};
  const isConnected = ea.connection_status === 'CONNECTED';
  const isSimulated = overview?.source_tag === 'SIMULATED';
  const canCommand = user?.role === 'OWNER' || user?.role === 'OPERATOR';

  return (
    <div>
      <div className="tf-banner">
        <div style={{ display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' }}>
          <span className="tf-pill warn">
            <Lock size={12} /> DEMO-ONLY · LIVE TRADING LOCKED
          </span>
          <span className={`tf-pill ${isSimulated ? 'sim' : 'info'}`}>
            DATA SOURCE: {overview?.source_tag || 'UNCONNECTED'}
          </span>
          <span className={`tf-pill ${isConnected ? 'good' : 'danger'}`}>
            EA: {ea.connection_status || 'DISCONNECTED'} ({ea.runtime_mode_name || 'OFF'})
          </span>
        </div>
        <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
          <span style={{ color: '#c7d2fe' }}>
            {user?.username} ({user?.role})
          </span>
          <button className="tf-btn" onClick={loadAll} title="Refresh">
            <RefreshCw size={13} />
          </button>
          <button className="tf-btn" onClick={handleLogout}>
            <LogOut size={13} /> Sign Out
          </button>
        </div>
      </div>

      <div className="tf-shell">
        <aside className="tf-nav">
          <div className="tf-brand">
            <h1>Tickframe</h1>
            <p>Ultra-Short-Term Operational Console</p>
          </div>
          {TABS.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              className={`tf-nav-btn ${tab === id ? 'active' : ''}`}
              onClick={() => setTab(id)}
            >
              <Icon size={16} />
              <span>{label}</span>
              {id === 'ea' && (overview?.unread_alerts || 0) > 0 && (
                <span className="tf-pill danger" style={{ marginLeft: 'auto' }}>
                  {overview.unread_alerts}
                </span>
              )}
            </button>
          ))}
        </aside>

        <main className="tf-main">
          {!isConnected && (
            <div className="tf-alert-box">
              <strong>EA Disconnected:</strong> New automated entries are disabled. Existing positions continue receiving local MT5 protective stop and risk management.
            </div>
          )}
          {errorMsg && <div className="tf-alert-box">{errorMsg}</div>}
          {statusMsg && (
            <div className="tf-card" style={{ borderColor: 'rgba(56,189,248,0.45)', marginBottom: 14 }}>
              {statusMsg}
            </div>
          )}

          {tab === 'overview' && (
            <div>
              <div className="tf-header">
                <h2>Main Operational Overview</h2>
                <span className="tf-pill info">System: {overview?.system_health || 'UNKNOWN'}</span>
              </div>
              <div className="tf-grid">
                <div className="tf-card">
                  <div className="tf-kpi-label">Balance</div>
                  <div className="tf-kpi-val">{formatMoneyCents(acct.balance_cents)}</div>
                  <div className="tf-kpi-sub">Alias: {acct.account_alias || '—'}</div>
                </div>
                <div className="tf-card">
                  <div className="tf-kpi-label">Equity</div>
                  <div className="tf-kpi-val">{formatMoneyCents(acct.equity_cents)}</div>
                  <div className="tf-kpi-sub">Floating P/L: {formatMoneyCents(acct.floating_pnl_cents)}</div>
                </div>
                <div className="tf-card">
                  <div className="tf-kpi-label">Daily P/L & Intraday DD</div>
                  <div className="tf-kpi-val">{formatMoneyCents(acct.daily_pnl_cents)}</div>
                  <div className="tf-kpi-sub">Daily DD from HWM: {formatBps(acct.daily_drawdown_bps)} / 40.00%</div>
                </div>
                <div className="tf-card">
                  <div className="tf-kpi-label">Open Risk & Margin</div>
                  <div className="tf-kpi-val">{formatBps(acct.aggregate_open_risk_bps)}</div>
                  <div className="tf-kpi-sub">Margin Util: {formatBps(acct.margin_util_bps)} / 70.00% · {overview?.open_positions_count || 0} open</div>
                </div>
              </div>

              <div className="tf-card">
                <h3>10-Instrument Universe (Single Selected Entry Instrument)</h3>
                <div className="tf-table-wrap">
                  <table className="tf-table">
                    <thead>
                      <tr>
                        <th>Symbol</th>
                        <th>Broker Symbol</th>
                        <th>Session</th>
                        <th>Regime</th>
                        <th>Bid / Ask</th>
                        <th>Spread (pts)</th>
                        <th>Entry Selection</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(overview?.instruments || []).map((inst) => {
                        const isSelected = ea.selected_instrument === inst.instrument_index;
                        return (
                          <tr key={inst.instrument_index}>
                            <td><strong>{inst.canonical_symbol}</strong></td>
                            <td>{inst.broker_symbol}</td>
                            <td>
                              <span className={`tf-pill ${inst.session_open ? 'good' : 'warn'}`}>
                                {inst.session_open ? 'OPEN' : 'CLOSED'}
                              </span>
                            </td>
                            <td>{inst.regime}</td>
                            <td>{inst.bid ? `${inst.bid} / ${inst.ask}` : '—'}</td>
                            <td>{inst.spread_points}</td>
                            <td>
                              {isSelected ? (
                                <span className="tf-pill info">ACTIVE ENTRY</span>
                              ) : (
                                <button
                                  className="tf-btn"
                                  disabled={!canCommand}
                                  onClick={() => submitCommand('SET_INSTRUMENT', inst.instrument_index, true)}
                                >
                                  Select
                                </button>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {tab === 'trading' && (
            <div>
              <div className="tf-header">
                <h2>Trading Activity</h2>
                <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                  <button className="tf-btn" onClick={() => handleExportCsv('trades')}>
                    <Download size={13} /> Export Trades CSV
                  </button>
                  <span className={`tf-pill ${isSimulated ? 'sim' : 'info'}`}>{overview?.source_tag || 'DEMO'}</span>
                </div>
              </div>
              <div className="tf-card">
                <h3>Open Positions ({trading.positions.length}) — EA & Manual Separated</h3>
                <div className="tf-table-wrap">
                  <table className="tf-table">
                    <thead>
                      <tr>
                        <th>Ticket</th>
                        <th>Symbol</th>
                        <th>Side</th>
                        <th>Origin</th>
                        <th>Lots</th>
                        <th>Entry / Current</th>
                        <th>SL / TP</th>
                        <th>Strategy</th>
                        <th>Unrealized P/L</th>
                        <th>Source</th>
                      </tr>
                    </thead>
                    <tbody>
                      {trading.positions.length === 0 ? (
                        <tr><td colSpan={10} style={{ color: 'var(--muted)' }}>No open positions.</td></tr>
                      ) : (
                        trading.positions.map((p) => (
                          <tr key={p.ticket}>
                            <td>#{p.ticket}</td>
                            <td><strong>{p.symbol}</strong></td>
                            <td><span className={`tf-pill ${p.direction === 'BUY' ? 'good' : 'danger'}`}>{p.direction}</span></td>
                            <td><span className={`tf-pill ${p.is_manual ? 'warn' : 'info'}`}>{p.is_manual ? 'MANUAL' : 'EA'}</span></td>
                            <td>{p.volume_lots}</td>
                            <td>{p.entry_price} / {p.current_price}</td>
                            <td>{p.sl_price || '—'} / {p.tp_price || '—'}</td>
                            <td>{p.strategy_name}</td>
                            <td style={{ color: p.unrealized_pnl_cents >= 0 ? '#86efac' : '#fca5a5' }}>
                              {formatMoneyCents(p.unrealized_pnl_cents)}
                            </td>
                            <td>{p.source_tag}</td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="tf-card">
                <h3>Closed Trade History ({trading.trade_history.length})</h3>
                <div className="tf-table-wrap">
                  <table className="tf-table">
                    <thead>
                      <tr>
                        <th>Ticket</th>
                        <th>Symbol</th>
                        <th>Side</th>
                        <th>Lots</th>
                        <th>Entry / Exit</th>
                        <th>Realized P/L</th>
                        <th>Fees</th>
                        <th>Strategy</th>
                        <th>Reason</th>
                        <th>Source</th>
                      </tr>
                    </thead>
                    <tbody>
                      {trading.trade_history.length === 0 ? (
                        <tr><td colSpan={10} style={{ color: 'var(--muted)' }}>No closed trades recorded yet.</td></tr>
                      ) : (
                        trading.trade_history.map((tr) => (
                          <tr key={tr.trade_id}>
                            <td>#{tr.ticket}</td>
                            <td><strong>{tr.symbol}</strong></td>
                            <td>{tr.direction}</td>
                            <td>{tr.volume_lots}</td>
                            <td>{tr.entry_price} / {tr.exit_price}</td>
                            <td style={{ color: tr.realized_pnl_cents >= 0 ? '#86efac' : '#fca5a5' }}>
                              {formatMoneyCents(tr.realized_pnl_cents)}
                            </td>
                            <td>{formatMoneyCents(tr.fees_cents)}</td>
                            <td>{tr.strategy_name}</td>
                            <td>{tr.exit_reason}</td>
                            <td>{tr.source_tag}</td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {tab === 'strategies' && (
            <div>
              <div className="tf-header">
                <h2>Strategy Monitoring</h2>
                <span className="tf-pill warn">Uncalibrated Structural Baselines (Pre-Validation)</span>
              </div>
              <div className="tf-grid-2">
                {(strategies.strategies || []).map((st) => (
                  <div className="tf-card" key={st.id}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                      <strong>{st.name}</strong>
                      <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
                        <span className={`tf-pill ${st.status === 'QUALIFIED' ? 'good' : 'info'}`}>{st.status || 'IDLE'}</span>
                        <button
                          className="tf-btn"
                          disabled={!canCommand}
                          onClick={() => platformApi.toggleStrategy(st.id, !st.enabled, { token }).then(loadAll)}
                        >
                          {st.enabled ? 'Disable' : 'Enable'}
                        </button>
                      </div>
                    </div>
                    <div className="tf-kpi-sub" style={{ marginBottom: 8 }}>
                      Regime Fit: {(st.regime_fit || []).join(', ')}
                    </div>
                    <Gauge label="Setup Quality Score" valueBps={(st.setup_score || 0) * 100} limitBps={10000} />
                    <div style={{ fontSize: 13, color: 'var(--muted)' }}>{st.explanation}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {tab === 'risk' && (
            <div>
              <div className="tf-header">
                <h2>Authoritative Risk Dashboard</h2>
                <span className="tf-pill good">Overall Drawdown Shutdown: DISABLED (Monitored Only)</span>
              </div>
              <div className="tf-grid-2">
                <div className="tf-card">
                  <h3>Live Risk Utilization vs Specification Caps</h3>
                  <Gauge
                    label="Aggregate Open Risk"
                    valueBps={risk.account?.aggregate_open_risk_bps || 0}
                    limitBps={risk.limits?.max_aggregate_open_risk_bps || 4000}
                    subtitle="Includes manual positions; max 10% single-trade risk enforced in EA risk token."
                  />
                  <Gauge
                    label="Margin Utilization"
                    valueBps={risk.account?.margin_util_bps || 0}
                    limitBps={risk.limits?.max_margin_utilization_bps || 7000}
                  />
                  <Gauge
                    label="Daily Drawdown from Intraday Equity HWM"
                    valueBps={risk.account?.daily_drawdown_bps || 0}
                    limitBps={risk.limits?.daily_drawdown_shutdown_bps || 4000}
                    subtitle={`Daily DD Latch: ${risk.account?.daily_dd_latched ? 'ACTIVE' : 'CLEAR'} · Daily TP Target: 1,500%`}
                  />
                  <Gauge
                    label="Overall Drawdown (Diagnostic Only — Never Shuts Down)"
                    valueBps={risk.account?.overall_dd_bps || 0}
                    limitBps={10000}
                    color="#a855f7"
                    subtitle={`Max Observed Overall DD: ${formatBps(risk.account?.overall_max_dd_bps || 0)} · overall_shutdown = false`}
                  />
                </div>
                <div className="tf-card">
                  <h3>Risk Policy Invariants</h3>
                  <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13, color: 'var(--muted)', lineHeight: 1.8 }}>
                    <li>Max individual trade loss: <strong style={{ color: 'var(--text)' }}>10.00%</strong> of equity</li>
                    <li>Max aggregate open risk: <strong style={{ color: 'var(--text)' }}>40.00%</strong> of equity (manual + EA)</li>
                    <li>Max margin utilisation: <strong style={{ color: 'var(--text)' }}>70.00%</strong></li>
                    <li>Daily drawdown shutdown: <strong style={{ color: 'var(--text)' }}>40.00%</strong> from intraday HWM (survives restart)</li>
                    <li>Daily profit target: <strong style={{ color: 'var(--text)' }}>1,500.00%</strong> of starting daily equity</li>
                    <li>Default simultaneous positions: <strong style={{ color: 'var(--text)' }}>~5</strong> · Hedging required</li>
                    <li>Separate overall drawdown shutdown: <strong style={{ color: '#86efac' }}>FALSE (prohibited)</strong></li>
                  </ul>
                </div>
              </div>
              <div className="tf-card">
                <h3>Recent Risk Events ({risk.risk_events.length})</h3>
                <div className="tf-table-wrap">
                  <table className="tf-table">
                    <thead><tr><th>Severity</th><th>Type</th><th>Metric</th><th>Limit</th><th>Detail</th></tr></thead>
                    <tbody>
                      {risk.risk_events.length === 0 ? (
                        <tr><td colSpan={5} style={{ color: 'var(--muted)' }}>No risk violations recorded.</td></tr>
                      ) : (
                        risk.risk_events.map((ev) => (
                          <tr key={ev.event_id}>
                            <td><span className="tf-pill warn">{ev.severity}</span></td>
                            <td>{ev.event_type}</td>
                            <td>{formatBps(ev.metric_bps)}</td>
                            <td>{formatBps(ev.limit_bps)}</td>
                            <td>{ev.detail}</td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {tab === 'ea' && (
            <div>
              <div className="tf-header">
                <h2>EA Management & Alerts</h2>
              </div>
              <div className="tf-card">
                <h3>Connected EA Instances ({eaInstances.length})</h3>
                <div className="tf-table-wrap">
                  <table className="tf-table">
                    <thead>
                      <tr><th>Device ID</th><th>Label</th><th>Env</th><th>Status</th><th>Mode</th><th>Selected Inst</th><th>Last Error</th><th>Actions</th></tr>
                    </thead>
                    <tbody>
                      {eaInstances.map((inst) => (
                        <tr key={inst.device_id}>
                          <td><strong>{inst.device_id}</strong></td>
                          <td>{inst.label}</td>
                          <td><span className="tf-pill info">{inst.environment}</span></td>
                          <td>
                            <span className={`tf-pill ${inst.connection_status === 'CONNECTED' ? 'good' : 'danger'}`}>
                              {inst.connection_status}
                            </span>
                          </td>
                          <td>{inst.runtime_mode_name}</td>
                          <td>{inst.selected_instrument}</td>
                          <td style={{ color: 'var(--muted)' }}>{inst.last_error || '—'}</td>
                          <td style={{ display: 'flex', gap: 6 }}>
                            {user?.role === 'OWNER' && (
                              <>
                                <button
                                  className="tf-btn"
                                  onClick={() => platformApi.rotateDevice(inst.device_id, { token }).then((r) => { setCreatedDeviceToken(r); loadAll(); })}
                                >
                                  Rotate Token
                                </button>
                                <button
                                  className="tf-btn danger"
                                  onClick={() => platformApi.revokeDevice(inst.device_id, { token }).then(loadAll)}
                                >
                                  Revoke
                                </button>
                              </>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {user?.role === 'OWNER' && (
                <div className="tf-card">
                  <h3>Register DEMO / SIMULATED EA Device</h3>
                  <form onSubmit={handleRegisterDevice} style={{ display: 'flex', gap: 10, flexWrap: 'wrap', alignItems: 'end' }}>
                    <div style={{ flex: 1, minWidth: 160 }}>
                      <label className="tf-kpi-label">Device ID</label>
                      <input className="tf-input" value={newDeviceForm.device_id} onChange={(e) => setNewDeviceForm({ ...newDeviceForm, device_id: e.target.value })} placeholder="mt5-demo-02" required />
                    </div>
                    <div style={{ flex: 1, minWidth: 180 }}>
                      <label className="tf-kpi-label">Label</label>
                      <input className="tf-input" value={newDeviceForm.label} onChange={(e) => setNewDeviceForm({ ...newDeviceForm, label: e.target.value })} placeholder="Windows MT5 Demo" required />
                    </div>
                    <div>
                      <label className="tf-kpi-label">Environment</label>
                      <select className="tf-input" value={newDeviceForm.environment} onChange={(e) => setNewDeviceForm({ ...newDeviceForm, environment: e.target.value })}>
                        <option value="DEMO">DEMO</option>
                        <option value="SIMULATED">SIMULATED</option>
                      </select>
                    </div>
                    <button className="tf-btn primary" type="submit">Register Device</button>
                  </form>
                  {createdDeviceToken && (
                    <div style={{ marginTop: 12, padding: 12, background: 'var(--bg)', borderRadius: 8, fontSize: 12 }}>
                      <strong>One-Time Device Token ({createdDeviceToken.device_id}):</strong> <code>{createdDeviceToken.device_token}</code>
                    </div>
                  )}
                </div>
              )}

              <div className="tf-card">
                <h3><Bell size={14} style={{ verticalAlign: 'middle' }} /> System Alerts ({alerts.length})</h3>
                <div className="tf-table-wrap">
                  <table className="tf-table">
                    <thead><tr><th>Severity</th><th>Code</th><th>Title</th><th>Detail</th><th>Action</th></tr></thead>
                    <tbody>
                      {alerts.map((al) => (
                        <tr key={al.alert_id}>
                          <td><span className={`tf-pill ${al.severity === 'CRITICAL' || al.severity === 'URGENT' ? 'danger' : 'warn'}`}>{al.severity}</span></td>
                          <td>{al.code}</td>
                          <td><strong>{al.title}</strong></td>
                          <td>{al.detail}</td>
                          <td>
                            {al.acknowledged ? (
                              <span style={{ color: 'var(--muted)' }}>Acked</span>
                            ) : (
                              <button className="tf-btn" onClick={() => platformApi.ackAlert(al.alert_id, { token }).then(loadAll)}>
                                Acknowledge
                              </button>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {tab === 'controls' && (
            <div>
              <div className="tf-header">
                <h2>Operator Controls & Audit Trail</h2>
                <span className="tf-pill warn">RBAC + Confirmation + Audit + EA ACK</span>
              </div>
              <div className="tf-card">
                <h3>Trading Mode Controls (OFF / PAPER_SIM never flatten open positions)</h3>
                <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginBottom: 12 }}>
                  <button className="tf-btn" disabled={!canCommand} onClick={() => submitCommand('SET_OFF', 0, true)}>Set OFF</button>
                  <button className="tf-btn" disabled={!canCommand} onClick={() => submitCommand('SET_MONITOR', 0, true)}>Monitor Only</button>
                  <button className="tf-btn primary" disabled={!canCommand} onClick={() => submitCommand('SET_PAPER_SIM', 0, true)}>Paper Sim</button>
                  <button className="tf-btn warn" disabled={!canCommand} onClick={() => submitCommand('SET_DEMO_CONTROLLED', 0, true)}>Demo Controlled</button>
                  <button className="tf-btn" disabled title="Permanently locked in DEMO-ONLY stage">
                    <Lock size={13} /> Live Auto (LOCKED)
                  </button>
                  <button
                    className="tf-btn danger"
                    disabled={!canCommand}
                    onClick={() => { setPendingAction('EMERGENCY_STOP'); setConfirmWord(''); }}
                  >
                    <AlertTriangle size={13} /> Emergency Stop
                  </button>
                  <button className="tf-btn" disabled={!canCommand} onClick={() => submitCommand('CLEAR_EMERGENCY', 0, true)}>
                    Clear Emergency
                  </button>
                </div>
                <div className="tf-kpi-sub">
                  Restarting the EA never restores active authorisation automatically. All mode transitions require explicit EA confirmation.
                </div>
              </div>

              <div className="tf-card">
                <h3>Command Lifecycle (ACCEPTED → DELIVERED → EXECUTED / CONFIRMED)</h3>
                <div className="tf-table-wrap">
                  <table className="tf-table">
                    <thead><tr><th>ID</th><th>Device</th><th>Command</th><th>Arg</th><th>Status</th></tr></thead>
                    <tbody>
                      {(commands.commands || []).map((c) => (
                        <tr key={c.command_id}>
                          <td>#{c.command_id}</td>
                          <td>{c.device_id}</td>
                          <td><strong>{c.kind_name}</strong></td>
                          <td>{c.arg_int}</td>
                          <td>
                            <span className={`tf-pill ${c.status === 'CONFIRMED' ? 'good' : c.status === 'REJECTED' ? 'danger' : 'info'}`}>
                              {c.status}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="tf-card">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
                  <h3 style={{ margin: 0 }}>Immutable Audit Trail ({auditEvents.length})</h3>
                  <button className="tf-btn" onClick={() => handleExportCsv('audit')}>
                    <Download size={13} /> Export Audit CSV
                  </button>
                </div>
                <div className="tf-table-wrap">
                  <table className="tf-table">
                    <thead><tr><th>Actor</th><th>Action</th><th>Target</th><th>Outcome</th></tr></thead>
                    <tbody>
                      {auditEvents.slice(0, 30).map((ev) => (
                        <tr key={ev.audit_id}>
                          <td>{ev.actor_type}:{ev.actor_id}</td>
                          <td><strong>{ev.action}</strong></td>
                          <td>{ev.target}</td>
                          <td>{ev.outcome}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {tab === 'security' && (
            <div>
              <div className="tf-header">
                <h2>Security, 2FA & System Metrics</h2>
                <span className="tf-pill good">Argon2id · RFC 6238 TOTP · RBAC</span>
              </div>
              <div className="tf-grid-2">
                <div className="tf-card">
                  <h3>Two-Factor Authentication (TOTP 2FA)</h3>
                  <p className="tf-kpi-sub">Status: <strong>{user?.totp_enabled ? 'ENABLED' : 'NOT ENABLED'}</strong></p>
                  {!user?.totp_enabled ? (
                    <div>
                      <button
                        className="tf-btn primary"
                        onClick={() => platformApi.setupTotp({ token }).then(setTotpSetup).catch((e) => setErrorMsg(e.message))}
                      >
                        Initialize TOTP Secret
                      </button>
                      {totpSetup && (
                        <div style={{ marginTop: 12 }}>
                          <div className="tf-kpi-sub">Secret: <code>{totpSetup.totp_secret}</code></div>
                          <div className="tf-kpi-sub" style={{ wordBreak: 'break-all' }}>URI: <code>{totpSetup.otpauth_uri}</code></div>
                          <div style={{ display: 'flex', gap: 8, marginTop: 8 }}>
                            <input className="tf-input" placeholder="Enter 6-digit code" value={totpVerifyCode} onChange={(e) => setTotpVerifyCode(e.target.value)} />
                            <button
                              className="tf-btn primary"
                              onClick={() => platformApi.enableTotp(totpVerifyCode, { token }).then(() => { setTotpSetup(null); setTotpVerifyCode(''); setStatusMsg('2FA enabled.'); loadAll(); }).catch((e) => setErrorMsg(e.message))}
                            >
                              Verify & Enable
                            </button>
                          </div>
                        </div>
                      )}
                    </div>
                  ) : (
                    <p className="tf-kpi-sub">2FA is active on your account.</p>
                  )}
                </div>

                <div className="tf-card">
                  <h3>Change Password (Revokes Active Sessions)</h3>
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      platformApi.changePassword(pwForm.current_password, pwForm.new_password, { token })
                        .then(() => { setPwForm({ current_password: '', new_password: '' }); setStoredToken(''); setToken(''); })
                        .catch((err) => setErrorMsg(err.message));
                    }}
                  >
                    <input className="tf-input" type="password" placeholder="Current password" value={pwForm.current_password} onChange={(e) => setPwForm({ ...pwForm, current_password: e.target.value })} required style={{ marginBottom: 8 }} />
                    <input className="tf-input" type="password" placeholder="New password (min 10 chars)" value={pwForm.new_password} onChange={(e) => setPwForm({ ...pwForm, new_password: e.target.value })} required style={{ marginBottom: 10 }} />
                    <button className="tf-btn warn" type="submit">Rotate Password</button>
                  </form>
                </div>
              </div>

              {user?.role === 'OWNER' && (
                <div className="tf-card">
                  <h3>Operator & Viewer Accounts ({usersList.length})</h3>
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      platformApi.createUser(newUserForm.username, newUserForm.password, newUserForm.role, false, { token })
                        .then(() => { setNewUserForm({ username: '', password: '', role: 'OPERATOR' }); setStatusMsg('User created.'); loadAll(); })
                        .catch((err) => setErrorMsg(err.message));
                    }}
                    style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 14 }}
                  >
                    <input className="tf-input" style={{ flex: 1, minWidth: 140 }} placeholder="Username" value={newUserForm.username} onChange={(e) => setNewUserForm({ ...newUserForm, username: e.target.value })} required />
                    <input className="tf-input" style={{ flex: 1, minWidth: 160 }} type="password" placeholder="Password (10+ chars)" value={newUserForm.password} onChange={(e) => setNewUserForm({ ...newUserForm, password: e.target.value })} required />
                    <select className="tf-input" style={{ width: 140 }} value={newUserForm.role} onChange={(e) => setNewUserForm({ ...newUserForm, role: e.target.value })}>
                      <option value="OPERATOR">OPERATOR</option>
                      <option value="VIEWER">VIEWER</option>
                      <option value="OWNER">OWNER</option>
                    </select>
                    <button className="tf-btn primary" type="submit">Create User</button>
                  </form>
                  <div className="tf-table-wrap">
                    <table className="tf-table">
                      <thead><tr><th>Username</th><th>Role</th><th>2FA</th><th>Status</th><th>Action</th></tr></thead>
                      <tbody>
                        {usersList.map((u) => (
                          <tr key={u.user_id}>
                            <td><strong>{u.username}</strong></td>
                            <td>{u.role}</td>
                            <td>{u.totp_enabled ? 'ON' : 'OFF'}</td>
                            <td><span className={`tf-pill ${u.active ? 'good' : 'danger'}`}>{u.active ? 'ACTIVE' : 'DISABLED'}</span></td>
                            <td>
                              {u.user_id !== user.user_id && (
                                <button className="tf-btn" onClick={() => platformApi.setUserActive(u.user_id, !u.active, { token }).then(loadAll)}>
                                  {u.active ? 'Deactivate' : 'Reactivate'}
                                </button>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {metrics && (
                <div className="tf-card">
                  <h3>Live Backend Metrics</h3>
                  <div className="tf-kpi-sub">
                    Connected EAs: <strong>{metrics.connected_eas}/{metrics.total_eas}</strong> · Telemetry Rows: <strong>{metrics.telemetry_records}</strong> · Pending/Confirmed Commands: <strong>{metrics.pending_commands}/{metrics.confirmed_commands}</strong> · Closed Trades: <strong>{metrics.closed_trades}</strong> · Live Locked: <strong>{String(metrics.live_trading_locked)}</strong>
                  </div>
                </div>
              )}
            </div>
          )}
        </main>
      </div>

      {pendingAction === 'EMERGENCY_STOP' && (
        <div className="tf-modal-backdrop">
          <div className="tf-modal">
            <h3 style={{ marginTop: 0, color: '#fca5a5' }}>Confirm Emergency Stop</h3>
            <p style={{ fontSize: 13, color: 'var(--muted)' }}>
              This immediately blocks all new entries on the EA while keeping local protective stops and position management active. Type <strong>CONFIRM</strong> to issue the audited command.
            </p>
            <input
              className="tf-input"
              value={confirmWord}
              onChange={(e) => setConfirmWord(e.target.value)}
              placeholder="Type CONFIRM"
              style={{ marginBottom: 14 }}
            />
            <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end' }}>
              <button className="tf-btn" onClick={() => setPendingAction(null)}>Cancel</button>
              <button
                className="tf-btn danger"
                disabled={confirmWord !== 'CONFIRM'}
                onClick={async () => {
                  setPendingAction(null);
                  await submitCommand('EMERGENCY_STOP', 0, true);
                }}
              >
                Issue Emergency Stop
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
