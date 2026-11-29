import { test } from 'node:test';
import assert from 'node:assert/strict';
import { cash, clock, parseForm, sameInput, segmentsOf, toForm } from '../src/model.js';
import { validConfig, validResult, validRun } from '../src/api.js';

const base = { instrument: 'EURUSD', scenario: 'baseline', seed: '42', equity: '1000' };

test('form uses exact minor units and supports the USD bounds', () => {
  for (const [input, cents] of [['10', 1_000], ['10.01', 1_001], ['100.1', 10_010], ['100000.00', 10_000_000]]) {
    const parsed = parseForm({ ...base, equity: input }).input;
    assert.equal(parsed.starting_equity_cents, cents);
    assert.ok(sameInput(parsed, parseForm(toForm(parsed)).input));
  }
  assert.equal(cash(1_001), '$10.01');
});

test('invalid decimal, non-canonical symbol or seed does not become a valid request', () => {
  for (const equity of ['9.99', '100000.01', '', '1E3', '1,000', '11.111']) {
    assert.ok(parseForm({ ...base, equity }).error);
  }
  for (const seed of ['-1', '2147483648', '1.2', '2e1', 'five']) assert.ok(parseForm({ ...base, seed }).error);
  assert.ok(parseForm({ ...base, instrument: 'EURUSDm' }).error);
  assert.ok(parseForm({ ...base, scenario: 'live' }).error);
});

test('segments and time labels preserve the gap rather than synthesizing quotes', () => {
  const points = [0, 1, 2, 5, 7, 8].map(second => ({ second }));
  assert.deepEqual(segmentsOf(points).map(seg => seg.map(p => p.second)), [[0, 1, 2], [5], [7, 8]]);
  assert.deepEqual(segmentsOf([]), []);
  assert.equal(clock(104), '01:44');
});

test('rejects incorrect provenance and malformed or missing envelopes', () => {
  for (const value of [null, undefined, false, 'synthetic_replay', {}, { data_source: 'real', schema_version: 1 },
    { data_source: 'synthetic_replay', schema_version: 1 }]) {
    assert.equal(validConfig(value), false);
    assert.equal(validResult(value), false);
    assert.equal(validRun(value), false);
  }
});
