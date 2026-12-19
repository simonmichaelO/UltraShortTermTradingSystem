/**
 * Tickframe Operational Platform REST API client (/api/v1/*).
 * Strictly DEMO/SIMULATED — never stores credentials in localStorage;
 * keeps session bearer token in sessionStorage only.
 */

const TOKEN_KEY = 'tickframe_session_token';

export function getStoredToken() {
  try {
    return typeof sessionStorage !== 'undefined' ? sessionStorage.getItem(TOKEN_KEY) || '' : '';
  } catch {
    return '';
  }
}

export function setStoredToken(token) {
  try {
    if (typeof sessionStorage === 'undefined') return;
    if (token) sessionStorage.setItem(TOKEN_KEY, token);
    else sessionStorage.removeItem(TOKEN_KEY);
  } catch {
    // Ignore restricted storage environments.
  }
}

export async function apiRequest(path, { method = 'GET', body, token, fetchImpl = fetch } = {}) {
  const headers = { Accept: 'application/json' };
  const authToken = token !== undefined ? token : getStoredToken();
  if (authToken) {
    headers.Authorization = `Bearer ${authToken}`;
    headers['X-Tickframe-Session'] = authToken;
  }
  let payload;
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    payload = JSON.stringify(body);
  }
  const resp = await fetchImpl(path, { method, headers, body: payload, cache: 'no-store' });
  const data = await resp.json().catch(() => ({ error: 'INVALID_RESPONSE', message: 'Invalid JSON response.' }));
  if (!resp.ok) {
    const err = new Error(data.message || `HTTP ${resp.status}`);
    err.status = resp.status;
    err.code = data.error || 'HTTP_ERROR';
    throw err;
  }
  return data;
}

export const platformApi = {
  health: (opts) => apiRequest('/api/v1/health', opts),
  login: (username, password, totp_code, opts) =>
    apiRequest('/api/v1/auth/login', {
      ...opts,
      method: 'POST',
      token: '',
      body: totp_code ? { username, password, totp_code } : { username, password },
    }),
  logout: (opts) => apiRequest('/api/v1/auth/logout', { ...opts, method: 'POST' }),
  me: (opts) => apiRequest('/api/v1/auth/me', opts),
  overview: (opts) => apiRequest('/api/v1/overview', opts),
  trading: (opts) => apiRequest('/api/v1/trading', opts),
  strategies: (opts) => apiRequest('/api/v1/strategies', opts),
  risk: (opts) => apiRequest('/api/v1/risk', opts),
  eaInstances: (opts) => apiRequest('/api/v1/ea/instances', opts),
  registerDevice: (device_id, label, environment = 'DEMO', opts) =>
    apiRequest('/api/v1/ea/devices', {
      ...opts,
      method: 'POST',
      body: { device_id, label, environment },
    }),
  alerts: (opts) => apiRequest('/api/v1/alerts', opts),
  ackAlert: (alertId, opts) => apiRequest(`/api/v1/alerts/${alertId}/ack`, { ...opts, method: 'POST' }),
  commands: (opts) => apiRequest('/api/v1/commands', opts),
  queueCommand: ({ device_id, kind, arg_int = 0, arg_bool = false, confirmed = false, idempotency_key }, opts) =>
    apiRequest('/api/v1/commands', {
      ...opts,
      method: 'POST',
      body: { device_id, kind, arg_int, arg_bool, confirmed, idempotency_key },
    }),
  audit: (opts) => apiRequest('/api/v1/audit', opts),
  updateInstrument: (index, broker_symbol, enabled, opts) =>
    apiRequest(`/api/v1/instruments/${index}`, {
      ...opts,
      method: 'PUT',
      body: { broker_symbol, enabled },
    }),
  toggleStrategy: (strategyId, enabled, opts) =>
    apiRequest(`/api/v1/strategies/${strategyId}`, {
      ...opts,
      method: 'PUT',
      body: { enabled },
    }),
  setupTotp: (opts) => apiRequest('/api/v1/auth/2fa/setup', { ...opts, method: 'POST' }),
  enableTotp: (totp_code, opts) => apiRequest('/api/v1/auth/2fa/enable', { ...opts, method: 'POST', body: { totp_code } }),
  disableTotp: (password, opts) => apiRequest('/api/v1/auth/2fa/disable', { ...opts, method: 'POST', body: { password } }),
  changePassword: (current_password, new_password, opts) =>
    apiRequest('/api/v1/auth/password', { ...opts, method: 'POST', body: { current_password, new_password } }),
  listUsers: (opts) => apiRequest('/api/v1/users', opts),
  createUser: (username, password, role = 'VIEWER', enable_totp = false, opts) =>
    apiRequest('/api/v1/users', { ...opts, method: 'POST', body: { username, password, role, enable_totp } }),
  setUserActive: (userId, active, opts) =>
    apiRequest(`/api/v1/users/${userId}/active`, { ...opts, method: 'PUT', body: { active } }),
  rotateDevice: (deviceId, opts) => apiRequest(`/api/v1/ea/devices/${encodeURIComponent(deviceId)}/rotate`, { ...opts, method: 'POST' }),
  revokeDevice: (deviceId, opts) => apiRequest(`/api/v1/ea/devices/${encodeURIComponent(deviceId)}/revoke`, { ...opts, method: 'POST' }),
  metrics: (opts) => apiRequest('/api/v1/metrics', opts),
  exportTradesCsv: (opts) => apiRequest('/api/v1/export/trades.csv', opts),
  exportAuditCsv: (opts) => apiRequest('/api/v1/export/audit.csv', opts),
};

export function formatMoneyCents(cents) {
  const val = Number(cents || 0) / 100;
  return val.toLocaleString('en-US', { style: 'currency', currency: 'USD', minimumFractionDigits: 2 });
}

export function formatBps(bps) {
  return `${(Number(bps || 0) / 100).toFixed(2)}%`;
}
