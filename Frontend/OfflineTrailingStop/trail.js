(() => {
  'use strict';
  const by = id => document.getElementById(id);
  const data = JSON.parse(by('trail-data').textContent);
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
  const reasons = {
    trail_target_suggested:'Suggested a tighter stop', proposal_pending:'Held · a proposal is unresolved',
    no_current_quote:'Held · no current quote', quote_unusable:'Held · quote not executable',
    gain_below_minimum:'Held · below the minimum gain', no_improvement:'Held · already at that price',
    would_widen:'Refused · would widen the stop', off_grid:'Refused · off the fixture grid',
    inside_executable_buffer:'Refused · inside the executable buffer',
    signal_budget_exhausted:'Held · fixture signal budget reached',
  };
  const outcomes = {proposal_not_applied:'Proposal recorded', proposal_basis_mismatch:'Refused by the record',
                    prior_proposal_unresolved:'Refused · already pending', current_stop_and_quote_needed:'Refused · proof needed',
                    proposal_does_not_tighten:'Refused · does not tighten', proposal_inside_executable_buffer:'Refused · buffer'};
  const labels = {
    current_stop_read_needed:'Current residual stop proof needed', trailing_proposal_unverified:'Suggested trail not verified',
    proposal_still_unresolved:'Stop proposal unresolved', matched_quote_unusable:'Matched quote is not executable',
    quote_reached_last_stop:'Quote reached the stop · outcome unknown', reported_stop_moved_back:'Wider stop reported',
    reported_stop_not_joined:'Stop report does not match the applied ID', residual_stop_unconfirmed:'Residual stop unconfirmed',
    residual_quantity_disputed:'Stop read has the wrong residual size', stop_read_needs_same_second_quote:'Same-second quote needed',
    stop_at_or_inside_quote_buffer:'Stop conflicts with quote buffer', stop_read_not_current_complete:'Stop read is stale or incomplete',
    current_account_read_needed:'Fresh whole-account read needed', current_equity_mark_needed:'Independent equity mark needed',
    account_read_waits_for_stop:'Account read waits for residual stop proof', trail_checkpoint_unavailable:'Trail checkpoint unavailable',
    stop_checkpoint_unavailable:'Stop checkpoint unavailable', daily_drawdown:'Daily drawdown lock', daily_target:'Daily target lock',
  };
  const statuses = {blocked:'blocked \u00b7 no entry evaluated',
                    fits_offline_review:'evidence joined \u00b7 no entry evaluated'};
  let scene, index;

  function pair(name, value) {
    const row = el('div');
    row.append(el('dt', name), el('dd', value));
    return row;
  }
  function stopValue(id, title, price, note, subtype) {
    const box = el('div', null, `stop-value ${subtype || ''}`);
    box.id = id;
    box.append(el('h3', title), el('strong', price == null ? '\u2014' : price), el('small', note));
    return box;
  }
  function metric(id, title, value, note) {
    const box = el('div', null, 'trail-metric');
    box.id = id;
    box.append(el('small', title), el('strong', value), el('span', note));
    return box;
  }
  function chart(v) {
    const plot = by('trail-plot');
    plot.replaceChildren();
    const target = v.last_decision && v.last_decision.kind === 'propose' ? v.last_decision.target : null;
    const series = v.history.length ? v.history : (v.executable == null ? [] : [v.executable]);
    const levels = [v.confirmed, target, ...series].filter(p => typeof p === 'number');
    if (levels.length < 2) {
      const empty = svg('text', {x:160, y:50, 'text-anchor':'middle', class:'stop-label confirmed-label'});
      empty.textContent = 'No executable price recorded yet';
      plot.append(empty);
      return;
    }
    const lo = Math.min(...levels), hi = Math.max(...levels), span = Math.max(1, hi - lo);
    const x = i => 8 + (series.length < 2 ? 152 : (304 * i) / (series.length - 1));
    const y = p => 78 - (68 * (p - lo)) / span;
    for (const frac of [0, 0.5, 1]) plot.append(svg('line', {x1:8, x2:312, y1:10 + 68 * frac, y2:10 + 68 * frac, class:'grid-line'}));
    if (series.length > 1) {
      plot.append(svg('polyline', {class:'path', points:series.map((p, i) => `${x(i).toFixed(1)},${y(p).toFixed(1)}`).join(' ')}));
    }
    for (const [i, p] of series.entries()) plot.append(svg('circle', {cx:x(i).toFixed(1), cy:y(p).toFixed(1), r:2.4, class:'point'}));
    const level = (price, cls, text, dy) => {
      if (typeof price !== 'number') return;
      const at = y(price);
      plot.append(svg('line', {x1:8, x2:312, y1:at.toFixed(1), y2:at.toFixed(1), class:cls}));
      const label = svg('text', {x:310, y:(at + dy).toFixed(1), 'text-anchor':'end', class:`stop-label ${cls.replace('-line', '-label')}`});
      label.textContent = text;
      plot.append(label);
    };
    level(v.confirmed, 'confirmed-line', `confirmed ${v.confirmed}`, -4);
    level(target, 'target-line', `suggested ${target}`, 11);
  }

  function render(i) {
    if (i < 0 || i >= scene.frames.length) return;
    index = i;
    const f = scene.frames[i], v = f.view, p = v.pending, q = v.quote, d = v.last_decision;
    const sell = v.origin_tickets[0], buy = v.origin_tickets[1], managed = v.risk[0];
    by('counter').textContent = `${order(i)} / ${order(scene.frames.length - 1)}`;
    by('arrival').textContent = `T+${v.at_s}s · JOURNAL #${f.rev}`;
    by('event-title').textContent = f.title;
    by('event-note').textContent = f.detail;
    by('event-code').textContent = f.code;
    by('status').textContent = statuses[v.status] || v.status;
    by('status').className = v.status === 'blocked' ? 'badge caution' : 'badge good';
    by('sell-label').textContent = `${v.symbol} · ${v.side.toUpperCase()} #${v.position_id} · ${lots(v.open_e6)} OPEN`;
    by('stop-status').textContent = v.stop_fresh ? 'Current residual proof' : 'Protection not verified';
    by('stop-status').className = v.stop_fresh ? 'badge good' : 'badge caution';

    const kind = d ? d.kind : 'none';
    by('trail-status').textContent = kind === 'propose' ? 'Suggestion only · unverified'
      : d ? 'Held · nothing suggested' : 'No suggestion this second';
    by('trail-status').className = kind === 'propose' ? 'badge caution' : 'badge ghost';
    by('trail-label').textContent = `ADAPTIVE DISTANCE ${v.trail_points} PTS · GATE ${v.policy.min_gain} PTS · DERIVED, NEVER SENT`;
    by('trail-values').replaceChildren(
      stopValue('trail-distance', 'Adaptive distance', `${v.trail_points}`,
        `Range of the last ${v.policy.window} executable prices, clamped ${v.policy.min_trail}\u2013${v.policy.max_trail} points`),
      stopValue('trail-executable', 'Executable price', v.executable,
        v.executable == null ? `No current quote for this ${v.side}`
          : `${v.side === 'sell' ? 'Ask' : 'Bid'} side at t+${q.captured_s}s`, v.executable == null ? '' : 'live'),
      stopValue('trail-target', 'Suggested target', kind === 'propose' ? d.target : null,
        d ? reasons[d.reason] || d.reason : 'Nothing derived this second', kind === 'propose' ? 'suggested' : ''),
    );
    chart(v);
    by('trail-note').textContent = d
      ? `t+${d.at_s}s · ${reasons[d.reason] || d.reason}. ` +
        `Executable ${d.executable == null ? 'none' : d.executable}, distance ${d.trail || 'none'}, ` +
        `target ${d.target == null ? 'none' : d.target}, gain ${d.gain} against confirmed ${d.confirmed}. ` +
        `${d.outcome ? outcomes[d.outcome] || d.outcome : 'No request ID was consumed.'}`
      : 'No suggestion has been derived yet. The rule only runs on a fresh, matched, executable quote.';

    const pendingNote = p
      ? (v.receipt_s == null ? `Suggested ${p.target_stop} · proposal #${p.request_id}` : `Receipt #${p.request_id} · not applied`)
      : 'No unresolved stop proposal';
    by('stop-values').replaceChildren(
      stopValue('last-stop', 'Last confirmed', v.last_confirmed,
        v.stop_fresh ? 'Fresh proof on the current residual' : 'Historical only', v.stop_fresh ? 'live' : ''),
      stopValue('reported-stop', 'Last reported', v.last_reported, 'A readout is not joined proof'),
      stopValue('pending-stop', 'Pending target', p ? p.target_stop : null, pendingNote, p ? 'pending' : ''),
    );
    by('quote-note').textContent = q
      ? `Quote at t+${q.captured_s}s · bid ${q.bid} / ask ${q.ask}. For this ${v.side}, the ` +
        `${v.side === 'sell' ? 'ask' : 'bid'} is the executable side.`
      : 'No current quote. A rebound or a stop crossing does not establish an exit.';

    by('counts-list').replaceChildren(
      pair('Prices observed', String(v.counts.signals)),
      pair('Suggestions made', String(v.counts.proposals)),
      pair('Stops verified', String(v.counts.verified)),
      pair('Widenings refused', String(v.counts.refused_widen)),
      pair('Best stop ever confirmed', `${v.high_water} · never regresses`),
      pair('After-cost break-even', `${v.break_even}${v.at_or_inside_break_even ? ' · reached' : ' · not reached'}`),
    );
    by('ledger-rows').replaceChildren(...(v.signals.length ? v.signals : [null]).map(s => {
      const tr = el('tr');
      if (s == null) {
        const td = el('td', 'No price observed yet, so nothing has been derived.');
        td.colSpan = 6;
        tr.append(td);
        return tr;
      }
      tr.append(el('td', `t+${s.at_s}`), el('td', s.executable == null ? '\u2014' : String(s.executable), 'num'),
        el('td', s.trail ? `${s.trail} pts` : '\u2014', 'num'),
        el('td', s.target == null ? '\u2014' : String(s.target), 'num'), el('td', `${s.gain}`, 'num'),
        el('td', reasons[s.reason] || s.reason, s.kind === 'propose' ? 'ledger-propose' : 'ledger-hold'));
      return tr;
    }));

    by('cost-list').replaceChildren(
      pair('Fictional cash', money(v.cash_cents)),
      pair('Cumulative realized P/L', signed(v.realized_cents)),
      pair('Entry / exit fees paid', `${money(v.entry_fees_cents)} / ${money(v.exit_fees_cents)}`),
      pair('Entry fee on the open residual', money(v.open_entry_fee_cents)),
      pair('Modeled exit fee / buffer', `${money(v.model_exit_fee_cents)} / ${money(v.buffer_cents)}`),
      pair('Original entry fills · cumulative', lots(sell.filled_e6)),
      pair('Cumulative closed / open residual', `${lots(sell.closed_e6)} / ${lots(v.open_e6)}`),
      pair(`Separate ticket #${buy.key.ticket_id}`, `${lots(buy.open_e6)} · stop ${buy.stop_points}`),
      pair('Net at entry price', signed(v.nominal_net_cents)),
      pair('Net at last confirmed stop', `${signed(v.net_at_confirmed_cents)} · ${v.stop_fresh ? 'current proof' : 'historical model'}`),
    );

    by('risk-note').textContent = `${v.stop_fresh ? 'Current stop model' : 'Fallback estimate only'}: ` +
      `${money(managed.loss_cents)} for the residual, plus unchanged other positions.` +
      (v.trailed_into_profit
        ? ` The trailed stop models ${signed(v.net_at_confirmed_cents)} on this residual, reported as ${money(0)} risk: locked profit is never a credit elsewhere.`
        : ' Trailing has not locked modeled profit on this residual.');
    by('meters').replaceChildren(
      metric('managed-loss', 'Managed residual loss', money(managed.loss_cents), v.stop_fresh ? 'stop proof current' : 'fallback estimate'),
      metric('total-loss', 'Existing modeled total', money(v.projection.loss), 'no candidate added'),
      metric('total-margin', 'Existing projected margin', money(v.projection.margin), 'a stop frees no margin'),
    );
    by('account-list').replaceChildren(
      pair('Whole-account join', v.account_fresh ? 'Current' : 'Not verified'),
      pair('Separate equity mark', `${money(v.equity_cents)} · ${v.equity_fresh ? 'current' : 'not current'}`),
      pair('Modeled lock on residual', v.trailed_into_profit ? `${money(v.modeled_lock_cents)} · not credited` : money(0)),
      pair('Candidate / entry', 'Not evaluated'),
    );
    const codes = v.gates;
    by('gates').replaceChildren(...(codes.length
      ? codes.map(code => el('li', labels[code] || code, 'badge caution'))
      : [el('li', 'Evidence joined · still no entry evaluation', 'badge ghost')]));
    by('previous').disabled = i === 0;
    by('next').disabled = i === scene.frames.length - 1;
    by('jump').value = String(i);
    by('steps').querySelectorAll('button').forEach((button, j) =>
      j === i ? button.setAttribute('aria-current', 'step') : button.removeAttribute('aria-current'));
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
  by('see-trail').addEventListener('click', () => {
    select(0);
    const at = scene.frames.findIndex(f => f.code === 'trail_proposed');
    render(at < 0 ? 0 : at);
    by('event-title').focus();
  });
  select(0);
})();
