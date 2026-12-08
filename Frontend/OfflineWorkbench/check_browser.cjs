// One-shot QA for the standalone workbench. Requires playwright-core and local Chromium.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright-core');

async function run() {
  const [file, executablePath, captureDir] = process.argv.slice(2);
  if (!file || !executablePath) throw new Error('Usage: node check_browser.cjs <workbench.html> <chromium> [capture-dir]');
  const location = pathToFileURL(fs.realpathSync(file)).href;
  const browser = await chromium.launch({executablePath, headless: true});
  try {
    const context = await browser.newContext({offline: true, viewport: {width: 1440, height: 980}});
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
    const nav = view => page.locator(`[data-nav="${view}"]`).click();
    const text = id => page.locator(`#${id}`).innerText();
    const expectText = async (id, regex) => assert.match(await text(id), regex, id);
    const overflow = async () => assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), 'unexpected horizontal viewport overflow');
    const snapshot = async name => {
      if (captureDir) await page.screenshot({path: path.join(captureDir, `${name}.png`), fullPage: true});
    };
    assert.equal(await text('home-title'), 'Offline Workbench');
    await expectText('home-stats', /\$1,116\.58/);
    await expectText('home-stats', /\+\$116\.58/);
    assert(await page.evaluate(() => document.fonts.check('700 16px Space')));
    await snapshot('overview');

    await page.getByRole('button', {name: 'Explore market replay'}).focus();
    await page.keyboard.press('Enter');
    assert.equal(await text('crumb-current'), 'Market replay');
    assert.equal(await page.evaluate(() => document.activeElement.id), 'replay-title');
    assert.equal(await page.locator('#symbol option').count(), 8);
    await page.selectOption('#entry-delay', '2');
    await expectText('replay-stats', /\+\$44\.64/);
    await expectText('replay-details', /−\$71\.94/);
    await page.selectOption('#scenario', 'feed_gap');
    await page.selectOption('#exit-delay', '2');
    await expectText('replay-stats', /337 \/ 360/);
    assert.equal(await page.locator('#replay-chart .chart-curve').count(), 2);
    assert(await page.locator('#open-note').isVisible());
    await page.locator('#second').evaluate(node => { node.value = 112; node.dispatchEvent(new Event('input', {bubbles: true})); });
    await expectText('point-readout', /01:52 · No quote; no equity mark/);
    assert.equal(await page.locator('#replay-chart .chart-point').getAttribute('visibility'), 'hidden');
    await page.locator('#second').focus();
    await page.keyboard.press('Home');
    await expectText('point-readout', /00:00 · Paper marked equity \$1,000\.00/);
    await snapshot('replay');
    await page.selectOption('#scenario', 'wide_spread');
    await expectText('trades', /No closed trades/);
    await expectText('replay-details', /Wide spread/);
    await page.selectOption('#symbol', 'XAUUSD');
    await page.selectOption('#scenario', 'volatile');
    await expectText('replay-chart-title', /XAUUSD/);
    await expectText('replay-stats', /−\$117\.40/);
    await page.getByText('Exit stress checks', {exact:false}).click();
    await expectText('exit-cases', /No eligible quote returns\s+16s → 18s → No price\s+9\s+Open/);

    await nav('risk');
    assert(await page.locator('#prev-step').isDisabled());
    await expectText('budgets', /\$43\.00 \/ \$40\.00/);
    await page.locator('#steps button').nth(2).click();
    await expectText('event-title', /First close leg is booked/);
    await expectText('budgets', /\$70\.00 \/ \$70\.00/);
    await expectText('risk-stats', /\+\$0\.32/);
    await expectText('event-badge', /Candidate blocked/);
    await page.locator('#next-step').focus();
    await page.keyboard.press('Enter');
    await expectText('event-title', /Restart retains the book/);
    await expectText('risk-stats', /0\.04 lots/);
    await expectText('exposures', /BTCUSD/);
    await snapshot('risk');
    await page.locator('#steps button').nth(7).click();
    await expectText('event-badge', /Fits fixture only/);
    await expectText('gates', /live actions remain disabled/);
    await page.locator('#steps button').last().click();
    assert(await page.locator('#next-step').isDisabled());
    await expectText('gates', /Daily drawdown latch/);
    await expectText('risk-stats', /−\$1\.78/);
    await nav('readiness');
    assert(await page.getByRole('heading', {name: 'Verify your GitHub repository is Private.'}).isVisible());
    assert.equal(await page.getByRole('button', {name: /send order|enable auto|connect to broker/i}).count(), 0);

    for (const width of [320, 390, 768, 1024]) {
      await page.setViewportSize({width, height: 850});
      for (const view of ['home', 'replay', 'risk', 'readiness']) {
        await nav(view);
        await overflow();
      }
    }
    await page.setViewportSize({width: 390, height: 844});
    await nav('home');
    await snapshot('mobile');
    await page.reload();
    assert.equal(await text('crumb-current'), 'Overview');

    const sandbox = await context.newPage();
    watch(sandbox);
    await sandbox.setContent('<iframe style="width:100%;height:800px" sandbox="allow-scripts" title="Workspace preview"></iframe>');
    await sandbox.locator('iframe').evaluate((node, html) => { node.srcdoc = html; }, fs.readFileSync(file, 'utf8'));
    const frame = sandbox.frameLocator('iframe');
    await frame.getByRole('button', {name:'Explore market replay'}).click();
    await frame.locator('#scenario').selectOption('feed_gap');
    assert.match(await frame.locator('#replay-stats').innerText(), /337 \/ 360/);
    assert.deepEqual(errors, []);
    assert(requests.length >= 1 && requests.every(url => url === location), `unexpected requests: ${requests.join(', ')}`);
    console.log('Chromium: 4 screens; scenario, delay and gap inspection; portfolio timeline; keyboard; 320–1440px; sandboxed; zero network requests.');
  } finally {
    await browser.close();
  }
}
run().catch(error => { console.error(error); process.exitCode = 1; });
