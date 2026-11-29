import { expect, test } from '@playwright/test';

const P = '/api/v1/replay';
const which = (page, label) => page.getByRole('navigation', { name: 'Workspace views' }).getByRole('link', { name: label, exact: true });
const summary = page => page.getByRole('region', { name: 'Completed run summary' });
const run = page => page.getByRole('button', { name: 'Run replay', exact: true });
const save = page => page.getByRole('button', { name: 'Save run', exact: true });

async function home(page) {
  await page.goto('/');
  await expect(page.getByRole('heading', { level: 1, name: 'Offline replay' })).toBeVisible();
  await expect(summary(page)).toBeVisible();
}

async function replay(page, scenario) {
  await page.getByLabel('Scenario', { exact: true }).selectOption(scenario);
  const request = page.waitForResponse(response => new URL(response.url()).pathname === `${P}/result` && response.ok());
  await run(page).click();
  return (await request).json();
}

test('complete golden session, rerun reproducibility, and responsive chart controls', async ({ page }) => {
  const failures = [];
  const requests = [];
  page.on('pageerror', error => failures.push(error.message));
  page.on('console', entry => { if (entry.type() === 'error') failures.push(entry.text()); });
  page.on('request', req => requests.push(req.url()));
  await home(page);
  await expect(page.getByText('Synthetic data', { exact: true })).toBeVisible();
  await expect(page.getByText('MT5 not connected', { exact: true })).toBeVisible();
  await expect(summary(page).getByText('$1,116.58', { exact: true })).toBeVisible();
  await expect(summary(page).getByText('+$116.58', { exact: true })).toBeVisible();
  await expect(summary(page).getByText('5.48%', { exact: true })).toBeVisible();
  await expect(page.getByRole('table', { name: 'Simulated trades' }).locator('tbody tr')).toHaveCount(10);
  const a = await replay(page, 'baseline');
  const b = await replay(page, 'baseline');
  expect(b).toEqual(a);
  await page.getByRole('button', { name: 'Bid / Ask' }).click();
  await expect(page.getByRole('img', { name: /Synthetic bid and ask/ })).toBeVisible();
  await page.getByRole('button', { name: 'Play tape' }).click();
  await expect(page.getByRole('button', { name: 'Pause' })).toBeVisible();
  await expect.poll(async () => Number(await page.getByRole('slider').inputValue())).toBeGreaterThan(0);
  await page.getByRole('button', { name: 'Pause' }).click();
  const slider = page.getByRole('slider', { name: 'Replay second', exact: true });
  await slider.press('End');
  await expect(slider).toHaveValue('359');
  expect(failures).toEqual([]);
  expect(requests.every(url => new URL(url).origin === new URL(page.url()).origin)).toBeTruthy();
});

test('wide spread shows zero trades with individually explained rejections', async ({ page }) => {
  await home(page);
  const r = await replay(page, 'wide_spread');
  expect(r.summary.rejected_entries).toBe(32);
  await expect(summary(page).getByText('$1,000.00', { exact: true })).toBeVisible();
  await expect(page.getByText('No simulated positions closed in this run.', { exact: false })).toBeVisible();
  await page.getByRole('button', { name: 'Decisions', exact: true }).click();
  const table = page.getByRole('table', { name: 'Modeled decisions' });
  await expect(table.getByText('Spread over limit', { exact: true })).toHaveCount(32);
  await expect(table.getByText('Simulated fill', { exact: true })).toHaveCount(0);
});

test('feed-gap timeline hides missing quote values and reports bar coverage', async ({ page }) => {
  await home(page);
  await replay(page, 'feed_gap');
  await expect(page.getByText('Missing quotes', { exact: true })).toBeVisible();
  const slider = page.getByRole('slider', { name: 'Replay second' });
  await slider.fill('105');
  await expect(page.getByTestId('cursor-readout')).toHaveText('No quote or equity mark at this second.');
  await expect(slider).toHaveAttribute('aria-valuetext', '01:45 elapsed, no quote');
  await slider.fill('127');
  await expect(page.getByTestId('cursor-readout').getByText('Bid', { exact: false })).toBeVisible();
  await page.getByRole('button', { name: 'Coverage', exact: true }).click();
  await expect(page.getByText('337 observed', { exact: true })).toBeVisible();
  await expect(page.getByRole('table', { name: 'Synthetic bar coverage' }).locator('tbody tr')).toHaveCount(3);
});

