// Optional headless smoke test. Requires playwright-core and a local Chromium binary.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright-core');

async function main() {
  const [file, executablePath, capture] = process.argv.slice(2);
  if (!file || !executablePath) throw new Error('Usage: node check_browser.cjs <HTML> <Chromium> [capture-dir]');
  const htmlPath = fs.realpathSync(file);
  const browser = await chromium.launch({executablePath, headless: true});
  try {
    const context = await browser.newContext({offline: true, viewport: {width: 1280, height: 960}});
    const urls = [], errors = [];
    context.on('request', request => urls.push(request.url()));
    const page = await context.newPage();
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(pathToFileURL(htmlPath).href);
    const get = id => page.locator(`#${id}`).innerText();
    const step = label => page.getByRole('button', {name: label}).click();
    assert.equal(await get('progress'), 'EVENT 01 / 13');
    assert.equal(await get('pending'), '2');
    assert.equal(await get('loss'), '$1.43');
    assert.equal(await get('margin'), '$5.90');
    assert(await page.getByRole('button', {name: 'Back'}).isDisabled());
    if (capture) await page.screenshot({path: path.join(capture, 'desktop.png'), fullPage: true});
    await step('Next event');
    assert.equal(await get('code'), 'receipt_not_final');
    assert.equal(await get('paper-value'), '$10.72');
    await step('Next event');
    assert.equal(await get('event-title'), 'Restart restores both intents');
    assert.equal(await get('pending'), '2');
    assert.equal(await get('requested'), 'On / Auto');
    assert.equal(await get('phase'), 'Recovery pending');
    await step(/A fill appears after Off/);
    assert.equal(await get('tracked'), '$1.43 / $5.90');
    assert.equal(await get('paper-value'), '$10.32');
    await step(/One reconciled, one still open/);
    assert.equal(await get('pending'), '1');
    assert.equal(await get('phase'), 'Recovery pending');
    assert.equal(await get('loss'), '$0.65');
    assert.equal(await get('tracked'), '$1.13 / $4.70');
    assert.match(await get('exposure-rows'), /BTCUSD\s+\$0\.48 \/ \$2\.20/);
    await step(/Both intents reconciled/);
    assert.equal(await get('pending'), '0');
    assert.equal(await get('phase'), 'Recovery pending');
    await step(/Daily lock refuses Auto/i);
    assert.equal(await get('day-guard'), 'Drawdown locked');
    assert.equal(await get('phase'), 'Off confirmed');
    await step(/A verified new day/);
    assert.equal(await get('day-guard'), 'Day verified');
    assert.equal(await get('phase'), 'Recovery pending');
    await step(/Fresh proof, still Off/);
    await page.locator('#next').focus();
    await page.keyboard.press('Enter');
    assert.equal(await get('phase'), 'Auto · fixture only');
    assert.equal(await get('tracked'), '$0.48 / $2.20');
    assert.equal(await get('event-title'), 'Fresh simulated arm');
    assert(await page.getByRole('button', {name: 'Next event'}).isDisabled());
    assert.equal(await page.locator('.timeline [aria-current=step]').count(), 1);
    await page.reload();
    assert.equal(await get('progress'), 'EVENT 01 / 13');

    for (const width of [320, 390, 768, 1024]) {
      await page.setViewportSize({width, height: 850});
      if (width <= 720) {
        await page.locator('#jump').selectOption('6');
        assert.equal(await get('pending'), '1');
        if (capture && width === 390) await page.screenshot({path: path.join(capture, 'mobile.png'), fullPage: true});
      }
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth),
        `Layout overflows at ${width}px`);
    }

    const embedded = await context.newPage();
    embedded.on('pageerror', error => errors.push(error.message));
    await embedded.setContent('<iframe id="viewer" sandbox="allow-scripts" style="width:100%;height:850px;border:0"></iframe>');
    await embedded.locator('#viewer').evaluate((frame, data) => { frame.srcdoc = data; }, fs.readFileSync(htmlPath, 'utf8'));
    const viewer = embedded.frameLocator('#viewer');
    await viewer.getByRole('heading', {name: 'Two entries unresolved'}).waitFor();
    await viewer.getByRole('button', {name: 'Next event'}).click();
    assert.equal(await viewer.locator('#code').innerText(), 'receipt_not_final');
    assert.deepEqual(urls.filter(url => !url.startsWith('file:')), []);
    assert.deepEqual(errors, []);
    console.log('Chromium passed: desktop walkthrough, keyboard, reload, 320/390/768/1024px layouts, sandboxed iframe, zero network requests.');
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
