import assert from 'node:assert/strict';
import test from 'node:test';
import { formatBps, formatMoneyCents, platformApi } from '../src/services/platform-api.js';

test('platformApi attaches bearer token, uses no-store, and surfaces backend error codes', async () => {
  const seen = [];
  const fakeFetch = async (url, init) => {
    seen.push({ url, init });
    if (url === '/api/v1/commands') {
      return {
        ok: false,
        status: 403,
        json: async () => ({ error: 'LIVE_TRADING_LOCKED', message: 'Live trading locked.' }),
      };
    }
    return {
      ok: true,
      status: 200,
      json: async () => ({ environment: 'DEMO_ONLY', live_trading_locked: true }),
    };
  };

  const ov = await platformApi.overview({ token: 'tok-abc', fetchImpl: fakeFetch });
  assert.equal(ov.live_trading_locked, true);
  assert.equal(seen[0].url, '/api/v1/overview');
  assert.equal(seen[0].init.headers.Authorization, 'Bearer tok-abc');
  assert.equal(seen[0].init.cache, 'no-store');

  await assert.rejects(
    () => platformApi.queueCommand({ device_id: 'ea-1', kind: 'SET_LIVE_AUTO' }, { token: 'tok-abc', fetchImpl: fakeFetch }),
    (err) => err.status === 403 && err.code === 'LIVE_TRADING_LOCKED',
  );
});

test('currency and basis-point formatters match financial display rules', () => {
  assert.equal(formatMoneyCents(1012500), '$10,125.00');
  assert.equal(formatMoneyCents(-5050), '-$50.50');
  assert.equal(formatBps(4000), '40.00%');
  assert.equal(formatBps(73), '0.73%');
});
