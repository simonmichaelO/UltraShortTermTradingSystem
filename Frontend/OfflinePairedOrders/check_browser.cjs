// Verify the local review with no network, including the viewer's restricted iframe shape.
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
    const context = await browser.newContext({offline:true, viewport:{width:1440, height:950}});
    const errors = [], requests = [];
    context.on('request', r => requests.push(r.url()));
    const watch = page => {
      page.on('pageerror', e => errors.push(e.message));
      page.on('console', msg => { if (msg.type() === 'error') errors.push(msg.text()); });
    };
    const page = await context.newPage();
    watch(page);
    await page.goto(url);
    await page.evaluate(() => document.fonts.ready);
    const get = id => page.locator(`#${id}`);
    const has = async (id, regex) => assert.match(await get(id).innerText(), regex, id);
    const step = i => get('steps').getByRole('button').nth(i).click();
    const selectCase = name => get('cases').getByRole('button', {name}).click();
    const capture = async name => { if (captures) await page.screenshot({path:path.join(captures, `${name}.png`), fullPage:true}); };
    await has('review-title', /^Paired-order review$/);
    await has('case-count', /3 cases · 21 snapshots/);
    await has('budget-loss', /\$42\.34\s*\/ \$40\.00/);
    await has('budget-margin', /\$74\.60\s*\/ \$70\.00/);
    assert(await get('previous').isDisabled());
    await get('see-split').focus();
    await page.keyboard.press('Enter');
    assert.equal(await page.evaluate(() => document.activeElement.id), 'event-title');
    await has('event-title', /Sell remainder released; buy reserve untouched/);
    await has('order-1', /Confirmed\s+0\.01 lots[\s\S]*Withdrawn\s+0\.03 lots/);
    await has('order-2', /Still reserved\s+0\.04 lots[\s\S]*Withdrawn\s+0\.00 lots/);
    await has('budget-loss', /\$40\.80\s*\/ \$40\.00/);
    await capture('sell-resolved-buy-held');
    await step(6);
    await has('event-code', /pair_reopened_without_fresh_proof/);
    await has('order-1', /Prior accounting · history not current/);
    await has('order-2', /Still reserved\s+0\.04 lots/);
    await step(8);
    await has('order-2', /Stop proof needed[\s\S]*Still reserved\s+0\.04 lots/);
    await step(12);
    await has('budget-margin', /\$70\.00\s*\/ \$70\.00/);
    await has('status', /Candidate blocked/);
    await get('next').focus();
    await page.keyboard.press('Enter');
    await has('status', /Fits · offline review/);
    await has('mark-list', /Cash after entry fees\s+\$79\.91[\s\S]*Entry fees counted\s+\$0\.09/);
    await has('order-2', /Confirmed\s+0\.02 lots[\s\S]*Withdrawn\s+0\.02 lots/);
    assert(await get('next').isDisabled());

    await selectCase(/Late conflict/);
    await step(2);
    await has('order-1', /Disputed · reserve held[\s\S]*Still reserved\s+0\.03 lots/);
    await has('order-2', /Still reserved\s+0\.00 lots[\s\S]*Withdrawn\s+0\.02 lots/);
    await has('budget-loss', /\$41\.50\s*\/ \$40\.00/);
    await selectCase(/Same-day drawdown/);
    await step(3);
    await has('budget-margin', /\$70\.00\s*\/ \$70\.00/);
    await has('gates', /^Daily drawdown lock$/);
    await has('status', /Candidate blocked/);
    for (const width of [320, 390, 690, 820, 1024, 1440]) {
      await page.setViewportSize({width, height:900});
      for (const name of [/Two orders across restart/, /Late conflict/, /Same-day drawdown/]) {
        await selectCase(name);
        if (width <= 690) await get('jump').selectOption('1');
        else await step(1);
        assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), `${name} overflows at ${width}`);
      }
    }
    await page.setViewportSize({width:390, height:844});
    await selectCase(/Late conflict/);
    await get('jump').selectOption('2');
    await capture('mobile-conflict');
    await page.reload();
    await has('event-title', /^Two reservations, no netting$/);
    assert.equal(await get('cases').locator('[aria-pressed="true"]').count(), 1);

    const host = await context.newPage();
    watch(host);
    await host.setContent('<iframe style="width:100%;height:800px" sandbox="allow-scripts" title="Review preview"></iframe>');
    await host.locator('iframe').evaluate((node, html) => { node.srcdoc = html; }, fs.readFileSync(file, 'utf8'));
    const frame = host.frameLocator('iframe');
    await frame.getByRole('button', {name:'See the split'}).click();
    assert.match(await frame.locator('#order-2').innerText(), /Still reserved\s+0\.04 lots/);
    assert.deepEqual(errors, []);
    assert(requests.length > 0 && requests.every(r => r === url), `unexpected network: ${requests.join(', ')}`);
    console.log('Chromium: 3 cases, exact caps, paired quantities, keyboard, reload, 320–1440px, sandboxed iframe, zero network requests.');
  } finally {
    await browser.close();
  }
}
check().catch(e => { console.error(e); process.exitCode = 1; });
