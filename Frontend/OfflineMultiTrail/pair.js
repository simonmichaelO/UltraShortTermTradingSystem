(() => {
  'use strict';
  const by = id => document.getElementById(id);
  const data = JSON.parse(by('pair-data').textContent);
  const SVG = 'http://www.w3.org/2000/svg';
  const el = (type, text, cls) => {
    const node = document.createElement(type);
    if (text != null) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  };
  const svg = (type, attrs) => {
    const node = document.createElementNS(SVG, type);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
    return node;
  };
  const money = cents => `$${(Math.abs(cents) / 100).toFixed(2)}`;
  const signed = cents => `${cents < 0 ? '\u2212' : cents > 0 ? '+' : ''}${money(cents)}`;
  const lots = e6 => `${(e6 / 1_000_000).toFixed(2)} lots`;
  const order = i => String(i + 1).padStart(2, '0');
  const legName = l => `#${l.ticket_id} ${l.side}`;
  const reasons = {
    trail_target_suggested:'Suggested a tighter stop', proposal_pending:'Held \u00b7 a proposal is unresolved',
    no_current_quote:'Held \u00b7 no current quote', quote_unusable:'Held \u00b7 quote not executable',
    gain_below_minimum:'Held \u00b7 below the minimum gain', no_improvement:'Held \u00b7 already at that price',
    would_widen:'Refused \u00b7 would widen the stop', off_grid:'Refused \u00b7 off the fixture grid',
    inside_executable_buffer:'Refused \u00b7 inside the executable buffer',
    signal_budget_exhausted:'Held \u00b7 shared fixture budget reached',
  };
  const outcomes = {
    proposal_not_applied:'Proposal recorded', proposal_basis_mismatch:'Refused by the record',
    prior_proposal_unresolved:'Refused \u00b7 already pending', current_stop_and_quote_needed:'Refused \u00b7 this leg needs proof',
    proposal_does_not_tighten:'Refused \u00b7 does not tighten', proposal_inside_executable_buffer:'Refused \u00b7 buffer',
    proposal_not_matched:'Refused \u00b7 not this leg', proposal_id_seen:'Refused \u00b7 request ID already seen',
  };
  const labels = {
    current_stop_read_needed:'Current residual stop proof needed', trailing_proposal_unverified:'Suggested trail not verified',
    proposal_still_unresolved:'Stop proposal unresolved', matched_quote_unusable:'Matched quote is not executable',
    quote_reached_last_stop:'Quote reached the stop \u00b7 outcome unknown', reported_stop_moved_back:'Wider stop reported',
    reported_stop_not_joined:'Stop report does not match this leg', residual_stop_unconfirmed:'Residual stop unconfirmed',
    residual_quantity_disputed:'Stop read has the wrong residual size', stop_read_needs_same_second_quote:'Same-second quote needed',
    stop_at_or_inside_quote_buffer:'Stop conflicts with quote buffer', stop_read_not_current_complete:'Stop read is stale or incomplete',
    current_account_read_needed:'Fresh whole-account read naming both stops needed',
    current_equity_mark_needed:'Independent equity mark needed',
    account_read_waits_for_stop:'Account read waits for both residual proofs',
    account_read_does_not_match_residuals:'Account read does not name both confirmed stops',
    pair_checkpoint_unavailable:'Multi-position checkpoint unavailable', trail_refused_to_widen:'Refused to widen a trailed stop',
    reopened_without_fresh_proof:'Restarted \u00b7 proof dropped', daily_drawdown:'Daily drawdown lock', daily_target:'Daily target lock',
  };
  const statuses = {blocked:'blocked \u00b7 no entry evaluated',
                    fits_offline_review:'evidence joined \u00b7 no entry evaluated'};
  let scene, index;

  function pairRow(name, value) {
    const row = el('div');
    row.append(el('dt', name), el('dd', value));
    return row;
  }
  function stopValue(id, title, price, note, subtype) {
    const box = el('div', null, `stop-value ${subtype || ''}`);
    box.id = id;
    box.append(el('h3', title), el('strong', price == null ? '\u2014' : String(price)), el('small', note));
    return box;
  }
  function metric(id, title, value, note) {
    const box = el('div', null, 'trail-metric');
    box.id = id;
    box.append(el('small', title), el('strong', value), el('span', note));
    return box;
  }
  function buildLeg(i) {
    const card = el('article', null, 'panel leg');
    card.id = `leg-${i}`;
    const head = el('div', null, 'panel-head');
    const titles = el('div');
    titles.append(el('p', null, 'eyebrow'), el('h2'));
    titles.firstChild.id = `leg-${i}-label`;
    titles.lastChild.id = `leg-${i}-title`;
    const flag = el('span', null, 'badge ghost');
    flag.id = `leg-${i}-status`;
    head.append(titles, flag);
    const values = el('div', null, 'stop-values leg-values');
    values.id = `leg-${i}-values`;
    const plot = svg('g', {id: `leg-${i}-plot`});
    const chart = svg('svg', {class:'trail-chart', viewBox:'0 0 320 92', role:'img',
                              'aria-labelledby': `leg-${i}-chart-label`});
    const title = svg('title', {id: `leg-${i}-chart-label`});
    title.textContent = 'Executable price path against this leg\u2019s confirmed and suggested stops';
    chart.append(title, plot);
    const note = el('p', null, 'quote-note');
    note.id = `leg-${i}-note`;
    const counts = el('dl', null, 'account-list');
    counts.id = `leg-${i}-counts`;
    const gates = el('ul', null, 'leg-flag gate-list');
    gates.id = `leg-${i}-gates`;
    card.append(head, values, chart, note, counts, gates);
    return card;
  }
  function chart(i, l, cls) {
    const plot = by(`leg-${i}-plot`);
    plot.replaceChildren();
    const d = l.last_decision;
    const target = d && d.kind === 'propose' ? d.target : null;
    const series = l.history.length ? l.history : (l.executable == null ? [] : [l.executable]);
    const levels = [l.confirmed, target, ...series].filter(p => typeof p === 'number');
    if (levels.length < 2) {
      const empty = svg('text', {x:160, y:50, 'text-anchor':'middle', class:'stop-label confirmed-label'});
      empty.textContent = 'No executable price recorded on this leg yet';
      plot.append(empty);
      return;
    }
    const lo = Math.min(...levels), hi = Math.max(...levels), span = Math.max(1, hi - lo);
    const x = k => 8 + (series.length < 2 ? 152 : (304 * k) / (series.length - 1));
    const y = p => 78 - (68 * (p - lo)) / span;
    for (const frac of [0, 0.5, 1]) plot.append(svg('line', {x1:8, x2:312, y1:10 + 68 * frac, y2:10 + 68 * frac, class:'grid-line'}));
    if (series.length > 1) {
      plot.append(svg('polyline', {class:`path ${cls}`, points:series.map((p, k) => `${x(k).toFixed(1)},${y(p).toFixed(1)}`).join(' ')}));
    }
    for (const [k, p] of series.entries()) plot.append(svg('circle', {cx:x(k).toFixed(1), cy:y(p).toFixed(1), r:2.4, class:`point ${cls}`}));
    const level = (price, klass, text, dy) => {
      if (typeof price !== 'number') return;
      const at = y(price);
      plot.append(svg('line', {x1:8, x2:312, y1:at.toFixed(1), y2:at.toFixed(1), class:klass}));
      const label = svg('text', {x:310, y:(at + dy).toFixed(1), 'text-anchor':'end', class:`stop-label ${klass.replace('-line', '-label')}`});
      label.textContent = text;
      plot.append(label);
    };
    level(l.confirmed, 'confirmed-line', `confirmed ${l.confirmed}`, -4);
    level(target, 'target-line', `suggested ${target}`, 11);
  }
  function renderLeg(i, l, v) {
    by(`leg-${i}-label`).textContent =
      `LEG ${i === 0 ? 'A' : 'B'} \u00b7 ${l.side.toUpperCase()} \u00b7 ${lots(l.open_e6)} OPEN`;
    by(`leg-${i}-title`).textContent = `${l.symbol} ${legName(l)}`;
    const flag = by(`leg-${i}-status`);
    flag.textContent = l.stop_fresh ? 'Current proof on this leg' : 'Protection not verified';
    flag.className = l.stop_fresh ? 'badge good' : 'badge caution';
    const d = l.last_decision, p = l.pending;
    const kind = d ? d.kind : 'none';
    by(`leg-${i}-values`).replaceChildren(
      stopValue(`leg-${i}-confirmed`, 'Confirmed stop', l.confirmed,
        l.stop_fresh ? `${l.confirmed_id ? `Applied ID ${l.confirmed_id}` : 'Anchor proof'} \u00b7 fresh on this leg`
                     : `Historical only \u00b7 fallback ${money(l.fallback_cents)}`,
        l.stop_fresh ? 'live' : 'stale'),
      stopValue(`leg-${i}-executable`, `Executable ${l.side === 'sell' ? 'ask' : 'bid'}`, l.executable,
        l.executable == null ? 'No current quote for this leg' : `Own side of the shared tape at t+${v.quote.captured_s}s`,
        l.executable == null ? 'stale' : ''),
      stopValue(`leg-${i}-target`, 'Suggested target', kind === 'propose' ? d.target : null,
        d ? reasons[d.reason] || d.reason : 'Nothing derived on this leg yet', kind === 'propose' ? 'suggested' : ''),
      stopValue(`leg-${i}-pending`, 'Pending proposal', p ? p.target_stop : null,
        p ? `Request #${p.request_id} \u00b7 ${l.receipt_s == null ? 'no receipt' : 'receipt seen'}` : 'No unresolved proposal',
        p ? 'pending' : ''),
    );
    chart(i, l, i === 0 ? '' : 'path-b');
    by(`leg-${i}-note`).textContent = d
      ? `t+${d.at_s}s \u00b7 ${reasons[d.reason] || d.reason}. Executable ${d.executable == null ? 'none' : d.executable}, ` +
        `distance ${d.trail || 'none'}, target ${d.target == null ? 'none' : d.target}, gain ${d.gain} against confirmed ` +
        `${d.confirmed}. ${d.outcome ? outcomes[d.outcome] || d.outcome : 'No request ID was consumed on this leg.'}` +
        (d.confirmed === l.confirmed ? '' :
         ` Recorded before this leg's last proof; the confirmed stop is now ${l.confirmed}.`)
      : `No suggestion has been derived on ${legName(l)} yet. Adaptive distance ${l.trail_points} points; ` +
        `after-cost break-even ${l.break_even}.`;
    by(`leg-${i}-counts`).replaceChildren(
      pairRow('Prices observed', String(l.counts.signals)),
      pairRow('Suggestions made', String(l.counts.proposals)),
      pairRow('Stops verified', String(l.counts.verified)),
      pairRow('Widenings refused', String(l.counts.refused_widen)),
      pairRow('Best stop ever confirmed', `${l.high_water} \u00b7 never regresses`),
      pairRow('After-cost break-even', `${l.break_even}${l.at_or_inside_break_even ? ' \u00b7 reached' : ' \u00b7 not reached'}`),
      pairRow('Net at confirmed stop', `${signed(l.net_at_confirmed_cents)} \u00b7 ${l.stop_fresh ? 'current proof' : 'historical model'}`),
      pairRow('Counted risk on this leg', `${money(l.managed_loss_cents)} \u00b7 floored at zero`),
      pairRow('Conservative fallback', `${money(l.fallback_cents)} \u00b7 used while unproved`),
    );
    by(`leg-${i}-gates`).replaceChildren(...(l.gates.length
      ? l.gates.map(code => el('li', labels[code] || code, 'badge caution'))
      : [el('li', `Leg ${i === 0 ? 'A' : 'B'} proved \u00b7 nothing pending`, 'badge ghost')]));
  }

  function render(i) {
    if (i < 0 || i >= scene.frames.length) return;
    index = i;
    const f = scene.frames[i], v = f.view, q = v.quote;
    const a = v.legs[0], b = v.legs[1];
    const proposed = v.request_rev - 971;
    by('counter').textContent = `${order(i)} / ${order(scene.frames.length - 1)}`;
    by('arrival').textContent = `T+${v.at_s}s \u00b7 JOURNAL #${f.rev}`;
    by('event-title').textContent = f.title;
    by('event-note').textContent = f.detail;
    by('event-code').textContent = f.code;
    by('status').textContent = statuses[v.status] || v.status;
    by('status').className = v.status === 'blocked' ? 'badge caution' : 'badge good';

    by('tape-status').textContent = v.quote_fresh ? 'Shared quote current' : 'No current shared quote';
    by('tape-status').className = v.quote_fresh ? 'badge good' : 'badge caution';
    by('tape-label').textContent = `ONE QUOTE \u00b7 TWO EXECUTABLE SIDES \u00b7 ${v.symbol}`;
    by('tape-values').replaceChildren(
      stopValue('tape-ask', 'Ask \u00b7 sell leg side', q ? q.ask : null,
        q ? `Leg A #${a.ticket_id} executes here \u00b7 distance ${a.trail_points} pts` : 'No quote recorded',
        q ? '' : 'stale'),
      stopValue('tape-bid', 'Bid \u00b7 buy leg side', q ? q.bid : null,
        q ? `Leg B #${b.ticket_id} executes here \u00b7 distance ${b.trail_points} pts` : 'No quote recorded',
        q ? '' : 'stale'),
      stopValue('tape-ids', 'Last request ID', v.request_rev,
        `${proposed} account-wide ${proposed === 1 ? 'ID' : 'IDs'} consumed by suggestions`, 'suggested'),
    );
    const crossed = v.legs.filter(l => l.gates.includes('quote_reached_last_stop')).map(legName);
    by('tape-note').textContent = q
      ? `Quote at t+${q.captured_s}s \u00b7 bid ${q.bid} / ask ${q.ask}. One observation serves both legs on opposite ` +
        `sides. Request IDs are account-wide and never reused or shared: #${a.ticket_id} and #${b.ticket_id} draw on ` +
        `one namespace. ${crossed.length ? ` Price reached the confirmed stop on ${crossed.join(' and ')}: no fill, ` +
        `release or P/L is inferred on either leg.` : 'Neither leg has been crossed by this quote.'}`
      : 'No current quote. Both legs keep their own last proof window, and neither can derive a suggestion.';

    renderLeg(0, a, v);
    renderLeg(1, b, v);

    const rows = [];
    for (const l of v.legs) for (const s of l.signals) rows.push(s);
    rows.sort((x, y) => x.at_s - y.at_s || x.ticket_id - y.ticket_id);
    by('ledger-rows').replaceChildren(...(rows.length ? rows : [null]).map(s => {
      const tr = el('tr');
      if (s == null) {
        const td = el('td', 'No price observed yet, so nothing has been derived on either leg.');
        td.colSpan = 7;
        tr.append(td);
        return tr;
      }
      const klass = s.kind === 'propose'
        ? (s.outcome === 'proposal_not_applied' ? 'ledger-propose' : 'ledger-refuse') : 'ledger-hold';
      const tag = el('td');
      const span = el('span', s.ticket_id === a.ticket_id ? 'A' : 'B', 'tag');
      tag.append(span);
      tr.append(el('td', `t+${s.at_s}`), tag,
        el('td', s.executable == null ? '\u2014' : String(s.executable), 'num'),
        el('td', s.trail ? `${s.trail} pts` : '\u2014', 'num'),
        el('td', s.target == null ? '\u2014' : String(s.target), 'num'),
        el('td', `${s.gain}`, 'num'),
        el('td', `${reasons[s.reason] || s.reason}${s.outcome ? ` \u00b7 ${outcomes[s.outcome] || s.outcome}` : ''}`, klass));
      return tr;
    }));

    by('netting-list').replaceChildren(
      pairRow('Counted risk \u00b7 both legs', `${money(v.trailed_loss_cents)} \u00b7 each floored at zero`),
      pairRow('Modeled lock on a leg', v.modeled_lock_cents ? `${money(v.modeled_lock_cents)} \u00b7 never credited` : money(0)),
      pairRow('Lock credits netted across legs', `${money(v.netted_lock_credits_cents)} \u00b7 always zero`),
      pairRow('Existing modeled total', `${money(v.projection.loss)} \u00b7 no candidate added`),
      pairRow('Total if the lock had been netted', `${money(v.projection.loss - v.modeled_lock_cents)} \u00b7 refused`),
      pairRow('Fictional cash \u00b7 realized P/L', `${money(v.cash_cents)} \u00b7 ${signed(v.realized_cents)}`),
      pairRow('Entry / exit fees paid', `${money(v.entry_fees_cents)} / ${money(v.exit_fees_cents)}`),
    );
    by('netting-rows').replaceChildren(...v.legs.map((l, k) => {
      const tr = el('tr');
      const tag = el('td');
      tag.append(el('span', k === 0 ? 'A' : 'B', 'tag'));
      tr.append(tag, el('td', String(l.entry_points), 'num'), el('td', String(l.break_even), 'num'),
        el('td', `${l.confirmed}${l.stop_fresh ? '' : ' \u00b7 unproved'}`, 'num'),
        el('td', signed(l.net_at_confirmed_cents), 'num'),
        el('td', l.modeled_lock_cents ? `${money(l.modeled_lock_cents)}` : '\u2014', 'num'),
        el('td', money(l.managed_loss_cents), 'num'));
      return tr;
    }));

    const fresh = v.legs.filter(l => l.stop_fresh).length;
    by('risk-note').textContent = `${fresh} of 2 legs hold a current stop proof. The whole-account read joins only when ` +
      `one read names both confirmed stops and neither leg has an unresolved proposal; the equity mark stays a separate, ` +
      `independent read. Modeled total ${money(v.projection.loss)} covers both trailed residuals and the unchanged carried ` +
      `rows. No entry has been evaluated at any point.`;
    by('meters').replaceChildren(
      metric('managed-loss', 'Counted risk \u00b7 both legs', money(v.trailed_loss_cents),
        `${fresh}/2 proved \u00b7 fallbacks otherwise`),
      metric('total-loss', 'Existing modeled total', money(v.projection.loss), 'no candidate added'),
      metric('total-margin', 'Existing projected margin', money(v.projection.margin), 'a stop frees no margin'),
    );
    by('account-list').replaceChildren(
      pairRow('Consolidated account join', v.account_fresh ? 'Current \u00b7 both stops named' : 'Not verified'),
      pairRow('Separate equity mark', `${money(v.equity_cents)} \u00b7 ${v.equity_fresh ? 'current' : 'not current'}`),
      pairRow('Anchor sealed before trailing', v.sealed ? 'Sealed \u00b7 both residuals proved' : 'Not sealed'),
      pairRow('Request-ID namespace', `Account-wide \u00b7 last #${v.request_rev}`),
      pairRow('Modeled lock \u00b7 netted credits', `${money(v.modeled_lock_cents)} \u00b7 ${money(v.netted_lock_credits_cents)}`),
      pairRow('Candidate / entry', 'Not evaluated'),
    );
    // Shared reads only; each leg's own holds are listed on its card.
    by('gates').replaceChildren(...(v.gates.length
      ? v.gates.map(code => el('li', labels[code] || code, 'badge caution'))
      : [el('li', 'Account and equity joined \u00b7 both legs proved \u00b7 still no entry evaluation', 'badge ghost')]));
    by('previous').disabled = i === 0;
    by('next').disabled = i === scene.frames.length - 1;
    by('jump').value = String(i);
    by('steps').querySelectorAll('button').forEach((button, j) =>
      j === i ? button.setAttribute('aria-current', 'step') : button.removeAttribute('aria-current'));
  }

  function select(i) {
    scene = data.cases[i];
    Array.from(by('cases').children).forEach((button, j) => button.setAttribute('aria-pressed', String(i === j)));
    by('legs').replaceChildren(buildLeg(0), buildLeg(1));
    by('steps').replaceChildren(...scene.frames.map((f, j) => {
      const item = el('li'), button = el('button'), copy = el('span', f.title, 'step-copy');
      button.type = 'button';
      copy.append(el('small', `t=${f.view.at_s}s`));
      button.append(el('span', order(j), 'step-index'), copy);
      button.addEventListener('click', () => render(j));
      item.append(button);
      return item;
    }));
    by('jump').replaceChildren(...scene.frames.map((f, j) => new Option(`${order(j)} \u00b7 ${f.title}`, j)));
    render(0);
  }

  data.cases.forEach((c, i) => {
    const button = el('button');
    button.type = 'button';
    button.append(el('span', order(i), 'case-index'), el('span', c.label));
    button.addEventListener('click', () => select(i));
    by('cases').append(button);
  });
  by('case-count').textContent =
    `${data.cases.length} cases \u00b7 ${data.cases.reduce((n, c) => n + c.frames.length, 0)} snapshots \u00b7 2 residuals each`;
  by('previous').addEventListener('click', () => render(index - 1));
  by('next').addEventListener('click', () => render(index + 1));
  by('jump').addEventListener('change', () => render(Number(by('jump').value)));
  by('see-pair').addEventListener('click', () => {
    select(0);
    const at = scene.frames.findIndex(f => f.code === 'trail_proposed');
    render(at < 0 ? 0 : at);
    by('event-title').focus();
  });
  select(0);
})();
