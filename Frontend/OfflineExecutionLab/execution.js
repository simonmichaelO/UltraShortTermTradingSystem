(() => {
  'use strict';
  const data = JSON.parse(document.getElementById('workbench-data').textContent);
  const scenarios = data.execution;
  const lotSize = steps => (steps * data.execution_step_e6 / 1_000_000).toFixed(2);
  const byId = id => document.getElementById(id);
  const el = (tag, text, className) => {
    const item = document.createElement(tag);
    if (text != null) item.textContent = text;
    if (className) item.className = className;
    return item;
  };
  const select = byId('exec-case'), prev = byId('exec-prev'), next = byId('exec-next');
  const usd = cents => (cents / 100).toLocaleString('en-US', {style:'currency', currency:'USD'});
  const lots = steps => `${lotSize(steps)} lots`;
  const ordinal = n => String(n).padStart(2, '0');
  let scenario, step, buttons;

  function line(key, value) {
    const item = el('div');
    item.append(el('dt', key), el('dd', value));
    return item;
  }
  function quantity(label, value, hint) {
    const item = el('article', null, 'stat exec-stat');
    item.append(el('p', label, 'stat-head'), el('strong', lots(value)), el('small', hint));
    return item;
  }
  function dealRow(d) {
    const tr = el('tr');
    tr.append(el('td', `#${d.deal_id}`), el('td', `t=${d.at_s}s`), el('td', lotSize(d.steps), 'num'),
      el('td', d.price, 'num'), el('td', usd(d.fee_cents), 'num'), el('td', d.verified_stop, 'num'));
    return tr;
  }
  function show(index) {
    if (index < 0 || index >= scenario.events.length) return;
    step = index;
    const e = scenario.events[step], s = e.state, p = scenario.plan;
    prev.disabled = index === 0;
    next.disabled = index === scenario.events.length - 1;
    buttons.forEach((button, i) => i === step ? button.setAttribute('aria-current', 'step') : button.removeAttribute('aria-current'));
    byId('exec-counter').textContent = `${ordinal(step + 1)} / ${ordinal(scenario.events.length)}`;
    byId('exec-event-title').textContent = e.title;
    byId('exec-time').textContent = `FIXTURE SECOND ${ordinal(e.time)} · ${p.kind.toUpperCase()} ${p.side.toUpperCase()}`;
    byId('exec-note').textContent = e.note;
    byId('exec-code').textContent = e.result;
    const status = {
      resolved: [s.known_filled_steps ? 'Resolved · position held' : 'Resolved · no fills', 'success'],
      proof_needed: ['Protection proof needed', 'amber'],
      expired_unconfirmed: ['Expired · still reserved', 'amber'],
      withdrawal_unconfirmed: ['Cancel unconfirmed', 'amber'],
      working: ['Working reserve held', 'violet'],
    }[s.phase];
    byId('exec-status').textContent = status[0];
    byId('exec-status').className = `badge badge-${status[1]}`;
    byId('exec-stats').replaceChildren(
      quantity('Confirmed filled', s.known_filled_steps, s.proof_needed ? 'Additional evidence unresolved' : 'Known execution only'),
      quantity('Still reserved', s.working_steps, `${usd(s.working_loss_cents)} modeled loss held`),
      quantity('Verified withdrawn', s.withdrawn_steps, 'Released only by evidence'),
    );
    byId('exec-pricing').replaceChildren(
      line('Bid / ask', e.quote ? `${e.quote.bid} / ${e.quote.ask}` : 'No quote'),
      line('Price guard', `${p.side === 'buy' ? 'At most' : 'At least'} ${p.bound}`),
      line('Pricing window', `t=${p.eligible_s}s to before ${p.expires_s}s`),
      line('Stop entry trigger', p.trigger === null ? 'Not a stop entry' : `${p.trigger} · ${s.triggered_s === null ? 'not seen' : `seen t=${s.triggered_s}s`}`),
      line('Planned protective stop', p.stop),
      line('Current offer', e.offer ? `${e.offer.price} for ${lots(e.offer.max_steps)}` : 'None'),
    );
    byId('exec-risk').replaceChildren(
      line('Held loss estimate', usd(s.held_loss_cents)),
      line('Total modeled margin', usd(s.projected_margin_cents)),
      line('Entry fees paid', usd(s.fees_paid_cents)),
      line('Cash after entry fees', usd(s.cash_after_entry_fees_cents)),
      line('Verified stop', s.stop === null ? 'Not established' : s.stop),
    );
    const note = byId('exec-risk-note');
    note.classList.toggle('exec-hold', s.proof_needed);
    note.textContent = s.proof_needed ? 'A priced leg lacks protection evidence. Zero known fills does not establish a flat position.' :
      'Margin includes both working and filled quantity. This fixture does not mark equity or model a protective exit.';
    byId('exec-count').textContent = `${e.deals.length} confirmed`;
    if (e.deals.length) {
      byId('exec-deals').replaceChildren(...e.deals.map(dealRow));
    } else {
      const tr = el('tr');
      const td = el('td', 'No confirmed deal in this snapshot.', 'table-empty');
      td.colSpan = 6;
      tr.append(td);
      byId('exec-deals').replaceChildren(tr);
    }
  }
  function pick() {
    scenario = scenarios.find(c => c.key === select.value);
    byId('exec-description').textContent = scenario.description;
    buttons = [];
    byId('exec-steps').replaceChildren(...scenario.events.map((event, i) => {
      const li = el('li');
      const btn = el('button', null, 'step');
      btn.type = 'button';
      btn.append(el('span', ordinal(i + 1), 'step-index'), el('span', event.title));
      btn.addEventListener('click', () => show(i));
      buttons.push(btn);
      li.append(btn);
      return li;
    }));
    show(0);
  }
  scenarios.forEach(c => select.add(new Option(c.label, c.key)));
  select.addEventListener('change', pick);
  prev.addEventListener('click', () => show(step - 1));
  next.addEventListener('click', () => show(step + 1));
  pick();
})();
