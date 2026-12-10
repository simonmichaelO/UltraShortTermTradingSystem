(() => {
  'use strict';
  const by = id => document.getElementById(id);
  const data = JSON.parse(by('stop-data').textContent);
  const el = (type, text, cls) => {
    const node = document.createElement(type);
    if (text != null) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  };
  const money = cents => `$${(Math.abs(cents) / 100).toFixed(2)}`;
  const signed = cents => `${cents < 0 ? '−' : cents > 0 ? '+' : ''}${money(cents)}`;
  const lots = e6 => `${(e6 / 1_000_000).toFixed(2)} lots`;
  const order = i => String(i + 1).padStart(2, '0');
  const labels = {
    current_stop_read_needed:'Current stop proof needed', stop_read_not_current_complete:'Old or incomplete stop read',
    residual_quantity_disputed:'Residual volume disputed', residual_stop_unconfirmed:'Residual stop unconfirmed',
    reported_stop_moved_back:'Wider stop reported', reported_stop_not_joined:'Reported stop does not match',
    stop_read_needs_same_second_quote:'Matching quote needed', stop_at_or_inside_quote_buffer:'Stop conflicts with quote',
    quote_reached_last_stop:'Quote reached the stop · outcome unknown', matched_quote_unusable:'Matched quote unusable',
    proposal_still_unresolved:'Stop proposal unresolved', current_account_read_needed:'Current account read needed',
    current_equity_mark_needed:'Current equity needed', stop_checkpoint_unavailable:'Checkpoint unavailable',
    daily_drawdown:'Daily drawdown lock', daily_target:'Daily target lock', single_cap:'Individual loss over cap',
    loss_cap:'Aggregate loss over cap', margin_cap:'Margin over cap', slots_occupied:'No candidate slot',
    symbol_not_selected:'Different instrument selected',
  };
  let scene, index;
  function pair(name, value) {
    const result = el('div');
    result.append(el('dt', name), el('dd', value));
    return result;
  }
  function stopValue(id, title, price, note, subtype='') {
    const box = el('div', null, `stop-value ${subtype}`);
    box.id = id;
    box.append(el('h3', title), el('strong', price ?? '—'), el('small', note));
    return box;
  }
  function meter(name, id, value, max) {
    const box = el('div', null, `meter${value > max ? ' over' : ''}`), amount = el('p', money(value));
    box.id = `meter-${id}`;
    amount.append(el('small', ` / ${money(max)}`));
    box.append(el('h3', name), amount);
    return box;
  }
  function render(i) {
    if (i < 0 || i >= scene.frames.length) return;
    index = i;
    const f = scene.frames[i], v = f.view, p = v.pending, q = v.quote;
    const fits = v.status === 'fits_offline_review', sell = v.origin_tickets[0], buy = v.origin_tickets[1];
    by('counter').textContent = `${order(i)} / ${order(scene.frames.length - 1)}`;
    by('arrival').textContent = `T+${v.at_s}s · JOURNAL #${f.rev}`;
    by('event-title').textContent = f.title;
    by('event-note').textContent = f.detail;
    by('event-code').textContent = f.code;
    by('status').textContent = fits ? 'Fits · offline review' : 'Candidate blocked';
    by('status').className = fits ? 'badge good' : 'badge caution';
    by('sell-label').textContent = `${sell.key.symbol} · SELL #${sell.key.ticket_id} · ${lots(sell.open_e6)} OPEN`;
    by('stop-status').textContent = v.stop_fresh ? 'Current proof' : 'Protection not verified';
    by('stop-status').className = v.stop_fresh ? 'badge good' : 'badge caution';
    by('stop-values').replaceChildren(
      stopValue('last-stop', 'Last confirmed', v.last_confirmed, v.stop_fresh ? 'Matches current proof' : 'Historical only', v.stop_fresh ? 'live' : ''),
      stopValue('reported-stop', 'Last reported', v.last_reported, 'Readout, not proof'),
      stopValue('pending-stop', 'Pending target', p?.target_stop, p ? (v.receipt_s == null ? `Proposal #${p.request_id} only` : 'Receipt · not applied') : 'No pending proposal', p ? 'pending' : ''),
    );
    by('quote-note').textContent = q ? `Quote at t+${q.captured_s}s · bid ${q.bid} / ask ${q.ask}. The sell stop is checked against the ask.` : 'No current quote. The saved stop is not new position evidence.';
    by('cost-list').replaceChildren(pair('Sell entry price', v.entry_points), pair('Entry fee on open lots', money(v.open_entry_fee_cents)),
      pair('Modeled exit fee', money(v.model_exit_fee_cents)), pair('Slippage buffer', money(v.buffer_cents)),
      pair('Modeled net at entry price', signed(v.nominal_net_cents)), pair('After-cost stop level', v.break_even),
      pair('Modeled net at last confirmed stop', signed(v.last_stop_net_cents)));
    by('account-list').replaceChildren(pair('Fictional cash', v.cash_cents < 0 ? signed(v.cash_cents) : money(v.cash_cents)),
      pair('Realized on earlier close', signed(v.realized_cents)),
      pair('Earlier entry / exit fees', `${money(v.entry_fees_cents)} / ${money(v.exit_fees_cents)}`),
      pair(`Separate buy #${buy.key.ticket_id}`, `${lots(buy.open_e6)} · stop ${buy.stop_points}`),
      pair('Projection equity', `${money(v.equity_cents)} · ${v.equity_fresh ? 'current' : 'not current'}`),
      pair('Whole-account join', v.account_fresh ? 'Current' : 'Not verified'));
    by('risk-note').textContent = `${v.stop_fresh ? 'Verified-stop model' : 'Fallback estimate only'}: ${money(v.risk[0].loss_cents)} sell loss. The buy’s ${money(v.risk[1].loss_cents)} and the other fixture positions still count; stopping closer does not lower margin.`;
    const b = v.projection, c = b.caps, m = b.projected;
    by('meters').replaceChildren(meter('Individual loss', 'single', m.single, c.single), meter('Aggregate loss', 'loss', m.loss, c.loss),
      meter('Projected margin', 'margin', m.margin, c.margin));
    const codes = [...b.vetoes, ...v.gates];
    by('gates').replaceChildren(...(codes.length ? codes.map(x => el('li', labels[x] || x, 'badge caution')) :
      [el('li', 'Current evidence joins · review only', 'badge good')]));
    by('previous').disabled = i === 0;
    by('next').disabled = i === scene.frames.length - 1;
    by('jump').value = String(i);
    by('steps').querySelectorAll('button').forEach((button, j) => i === j ? button.setAttribute('aria-current', 'step') : button.removeAttribute('aria-current'));
  }
  function select(i) {
    scene = data.cases[i];
    Array.from(by('cases').children).forEach((button, j) => button.setAttribute('aria-pressed', String(i === j)));
    by('steps').replaceChildren(...scene.frames.map((f, j) => {
      const item = el('li'), button = el('button'), copy = el('span', f.title, 'step-copy');
      button.type = 'button';
      copy.append(el('small', `t=${f.view.at_s}s`));
      button.append(el('span', order(j), 'step-index'), copy);
      button.addEventListener('click', () => render(j));
      item.append(button);
      return item;
    }));
    by('jump').replaceChildren(...scene.frames.map((f, j) => new Option(`${order(j)} · ${f.title}`, j)));
    render(0);
  }
  data.cases.forEach((c, i) => {
    const button = el('button');
    button.type = 'button';
    button.append(el('span', order(i), 'case-index'), el('span', c.label));
    button.addEventListener('click', () => select(i));
    by('cases').append(button);
  });
  by('case-count').textContent = `${data.cases.length} cases · ${data.cases.reduce((n, c) => n + c.frames.length, 0)} snapshots`;
  by('candidate').textContent = `${data.candidate.symbol} · ${lots(data.candidate.volume_e6)}`;
  by('previous').addEventListener('click', () => render(index - 1));
  by('next').addEventListener('click', () => render(index + 1));
  by('jump').addEventListener('change', () => render(Number(by('jump').value)));
  by('see-restart').addEventListener('click', () => {
    select(0);
    render(scene.frames.findIndex(f => f.code === 'reopened_with_historical_stop'));
    by('event-title').focus();
  });
  select(0);
})();
