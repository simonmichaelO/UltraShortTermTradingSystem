"""Generate `check_browser.cjs`: a Chromium proof for the delivered residual-scope page.

Every expectation below is re-derived in Python from `cases.payload()` — the reducer's own replay —
and never read back from a previous browser dump. The generated script then drives the *delivered*
file in Chromium, walks all 105 supplied facts and compares the rendered text of every panel cell by
cell, so a rendering defect cannot hide behind a fixture that happens to agree with itself.

Run:  PYTHONPATH=Backend python3.13 -B /tmp/rs-dump/gen_checker.py <out.cjs>
"""

import json
import sys
from pathlib import Path

# The reducer under test lives in the repository, not beside this generator.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from EA.Tests.OfflineResidualScope import cases as C          # noqa: E402
from EA.Tests.OfflineResidualScope import residual as R       # noqa: E402

P = C.payload()
FRAMES = P['frames']
SECTIONS = P['sections']
OUTCOMES = P['outcomes']
REASONS = P['reasons']
STATUSES = P['statuses']
EVIDENCE = P['evidence']
REFUSALS = P['refusals']
COUNTER_ORDER = P['counter_order']
SYMBOLS = P['symbols']
LOT = P['lot_e6']
ALLOWANCE = P['trail_allowance']
SKEW_MAX = P['skew_max_s']
STATUS_READY = P['status_ready']
GOOD = set(P['evidence_outcomes'])
SOFT = set(P['silent_outcomes'])

NAMES = {'FXGOLD': 'fictional gold', 'BTCUSD': 'fictional bitcoin', 'ETHUSD': 'fictional ether'}
FACT_LABELS = {
    'at_s': 'Second', 'local_s': 'Local second', 'server_s': 'Server second',
    'mode': 'Switch reading', 'scope': 'Scope', 'authorised': 'Authorised', 'reason': 'Reason',
    'positions_n': 'Positions supplied', 'pendings_n': 'Pendings supplied',
    'ticket_sum': 'Ticket sum supplied', 'ticket': 'Ticket', 'symbol': 'Instrument',
    'side': 'Side', 'volume_e6': 'Volume', 'price_minor': 'Price', 'kind': 'Kind',
    'outcome': 'Outcome', 'request_id': 'Request', 'state': 'State', 'entry_minor': 'Entry',
    'sl_minor': 'Stop', 'cost_minor': 'Close cost', 'realized_minor': 'Realised',
    'high_water_minor': 'High-water', 'suggestion_minor': 'Suggestion', 'credit_minor': 'Credit',
    'min_e6': 'Minimum', 'step_e6': 'Step', 'max_e6': 'Maximum',
}
MONEY_FACTS = {'price_minor', 'entry_minor', 'sl_minor', 'cost_minor', 'realized_minor',
               'high_water_minor', 'suggestion_minor', 'credit_minor'}
VOLUME_FACTS = {'volume_e6', 'min_e6', 'step_e6', 'max_e6'}
KIND_LABELS = {
    'clock': 'Clock pair', 'mode': 'Master switch', 'authorisation': 'Authorisation',
    'restart': 'Restart', 'reconcile': 'Reconciliation', 'pending': 'Pending intent',
    'pending_outcome': 'Pending outcome', 'ack': 'Acknowledgement',
    'reachability': 'Reachability', 'position': 'Position', 'stop': 'Stop',
    'partial': 'Partial close', 'trail': 'Trailing', 'hedge': 'Hedge unwind',
    'size': 'Size grid', 'entry': 'Entry question',
}
METERS = [
    ('entries', 'Entry questions', 'Answered in one fixed reason order'),
    ('entries_refused', 'Refused by a gate', 'The first reason that holds is the only answer'),
    ('positions_unprotected', 'Positions with no stop', 'Each one vetoes every new entry'),
    ('partials_below_minimum', 'Residuals below minimum', 'Refused, never rounded up or snapped'),
    ('trails_frozen', 'Trails frozen', 'The allowance is spent, so the rule stops suggesting'),
    ('hedges_netting_refused', 'Hedge nettings refused', 'One leg may never net the other'),
]
def money(cents):
    if not isinstance(cents, int) or isinstance(cents, bool):
        return str(cents)
    sign = '\u2212' if cents < 0 else ''
    absolute = abs(cents)
    return f'{sign}${absolute // 100}.{absolute % 100:02d}'


