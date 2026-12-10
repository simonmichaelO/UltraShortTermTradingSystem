(() => {
  'use strict';
  const data = JSON.parse(document.getElementById('residual-data').textContent);
  const frames = data.frames, sections = data.sections, outcomes = data.outcomes,
        reasons = data.reasons, statuses = data.statuses;
  const evidence = data.evidence, refusals = data.refusals;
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
  const ROW_NAMES = { clock: 'clock pair', mode: 'master switch', authorise: 'authorisation',
                      restart: 'restart', reconcile: 'reconciliation', pending: 'pending intent',
                      pending_outcome: 'pending outcome', ack: 'acknowledgement',
                      reach: 'reachability', position: 'position', stop: 'stop',
                      partial: 'partial close', trail: 'trailing', hedge: 'hedge unwind',
                      size: 'size grid', entry: 'entry question' };
  // The payload is serialised with sorted keys, so the page carries its own fact order per family.
  const FACT_ORDER = {
    clock: ['at_s', 'local_s', 'server_s'],
    mode: ['at_s', 'mode'],
    authorise: ['at_s', 'scope', 'authorised'],
    restart: ['at_s', 'reason', 'authorised'],
    reconcile: ['at_s', 'positions_n', 'pendings_n', 'ticket_sum'],
    pending: ['at_s', 'ticket', 'symbol', 'side', 'volume_e6', 'price_minor', 'kind'],
    pending_outcome: ['at_s', 'ticket', 'outcome'],
    ack: ['at_s', 'request_id', 'state'],
    reach: ['at_s', 'state'],
    position: ['at_s', 'ticket', 'symbol', 'side', 'volume_e6', 'entry_minor', 'sl_minor'],
    stop: ['at_s', 'ticket', 'sl_minor'],
    partial: ['at_s', 'ticket', 'volume_e6', 'cost_minor', 'realized_minor'],
    trail: ['at_s', 'ticket', 'high_water_minor', 'suggestion_minor'],
    hedge: ['at_s', 'ticket', 'volume_e6', 'credit_minor'],
    size: ['at_s', 'symbol', 'min_e6', 'step_e6', 'max_e6'],
    entry: ['at_s', 'symbol', 'side', 'volume_e6', 'cost_minor'],
  };
  const FACT_LABELS = {
    at_s: 'Second', local_s: 'Local second', server_s: 'Server second', mode: 'Switch reading',
    scope: 'Scope', authorised: 'Authorised', reason: 'Reason', positions_n: 'Positions supplied',
    pendings_n: 'Pendings supplied', ticket_sum: 'Ticket sum supplied', ticket: 'Ticket',
    symbol: 'Instrument', side: 'Side', volume_e6: 'Volume', price_minor: 'Price',
    kind: 'Kind', outcome: 'Outcome', request_id: 'Request', state: 'State',
    entry_minor: 'Entry', sl_minor: 'Stop', cost_minor: 'Close cost',
    realized_minor: 'Realised', high_water_minor: 'High-water', suggestion_minor: 'Suggestion',
    credit_minor: 'Credit', min_e6: 'Minimum', step_e6: 'Step', max_e6: 'Maximum',
  };
  const MONEY_FACTS = new Set(['price_minor', 'entry_minor', 'sl_minor', 'cost_minor',
                               'realized_minor', 'high_water_minor', 'suggestion_minor',
                               'credit_minor']);
  const VOLUME_FACTS = new Set(['volume_e6', 'min_e6', 'step_e6', 'max_e6']);
  const KIND_LABELS = {
    clock: 'Clock pair', mode: 'Master switch', authorisation: 'Authorisation', restart: 'Restart',
    reconcile: 'Reconciliation', pending: 'Pending intent', pending_outcome: 'Pending outcome',
    ack: 'Acknowledgement', reachability: 'Reachability', position: 'Position', stop: 'Stop',
    partial: 'Partial close', trail: 'Trailing', hedge: 'Hedge unwind', size: 'Size grid',
    entry: 'Entry question',
  };
  const REFUSAL_KINDS = {
    clock: 'Clock pair', mode: 'Master switch', authorisation: 'Authorisation', restart: 'Restart',
    reconcile: 'Reconciliation', pending: 'Pending intent', pending_outcome: 'Pending outcome',
    ack: 'Acknowledgement', reachability: 'Reachability', position: 'Position', stop: 'Stop',
    partial: 'Partial close', trail: 'Trailing', hedge: 'Hedge unwind', size: 'Size grid',
    entry: 'Entry question',
  };
  const METERS = [
    ['entries', 'Entry questions', 'Answered in one fixed reason order'],
    ['entries_refused', 'Refused by a gate', 'The first reason that holds is the only answer'],
    ['positions_unprotected', 'Positions with no stop', 'Each one vetoes every new entry'],
    ['partials_below_minimum', 'Residuals below minimum', 'Refused, never rounded up or snapped'],
    ['trails_frozen', 'Trails frozen', 'The allowance is spent, so the rule stops suggesting'],
    ['hedges_netting_refused', 'Hedge nettings refused', 'One leg may never net the other'],
  ];

  const sym = (code) => (NAMES[code] ? NAMES[code] + ' (' + code + ')' : String(code));
  const money = (cents) => {
    if (typeof cents !== 'number' || !Number.isInteger(cents)) return String(cents);
    const sign = cents < 0 ? '\u2212' : '';
    const absolute = Math.abs(cents);
    return sign + '$' + Math.floor(absolute / 100) + '.' + String(absolute % 100).padStart(2, '0');
  };
  const signed = (cents) => (typeof cents === 'number' && cents > 0 ? '+' + money(cents)
                             : money(cents));
  const lots = (e6) => {
    if (typeof e6 !== 'number' || !Number.isInteger(e6)) return String(e6);
    return (e6 / data.lot_e6) + ' lot' + (e6 === data.lot_e6 ? '' : 's');
  };
  const counterLabel = (name) => {
    const words = name.split('_').join(' ');
    return words.charAt(0).toUpperCase() + words.slice(1);
  };
  const word = (value, fallback) => (value === null || value === undefined || value === ''
                                     ? fallback : String(value));
  const yesNo = (value) => (value === true ? 'yes' : value === false ? 'no' : 'not proved');
  const tone = (outcome) => (GOOD.has(outcome) ? 'good' : SOFT.has(outcome) ? 'ghost' : 'caution');
  const title = (outcome) => (outcomes[outcome] ? outcomes[outcome][0] : String(outcome));
  const note = (outcome) => (outcomes[outcome] ? outcomes[outcome][1] : '');
  const reasonTitle = (code) => (reasons[code] ? reasons[code] : code.split('_').join(' '));
  const sectionOf = (index) => sections.find((s) => index >= s.first && index <= s.last) || null;
  const splitList = (joined) => (joined ? joined.split('|') : []);
  const evidenceOf = (frame) => evidence.slice(0, frame.view.evidence_n);
  const refusalsOf = (frame) => refusals.slice(0, frame.view.refusals_n);
  const emptyRow = (span, text) => {
    const row = el('tr'), cell = el('td', text, 'wrap');
    cell.colSpan = span;
    row.append(cell);
    return row;
  };

  function factText(name, key, value) {
    if (value === null || value === undefined) return 'not supplied';
    if (typeof value === 'boolean') return value ? 'yes' : 'no';
    if (MONEY_FACTS.has(key)) return money(value);
    if (VOLUME_FACTS.has(key)) return lots(value);
    if (key === 'symbol') return sym(value);
    if (key === 'at_s') return 't' + value;
    if (typeof value !== 'number' && typeof value !== 'string') return String(value);
    return String(value);
  }

  function evidenceDetail(entry) {
    const parts = [];
    for (const key of Object.keys(entry)) {
      if (key === 'at_s' || key === 'kind') continue;
      const value = entry[key];
      if (value === null || value === undefined) continue;
      if (typeof value === 'boolean') { parts.push(FACT_LABELS[key] || key.split('_').join(' '));
                                        continue; }
      const text = MONEY_FACTS.has(key) ? money(value)
                   : VOLUME_FACTS.has(key) ? lots(value)
                   : key === 'symbol' ? String(value)
                   : String(value);
      parts.push((FACT_LABELS[key] || key.split('_').join(' ')) + ' ' + text);
    }
    return parts.length ? parts.join(' · ') : 'recorded';
  }

  // --- static chrome ------------------------------------------------------------------------------
  const last = frames[frames.length - 1];
  by('hero-refusals').textContent = String(refusalsOf(last).length);
  by('hero-armed').textContent = last.view.armed ? 'armed' : 'not armed';
  by('section-count').textContent = sections.length + ' sections · ' + frames.length
                                    + ' supplied facts';
  by('counter').textContent = frames.length + ' facts';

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
    const option = el('option', frame.index + '. t' + frame.at_s);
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

  function renderGate(frame) {
    const view = frame.view;
    const skew = view.skew;
    const tolerance = 'inside ' + data.skew_max_s + ' seconds inclusive';
    dl(by('gate-list'), [
      ['Fixture second', 't' + view.at_s],
      ['Measured skew', skew === null ? 'not measured' : skew + ' seconds',
       skew === null ? '' : (view.sound ? 'pos' : 'neg')],
      ['Clock', view.sound === null ? 'not proved' : (view.sound ? 'sound' : 'unsound'),
       view.sound === true ? 'pos' : (view.sound === false ? 'neg' : '')],
      ['Master switch', view.mode, view.mode === 'paper' ? 'pos' : 'neg'],
      ['Arming context', String(view.context)],
      ['Armed', view.armed ? 'armed' : 'not armed', view.armed ? 'pos' : 'neg'],
      ['Reconciled', yesNo(view.reconciled), view.reconciled === true ? 'pos' : ''],
      ['Broker', view.reachable === null ? 'not proved'
                 : (view.reachable ? 'reachable' : 'unreachable'),
       view.reachable === true ? 'pos' : (view.reachable === false ? 'neg' : '')],
      ['Authorised scopes', splitList(view.authorized).join(', ') || 'none'],
      ['Realised', signed(view.realized), view.realized >= 0 ? 'pos' : 'neg'],
      ['Costs paid', money(view.costs)],
    ]);
    by('gate-note').textContent = view.armed
      ? 'Every gate holds at once, so a hypothetical entry may be evaluated. Evaluated is not sent: '
        + 'this walkthrough has no send path at all.'
      : 'At least one gate does not hold, so an entry question is answered with the first reason '
        + 'that blocks it. The skew tolerance is ' + tolerance + ', and only a reconciliation that '
        + 'agrees with the book can re-arm it.';
  }

  function renderFact(frame) {
    const order = FACT_ORDER[frame.name] || Object.keys(frame.facts).sort();
    dl(by('fact-list'), order.map((key) => [
      FACT_LABELS[key] || key.split('_').join(' '),
      factText(frame.name, key, frame.facts[key]),
    ]));
    by('reason-list').replaceChildren(...frame.reasons.map((subject, i) => {
      const item = el('li');
      item.append(el('span', reasonTitle(frame.judgement[i]), 'tag bad'),
                  el('span', subject, 'small'));
      return item;
    }));
    const verdict = by('fact-verdict');
    verdict.textContent = title(frame.outcome);
    verdict.className = 'badge ' + tone(frame.outcome);
    by('fact-note').textContent = note(frame.outcome);
  }

  function renderScope(frame) {
    const view = frame.view;
    const unprotected = splitList(view.unprotected);
    const outstanding = splitList(view.outstanding);
    const unresolved = splitList(view.unresolved);
    const frozen = frame.positions.filter((row) => row[8]).map((row) => String(row[0]));
    dl(by('scope-list'), [
      ['Positions with no stop', unprotected.join(', ') || 'none', unprotected.length ? 'neg' : 'pos'],
      ['Outstanding pendings', outstanding.join(', ') || 'none', outstanding.length ? 'neg' : ''],
      ['Unresolved requests', unresolved.join(', ') || 'none', unresolved.length ? 'neg' : 'pos'],
      ['Frozen trails', frozen.join(', ') || 'none', frozen.length ? 'neg' : ''],
      ['Open tickets', String(view.positions)],
    ]);
    const badge = by('scope-badge');
    const open = unprotected.length + outstanding.length + unresolved.length + frozen.length;
    badge.textContent = open ? open + ' to watch' : 'nothing to watch';
    badge.className = 'badge ' + (open ? 'caution' : 'good');
    by('scope-note').textContent = open
      ? 'Each of these is a fact about the book, not an action. An unprotected position vetoes new '
        + 'entries while its own management stays on; an outstanding pending blocks a second intent '
        + 'on its own symbol; a lost acknowledgement leaves its request unresolved rather than '
        + 'assumed filled; a frozen trail stops suggesting instead of sending.'
      : 'Nothing is outstanding, so no gate is held open by an unsettled fact.';
  }

  function renderPositions(frame) {
    const body = by('position-rows');
    const rows = frame.positions;
    body.replaceChildren(...(rows.length ? rows.map((row) => {
      const tr = el('tr');
      if (row[5] === null) tr.className = 'latched';
      tr.append(el('td', String(row[0]), 'num'), el('td', sym(row[1])), el('td', row[2]),
                el('td', lots(row[3]), 'num'), el('td', money(row[4]), 'num'),
                el('td', row[5] === null ? 'no proved stop' : money(row[5]), 'num'),
                el('td', row[6] === null ? 'no trail' : money(row[6]), 'num'),
                el('td', row[7] + ' of ' + data.trail_allowance, 'num'),
                el('td', row[8] ? 'frozen' : 'live', 'num'));
      return tr;
    }) : [emptyRow(9, 'No ticket is open at this step.')]));
    const badge = by('position-badge');
    badge.textContent = rows.length ? rows.length + ' open' : 'flat';
    badge.className = 'badge ' + (rows.length ? 'ghost' : 'good');
    const unprotected = rows.filter((row) => row[5] === null).length;
    by('position-note').textContent = rows.length
      ? 'Tickets are always listed in ticket order, never in arrival order. '
        + (unprotected ? unprotected + ' of them ha' + (unprotected === 1 ? 's' : 've')
                       + ' no proved stop and veto' + (unprotected === 1 ? 's' : '')
                       + ' every new entry.'
                       : 'Every open ticket carries a proved stop.')
      : 'Nothing is open, so no ticket vetoes an entry and no trail has anything to confirm.';
  }

  function renderGrid(frame) {
    const body = by('grid-rows');
    // The grids observed so far, read back from this frame's own adopted-evidence ledger: a disputed
    // re-read is a refusal, so it never appears here and never replaces an observed grid.
    const sizes = {};
    for (const row of evidenceOf(frame)) {
      if (row.kind === 'size') {
        sizes[row.symbol] = { min_e6: row.min_e6, step_e6: row.step_e6, max_e6: row.max_e6 };
      }
    }
    const names = data.symbols.filter((name) => name in sizes);
    body.replaceChildren(...(names.length ? names.map((name) => {
      const tr = el('tr');
      tr.append(el('td', sym(name)), el('td', lots(sizes[name].min_e6), 'num'),
                el('td', lots(sizes[name].step_e6), 'num'),
                el('td', lots(sizes[name].max_e6), 'num'));
      return tr;
    }) : [emptyRow(4, 'No size grid has been observed yet.')]));
    const badge = by('grid-badge');
    badge.textContent = names.length + ' of ' + data.symbols.length + ' observed';
    badge.className = 'badge ' + (names.length === data.symbols.length ? 'good' : 'ghost');
    by('grid-note').textContent = names.length
      ? 'A residual and an entry volume are both judged against this grid. A minimum that is not a '
        + 'whole number of its own steps is malformed, and a re-read that disagrees is refused '
        + 'rather than adopted.'
      : 'Without an observed grid no volume can be judged, so every entry question on that symbol '
        + 'is refused as unobserved rather than assumed acceptable.';
  }

  function renderRefusals(frame) {
    const rows = refusalsOf(frame);
    by('refusal-rows').replaceChildren(...(rows.length ? rows.map((row) => {
      const tr = el('tr');
      tr.append(el('td', 't' + row.at_s, 'num'),
                el('td', REFUSAL_KINDS[row.kind] || row.kind),
                el('td', row.ticket === null || row.ticket === undefined ? '—'
                           : String(row.ticket), 'num'),
                el('td', reasonTitle(row.reason)), el('td', row.subject, 'wrap'));
      return tr;
    }) : [emptyRow(5, 'Nothing has been refused yet.')]));
    const badge = by('refusal-badge');
    badge.textContent = rows.length + ' refusal' + (rows.length === 1 ? '' : 's');
    badge.className = 'badge ' + (rows.length ? 'caution' : 'ghost');
  }

  function renderEvidence(frame) {
    const rows = evidenceOf(frame);
    by('evidence-rows').replaceChildren(...(rows.length ? rows.map((row) => {
      const tr = el('tr');
      tr.append(el('td', 't' + row.at_s, 'num'),
                el('td', KIND_LABELS[row.kind] || row.kind),
                el('td', evidenceDetail(row), 'wrap'));
      return tr;
    }) : [emptyRow(3, 'Nothing has been adopted yet.')]));
    const badge = by('evidence-badge');
    badge.textContent = rows.length + ' adopted';
    badge.className = 'badge ' + (rows.length ? 'good' : 'ghost');
  }

  function renderCounts(frame) {
    const counts = frame.counts;
    by('meters').replaceChildren(...METERS.map(([key, label, hint]) => {
      const value = counts[key] || 0;
      const metric = el('div', undefined, 'metric' + (value ? ' hot' : ' cool'));
      metric.append(el('small', label), el('strong', String(value)), el('span', hint));
      return metric;
    }));
    by('count-rows').replaceChildren(...data.counter_order.map((key) => {
      const tr = el('tr');
      tr.append(el('td', counterLabel(key)), el('td', String(counts[key]), 'num'));
      return tr;
    }));
  }

  function render(frame) {
    const section = sectionOf(frame.index);
    by('arrival').textContent = 'FACT ' + frame.index + ' OF ' + frames.length + ' · t'
                                + frame.at_s + (section ? ' · SECTION '
                                + String(sections.indexOf(section) + 1).padStart(2, '0') : '');
    const status = by('status');
    status.textContent = statuses[frame.status] ? statuses[frame.status][0] : frame.status;
    status.className = 'badge ' + (frame.status === data.status_ready ? 'good' : 'caution');
    by('event-title').textContent = title(frame.outcome);
    by('event-note').textContent = note(frame.outcome);
    by('event-code').textContent = frame.name + ' ' + JSON.stringify(frame.facts) + ' -> '
                                   + frame.outcome;
    renderGate(frame);
    renderFact(frame);
    renderScope(frame);
    renderPositions(frame);
    renderGrid(frame);
    renderRefusals(frame);
    renderEvidence(frame);
    renderCounts(frame);
    stepButtons.forEach((button) => {
      button.classList.toggle('active', Number(button.dataset.index) === frame.index);
    });
    caseButtons.forEach((button) => {
      const active = section !== null && Number(button.dataset.first) === section.first;
      button.classList.toggle('active', active);
    });
    by('jump').value = String(frame.index);
    by('previous').disabled = frame.index <= 1;
    by('next').disabled = frame.index >= frames.length;
  }

  let current = 1;
  function show(next, focus) {
    const index = Math.min(frames.length, Math.max(1, next));
    current = index;
    render(frames[index - 1]);
    if (focus) by('event-title').focus();
  }
  by('previous').addEventListener('click', () => show(current - 1));
  by('next').addEventListener('click', () => show(current + 1));
  by('jump').addEventListener('change', (event) => show(Number(event.target.value)));
  by('see-limits').addEventListener('click', () => {
    const firstRefusal = frames.find((frame) => !GOOD.has(frame.outcome)
                                                && !SOFT.has(frame.outcome));
    show(firstRefusal ? firstRefusal.index : 1, true);
  });
  document.addEventListener('keydown', (event) => {
    if (event.target instanceof HTMLSelectElement || event.target instanceof HTMLInputElement) return;
    if (event.key === 'ArrowRight') { event.preventDefault(); show(current + 1); }
    if (event.key === 'ArrowLeft') { event.preventDefault(); show(current - 1); }
    if (event.key === 'Home') { event.preventDefault(); show(1, true); }
    if (event.key === 'End') { event.preventDefault(); show(frames.length, true); }
  });
  show(1);
})();
