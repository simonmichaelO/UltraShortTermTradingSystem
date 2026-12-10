const { chromium } = require('playwright-core');
const { pathToFileURL } = require('url');

const CHROME = process.env.TICKFRAME_CHROME
  || '/tmp/tickframe-trail-browser/browsers/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell';

const dl = (sel) => Array.from(document.querySelectorAll(sel + ' div')).map((d) => [
  d.querySelector('dt').textContent, d.querySelector('dd').textContent,
  d.querySelector('dd').className || '']);
const table = (sel) => Array.from(document.querySelectorAll(sel + ' tr')).map((tr) =>
  Array.from(tr.children).map((td) => td.textContent));
const badges = (sel) => Array.from(document.querySelectorAll(sel + ' .badge')).map((b) =>
  b.textContent + '|' + b.className);
const chips = (sel) => Array.from(document.querySelectorAll(sel + ' li')).map((li) =>
  Array.from(li.children).map((c) => c.textContent + '|' + (c.className || '')).join('~'));

(async () => {
  const [file, out] = process.argv.slice(2);
  const browser = await chromium.launch({ executablePath: CHROME, args: ['--no-sandbox'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const errors = [];
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  page.on('pageerror', (e) => errors.push(String(e)));
  const requests = [];
  page.on('request', (r) => requests.push(r.url()));
  await page.goto(pathToFileURL(file).href, { waitUntil: 'load' });
  const inject = () => page.addScriptTag({
    content: `window.__dl=${dl.toString()};window.__table=${table.toString()};`
      + `window.__badges=${badges.toString()};window.__chips=${chips.toString()};`,
  });
  await inject();

  const meta = await page.evaluate(() => ({
    title: document.getElementById('title').textContent,
    heroRefusals: document.getElementById('hero-refusals').textContent,
    heroArmed: document.getElementById('hero-armed').textContent,
    heroFoot: document.querySelector('.hero-foot').textContent,
    sectionCount: document.getElementById('section-count').textContent,
    caseTitles: Array.from(document.querySelectorAll('#cases button .step-copy'))
      .map((b) => b.textContent),
    caseIndexes: Array.from(document.querySelectorAll('#cases button .case-index'))
      .map((b) => b.textContent),
    steps: document.querySelectorAll('#steps button').length,
    stepTexts: Array.from(document.querySelectorAll('#steps button .step-copy'))
      .map((b) => b.textContent),
    jumpOptions: document.querySelectorAll('#jump option').length,
    jumpFirst: document.querySelector('#jump option').textContent,
    jumpLast: document.querySelector('#jump option:last-child').textContent,
    noscript: !!document.querySelector('noscript'),
    externalScripts: Array.from(document.querySelectorAll('script[src]')).length,
    externalLinks: Array.from(document.querySelectorAll('link[href]')).length,
    inlineJson: !!document.getElementById('residual-data'),
    boundary: document.querySelector('.boundary').innerText,
    footer: document.querySelector('footer').innerText,
    csp: (document.querySelector('meta[http-equiv="Content-Security-Policy"]') || {}).content,
  }));

  const frames = [];
  for (let i = 1; i <= meta.steps; i += 1) {
    await page.locator('#steps button').nth(i - 1).click();
    frames.push(await page.evaluate(() => ({
      counter: document.getElementById('counter').textContent,
      arrival: document.getElementById('arrival').textContent,
      status: document.getElementById('status').textContent,
      statusClass: document.getElementById('status').className,
      eventTitle: document.getElementById('event-title').textContent,
      eventNote: document.getElementById('event-note').textContent,
      eventCode: document.getElementById('event-code').textContent,
      gateList: window.__dl('#gate-list'),
      gateNote: document.getElementById('gate-note').textContent,
      factVerdict: document.getElementById('fact-verdict').textContent,
      factVerdictClass: document.getElementById('fact-verdict').className,
      factList: window.__dl('#fact-list'),
      reasonList: window.__chips('#reason-list'),
      factNote: document.getElementById('fact-note').textContent,
      scopeBadge: document.getElementById('scope-badge').textContent + '|'
        + document.getElementById('scope-badge').className,
      scopeList: window.__dl('#scope-list'),
      scopeNote: document.getElementById('scope-note').textContent,
      positionBadge: document.getElementById('position-badge').textContent,
      positionRows: window.__table('#position-rows'),
      positionNote: document.getElementById('position-note').textContent,
      gridBadge: document.getElementById('grid-badge').textContent,
      gridRows: window.__table('#grid-rows'),
      gridNote: document.getElementById('grid-note').textContent,
      refusalBadge: document.getElementById('refusal-badge').textContent,
      refusalRows: window.__table('#refusal-rows').length,
      refusalLast: window.__table('#refusal-rows').slice(-1),
      evidenceBadge: document.getElementById('evidence-badge').textContent,
      evidenceRows: window.__table('#evidence-rows').length,
      evidenceLast: window.__table('#evidence-rows').slice(-1),
      unprotectedRows: document.querySelectorAll('#position-rows tr.latched').length,
      meters: Array.from(document.querySelectorAll('#meters .metric')).map((m) => m.textContent),
      meterLabels: Array.from(document.querySelectorAll('#meters .metric small'))
        .map((m) => m.textContent),
      meterValues: Array.from(document.querySelectorAll('#meters .metric strong'))
        .map((m) => m.textContent),
      meterClasses: Array.from(document.querySelectorAll('#meters .metric'))
        .map((m) => m.className),
      countRows: window.__table('#count-rows'),
      previousDisabled: document.getElementById('previous').disabled,
      nextDisabled: document.getElementById('next').disabled,
      activeStep: (document.querySelector('#steps button.active .step-index') || {}).textContent
        || null,
      activeCase: (document.querySelector('#cases button.active .case-index') || {}).textContent
        || null,
      jumpValue: document.getElementById('jump').value,
    })));
  }
  const last = await page.evaluate(() => ({
    refusals: window.__table('#refusal-rows'),
    evidence: window.__table('#evidence-rows'),
    gateText: document.getElementById('gate-list').innerText,
    scopeText: document.getElementById('scope-list').innerText,
    countText: document.getElementById('count-rows').innerText,
    positionText: document.getElementById('position-rows').innerText,
    gridText: document.getElementById('grid-rows').innerText,
    metersText: document.getElementById('meters').innerText,
  }));
  await browser.close();
  require('fs').writeFileSync(out, JSON.stringify({ meta, frames, last, errors, requests }, null, 1));
  console.log('frames', frames.length, 'errors', errors.length, 'requests', requests.length);
})();