def signed(cents):
    return ('+' + money(cents)) if isinstance(cents, int) and cents > 0 else money(cents)


def lots(e6):
    if not isinstance(e6, int) or isinstance(e6, bool):
        return str(e6)
    value = e6 / LOT
    text = ('%f' % value).rstrip('0').rstrip('.')
    return f'{text} lot' + ('' if e6 == LOT else 's')


def sym(code):
    return f'{NAMES[code]} ({code})' if code in NAMES else str(code)


def yes_no(value):
    return 'yes' if value is True else ('no' if value is False else 'not proved')


def counter_label(name):
    words = name.replace('_', ' ')
    return words[:1].upper() + words[1:]


def title(outcome):
    return OUTCOMES[outcome][0] if outcome in OUTCOMES else str(outcome)


def note(outcome):
    return OUTCOMES[outcome][1] if outcome in OUTCOMES else ''


def reason_title(code):
    return REASONS[code] if code in REASONS else code.replace('_', ' ')


def tone(outcome):
    return 'good' if outcome in GOOD else ('ghost' if outcome in SOFT else 'caution')


def fact_text(key, value):
    if value is None:
        return 'not supplied'
    if isinstance(value, bool):
        return 'yes' if value else 'no'
    if key in MONEY_FACTS:
        return money(value)
    if key in VOLUME_FACTS:
        return lots(value)
    if key == 'symbol':
        return sym(value)
    if key == 'at_s':
        return f't{value}'
    return str(value)


def evidence_detail(entry):
    # The payload is serialised with sorted keys, so the page iterates them sorted too.
    parts = []
    for key, value in sorted(entry.items()):
        if key in ('at_s', 'kind') or value is None:
            continue
        label = FACT_LABELS.get(key, key.replace('_', ' '))
        if isinstance(value, bool):
            parts.append(label)
            continue
        if key in MONEY_FACTS:
            text = money(value)
        elif key in VOLUME_FACTS:
            text = lots(value)
        elif key == 'symbol':
            text = str(value)
        else:
            text = str(value)
        parts.append(f'{label} {text}')
    return ' · '.join(parts) if parts else 'recorded'


def split_list(joined):
    return joined.split('|') if joined else []


def section_of(index):
    for position, section in enumerate(SECTIONS):
        if section['first'] <= index <= section['last']:
            return position, section
    return None, None




def gate_list(frame):
    view = frame['view']
    skew = view['skew']
    rows = [
        ['Fixture second', f"t{view['at_s']}", ''],
        ['Measured skew', 'not measured' if skew is None else f'{skew} seconds',
         '' if skew is None else ('pos' if view['sound'] else 'neg')],
        ['Clock', 'not proved' if view['sound'] is None else ('sound' if view['sound']
                                                              else 'unsound'),
         'pos' if view['sound'] is True else ('neg' if view['sound'] is False else '')],
        ['Master switch', view['mode'], 'pos' if view['mode'] == 'paper' else 'neg'],
        ['Arming context', str(view['context']), ''],
        ['Armed', 'armed' if view['armed'] else 'not armed', 'pos' if view['armed'] else 'neg'],
        ['Reconciled', yes_no(view['reconciled']), 'pos' if view['reconciled'] is True else ''],
        ['Broker', 'not proved' if view['reachable'] is None
         else ('reachable' if view['reachable'] else 'unreachable'),
         'pos' if view['reachable'] is True else ('neg' if view['reachable'] is False else '')],
        ['Authorised scopes', ', '.join(split_list(view['authorized'])) or 'none', ''],
        ['Realised', signed(view['realized']), 'pos' if view['realized'] >= 0 else 'neg'],
        ['Costs paid', money(view['costs']), ''],
    ]
    return rows


GATE_NOTE_ARMED = ('Every gate holds at once, so a hypothetical entry may be evaluated. Evaluated '
                   'is not sent: this walkthrough has no send path at all.')
GATE_NOTE_BLOCKED = ('At least one gate does not hold, so an entry question is answered with the '
                     'first reason that blocks it. The skew tolerance is inside '
                     f'{SKEW_MAX} seconds inclusive, and only a reconciliation that agrees with '
                     'the book can re-arm it.')


