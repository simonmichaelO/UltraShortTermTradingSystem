(() => {
  'use strict';
  const by = id => document.getElementById(id);
  const payload = JSON.parse(by('pair-data').textContent);
  const scenarios = payload.cases;
  const node = (tag, text, cls) => {
    const el = document.createElement(tag);
    if (text != null) el.textContent = text;
    if (cls) el.className = cls;
    return el;
  };
  const cash = n => (n / 100).toLocaleString('en-US', {style:'currency', currency:'USD'});
  const lots = steps => (steps * payload.step_e6 / 1_000_000).toFixed(2);
  const time = t => `t=${t}s`;
  const ordinal = i => String(i + 1).padStart(2, '0');
  const stages = {
    reserved: ['Reserve intact', 'violet'], cancel_unverified: ['Cancel unverified', 'caution'],
    expiry_unverified: ['Expired · reserve kept', 'caution'], terminal_claim_unverified: ['Claim only', 'caution'],
    stop_unproved: ['Stop proof needed', 'caution'], terminal_verified: ['Verified outcome', 'good'],
    position_confirmed: ['Position confirmed', 'good'], review_hold: ['Disputed · reserve held', 'caution'],
  };
  const labels = {
    checkpoint_unavailable: 'Checkpoint unavailable', account_deal_id_conflict: 'Deal ID conflict',
    order_review_hold: 'Order under review', unresolved_orders: 'Working reserves remain',
    order_history_not_fresh: 'Order history not current', complete_account_read_needed: 'Complete account read needed',
    fresh_equity_needed: 'Current equity needed', daily_drawdown: 'Daily drawdown lock', daily_target: 'Daily target lock',
    single_cap: 'Single-entry loss over cap', loss_cap: 'Aggregate loss over cap', margin_cap: 'Margin over cap',
    slots_occupied: 'No slot for the candidate', symbol_not_selected: 'Different instrument selected',
  };
  let current, index, stepButtons;

  function detail(name, value) {
    const row = node('div');
    row.append(node('dt', name), node('dd', value));
    return row;
  }
  function amount(name, n) {
    const box = node('div', null, 'amount'), strong = node('strong', lots(n));
    strong.append(node('span', ' lots'));
    box.append(node('small', name), strong);
    return box;
  }
  function orderCard(order, i) {
    const q = order.quantity, p = order.key, box = node('article', null, `panel order ${order.side}`);
    box.id = `order-${i + 1}`;
    const heading = node('div', null, 'panel-head'), title = node('div');
    title.append(node('p', `ORDER ${ordinal(i)} · ${p.symbol} #${p.order_id}`, 'eyebrow'),
                 node('h2', `${order.side === 'sell' ? 'Sell' : 'Buy'} · ticket #${p.ticket_id}`));
    const stage = stages[q.phase];
    heading.append(title, node('span', stage[0], `badge ${stage[1]}`));
    const strip = node('div', null, 'split-mini');
    strip.setAttribute('aria-hidden', 'true');
    for (let j = 0; j < q.requested_steps; j++) {
      const part = node('span');
      part.dataset.part = j < q.confirmed_steps ? 'held' : j < q.confirmed_steps + q.reserved_steps ? 'reserved' : 'withdrawn';
      strip.append(part);
    }
    const amounts = node('div', null, 'amounts');
    amounts.append(amount('Confirmed', q.confirmed_steps), amount('Still reserved', q.reserved_steps), amount('Withdrawn', q.withdrawn_steps));
    const foot = node('div', null, 'order-foot');
    foot.append(node('strong', `${cash(q.held_loss_cents + q.reserved_loss_cents)} loss est. / ${cash(q.projected_margin_cents)} margin`),
                node('p', q.fresh_history ? 'Current order history' : q.phase === 'terminal_verified' ? 'Prior accounting · history not current' : 'No current terminal history'));
    const recorded = order.legs.at(-1);
    if (recorded) foot.append(node('p', `Deal #${recorded.deal.deal_id} · executed ${time(recorded.deal.at_s)} · first reported ${time(recorded.first_seen_s)}`));
    box.append(heading, strip, amounts, foot);
    return box;
  }
  function meter(id, name, value, cap) {
    const box = node('article', null, `meter${value > cap ? ' over' : ''}`);
    box.id = `budget-${id}`;
    const valueLine = node('p', cash(value));
    valueLine.append(node('small', ` / ${cash(cap)}`));
    const track = node('div', null, 'track'), fill = node('span');
    track.setAttribute('aria-hidden', 'true');
    fill.style.width = `${cap === 0 ? 100 : Math.min(100, 100 * value / cap)}%`;
    track.append(fill);
    box.append(node('h3', name), valueLine, track);
    return box;
  }
  function render(i) {
    if (i < 0 || i >= current.frames.length) return;
    index = i;
    const e = current.frames[i], r = e.review, p = r.report.projected, c = r.report.caps;
    by('counter').textContent = `${ordinal(i)} / ${ordinal(current.frames.length - 1)}`;
    by('arrival').textContent = `OBSERVED ${time(r.at_s)} · JOURNAL #${e.revision}`;
    by('event-title').textContent = e.title;
    by('event-note').textContent = e.note;
    by('event-code').textContent = e.code;
    const fits = r.status === 'fits_offline_review';
    by('status').textContent = fits ? 'Fits · offline review' : 'Candidate blocked';
    by('status').className = fits ? 'badge good' : 'badge caution';
    by('order-cards').replaceChildren(...r.orders.map(orderCard));
    by('base-risk').textContent = `Before candidate: ${cash(r.report.loss)} modeled loss / ${cash(r.report.margin)} margin. Values below include the hypothetical entry.`;
    by('budget-meters').replaceChildren(meter('single', 'Individual loss', p.single, c.single),
      meter('loss', 'Aggregate loss', p.loss, c.loss), meter('margin', 'Projected margin', p.margin, c.margin));
    const vetoes = [...r.report.vetoes, ...r.gates];
    by('gates').replaceChildren(...(vetoes.length ? vetoes.map(v => node('li', labels[v] || v, 'badge caution')) :
      [node('li', 'Evidence matches · review only', 'badge good')]));
    by('mark-list').replaceChildren(
      detail('Equity used for projection', `${cash(r.equity_cents)} · ${r.equity_fresh ? 'current' : 'not current'}`),
      detail('Cash after entry fees', cash(r.cash_cents)), detail('Entry fees counted', cash(r.fees_cents)),
      detail('Slots before candidate', `${r.slots} / ${payload.max_slots}`),
      detail('Complete account read', r.account_read_fresh ? 'Current match' : 'No current match'),
    );
    by('jump').value = String(i);
    by('previous').disabled = i === 0;
    by('next').disabled = i === current.frames.length - 1;
    stepButtons.forEach((b, j) => i === j ? b.setAttribute('aria-current', 'step') : b.removeAttribute('aria-current'));
  }
  function choose(n) {
    current = scenarios[n];
    Array.from(by('cases').children).forEach((b, j) => b.setAttribute('aria-pressed', String(n === j)));
    by('case-note').textContent = current.description;
    stepButtons = [];
    by('steps').replaceChildren(...current.frames.map((frame, i) => {
      const li = node('li'), b = node('button'), copy = node('span', frame.title, 'step-copy');
      b.type = 'button';
      b.setAttribute('aria-label', `Event ${i + 1}: ${frame.title}`);
      copy.append(node('small', time(frame.review.at_s)));
      b.append(node('span', ordinal(i), 'step-index'), copy);
      b.addEventListener('click', () => render(i));
      stepButtons.push(b);
      li.append(b);
      return li;
    }));
    by('jump').replaceChildren(...current.frames.map((frame, i) => new Option(`${ordinal(i)} · ${frame.title}`, i)));
    render(0);
  }
  scenarios.forEach((c, i) => {
    const b = node('button');
    b.type = 'button';
    b.append(node('span', ordinal(i), 'case-index'), node('span', c.label));
    b.addEventListener('click', () => choose(i));
    by('cases').append(b);
  });
  by('case-count').textContent = `${scenarios.length} cases · ${scenarios.reduce((s, c) => s + c.frames.length, 0)} snapshots`;
  by('candidate').textContent = `${payload.candidate.symbol} · ${(payload.candidate.volume_e6 / 1_000_000).toFixed(2)} lots`;
  by('carry-list').replaceChildren(...payload.carry.map(r => detail(`${r.symbol} #${r.key}`, `${cash(r.loss_cents)} / ${cash(r.margin_cents)}`)),
    detail('Total loss / margin', `${cash(payload.carry.reduce((s, r) => s + r.loss_cents, 0))} / ${cash(payload.carry.reduce((s, r) => s + r.margin_cents, 0))}`));
  by('previous').addEventListener('click', () => render(index - 1));
  by('next').addEventListener('click', () => render(index + 1));
  by('jump').addEventListener('change', () => render(Number(by('jump').value)));
  by('see-split').addEventListener('click', () => {
    choose(0);
    render(current.frames.findIndex(f => f.code === 'terminal_verified'));
    by('event-title').focus();
  });
  choose(0);
})();
