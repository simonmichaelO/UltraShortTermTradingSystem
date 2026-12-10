// Exercise the exact offline file, including a restricted viewer iframe and no server.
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
    ctx.on('request', r => requests.push(r.url()));
    const watch = p => {
      p.on('pageerror', e => errors.push(e.message));
      p.on('console', e => { if (e.type() === 'error') errors.push(e.text()); });
    };
    const page = await ctx.newPage();
    watch(page);
    await page.goto(url);
    await page.evaluate(() => document.fonts.ready);
    const get = id => page.locator(`#${id}`);
    const has = async (id, re) => assert.match(await get(id).innerText(), re, id);
    const choose = name => get('cases').getByRole('button', {name}).click();
    const step = n => get('steps').getByRole('button').nth(n).click();
    const capture = async name => { if (captures) await page.screenshot({path:path.join(captures, `${name}.png`), fullPage:true}); };

    await has('title', /^Position continuity$/);
    await has('case-count', /3 cases · 18 snapshots/);
    await has('metric-loss', /\$42\.84\s*\/ \$42\.00/);
    assert(await get('previous').isDisabled());
    await get('see-restart').focus();
    await page.keyboard.press('Enter');
    assert.equal(await page.evaluate(() => document.activeElement.id), 'event-title');
    await has('event-title', /Restart keeps the close and the buy reserve/);
    await has('ticket-1', /0\.03 lots open[\s\S]*Closed\s+0\.01 lots/);
    await has('ticket-2', /Entry still reserved\s+0\.04 lots/);
    await has('close-deals', /Deal #961.*\s+\+\$0\.11/);
    await has('close-amounts', /Current close proof needed/);
    await capture('restart');
    await get('next').focus();
    await page.keyboard.press('Enter');
    await has('event-code', /^close_proof_not_current$/);
    await get('next').click();
    await has('ticket-1', /0\.02 lots open/);
    await has('metric-margin', /\$72\.76\s*\/ \$73\.50/);
    await has('status', /Candidate blocked/);
    await has('gates', /Entry reserves remain/);
    await step(10);
    await has('status', /Fits · offline review/);
    await has('cash-amounts', /\$79\.80[\s\S]*−\$0\.08[\s\S]*\$105\.00 · current/);
    assert(await get('next').isDisabled());

    await choose(/Missing stop proof/);
    await step(2);
    await has('ticket-1', /0\.02 lots open[\s\S]*Residual stop unconfirmed/);
    await has('gates', /Residual stop unconfirmed/);
    await step(3);
    await has('status', /Fits · offline review/);
    await choose(/Late entry conflict/);
    await step(2);
    await has('ticket-1', /Entry disputed[\s\S]*0\.02 lots open[\s\S]*Entry still reserved\s+0\.01 lots/);
    await has('ticket-2', /Entry still reserved\s+0\.04 lots/);
    for (const width of [320, 390, 525, 690, 820, 1024, 1440]) {
      await page.setViewportSize({width, height:900});
      for (const name of [/Close across restart/, /Missing stop proof/, /Late entry conflict/]) {
        await choose(name);
        if (width <= 690) await get('jump').selectOption('2');
        else await step(2);
        assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), `${name} overflows at ${width}`);
      }
    }
    await page.setViewportSize({width:390, height:844});
    await choose(/Missing stop proof/);
    await get('jump').selectOption('2');
    await capture('mobile-missing-stop');
    await page.reload();
    await has('event-title', /^Both entry reservations count$/);

    const host = await ctx.newPage();
    watch(host);
    await host.setContent('<iframe sandbox="allow-scripts" style="width:100%;height:800px" title="HTML preview"></iframe>');
    await host.locator('iframe').evaluate((frame, html) => { frame.srcdoc = html; }, fs.readFileSync(file, 'utf8'));
    const preview = host.frameLocator('iframe');
    await preview.getByRole('button', {name:'See the restart'}).click();
    assert.match(await preview.locator('#ticket-2').innerText(), /Entry still reserved\s+0\.04 lots/);
    assert.deepEqual(errors, []);
    assert(requests.length && requests.every(r => r === url), `External requests: ${requests.join(', ')}`);
    console.log('Chromium: all 3 scenarios, conserved position/fees, guarded projection, keyboard, reload, 320–1440 px, script-only iframe and zero network requests.');
  } finally {
    await browser.close();
  }
}
check().catch(e => { console.error(e); process.exitCode = 1; });