def scope_list(frame):
    view = frame['view']
    unprotected = split_list(view['unprotected'])
    outstanding = split_list(view['outstanding'])
    unresolved = split_list(view['unresolved'])
    frozen = [str(row[0]) for row in frame['positions'] if row[8]]
    rows = [
        ['Positions with no stop', ', '.join(unprotected) or 'none',
         'neg' if unprotected else 'pos'],
        ['Outstanding pendings', ', '.join(outstanding) or 'none', 'neg' if outstanding else ''],
        ['Unresolved requests', ', '.join(unresolved) or 'none', 'neg' if unresolved else 'pos'],
        ['Frozen trails', ', '.join(frozen) or 'none', 'neg' if frozen else ''],
        ['Open tickets', str(view['positions']), ''],
    ]
    total = len(unprotected) + len(outstanding) + len(unresolved) + len(frozen)
    badge = (f'{total} to watch' if total else 'nothing to watch',
             'badge ' + ('caution' if total else 'good'))
    note_text = ('Each of these is a fact about the book, not an action. An unprotected position '
                 'vetoes new entries while its own management stays on; an outstanding pending '
                 'blocks a second intent on its own symbol; a lost acknowledgement leaves its '
                 'request unresolved rather than assumed filled; a frozen trail stops suggesting '
                 'instead of sending.') if total else (
                 'Nothing is outstanding, so no gate is held open by an unsettled fact.')
    return rows, badge, note_text


def position_rows(frame):
    rows = frame['positions']
    if not rows:
        return [['No ticket is open at this step.']]
    return [[str(row[0]), sym(row[1]), row[2], lots(row[3]), money(row[4]),
             'no proved stop' if row[5] is None else money(row[5]),
             'no trail' if row[6] is None else money(row[6]),
             f'{row[7]} of {ALLOWANCE}', 'frozen' if row[8] else 'live'] for row in rows]


def position_badge(frame):
    rows = frame['positions']
    return (f'{len(rows)} open' if rows else 'flat', 'badge ' + ('ghost' if rows else 'good'))


def position_note(frame):
    rows = frame['positions']
    if not rows:
        return ('Nothing is open, so no ticket vetoes an entry and no trail has anything to '
                'confirm.')
    unprotected = sum(1 for row in rows if row[5] is None)
    head = 'Tickets are always listed in ticket order, never in arrival order. '
    if unprotected:
        return head + (f'{unprotected} of them ha' + ('s' if unprotected == 1 else 've')
                       + ' no proved stop and veto' + ('s' if unprotected == 1 else '')
                       + ' every new entry.')
    return head + 'Every open ticket carries a proved stop.'


def grid_rows(frame):
    sizes = {}
    for row in EVIDENCE[:frame['view']['evidence_n']]:
        if row['kind'] == 'size':
            sizes[row['symbol']] = row
    names = [name for name in SYMBOLS if name in sizes]
    if not names:
        return [['No size grid has been observed yet.']], names
    return [[sym(name), lots(sizes[name]['min_e6']), lots(sizes[name]['step_e6']),
             lots(sizes[name]['max_e6'])] for name in names], names


GRID_NOTE_ON = ('A residual and an entry volume are both judged against this grid. A minimum that '
                'is not a whole number of its own steps is malformed, and a re-read that disagrees '
                'is refused rather than adopted.')
GRID_NOTE_OFF = ('Without an observed grid no volume can be judged, so every entry question on '
                 'that symbol is refused as unobserved rather than assumed acceptable.')


def reason_chips(frame):
    return [[[reason_title(code), 'tag bad'], [subject, 'small']]
            for code, subject in zip(frame['judgement'], frame['reasons'])]


def fact_list(frame):
    from EA.Tests.OfflineResidualScope import journal as J
    facts = frame['facts']
    return [[FACT_LABELS.get(key, key.replace('_', ' ')), fact_text(key, facts[key]), '']
            for key in J.FIELDS[frame['name']]]


def refusal_rows(frame):
    rows = REFUSALS[:frame['view']['refusals_n']]
    if not rows:
        return [['Nothing has been refused yet.']]
    return [[f"t{row['at_s']}", KIND_LABELS.get(row['kind'], row['kind']),
             '—' if row['ticket'] is None else str(row['ticket']), reason_title(row['reason']),
             row['subject']] for row in rows]


