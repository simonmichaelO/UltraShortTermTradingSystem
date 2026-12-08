(() => {
  'use strict';
  const data = JSON.parse(document.getElementById('workbench-data').textContent);
  const byId = id => document.getElementById(id);
  const make = (tag, text, className) => {
    const node = document.createElement(tag);
    if (text != null) node.textContent = text;
    if (className) node.className = className;
    return node;
  };
  const NS = 'http://www.w3.org/2000/svg';
  function svgEl(tag, attrs = {}, text = null) {
    const node = document.createElementNS(NS, tag);
    Object.entries(attrs).forEach(([key, val]) => node.setAttribute(key, val));
    if (text != null) node.textContent = text;
    return node;
  }
  const icon = type => {
    const node = svgEl('svg', {class: 'icon', 'aria-hidden': 'true'});
    node.append(svgEl('use', {href: `#icon-${type}`}));
    return node;
  };
  const currency = new Intl.NumberFormat('en-US', {style: 'currency', currency: 'USD'});
  const usd = (cents, signed = false) => {
    if (cents === null || cents === undefined) return 'Unavailable';
    return `${cents < 0 ? '−' : cents > 0 && signed ? '+' : ''}${currency.format(Math.abs(cents) / 100)}`;
  };
  const lot = volume => (volume / 1_000_000).toFixed(2);
  const time = s => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
  const tone = n => n > 0 ? 'positive' : n < 0 ? 'negative' : '';
  const badge = (text, style) => make('span', text, `badge badge-${style}`);
  const labels = Object.freeze({
    paper_busy: 'Paper slot occupied', wide_spread: 'Wide spread', gap_before_fill: 'Expired on a missing quote',
    stop_crossed_before_fill: 'Invalidated before modeled entry', outside_entry_window: 'Too late for the tape',
    daily_drawdown: 'Daily drawdown latch', daily_target: 'Daily target latch', entry_budget: 'Below model budget',
    single_risk: 'Per-position risk', aggregate_risk: 'Aggregate risk', margin_cap: 'Projected margin',
    entry_drawdown: 'Modeled entry drawdown', invalid_model: 'Invalid size',
    stop: 'Stop', objective: 'Objective', time_limit: 'Time limit', end_of_tape: 'Tape end',
    unresolved_entry: 'Unresolved entry intent', broker_day_unverified: 'Fresh day evidence required',
    fresh_close_proof_required: 'Fresh close evidence required', close_in_flight: 'Close still in flight',
    fresh_book_or_arm_required: 'Fresh book check or mock arm required', single_cap: 'Per-position loss cap',
    loss_cap: 'Aggregate loss cap', symbol_not_selected: 'Wrong selected instrument', slots_occupied: 'No free fixture slot',
    residual_grid_review: 'Residual volume grid review', residual_protection_unconfirmed: 'Residual stop unconfirmed',
  });
  const nameOf = code => labels[code] || code.replaceAll('_', ' ');
  const nav = Array.from(document.querySelectorAll('[data-nav]'));
  const views = Array.from(document.querySelectorAll('[data-view]'));
  function navigate(key) {
    const target = views.find(view => view.dataset.view === key);
    const navItem = nav.find(item => item.dataset.nav === key);
    if (!target || !navItem) return;
    views.forEach(view => { view.hidden = view !== target; });
    nav.forEach(item => item.removeAttribute('aria-current'));
    navItem.setAttribute('aria-current', 'page');
    byId('crumb-current').textContent = navItem.textContent.trim();
    window.scrollTo(0, 0);
    target.querySelector('h1').focus({preventScroll: true});
  }
  nav.forEach(item => item.addEventListener('click', () => navigate(item.dataset.nav)));
  document.querySelectorAll('[data-go]').forEach(item => item.addEventListener('click', () => navigate(item.dataset.go)));

  function stat(label, value, hint, glyph, style = '') {
    const card = make('article', null, 'stat');
    const head = make('p', null, 'stat-head');
    const tile = make('span', null, 'stat-icon');
    tile.append(icon(glyph));
    head.append(tile, make('span', label));
    card.append(head, make('strong', value, style), make('small', hint));
    return card;
  }

  function chart(root, run, suffix, withCursor = false) {
    const width = 700, height = 235, left = 73, top = 15, bottom = 196, right = 682;
    const observed = run.marks.filter(n => n !== null);
    const min = Math.min(data.start, ...observed), max = Math.max(data.start, ...observed);
    const interval = Math.max(100, Math.ceil((max - min) / 320) * 100);
    const lo = Math.floor(min / interval) * interval - interval / 2;
    const hi = Math.ceil(max / interval) * interval + interval / 2;
    const x = s => left + (right - left) * s / (data.duration - 1);
    const y = n => bottom - (bottom - top) * (n - lo) / (hi - lo);
    const fmt = p => p.toFixed(2);
    const svg = svgEl('svg', {viewBox: `0 0 ${width} ${height}`, role: 'img',
      'aria-label': `Paper equity by second. ${run.observed} of ${data.duration} seconds observed. ${run.gaps.length ? 'Missing quotes are left unmarked.' : 'No missing quotes.'}`});
    const defs = svgEl('defs');
    const gapPattern = svgEl('pattern', {id: `gap-${suffix}`, width: 8, height: 8, patternUnits: 'userSpaceOnUse'});
    gapPattern.append(svgEl('path', {d: 'M0 8 8 0m-2 10 4-4M-2 2 2-2', stroke: '#cfad71', 'stroke-width': 1.1, opacity: .52}));
    const fill = svgEl('linearGradient', {id: `ink-${suffix}`, x1: 0, y1: 0, x2: 0, y2: 1});
    fill.append(svgEl('stop', {offset: 0, 'stop-color': '#b49cf4', 'stop-opacity': .34}),
                svgEl('stop', {offset: 1, 'stop-color': '#eee8fb', 'stop-opacity': .07}));
    defs.append(gapPattern, fill);
    svg.append(defs);
    for (let i = 0; i <= 4; i++) {
      const n = lo + (hi - lo) * i / 4, yy = y(n);
      svg.append(svgEl('line', {class: 'gridline', x1: left, y1: yy, x2: right, y2: yy}),
        svgEl('text', {x: left - 9, y: yy + 4, 'text-anchor': 'end'}, `$${Math.round(n / 100).toLocaleString('en-US')}`));
    }
    for (const [a,b] of run.gaps) {
      svg.append(svgEl('rect', {class: 'quote-gap', x: x(a), y: top, width: x(Math.min(b, data.duration - 1)) - x(a),
        height: bottom - top, fill: `url(#gap-${suffix})`}));
    }
    for (const t of [0, 90, 180, 270, data.duration - 1]) {
      svg.append(svgEl('text', {x: x(t), y: bottom + 24, 'text-anchor': 'middle'}, time(t)));
    }
    let segment = [];
    const flush = () => {
      if (!segment.length) return;
      const line = segment.map(([s,n], i) => `${i ? 'L' : 'M'}${fmt(x(s))} ${fmt(y(n))}`).join('');
      const base = `L${fmt(x(segment.at(-1)[0]))} ${bottom}L${fmt(x(segment[0][0]))} ${bottom}Z`;
      svg.append(svgEl('path', {class: 'equity-fill', d: line + base, fill: `url(#ink-${suffix})`}),
                 svgEl('path', {class: 'chart-curve', d: line}));
      if (segment.length === 1) {
        const [[s, n]] = segment;
        svg.append(svgEl('circle', {cx: x(s), cy: y(n), r: 2.5, fill: '#7555d3'}));
      }
      segment = [];
    };
    run.marks.forEach((n,s) => { if (n === null) flush(); else segment.push([s,n]); });
    flush();
    const cursor = svgEl('line', {class: 'chart-cursor', y1: top, y2: bottom});
    const point = svgEl('circle', {class: 'chart-point', r: 4});
    if (withCursor) svg.append(cursor, point);
    root.replaceChildren(svg);
    return second => {
      const xx = x(second), cents = run.marks[second];
      cursor.setAttribute('x1', xx);
      cursor.setAttribute('x2', xx);
      point.setAttribute('visibility', cents === null ? 'hidden' : 'visible');
      if (cents !== null) {
        point.setAttribute('cx', xx);
        point.setAttribute('cy', y(cents));
      }
    };
  }

  function tradeRow(t) {
    const tr = make('tr');
    tr.append(make('td', `${time(t.start)} → ${time(t.end)}`),
      make('td', t.side === 'buy' ? 'Long' : 'Short'), make('td', (t.size / 100).toFixed(2), 'num'),
      make('td', nameOf(t.reason)), make('td', usd(t.fee), 'num'), make('td', usd(t.net, true), `num ${tone(t.net)}`));
    return tr;
  }

  const defaultRun = data.cases['EURUSD:baseline:0:0'];
  byId('home-stats').replaceChildren(
    stat('Ending paper equity', usd(defaultRun.ending), `Starts at ${usd(data.start)} virtual cash`, 'chart'),
    stat('After-cost P/L', usd(defaultRun.closed_net, true), 'Closed paper trades only', 'gauge', tone(defaultRun.closed_net)),
    stat('Closed trades', defaultRun.trades.length, `${defaultRun.wins} winning trades`, 'stack'),
    stat('Tape coverage', `${defaultRun.observed} / ${data.duration}`, 'Observed seconds', 'clock'),
  );
  chart(byId('home-chart'), defaultRun, 'home');

  const symbol = byId('symbol'), scenario = byId('scenario'), entry = byId('entry-delay'), exit = byId('exit-delay');
  const range = byId('second');
  data.symbols.forEach(s => symbol.add(new Option(s, s)));
  data.scenarios.forEach(s => scenario.add(new Option(s.label, s.key)));
  let picked, cursorAt;
  function showPoint() {
    const sec = Number(range.value), mark = picked.marks[sec];
    const text = mark === null ? `${time(sec)} · No quote; no equity mark` : `${time(sec)} · Paper marked equity ${usd(mark)}`;
    range.setAttribute('aria-valuetext', text);
    byId('point-readout').textContent = text;
    cursorAt(sec);
  }
  function detail(label, value) {
    const row = make('div');
    row.append(make('dt', label), make('dd', value));
    return row;
  }
  function showReplay() {
    const tape = data.scenarios.find(s => s.key === scenario.value);
    picked = data.cases[`${symbol.value}:${tape.key}:${entry.value}:${exit.value}`];
    const reference = data.cases[`${symbol.value}:${tape.key}:0:0`];
    const {trades, reasons, open_, ending, closed_net, observed, drawdown} = picked;
    byId('case-note').textContent = `${tape.note} Seed ${data.seed} · ${usd(data.start)} starting paper cash.`;
    byId('replay-stats').replaceChildren(
      stat('Ending paper mark', usd(ending), ending === null ? 'No final observation' : open_ ? 'Includes an open paper position' : 'Last observed equity', 'chart'),
      stat('Realized paper P/L', usd(closed_net, true), 'After modeled costs', 'gauge', tone(closed_net)),
      stat('Closed trades', trades.length, `${picked.wins} winning trades`, 'stack'),
      stat('Observed seconds', `${observed} / ${data.duration}`, `${data.duration - observed} missing`, 'clock'),
    );
    byId('replay-chart-title').textContent = `${symbol.value} · Paper equity`;
    byId('gap-label').textContent = `${data.duration - observed} missing seconds`;
    cursorAt = chart(byId('replay-chart'), picked, 'replay', true);
    showPoint();
    const blocked = Object.values(reasons).reduce((a,b) => a + b, 0);
    const strongest = Object.entries(reasons).sort((a,b) => b[1] - a[1])[0];
    byId('replay-details').replaceChildren(
      detail('Closed P/L vs. 0 s', usd(closed_net - reference.closed_net, true)),
      detail('Modeled max drawdown', `${(drawdown / 100).toFixed(2)}%`),
      detail('Signals without a fill', blocked),
      detail('Most common reason', strongest ? nameOf(strongest[0]) : 'None'),
      detail('Cash, excluding marks', usd(picked.cash)),
    );
    byId('open-note').hidden = !open_;
    byId('open-note').textContent = !open_ ? '' : `${(open_.steps / 100).toFixed(2)} paper lots still open. ${usd(open_.risk)} modeled loss / ${usd(open_.margin)} margin retained. An unpriced exit is not a closed trade.`;
    byId('trade-count').textContent = `${trades.length} closed`;
    if (trades.length) {
      byId('trades').replaceChildren(...trades.map(tradeRow));
    } else {
      const row = make('tr'), cell = make('td', 'No closed trades in this run.', 'table-empty');
      cell.colSpan = 6;
      row.append(cell);
      byId('trades').replaceChildren(row);
    }
  }
  [symbol, scenario, entry, exit].forEach(input => input.addEventListener('change', showReplay));
  range.addEventListener('input', showPoint);
  showReplay();
  byId('exit-cases').replaceChildren(...data.exits.map(item => {
    const tr = make('tr');
    tr.append(make('td', item.label), make('td', `${item.trigger}s → ${item.eligible}s → ${item.priced === null ? 'No price' : `${item.priced}s`}`),
      make('td', item.missing, 'num'), make('td', item.net === null ? 'Open' : usd(item.net, true), `num ${tone(item.net)}`));
    return tr;
  }));

  let currentStep = 0;
  const frames = data.portfolio, steps = [];
  const prev = byId('prev-step'), next = byId('next-step');
  const stepNum = n => String(n).padStart(2, '0');
  function rowOf(value) {
    const tr = make('tr');
    const opening = value.kind === 'position';
    const state = opening ? badge(value.side === 'buy' ? 'Long' : 'Short', 'neutral') : badge('Unresolved', 'amber');
    const stateCell = make('td');
    stateCell.append(state);
    tr.append(make('td', `${opening ? 'Ticket' : 'Intent'} ${value.key}`), make('td', value.symbol), stateCell,
      make('td', lot(value.volume_e6), 'num'), make('td', usd(value.loss_cents), 'num'), make('td', usd(value.margin_cents), 'num'));
    return tr;
  }
  function budget(label, value, cap) {
    const over = value > cap;
    const wrap = make('div', null, over ? 'budget over' : 'budget');
    const meter = make('div', null, 'meter');
    meter.setAttribute('aria-hidden', 'true');
    const fill = make('span');
    fill.style.width = `${Math.min(100, value * 100 / cap)}%`;
    meter.append(fill);
    wrap.append(make('p', label), make('strong', `${usd(value)} / ${usd(cap)}`, over ? 'negative' : ''),
      make('small', over ? 'Above cap' : value === cap ? 'At the cap' : 'Within cap'), meter);
    return wrap;
  }
  function showStep(index) {
    if (index < 0 || index >= frames.length) return;
    currentStep = index;
    const frame = frames[index], current = frame.totals;
    const blocked = frame.assessment === 'blocked';
    byId('event-badge').className = `badge badge-${blocked ? 'amber' : 'success'}`;
    byId('event-badge').textContent = blocked ? 'Candidate blocked' : 'Fits fixture only';
    byId('event-title').textContent = frame.title;
    byId('event-note').textContent = frame.description;
    byId('event-time').textContent = `MOCK EVENT ${stepNum(index + 1)} · t=${frame.at}s`;
    byId('step-counter').textContent = `${stepNum(index + 1)} / ${stepNum(frames.length)}`;
    steps.forEach((button,i) => i === index ? button.setAttribute('aria-current', 'step') : button.removeAttribute('aria-current'));
    prev.disabled = index === 0;
    next.disabled = index === frames.length - 1;
    byId('risk-stats').replaceChildren(
      stat('Fictional equity', usd(frame.equity), 'Independent account mark', 'gauge'),
      stat('Close realized P/L', usd(frame.close_realized, true), 'Closed slices only', 'chart', tone(frame.close_realized)),
      stat('EURUSD buy still open', `${lot(frame.open)} lots`, `${lot(frame.closed)} lots closed`, 'stack'),
    );
    byId('budgets').replaceChildren(...[
      ['single', 'Per-position loss · 10%'], ['loss', 'Aggregate loss · 40%'], ['margin', 'Projected margin · 70%'],
    ].map(([key,title]) => budget(title, current.projected[key], current.caps[key])));
    const issues = [...current.vetoes, ...frame.gates];
    byId('gates').replaceChildren(...(issues.length ? issues.map(code => make('li', nameOf(code), 'badge badge-amber')) :
      [make('li', 'No veto in this fixture; live actions remain disabled.', 'badge badge-success')]));
    byId('exposures').replaceChildren(...frame.rows.map(rowOf));
    byId('exposure-total').textContent = `${usd(current.loss)} risk / ${usd(current.margin)} margin held`;
  }
  frames.forEach((frame,i) => {
    const button = make('button', null, 'step');
    button.type = 'button';
    button.append(make('span', stepNum(i + 1), 'step-index'), make('span', frame.title));
    button.addEventListener('click', () => showStep(i));
    const li = make('li');
    li.append(button);
    byId('steps').append(li);
    steps.push(button);
  });
  prev.addEventListener('click', () => showStep(currentStep - 1));
  next.addEventListener('click', () => showStep(currentStep + 1));
  byId('candidate-tag').textContent = `${data.candidate.symbol} · ${lot(data.candidate.volume)} lots`;
  showStep(0);
})();
