// Test the delivered, standalone file in Chromium with no network or server.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright-core');

async function check() {
  const [file, executablePath, captures] = process.argv.slice(2);
  if (!file || !executablePath) throw Error('Usage: check_browser.cjs <HTML> <Chromium> [capture-dir]');
  const url = pathToFileURL(fs.realpathSync(file)).href;
  const browser = await chromium.launch({executablePath, headless:true});
  try {
    const ctx = await browser.newContext({offline:true, viewport:{width:1440, height:1000}});
    const errors = [], requests = [];
    ctx.on('request', req => requests.push(req.url()));
    const watch = page => {
      page.on('pageerror', e => errors.push(e.message));
      page.on('console', e => { if (e.type() === 'error') errors.push(e.text()); });
    };
    const page = await ctx.newPage();
    watch(page);
    await page.goto(url);
    await page.evaluate(() => document.fonts.ready);
    const get = id => page.locator(`#${id}`);
    const has = async (id, re) => assert.match(await get(id).innerText(), re, id);
    const choose = (name) => get('cases').getByRole('button', {name}).click();
    const step = i => get('steps').getByRole('button').nth(i).click();
    const capture = async name => { if (captures) await page.screenshot({path:path.join(captures, `${name}.png`), fullPage:true}); };
    await has('title', /^Stop recovery$/);
    await has('case-count', /3 cases · 18 snapshots/);
    await step(3);
    await has('last-stop', /108110/);
    await has('pending-stop', /108074\s+Receipt · not applied/);
    await has('meter-loss', /\$40\.46\s*\/ \$40\.00/);
    await step(4);
    await has('stop-status', /^Current proof$/);
    await has('cost-list', /Modeled net at entry price\s+−\$0\.20/);
    await has('meter-loss', /\$39\.74\s*\/ \$40\.00/);
    await get('see-restart').focus();
    await page.keyboard.press('Enter');
    assert.equal(await page.evaluate(() => document.activeElement.id), 'event-title');
    await has('event-title', /Restart restores the record, not proof/);
    await has('last-stop', /108074\s+Historical only/);
    await has('pending-stop', /108064\s+Receipt · not applied/);
    await has('stop-status', /^Protection not verified$/);
    await capture('restart-keep-proof-separate');
    await get('next').focus();
    await page.keyboard.press('Enter');
    await has('event-code', /^stop_read_not_current_complete$/);
    await step(9);
    await has('last-stop', /108064\s+Matches current proof/);
    await has('account-list', /\$79\.80[\s\S]*−\$0\.08[\s\S]*stop 108030/);
    await has('meter-margin', /\$69\.92\s*\/ \$70\.00/);
    await has('status', /^Fits · offline review$/);
    assert(await get('next').isDisabled());
    await choose(/Wider stop reported/);
    await step(2);
    await has('last-stop', /108064\s+Historical only/);
    await has('reported-stop', /108124/);
    await has('risk-note', /Fallback estimate only: \$1\.20 sell loss/);
    await choose(/Quote gap and missing stop/);
    await step(3);
    await has('gates', /Residual stop unconfirmed/);
    for (const width of [320, 390, 560, 690, 820, 1024, 1440]) {
      await page.setViewportSize({width, height:900});
      for (const [name, last] of [[/Tighten across restart/, 9], [/Wider stop reported/, 3], [/Quote gap and missing stop/, 3]]) {
        await choose(name);
        for (const n of [1, last]) {
          if (width <= 690) await get('jump').selectOption(String(n));
          else await step(n);
          assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), `${name} overflows at ${width}`);
        }
      }
    }
    await page.setViewportSize({width:390, height:844});
    await choose(/Wider stop reported/);
    await get('jump').selectOption('2');
    await capture('mobile-wider-stop');
    await page.reload();
    await has('event-title', /^Two residual tickets, one stop under review$/);

    const host = await ctx.newPage();
    watch(host);
    await host.setContent('<iframe sandbox="allow-scripts" style="width:100%;height:800px" title="Stop preview"></iframe>');
    await host.locator('iframe').evaluate((frame, html) => { frame.srcdoc = html; }, fs.readFileSync(file, 'utf8'));
    const preview = host.frameLocator('iframe');
    await preview.getByRole('button', {name:'See the restart'}).click();
    assert.match(await preview.locator('#pending-stop').innerText(), /108064/);
    assert.deepEqual(errors, []);
    assert(requests.length > 0 && requests.every(r => r === url), `Unexpected external requests: ${requests.join(', ')}`);
    console.log('Chromium: all 3 cases, separate stop states, cost and cap results, keyboard, reload, 320–1440px, sandboxed iframe, zero network requests.');
  } finally {
    await browser.close();
  }
}
check().catch(e => { console.error(e); process.exitCode = 1; });
