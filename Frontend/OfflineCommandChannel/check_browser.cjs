// Exercise the delivered standalone command-channel file in Chromium with no server or network.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright-core');

const IDS = ['title', 'section-count', 'counter', 'arrival', 'status', 'event-title', 'event-note',
             'limits', 'limits-note', 'ladder', 'state-list', 'state-note', 'transport-list',
             'sinks', 'seq-list', 'seen-rows', 'receipt-badge', 'receipt-list', 'receipt-rows',
             'meters', 'count-rows', 'receipt-rows', 'hero-applied', 'hero-refused'];
// Per-frame ground truth captured from the reducer's own replay: counter, outcome, limits, badge.
const TABLE = [["1 / 72", "request_not_delivered_channel_closed", "recovery needs reconciliation | mailbox closed | heartbeat stale | caps cannot move", "no command at this step"], ["2 / 72", "channel_open", "recovery needs reconciliation | heartbeat stale | caps cannot move", "no command at this step"], ["3 / 72", "heartbeat_current", "recovery needs reconciliation | caps cannot move", "no command at this step"], ["4 / 72", "command_rejected", "recovery needs reconciliation | caps cannot move", "rejected \u00b7 #1"], ["5 / 72", "command_applied", "nothing standing against a tightening command | caps cannot move", "applied \u00b7 #1"], ["6 / 72", "command_applied", "nothing standing against a tightening command | caps cannot move", "applied \u00b7 #2"], ["7 / 72", "request_queued_for_signing", "nothing standing against a tightening command | caps cannot move", "no command at this step"], ["8 / 72", "command_applied", "nothing standing against a tightening command | caps cannot move", "applied \u00b7 #3"], ["9 / 72", "heartbeat_current", "nothing standing against a tightening command | caps cannot move", "no command at this step"], ["10 / 72", "command_applied", "nothing standing against a tightening command | caps cannot move", "applied \u00b7 #4"], ["11 / 72", "command_rejected", "nothing standing against a tightening command | caps cannot move", "rejected \u00b7 #4"], ["12 / 72", "command_rejected", "nothing standing against a tightening command | caps cannot move", "rejected \u00b7 #5"], ["13 / 72", "command_rejected", "nothing standing against a tightening command | caps cannot move", "rejected \u00b7 #5"], ["14 / 72", "command_applied", "nothing standing against a tightening command | caps cannot move", "applied \u00b7 #5"], ["15 / 72", "command_applied", "nothing standing against a tightening command | caps cannot move", "applied \u00b7 #7"], ["16 / 72", "command_rejected", "nothing standing against a tightening command | caps cannot move", "rejected \u00b7 #6"], ["17 / 72", "heartbeat_current", "nothing standing against a tightening command | caps cannot move", "no command at this step"], ["18 / 72", "command_rejected", "nothing standing against a tightening command | caps cannot move", "rejected \u00b7 #8"], ["19 / 72", "command_rejected", "nothing standing against a tightening command | caps cannot move", "rejected \u00b7 #8"], ["20 / 72", "command_rejected", "nothing standing against a tightening command | caps cannot move", "rejected \u00b7 #8"], ["21 / 72", "command_rejected", "nothing standing against a tightening command | caps cannot move", "rejected \u00b7 #8"], ["22 / 72", "command_rejected", "nothing standing against a tightening command | caps cannot move", "rejected \u00b7 #8"], ["23 / 72", "command_rejected", "nothing standing against a tightening command | caps cannot move", "rejected \u00b7 #8"], ["24 / 72", "command_rejected", "nothing standing against a tightening command | caps cannot move", "rejected \u00b7 #8"], ["25 / 72", "command_rejected", "nothing standing against a tightening command | caps cannot move", "rejected \u00b7 #8"], ["26 / 72", "command_rejected", "nothing standing against a tightening command | caps cannot move", "rejected \u00b7 #8"], ["27 / 72", "command_rejected", "nothing standing against a tightening command | caps cannot move", "rejected \u00b7 #8"], ["28 / 72", "command_applied", "nothing standing against a tightening command | caps cannot move", "applied \u00b7 #8"], ["29 / 72", "sink_unavailable", "nothing standing against a tightening command | caps cannot move", "no command at this step"], ["30 / 72", "sink_unavailable", "nothing standing against a tightening command | caps cannot move", "no command at this step"], ["31 / 72", "sink_unavailable", "nothing standing against a tightening command | caps cannot move", "no command at this step"], ["32 / 72", "heartbeat_current", "nothing standing against a tightening command | caps cannot move", "no command at this step"], ["33 / 72", "command_applied", "nothing standing against a tightening command | caps cannot move", "applied \u00b7 #9"], ["34 / 72", "channel_unavailable", "mailbox closed | caps cannot move", "no command at this step"], ["35 / 72", "request_not_delivered_channel_closed", "mailbox closed | caps cannot move", "no command at this step"], ["36 / 72", "command_rejected", "mailbox closed | caps cannot move", "rejected \u00b7 #10"], ["37 / 72", "channel_degraded", "mailbox degraded | caps cannot move", "no command at this step"], ["38 / 72", "heartbeat_current", "mailbox degraded | caps cannot move", "no command at this step"], ["39 / 72", "command_rejected", "mailbox degraded | caps cannot move", "rejected \u00b7 #10"], ["40 / 72", "command_applied", "mailbox degraded | caps cannot move", "applied \u00b7 #10"], ["41 / 72", "channel_open", "nothing standing against a tightening command | caps cannot move", "no command at this step"], ["42 / 72", "sink_restored", "nothing standing against a tightening command | caps cannot move", "no command at this step"], ["43 / 72", "sink_restored", "nothing standing against a tightening command | caps cannot move", "no command at this step"], ["44 / 72", "sink_restored", "nothing standing against a tightening command | caps cannot move", "no command at this step"], ["45 / 72", "heartbeat_stale", "heartbeat stale | caps cannot move", "no command at this step"], ["46 / 72", "command_rejected", "heartbeat stale | caps cannot move", "rejected \u00b7 #11"], ["47 / 72", "heartbeat_current", "nothing standing against a tightening command | caps cannot move", "no command at this step"], ["48 / 72", "command_applied", "nothing standing against a tightening command | caps cannot move", "applied \u00b7 #11"], ["49 / 72", "heartbeat_current", "nothing standing against a tightening command | caps cannot move", "no command at this step"], ["50 / 72", "command_applied", "emergency stop latched | caps cannot move", "applied \u00b7 #12"], ["51 / 72", "command_rejected", "emergency stop latched | caps cannot move", "rejected \u00b7 #13"], ["52 / 72", "command_rejected", "emergency stop latched | caps cannot move", "rejected \u00b7 #13"], ["53 / 72", "command_applied", "nothing standing against a tightening command | caps cannot move", "applied \u00b7 #13"], ["54 / 72", "command_pending", "switch pending: reconcile first | caps cannot move", "pending \u00b7 #14"], ["55 / 72", "command_rejected", "switch pending: reconcile first | caps cannot move", "rejected \u00b7 #15"], ["56 / 72", "command_rejected", "switch pending: reconcile first | caps cannot move", "rejected \u00b7 #15"], ["57 / 72", "switch_confirmed_not_armed", "nothing standing against a tightening command | caps cannot move", "no command at this step"], ["58 / 72", "command_applied", "nothing standing against a tightening command | caps cannot move", "applied \u00b7 #15"], ["59 / 72", "command_pending", "switch pending: reconcile first | caps cannot move", "pending \u00b7 #16"], ["60 / 72", "switch_denied_still_pending_cancelled", "nothing standing against a tightening command | caps cannot move", "no command at this step"], ["61 / 72", "heartbeat_current", "nothing standing against a tightening command | caps cannot move", "no command at this step"], ["62 / 72", "restart_new_arming_context", "recovery needs reconciliation | mailbox closed | heartbeat stale | caps cannot move", "no command at this step"], ["63 / 72", "channel_unavailable", "recovery needs reconciliation | mailbox closed | heartbeat stale | caps cannot move", "no command at this step"], ["64 / 72", "heartbeat_current", "recovery needs reconciliation | mailbox closed | caps cannot move", "no command at this step"], ["65 / 72", "command_rejected", "recovery needs reconciliation | mailbox closed | caps cannot move", "rejected \u00b7 #17"], ["66 / 72", "command_rejected", "recovery needs reconciliation | mailbox closed | caps cannot move", "rejected \u00b7 #17"], ["67 / 72", "channel_open", "recovery needs reconciliation | caps cannot move", "no command at this step"], ["68 / 72", "command_rejected", "recovery needs reconciliation | caps cannot move", "rejected \u00b7 #17"], ["69 / 72", "command_applied", "nothing standing against a tightening command | caps cannot move", "applied \u00b7 #17"], ["70 / 72", "command_applied", "nothing standing against a tightening command | caps cannot move", "applied \u00b7 #18"], ["71 / 72", "request_queued_for_signing", "nothing standing against a tightening command | caps cannot move", "no command at this step"], ["72 / 72", "command_applied", "nothing standing against a tightening command | caps cannot move", "applied \u00b7 #19"]];
const SECTIONS = [["A fresh arming context starts in recov", 1, 8], ["A replayed sequence number and a late ", 9, 16], ["A wrong signature, a reused nonce, ano", 17, 28], ["Every alert sink can go down at once a", 29, 48], ["An emergency stop needs no fresh autho", 49, 61], ["A restart drops authorisation, closes ", 62, 72]];
const TARGETS = [[0, "limits", "recovery needs reconciliation"], [0, "limits", "mailbox closed"], [0, "limits", "heartbeat stale"], [0, "limits", "caps cannot move"], [0, "state-list", "Requested state\narmed"], [0, "state-list", "Request matches acknowledgement\nno"], [0, "transport-list", "Review status\nblocked"], [0, "transport-list", "Heartbeat age\nnever proved"], [0, "receipt-badge", "no command at this step"], [0, "receipt-rows", "no receipt yet"], [0, "seen-rows", "none consumed yet"], [1, "transport-list", "Mailbox\nopen"], [2, "transport-list", "Heartbeat fresh\nyes"], [3, "receipt-list", "Reason\nrecovery needs reconciliation"], [3, "receipt-list", "Needs fresh authorisation\nyes"], [3, "seq-list", "Last accepted number\nnone yet"], [4, "ladder", "DISARMED \u00b7 ACKNOWLEDGED \u00b7 REQUESTED"], [4, "seq-list", "Numbers consumed\n1"], [5, "ladder", "ARMED \u00b7 ACKNOWLEDGED \u00b7 REQUESTED"], [6, "event-code", "request_queued_for_signing"], [6, "state-list", "Last operator request\nshadow"], [6, "state-list", "Requested state\nshadow"], [6, "state-list", "Request matches acknowledgement\nno"], [7, "receipt-list", "state tightened to shadow"], [9, "receipt-list", "state tightened to managing only"], [10, "receipt-list", "sequence number replayed"], [10, "seq-list", "Replays refused\n1"], [10, "seq-list", "Last accepted number\n#4"], [11, "receipt-list", "older than 5s"], [12, "receipt-list", "issued in the future"], [13, "receipt-list", "state relaxed to shadow"], [14, "seq-list", "Gaps counted\n1"], [14, "seq-list", "Last accepted number\n#7"], [14, "seen-rows", "#7\tn00000007"], [15, "receipt-list", "sequence number out of order"], [15, "seq-list", "Out of order refused\n1"], [17, "receipt-list", "signature does not match"], [18, "receipt-list", "symbol not in scope"], [19, "receipt-list", "switch names no symbol"], [20, "receipt-list", "caps cannot move"], [21, "receipt-list", "caps cannot move"], [22, "receipt-list", "another account"], [23, "receipt-list", "another environment"], [24, "receipt-list", "schema or version not supported"], [26, "receipt-list", "superseded arming context"], [27, "seq-list", "Last accepted number\n#8"], [28, "sinks", "dashboard \u00b7 down"], [30, "sinks", "terminal push \u00b7 down"], [30, "limits", "nothing standing against a tightening command"], [32, "receipt-badge", "applied \u00b7 #9"], [33, "limits", "mailbox closed"], [34, "event-code", "request_not_delivered_channel_closed"], [35, "receipt-list", "mailbox closed"], [35, "receipt-list", "Acknowledged afterwards\nmanaging only"], [36, "limits", "mailbox degraded"], [38, "receipt-list", "mailbox degraded"], [39, "receipt-list", "state tightened to disarmed"], [41, "sinks", "dashboard \u00b7 up"], [43, "sinks", "terminal push \u00b7 up"], [44, "limits", "heartbeat stale"], [44, "transport-list", "Heartbeat fresh\nno"], [45, "receipt-list", "heartbeat stale"], [45, "receipt-list", "Allowed under an emergency latch\nno"], [47, "ladder", "ARMED \u00b7 ACKNOWLEDGED \u00b7 REQUESTED"], [49, "limits", "emergency stop latched"], [49, "ladder", "EMERGENCY \u00b7 ACKNOWLEDGED \u00b7 REQUESTED"], [50, "receipt-list", "emergency stop latched"], [51, "receipt-list", "fresh authorisation required"], [52, "receipt-list", "state relaxed to disarmed"], [53, "receipt-badge", "pending \u00b7 #14"], [53, "receipt-list", "switch awaiting reconciliation"], [53, "receipt-list", "Acknowledged afterwards\nswitch pending"], [53, "ladder", "SWITCH PENDING \u00b7 BTCUSD"], [53, "state-list", "Pending switches\n1"], [53, "state-list", "Request matches acknowledgement\nno"], [53, "state-list", "Last applied state\ndisarmed"], [53, "limits", "switch pending: reconcile first"], [54, "receipt-list", "switch pending: reconcile first"], [55, "receipt-list", "close position"], [56, "event-code", "switch_confirmed_not_armed"], [56, "state-list", "Acknowledged state\ndisarmed"], [56, "state-list", "Pending switches\n0"], [57, "ladder", "ARMED \u00b7 ACKNOWLEDGED \u00b7 REQUESTED"], [58, "ladder", "SWITCH PENDING \u00b7 ETHUSD"], [58, "state-list", "Last applied state\narmed"], [59, "event-code", "switch_denied_still_pending_cancelled"], [59, "state-list", "Requested state\narmed"], [59, "state-list", "Acknowledged state\ndisarmed"], [60, "transport-list", "Heartbeat age\n0s of 10s"], [61, "state-list", "Arming context\n2"], [61, "limits", "mailbox closed"], [61, "transport-list", "Heartbeat age\nnever proved"], [61, "ladder", "RECOVERY \u00b7 ACKNOWLEDGED \u00b7 REQUESTED"], [62, "event-code", "channel_unavailable"], [64, "receipt-list", "superseded arming context"], [67, "receipt-list", "recovery needs reconciliation"], [68, "seq-list", "Last accepted number\n#17"], [69, "ladder", "ARMED \u00b7 ACKNOWLEDGED \u00b7 REQUESTED"], [70, "state-list", "Requested state\ndisarmed"], [71, "receipt-list", "no state change"], [71, "seq-list", "Numbers consumed\n18"], [71, "seen-rows", "#19\tn00000019"], [71, "state-list", "Request matches acknowledgement\nno"], [71, "transport-list", "Review status\nchannel ready no send path"], [71, "meters", "Applied"], [71, "count-rows", "applied\t16"], [71, "count-rows", "rejected\t25"], [71, "count-rows", "pending\t2"], [71, "count-rows", "replays\t1"], [71, "count-rows", "out of order\t1"], [71, "count-rows", "unauthenticated\t1"], [71, "count-rows", "expired\t2"], [71, "count-rows", "scope refused\t7"], [71, "count-rows", "limits refused\t13"], [71, "count-rows", "restarts\t1"], [71, "count-rows", "gaps\t1"], [71, "count-rows", "emergency stops\t1"], [71, "count-rows", "switches confirmed\t1"], [71, "count-rows", "switches denied\t1"], [71, "count-rows", "sink faults\t3"], [71, "count-rows", "channel faults\t3"], [71, "count-rows", "requests\t4"], [71, "count-rows", "commands\t43"]];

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
      for (const id of IDS) {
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
    await inc('title', 'One synthetic week of signed control commands');
    await inc('section-count', `${SECTIONS.length} sections \u00b7 ${TABLE.length} observations`);
    await inc('hero-applied', '16');
    await inc('hero-refused', '25');
    assert.strictEqual(await get('cases').getByRole('button').count(), SECTIONS.length);
    assert.strictEqual(await get('steps').getByRole('button').count(), TABLE.length);
    assert.strictEqual(await get('jump').locator('option').count(), TABLE.length);
    await inc('limits-note', 'before its signature is even checked');
    await inc('event-note', 'A fresh arming context starts in recovery');
    await inc('state-note', 'a click can never be mistaken for an applied command');
    await step(4);
    await inc('state-note', 'an operator click on its own never produces it');

    // ---- every frame, against the reducer's own derived ground truth ----------------------
    await step(47);
    await inc('limits-note', 'Nothing stands against a tightening command');
    await step(0);
    await inc('limits-note', 'No cap can be moved by any command at any step');
    for (let i = 0; i < TABLE.length; i += 1) {
      await step(i);
      const [counter, code, limits, badge] = TABLE[i];
      assert.strictEqual((await text('counter')).trim(), counter, `counter at frame ${i}`);
      assert.strictEqual((await text('event-code')).trim(), code, `outcome at frame ${i}`);
      assert.strictEqual((await text('limits')).replace(/\n/g, ' | ').trim(), limits,
                         `standing refusals at frame ${i}`);
      assert.strictEqual((await text('receipt-badge')).trim(), badge, `badge at frame ${i}`);
      assert.ok((await text('arrival')).startsWith('T'), `arrival at frame ${i}`);
      if (i % 9 === 0) await clean();
    }
    await clean();

    // ---- targeted proofs ------------------------------------------------------------------
    for (const [index, id, want] of TARGETS) {
      await step(index);
      await inc(id, want);
    }
    await capture('channel-week-final');

    // ---- section navigation ---------------------------------------------------------------
    for (const [i, section] of SECTIONS.entries()) {
      await choose(i);
      assert.strictEqual((await text('counter')).trim(), `${section[1]} / ${TABLE.length}`);
      assert.strictEqual((await text('event-code')).trim(), TABLE[section[1] - 1][1]);
      await inc('event-note', section[0]);
      assert.strictEqual(await get('cases').getByRole('button').nth(i)
        .getAttribute('aria-pressed'), 'true');
    }
    await capture('channel-section-nav');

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
    await get('see-limits').click();
    assert.strictEqual((await text('event-code')).trim(), 'command_rejected');
    await inc('receipt-list', 'recovery needs reconciliation');
    assert.strictEqual(await page.evaluate(() => document.activeElement.id), 'event-title');
    await clean();

    // ---- responsive sweep: the meters and ladder collapse, nothing overflows ---------------
    for (const width of [320, 360, 390, 560, 690, 820, 1024, 1440]) {
      await page.setViewportSize({width, height: 900});
      for (const index of [0, 17, 33, 53, 71]) {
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
    await get('jump').selectOption('53');
    await inc('ladder', 'SWITCH PENDING \u00b7 BTCUSD');
    await capture('channel-mobile-switch-pending');

    // ---- reload returns to the first observation with no persisted state --------------------
    await page.setViewportSize({width: 1440, height: 1000});
    await page.reload();
    await page.evaluate(() => document.fonts.ready);
    assert.strictEqual((await text('counter')).trim(), `1 / ${TABLE.length}`);
    assert.strictEqual((await text('event-code')).trim(), 'request_not_delivered_channel_closed');
    await inc('limits', 'mailbox closed');

    // ---- the same file works inside a sandboxed iframe with scripts only --------------------
    const wrapper = path.join(os.tmpdir(), `channel-wrapper-${process.pid}.html`);
    const embedded = JSON.stringify(fs.readFileSync(file, 'utf8')).replace(/</g, '\\u003c');
    fs.writeFileSync(wrapper, `<!doctype html><meta charset="utf-8"><iframe sandbox="allow-scripts" ` +
      `style="width:100%;height:800px" title="Channel preview"></iframe>` +
      `<script>document.querySelector('iframe').srcdoc = ${embedded};<\/script>`);
    const wrapperUrl = pathToFileURL(wrapper).href;
    const host = await ctx.newPage();
    watch(host);
    await host.goto(wrapperUrl);
    const preview = host.frameLocator('iframe');
    await preview.getByRole('button', {name: 'See the week refused'}).click();
    assert.match(await preview.locator('#event-code').innerText(), /^command_rejected$/);
    assert.match(await preview.locator('#receipt-list').innerText(),
                 /recovery needs reconciliation/);
    await preview.locator('#steps button').nth(53).click();
    assert.match(await preview.locator('#event-code').innerText(), /^command_pending$/);
    assert.match(await preview.locator('#ladder').innerText(), /SWITCH PENDING \u00b7 BTCUSD/);
    await preview.locator('#steps button').nth(61).click();
    assert.match(await preview.locator('#event-code').innerText(), /^restart_new_arming_context$/);
    assert.match(await preview.locator('#state-list').innerText(), /Arming context\n2/);
    await preview.locator('#steps button').nth(22).click();
    assert.match(await preview.locator('#receipt-list').innerText(), /another account/);
    assert.match(await preview.locator('#limits').innerText(), /caps cannot move/);
    fs.rmSync(wrapper);

    assert.deepEqual(errors, []);
    const external = requests.filter(r => r !== url && r !== wrapperUrl);
    assert.deepEqual(external, [], `Unexpected external requests: ${external.join(', ')}`);
    console.log(`Chromium: ${TABLE.length} observations, ${SECTIONS.length} sections, ` +
                'standing refusals, state ladder, requested vs acknowledged, transport and sinks, ' +
                'sequence and nonces, receipts, counters, pager, keyboard, jump select, reload, ' +
                '320-1440px, sandboxed iframe, zero external requests.');
  } finally {
    await browser.close();
  }
}

check().then(() => process.exit(0), error => {
  console.error(error && error.message ? error.message : error);
  process.exit(1);
});
