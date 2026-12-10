(() => {
  'use strict';
  const by = id => document.getElementById(id);
  const payload = JSON.parse(by('notebook-data').textContent);
  const cases = payload.cases;
  const el = (tag, value, className) => {
    const node = document.createElement(tag);
    if (value != null) node.textContent = value;
    if (className) node.className = className;
    return node;
  };
  const time = second => `t=${second}s`;
  const num = steps => (steps * payload.step_e6 / 1_000_000).toFixed(2);
  const cash = cents => (cents / 100).toLocaleString('en-US', {style:'currency', currency:'USD'});
  const ordinal = index => String(index + 1).padStart(2, '0');
  const statuses = {
    reserved: ['Reserved · no deal', 'violet'],
    cancel_unverified: ['Cancel unverified', 'caution'],
    expiry_unverified: ['Expired · still reserved', 'caution'],
    terminal_claim_unverified: ['Claim only · still reserved', 'caution'],
    stop_unproved: ['Original stop proof needed', 'caution'],
    terminal_verified: ['Outcome verified', 'good'],
    position_confirmed: ['Position confirmed', 'good'],
    review_hold: ['Review hold · do not clear', 'caution'],
  };
  const clockLabels = {executed_s:'Execution',cutoff_s:'Claimed cutoff',captured_s:'History captured'};
  const casesNav = by('cases'), list = by('steps'), jump = by('jump'), previous = by('previous'), next = by('next');
  let active, index, buttons;

  function detail(label, value) {
    const row = el('div');
    row.append(el('dt', label), el('dd', value));
    return row;
  }
  function amount(label, value) {
    const item = el('div', null, 'amount');
    const headline = el('strong', num(value));
    headline.append(el('span', ' lots'));
    item.append(el('small', label), headline);
    return item;
  }
  function dealTable(legs) {
    by('deal-table').hidden = legs.length === 0;
    by('empty-deals').hidden = legs.length !== 0;
    return legs.map(row => {
      const tr = el('tr');
      const d = row.deal;
      const proved = row.confirmed_s !== null;
      for (const value of [`#${d.deal_id}`, time(d.at_s), time(row.first_seen_s), proved ? time(row.confirmed_s) : 'Stop proof needed',
                           num(d.steps), proved ? cash(d.fee_cents) : 'Not booked']) {
        tr.append(el('td', value));
      }
      return tr;
    });
  }
  function render(step) {
    if (step < 0 || step >= active.frames.length) return;
    index = step;
    const f = active.frames[index], s = f.ledger, p = active.order;
    by('counter').textContent = `${ordinal(index)} / ${ordinal(active.frames.length - 1)}`;
    by('arrival').textContent = `OBSERVED ${time(s.at_s)} · JOURNAL #${f.revision}`;
    by('event-title').textContent = f.title;
    by('description').textContent = f.text;
    const phase = by('phase');
    phase.textContent = statuses[s.phase][0];
    phase.className = `badge ${statuses[s.phase][1]}`;
    by('event-code').textContent = f.code;
    const sourceTime = by('source-time');
    sourceTime.hidden = !f.evidence;
    sourceTime.textContent = f.evidence ? `${clockLabels[f.evidence[1]]} ${time(f.evidence[2])}` : '';
    by('instrument').textContent = `${p.symbol} · ${p.kind} ${p.side}`;
    by('quantities-title').textContent = `One ${num(s.requested_steps)}-lot request`;
    by('amounts').replaceChildren(amount('Confirmed filled', s.confirmed_steps), amount('Still reserved', s.reserved_steps), amount('Verified withdrawn', s.withdrawn_steps));
    by('split').replaceChildren(...Array.from({length:s.requested_steps}, (_, i) => {
      const segment = el('span');
      segment.dataset.fill = i < s.confirmed_steps ? 'confirmed' : i < s.confirmed_steps + s.reserved_steps ? 'reserved' : 'withdrawn';
      return segment;
    }));
    const saved = f.offers.at(-1);
    by('clock-list').replaceChildren(
      detail('Last saved execution price', saved ? `${saved.price} · ${time(saved.quote.second)}` : 'None'),
      detail('Session opened', time(s.opened_s)),
      detail('Claimed terminal cutoff', f.notice ? time(f.notice.cutoff_s) : 'None'),
      detail('History evidence', s.fresh_history ? 'Fresh match' : s.phase === 'terminal_verified' ? 'Historical only' : 'No fresh match'),
    );
    by('risk-list').replaceChildren(
      detail('Working loss estimate', cash(s.reserved_loss_cents)), detail('Confirmed position loss', cash(s.held_loss_cents)),
      detail('Total modeled margin', cash(s.projected_margin_cents)), detail('Entry fees booked', cash(s.fees_paid_cents)),
      detail('Verified stop', s.verified_stop ?? 'Not established'),
    );
    by('deal-rows').replaceChildren(...dealTable(f.legs));
    by('deal-count').textContent = `${f.legs.length} recorded`;
    jump.value = String(step);
    previous.disabled = step === 0;
    next.disabled = step === active.frames.length - 1;
    buttons.forEach((button, i) => i === step ? button.setAttribute('aria-current', 'step') : button.removeAttribute('aria-current'));
  }
  function choose(i) {
    active = cases[i];
    Array.from(casesNav.children).forEach((button, j) => button.setAttribute('aria-pressed', String(i === j)));
    by('intro').textContent = active.intro;
    buttons = [];
    list.replaceChildren(...active.frames.map((frame, j) => {
      const li = el('li'), button = el('button'), copy = el('span', frame.title, 'step-copy');
      button.type = 'button';
      button.setAttribute('aria-label', `Event ${j + 1}: ${frame.title}`);
      copy.append(el('small', time(frame.ledger.at_s)));
      button.append(el('span', ordinal(j), 'step-index'), copy);
      button.addEventListener('click', () => render(j));
      li.append(button);
      buttons.push(button);
      return li;
    }));
    jump.replaceChildren(...active.frames.map((frame, j) => new Option(`${ordinal(j)} · ${frame.title}`, j)));
    render(0);
  }
  cases.forEach((c, i) => {
    const button = el('button');
    button.type = 'button';
    button.append(el('span', ordinal(i), 'case-index'), el('span', c.label));
    button.addEventListener('click', () => choose(i));
    casesNav.append(button);
  });
  previous.addEventListener('click', () => render(index - 1));
  next.addEventListener('click', () => render(index + 1));
  jump.addEventListener('change', () => render(Number(jump.value)));
  choose(0);
})();
