// Exercise the delivered standalone two-position trailing file in Chromium with no server or network.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright-core');

const CASES = [[/One tape, two directions/, 9], [/Locked profit is not a credit/, 10],
               [/Evidence never crosses legs/, 13]];
const IDS = ['title', 'case-count', 'counter', 'arrival', 'status', 'event-title', 'event-note',
             'tape-label', 'tape-status', 'tape-ask', 'tape-bid', 'tape-ids', 'tape-note',
             'ledger-rows', 'netting-list', 'netting-rows', 'risk-note', 'managed-loss', 'total-loss',
             'total-margin', 'account-list', 'gates'];
for (const i of [0, 1]) {
  for (const part of ['label', 'title', 'status', 'confirmed', 'executable', 'target', 'pending',
                      'note', 'counts', 'gates']) IDS.push(`leg-${i}-${part}`);
}

async function check() {
  const [file, executablePath, captures] = process.argv.slice(2);
  if (!file || !executablePath) throw Error('Usage: check_browser.cjs <HTML> <Chromium> [capture-dir]');
  const url = pathToFileURL(fs.realpathSync(file)).href;
  const browser = await chromium.launch({executablePath, headless: true, chromiumSandbox: false,
                                         args: ['--disable-dev-shm-usage']});
  try {
    const ctx = await browser.newContext({offline: true, viewport: {width: 1440, height: 1000}});
    const errors = [], requests = [];
    ctx.on('request', req => requests.push(req.url()));
    const watch = target => {
      target.on('pageerror', e => errors.push(e.message));
      target.on('console', e => { if (e.type() === 'error') errors.push(e.text()); });
    };
    const page = await ctx.newPage();
    watch(page);
    await page.goto(url);
    await page.evaluate(() => document.fonts.ready);
    const get = id => page.locator(`#${id}`);
    const text = id => get(id).innerText();
    const inc = async (id, want) =>
      assert.ok((await text(id)).includes(want), `#${id} should contain ${JSON.stringify(want)}\n` +
                                                 `actual: ${JSON.stringify(await text(id))}`);
    // No reducer code may leak into the copy, and no value may render as JS "undefined"/"null".
    const clean = async () => {
      for (const id of IDS.filter(x => x !== 'event-note')) {
        const body = await text(id);
        assert.ok(!/(?:^|[\s(\u00b7|])[a-z]+_[a-z_]+(?:$|[\s)\u00b7|])/m.test(body),
                  `raw code leaked in #${id}: ${body}`);
        assert.ok(!/undefined|null|NaN|\[object/.test(body), `bad value in #${id}: ${body}`);
      }
    };
    const choose = i => get('cases').getByRole('button').nth(i).click();
    const step = i => get('steps').getByRole('button').nth(i).click();
    const capture = async name => {
      if (captures) await page.screenshot({path: path.join(captures, `${name}.png`), fullPage: true});
    };

    // Every snapshot of every scenario, asserted against the reducer's own derived ground truth.
    // ---- scenario 1 ----------------------------------------
    await choose(0);
    await step(0);
    await inc("title", "Trailing two positions");
    await inc("case-count", "3 cases \u00b7 32 snapshots \u00b7 2 residuals each");
    await inc("counter", "01 / 09");
    await inc("arrival", "T+17S \u00b7 JOURNAL #0");
    await inc("status", "evidence joined \u00b7 no entry evaluated");
    await inc("event-code", "pair_anchor_verified");
    await inc("tape-label", "ONE QUOTE \u00b7 TWO EXECUTABLE SIDES \u00b7 EURUSD");
    await inc("tape-status", "Shared quote current");
    await inc("tape-ask", "ASK \u00b7 SELL LEG SIDE\n108054\nLeg A #823 executes here \u00b7 distance 4 pts");
    await inc("tape-bid", "BID \u00b7 BUY LEG SIDE\n108050\nLeg B #824 executes here \u00b7 distance 4 pts");
    await inc("tape-ids", "LAST REQUEST ID\n971\n0 account-wide IDs consumed by suggestions");
    await inc("leg-0-label", "LEG A \u00b7 SELL \u00b7 0.02 LOTS OPEN");
    await inc("leg-0-title", "EURUSD #823 sell");
    await inc("leg-0-status", "Current proof on this leg");
    await inc("leg-0-confirmed", "CONFIRMED STOP\n108074\nApplied ID 971 \u00b7 fresh on this leg");
    await inc("leg-0-target", "SUGGESTED TARGET\n\u2014\nNothing derived on this leg yet");
    await inc("leg-0-pending", "PENDING PROPOSAL\n\u2014\nNo unresolved proposal");
    await inc("leg-0-note", "No suggestion has been derived on #823 sell yet. Adaptive distance 4 points; after-cost break-even 108064.");
    await inc("leg-0-gates", "Leg A proved \u00b7 nothing pending");
    await inc("leg-0-counts", "Prices observed\n0\nSuggestions made\n0\nStops verified\n1");
    await inc("leg-0-counts", "Conservative fallback\n$0.92 \u00b7 used while unproved");
    await inc("leg-1-label", "LEG B \u00b7 BUY \u00b7 0.02 LOTS OPEN");
    await inc("leg-1-title", "EURUSD #824 buy");
    await inc("leg-1-confirmed", "CONFIRMED STOP\n108030\nAnchor proof \u00b7 fresh on this leg");
    await inc("leg-1-counts", "After-cost break-even\n108066 \u00b7 not reached");
    await inc("leg-1-gates", "Leg B proved \u00b7 nothing pending");
    await inc("ledger-rows", "No price observed yet, so nothing has been derived on either leg.");
    await inc("netting-list", "Counted risk \u00b7 both legs\n$0.92 \u00b7 each floored at zero");
    await inc("netting-list", "Lock credits netted across legs\n$0.00 \u00b7 always zero");
    await inc("netting-rows", "A\t108074\t108064\t108074\t\u2212$0.20\t\u2014\t$0.20");
    await inc("netting-rows", "B\t108056\t108066\t108030\t\u2212$0.72\t\u2014\t$0.72");
    await inc("risk-note", "2 of 2 legs hold a current stop proof.");
    await inc("managed-loss", "Counted risk \u00b7 both legs\n$0.92\n2/2 proved \u00b7 fallbacks otherwise");
    await inc("total-loss", "Existing modeled total\n$29.74\nno candidate added");
    await inc("total-margin", "Existing projected margin\n$50.92\na stop frees no margin");
    await inc("account-list", "Consolidated account join\nCurrent \u00b7 both stops named");
    await inc("account-list", "Anchor sealed before trailing\nSealed \u00b7 both residuals proved");
    await inc("account-list", "Candidate / entry\nNot evaluated");
    await inc("gates", "Account and equity joined \u00b7 both legs proved \u00b7 still no entry evaluation");
    await step(1);
    await inc("event-code", "trail_proposed");
    await inc("status", "blocked \u00b7 no entry evaluated");
    await inc("tape-ids", "LAST REQUEST ID\n973\n2 account-wide IDs consumed by suggestions");
    await inc("leg-0-target", "SUGGESTED TARGET\n108064\nSuggested a tighter stop");
    await inc("leg-0-pending", "PENDING PROPOSAL\n108064\nRequest #972 \u00b7 no receipt");
    await inc("leg-0-note", "Executable 108060, distance 4, target 108064, gain 10 against confirmed 108074. Proposal recorded");
    await inc("leg-1-target", "SUGGESTED TARGET\n108052\nSuggested a tighter stop");
    await inc("leg-1-pending", "PENDING PROPOSAL\n108052\nRequest #973 \u00b7 no receipt");
    await inc("leg-1-note", "Executable 108056, distance 4, target 108052, gain 22 against confirmed 108030. Proposal recorded");
    await inc("ledger-rows", "t+18\tA\t108060\t4 pts\t108064\t10\tSuggested a tighter stop \u00b7 Proposal recorded");
    await inc("ledger-rows", "t+18\tB\t108056\t4 pts\t108052\t22\tSuggested a tighter stop \u00b7 Proposal recorded");
    await inc("leg-0-gates", "Stop proposal unresolved\nSuggested trail not verified");
    await inc("gates", "Fresh whole-account read naming both stops needed");
    await inc("netting-list", "Existing modeled total\n$29.74 \u00b7 no candidate added");
    await step(3);
    await inc("event-code", "receipt_not_applied");
    await inc("leg-1-pending", "PENDING PROPOSAL\n108052\nRequest #973 \u00b7 receipt seen");
    await inc("tape-ids", "LAST REQUEST ID\n973");
    await step(5);
    await inc("leg-0-confirmed", "CONFIRMED STOP\n108064\nApplied ID 972 \u00b7 fresh on this leg");
    await inc("leg-0-counts", "After-cost break-even\n108064 \u00b7 reached");
    await inc("leg-0-counts", "Net at confirmed stop\n$0.00 \u00b7 current proof");
    await inc("leg-0-gates", "Leg A proved \u00b7 nothing pending");
    await inc("leg-1-confirmed", "CONFIRMED STOP\n108030\nAnchor proof \u00b7 fresh on this leg");
    await inc("leg-1-gates", "Stop proposal unresolved");
    await inc("netting-rows", "A\t108074\t108064\t108064\t$0.00\t\u2014\t$0.00");
    await inc("total-loss", "Existing modeled total\n$29.54");
    await inc("managed-loss", "Counted risk \u00b7 both legs\n$0.72");
    await inc("leg-0-note", "Recorded before this leg's last proof; the confirmed stop is now 108064.");
    await step(6);
    await inc("leg-1-confirmed", "CONFIRMED STOP\n108052\nApplied ID 973 \u00b7 fresh on this leg");
    await inc("netting-rows", "B\t108056\t108066\t108052\t\u2212$0.28\t\u2014\t$0.28");
    await inc("total-loss", "Existing modeled total\n$29.10");
    await inc("managed-loss", "Counted risk \u00b7 both legs\n$0.28");
    await inc("account-list", "Consolidated account join\nNot verified");
    await step(7);
    await inc("event-code", "account_read_joined");
    await inc("account-list", "Consolidated account join\nCurrent \u00b7 both stops named");
    await inc("gates", "Account and equity joined \u00b7 both legs proved \u00b7 still no entry evaluation");
    await step(8);
    await inc("event-code", "equity_mark_observed");
    await inc("account-list", "Separate equity mark\n$100.00 \u00b7 current");
    // ---- scenario 2 ----------------------------------------
    await choose(1);
    await step(3);
    await inc("netting-list", "Modeled lock on a leg\n$0.32 \u00b7 never credited");
    await inc("netting-rows", "A\t108074\t108064\t108048\t+$0.32\t$0.32\t$0.00");
    await inc("total-loss", "Existing modeled total\n$29.54");
    await step(4);
    await inc("netting-rows", "B\t108056\t108066\t108036\t\u2212$0.60\t\u2014\t$0.60");
    await inc("netting-list", "Existing modeled total\n$29.42 \u00b7 no candidate added");
    await inc("netting-list", "Total if the lock had been netted\n$29.10 \u00b7 refused");
    await inc("netting-list", "Lock credits netted across legs\n$0.00 \u00b7 always zero");
    await step(5);
    await inc("event-code", "quote_reached_last_stop");
    await inc("tape-note", "Price reached the confirmed stop on #824 buy: no fill, release or P/L is inferred on either leg.");
    await inc("leg-1-gates", "Quote reached the stop \u00b7 outcome unknown");
    await inc("leg-1-status", "Protection not verified");
    await inc("leg-1-confirmed", "CONFIRMED STOP\n108036\nHistorical only \u00b7 fallback $0.72");
    await inc("leg-1-target", "SUGGESTED TARGET\n\u2014\nNothing derived on this leg yet");
    await inc("leg-0-status", "Current proof on this leg");
    await inc("netting-list", "Modeled lock on a leg\n$0.32 \u00b7 never credited");
    await inc("total-loss", "Existing modeled total\n$29.54");
    await inc("managed-loss", "Counted risk \u00b7 both legs\n$0.72\n1/2 proved \u00b7 fallbacks otherwise");
    await inc("risk-note", "1 of 2 legs hold a current stop proof.");
    await step(7);
    await inc("event-code", "known_stop_verified");
    await inc("leg-1-confirmed", "CONFIRMED STOP\n108036\nApplied ID 973 \u00b7 fresh on this leg");
    await inc("total-loss", "Existing modeled total\n$29.42");
    await step(9);
    await inc("status", "evidence joined \u00b7 no entry evaluated");
    await inc("netting-rows", "A\t108074\t108064\t108048\t+$0.32\t$0.32\t$0.00");
    // ---- scenario 3 ----------------------------------------
    await choose(2);
    await step(3);
    await inc("event-code", "reported_stop_not_joined");
    await inc("leg-0-gates", "Stop report does not match this leg");
    await inc("leg-0-status", "Protection not verified");
    await inc("netting-rows", "A\t108074\t108064\t108074 \u00b7 unproved\t\u2212$0.20\t\u2014\t$0.92");
    await inc("total-loss", "Existing modeled total\n$30.46");
    await inc("leg-1-gates", "Stop proposal unresolved");
    await step(4);
    await inc("event-code", "receipt_not_matched");
    await step(5);
    await inc("leg-1-status", "Protection not verified");
    await inc("managed-loss", "Counted risk \u00b7 both legs\n$1.64\n0/2 proved \u00b7 fallbacks otherwise");
    await step(6);
    await inc("leg-1-confirmed", "CONFIRMED STOP\n108052\nApplied ID 973 \u00b7 fresh on this leg");
    await inc("leg-0-confirmed", "CONFIRMED STOP\n108074\nHistorical only \u00b7 fallback $0.92");
    await inc("risk-note", "1 of 2 legs hold a current stop proof.");
    await inc("total-loss", "Existing modeled total\n$30.02");
    await step(7);
    await inc("event-code", "account_read_does_not_match_residuals");
    await inc("account-list", "Consolidated account join\nNot verified");
    await step(8);
    await inc("leg-0-confirmed", "CONFIRMED STOP\n108064\nApplied ID 972 \u00b7 fresh on this leg");
    await step(9);
    await inc("event-code", "account_read_joined");
    await inc("total-loss", "Existing modeled total\n$29.10");
    await step(11);
    await inc("event-code", "pair_reopened_without_fresh_proof");
    await inc("tape-note", "No current quote. Both legs keep their own last proof window, and neither can derive a suggestion.");
    await inc("tape-status", "No current shared quote");
    await inc("leg-0-confirmed", "CONFIRMED STOP\n108064\nHistorical only \u00b7 fallback $0.92");
    await inc("leg-1-confirmed", "CONFIRMED STOP\n108052\nHistorical only \u00b7 fallback $0.72");
    await inc("leg-0-gates", "Current residual stop proof needed");
    await inc("leg-1-gates", "Current residual stop proof needed");
    await inc("total-loss", "Existing modeled total\n$30.46");
    await inc("account-list", "Anchor sealed before trailing\nSealed \u00b7 both residuals proved");
    await step(12);
    await inc("event-code", "trail_current_stop_and_quote_needed");
    await inc("tape-ids", "LAST REQUEST ID\n974\n3 account-wide IDs consumed by suggestions");
    await inc("leg-0-target", "SUGGESTED TARGET\n108062\nSuggested a tighter stop");
    await inc("leg-0-note", "Executable 108056, distance 6, target 108062, gain 2 against confirmed 108064. Refused \u00b7 this leg needs proof");
    await inc("leg-0-pending", "PENDING PROPOSAL\n\u2014\nNo unresolved proposal");
    await inc("leg-1-target", "SUGGESTED TARGET\n\u2014\nRefused \u00b7 would widen the stop");
    await inc("leg-1-note", "Executable 108054, distance 5, target 108049, gain 0 against confirmed 108052. No request ID was consumed on this leg.");
    await inc("leg-1-gates", "Refused to widen a trailed stop");
    await inc("leg-1-counts", "Widenings refused\n1");
    await inc("ledger-rows", "t+21\tA\t108056\t6 pts\t108062\t2\tSuggested a tighter stop \u00b7 Refused \u00b7 this leg needs proof");
    await inc("ledger-rows", "t+21\tB\t108054\t5 pts\t108049\t0\tRefused \u00b7 would widen the stop");
    await clean();

    // Both leg charts plot the shared tape against that leg's own confirmed and suggested stops.
    await choose(0);
    await step(1);
    for (const i of [0, 1]) {
      const nodes = await get(`leg-${i}-plot`).locator('*').count();
      assert.ok(nodes >= 6, `leg ${i} plot drew only ${nodes} nodes`);
      assert.ok((await get(`leg-${i}-plot`).innerHTML()).includes('confirmed-line'), `leg ${i} has no confirmed line`);
      assert.ok((await get(`leg-${i}-plot`).innerHTML()).includes('target-line'), `leg ${i} has no suggested line`);
    }
    await capture('one-quote-two-suggestions');
    await choose(1);
    await step(5);
    await capture('crossing-on-one-leg-keeps-the-others-lock');
    await choose(2);
    await step(12);
    await capture('restart-burns-an-id-and-refuses');

    // Pager, jump select and the hero shortcut all drive the same reducer snapshots.
    await choose(0);
    await step(0);
    await get('next').click();
    await inc('counter', '02 / 09');
    await get('previous').click();
    await inc('counter', '01 / 09');
    assert.ok(await get('previous').isDisabled(), 'previous should be disabled on the first snapshot');
    await step(8);
    await inc('counter', '09 / 09');
    await inc('event-code', 'equity_mark_observed');
    assert.ok(await get('next').isDisabled(), 'next should be disabled on the last snapshot');
    // The jump select replaces the hidden step list on narrow viewports and mirrors it exactly.
    await page.setViewportSize({width: 390, height: 844});
    assert.ok(await get('steps').isHidden(), 'the step list should hide on a narrow viewport');
    await get('jump').selectOption('8');
    await inc('counter', '09 / 09');
    await inc('event-code', 'equity_mark_observed');
    assert.strictEqual(await get('jump').inputValue(), '8');
    await page.setViewportSize({width: 1440, height: 1000});
    await get('see-pair').click();
    await inc('event-code', 'trail_proposed');
    await inc('leg-0-target', '108064');
    await inc('leg-1-target', '108052');
    assert.strictEqual(await page.evaluate(() => document.activeElement.id), 'event-title');
    await clean();

    // Responsive sweep: two leg cards collapse to one column, and nothing overflows horizontally.
    for (const width of [320, 360, 390, 560, 690, 820, 1024, 1440]) {
      await page.setViewportSize({width, height: 900});
      for (const [index, [name, last]] of CASES.entries()) {
        await choose(index);
        for (const n of [0, 1, last - 1]) {
          if (width <= 690) await get('jump').selectOption(String(n));   // #steps hides, .jump shows
          else await step(n);
          await inc('counter', `${String(n + 1).padStart(2, '0')} / `);
          await clean();
          assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1),
                    `${name} snapshot ${n} overflows at ${width}px`);
        }
      }
    }
    await page.setViewportSize({width: 390, height: 844});
    await choose(1);
    await get('jump').selectOption('4');
    await inc('counter', '05 / 10');
    await inc('netting-list', '$0.32 \u00b7 never credited');
    await capture('mobile-two-legs-stacked');

    // Reload returns to the sealed anchor with no persisted state.
    await page.setViewportSize({width: 1440, height: 1000});
    await page.reload();
    await page.evaluate(() => document.fonts.ready);
    await inc('event-code', 'pair_anchor_verified');
    await inc('counter', '01 / 09');
    await inc('tape-ids', '971');
    await inc('leg-0-counts', 'Suggestions made\n0');

    // The same file works inside a sandboxed iframe with scripts only (viewer-style wrapper).
    const wrapper = path.join(os.tmpdir(), `pair-wrapper-${process.pid}.html`);
    const embedded = JSON.stringify(fs.readFileSync(file, 'utf8')).replace(/</g, '\\u003c');
    fs.writeFileSync(wrapper, `<!doctype html><meta charset="utf-8"><iframe sandbox="allow-scripts" ` +
      `style="width:100%;height:800px" title="Pair preview"></iframe>` +
      `<script>document.querySelector('iframe').srcdoc = ${embedded};<\/script>`);
    const wrapperUrl = pathToFileURL(wrapper).href;
    const host = await ctx.newPage();
    watch(host);
    await host.goto(wrapperUrl);
    const preview = host.frameLocator('iframe');
    await preview.getByRole('button', {name: 'See one quote suggest on both'}).click();
    assert.match(await preview.locator('#event-code').innerText(), /^trail_proposed$/);
    assert.match(await preview.locator('#leg-0-target').innerText(), /108064/);
    assert.match(await preview.locator('#leg-1-target').innerText(), /108052/);
    fs.rmSync(wrapper);

    assert.deepEqual(errors, []);
    const external = requests.filter(r => r !== url && r !== wrapperUrl);
    assert.deepEqual(external, [], `Unexpected external requests: ${external.join(', ')}`);
    console.log('Chromium: 3 two-position cases, 32 snapshots, two leg cards, shared tape, no-netting ledger, ' +
                'account-wide IDs, gates, pager, reload, 320-1440px, sandboxed iframe, zero external requests.');
  } finally {
    await browser.close();
  }
}

check().then(() => process.exit(0), error => {
  console.error(error && error.message ? error.message : error);
  process.exit(1);
});
