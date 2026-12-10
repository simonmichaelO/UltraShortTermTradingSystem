(() => {
  'use strict';
  const by = id => document.getElementById(id);
  const data = JSON.parse(by('continuity-data').textContent);
  const make = (tag, text, cls) => {
    const el = document.createElement(tag);
    if (text != null) el.textContent = text;
    if (cls) el.className = cls;
    return el;
  };
  const money = cents => `$${(Math.abs(cents) / 100).toFixed(2)}`;
  const signed = cents => `${cents < 0 ? '−' : cents > 0 ? '+' : ''}${money(cents)}`;
  const vol = e6 => (e6 / 1_000_000).toFixed(2);
  const lots = e6 => `${vol(e6)} lots`;
  const ord = i => String(i + 1).padStart(2, '0');
  const reasons = {
    checkpoint_unavailable:'Checkpoint unavailable', account_deal_id_conflict:'Entry identity conflict',
    entry_close_id_conflict:'Entry/exit deal ID conflict', order_review_hold:'Entry under review',
    unresolved_orders:'Entry reserves remain', fresh_equity_needed:'Current equity needed',
    entry_outcomes_not_current:'Current entry outcomes needed', close_not_linked:'No observed close linked',
    current_close_proof_needed:'Current close proof needed', close_in_flight:'Close still working',
    residual_grid_review:'Small residual needs review', residual_protection_unconfirmed:'Residual stop unconfirmed',
    current_residual_book_needed:'Current whole-account read needed', daily_drawdown:'Daily drawdown lock',
    daily_target:'Daily target lock', single_cap:'Individual loss over cap', loss_cap:'Aggregate loss over cap',
    margin_cap:'Margin over cap', slots_occupied:'No candidate slot', symbol_not_selected:'Different instrument selected',
  };
  let scene, index;
  function detail(label, value) {
    const row = make('div');
    row.append(make('dt', label), make('dd', value));
    return row;
  }
  function ticket(t, i) {
    const box = make('article', null, `panel ticket ${t.side}`), head = make('div', null, 'panel-head'), title = make('div');
    box.id = `ticket-${i + 1}`;
    title.append(make('p', `${t.key.symbol} · ORDER #${t.key.order_id}`, 'eyebrow'),
      make('h2', `${t.side === 'sell' ? 'Sell' : 'Buy'} · ticket #${t.key.ticket_id}`));
    head.append(title);
    if (t.hold) head.append(make('span', 'Entry disputed', 'badge caution'));
    else if (t.reserved_e6) head.append(make('span', 'Entry reserve held', 'badge violet'));
    const main = make('div', null, 'ticket-main'), value = make('strong', vol(t.open_e6));
    value.append(make('small', ' lots open'));
    main.append(value, make('span', `${money(t.open_loss_cents)} modeled open loss`));
    const partition = make('div', null, 'partition');
    partition.setAttribute('aria-hidden', 'true');
    for (const [part, quantity] of [['held', t.open_e6], ['closed', t.closed_e6], ['reserved', t.reserved_e6], ['withdrawn', t.entry_withdrawn_e6]]) {
      for (let j = 0; j < quantity; j += data.step_e6) partition.append(make('span', null, part));
    }
    const values = make('dl', null, 'ticket-split');
    values.append(detail('Entry filled', lots(t.filled_e6)), detail('Closed', lots(t.closed_e6)),
      detail('Entry still reserved', lots(t.reserved_e6)), detail('Entry withdrawn', lots(t.entry_withdrawn_e6)));
    const foot = make('div', null, 'ticket-foot');
    foot.append(make('p', t.open_e6 === 0 ? 'No open position' : t.stop_points === null ? 'Residual stop unconfirmed' : `Last joined stop: ${t.stop_points}`,
      t.open_e6 > 0 && t.stop_points === null ? 'unclear' : ''),
      make('p', `${money(t.open_margin_cents)} open margin · ${money(t.reserved_margin_cents)} reserved margin`));
    box.append(head, main, partition, values, foot);
    return box;
  }
  function metric(key, label, projected, cap) {
    const box = make('article', null, `metric${projected > cap ? ' over' : ''}`), price = make('p', money(projected));
    box.id = `metric-${key}`;
    price.append(make('small', ` / ${money(cap)}`));
    box.append(make('h3', label), price);
    return box;
  }
  function render(i) {
    if (i < 0 || i >= scene.frames.length) return;
    index = i;
    const f = scene.frames[i], v = f.view, c = v.close;
    by('counter').textContent = `${ord(i)} / ${ord(scene.frames.length - 1)}`;
    by('arrival').textContent = `T+${v.at_s}s · JOURNAL #${f.revision}`;
    by('event-title').textContent = f.title;
    by('event-note').textContent = f.note;
    by('event-code').textContent = f.code;
    const fits = v.status === 'fits_offline_review';
    by('status').textContent = fits ? 'Fits · offline review' : 'Candidate blocked';
    by('status').className = `badge ${fits ? 'good' : 'caution'}`;
    by('ticket-cards').replaceChildren(...v.tickets.map(ticket));
    by('close-id').textContent = c ? `Close #${c.close_id}` : 'Not linked';
    by('close-amounts').replaceChildren(...(c ? [detail('Planned close', lots(c.planned_e6)),
      detail('Close still working', lots(c.working_e6)), detail('Close withdrawn', lots(c.withdrawn_e6)),
      detail('Close check', reasons[v.close_veto] || 'Current outcome')] : [detail('Observed close', 'None linked')]));
    by('close-deals').replaceChildren(...(v.exit_deals.length ? v.exit_deals.map(d => {
      const row = make('li');
      row.append(make('span', `Deal #${d.deal_id} · ${lots(d.volume_e6)}`), make('strong', signed(d.net_cents)),
        make('small', `Gross ${signed(d.gross_cents)} · entry fee share ${money(d.entry_fee_share_cents)} · exit fee ${money(d.exit_fee_cents)}`));
      return row;
    }) : [make('li', 'No confirmed close deals.', 'empty')]));
    by('cash-amounts').replaceChildren(detail('Cash after booked flows', signed(v.cash_cents).replace(/^\+/, '')),
      detail('Net realized on closed lots', signed(v.realized_cents)), detail('Entry fees paid', money(v.entry_fee_cents)),
      detail('Exit fees paid', money(v.exit_fee_cents)), detail('Entry fees on open lots', money(v.unallocated_entry_fee_cents)),
      detail('Projection equity', `${money(v.equity_cents)} · ${v.equity_fresh ? 'current' : 'not current'}`));
    const p = v.report.projected, cap = v.report.caps;
    by('used').textContent = `Before candidate: ${money(v.report.loss)} modeled loss / ${money(v.report.margin)} margin, including ${data.carry.map(x => x.symbol).join(' and ')}. ${v.slots} of ${data.max_slots} slots counted.`;
    by('meters').replaceChildren(metric('single', 'Individual loss', p.single, cap.single), metric('loss', 'Aggregate loss', p.loss, cap.loss), metric('margin', 'Projected margin', p.margin, cap.margin));
    const blocked = [...v.report.vetoes, ...v.gates];
    by('gates').replaceChildren(...(blocked.length ? blocked.map(x => make('li', reasons[x] || x, 'badge caution')) : [make('li', 'Current evidence joins · review only', 'badge good')]));
    by('jump').value = String(i);
    by('previous').disabled = i === 0;
    by('next').disabled = i === scene.frames.length - 1;
    by('steps').querySelectorAll('button').forEach((b, j) => i === j ? b.setAttribute('aria-current', 'step') : b.removeAttribute('aria-current'));
  }
  function choose(n) {
    scene = data.cases[n];
    Array.from(by('cases').children).forEach((b, j) => b.setAttribute('aria-pressed', String(n === j)));
    by('steps').replaceChildren(...scene.frames.map((f, i) => {
      const li = make('li'), b = make('button'), copy = make('span', f.title, 'step-copy');
      b.type = 'button';
      copy.append(make('small', `t=${f.view.at_s}s`));
      b.append(make('span', ord(i), 'step-index'), copy);
      b.addEventListener('click', () => render(i));
      li.append(b);
      return li;
    }));
    by('jump').replaceChildren(...scene.frames.map((f, i) => new Option(`${ord(i)} · ${f.title}`, i)));
    render(0);
  }
  data.cases.forEach((c, i) => {
    const b = make('button');
    b.type = 'button';
    b.append(make('span', ord(i), 'case-index'), make('span', c.label));
    b.addEventListener('click', () => choose(i));
    by('cases').append(b);
  });
  by('case-count').textContent = `${data.cases.length} cases · ${data.cases.reduce((n, c) => n + c.frames.length, 0)} snapshots`;
  by('candidate').textContent = `${data.candidate.symbol} · ${lots(data.candidate.volume_e6)}`;
  by('previous').addEventListener('click', () => render(index - 1));
  by('next').addEventListener('click', () => render(index + 1));
  by('jump').addEventListener('change', () => render(Number(by('jump').value)));
  by('see-restart').addEventListener('click', () => {
    choose(0);
    render(scene.frames.findIndex(f => f.code === 'continuity_reopened_without_fresh_proof'));
    by('event-title').focus();
  });
  choose(0);
})();
