// Exercise the delivered standalone trailing file in Chromium with no server or network access.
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
    // No reducer code may leak into the UI, and no value may render as JS "undefined"/"null".
    const clean = async () => {
      for (const id of ['gates', 'trail-note', 'ledger-rows', 'counts-list', 'trail-target', 'trail-status',
                        'sell-label', 'quote-note', 'cost-list', 'account-list', 'trail-distance', 'trail-executable']) {
        const text = await get(id).innerText();
        assert.ok(!/(?:^|[\s(])[a-z]+_[a-z_]+(?:$|[\s)])/m.test(text), `raw code leaked in #${id}: ${text}`);
        assert.ok(!/undefined|null|NaN/.test(text), `bad value in #${id}: ${text}`);
      }
    };
    const choose = name => get('cases').getByRole('button', {name}).click();
    const step = i => get('steps').getByRole('button').nth(i).click();
    const goto = async (name, i) => { await choose(name); await step(i); await clean(); };
    const capture = async name => { if (captures) await page.screenshot({path:path.join(captures, `${name}.png`), fullPage:true}); };
    const plotNodes = () => get('trail-plot').locator('*').count();

    // Landing: the verified D-034 anchor, before any price is observed by the rule.
    await has('title', /^Adaptive trail$/);
    await has('case-count', /^3 cases · 23 snapshots$/);
    await has('counter', /^01 \/ 10$/);
    await has('arrival', /^T\+17S · JOURNAL #0$/);
    await has('status', /^evidence joined · no entry evaluated$/);
    await has('sell-label', /^EURUSD · SELL #823 · 0\.02 LOTS OPEN$/);
    await has('stop-status', /^Current residual proof$/);
    await has('last-stop', /^LAST CONFIRMED\n108074\nFresh proof on the current residual$/);
    await has('pending-stop', /No unresolved stop proposal/);
    await has('trail-status', /^No suggestion this second$/);
    await has('trail-label', /ADAPTIVE DISTANCE 4 PTS · GATE 2 PTS · DERIVED, NEVER SENT/);
    await has('trail-distance', /^ADAPTIVE DISTANCE\n4\nRange of the last 4 executable prices, clamped 4–12 points$/);
    await has('trail-executable', /^EXECUTABLE PRICE\n108054\nAsk side at t\+17s$/);
    await has('trail-target', /^SUGGESTED TARGET\n—\nNothing derived this second$/);
    await has('trail-note', /^No suggestion has been derived yet\. The rule only runs on a fresh, matched, executable quote\.$/);
    await has('counts-list', /Prices observed\s+0[\s\S]*Suggestions made\s+0[\s\S]*Stops verified\s+0[\s\S]*Widenings refused\s+0[\s\S]*Best stop ever confirmed\s+108074 · never regresses[\s\S]*After-cost break-even\s+108064 · not reached/);
    await has('ledger-rows', /No price observed yet, so nothing has been derived\./);
    await has('quote-note', /^Quote at t\+17s · bid 108050 \/ ask 108054\. For this sell, the ask is the executable side\.$/);
    await has('cost-list', /Fictional cash\s+\$79\.80[\s\S]*Cumulative realized P\/L\s+−\$0\.08[\s\S]*Original entry fills · cumulative\s+0\.04 lots[\s\S]*Cumulative closed \/ open residual\s+0\.02 lots \/ 0\.02 lots[\s\S]*Separate ticket #824\s+0\.02 lots · stop 108030[\s\S]*Net at last confirmed stop\s+−\$0\.20 · current proof/);
    await has('risk-note', /^Current stop model: \$0\.20 for the residual, plus unchanged other positions\. Trailing has not locked modeled profit on this residual\.$/);
    await has('managed-loss', /^Managed residual loss\s+\$0\.20\s+stop proof current$/);
    await has('total-loss', /^Existing modeled total\s+\$29\.74\s+no candidate added$/);
    await has('total-margin', /^Existing projected margin\s+\$50\.92\s+a stop frees no margin$/);
    await has('account-list', /Whole-account join\s+Current[\s\S]*Separate equity mark\s+\$100\.00 · current[\s\S]*Modeled lock on residual\s+\$0\.00[\s\S]*Candidate \/ entry\s+Not evaluated/);
    await has('gates', /^Evidence joined · still no entry evaluation$/);
    await clean();

    // Case 1 frame 1: the first derived suggestion.
    await step(1);
    await has('event-code', /^trail_proposed$/);
    await has('status', /^blocked · no entry evaluated$/);
    await has('trail-status', /^Suggestion only · unverified$/);
    await has('trail-executable', /^EXECUTABLE PRICE\n108060\nAsk side at t\+18s$/);
    await has('trail-target', /^SUGGESTED TARGET\n108064\nSuggested a tighter stop$/);
    await has('trail-note', /^t\+18s · Suggested a tighter stop\. Executable 108060, distance 4, target 108064, gain 10 against confirmed 108074\. Proposal recorded$/);
    await has('pending-stop', /^PENDING TARGET\n108064\nSuggested 108064 · proposal #972$/);
    await has('last-stop', /^LAST CONFIRMED\n108074\nFresh proof on the current residual$/);
    await has('ledger-rows', /^t\+18\s+108060\s+4 pts\s+108064\s+10\s+Suggested a tighter stop$/);
    await has('counts-list', /Prices observed\s+1[\s\S]*Suggestions made\s+1[\s\S]*Stops verified\s+0/);
    await has('gates', /^Stop proposal unresolved[\s\S]*Suggested trail not verified[\s\S]*Fresh whole-account read needed$/);
    await has('risk-note', /^Current stop model: \$0\.20 for the residual/);
    await capture('first-suggestion-is-only-a-proposal');

    // Frame 2: a receipt changes nothing.
    await step(2);
    await has('event-code', /^receipt_not_applied$/);
    await has('pending-stop', /108064\nReceipt #972 · not applied/);
    await has('last-stop', /108074/);
    await has('counts-list', /Suggestions made\s+1[\s\S]*Stops verified\s+0/);

    // Frame 3: price keeps falling, but proposals never stack and the distance adapts.
    await step(3);
    await has('trail-distance', /^ADAPTIVE DISTANCE\n7/);
    await has('trail-status', /^Held · nothing suggested$/);
    await has('trail-target', /^SUGGESTED TARGET\n—\nHeld · a proposal is unresolved$/);
    await has('counts-list', /Prices observed\s+2[\s\S]*Suggestions made\s+1/);

    // Hero button jumps to the first suggestion and moves focus.
    await get('see-trail').focus();
    await page.keyboard.press('Enter');
    assert.equal(await page.evaluate(() => document.activeElement.id), 'event-title');
    await has('counter', /^02 \/ 10$/);
    await has('event-code', /^trail_proposed$/);

    // Frame 4: restart keeps the pending trail and the recorded path, but no freshness.
    await step(4);
    await has('event-code', /^trail_reopened_without_fresh_proof$/);
    await has('counter', /^05 \/ 10$/);
    await has('stop-status', /^Protection not verified$/);
    await has('last-stop', /^LAST CONFIRMED\n108074\nHistorical only$/);
    await has('pending-stop', /108064\nReceipt #972 · not applied/);
    await has('trail-executable', /^EXECUTABLE PRICE\n—\nNo current quote for this sell$/);
    await has('trail-status', /^No suggestion this second$/);
    await has('quote-note', /^No current quote\. A rebound or a stop crossing does not establish an exit\.$/);
    await has('managed-loss', /^Managed residual loss\s+\$0\.92\s+fallback estimate$/);
    await has('total-loss', /\$30\.46/);
    await has('risk-note', /^Fallback estimate only: \$0\.92 for the residual/);
    await has('gates', /^Current residual stop proof needed[\s\S]*Stop proposal unresolved[\s\S]*Suggested trail not verified[\s\S]*Fresh whole-account read needed[\s\S]*Independent equity mark needed$/);
    assert.ok(await plotNodes() > 2, 'the recorded price path should still be drawn after a restart');
    await capture('restart-keeps-trail-not-freshness');

    // Frame 6: only a verified read moves the confirmed stop.
    await step(6);
    await has('event-code', /^tightened_stop_verified$/);
    await has('last-stop', /^LAST CONFIRMED\n108064\nFresh proof on the current residual$/);
    await has('pending-stop', /No unresolved stop proposal/);
    await has('counts-list', /Stops verified\s+1[\s\S]*Best stop ever confirmed\s+108064 · never regresses[\s\S]*After-cost break-even\s+108064 · reached/);
    await has('managed-loss', /^Managed residual loss\s+\$0\.00\s+stop proof current$/);
    await has('total-loss', /\$29\.54/);

    // Frame 7: the whole account and equity rejoin; nothing is blocked.
    await step(7);
    await has('event-code', /^account_read_joined$/);
    await has('status', /^evidence joined · no entry evaluated$/);
    await has('gates', /^Evidence joined · still no entry evaluation$/);

    // Frame 9: trailed into modeled profit, which is never credited elsewhere.
    await step(9);
    await has('counter', /^10 \/ 10$/);
    await has('last-stop', /^LAST CONFIRMED\n108058/);
    await has('counts-list', /Suggestions made\s+2[\s\S]*Stops verified\s+2[\s\S]*Best stop ever confirmed\s+108058/);
    await has('cost-list', /Net at last confirmed stop\s+\+\$0\.12 · current proof/);
    await has('account-list', /Modeled lock on residual\s+\$0\.12 · not credited/);
    await has('managed-loss', /^Managed residual loss\s+\$0\.00/);
    await has('risk-note', /models \+\$0\.12 on this residual, reported as \$0\.00 risk: locked profit is never a credit elsewhere/);
    assert.equal(await get('next').isDisabled(), true);
    await capture('trailed-into-modeled-profit');

    // Case 2: a retracement is refused, then a crossing infers no fill.
    await goto(/Retrace never widens/, 3);
    await has('event-code', /^executable_quote_observed$/);
    await has('trail-status', /^Held · nothing suggested$/);
    await has('trail-target', /^SUGGESTED TARGET\n—\nRefused · would widen the stop$/);
    await has('trail-note', /Refused · would widen the stop\. Executable 108062, distance 7, target 108069, gain 0 against confirmed 108064\. No request ID was consumed\./);
    await has('counts-list', /Widenings refused\s+1[\s\S]*Best stop ever confirmed\s+108064 · never regresses/);
    await has('last-stop', /^LAST CONFIRMED\n108064/);
    await capture('retracement-refused');

    await step(4);
    await has('event-code', /^quote_reached_last_stop$/);
    await has('quote-note', /^Quote at t\+21s · bid 108064 \/ ask 108068/);
    await has('gates', /^Quote reached the stop · outcome unknown/);
    await has('trail-status', /^No suggestion this second$/);
    await has('trail-target', /^SUGGESTED TARGET\n—\nNothing derived this second$/);
    await has('cost-list', /Cumulative closed \/ open residual\s+0\.02 lots \/ 0\.02 lots/);
    await has('managed-loss', /^Managed residual loss\s+\$0\.92\s+fallback estimate$/);
    await has('counts-list', /Suggestions made\s+1[\s\S]*Widenings refused\s+1/);
    await capture('crossing-infers-no-fill');

    await step(6);
    await has('event-code', /^known_stop_verified$/);
    await has('counts-list', /Widenings refused\s+3[\s\S]*Best stop ever confirmed\s+108064 · never regresses/);
    await has('last-stop', /^LAST CONFIRMED\n108064\nFresh proof on the current residual$/);

    // Case 3: the churn gate suppresses a one-point gain without consuming a request ID.
    await goto(/Churn gate and adaptive distance/, 1);
    await has('trail-target', /^SUGGESTED TARGET\n—\nHeld · below the minimum gain$/);
    await has('trail-note', /target 108073, gain 1 against confirmed 108074\. No request ID was consumed\./);
    await has('counts-list', /Prices observed\s+1[\s\S]*Suggestions made\s+0[\s\S]*After-cost break-even\s+108064 · not reached/);
    await has('status', /^evidence joined · no entry evaluated$/);
    await has('gates', /^Evidence joined · still no entry evaluation$/);
    await step(2);
    await has('trail-target', /^SUGGESTED TARGET\n108072\nSuggested a tighter stop$/);
    await has('counts-list', /Suggestions made\s+1/);
    await step(5);
    await has('counter', /^06 \/ 06$/);
    await has('trail-distance', /^ADAPTIVE DISTANCE\n10/);
    await has('counts-list', /Best stop ever confirmed\s+108072 · never regresses[\s\S]*After-cost break-even\s+108064 · not reached/);
    await has('managed-loss', /^Managed residual loss\s+\$0\.16/);
    await capture('churn-gate-and-adaptive-distance');

    // Responsive sweep: no horizontal overflow, and the jump select mirrors the steps.
    for (const width of [320, 360, 390, 560, 690, 820, 1024, 1440]) {
      await page.setViewportSize({width, height:900});
      for (const [name, last] of [[/Trail tightens, proof required/, 9], [/Retrace never widens/, 6], [/Churn gate and adaptive distance/, 5]]) {
        await choose(name);
        for (const n of [0, 1, last]) {
          if (width <= 690) await get('jump').selectOption(String(n));
          else await step(n);
          await has('counter', new RegExp(`^${String(n + 1).padStart(2, '0')} \\/ `));
          await clean();
          assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1),
                    `${name} frame ${n} overflows at ${width}px`);
        }
      }
    }
    await page.setViewportSize({width:390, height:844});
    await choose(/Trail tightens, proof required/);
    await get('jump').selectOption('4');
    await has('counter', /^05 \/ 10$/);
    await capture('mobile-restart-frame');

    // Reload returns to the anchor with no persisted state.
    await page.reload();
    await has('event-code', /^d034_anchor_verified$/);
    await has('counter', /^01 \/ 10$/);
    await has('counts-list', /Suggestions made\s+0/);

    // The same file works inside a sandboxed iframe with scripts only (viewer-style wrapper).
    const wrapper = path.join(os.tmpdir(), `trail-wrapper-${process.pid}.html`);
    const embedded = JSON.stringify(fs.readFileSync(file, 'utf8')).replace(/</g, '\\u003c');
    fs.writeFileSync(wrapper, `<!doctype html><meta charset="utf-8"><iframe sandbox="allow-scripts" style="width:100%;height:800px" title="Trail preview"></iframe><script>document.querySelector('iframe').srcdoc = ${embedded};<\/script>`);
    const wrapperUrl = pathToFileURL(wrapper).href;
    const host = await ctx.newPage();
    watch(host);
    await host.goto(wrapperUrl);
    const preview = host.frameLocator('iframe');
    await preview.getByRole('button', {name:'See the first suggestion'}).click();
    assert.match(await preview.locator('#event-code').innerText(), /^trail_proposed$/);
    assert.match(await preview.locator('#trail-target').innerText(), /108064/);
    fs.rmSync(wrapper);

    assert.deepEqual(errors, []);
    const external = requests.filter(r => r !== url && r !== wrapperUrl);
    assert.deepEqual(external, [], `Unexpected external requests: ${external.join(', ')}`);
    console.log('Chromium: 3 trailing cases, 23 snapshots, derived ledger, chart, gates, keyboard, reload, 320-1440px, sandboxed iframe, zero external requests.');
  } finally {
    await browser.close();
  }
}
check().catch(e => { console.error(e); process.exitCode = 1; });
