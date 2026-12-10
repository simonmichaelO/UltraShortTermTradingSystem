// Exercise the extended standalone file in headless Chromium with all network access cut.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright-core');

async function run() {
  const [file, executablePath, captureDir] = process.argv.slice(2);
  if (!file || !executablePath) throw new Error('Usage: node check_browser.cjs <HTML> <Chromium> [capture-dir]');
  const location = pathToFileURL(fs.realpathSync(file)).href;
  const browser = await chromium.launch({executablePath, headless: true});
  try {
    const context = await browser.newContext({offline: true, viewport: {width: 1440, height: 950}});
    const errors = [], requests = [];
    context.on('request', request => requests.push(request.url()));
    const watch = page => {
      page.on('pageerror', error => errors.push(error.message));
      page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
    };
    const page = await context.newPage();
    watch(page);
    await page.goto(location);
    await page.evaluate(() => document.fonts.ready);
    const nav = name => page.locator(`[data-nav="${name}"]`).click();
    const choose = key => page.selectOption('#exec-case', key);
    const step = index => page.locator('#exec-steps button').nth(index).click();
    const text = id => page.locator(`#${id}`).innerText();
    const has = async (id, pattern) => assert.match(await text(id), pattern, id);
    const screenshot = async name => {
      if (captureDir) await page.screenshot({path: path.join(captureDir, `${name}.png`), fullPage: true});
    };
    await has('home-stats', /\$1,116\.58/);
    await page.getByRole('button', {name:'Inspect mock execution'}).click();
    await has('crumb-current', /^Execution$/);
    await nav('replay');
    await page.selectOption('#scenario', 'feed_gap');
    await has('replay-stats', /337 \/ 360/);
    await nav('risk');
    await page.locator('#steps button').nth(3).click();
    await has('event-title', /Restart retains the book/);
    await page.locator('[data-nav="execution"]').focus();
    await page.keyboard.press('Enter');
    assert.equal(await page.evaluate(() => document.activeElement.id), 'execution-title');
    assert.equal(await page.locator('#exec-case option').count(), 6);
    assert(await page.locator('#exec-prev').isDisabled());
    await step(1);
    await has('exec-code', /entry_receipt_only/);
    await has('exec-stats', /Confirmed filled\s+0\.00 lots[\s\S]*Still reserved\s+0\.04 lots/);
    await step(3);
    await has('exec-pricing', /Current offer\s+108070 for 0\.04 lots/);
    await has('exec-deals', /No confirmed deal/);
    await page.locator('#exec-next').focus();
    await page.keyboard.press('Enter');
    await has('exec-stats', /Confirmed filled\s+0\.04 lots/);
    await has('exec-risk', /Entry fees paid\s+\$0\.12/);
    assert(await page.locator('#exec-next').isDisabled());

    await choose('gap');
    await step(2);
    await has('exec-pricing', /Bid \/ ask\s+No quote/);
    await step(3);
    await has('exec-status', /Expired · still reserved/);
    await has('exec-stats', /Still reserved\s+0\.04 lots/);
    await step(4);
    await has('exec-stats', /Verified withdrawn\s+0\.04 lots/);
    await choose('limit');
    await step(1);
    await has('exec-code', /outside_price_bound/);
    await step(3);
    await has('exec-code', /deal_does_not_join_quote_or_fee/);
    await choose('stop');
    await step(2);
    await has('exec-pricing', /108045 · seen t=2s/);
    await has('exec-pricing', /Current offer\s+None/);
    await step(4);
    await has('exec-pricing', /108045 · seen t=2s/);
    await has('exec-pricing', /Current offer\s+108048/);

    await choose('cancel');
    await step(2);
    await has('exec-status', /Cancel unconfirmed/);
    await has('exec-stats', /Still reserved\s+0\.04 lots/);
    await step(4);
    await has('exec-stats', /Confirmed filled\s+0\.01 lots[\s\S]*Still reserved\s+0\.03 lots/);
    await has('exec-risk', /Entry fees paid\s+\$0\.03/);
    await screenshot('partial-cancel-race');
    await step(5);
    await has('exec-code', /deal_already_booked/);
    await step(6);
    await has('exec-code', /terminal_does_not_join_book/);
    await step(7);
    await has('exec-stats', /Confirmed filled\s+0\.01 lots[\s\S]*Verified withdrawn\s+0\.03 lots/);
    await has('exec-risk', /Held loss estimate\s+\$0\.46[\s\S]*Total modeled margin\s+\$0\.92/);

    await choose('protection');
    await step(4);
    await has('exec-status', /Protection proof needed/);
    await has('exec-stats', /Still reserved\s+0\.04 lots/);
    await has('exec-risk-note', /does not establish a flat position/);
    await nav('readiness');
    assert(await page.getByRole('heading', {name:'Private source backup is on hold.'}).isVisible());
    assert.equal(await page.getByRole('button', {name:/send order|enable auto|connect to broker|push to GitHub/i}).count(), 0);
    for (const width of [320, 390, 768, 1024]) {
      await page.setViewportSize({width, height: 850});
      for (const view of ['home', 'replay', 'risk', 'execution', 'readiness']) {
        await nav(view);
        assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), `viewport overflow: ${view} @ ${width}`);
      }
    }
    await page.setViewportSize({width: 390, height: 844});
    await nav('execution');
    await screenshot('mobile-protection-hold');
    await page.reload();
    await has('crumb-current', /Overview/);

    const host = await context.newPage();
    watch(host);
    await host.setContent('<iframe style="width:100%;height:800px" sandbox="allow-scripts" title="Workbench preview"></iframe>');
    await host.locator('iframe').evaluate((node, html) => { node.srcdoc = html; }, fs.readFileSync(file, 'utf8'));
    const frame = host.frameLocator('iframe');
    await frame.getByRole('button', {name:'Execution', exact:true}).click();
    await frame.locator('#exec-case').selectOption('cancel');
    await frame.locator('#exec-steps button').last().click();
    assert.match(await frame.locator('#exec-status').innerText(), /Resolved · position held/);
    assert.deepEqual(errors, []);
    assert(requests.length >= 1 && requests.every(url => url === location), `unexpected requests: ${requests.join(', ')}`);
    console.log('Chromium: five views, all six mock order scenarios, keyboard, reload, 320–1440px, sandboxed iframe, zero network requests.');
  } finally {
    await browser.close();
  }
}
run().catch(error => { console.error(error); process.exitCode = 1; });
