// Exercise the delivered standalone race file in Chromium with no server or network access.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright-core');

async function check() {
  const [file, executablePath, captures] = process.argv.slice(2);
  if (!file || !executablePath) throw Error('Usage: check_browser.cjs <HTML> <Chromium> [capture-dir]');
  const url = pathToFileURL(fs.realpathSync(file)).href;
  const browser = await chromium.launch({executablePath, headless:true, chromiumSandbox:false, args:['--disable-dev-shm-usage']});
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
    const has = async (id, re) => assert.match(await get(id).innerText(), re, `${id} ~ ${re}`);
    const noRawCodes = async () => assert.ok(!/[a-z]+_[a-z]+/.test(await get('gates').innerText()), 'raw gate code leaked');
    const choose = name => get('cases').getByRole('button', {name}).click();
    const step = i => get('steps').getByRole('button').nth(i).click();
    const goto = async (name, i) => { await choose(name); await step(i); await noRawCodes(); };
    const capture = async name => { if (captures) await page.screenshot({path:path.join(captures, `${name}.png`), fullPage:true}); };

    // Landing state: case 1 frame 0, the verified D-034 anchor.
    await has('title', /^Stop & close race$/);
    await has('case-count', /^3 cases · 27 snapshots$/);
    await has('counter', /^01 \/ 12$/);
    await has('arrival', /^T\+17S · JOURNAL #0$/); // .eyebrow is CSS-uppercased
    await has('status', /^blocked · no entry evaluated$/);
    await has('sell-label', /^EURUSD · SELL #823 · 0\.02 LOTS OPEN$/);
    await has('stop-status', /^Current residual proof$/);
    await has('last-stop', /108074[\s\S]*Fresh proof on the current residual/);
    await has('pending-stop', /No unresolved stop proposal/);
    await has('quote-note', /^Quote at t\+17s · bid 108050 \/ ask 108054\. For this sell, the ask is the executable side\.$/);
    await has('position-list', /Original entry fills · cumulative\s+0\.04 lots[\s\S]*Cumulative closed\s+0\.02 lots[\s\S]*Verified open residual\s+0\.02 lots[\s\S]*New close proof\s+Not started/);
    await has('cost-list', /Fictional cash\s+\$79\.80[\s\S]*Cumulative realized P\/L\s+−\$0\.08[\s\S]*Break-even fixture stop\s+108064[\s\S]*Net at last confirmed stop\s+−\$0\.20 · current proof/);
    await has('risk-note', /^Current stop model: \$0\.20 for the residual/);
    await has('managed-loss', /Managed residual loss\s+\$0\.20[\s\S]*stop proof current/);
    await has('total-loss', /\$29\.74[\s\S]*no candidate added/);
    await has('account-list', /Whole-account join\s+Current[\s\S]*Separate equity mark\s+\$105\.00 · current[\s\S]*Candidate \/ entry\s+Not evaluated/);
    await has('gates', /^No follow-on close evidence$/);
    await noRawCodes();

    // Case 1: proposal meets a close; the receipt changes nothing.
    await goto(/Proposal meets a close/, 2);
    await has('event-code', /^receipt_not_applied$/);
    await has('pending-stop', /108064[\s\S]*Receipt #972 · not applied/);
    await has('stop-status', /^Current residual proof$/);
    await has('position-list', /Close still working \/ withdrawn\s+0\.00 lots \/ 0\.00 lots/);
    await has('gates', /Stop proposal unresolved[\s\S]*Fresh whole-account read needed/);

    // Hero button jumps to the restart frame and moves focus.
    await get('see-race').focus();
    await page.keyboard.press('Enter');
    assert.equal(await page.evaluate(() => document.activeElement.id), 'event-title');
    await has('event-title', /^Restart preserves both unresolved records$/);
    await has('event-code', /^race_reopened_without_fresh_proof$/);
    await has('counter', /^05 \/ 12$/);
    await has('stop-status', /^Protection not verified$/);
    await has('last-stop', /108074[\s\S]*Historical only/);
    await has('pending-stop', /108064[\s\S]*Receipt #972 · not applied/);
    await has('quote-note', /^No current quote\. A rebound or a stop crossing does not establish an exit\.$/);
    await has('position-list', /Close still working \/ withdrawn\s+0\.02 lots \/ 0\.00 lots[\s\S]*New close proof\s+Not current \/ unresolved/);
    await has('risk-note', /^Fallback estimate only: \$0\.92 for the residual/);
    await has('total-loss', /\$30\.46/);
    await has('gates', /Close outcome unresolved[\s\S]*Restart restored no proof freshness[\s\S]*Stop proposal unresolved/);
    await noRawCodes();
    await capture('restart-preserves-close-and-proposal');

    // Joined close deal: residual halves, exactly one deal books.
    await step(6);
    await has('event-code', /^close_outcome_joined$/);
    await has('position-list', /Cumulative closed\s+0\.03 lots[\s\S]*Verified open residual\s+0\.01 lots[\s\S]*Close still working \/ withdrawn\s+0\.00 lots \/ 0\.01 lots[\s\S]*New close proof\s+Current and terminal/);
    assert.match(await get('close-rows').innerText(), /#961, #962[\s\S]*#963/);
    await has('cost-list', /Fictional cash\s+\$79\.81[\s\S]*Cumulative realized P\/L\s+−\$0\.10[\s\S]*Entry \/ exit fees paid\s+\$0\.18 \/ \$0\.09[\s\S]*Modeled exit fee \/ buffer\s+\$0\.03 \/ \$0\.04/);
    await has('total-loss', /\$30\.00/);
    await has('risk-note', /^Fallback estimate only: \$0\.46 for the residual/);
    await has('gates', /Residual stop proof needed[\s\S]*Below-minimum residual held for review/);
    await capture('close-deal-joined-residual-halved');

    // The old-size proposal cannot move; a stale snapshot is refused.
    await step(7);
    await has('event-code', /^proposal_residual_changed$/);
    await has('pending-stop', /108064[\s\S]*Proposal #972 · 0\.02 lots bound · size changed/);
    await has('gates', /Stop proposal belongs to the former size/);
    await step(8);
    await has('event-code', /^residual_quantity_disputed$/);
    await has('gates', /Stop read has the wrong residual size/);

    // Re-proof of the prior stop on the smaller residual; the proposal stays open.
    await step(11);
    await has('counter', /^12 \/ 12$/);
    await has('event-title', /^Fresh protection does not resolve the old proposal$/);
    await has('stop-status', /^Current residual proof$/);
    await has('last-stop', /108074[\s\S]*Fresh proof on the current residual/);
    await has('pending-stop', /108064[\s\S]*Proposal #972 · 0\.02 lots bound · size changed/);
    await has('gates', /Stop proposal unresolved[\s\S]*Below-minimum residual held for review/);
    assert.equal(await get('next').isDisabled(), true);
    await get('previous').click();
    await has('event-code', /^known_stop_verified$/);

    // Case 2: close first, then re-prove; final joined accounting keeps the veto.
    await goto(/Close first, then re-prove/, 3);
    await has('event-title', /^Restart retains the partial deal, not freshness$/);
    await has('gates', /Restart restored no proof freshness/);
    await step(10);
    await has('event-title', /^Final accounting is joined; the minimum-size veto remains$/);
    await has('counter', /^11 \/ 11$/);
    await has('last-stop', /108064[\s\S]*Fresh proof on the current residual/);
    await has('cost-list', /Break-even fixture stop\s+108064/);
    await has('total-loss', /\$29\.54/);
    await has('account-list', /Whole-account join\s+Current/);
    await has('gates', /^Below-minimum residual held for review$/);
    await capture('final-joined-accounting-veto');

    // Case 3: a crossed quote never implies a fill; a rebound restores nothing.
    await goto(/Crossed stop, outcome unknown/, 2);
    await has('event-code', /^quote_reached_last_stop$/);
    await has('quote-note', /^Quote at t\+21s · bid 108060 \/ ask 108080/);
    await has('position-list', /Verified open residual\s+0\.01 lots/);
    await has('risk-note', /^Fallback estimate only/);
    await has('gates', /Quote reached the stop · outcome unknown[\s\S]*Below-minimum residual held for review/);
    await step(3);
    await has('event-title', /^A rebound does not restore proof$/);
    await has('quote-note', /^Quote at t\+22s · bid 108050 \/ ask 108054/);
    await has('gates', /Quote reached the stop · outcome unknown/);
    await capture('crossed-stop-outcome-unknown');

    // Responsive sweep: no horizontal overflow at any width, jump select mirrors steps.
    for (const width of [320, 360, 390, 560, 690, 820, 1024, 1440]) {
      await page.setViewportSize({width, height:900});
      for (const [name, last] of [[/Proposal meets a close/, 11], [/Close first, then re-prove/, 10], [/Crossed stop, outcome unknown/, 3]]) {
        await choose(name);
        for (const n of [0, 1, last]) {
          if (width <= 690) await get('jump').selectOption(String(n));
          else await step(n);
          await noRawCodes();
          assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), `${name} frame ${n} overflows at ${width}px`);
        }
      }
    }
    await page.setViewportSize({width:390, height:844});
    await choose(/Close first, then re-prove/);
    await get('jump').selectOption('10');
    await has('counter', /^11 \/ 11$/);
    await capture('mobile-final-joined-accounting');

    // Reload returns to the verified anchor without persisted state.
    await page.reload();
    await has('event-title', /^Verified starting residual$/);
    await has('counter', /^01 \/ 12$/);

    // The same file works inside a sandboxed iframe with scripts only (viewer-style wrapper).
    const wrapper = path.join(os.tmpdir(), `race-wrapper-${process.pid}.html`);
    const embedded = JSON.stringify(fs.readFileSync(file, 'utf8')).replace(/</g, '\\u003c');
    fs.writeFileSync(wrapper, `<!doctype html><meta charset="utf-8"><iframe sandbox="allow-scripts" style="width:100%;height:800px" title="Race preview"></iframe><script>document.querySelector('iframe').srcdoc = ${embedded};<\/script>`);
    const wrapperUrl = pathToFileURL(wrapper).href;
    const host = await ctx.newPage();
    watch(host);
    await host.goto(wrapperUrl);
    const preview = host.frameLocator('iframe');
    await preview.getByRole('button', {name:'See the restart'}).click();
    assert.match(await preview.locator('#event-code').innerText(), /^race_reopened_without_fresh_proof$/);
    assert.match(await preview.locator('#pending-stop').innerText(), /108064/);
    fs.rmSync(wrapper);

    assert.deepEqual(errors, []);
    assert.ok(requests.includes(url) && requests.every(r => r === url || r === wrapperUrl),
              `Unexpected external requests: ${requests.filter(r => r !== url && r !== wrapperUrl).join(', ')}`);
    console.log('Chromium: 3 race cases, 27 snapshots, accounting, gates, keyboard, reload, 320-1440px, sandboxed iframe, zero external requests.');
  } finally {
    await browser.close();
  }
}
check().catch(e => { console.error(e); process.exitCode = 1; });
