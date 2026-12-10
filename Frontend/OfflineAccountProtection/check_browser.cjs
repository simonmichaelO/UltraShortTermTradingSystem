// Exercise the delivered standalone account-protection file in Chromium with no server or network.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright-core');

const IDS = ['title', 'section-count', 'counter', 'arrival', 'status', 'event-title', 'event-note',
             'event-code', 'gates', 'gates-note', 'protect-list', 'deps', 'capital-rows',
             'capital-list', 'intent-badge', 'intent-list', 'sessions', 'meters', 'latch-list',
             'proof-list', 'count-rows', 'hero-fit', 'hero-refused'];
// Per-frame ground truth captured from the reducer's own replay: counter, outcome, gates, badge.
const TABLE = [["1 / 96", "clock_reobserved", "arming permission absent | config missing | audit missing for day | account mode unapproved | opposite-position permission unproved | dependencies impaired", "none yet"], ["2 / 96", "account_mode_approved", "arming permission absent | config missing | audit missing for day | dependencies impaired", "none yet"], ["3 / 96", "dependency_healthy", "arming permission absent | config missing | audit missing for day | dependencies impaired", "none yet"], ["4 / 96", "dependency_healthy", "arming permission absent | config missing | audit missing for day | dependencies impaired", "none yet"], ["5 / 96", "dependency_healthy", "arming permission absent | config missing | audit missing for day | dependencies impaired", "none yet"], ["6 / 96", "dependency_healthy", "arming permission absent | config missing | audit missing for day | dependencies impaired", "none yet"], ["7 / 96", "dependency_healthy", "arming permission absent | config missing | audit missing for day | dependencies impaired", "none yet"], ["8 / 96", "dependency_healthy", "arming permission absent | config missing | audit missing for day", "none yet"], ["9 / 96", "permission_observed", "config missing | audit missing for day", "none yet"], ["10 / 96", "config_verified", "audit missing for day", "none yet"], ["11 / 96", "audit_observed", "every entry gate is clear", "none yet"], ["12 / 96", "day_start_snapshot_proved", "every entry gate is clear", "none yet"], ["13 / 96", "feed_observed", "every entry gate is clear", "none yet"], ["14 / 96", "quote_observed", "every entry gate is clear", "none yet"], ["15 / 96", "equity_mark_observed", "every entry gate is clear", "none yet"], ["16 / 96", "intent_fits_offline_review", "every entry gate is clear", "just asked \u00b7 fits review"], ["17 / 96", "intent_armed", "every entry gate is clear", "just asked \u00b7 fits review"], ["18 / 96", "intent_refused", "every entry gate is clear", "just asked \u00b7 refused"], ["19 / 96", "capital_movement_rebased", "every entry gate is clear", "last answer \u00b7 refused"], ["20 / 96", "equity_mark_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["21 / 96", "capital_movement_rebased", "every entry gate is clear", "last answer \u00b7 refused"], ["22 / 96", "quote_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["23 / 96", "intent_fits_offline_review", "every entry gate is clear", "just asked \u00b7 fits review"], ["24 / 96", "capital_would_empty_the_day", "every entry gate is clear", "last answer \u00b7 fits review"], ["25 / 96", "clock_unsound", "clock unsound", "last answer \u00b7 fits review"], ["26 / 96", "capital_refused_clock", "clock unsound", "last answer \u00b7 fits review"], ["27 / 96", "clock_resynced", "every entry gate is clear", "last answer \u00b7 fits review"], ["28 / 96", "equity_mark_observed", "every entry gate is clear", "last answer \u00b7 fits review"], ["29 / 96", "equity_mark_observed", "every entry gate is clear", "last answer \u00b7 fits review"], ["30 / 96", "cap_override_refused", "every entry gate is clear", "last answer \u00b7 fits review"], ["31 / 96", "intent_refused", "every entry gate is clear", "just asked \u00b7 refused"], ["32 / 96", "quote_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["33 / 96", "intent_fits_offline_review", "every entry gate is clear", "just asked \u00b7 fits review"], ["34 / 96", "dependency_impaired", "dependencies impaired", "last answer \u00b7 fits review"], ["35 / 96", "quote_observed", "dependencies impaired", "last answer \u00b7 fits review"], ["36 / 96", "intent_refused", "dependencies impaired", "just asked \u00b7 refused"], ["37 / 96", "intent_fits_offline_review", "dependencies impaired", "just asked \u00b7 fits review"], ["38 / 96", "dependency_impaired", "dependencies impaired", "last answer \u00b7 fits review"], ["39 / 96", "intent_refused", "dependencies impaired", "just asked \u00b7 refused"], ["40 / 96", "dependency_healthy", "dependencies impaired", "last answer \u00b7 refused"], ["41 / 96", "intent_refused", "dependencies impaired", "just asked \u00b7 refused"], ["42 / 96", "dependency_healthy", "every entry gate is clear", "last answer \u00b7 refused"], ["43 / 96", "permission_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["44 / 96", "feed_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["45 / 96", "quote_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["46 / 96", "intent_armed", "every entry gate is clear", "just asked \u00b7 fits review"], ["47 / 96", "intent_fits_offline_review", "every entry gate is clear", "just asked \u00b7 fits review"], ["48 / 96", "account_mode_refused", "account mode unapproved", "last answer \u00b7 fits review"], ["49 / 96", "quote_observed", "account mode unapproved", "last answer \u00b7 fits review"], ["50 / 96", "intent_refused", "account mode unapproved", "just asked \u00b7 refused"], ["51 / 96", "intent_fits_offline_review", "account mode unapproved", "just asked \u00b7 fits review"], ["52 / 96", "account_mode_refused", "opposite-position permission unproved", "last answer \u00b7 fits review"], ["53 / 96", "intent_refused", "opposite-position permission unproved", "just asked \u00b7 refused"], ["54 / 96", "account_mode_refused", "account mode unapproved | opposite-position permission unproved", "last answer \u00b7 refused"], ["55 / 96", "intent_refused", "account mode unapproved | opposite-position permission unproved", "just asked \u00b7 refused"], ["56 / 96", "account_mode_approved", "every entry gate is clear", "last answer \u00b7 refused"], ["57 / 96", "feed_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["58 / 96", "quote_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["59 / 96", "intent_armed", "every entry gate is clear", "just asked \u00b7 fits review"], ["60 / 96", "intent_fits_offline_review", "every entry gate is clear", "just asked \u00b7 fits review"], ["61 / 96", "clock_unsound", "clock unsound", "last answer \u00b7 fits review"], ["62 / 96", "clock_resynced", "audit missing for day", "last answer \u00b7 fits review"], ["63 / 96", "startup_across_unproved_day", "audit missing for day | restart entry suppressed | day start unproved", "last answer \u00b7 fits review"], ["64 / 96", "intent_refused", "audit missing for day | restart entry suppressed | day start unproved", "just asked \u00b7 refused"], ["65 / 96", "snapshot_before_day_roll", "audit missing for day | restart entry suppressed | day start unproved", "last answer \u00b7 refused"], ["66 / 96", "feed_observed", "audit missing for day | restart entry suppressed | day start unproved", "last answer \u00b7 refused"], ["67 / 96", "quote_observed", "audit missing for day | restart entry suppressed | day start unproved", "last answer \u00b7 refused"], ["68 / 96", "intent_fits_offline_review", "audit missing for day | restart entry suppressed | day start unproved", "just asked \u00b7 fits review"], ["69 / 96", "intent_refused", "audit missing for day | restart entry suppressed | day start unproved", "just asked \u00b7 refused"], ["70 / 96", "audit_observed", "restart entry suppressed | day start unproved", "last answer \u00b7 refused"], ["71 / 96", "day_rolled_latches_reset", "restart entry suppressed | day start unproved", "last answer \u00b7 refused"], ["72 / 96", "day_start_derived_not_proved", "restart entry suppressed | day start unproved", "last answer \u00b7 refused"], ["73 / 96", "intent_refused", "restart entry suppressed | day start unproved", "just asked \u00b7 refused"], ["74 / 96", "permission_observed", "restart entry suppressed | day start unproved", "last answer \u00b7 refused"], ["75 / 96", "feed_observed", "restart entry suppressed | day start unproved", "last answer \u00b7 refused"], ["76 / 96", "quote_observed", "restart entry suppressed | day start unproved", "last answer \u00b7 refused"], ["77 / 96", "intent_refused", "restart entry suppressed | day start unproved", "just asked \u00b7 refused"], ["78 / 96", "day_start_snapshot_proved", "restart entry suppressed", "last answer \u00b7 refused"], ["79 / 96", "feed_observed", "restart entry suppressed", "last answer \u00b7 refused"], ["80 / 96", "quote_observed", "restart entry suppressed", "last answer \u00b7 refused"], ["81 / 96", "intent_armed", "every entry gate is clear", "just asked \u00b7 fits review"], ["82 / 96", "intent_fits_offline_review", "every entry gate is clear", "just asked \u00b7 fits review"], ["83 / 96", "startup_recovered_same_day", "restart entry suppressed", "last answer \u00b7 fits review"], ["84 / 96", "intent_refused", "restart entry suppressed", "just asked \u00b7 refused"], ["85 / 96", "feed_observed", "restart entry suppressed", "last answer \u00b7 refused"], ["86 / 96", "quote_observed", "restart entry suppressed", "last answer \u00b7 refused"], ["87 / 96", "intent_armed", "every entry gate is clear", "just asked \u00b7 fits review"], ["88 / 96", "intent_fits_offline_review", "every entry gate is clear", "just asked \u00b7 fits review"], ["89 / 96", "startup_recovered_same_day", "install entry suppressed", "last answer \u00b7 fits review"], ["90 / 96", "intent_refused", "install entry suppressed", "just asked \u00b7 refused"], ["91 / 96", "intent_refused", "install entry suppressed", "just asked \u00b7 refused"], ["92 / 96", "feed_observed", "install entry suppressed", "last answer \u00b7 refused"], ["93 / 96", "quote_observed", "install entry suppressed", "last answer \u00b7 refused"], ["94 / 96", "intent_armed", "every entry gate is clear", "just asked \u00b7 fits review"], ["95 / 96", "intent_fits_offline_review", "every entry gate is clear", "just asked \u00b7 fits review"], ["96 / 96", "equity_mark_observed", "every entry gate is clear", "last answer \u00b7 fits review"]];
const SECTIONS = [["The account mode is read as retail hed", 1, 18], ["A deposit and then a withdrawal re-bas", 19, 33], ["An impaired notification path, then an", 34, 47], ["A netting reading disarms the week and", 48, 60], ["The process comes back after the day b", 61, 82], ["A restart inside the same proved day r", 83, 96]];
const TARGETS = [[0, "gates", "account mode unapproved"], [0, "deps", "terminal api \u00b7 unknown"], [11, "event-code", "day_start_snapshot_proved"], [15, "intent-badge", "just asked \u00b7 fits review"], [17, "intent-list", "no send path in this fixture"], [18, "capital-rows", "deposit\t$50.00\t$150.00\t$210.00\t$150.00"], [18, "capital-list", "Day start now\n$150.00"], [20, "capital-list", "Movements applied\n2"], [20, "capital-rows", "withdrawal\t$20.00\t$130.00\t$190.00\t$130.00"], [23, "event-code", "capital_would_empty_the_day"], [23, "capital-list", "Movements refused\n1"], [25, "event-code", "capital_refused_clock"], [25, "proof-list", "Server clock\nunsound \u00b7 leapt forward"], [28, "meters", "drawdown floor $117.00"], [28, "latch-list", "Drawdown latch\nclear"], [29, "event-code", "cap_override_refused"], [29, "latch-list", "Refused cap overrides\n1"], [29, "latch-list", "Per-entry cap\n1% of day-start equity"], [30, "intent-list", "current quote needed"], [33, "event-code", "dependency_impaired"], [33, "deps", "notifications \u00b7 impaired"], [35, "intent-list", "dependencies impaired"], [36, "intent-list", "fits the offline review"], [37, "deps", "local disk \u00b7 unknown"], [39, "protect-list", "Impaired dependencies\nlocal disk"], [41, "protect-list", "Impaired dependencies\nnone"], [47, "event-code", "account_mode_refused"], [47, "protect-list", "Account mode\nnetting"], [49, "intent-list", "account mode unapproved"], [50, "intent-list", "fits the offline review"], [51, "protect-list", "Opposite-position permission\ndenied"], [52, "intent-list", "opposite-position permission unproved"], [53, "protect-list", "Account mode\nunknown"], [55, "event-code", "account_mode_approved"], [60, "proof-list", "Server clock\nunsound \u00b7 leapt forward"], [62, "event-code", "startup_across_unproved_day"], [62, "protect-list", "Last startup\nrestart \u00b7 not re-armed since"], [62, "protect-list", "Day start\nunproved \u00b7 missed midnight"], [63, "intent-list", "restart entry suppressed, day start unproved"], [64, "event-code", "snapshot_before_day_roll"], [67, "intent-list", "fits the offline review"], [70, "event-code", "day_rolled_latches_reset"], [70, "latch-list", "Observed day / latched day\n101 / 101"], [71, "event-code", "day_start_derived_not_proved"], [71, "protect-list", "unproved \u00b7 derived only"], [72, "intent-list", "day start unproved"], [76, "intent-list", "day start unproved"], [77, "event-code", "day_start_snapshot_proved"], [80, "event-code", "intent_armed"], [81, "protect-list", "Day start\nproved \u00b7 $100.00"], [82, "event-code", "startup_recovered_same_day"], [83, "intent-list", "restart entry suppressed"], [86, "protect-list", "restart \u00b7 re-armed since"], [88, "protect-list", "Last startup\nfresh install \u00b7 not re-armed since"], [89, "intent-list", "install entry suppressed"], [90, "intent-list", "no send path in this fixture"], [95, "capital-list", "Booked as profit or loss\nnever"], [95, "latch-list", "Day start equity\n$100.00"], [95, "proof-list", "Week status\ngates green no send path"], [95, "count-rows", "intents fit\t17"], [95, "count-rows", "intents refused\t15"], [95, "count-rows", "cap overrides refused\t1"], [95, "count-rows", "movements applied\t2"], [95, "count-rows", "movements refused\t2"], [95, "count-rows", "startups\t3"], [95, "count-rows", "entries suppressed\t6"], [95, "count-rows", "dependency faults\t2"], [95, "count-rows", "snapshots derived\t1"]];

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
      for (const id of IDS.filter(x => x !== 'event-code')) {
        const body = await text(id);
        assert.ok(!/(?:^|[\s(\u00b7|])[a-z]+_[a-z_]+(?:$|[\s)\u00b7|])/m.test(body),
                  `raw code leaked in #${id}: ${body}`);
        assert.ok(!/undefined|null|NaN|\[object/.test(body), `bad value in #${id}: ${body}`);
      }
    };
    const step = i => get('steps').getByRole('button').nth(i).click();
    const choose = i => get('cases').getByRole('button').nth(i).click();
    const capture = async name => {
      if (captures) await page.screenshot({path: path.join(captures, `${name}.png`), fullPage: true});
    };

    // ---- static chrome -------------------------------------------------------------------
    await inc('title', 'One synthetic week under imperfect conditions');
    await inc('section-count', `${SECTIONS.length} sections \u00b7 ${TABLE.length} observations`);
    await inc('hero-fit', '17');
    await inc('hero-refused', '15');
    assert.strictEqual(await get('cases').getByRole('button').count(), SECTIONS.length);
    assert.strictEqual(await get('steps').getByRole('button').count(), TABLE.length);
    assert.strictEqual(await get('jump').locator('option').count(), TABLE.length);
    await inc('gates-note', 'could not even be evaluated');
    await inc('event-note', 'The account mode is read as retail hedging');
    await inc('capital-list', 'never');

    // ---- every frame, against the reducer's own derived ground truth ----------------------
    await step(10);
    await inc('gates-note', 'No gate blocks a new entry review');
    await step(0);
    await inc('gates-note', 'shorter list');
    for (let i = 0; i < TABLE.length; i += 1) {
      await step(i);
      const [counter, code, gates, badge] = TABLE[i];
      assert.strictEqual((await text('counter')).trim(), counter, `counter at frame ${i}`);
      assert.strictEqual((await text('event-code')).trim(), code, `outcome at frame ${i}`);
      assert.strictEqual((await text('gates')).replace(/\n/g, ' | ').trim(), gates,
                         `gates at frame ${i}`);
      assert.strictEqual((await text('intent-badge')).trim(), badge, `badge at frame ${i}`);
      assert.ok((await text('arrival')).startsWith('T'), `arrival at frame ${i}`);
      if (i % 12 === 0) await clean();
    }

    // ---- targeted proofs ------------------------------------------------------------------
    for (const [index, id, want] of TARGETS) {
      await step(index);
      await inc(id, want);
    }
    await capture('protection-week-final');

    // ---- section navigation ---------------------------------------------------------------
    for (const [i, section] of SECTIONS.entries()) {
      await choose(i);
      assert.strictEqual((await text('counter')).trim(), `${section[1]} / ${TABLE.length}`);
      assert.strictEqual((await text('event-code')).trim(), TABLE[section[1] - 1][1]);
      await inc('event-note', section[0]);
      assert.strictEqual(await get('cases').getByRole('button').nth(i)
        .getAttribute('aria-pressed'), 'true');
    }
    await capture('protection-section-nav');

    // ---- pager, keyboard and jump select ---------------------------------------------------
    await choose(0);
    assert.strictEqual(await get('previous').isDisabled(), true);
    await get('next').click();
    assert.strictEqual((await text('counter')).trim(), `2 / ${TABLE.length}`);
    await page.keyboard.press('ArrowRight');
    assert.strictEqual((await text('counter')).trim(), `3 / ${TABLE.length}`);
    await page.keyboard.press('ArrowLeft');
    assert.strictEqual((await text('counter')).trim(), `2 / ${TABLE.length}`);
    await step(TABLE.length - 1);
    assert.strictEqual(await get('next').isDisabled(), true);
    await get('see-gates').click();
    assert.strictEqual((await text('event-code')).trim(), 'intent_refused');
    await inc('intent-list', 'no send path in this fixture');
    assert.strictEqual(await page.evaluate(() => document.activeElement.id), 'event-title');
    await clean();

    // ---- responsive sweep: three session cards collapse, nothing overflows -----------------
    for (const width of [320, 360, 390, 560, 690, 820, 1024, 1440]) {
      await page.setViewportSize({width, height: 900});
      for (const index of [0, 23, 33, 62, 95]) {
        if (width <= 690) await get('jump').selectOption(String(index));   // #steps hides there
        else await step(index);
        assert.strictEqual((await text('counter')).trim(), TABLE[index][0]);
        assert.strictEqual((await text('event-code')).trim(), TABLE[index][1]);
        await clean();
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1),
                  `frame ${index} overflows at ${width}px`);
      }
    }
    await page.setViewportSize({width: 390, height: 844});
    assert.ok(await get('steps').isHidden(), 'the step list should hide on a narrow viewport');
    await get('jump').selectOption('62');
    await inc('protect-list', 'unproved · missed midnight');
    await capture('protection-mobile-midnight');

    // ---- reload returns to the first observation with no persisted state --------------------
    await page.setViewportSize({width: 1440, height: 1000});
    await page.reload();
    await page.evaluate(() => document.fonts.ready);
    assert.strictEqual((await text('counter')).trim(), `1 / ${TABLE.length}`);
    assert.strictEqual((await text('event-code')).trim(), 'clock_reobserved');
    await inc('gates', 'account mode unapproved');

    // ---- the same file works inside a sandboxed iframe with scripts only --------------------
    const wrapper = path.join(os.tmpdir(), `protection-wrapper-${process.pid}.html`);
    const embedded = JSON.stringify(fs.readFileSync(file, 'utf8')).replace(/</g, '\\u003c');
    fs.writeFileSync(wrapper, `<!doctype html><meta charset="utf-8"><iframe sandbox="allow-scripts" ` +
      `style="width:100%;height:800px" title="Protection preview"></iframe>` +
      `<script>document.querySelector('iframe').srcdoc = ${embedded};<\/script>`);
    const wrapperUrl = pathToFileURL(wrapper).href;
    const host = await ctx.newPage();
    watch(host);
    await host.goto(wrapperUrl);
    const preview = host.frameLocator('iframe');
    await preview.getByRole('button', {name: 'See the week refused'}).click();
    assert.match(await preview.locator('#event-code').innerText(), /^intent_refused$/);
    assert.match(await preview.locator('#intent-list').innerText(),
                 /no send path in this fixture/);
    await preview.locator('#steps button').nth(62).click();
    assert.match(await preview.locator('#event-code').innerText(), /^startup_across_unproved_day$/);
    assert.match(await preview.locator('#protect-list').innerText(), /missed midnight/);
    await preview.locator('#steps button').nth(33).click();
    assert.match(await preview.locator('#event-code').innerText(), /^dependency_impaired$/);
    assert.match(await preview.locator('#deps').innerText(), /notifications \u00b7 impaired/);
    assert.match(await preview.locator('#gates').innerText(), /dependencies impaired/);
    fs.rmSync(wrapper);

    assert.deepEqual(errors, []);
    const external = requests.filter(r => r !== url && r !== wrapperUrl);
    assert.deepEqual(external, [], `Unexpected external requests: ${external.join(', ')}`);
    console.log(`Chromium: ${TABLE.length} observations, ${SECTIONS.length} sections, ` +
                'entry gates, protection state, dependency badges, capital ledger, session cards, ' +
                'latches, caps, proofs, counters, pager, keyboard, jump select, reload, ' +
                '320-1440px, sandboxed iframe, zero external requests.');
  } finally {
    await browser.close();
  }
}

check().then(() => process.exit(0), error => {
  console.error(error && error.message ? error.message : error);
  process.exit(1);
});
