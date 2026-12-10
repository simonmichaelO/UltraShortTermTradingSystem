(() => {
  'use strict';
  const data = JSON.parse(document.getElementById('floating-data').textContent);
  const frames = data.frames, sections = data.sections, outcomes = data.outcomes,
        reasons = data.reasons, statuses = data.statuses, evidence = data.evidence,
        refusals = data.refusals, COUNTERS = data.counter_order,
        POSITIONS = data.position_columns;
  const GOOD = new Set(data.evidence_outcomes);
  const SOFT = new Set(data.silent_outcomes);
  const by = (id) => document.getElementById(id);
  const el = (tag, text, className) => {
    const node = document.createElement(tag);
    if (text !== undefined && text !== null) node.textContent = String(text);
    if (className) node.className = className;
    return node;
  };

  const NAMES = { FXGOLD: 'fictional gold', BTCUSD: 'fictional bitcoin',
                  ETHUSD: 'fictional ether' };
  const ROW_NAMES = { day_start: 'day-start equity', target: 'daily target',
                      stress: 'stress multiplier', open: 'entry candidate', mark: 'price mark',
                      close: 'close', roll: 'day roll' };
  const FACT_LABELS = { at_s: 'Second', observed_s: 'Observed at', symbol: 'Instrument',
                        side: 'Side', volume_e6: 'Volume', entry_minor: 'Entry price',
                        cost_minor: 'Cost', swap_minor: 'Swap per roll', multiplier: 'Multiplier',
                        minor: 'Figure' };
  const KIND_LABELS = {
    day_start: { minor: 'Opening balance' },
    target: { minor: 'Supplied target' },
    mark: { minor: 'Supplied price' },
    close: { cost_minor: 'Close cost' },
    open: { cost_minor: 'Candidate cost' },
  };
  const MONEY_FACTS = new Set(['minor', 'entry_minor', 'cost_minor', 'swap_minor']);
  // The payload is serialised with sorted keys, so the page carries its own reading order.
  const FACT_ORDER = {
    day_start: ['at_s', 'minor'],
    target: ['at_s', 'minor'],
    stress: ['at_s', 'multiplier'],
    open: ['at_s', 'symbol', 'side', 'volume_e6', 'entry_minor', 'cost_minor', 'swap_minor'],
    mark: ['at_s', 'observed_s', 'symbol', 'minor'],
    close: ['at_s', 'symbol', 'cost_minor'],
    roll: ['at_s'],
  };
  const REFUSAL_KINDS = { day_start: 'Day start', target: 'Daily target', open: 'Entry',
                          mark: 'Price mark', close: 'Close', roll: 'Day roll' };
  const REFUSAL_REASONS = {
    already_proved: 'Already proved', before_day_start: 'Before the day start',
    not_equivalent: 'Not equivalent', no_day_start: 'No proved day start',
    no_target: 'No proved target', target_reached: 'Target reached',
    stressed_cost: 'Stressed cost', symbol_already_open: 'Symbol already open',
    shape: 'Malformed facts', without_position: 'Without a position',
    float_not_whole_cents: 'Floating figure not whole cents',
  };
  const EVIDENCE_NAMES = {
    day_start: 'Day start proved', target: 'Target proved', stress: 'Multiplier applied',
    open: 'Entry accepted', mark: 'Mark adopted', close: 'Position closed',
    roll: 'Day rolled over', target_latch: 'Daily target latched',
  };
  const COUNTER_NAMES = {
    day_starts: 'Day-start readings', day_starts_proved: 'Day starts proved',
    day_starts_invalid: 'Day starts malformed', day_starts_repeat: 'Day starts restated',
    targets: 'Target readings', targets_proved: 'Targets proved equivalent',
    targets_mismatched: 'Targets not equivalent', targets_premature: 'Targets before the day start',
    targets_repeat: 'Targets restated',
    stress_readings: 'Stress readings', stress_applied: 'Multipliers applied',
    stress_invalid: 'Multipliers out of range',
    opens: 'Entry candidates', opens_placed: 'Entries accepted',
    opens_premature: 'Entries before the day was proved',
    opens_stressed: 'Entries refused by the stressed cost',
    opens_target: 'Entries refused by the latch',
    opens_duplicate: 'Entries refused, symbol already open', opens_invalid: 'Entries malformed',
    marks: 'Price marks', marks_applied: 'Marks adopted', marks_stale: 'Marks too old',
    marks_future: 'Marks dated after arrival', marks_unpositioned: 'Marks without a position',
    marks_invalid: 'Marks malformed', marks_fractional: 'Marks needing a fraction of a cent',
    closes: 'Closes', closes_applied: 'Closes booked', closes_unpositioned: 'Closes without a position',
    closes_invalid: 'Close costs malformed',
    rolls: 'Day rolls', rolls_applied: 'Rolls applied', rolls_premature: 'Rolls before the day start',
    swaps_charged: 'Swap cents charged', target_latches: 'Days the target latched',
    realised_positive: 'Closes booked in profit', realised_negative: 'Closes booked at a loss',
  };
  const METERS = [['opens', 'Entry candidates', 'Judged in one fixed reason order'],
                  ['opens_placed', 'Entries accepted', 'Cost, symbol and day all allowed it', 'cool'],
                  ['opens_stressed', 'Refused by the stressed cost', 'Judged at the supplied multiplier', 'hot'],
                  ['opens_target', 'Refused by the latch', 'Entries off, management on', 'hot'],
                  ['marks_applied', 'Marks adopted', 'Whole cents inside the window'],
                  ['target_latches', 'Days latched', 'Inclusive at the exact target cent', 'cool']];

  const sym = (code) => (NAMES[code] ? NAMES[code] + ' (' + code + ')' : String(code));
  const money = (cents) => {
    if (typeof cents !== 'number' || !Number.isInteger(cents)) return String(cents);
    const sign = cents < 0 ? '\u2212' : '';
    const abs = Math.abs(cents);
    return sign + '$' + Math.floor(abs / 100) + '.' + String(abs % 100).padStart(2, '0');
  };
  const signed = (cents) => (typeof cents === 'number' && cents > 0 ? '+' + money(cents)
    : money(cents));
  const lots = (e6) => {
    if (typeof e6 !== 'number' || !Number.isInteger(e6)) return String(e6);
    const figure = (e6 / 1000000).toFixed(6).replace(/0+$/, '').replace(/\.$/, '');
    return figure + (figure === '1' ? ' lot' : ' lots');
  };
  const tone = (outcome) => (GOOD.has(outcome) ? 'good' : SOFT.has(outcome) ? 'ghost' : 'caution');
  const title = (outcome) => (outcomes[outcome] ? outcomes[outcome][0] : String(outcome));
  const note = (outcome) => (outcomes[outcome] ? outcomes[outcome][1] : '');
  const reasonTitle = (code) => (reasons[code] ? reasons[code][0]
    : String(code).replace(/_/g, ' '));
  const reasonNote = (code) => (reasons[code] ? reasons[code][1] : '');
  const sectionOf = (index) => sections.find((s) => index >= s.first && index <= s.last) || null;
  // A frame carries the review it was rendered from in compact column order; these read it back.
  const countsOf = (frame) => {
    const out = {};
    COUNTERS.forEach((key, i) => { out[key] = frame.view.counts[i]; });
    return out;
  };
  const positionOf = (line) => {
    const out = {};
    POSITIONS.forEach((key, i) => { out[key] = line[i]; });
    return out;
  };
  const evidenceOf = (frame) => evidence.slice(0, frame.view.evidence_n);
  const refusalsOf = (frame) => refusals.slice(0, frame.view.refusals_n);
  const emptyRow = (span, text) => {
    const tr = el('tr'), td = el('td', text, 'wrap');
    td.colSpan = span;
    tr.append(td);
    return tr;
  };

  function factText(name, key, value) {
    if (value === null || value === undefined) return 'nothing supplied';
    if (key === 'symbol') return sym(value);
    if (key === 'observed_s' || key === 'at_s') return String(value);
    if (key === 'volume_e6') return lots(value) + ' (' + value + ')';
    if (key === 'multiplier') return '\u00d7' + value;
    if (MONEY_FACTS.has(key)) return money(value);
    if (typeof value === 'string') return value.replace(/_/g, ' ');
    return String(value);
  }

  function factLabel(name, key) {
    const own = KIND_LABELS[name];
    return (own && own[key]) || FACT_LABELS[key] || key;
  }

  function evidenceDetail(entry) {
    if (entry.kind === 'day_start') return 'opening balance ' + money(entry.minor);
    if (entry.kind === 'target') return 'target ' + money(entry.minor) + ', equivalent to '
      + data.target_percent + '% of the opening balance';
    if (entry.kind === 'stress') return 'candidate costs judged at \u00d7' + entry.multiplier;
    if (entry.kind === 'open') return sym(entry.symbol) + ' ' + entry.side + ' '
      + lots(entry.volume_e6) + ' at ' + money(entry.entry_minor) + ' \u00b7 cost '
      + money(entry.cost_minor) + ' \u00b7 stressed ' + money(entry.stressed) + ' \u00b7 swap '
      + money(entry.swap_minor);
    if (entry.kind === 'mark') return sym(entry.symbol) + ' at ' + money(entry.minor)
      + ' \u00b7 floating ' + signed(entry.floating);
    if (entry.kind === 'close') return sym(entry.symbol) + ' \u00b7 booked ' + signed(entry.floating)
      + ' \u00b7 cost ' + money(entry.cost_minor);
    if (entry.kind === 'roll') return 'day ' + entry.day + ' \u00b7 swaps charged '
      + money(entry.swaps);
    if (entry.kind === 'target_latch') return 'day ' + entry.day + ' \u00b7 marked '
      + money(entry.marked) + ' against a target of ' + money(entry.target);
    return 'unrecorded entry';
  }

  // --- static scaffolding -------------------------------------------------------------------------
  const last = frames[frames.length - 1];
  const lastView = last.view;
  const lastCounts = countsOf(last);
  by('hero-marked').textContent = money(lastView.marked);
  by('hero-latches').textContent = String(lastCounts.target_latches);
  by('section-count').textContent = sections.length + ' sections \u00b7 ' + frames.length
                                    + ' supplied facts';

  const stepButtons = [], caseButtons = [];
  by('cases').replaceChildren(...sections.map((section, i) => {
    const button = el('button');
    button.type = 'button';
    button.dataset.first = String(section.first);
    button.append(el('span', String(i + 1).padStart(2, '0'), 'case-index'),
                  el('span', section.title, 'step-copy'));
    button.addEventListener('click', () => show(section.first));
    caseButtons.push(button);
    return button;
  }));
  by('steps').replaceChildren(...frames.map((frame) => {
    const item = el('li'), button = el('button');
    button.type = 'button';
    button.dataset.index = String(frame.index);
    button.append(el('span', String(frame.index).padStart(3, '0'), 'step-index'),
                  el('span', frame.summary, 'step-copy'));
    button.addEventListener('click', () => show(frame.index));
    stepButtons.push(button);
    item.append(button);
    return item;
  }));
  by('jump').replaceChildren(...frames.map((frame) => {
    const option = el('option', frame.index + '. t' + frame.at_s + ' \u00b7 ' + frame.summary);
    option.value = String(frame.index);
    return option;
  }));

  // --- per-frame rendering ------------------------------------------------------------------------
  function dl(target, pairs) {
    target.replaceChildren(...pairs.filter((pair) => pair).map((pair) => {
      const wrap = el('div');
      wrap.append(el('dt', pair[0]), el('dd', pair[1], pair[2]));
      return wrap;
    }));
  }

  function renderAccount(frame) {
    const view = frame.view;
    const proved = view.start !== null && view.target !== null;
    const cross = proved ? String(view.target * 100) + ' = ' + String(view.start * data.target_percent)
      : 'not derivable';
    dl(by('account-list'), [
      ['Fixture day', view.day + ' of ' + lastView.day],
      ['Opening balance', proved ? money(view.start) : 'nothing proved',
       proved ? 'tag good' : 'tag bad'],
      ['Daily target', view.target === null ? 'nothing proved' : money(view.target)],
      proved ? ['Equivalence checked', cross] : null,
      ['Stress multiplier', '\u00d7' + view.stress + ' (greatest allowed \u00d7'
        + data.max_stress + ')'],
      ['Realised profit', view.realised === null ? 'not derivable' : signed(view.realised),
       view.realised > 0 ? 'pos' : view.realised < 0 ? 'neg' : undefined],
      ['Costs paid', view.costs === null ? 'not derivable' : money(view.costs)],
      ['Swaps charged', view.swaps === null ? 'not derivable' : money(view.swaps)],
      ['Realised equity', view.equity === null ? 'not derivable' : money(view.equity)],
      ['Marked equity', view.marked === null ? 'not derivable' : money(view.marked),
       view.marked === null ? undefined : view.marked >= view.target ? 'pos' : 'neg'],
      ['Entries', view.latched ? 'off for this day' : 'on',
       view.latched ? 'tag warn' : 'tag good'],
      ['Management', 'on', 'tag good'],
    ]);
    by('account-note').textContent = proved
      ? 'Realised equity is the opening balance plus what closes booked minus every cost and swap '
        + 'paid. Marked equity adds the floating figure of each open position, derived from its '
        + 'supplied entry, side and volume. The target is accepted only because the cross-product '
        + 'above holds: ' + money(view.start) + ' at ' + data.target_percent + '% is '
        + money(view.target) + '.'
      : 'Nothing is derivable until a day-start equity is proved, and a daily target is only an '
        + 'equivalence to that balance. No figure here is assumed, defaulted or carried over from '
        + 'a real account.';
  }

  function renderFact(frame) {
    const facts = frame.facts;
    const pairs = [['Supplied fact', ROW_NAMES[frame.name]]];
    for (const key of FACT_ORDER[frame.name]) {
      if (key === 'at_s' || !(key in facts)) continue;
      pairs.push([factLabel(frame.name, key), factText(frame.name, key, facts[key])]);
    }
    pairs.push(['Age of the reading', facts.observed_s === undefined ? 'not dated'
      : (facts.at_s - facts.observed_s) + ' s of a ' + data.mark_max_age_s + ' s window']);
    dl(by('fact-list'), pairs);
    const verdict = by('fact-verdict');
    verdict.textContent = GOOD.has(frame.outcome) ? 'Fact adopted'
      : SOFT.has(frame.outcome) ? 'Fact discounted' : 'Fact refused';
    verdict.className = 'badge ' + tone(frame.outcome);
    const seen = refusalsOf(frame);
    const own = seen.length && seen[seen.length - 1].at_s === frame.at_s
      ? seen[seen.length - 1] : null;
    const list = by('reason-list');
    if (frame.reasons && frame.reasons.length) {
      list.replaceChildren(...frame.reasons.map((reason) => {
        const item = el('li');
        item.append(el('span', reasonTitle(reason.code) + ' \u00b7 ' + reason.subject,
                       'badge caution'));
        return item;
      }));
    } else if (own) {
      const item = el('li');
      const said = REFUSAL_REASONS[own.reason] || String(own.reason).replace(/_/g, ' ');
      item.append(el('span', (REFUSAL_KINDS[own.kind] || own.kind) + ' refused \u00b7 ' + said
        + (own.subject && own.subject !== said ? ' \u00b7 ' + own.subject : ''), 'badge caution'));
      list.replaceChildren(item);
    } else {
      list.replaceChildren();
    }
    by('fact-note').textContent = note(frame.outcome);
  }

  function renderPositions(frame) {
    const view = frame.view;
    const lines = view.positions.map(positionOf);
    by('position-badge').textContent = lines.length
      ? lines.length + ' open of ' + data.symbols.length
      : 'nothing open';
    by('position-badge').className = 'badge ' + (lines.length ? 'ghost' : 'good');
    by('position-rows').replaceChildren(...(lines.length ? lines.map((row) => {
      const tr = el('tr');
      tr.append(el('td', sym(row.symbol)), el('td', row.side),
                el('td', lots(row.volume_e6), 'num'),
                el('td', money(row.entry_minor), 'num'),
                el('td', row.mark_minor === null ? 'no mark adopted'
                  : money(row.mark_minor), 'num'),
                el('td', row.floating_minor === null ? 'not derivable'
                  : signed(row.floating_minor), 'num'),
                el('td', money(row.swap_minor), 'num'));
      return tr;
    }) : [emptyRow(7, 'No position is open, so there is no floating figure to derive and no swap '
      + 'owing at the next roll.')]));
    const unmarked = lines.filter((row) => row.mark_minor === null).length;
    by('position-note').textContent = lines.length
      ? 'The floating figure is (mark \u2212 entry) for a buy and (entry \u2212 mark) for a sell, '
        + 'scaled by volume and kept in whole cents.'
        + (unmarked ? ' ' + unmarked + ' position' + (unmarked === 1 ? ' has' : 's have')
          + ' no adopted mark, so its floating figure is not derivable and it contributes nothing '
          + 'to marked equity.' : ' Every open position has an adopted mark.')
      : 'A position is removed by a close, and its mark is removed with it: a price with no '
        + 'position behind it is refused rather than stored.';
  }

  function renderJudgement(frame) {
    const badge = by('judge-badge'), view = frame.view;
    if (!frame.judgement) {
      badge.textContent = 'no candidate at this step';
      badge.className = 'badge ghost';
      dl(by('judge-list'), [
        ['Judged here', 'nothing'],
        ['Ceiling in force', data.cost_percent + '% of marked equity at \u00d7' + view.stress],
        ['Marked equity', view.marked === null ? 'not derivable' : money(view.marked)],
      ]);
      by('judge-note').textContent = 'Only an entry candidate is judged against the stressed-cost '
        + 'ceiling. Marks, closes and rolls move the numbers the next candidate will be judged '
        + 'against, and management is never judged at all: a close is allowed whatever it costs.';
      return;
    }
    const j = frame.judgement;
    const judged = j.judged_minor;
    badge.textContent = j.fits === null ? 'not judgeable' : j.fits ? 'inside the ceiling'
      : 'breaches the ceiling';
    badge.className = 'badge ' + (j.fits === null ? 'ghost' : j.fits ? 'good' : 'caution');
    dl(by('judge-list'), [
      ['Candidate cost', judged === null ? 'malformed' : money(j.cost_minor)],
      ['Stress multiplier', '\u00d7' + j.multiplier],
      ['Stressed cost', judged === null ? 'not derivable' : money(judged)],
      ['Marked equity', j.marked_minor === null ? 'not derivable' : money(j.marked_minor)],
      ['Ceiling', j.cost_percent + '% of marked equity'],
      ['Compared as', j.lhs === null || j.rhs === null ? 'not derivable'
        : String(judged) + ' \u00d7 100 = ' + j.lhs + ' against ' + j.marked_minor + ' \u00d7 '
          + j.cost_percent + ' = ' + j.rhs],
      j.lhs === null || j.rhs === null ? null
        : ['Verdict', j.lhs > j.rhs ? j.lhs + ' > ' + j.rhs + ', so the entry is refused'
          : j.lhs + ' \u2264 ' + j.rhs + ', so the cost fits',
          j.lhs > j.rhs ? 'tag bad' : 'tag good'],
    ]);
    by('judge-note').textContent = j.fits === null
      ? 'A candidate whose cost is not a whole number of cents, or a day with no proved opening '
        + 'balance, has no ceiling to be judged against: the entry is refused or premature, and '
        + 'no budget is invented for it.'
      : 'Both sides are cross-products of whole cents, so nothing is divided, rounded or turned '
        + 'into a budget before it is judged. The boundary is inclusive: a stressed cost whose '
        + 'cross-product equals the ceiling fits, and one cent more does not.';
  }

  function renderLadder(frame) {
    const view = frame.view;
    const badge = by('ladder-badge');
    if (view.target === null || view.marked === null) {
      badge.textContent = 'no target proved';
      badge.className = 'badge ghost';
      by('ladder-fill').style.width = '0%';
      by('ladder-fill').className = 'ladder-fill';
      by('ladder-mark').style.left = '100%';
      dl(by('ladder-list'), [
        ['Fixture day', view.day + ' of ' + lastView.day],
        ['Daily target', view.target === null ? 'nothing proved' : money(view.target)],
        ['Marked equity', 'not derivable'],
        ['Entries', 'off until the day is proved', 'tag bad'],
      ]);
      by('ladder-note').textContent = 'Without a proved opening balance there is no target to '
        + 'reach, and without an equivalent target no day can latch. Nothing is assumed in the '
        + 'meantime.';
      return;
    }
    const scale = Math.max(view.marked, view.target, 1);
    const reached = view.marked >= view.target;
    by('ladder-fill').style.width = (view.marked / scale * 100).toFixed(2) + '%';
    by('ladder-fill').className = 'ladder-fill' + (reached ? ' reached' : '');
    by('ladder-mark').style.left = (view.target / scale * 100).toFixed(2) + '%';
    badge.textContent = view.latched ? 'day ' + view.day + ' latched'
      : reached ? 'at the target, not yet latched' : 'below the target';
    badge.className = 'badge ' + (view.latched ? 'good' : reached ? 'caution' : 'ghost');
    const gap = view.target - view.marked;
    dl(by('ladder-list'), [
      ['Fixture day', view.day + ' of ' + lastView.day],
      ['Daily target', money(view.target) + ' \u00b7 ' + data.target_percent + '% of '
        + money(view.start)],
      ['Marked equity', money(view.marked), reached ? 'pos' : 'neg'],
      ['Distance', gap === 0 ? 'exactly at the target' : gap > 0 ? money(gap) + ' short'
        : money(-gap) + ' beyond it'],
      ['Latch', view.latched ? 'recorded for day ' + view.day : 'not recorded',
       view.latched ? 'tag warn' : 'tag plain'],
      ['Entries', view.latched ? 'off for this day' : 'on', view.latched ? 'tag warn' : 'tag good'],
      ['Management', 'on', 'tag good'],
      ['Days latched so far', String(countsOf(frame).target_latches)],
    ]);
    by('ladder-note').textContent = view.latched
      ? 'Marked equity reached the equivalent target, so new entries are off for this day while '
        + 'closes, marks and rolls keep applying. A later dip below the target never unlatches the '
        + 'day; only a roll does, and a roll cannot latch the day it opens.'
      : 'The comparison is marked equity at or above the target, on whole cents, so the latch is '
        + 'inclusive at its own edge: one cent below leaves entries on. A roll clears the latch, '
        + 'and the next day has to reach the target again on its own supplied marks or closes.';
  }

  function renderRefusals(frame) {
    const seen = refusalsOf(frame);
    by('refusal-badge').textContent = seen.length + ' of ' + refusals.length + ' refusals';
    by('refusal-rows').replaceChildren(...(seen.length ? seen.map((refusal) => {
      const tr = el('tr');
      tr.append(el('td', String(refusal.at_s), 'num'),
                el('td', REFUSAL_KINDS[refusal.kind] || refusal.kind),
                el('td', refusal.symbol ? sym(refusal.symbol) : 'account-wide'),
                el('td', REFUSAL_REASONS[refusal.reason]
                  || String(refusal.reason).replace(/_/g, ' ')),
                el('td', refusal.subject, 'wrap'));
      return tr;
    }) : [emptyRow(5, 'Nothing has been refused yet.')]));
  }

  function renderEvidence(frame) {
    const adopted = evidenceOf(frame);
    by('evidence-badge').textContent = adopted.length + ' of ' + evidence.length + ' adopted facts';
    by('evidence-rows').replaceChildren(...(adopted.length ? adopted.map((entry) => {
      const tr = el('tr', null, entry.kind === 'target_latch' ? 'latched' : undefined);
      tr.append(el('td', String(entry.at_s), 'num'),
                el('td', EVIDENCE_NAMES[entry.kind] || entry.kind),
                el('td', evidenceDetail(entry), 'wrap'));
      return tr;
    }) : [emptyRow(3, 'No fact has been adopted yet.')]));
  }

  function renderCounts(frame) {
    const counts = countsOf(frame);
    by('meters').replaceChildren(...METERS.map(([key, label, hint, flavour]) => {
      const metric = el('div', null, 'metric' + (flavour ? ' ' + flavour : ''));
      metric.append(el('small', label), el('strong', String(counts[key])), el('span', hint));
      return metric;
    }));
    by('count-rows').replaceChildren(...COUNTERS.map((key) => {
      const tr = el('tr');
      tr.append(el('td', COUNTER_NAMES[key] || key), el('td', String(counts[key]), 'num'));
      return tr;
    }));
  }

  function render(frame) {
    const section = sectionOf(frame.index);
    by('counter').textContent = 'Fact ' + frame.index + ' of ' + frames.length;
    by('arrival').textContent = 'T+' + frame.at_s + 'S \u00b7 '
      + (section ? section.title.toUpperCase() : 'SUPPLIED FACT');
    by('status').textContent = statuses[frame.status] ? statuses[frame.status][0]
      : String(frame.status);
    by('status').className = 'badge violet';
    by('event-title').textContent = title(frame.outcome);
    by('event-note').textContent = note(frame.outcome);
    by('event-code').textContent = frame.outcome + ' \u00b7 ' + frame.name + ' \u00b7 '
      + FACT_ORDER[frame.name].filter((key) => key in frame.facts).map((key) => key + '='
        + (frame.facts[key] === null ? 'none' : String(frame.facts[key]))).join(' ');
    renderAccount(frame);
    renderFact(frame);
    renderPositions(frame);
    renderJudgement(frame);
    renderLadder(frame);
    renderRefusals(frame);
    renderEvidence(frame);
    renderCounts(frame);
    by('previous').disabled = frame.index <= 1;
    by('next').disabled = frame.index >= frames.length;
    stepButtons.forEach((button) => {
      const on = Number(button.dataset.index) === frame.index;
      if (on) button.setAttribute('aria-current', 'step');
      else button.removeAttribute('aria-current');
    });
    caseButtons.forEach((button) => {
      const on = !!section && Number(button.dataset.first) === section.first;
      button.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    const active = stepButtons[frame.index - 1];
    if (active && active.scrollIntoView) active.scrollIntoView({ block: 'nearest' });
  }

  // --- navigation ---------------------------------------------------------------------------------
  let current = 1;
  function show(next, focus) {
    if (next < 1 || next > frames.length) return;
    current = next;
    render(frames[current - 1]);
    by('jump').value = String(current);
    if (focus !== false) by('event-title').focus();
  }
  by('previous').addEventListener('click', () => show(current - 1));
  by('next').addEventListener('click', () => show(current + 1));
  by('jump').addEventListener('change', (event) => show(Number(event.target.value)));
  by('see-limits').addEventListener('click', () => {
    const refused = frames.findIndex((frame) => !GOOD.has(frame.outcome));
    show(refused < 0 ? 1 : refused + 1);
  });
  document.addEventListener('keydown', (event) => {
    if (event.target && ['SELECT', 'INPUT', 'TEXTAREA'].indexOf(event.target.tagName) >= 0) return;
    if (event.key === 'ArrowRight') { event.preventDefault(); show(current + 1); }
    if (event.key === 'ArrowLeft') { event.preventDefault(); show(current - 1); }
  });
  show(1, false);
})();
