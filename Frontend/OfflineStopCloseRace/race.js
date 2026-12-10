(() => {
  'use strict';
  const by = id => document.getElementById(id);
  const data = JSON.parse(by('race-data').textContent);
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
    follow_on_close_not_observed:'No follow-on close evidence', close_in_flight:'Close outcome unresolved',
    current_close_proof_needed:'Fresh terminal close proof needed', close_outcome_needed:'Close outcome needed',
    close_proof_not_current:'Close capture predates this session', close_proof_does_not_balance:'Close quantities do not balance',
    close_history_disputed:'Close history conflicts with a booked deal', current_terminal_close_needed:'Current terminal close proof needed',
    residual_stop_unverified:'Residual stop proof needed', current_stop_read_needed:'Current residual stop proof needed',
    current_stop_and_quote_needed:'Current stop and executable quote needed', residual_quantity_disputed:'Stop read has the wrong residual size',
    proposal_residual_changed:'Stop proposal belongs to the former size', proposal_still_unresolved:'Stop proposal unresolved',
    reported_stop_moved_back:'Wider stop reported', reported_stop_not_joined:'Stop report does not match the applied ID',
    reopened_without_fresh_proof:'Restart restored no proof freshness', matched_quote_unusable:'Matched quote is not executable',
    residual_stop_unconfirmed:'Residual stop unconfirmed', quote_reached_last_stop:'Quote reached the stop · outcome unknown',
    stop_read_needs_same_second_quote:'Same-second quote needed', stop_at_or_inside_quote_buffer:'Stop conflicts with quote buffer',
    close_plan_outside_fixture_grid:'Close plan outside fixture grid', entry_close_id_conflict:'Deal ID reused across ledgers',
    current_account_read_needed:'Fresh whole-account read needed', account_read_waits_for_close:'Account read waits for close proof',
    account_read_waits_for_stop:'Account read waits for residual stop proof', account_read_does_not_match_residuals:'Account snapshot does not match both tickets and closes',
    current_equity_mark_needed:'Independent equity mark needed', residual_grid_review:'Below-minimum residual held for review',
    race_checkpoint_unavailable:'Race checkpoint unavailable', race_journal_bound:'Journal bound reached',
    daily_drawdown:'Daily drawdown lock', daily_target:'Daily target lock',
  };
  let scene, index;
  function pair(name, value) {
    const row = el('div');
    row.append(el('dt', name), el('dd', value));
    return row;
  }
  function stopValue(id, title, price, note, subtype='') {
    const box = el('div', null, `stop-value ${subtype}`);
    box.id = id;
    box.append(el('h3', title), el('strong', price ?? '—'), el('small', note));
    return box;
  }
  function metric(title, value, note, id) {
    const box = el('div', null, 'race-metric');
    if (id) box.id = id;
    box.append(el('small', title), el('strong', value), el('span', note));
    return box;
  }
  function render(i) {
    if (i < 0 || i >= scene.frames.length) return;
    index = i;
    const f = scene.frames[i], v = f.view, p = v.pending, q = v.quote;
    const sell = v.tickets[0], buy = v.tickets[1], managed = v.risk_rows[0];
    by('counter').textContent = `${order(i)} / ${order(scene.frames.length - 1)}`;
    by('arrival').textContent = `T+${v.at_s}s · JOURNAL #${f.rev}`;
    by('event-title').textContent = f.title;
    by('event-note').textContent = f.detail;
    by('event-code').textContent = f.code;
    by('status').textContent = v.status;
    by('status').className = v.status.startsWith('blocked') ? 'badge caution' : 'badge ghost';
    by('sell-label').textContent = `${v.symbol} · SELL #${v.position_id} · ${lots(v.open_e6)} OPEN`;
    by('stop-status').textContent = v.stop_fresh ? 'Current residual proof' : 'Protection not verified';
    by('stop-status').className = v.stop_fresh ? 'badge good' : 'badge caution';
    const pendingNote = p ? (p.open_e6 !== v.open_e6 ? `Proposal #${p.request_id} · ${lots(p.open_e6)} bound · size changed` :
      (v.receipt_s == null ? `Proposal #${p.request_id} only · ${lots(p.open_e6)} bound` : `Receipt #${p.request_id} · not applied`)) : 'No unresolved stop proposal';
    by('stop-values').replaceChildren(
      stopValue('last-stop', 'Last confirmed', v.last_confirmed,
        v.stop_fresh ? 'Fresh proof on the current residual' : 'Historical only', v.stop_fresh ? 'live' : ''),
      stopValue('reported-stop', 'Last reported', v.last_reported, 'A readout is not joined proof'),
      stopValue('pending-stop', 'Pending target', p?.target_stop, pendingNote, p ? 'pending' : ''),
    );
    by('quote-note').textContent = q ? `Quote at t+${q.captured_s}s · bid ${q.bid} / ask ${q.ask}. For this sell, the ask is the executable side.` :
      'No current quote. A rebound or a stop crossing does not establish an exit.';
    by('position-list').replaceChildren(
      pair('Original entry fills · cumulative', lots(sell.filled_e6)),
      pair('Cumulative closed', lots(v.closed_e6)),
      pair('Verified open residual', lots(v.open_e6)),
      pair('Close still working / withdrawn', `${lots(v.close_working_e6)} / ${lots(v.close_withdrawn_e6)}`),
      pair(`Separate ticket #${buy.key.ticket_id}`, `${lots(buy.open_e6)} · stop ${buy.stop_points ?? 'unverified'}`),
      pair('New close proof', v.close_fresh ? 'Current and terminal' : (v.close_linked ? 'Not current / unresolved' : 'Not started')),
    );
    const rows = v.close_facts.map((c, n) => {
      const tr = el('tr');
      tr.append(el('td', `#${c.close_id}${n === 0 ? ' · prior' : ' · follow-on'}`),
        el('td', `${lots(c.planned_e6)} · work ${lots(c.working_e6)} · withdrawn ${lots(c.withdrawn_e6)}`),
        el('td', c.exit_deals.length ? c.exit_deals.map(id => `#${id}`).join(', ') : 'None joined'));
      return tr;
    });
    by('close-rows').replaceChildren(...rows);
    by('cost-list').replaceChildren(
      pair('Fictional cash', money(v.cash_cents)),
      pair('Cumulative realized P/L', signed(v.realized_cents)),
      pair('Entry / exit fees paid', `${money(v.entry_fees_cents)} / ${money(v.exit_fees_cents)}`),
      pair('Unallocated entry fees', money(v.unallocated_entry_fees_cents)),
      pair('Entry fee on open sell slice', money(v.entry_fee_open_cents)),
      pair('Modeled exit fee / buffer', `${money(v.exit_fee_model_cents)} / ${money(v.buffer_cents)}`),
      pair('Break-even fixture stop', v.break_even ?? 'Flat'),
      pair('Net at entry price', signed(v.nominal_net_cents)),
      pair('Net at last confirmed stop', `${signed(v.net_at_last_confirmed_cents)} · ${v.stop_fresh ? 'current proof' : 'historical model'}`),
    );
    by('risk-note').textContent = `${v.stop_fresh && !p ? 'Current stop model' : 'Fallback estimate only'}: ${money(managed.loss_cents)} for the residual, plus unchanged other positions. This estimate is not a loss ceiling or entry assessment.`;
    by('meters').replaceChildren(
      metric('Managed residual loss', money(managed.loss_cents), v.stop_fresh ? 'stop proof current' : 'fallback estimate', 'managed-loss'),
      metric('Existing modeled total', money(v.total_loss_cents), 'no candidate added', 'total-loss'),
      metric('Existing projected margin', money(v.total_margin_cents), 'stop changes free no margin', 'total-margin'),
    );
    by('account-list').replaceChildren(
      pair('Whole-account join', v.account_fresh ? 'Current' : 'Not verified'),
      pair('Separate equity mark', `${money(v.equity_cents)} · ${v.equity_fresh ? 'current' : 'not current'}`),
      pair('Day lock', v.day_locked ? 'Inherited lock active' : 'No fixture lock'),
      pair('Candidate / entry', 'Not evaluated'),
    );
    const codes = v.gates;
    by('gates').replaceChildren(...(codes.length ? codes.map(code => el('li', labels[code] || code, 'badge caution')) :
      [el('li', 'Evidence joined · still no entry evaluation', 'badge ghost')]));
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
  by('previous').addEventListener('click', () => render(index - 1));
  by('next').addEventListener('click', () => render(index + 1));
  by('jump').addEventListener('change', () => render(Number(by('jump').value)));
  by('see-race').addEventListener('click', () => {
    select(0);
    render(scene.frames.findIndex(f => f.code === 'race_reopened_without_fresh_proof'));
    by('event-title').focus();
  });
  select(0);
})();