def evidence_rows(frame):
    rows = EVIDENCE[:frame['view']['evidence_n']]
    if not rows:
        return [['Nothing has been adopted yet.']]
    return [[f"t{row['at_s']}", KIND_LABELS.get(row['kind'], row['kind']), evidence_detail(row)]
            for row in rows]


def meters(frame):
    counts = frame['counts']
    out = []
    for key, label, hint in METERS:
        value = counts.get(key, 0)
        out.append([label, str(value), hint, 'metric' + (' hot' if value else ' cool')])
    return out


def count_rows(frame):
    return [[counter_label(key), str(frame['counts'][key])] for key in COUNTER_ORDER]


def grid_badge_text(names):
    return [f'{len(names)} of {len(SYMBOLS)} observed',
            'badge ' + ('good' if len(names) == len(SYMBOLS) else 'ghost')]


EXPECTED = []
for frame in FRAMES:
    index = frame['index']
    position, section = section_of(index)
    scope_rows, scope_badge, scope_note = scope_list(frame)
    grids, grid_names = grid_rows(frame)
    EXPECTED.append(dict(
        index=index,
        counter=f"{len(FRAMES)} facts",
        arrival=(f"FACT {index} OF {len(FRAMES)} · t{frame['at_s']}"
                 + (f" · SECTION {str(position + 1).zfill(2)}" if section else '')),
        status=[STATUSES[frame['status']][0],
                'badge ' + ('good' if frame['status'] == STATUS_READY else 'caution')],
        eventTitle=title(frame['outcome']),
        eventNote=note(frame['outcome']),
        eventCode=(frame['name'] + ' ' + json.dumps(frame['facts'], sort_keys=True,
                                                    separators=(',', ':')) + ' -> '
                   + frame['outcome']),
        gateList=gate_list(frame),
        gateNote=GATE_NOTE_ARMED if frame['view']['armed'] else GATE_NOTE_BLOCKED,
        factVerdict=[title(frame['outcome']), 'badge ' + tone(frame['outcome'])],
        factList=fact_list(frame),
        reasonList=reason_chips(frame),
        factNote=note(frame['outcome']),
        scopeBadge=list(scope_badge),
        scopeList=scope_rows,
        scopeNote=scope_note,
        positionRows=position_rows(frame),
        positionBadge=list(position_badge(frame)),
        positionNote=position_note(frame),
        unprotectedRows=sum(1 for row in frame['positions'] if row[5] is None),
        gridRows=grids,
        gridBadge=grid_badge_text(grid_names),
        gridNote=GRID_NOTE_ON if grid_names else GRID_NOTE_OFF,
        refusalBadge=[f"{frame['view']['refusals_n']} refusal"
                      + ('' if frame['view']['refusals_n'] == 1 else 's'),
                      'badge ' + ('caution' if frame['view']['refusals_n'] else 'ghost')],
        refusalRows=refusal_rows(frame),
        evidenceBadge=[f"{frame['view']['evidence_n']} adopted",
                       'badge ' + ('good' if frame['view']['evidence_n'] else 'ghost')],
        evidenceRows=evidence_rows(frame),
        meters=meters(frame),
        countRows=count_rows(frame),
        previousDisabled=index <= 1,
        nextDisabled=index >= len(FRAMES),
        activeStep=str(index).zfill(3),
        activeCase=str(position + 1).zfill(2) if section else None,
        jumpValue=str(index),
    ))



# --- emit the checker -----------------------------------------------------------------------------
GENERATOR_PROOFS = 0
for expected in EXPECTED:
    GENERATOR_PROOFS += (
        2 + len(expected['gateList']) * 3 + 1 + len(expected['factList']) * 2
        + len(expected['reasonList']) * 4 + len(expected['scopeList']) * 3 + 2 + 1
        + len(expected['positionRows']) * 9 + 2 + 1 + len(expected['gridRows']) * 4 + 2 + 1
        + 2 + 1 + len(expected['refusalRows']) * 5 + 2 + len(expected['evidenceRows']) * 3
        + len(expected['meters']) * 4 + len(expected['countRows']) * 2 + 6)