test('invalid settings never overwrite the last result; minimum gold size is rejected on $10', async ({ page }) => {
  await home(page);
  await page.getByLabel('Instrument').selectOption('XAUUSD');
  await page.getByLabel('Starting equity (USD)', { exact: true }).fill('9.99');
  await expect(save(page)).toBeDisabled();
  await run(page).click();
  await expect(page.getByRole('alert')).toHaveText('Starting equity must be from $10 to $100,000.');
  await expect(summary(page).getByText('$1,116.58', { exact: true })).toBeVisible();
  await page.getByLabel('Starting equity (USD)', { exact: true }).fill('10');
  await run(page).click();
  await expect(summary(page).getByText('$10.00', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Decisions', exact: true }).click();
  await expect(page.getByRole('table', { name: 'Modeled decisions' }).getByText('Margin cap', { exact: true }).first()).toBeVisible();
});

test('save is explicit and same-origin; duplicate saves and reload keep the original result and time', async ({ page }) => {
  await home(page);
  const calls = [];
  page.on('request', req => { if (req.url().includes(P)) calls.push([req.method(), new URL(req.url()).pathname]); });
  await which(page, 'Saved runs').click();
  await expect(page.getByRole('heading', { name: 'No saved runs yet' })).toBeVisible();
  expect(calls.every(([method]) => method === 'GET')).toBeTruthy();
  await which(page, 'Replay').click();
  await replay(page, 'volatile');
  await expect(summary(page).getByText('$858.35', { exact: true })).toBeVisible();
  const response = page.waitForResponse(r => r.request().method() === 'POST' && r.status() === 201);
  await save(page).click();
  const info = (await (await response).json()).run;
  await expect(page.getByText('Run saved to SQLite on this PC.')).toBeVisible();
  await save(page).click();
  await expect(page.getByText('Already saved. The original result and save time are unchanged.')).toBeVisible();
  await which(page, 'Saved runs').click();
  await page.reload();
  const list = page.getByRole('region', { name: 'Replay archive' });
  await expect(list.getByRole('listitem')).toHaveCount(1);
  await expect(list.locator('time')).toHaveAttribute('datetime', info.saved_at_utc);
  const beforeOpen = calls.filter(([method, path]) => method === 'GET' && path === `${P}/result`).length;
  await list.getByRole('button', { name: 'Open run' }).click();
  await expect(page.getByText('Opened the saved result without running the engine again.')).toBeVisible();
  await expect(page.locator('.save-time time')).toHaveAttribute('datetime', info.saved_at_utc);
  await expect(page.locator('.fictional-time time')).not.toHaveAttribute('datetime', info.saved_at_utc);
  await expect(summary(page).getByText('$858.35', { exact: true })).toBeVisible();
  expect(calls.filter(([method]) => method === 'POST')).toEqual([['POST', `${P}/runs`], ['POST', `${P}/runs`]]);
  expect(calls.filter(([method, path]) => method === 'GET' && path === `${P}/result`).length).toBe(beforeOpen);
});

test('API failure and invalid result recover without rendering unverified amounts', async ({ page }) => {
  const cfg = `**${P}/config`;
  await page.route(cfg, route => route.abort());
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Replay unavailable' })).toBeVisible();
  await expect(summary(page)).toHaveCount(0);
  await page.unroute(cfg);
  await page.getByRole('button', { name: 'Retry connection' }).click();
  await expect(summary(page).getByText('$1,116.58', { exact: true })).toBeVisible();
  const r = `**${P}/result?*`;
  await page.route(r, route => route.fulfill({ json: { schema_version: 1, data_source: 'real', summary: { ending_equity_cents: 99999999 } } }));
  await page.getByLabel('Scenario', { exact: true }).selectOption('volatile');
  await run(page).click();
  await expect(page.getByRole('alert')).toContainText('The last valid result is still shown');
  await expect(summary(page).getByText('$1,116.58', { exact: true })).toBeVisible();
  await page.unroute(r);
  await run(page).click();
  await expect(summary(page).getByText('$858.35', { exact: true })).toBeVisible();
});

test('unavailable archive remains distinct from empty and does not stop new replay results', async ({ page }) => {
  await page.route(`**${P}/runs`, route => route.fulfill({ status: 503, json: { error: 'archive_unavailable' } }));
  await page.goto('/#saved-runs');
  await expect(page.getByRole('heading', { name: 'Archive unavailable' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'No saved runs yet' })).toHaveCount(0);
  await which(page, 'Replay').click();
  await expect(summary(page)).toBeVisible();
  await replay(page, 'wide_spread');
  await expect(page.getByText('No simulated positions closed in this run.', { exact: false })).toBeVisible();
});

test('mobile and mid-width views fit the viewport; logs scroll separately', async ({ page }) => {
  await home(page);
  for (const width of [320, 390, 620, 768, 1024, 1280, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await expect.poll(async () => page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
  }
  await page.setViewportSize({ width: 320, height: 820 });
  const scroll = page.getByRole('region', { name: /Simulated trades table/ });
  expect(await scroll.evaluate(el => el.scrollWidth > el.clientWidth)).toBeTruthy();
  await which(page, 'Model rules').click();
  await expect(page.getByRole('heading', { level: 1, name: 'Model rules' })).toBeVisible();
  await expect(page.getByText('16×', { exact: true })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
});

test('Arena mode supports results but has no save or listing capability', async ({ page, request }) => {
  const url = 'http://127.0.0.1:5191';
  const api = [];
  page.on('request', req => { if (req.url().includes(P)) api.push([req.method(), new URL(req.url()).pathname]); });
  await page.goto(url);
  await expect(page.getByText('Arena preview', { exact: true })).toBeVisible();
  await expect(summary(page)).toBeVisible();
  await expect(save(page)).toBeDisabled();
  await replay(page, 'volatile');
  await expect(summary(page).getByText('$858.35', { exact: true })).toBeVisible();
  await which(page, 'Saved runs').click();
  await expect(page.getByRole('heading', { name: 'Saving is local only' })).toBeVisible();
  for (const method of ['GET', 'POST']) expect((await request.fetch(url + P + '/runs', { method })).status()).toBe(404);
  expect(api.every(([method, path]) => method === 'GET' && path !== `${P}/runs`)).toBeTruthy();
});
