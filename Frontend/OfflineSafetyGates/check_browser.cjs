// Exercise the delivered standalone safety-gate file in Chromium with no server or network.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright-core');

const IDS = ['title', 'section-count', 'counter', 'arrival', 'status', 'event-title', 'event-note',
             'event-code', 'gates', 'gates-note', 'intent-badge', 'intent-list', 'sessions',
             'meters', 'latch-list', 'proof-list', 'count-rows', 'hero-fit', 'hero-refused'];
// Per-frame ground truth captured from the reducer's own replay: counter, outcome, gates, badge.
const TABLE = [["1 / 112", "clock_reobserved", "arming permission absent | config missing | audit missing for day", "none yet"], ["2 / 112", "permission_observed", "config missing | audit missing for day", "none yet"], ["3 / 112", "config_verified", "audit missing for day", "none yet"], ["4 / 112", "audit_observed", "every entry gate is clear", "none yet"], ["5 / 112", "intent_refused", "every entry gate is clear", "just asked \u00b7 refused"], ["6 / 112", "feed_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["7 / 112", "feed_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["8 / 112", "feed_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["9 / 112", "equity_mark_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["10 / 112", "quote_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["11 / 112", "intent_fits_offline_review", "every entry gate is clear", "just asked \u00b7 fits review"], ["12 / 112", "intent_armed", "every entry gate is clear", "just asked \u00b7 fits review"], ["13 / 112", "intensity_observed", "every entry gate is clear", "last answer \u00b7 fits review"], ["14 / 112", "intent_refused", "every entry gate is clear", "just asked \u00b7 refused"], ["15 / 112", "quote_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["16 / 112", "quote_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["17 / 112", "intent_fits_offline_review", "every entry gate is clear", "just asked \u00b7 fits review"], ["18 / 112", "clock_unsound", "clock unsound", "last answer \u00b7 fits review"], ["19 / 112", "clock_resynced", "audit missing for day", "last answer \u00b7 fits review"], ["20 / 112", "audit_observed", "every entry gate is clear", "last answer \u00b7 fits review"], ["21 / 112", "day_rolled_latches_reset", "every entry gate is clear", "last answer \u00b7 fits review"], ["22 / 112", "permission_observed", "every entry gate is clear", "last answer \u00b7 fits review"], ["23 / 112", "feed_observed", "every entry gate is clear", "last answer \u00b7 fits review"], ["24 / 112", "quote_observed", "every entry gate is clear", "last answer \u00b7 fits review"], ["25 / 112", "equity_mark_observed", "every entry gate is clear", "last answer \u00b7 fits review"], ["26 / 112", "intent_armed", "every entry gate is clear", "just asked \u00b7 fits review"], ["27 / 112", "feed_disagrees_with_table", "every entry gate is clear", "last answer \u00b7 fits review"], ["28 / 112", "quote_observed", "every entry gate is clear", "last answer \u00b7 fits review"], ["29 / 112", "intent_refused", "every entry gate is clear", "just asked \u00b7 refused"], ["30 / 112", "intent_fits_offline_review", "every entry gate is clear", "just asked \u00b7 fits review"], ["31 / 112", "clock_observed", "every entry gate is clear", "last answer \u00b7 fits review"], ["32 / 112", "feed_disagrees_with_table", "every entry gate is clear", "last answer \u00b7 fits review"], ["33 / 112", "quote_refused_session", "every entry gate is clear", "last answer \u00b7 fits review"], ["34 / 112", "intent_refused", "every entry gate is clear", "just asked \u00b7 refused"], ["35 / 112", "clock_unsound", "clock unsound", "last answer \u00b7 refused"], ["36 / 112", "clock_resynced", "audit missing for day", "last answer \u00b7 refused"], ["37 / 112", "audit_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["38 / 112", "day_rolled_latches_reset", "every entry gate is clear", "last answer \u00b7 refused"], ["39 / 112", "permission_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["40 / 112", "feed_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["41 / 112", "quote_refused_session", "every entry gate is clear", "last answer \u00b7 refused"], ["42 / 112", "feed_disagrees_with_table", "every entry gate is clear", "last answer \u00b7 refused"], ["43 / 112", "feed_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["44 / 112", "quote_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["45 / 112", "intent_fits_offline_review", "every entry gate is clear", "just asked \u00b7 fits review"], ["46 / 112", "intent_refused", "every entry gate is clear", "just asked \u00b7 refused"], ["47 / 112", "intent_refused", "every entry gate is clear", "just asked \u00b7 refused"], ["48 / 112", "equity_mark_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["49 / 112", "equity_mark_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["50 / 112", "daily_drawdown_latched", "daily drawdown latched", "last answer \u00b7 refused"], ["51 / 112", "quote_observed", "daily drawdown latched", "last answer \u00b7 refused"], ["52 / 112", "intent_refused", "daily drawdown latched", "just asked \u00b7 refused"], ["53 / 112", "quote_observed", "daily drawdown latched", "last answer \u00b7 refused"], ["54 / 112", "intent_fits_offline_review", "daily drawdown latched", "just asked \u00b7 fits review"], ["55 / 112", "daily_target_latched", "daily drawdown latched | daily target latched", "last answer \u00b7 fits review"], ["56 / 112", "equity_mark_observed", "daily drawdown latched | daily target latched", "last answer \u00b7 fits review"], ["57 / 112", "quote_observed", "daily drawdown latched | daily target latched", "last answer \u00b7 fits review"], ["58 / 112", "intent_refused", "daily drawdown latched | daily target latched", "just asked \u00b7 refused"], ["59 / 112", "clock_unsound", "clock unsound | daily drawdown latched | daily target latched", "last answer \u00b7 refused"], ["60 / 112", "feed_observed", "clock unsound | daily drawdown latched | daily target latched", "last answer \u00b7 refused"], ["61 / 112", "quote_refused_clock", "clock unsound | daily drawdown latched | daily target latched", "last answer \u00b7 refused"], ["62 / 112", "backup_refused_clock", "clock unsound | daily drawdown latched | daily target latched", "last answer \u00b7 refused"], ["63 / 112", "intent_refused", "clock unsound | daily drawdown latched | daily target latched", "just asked \u00b7 refused"], ["64 / 112", "intent_refused", "clock unsound | daily drawdown latched | daily target latched", "just asked \u00b7 refused"], ["65 / 112", "day_boundary_not_reached", "clock unsound | daily drawdown latched | daily target latched", "last answer \u00b7 refused"], ["66 / 112", "clock_resynced", "audit missing for day | daily drawdown latched | daily target latched", "last answer \u00b7 refused"], ["67 / 112", "audit_observed", "daily drawdown latched | daily target latched", "last answer \u00b7 refused"], ["68 / 112", "day_rolled_latches_reset", "every entry gate is clear", "last answer \u00b7 refused"], ["69 / 112", "permission_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["70 / 112", "daily_state_backed_up", "every entry gate is clear", "last answer \u00b7 refused"], ["71 / 112", "restore_digest_mismatch", "every entry gate is clear", "last answer \u00b7 refused"], ["72 / 112", "restore_without_backup", "every entry gate is clear", "last answer \u00b7 refused"], ["73 / 112", "daily_state_restored", "every entry gate is clear", "last answer \u00b7 refused"], ["74 / 112", "clock_unsound", "clock unsound", "last answer \u00b7 refused"], ["75 / 112", "clock_resynced", "audit missing for day", "last answer \u00b7 refused"], ["76 / 112", "audit_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["77 / 112", "day_rolled_latches_reset", "every entry gate is clear", "last answer \u00b7 refused"], ["78 / 112", "permission_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["79 / 112", "config_verified", "every entry gate is clear", "last answer \u00b7 refused"], ["80 / 112", "feed_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["81 / 112", "intent_refused", "every entry gate is clear", "just asked \u00b7 refused"], ["82 / 112", "quote_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["83 / 112", "intent_fits_offline_review", "every entry gate is clear", "just asked \u00b7 fits review"], ["84 / 112", "intent_armed", "every entry gate is clear", "just asked \u00b7 fits review"], ["85 / 112", "permission_revoked_disarmed", "arming permission revoked", "last answer \u00b7 fits review"], ["86 / 112", "quote_observed", "arming permission revoked", "last answer \u00b7 fits review"], ["87 / 112", "intent_refused", "arming permission revoked", "just asked \u00b7 refused"], ["88 / 112", "permission_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["89 / 112", "config_duplicate_key", "config duplicate key", "last answer \u00b7 refused"], ["90 / 112", "quote_observed", "config duplicate key", "last answer \u00b7 refused"], ["91 / 112", "intent_refused", "config duplicate key", "just asked \u00b7 refused"], ["92 / 112", "config_keys_missing", "config keys missing", "last answer \u00b7 refused"], ["93 / 112", "quote_observed", "config keys missing", "last answer \u00b7 refused"], ["94 / 112", "intent_refused", "config keys missing", "just asked \u00b7 refused"], ["95 / 112", "config_hash_mismatch", "config hash mismatch", "last answer \u00b7 refused"], ["96 / 112", "quote_observed", "config hash mismatch", "last answer \u00b7 refused"], ["97 / 112", "intent_refused", "config hash mismatch", "just asked \u00b7 refused"], ["98 / 112", "config_verified", "every entry gate is clear", "last answer \u00b7 refused"], ["99 / 112", "cap_override_refused", "every entry gate is clear", "last answer \u00b7 refused"], ["100 / 112", "quote_observed", "every entry gate is clear", "last answer \u00b7 refused"], ["101 / 112", "intent_fits_offline_review", "every entry gate is clear", "just asked \u00b7 fits review"], ["102 / 112", "equity_mark_observed", "every entry gate is clear", "last answer \u00b7 fits review"], ["103 / 112", "clock_unsound", "clock unsound", "last answer \u00b7 fits review"], ["104 / 112", "clock_resynced", "audit missing for day", "last answer \u00b7 fits review"], ["105 / 112", "day_roll_needs_sound_clock_and_audit", "audit missing for day", "last answer \u00b7 fits review"], ["106 / 112", "intent_refused", "audit missing for day", "just asked \u00b7 refused"], ["107 / 112", "intent_refused", "audit missing for day", "just asked \u00b7 refused"], ["108 / 112", "intent_refused", "audit missing for day", "just asked \u00b7 refused"], ["109 / 112", "feed_observed", "audit missing for day", "last answer \u00b7 refused"], ["110 / 112", "quote_observed", "audit missing for day", "last answer \u00b7 refused"], ["111 / 112", "intent_fits_offline_review", "audit missing for day", "just asked \u00b7 fits review"], ["112 / 112", "intent_refused", "audit missing for day", "just asked \u00b7 refused"]];
const SECTIONS = [["The clock, the arming permission, the ", 1, 17], ["The terminal reports close-only while ", 18, 34], ["The table closes FX and gold and the t", 35, 58], ["The observed clock leaps, the week goe", 59, 73], ["The table and the feed agree again, bu", 74, 102], ["The week rolls into a new server day w", 103, 112]];
const TARGETS = [[4, "intent-list", "session evidence stale, current quote needed"], [10, "intent-badge", "just asked \u00b7 fits review"], [13, "intent-list", "no send path in this fixture"], [17, "proof-list", "Server clock\nunsound \u00b7 leapt forward"], [18, "proof-list", "Clock faults seen\n1"], [34, "proof-list", "Server clock\nunsound \u00b7 leapt forward"], [20, "latch-list", "Observed day / latched day\n102 / 102"], [26, "sessions", "feed disagrees with table"], [29, "intent-list", "fits the offline review"], [33, "intent-list", "maintenance, current quote needed"], [40, "event-code", "quote_refused_session"], [45, "intent-list", "session closed, feed disagrees with table, current quote needed"], [49, "meters", "drawdown floor $135.00"], [49, "latch-list", "Drawdown latch\nlatched"], [51, "intent-list", "daily drawdown latched"], [53, "intent-list", "fits the offline review"], [54, "meters", "reached and latched"], [57, "intent-list", "daily drawdown latched, daily target latched"], [61, "event-code", "backup_refused_clock"], [62, "intent-list", "clock unsound, daily drawdown latched, daily target latched"], [64, "event-code", "day_boundary_not_reached"], [67, "latch-list", "Drawdown latch\nclear"], [70, "event-code", "restore_digest_mismatch"], [71, "event-code", "restore_without_backup"], [72, "event-code", "daily_state_restored"], [80, "intent-list", "current quote needed"], [84, "event-code", "permission_revoked_disarmed"], [86, "intent-list", "arming permission revoked"], [90, "proof-list", "Config bundle\nrefused \u00b7 duplicate key"], [93, "proof-list", "Config bundle\nrefused \u00b7 keys missing"], [96, "proof-list", "Config bundle\nrefused \u00b7 hash mismatch"], [98, "event-code", "cap_override_refused"], [100, "intent-list", "fits the offline review"], [100, "latch-list", "Refused cap overrides\n1"], [104, "event-code", "day_roll_needs_sound_clock_and_audit"], [104, "latch-list", "106 / 105"], [105, "intent-list", "audit missing for day, current quote needed"], [110, "intent-list", "fits the offline review"], [111, "intent-list", "audit missing for day"], [111, "count-rows", "intents fit\t11"], [111, "count-rows", "intents refused\t19"], [111, "count-rows", "clock faults\t5"], [111, "count-rows", "restores refused\t2"], [111, "count-rows", "cap overrides refused\t1"], [111, "proof-list", "Week status\nblocked"]];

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
    await inc('title', 'One synthetic week of gates');
    await inc('section-count', `${SECTIONS.length} sections \u00b7 ${TABLE.length} observations`);
    await inc('hero-fit', '11');
    await inc('hero-refused', '19');
    assert.strictEqual(await get('cases').getByRole('button').count(), SECTIONS.length);
    assert.strictEqual(await get('steps').getByRole('button').count(), TABLE.length);
    assert.strictEqual(await get('jump').locator('option').count(), TABLE.length);
    await inc('gates-note', 'could not even be evaluated');
    await inc('event-note', 'The clock, the arming permission');

    // ---- every frame, against the reducer's own derived ground truth ----------------------
    await step(3);
    await inc('gates-note', 'no send path');
    for (let i = 0; i < TABLE.length; i += 1) {
      await step(i);
      const [counter, code, gates, badge] = TABLE[i];
      assert.strictEqual((await text('counter')).trim(), counter, `counter at frame ${i}`);
      assert.strictEqual((await text('event-code')).trim(), code, `outcome at frame ${i}`);
      assert.strictEqual((await text('gates')).replace(/\n/g, ' | ').trim(), gates,
                         `gates at frame ${i}`);
      assert.strictEqual((await text('intent-badge')).trim(), badge, `badge at frame ${i}`);
      assert.ok((await text('arrival')).startsWith('T'), `arrival at frame ${i}`);
      if (i % 16 === 0) await clean();
    }

    // ---- targeted proofs ------------------------------------------------------------------
    for (const [index, id, want] of TARGETS) {
      await step(index);
      await inc(id, want);
    }
    await capture('gates-week-final');

    // ---- section navigation ---------------------------------------------------------------
    for (const [i, section] of SECTIONS.entries()) {
      await choose(i);
      assert.strictEqual((await text('counter')).trim(), `${section[1]} / ${TABLE.length}`);
      assert.strictEqual((await text('event-code')).trim(), TABLE[section[1] - 1][1]);
      await inc('event-note', section[0]);
      assert.strictEqual(await get('cases').getByRole('button').nth(i)
        .getAttribute('aria-pressed'), 'true');
    }
    await capture('gates-section-nav');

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
    assert.strictEqual(await page.evaluate(() => document.activeElement.id), 'event-title');
    await clean();

    // ---- responsive sweep: three session cards collapse, nothing overflows -----------------
    for (const width of [320, 360, 390, 560, 690, 820, 1024, 1440]) {
      await page.setViewportSize({width, height: 900});
      for (const index of [0, 33, 51, 72, 111]) {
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
    await get('jump').selectOption('51');
    await inc('intent-list', 'daily drawdown latched');
    await capture('gates-mobile-latched');

    // ---- reload returns to the first observation with no persisted state --------------------
    await page.setViewportSize({width: 1440, height: 1000});
    await page.reload();
    await page.evaluate(() => document.fonts.ready);
    assert.strictEqual((await text('counter')).trim(), `1 / ${TABLE.length}`);
    assert.strictEqual((await text('event-code')).trim(), 'clock_reobserved');
    await inc('gates', 'arming permission absent');

    // ---- the same file works inside a sandboxed iframe with scripts only --------------------
    const wrapper = path.join(os.tmpdir(), `gates-wrapper-${process.pid}.html`);
    const embedded = JSON.stringify(fs.readFileSync(file, 'utf8')).replace(/</g, '\\u003c');
    fs.writeFileSync(wrapper, `<!doctype html><meta charset="utf-8"><iframe sandbox="allow-scripts" ` +
      `style="width:100%;height:800px" title="Gate preview"></iframe>` +
      `<script>document.querySelector('iframe').srcdoc = ${embedded};<\/script>`);
    const wrapperUrl = pathToFileURL(wrapper).href;
    const host = await ctx.newPage();
    watch(host);
    await host.goto(wrapperUrl);
    const preview = host.frameLocator('iframe');
    await preview.getByRole('button', {name: 'See the week refused'}).click();
    assert.match(await preview.locator('#event-code').innerText(), /^intent_refused$/);
    assert.match(await preview.locator('#intent-list').innerText(),
                 /session evidence stale, current quote needed/);
    await preview.locator('#steps button').nth(13).click();
    assert.match(await preview.locator('#event-code').innerText(), /^intent_refused$/);
    assert.match(await preview.locator('#intent-list').innerText(),
                 /no send path in this fixture/);
    assert.match(await preview.locator('#gates').innerText(), /no gate|entry gate/);
    fs.rmSync(wrapper);

    assert.deepEqual(errors, []);
    const external = requests.filter(r => r !== url && r !== wrapperUrl);
    assert.deepEqual(external, [], `Unexpected external requests: ${external.join(', ')}`);
    console.log(`Chromium: ${TABLE.length} observations, ${SECTIONS.length} sections, ` +
                'entry gates, session cards, latches, caps, proofs, counters, pager, keyboard, ' +
                'jump select, reload, 320-1440px, sandboxed iframe, zero external requests.');
  } finally {
    await browser.close();
  }
}

check().then(() => process.exit(0), error => {
  console.error(error && error.message ? error.message : error);
  process.exit(1);
});