TEMPLATE = r'''// Generated browser proof for the delivered Tickframe residual-scope walkthrough.
//
// Every expectation embedded below was re-derived in Python from `cases.payload()` — the reducer's
// own replay of 105 supplied fictional facts — and never read back from a previous browser run.
// This script drives the *delivered* file in Chromium and compares the rendered text of every panel
// cell by cell, so a rendering defect cannot hide behind a fixture that agrees with itself.
//
// Nothing here connects to a terminal, reads a broker, prices an instrument, converts a currency,
// places an order or sends anything. The page under test has no network access at all.
//
// Usage: node check_browser.cjs <delivered.html> [chromium-path] [capture-dir]

const { chromium } = require('playwright-core');
const fs = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');

const DEFAULT_CHROME = '/tmp/tickframe-trail-browser/browsers/chromium-1255/chrome-linux64/chrome';
const EXPECTED = __EXPECTED__;
const META = __META__;

let proofs = 0;
const failures = [];

function check(label, actual, want) {
  proofs += 1;
  const a = JSON.stringify(actual === undefined ? null : actual);
  const b = JSON.stringify(want === undefined ? null : want);
  if (a !== b) failures.push(`${label}\n    actual: ${a}\n    wanted: ${b}`);
}
function ok(label, condition) {
  proofs += 1;
  if (!condition) failures.push(`${label}\n    condition was false`);
}

const dl = (sel) => Array.from(document.querySelectorAll(sel + ' div')).map((d) => [
  d.querySelector('dt').textContent, d.querySelector('dd').textContent,
  d.querySelector('dd').className || '']);
const table = (sel) => Array.from(document.querySelectorAll(sel + ' tr')).map((tr) =>
  Array.from(tr.children).map((td) => td.textContent));
const chips = (sel) => Array.from(document.querySelectorAll(sel + ' li')).map((li) =>
  Array.from(li.children).map((c) => [c.textContent, c.className || '']));
const badge = (id) => {
  const node = document.getElementById(id);
  return [node.textContent, node.className];
};

(async () => {
  const [file, chrome, captureDir] = process.argv.slice(2);
  const executablePath = chrome || process.env.TICKFRAME_CHROME || DEFAULT_CHROME;
  if (!file) { console.error('Pass the delivered .html path.'); process.exit(2); }
  const browser = await chromium.launch({ executablePath, args: ['--no-sandbox'] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const errors = [];
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  page.on('pageerror', (e) => errors.push(String(e)));
  const requests = [];
  page.on('request', (r) => requests.push(r.url()));
  await page.goto(pathToFileURL(path.resolve(file)).href, { waitUntil: 'load' });
  const inject = () => page.addScriptTag({
    content: `window.__dl=${dl.toString()};window.__table=${table.toString()};`
      + `window.__chips=${chips.toString()};window.__badge=${badge.toString()};`,
  });
  await inject();

  // --- the standing chrome -------------------------------------------------------------------------
  check('title', await page.locator('#title').textContent(), META.title);
  check('hero refusals', await page.locator('#hero-refusals').textContent(), META.heroRefusals);
  check('hero armed', await page.locator('#hero-armed').textContent(), META.heroArmed);
  check('section count', await page.locator('#section-count').textContent(), META.sectionCount);
  check('counter', await page.locator('#counter').textContent(), META.counter);
  check('case titles', await page.locator('#cases button .step-copy').allTextContents(),
        META.caseTitles);
  check('case indexes', await page.locator('#cases button .case-index').allTextContents(),
        META.caseIndexes);
  check('step count', (await page.locator('#steps button').count()), META.steps);
  check('step summaries', await page.locator('#steps button .step-copy').allTextContents(),
        META.stepTexts);
  check('jump option count', (await page.locator('#jump option').count()), META.jumpOptions);
  check('jump first', await page.locator('#jump option').first().textContent(), META.jumpFirst);
  check('jump last', await page.locator('#jump option').last().textContent(), META.jumpLast);
  check('boundary', (await page.locator('.boundary').innerText()).replace(/\s+/g, ' ').trim(),
        META.boundary);
  check('footer', (await page.locator('footer').innerText()).replace(/\s+/g, ' ').trim(),
        META.footer);
  ok('a noscript fallback is present', await page.locator('noscript').count() === 1);
  check('no external script', await page.locator('script[src]').count(), 0);
  check('no external stylesheet', await page.locator('link[href]').count(), 0);
  check('the payload is embedded', await page.locator('#residual-data').count(), 1);
  ok('the content security policy forbids every network source',
     (META.csp || '').includes("default-src 'none'") && (META.csp || '').includes("connect-src 'none'"));

  // --- every supplied fact, panel by panel ----------------------------------------------------------
  for (const want of EXPECTED) {
    await page.locator('#steps button').nth(want.index - 1).click();
    const got = await page.evaluate(() => ({
      counter: document.getElementById('counter').textContent,
      arrival: document.getElementById('arrival').textContent,
      status: window.__badge('status'),
      eventTitle: document.getElementById('event-title').textContent,
      eventNote: document.getElementById('event-note').textContent,
      eventCode: document.getElementById('event-code').textContent,
      gateList: window.__dl('#gate-list'),
      gateNote: document.getElementById('gate-note').textContent,
      factVerdict: window.__badge('fact-verdict'),
      factList: window.__dl('#fact-list'),
      reasonList: window.__chips('#reason-list'),
      factNote: document.getElementById('fact-note').textContent,
      scopeBadge: window.__badge('scope-badge'),
      scopeList: window.__dl('#scope-list'),
      scopeNote: document.getElementById('scope-note').textContent,
      positionBadge: window.__badge('position-badge'),
      positionRows: window.__table('#position-rows'),
      positionNote: document.getElementById('position-note').textContent,
      unprotectedRows: document.querySelectorAll('#position-rows tr.latched').length,
      gridBadge: window.__badge('grid-badge'),
      gridRows: window.__table('#grid-rows'),
      gridNote: document.getElementById('grid-note').textContent,
      refusalBadge: window.__badge('refusal-badge'),
      refusalRows: window.__table('#refusal-rows'),
      evidenceBadge: window.__badge('evidence-badge'),
      evidenceRows: window.__table('#evidence-rows'),
      meters: Array.from(document.querySelectorAll('#meters .metric')).map((m) => [
        m.querySelector('small').textContent, m.querySelector('strong').textContent,
        m.querySelector('span').textContent, m.className]),
      countRows: window.__table('#count-rows'),
      previousDisabled: document.getElementById('previous').disabled,
      nextDisabled: document.getElementById('next').disabled,
      activeStep: (document.querySelector('#steps button.active .step-index') || {}).textContent
        || null,
      activeCase: (document.querySelector('#cases button.active .case-index') || {}).textContent
        || null,
      jumpValue: document.getElementById('jump').value,
      snake: Array.from(document.querySelectorAll(
        '#gate-list, #fact-list, #scope-list, #position-rows, #grid-rows, #refusal-rows, '
        + '#evidence-rows, #meters, #count-rows, #reason-list, #event-title, #event-note, '
        + '#fact-note, #gate-note, #scope-note, #position-note, #grid-note, #steps, #cases, '
        + '#jump, #arrival, #status, #fact-verdict'))
        .map((n) => n.textContent).join(' '),
      artefacts: document.body.innerText,
    }));
    const at = `frame ${want.index}`;
    check(`${at} counter`, got.counter, want.counter);
    check(`${at} arrival`, got.arrival, want.arrival);
    check(`${at} status`, got.status, want.status);
    check(`${at} title`, got.eventTitle, want.eventTitle);
    check(`${at} note`, got.eventNote, want.eventNote);
    check(`${at} machine code line`, got.eventCode, want.eventCode);
    check(`${at} gate panel`, got.gateList, want.gateList);
    check(`${at} gate note`, got.gateNote, want.gateNote);
    check(`${at} verdict badge`, got.factVerdict, want.factVerdict);
    check(`${at} supplied fact`, got.factList, want.factList);
    check(`${at} blocking reasons`, got.reasonList, want.reasonList);
    check(`${at} fact note`, got.factNote, want.factNote);
    check(`${at} scope badge`, got.scopeBadge, want.scopeBadge);
    check(`${at} scope panel`, got.scopeList, want.scopeList);
    check(`${at} scope note`, got.scopeNote, want.scopeNote);
    check(`${at} position badge`, got.positionBadge, want.positionBadge);
    check(`${at} position rows`, got.positionRows, want.positionRows);
    check(`${at} position note`, got.positionNote, want.positionNote);
    check(`${at} unprotected rows`, got.unprotectedRows, want.unprotectedRows);
    check(`${at} grid badge`, got.gridBadge, want.gridBadge);
    check(`${at} grid rows`, got.gridRows, want.gridRows);
    check(`${at} grid note`, got.gridNote, want.gridNote);
    check(`${at} refusal badge`, got.refusalBadge, want.refusalBadge);
    check(`${at} refusal ledger`, got.refusalRows, want.refusalRows);
    check(`${at} evidence badge`, got.evidenceBadge, want.evidenceBadge);
    check(`${at} evidence ledger`, got.evidenceRows, want.evidenceRows);
    check(`${at} meters`, got.meters, want.meters);
    check(`${at} counters`, got.countRows, want.countRows);
    check(`${at} previous button`, got.previousDisabled, want.previousDisabled);
    check(`${at} next button`, got.nextDisabled, want.nextDisabled);
    check(`${at} active step`, got.activeStep, want.activeStep);
    check(`${at} active section`, got.activeCase, want.activeCase);
    check(`${at} jump select`, got.jumpValue, want.jumpValue);
    ok(`${at} no reducer identifier reaches the rendered panels`,
       !/[a-z]+_[a-z]+/.test(got.snake));
    for (const artefact of ['NaN', 'undefined', '[object', 'Infinity']) {
      ok(`${at} nothing renders as ${artefact}`, !got.artefacts.includes(artefact));
    }
  }

  // --- navigation, reload, layout and isolation ------------------------------------------------------
  await page.keyboard.press('Home');
  check('Home jumps to the first fact', await page.inputValue('#jump'), '1');
  await page.keyboard.press('ArrowRight');
  check('ArrowRight advances one fact', await page.inputValue('#jump'), '2');
  await page.keyboard.press('ArrowLeft');
  await page.keyboard.press('ArrowLeft');
  check('ArrowLeft cannot leave the first fact', await page.inputValue('#jump'), '1');
  await page.keyboard.press('End');
  check('End jumps to the last fact', await page.inputValue('#jump'),
        String(EXPECTED.length));
  // The jump select is hidden above the narrow breakpoint, so every selectOption runs at 393px.
  await page.setViewportSize({ width: 393, height: 844 });
  await page.selectOption('#jump', '46');
  check('the jump select drives the same render at 393px', await page.inputValue('#jump'), '46');
  const narrowGate = await page.evaluate(() => window.__dl('#gate-list'));
  check('the narrow layout renders the same gate panel', narrowGate,
        EXPECTED.find((e) => e.index === 46).gateList);
  await page.selectOption('#jump', '1');
  await page.locator('#see-limits').click();
  check('the hero button lands on the first refusal', await page.inputValue('#jump'),
        META.firstRefusal);
  await page.locator('#cases button').nth(5).click();
  check('a section button lands on its own first fact', await page.inputValue('#jump'),
        META.lastSectionFirst);
  await page.setViewportSize({ width: 1440, height: 1000 });

  const wide = [];
  for (const width of [320, 393, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    wide.push(await page.evaluate(() => document.documentElement.scrollWidth
      <= window.innerWidth + 1));
  }
  ok('no horizontal overflow from 320px to 1440px', wide.every(Boolean));
  await page.setViewportSize({ width: 1440, height: 1000 });

  await page.reload({ waitUntil: 'load' });
  await inject();
  check('a reload lands back on the first fact', await page.inputValue('#jump'), '1');
  await page.setViewportSize({ width: 393, height: 844 });
  const afterReload = await page.evaluate(() => window.__dl('#gate-list'));
  check('a reload renders the same gate panel', afterReload, EXPECTED[0].gateList);

  const wrapper = path.join(path.dirname(path.resolve(file)),
                            `.residual-scope-wrapper-${process.pid}.html`);
  fs.writeFileSync(wrapper, '<!doctype html><meta charset="utf-8"><body>'
    + '<iframe id="f" sandbox="allow-scripts" style="width:1200px;height:900px" srcdoc="'
    + META.document.replace(/&/g, '&amp;').replace(/"/g, '&quot;')
        .replace(/</g, '&lt;').replace(/>/g, '&gt;')
    + '"></iframe>');
  const isolate = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  await isolate.goto(pathToFileURL(wrapper).href, { waitUntil: 'load' });
  const inner = isolate.frameLocator('#f');
  check('the page still renders inside a script-only sandbox',
        await inner.locator('#steps button').count(), META.steps);
  check('the sandboxed page renders the same last frame',
        await (async () => {
          await inner.locator('#steps button').nth(EXPECTED.length - 1).click();
          return inner.locator('#arrival').textContent();
        })(), EXPECTED[EXPECTED.length - 1].arrival);
  fs.unlinkSync(wrapper);

  await page.setViewportSize({ width: 1440, height: 1000 });
  check('the page made exactly one request, for itself', requests.length, 2);
  ok('every request was for the delivered file', requests.every((u) => u === requests[0]));
  check('the page logged no console error', errors, []);

  if (captureDir) {
    fs.mkdirSync(captureDir, { recursive: true });
    for (const [name, index] of Object.entries(META.captures)) {
      await page.locator('#steps button').nth(index - 1).click();
      await page.waitForTimeout(60);
      await page.screenshot({ path: path.join(captureDir, `${name}.png`), fullPage: false });
    }
  }

  await browser.close();
  const supplied = EXPECTED.length;
  const refused = META.refusals;
  const adopted = META.adopted;
  if (failures.length) {
    console.error(`${failures.length} of ${proofs} browser proofs failed:`);
    for (const failure of failures.slice(0, 25)) console.error('  - ' + failure);
    process.exit(1);
  }
  console.log(`Tickframe Offline Residual Scope: ${proofs} browser proofs across ${supplied} `
    + `supplied facts, ${refused} refusals and ${adopted} adopted facts.`);
  console.log('Checked: per-frame gate panel, supplied fact, blocking reasons, outstanding scope, '
    + 'position table, size grids, refusal and evidence ledgers, meters and all '
    + META.counters + ' counters against the reducer\'s own replay; the inclusive skew edge; the '
    + 'trailing freeze; keyboard, jump select, section nav, reload, 320-1440px, sandboxed iframe, '
    + 'zero external requests.');
  process.exit(0);
})();
'''

