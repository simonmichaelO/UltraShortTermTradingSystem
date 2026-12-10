// Open the standalone notebook with network disabled, including in the viewer-like sandbox.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright-core');

async function check() {
  const [file, executablePath, capture] = process.argv.slice(2);
  if (!file || !executablePath) throw Error('Usage: check_browser.cjs <HTML> <Chromium> [capture-dir]');
  const url = pathToFileURL(fs.realpathSync(file)).href;
  const browser = await chromium.launch({executablePath, headless: true});
  try {
    const context = await browser.newContext({offline:true, viewport:{width:1440, height:950}});
    const errors = [], requests = [];
    context.on('request', request => requests.push(request.url()));
    const watch = page => {
      page.on('pageerror', e => errors.push(e.message));
      page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
    };
    const page = await context.newPage();
    watch(page);
    const get = id => page.locator(`#${id}`);
    const has = async (id, regex) => assert.match(await get(id).innerText(), regex, id);
    const pick = name => get('cases').getByRole('button', {name}).click();
    const step = i => get('steps').getByRole('button').nth(i).click();
    const screenshot = async name => { if (capture) await page.screenshot({path:path.join(capture, `${name}.png`), fullPage:true}); };
    await page.goto(url);
    await page.evaluate(() => document.fonts.ready);
    await has('notebook-title', /^Late-fill recovery$/);
    assert(await get('previous').isDisabled());
    assert.equal(await get('cases').getByRole('button').count(), 3);
    await get('next').focus();
    await page.keyboard.press('Enter');
    await has('event-code', /pricing_evidence_saved_only/);
    await step(3);
    await has('amounts', /Still reserved\s+0\.04 lots/);
    await step(6);
    await has('arrival', /OBSERVED t=6s/i);
    await has('source-time', /History captured t=5s/);
    await has('event-code', /history_not_current_after_open/);
    await step(7);
    await has('source-time', /Execution t=2s/);
    await has('deal-rows', /#901\s+t=2s\s+t=7s\s+Stop proof needed/);
    await has('risk-list', /Entry fees booked\s+\$0\.00/);
    await step(8);
    await has('deal-rows', /#901\s+t=2s\s+t=7s\s+t=8s\s+0\.01\s+\$0\.03/);
    await step(9);
    await has('event-code', /history_does_not_join_book/);
    await has('amounts', /Still reserved\s+0\.03 lots/);
    await step(11);
    await has('amounts', /Confirmed filled\s+0\.01 lots[\s\S]*Still reserved\s+0\.00 lots[\s\S]*Verified withdrawn\s+0\.03 lots/);
    await has('risk-list', /Confirmed position loss\s+\$0\.46[\s\S]*Total modeled margin\s+\$0\.92/);
    await has('clock-list', /History evidence\s+Fresh match/);
    assert.equal(await get('split').locator('[data-fill="withdrawn"]').count(), 3);
    await screenshot('verified-remainder');
    await step(13);
    assert(await get('next').isDisabled());
    await has('clock-list', /History evidence\s+Historical only/);
    await has('amounts', /Confirmed filled\s+0\.01 lots/);

    await pick(/Missing execution quote/);
    await step(5);
    await has('phase', /Review hold/);
    await has('amounts', /Still reserved\s+0\.04 lots/);
    await has('clock-list', /Last saved execution price\s+None/);
    assert(await get('deal-table').isHidden());
    await has('empty-deals', /That alone does not confirm zero fills/);
    await pick(/Late conflict after release/);
    await step(3);
    await has('amounts', /Verified withdrawn\s+0\.04 lots/);
    await step(5);
    await has('phase', /Review hold/);
    await has('amounts', /Still reserved\s+0\.04 lots[\s\S]*Verified withdrawn\s+0\.00 lots/);

    for (const width of [320, 390, 690, 820, 1024, 1440]) {
      await page.setViewportSize({width, height:900});
      for (const name of [/Fill reports after restart/, /Missing execution quote/, /Late conflict after release/]) {
        await pick(name);
        if (width <= 690) await get('jump').selectOption({index:1});
        else await step(1);
        assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), `overflow ${name} at ${width}`);
      }
    }
    await page.setViewportSize({width:390, height:844});
    await pick(/Missing execution quote/);
    await get('jump').selectOption('5');
    await has('phase', /Review hold/);
    await screenshot('mobile-gap-hold');
    await page.reload();
    await has('event-title', /^Request reserved$/);
    assert.equal(await get('cases').locator('[aria-pressed="true"]').count(), 1);

    const host = await context.newPage();
    watch(host);
    await host.setContent('<iframe style="width:100%;height:800px" sandbox="allow-scripts" title="Notebook preview"></iframe>');
    await host.locator('iframe').evaluate((node, html) => { node.srcdoc = html; }, fs.readFileSync(file, 'utf8'));
    const frame = host.frameLocator('iframe');
    await frame.getByRole('button', {name:/Late conflict after release/}).click();
    await frame.getByRole('button', {name:/Event 6: Review hold/}).click();
    assert.match(await frame.locator('#phase').innerText(), /Review hold/);
    assert.deepEqual(errors, []);
    assert(requests.length > 0 && requests.every(request => request === url), `unexpected network requests: ${requests.join(', ')}`);
    console.log('Chromium: three scenarios, split clocks, reconciliation and recalled release, keyboard, reload, 320–1440px, sandboxed iframe, zero network requests.');
  } finally {
    await browser.close();
  }
}
check().catch(error => { console.error(error); process.exitCode = 1; });