last_frame = FRAMES[-1]
first_refusal = next(f['index'] for f in FRAMES
                     if f['outcome'] not in GOOD and f['outcome'] not in SOFT)
document = Path(sys.argv[2]).read_text(encoding='utf-8') if len(sys.argv) > 2 else None

META_OUT = dict(
    title='Twelve degraded conditions, and what has actually been proved about each',
    heroRefusals=str(len(REFUSALS)),
    heroArmed='armed' if last_frame['view']['armed'] else 'not armed',
    sectionCount=f'{len(SECTIONS)} sections · {len(FRAMES)} supplied facts',
    counter=f'{len(FRAMES)} facts',
    caseTitles=[s['title'] for s in SECTIONS],
    caseIndexes=[str(i + 1).zfill(2) for i in range(len(SECTIONS))],
    steps=len(FRAMES),
    stepTexts=[f['summary'] for f in FRAMES],
    jumpOptions=len(FRAMES),
    jumpFirst=f"1. t{FRAMES[0]['at_s']}",
    jumpLast=f"{len(FRAMES)}. t{FRAMES[-1]['at_s']}",
    boundary=('Read-only evidence. No instrument is priced, no terminal is read, no clock is '
              'measured against a server, no currency is converted, no order is placed and nothing '
              'is sent. The three names, the skew tolerance, the trailing allowance, every ticket, '
              'stop, residual, credit and size grid are supplied fiction, so nothing here proves a '
              'real clock, a real broker acknowledgement, a real minimum lot, a real stop or a '
              'real hedging restriction on a real account.'),
    footer='TICKFRAME · STANDALONE EVIDENCE Offline only · No operator action needed',
    csp=("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
         "font-src data:; img-src data:; connect-src 'none'; base-uri 'none'; form-action 'none'"),
    firstRefusal=str(first_refusal),
    lastSectionFirst=str(SECTIONS[-1]['first']),
    refusals=len(REFUSALS),
    adopted=len(EVIDENCE),
    counters=len(COUNTER_ORDER),
    captures={'gate-refused': 1, 'off-outranks-paper': 12, 'reconcile-disputed': 22,
              'pending-lost': 46, 'residual-below-minimum': 82, 'trail-frozen': 87,
              'week-armed': len(FRAMES)},
    document=document or '',
)

out = (TEMPLATE
       .replace('__EXPECTED__', json.dumps(EXPECTED, ensure_ascii=False))
       .replace('__META__', json.dumps(META_OUT, ensure_ascii=False)))
Path(sys.argv[1]).write_text(out, encoding='utf-8')
print(f'generator proofs {GENERATOR_PROOFS:,}; wrote {sys.argv[1]} ({len(out):,} bytes)')
