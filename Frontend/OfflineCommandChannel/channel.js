(() => {
  'use strict';
  const data = JSON.parse(document.getElementById('channel-data').textContent);
  const frames = data.frames, sections = data.sections, limits = data.limits, kinds = data.kinds;
  const by = (id) => document.getElementById(id);
  const el = (tag, text, className) => {
    const node = document.createElement(tag);
    if (text !== undefined && text !== null) node.textContent = String(text);
    if (className) node.className = className;
    return node;
  };
  const badge = (text, kind) => el('span', text, 'badge ' + (kind || 'ghost'));
  const TITLES = {
    channel_open: ['Mailbox open', 'The local mailbox is readable and writable, so commands can be accepted at all. An open mailbox is transport only: it says nothing about whether any command is allowed.'],
    channel_unavailable: ['Mailbox closed', 'Nothing can be read or written, so every command is refused by name and the last acknowledged state is kept rather than guessed. The EA keeps managing exposure on its own local rules.'],
    channel_degraded: ['Mailbox degraded', 'The channel is partly readable. Arming and anything that re-enables trading is refused, while a command that only tightens is still accepted.'],
    channel_state_unknown: ['Channel reading refused', 'An unrecognised channel state is refused and leaves the previous reading untouched, so a malformed telemetry row cannot quietly reopen the mailbox.'],
    sink_unavailable: ['Alert sink down', 'One alert path stopped. Sinks are never a control path, so no command is refused because an alert could not be delivered.'],
    sink_restored: ['Alert sink restored', 'The alert path is readable again. Restoring a sink restores nothing else.'],
    sink_unknown: ['Sink reading refused', 'An unrecognised sink name or state is refused and changes nothing.'],
    restart_new_arming_context: ['Restart: new arming context', 'The process came back. Authorisation, the pending switch, the heartbeat and the open mailbox are all dropped, the context number moves on, and the week returns to recovery. Nothing carried across a restart can arm anything.'],
    heartbeat_current: ['Heartbeat current', 'The dashboard answered inside the window, so a command that re-enables trading may be considered. A heartbeat alone still arms nothing.'],
    heartbeat_stale: ['Heartbeat stale', 'The dashboard has not answered inside the window. Tightening commands still apply; anything that re-enables trading is refused until the heartbeat is current again.'],
    heartbeat_invalid: ['Heartbeat refused: invalid age', 'An age must be a whole non-negative number of seconds, so a malformed telemetry row cannot make a stale channel look fresh.'],
    request_queued_for_signing: ['Operator request queued for signing', 'A click changed what is requested. It changed nothing that is acknowledged: the request still has to be signed, scoped, authenticated and inside its window before it means anything.'],
    request_not_delivered_channel_closed: ['Operator request recorded, not delivered', 'The mailbox is closed, so the request is recorded as asked and marked undelivered. The acknowledged state stays where it was instead of following the click.'],
    request_kind_unknown: ['Request refused: unknown kind', 'An unrecognised request is refused and changes neither the requested nor the acknowledged state.'],
    command_applied: ['Command applied', 'The command was in scope, correctly signed, inside its window, sequentially new and allowed by every hard limit, so the acknowledged state moved and a receipt was written.'],
    command_rejected: ['Command rejected', 'One named check stopped this command. Nothing advanced: the sequence, the nonce set and the acknowledged state are exactly where they were.'],
    command_pending: ['Command pending reconciliation', 'A symbol switch is never represented as applied. It is acknowledged as pending and blocks everything except a heartbeat acknowledgement until it is reconciled.'],
    switch_confirmed_not_armed: ['Switch confirmed, and still not armed', 'Reconciliation confirmed the switch, so the pending symbol is cleared. Confirmation clears the pending flag and lands on disarmed: a confirmed switch arms nothing.'],
    switch_denied_still_pending_cancelled: ['Switch denied, pending cancelled', 'The switch was denied, so the pending symbol is dropped and the week stays disarmed rather than claiming an instrument it never got.'],
    reconcile_without_pending_switch: ['Reconciliation refused: nothing pending', 'There is no pending switch to confirm or deny, so the reconciliation is refused and changes nothing.'],
  };
  const LIMIT_LABELS = {
    schema_unsupported: 'schema or version not supported',
    command_kind_unknown: 'unknown command kind',
    command_malformed: 'command malformed',
    account_scope_mismatch: 'another account',
    environment_scope_mismatch: 'another environment',
    arming_context_superseded: 'superseded arming context',
    command_unauthenticated: 'signature does not match',
    command_not_yet_valid: 'issued in the future',
    command_expired: 'older than ' + limits.max_command_age_s + 's',
    sequence_replayed: 'sequence number replayed',
    sequence_out_of_order: 'sequence number out of order',
    nonce_reused: 'nonce reused',
    symbol_not_in_scope: 'symbol not in scope',
    switch_needs_a_symbol: 'switch names no symbol',
    caps_cannot_move: 'caps cannot move',
    emergency_latched: 'emergency stop latched',
    recovery_needs_reconciliation: 'recovery needs reconciliation',
    channel_closed: 'mailbox closed',
    fresh_authorisation_required: 'fresh authorisation required',
    heartbeat_stale: 'heartbeat stale',
    channel_degraded: 'mailbox degraded',
    switch_pending_reconcile_first: 'switch pending: reconcile first',
  };
  const STATE_LABELS = {
    armed: 'armed', shadow: 'shadow', managing_only: 'managing only', disarmed: 'disarmed',
    recovery: 'recovery', emergency: 'emergency',
  };
  const KIND_LABELS = {
    arm: 'arm', shadow: 'shadow', manage_only: 'manage only', disarm: 'disarm',
    emergency_stop: 'emergency stop', clear_emergency: 'clear emergency',
    close_position: 'close position', amend_stop: 'amend stop', switch_symbol: 'switch symbol',
    config_update: 'config update', heartbeat_ack: 'heartbeat ack',
  };
  const SINK_LABELS = { dashboard: 'dashboard', telegram: 'telegram', mt5_push: 'terminal push' };
  const kindLabel = (code) => KIND_LABELS[code] || String(code).replace(/_/g, ' ');
  const stateLabel = (code) => STATE_LABELS[code] || String(code).replace(/_/g, ' ');
  const limitLabel = (code) => LIMIT_LABELS[code] || String(code).replace(/_/g, ' ');

  // The standing refusals, in the order the reducer checks them. `caps cannot move` is not a state:
  // it is permanent, so it is always listed and never cleared by anything in this fixture.
  function standingOf(frame) {
    const out = [];
    if (frame.state === 'recovery') out.push('recovery_needs_reconciliation');
    if (frame.state === 'emergency') out.push('emergency_latched');
    if (frame.channel === 'closed') out.push('channel_closed');
    if (frame.channel === 'degraded') out.push('channel_degraded');
    if (!frame.heartbeat_fresh) out.push('heartbeat_stale');
    if (frame.switch_pending !== null) out.push('switch_pending_reconcile_first');
    return out;
  }

  let index = 0;
  const stepButtons = [];

  // --- static chrome -------------------------------------------------------------------------
  by('section-count').textContent = sections.length + ' sections · ' + frames.length +
    ' observations';
  by('cases').replaceChildren(...sections.map((section, i) => {
    const button = el('button');
    button.type = 'button';
    button.append(el('span', String(i + 1).padStart(2, '0'), 'case-index'),
                  el('span', section.title, 'step-copy'));
    button.addEventListener('click', () => show(section.first - 1));
    return button;
  }));
  by('steps').replaceChildren(...frames.map((frame, i) => {
    const item = el('li'), button = el('button'), copy = el('span', frame.summary, 'step-copy');
    button.type = 'button';
    button.append(el('span', String(i + 1).padStart(3, '0'), 'step-index'), copy);
    button.addEventListener('click', () => show(i));
    stepButtons.push(button);
    item.append(button);
    return item;
  }));
  by('jump').replaceChildren(...frames.map((frame, i) => {
    const option = el('option', (i + 1) + '. t' + frame.at_s + ' · ' + frame.name + ' · ' +
      frame.summary);
    option.value = String(i);
    return option;
  }));
  by('jump').addEventListener('change', (event) => show(Number(event.target.value)));
  by('previous').addEventListener('click', () => show(index - 1));
  by('next').addEventListener('click', () => show(index + 1));
  by('see-limits').addEventListener('click', () => {
    const first = frames.findIndex((f) => f.outcome === 'command_rejected');
    show(first < 0 ? 0 : first);
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'ArrowRight') show(index + 1);
    if (event.key === 'ArrowLeft') show(index - 1);
  });

  const final = frames[frames.length - 1];
  by('hero-applied').textContent = String(final.counts.applied);
  by('hero-refused').textContent = String(final.counts.rejected);

  // --- per-frame rendering --------------------------------------------------------------------
  function show(next, focus = true) {
    index = Math.max(0, Math.min(frames.length - 1, next));
    if (focus) by('event-title').focus();
    const frame = frames[index];
    const section = sections.find((s) => frame.index >= s.first && frame.index <= s.last) ||
      sections[0];
    const [title, note] = TITLES[frame.outcome] || [frame.outcome.replace(/_/g, ' '), ''];
    by('counter').textContent = (index + 1) + ' / ' + frames.length;
    by('arrival').textContent = 't' + frame.at_s + ' · context ' + frame.context + ' · ' +
      frame.name.replace(/_/g, ' ');
    const status = by('status');
    const refused = frame.outcome === 'command_rejected' || frame.outcome === 'request_kind_unknown' ||
      frame.outcome === 'channel_state_unknown' || frame.outcome === 'sink_unknown' ||
      frame.outcome === 'heartbeat_invalid' || frame.outcome === 'reconcile_without_pending_switch';
    status.textContent = frame.name.replace(/_/g, ' ') + ' · ' + frame.outcome.replace(/_/g, ' ');
    status.className = 'badge ' + (refused ? 'caution' : 'good');
    by('event-title').textContent = title;
    by('event-note').textContent = note + ' ' + section.note;
    by('event-code').textContent = frame.outcome;
    by('previous').disabled = index === 0;
    by('next').disabled = index === frames.length - 1;
    by('jump').value = String(index);
    stepButtons.forEach((button, i) => {
      if (i === index) button.setAttribute('aria-current', 'step');
      else button.removeAttribute('aria-current');
    });
    by('cases').querySelectorAll('button').forEach((button, i) =>
      button.setAttribute('aria-pressed', sections[i] === section ? 'true' : 'false'));

    const standing = standingOf(frame);
    const limitItems = (standing.length ? standing : [null]).map((code) => {
      const li = el('li');
      li.append(code === null ? badge('nothing standing against a tightening command', 'good')
                              : badge(limitLabel(code), 'caution'));
      return li;
    });
    const caps = el('li');                       // Permanent, so it is listed at every step.
    caps.append(badge(limitLabel('caps_cannot_move'), 'ghost'));
    limitItems.push(caps);
    by('limits').replaceChildren(...limitItems);
    by('limits-note').textContent = standing.length
      ? 'At this step a command that re-enables trading would be refused before its signature is even checked, and a command that only tightens would still be judged on the list above. No cap can be moved by any command at any step.'
      : 'Nothing stands against a tightening command at this step. A command that re-enables trading would still need fresh authorisation, a current heartbeat and an open mailbox at the same moment, and no cap can be moved by any command.';

    const ladder = by('ladder');
    ladder.replaceChildren(...data.states.map((name) => {
      const marks = [];
      if (name === frame.acknowledged) marks.push('acknowledged');
      if (name === frame.state && name !== frame.acknowledged) marks.push('last applied');
      if (name === frame.requested) marks.push('requested');
      const li = el('li', marks.length ? stateLabel(name) + ' \u00b7 ' + marks.join(' \u00b7 ')
                                       : stateLabel(name));
      if (name === frame.acknowledged || name === frame.state) li.className = 'here';
      if (name === frame.requested && name !== frame.acknowledged) {
        li.className = (li.className ? li.className + ' ' : '') + 'requested';
      }
      return li;
    }));
    if (frame.switch_pending !== null) {
      ladder.append(el('li', 'switch pending \u00b7 ' + frame.switch_pending, 'pending'));
    }
    const stateList = by('state-list');
    stateList.replaceChildren();
    const row = (list, term, value, tag) => {
      const wrap = el('div');
      wrap.append(el('dt', term));
      const dd = el('dd');
      if (tag) dd.append(el('span', value, 'tag' + (tag === 'warn' ? ' warn' : '')));
      else dd.textContent = value;
      wrap.append(dd);
      list.append(wrap);
    };
    row(stateList, 'Acknowledged state', stateLabel(frame.acknowledged),
        frame.acknowledged === 'armed' ? 'warn' : null);
    row(stateList, 'Last applied state', stateLabel(frame.state));
    row(stateList, 'Requested state', stateLabel(frame.requested));
    row(stateList, 'Last operator request', frame.requested_state === null
      ? 'none yet' : kindLabel(frame.requested_state));
    row(stateList, 'Request matches acknowledgement',
        frame.requested_matches_acknowledged ? 'yes' : 'no',
        frame.requested_matches_acknowledged ? null : 'warn');
    row(stateList, 'Arming context', String(frame.context));
    row(stateList, 'Pending switches', String(frame.pending.length));
    by('state-note').textContent = frame.requested_matches_acknowledged
      ? 'The requested and acknowledged states agree at this step, and the agreement is derived from the reducer rather than assumed: an operator click on its own never produces it.'
      : 'Requested and acknowledged disagree, which is the honest reading. The page shows what was asked for next to what the EA will actually attest to, so a click can never be mistaken for an applied command.';

    const transport = by('transport-list');
    transport.replaceChildren();
    row(transport, 'Mailbox', frame.channel);
    row(transport, 'Heartbeat age', frame.heartbeat_age_s === null
      ? 'never proved' : frame.heartbeat_age_s + 's of ' + limits.max_heartbeat_age_s + 's',
      frame.heartbeat_fresh ? null : 'warn');
    row(transport, 'Heartbeat fresh', frame.heartbeat_fresh ? 'yes' : 'no');
    row(transport, 'Review status', frame.status.replace(/_/g, ' '),
        frame.status === 'blocked' ? 'warn' : null);
    by('sinks').replaceChildren(...data.sinks.map((name) => {
      const li = el('li');
      const up = frame.sinks[name] === 'up';
      li.append(badge(SINK_LABELS[name] + ' · ' + (up ? 'up' : 'down'), up ? 'good' : 'caution'));
      return li;
    }));

    const seqList = by('seq-list');
    seqList.replaceChildren();
    row(seqList, 'Last accepted number', frame.last_seq === 0 ? 'none yet' : '#' + frame.last_seq);
    row(seqList, 'Numbers consumed', String(frame.seen.length));
    row(seqList, 'Nonces consumed', String(frame.nonces.length));
    row(seqList, 'Commands seen', String(frame.counts.commands));
    row(seqList, 'Replays refused', String(frame.counts.replays),
        frame.counts.replays ? 'warn' : null);
    row(seqList, 'Out of order refused', String(frame.counts.out_of_order),
        frame.counts.out_of_order ? 'warn' : null);
    row(seqList, 'Gaps counted', String(frame.counts.gaps), frame.counts.gaps ? 'warn' : null);
    const seen = by('seen-rows');
    seen.replaceChildren(...(frame.seen.length ? frame.seen : [null]).map((n, i) => {
      const tr = el('tr');
      const cell = (text, cls) => {
        const td = el('td', text, cls);
        tr.append(td);
        return td;
      };
      cell(n === null ? 'none consumed yet' : '#' + n, 'num');
      cell(n === null ? '' : (frame.nonces[i] || ''), 'num');
      return tr;
    }));

    const receipt = frame.receipt;
    by('receipt-badge').textContent = receipt
      ? receipt.state + ' · ' + (receipt.seq ? '#' + receipt.seq : 'no number')
      : 'no command at this step';
    by('receipt-badge').className = 'badge ' +
      (receipt ? (receipt.state === 'applied' ? 'good' : 'caution') : 'ghost');
    const receiptList = by('receipt-list');
    receiptList.replaceChildren();
    if (receipt) {
      const spec = kinds[receipt.kind] || [null, false, false];
      row(receiptList, 'Command', kindLabel(receipt.kind));
      row(receiptList, 'Answer', receipt.state, receipt.state === 'applied' ? null : 'warn');
      row(receiptList, 'Reason', LIMIT_LABELS[receipt.reason]
        ? limitLabel(receipt.reason) : receipt.reason.replace(/_/g, ' '));
      row(receiptList, 'Acknowledged afterwards', stateLabel(receipt.acknowledged));
      row(receiptList, 'Target state of this kind',
          spec[0] === null ? 'none' : stateLabel(spec[0]));
      row(receiptList, 'Needs fresh authorisation', spec[1] ? 'yes' : 'no');
      row(receiptList, 'Allowed under an emergency latch', spec[2] ? 'yes' : 'no');
    } else {
      row(receiptList, 'Command', 'none at this step');
      row(receiptList, 'Answer', 'no receipt written');
    }
    const receiptRows = by('receipt-rows');
    const shown = data.receipts.filter((r) => r.at_s <= frame.at_s).slice(-12).reverse();
    receiptRows.replaceChildren(...(shown.length ? shown : [null]).map((r) => {
      const tr = el('tr');
      const cell = (text, cls) => {
        const td = el('td', text, cls);
        tr.append(td);
        return td;
      };
      if (r === null) {
        cell('no receipt yet'); cell(''); cell(''); cell(''); cell(''); cell('');
        return tr;
      }
      cell('t' + r.at_s, 'num');
      cell(r.seq ? '#' + r.seq : '—', 'num');
      cell(kindLabel(r.kind));
      cell(r.state);
      cell(r.reason.replace(/_/g, ' '));
      cell(stateLabel(r.acknowledged));
      return tr;
    }));

    const counts = frame.counts;
    const meters = by('meters');
    meters.replaceChildren();
    const metric = (label, value, note, kind) => {
      const box = el('div', null, 'metric' + (kind ? ' ' + kind : ''));
      box.append(el('small', label), el('strong', String(value)), el('span', note));
      meters.append(box);
    };
    metric('Applied', counts.applied, 'commands that moved the acknowledged state', 'cool');
    metric('Rejected', counts.rejected, 'commands stopped by one named check', 'hot');
    metric('Pending', counts.pending, 'switches acknowledged as pending only');
    const countRows = by('count-rows');
    countRows.replaceChildren(...Object.keys(counts).sort().map((key) => {
      const tr = el('tr');
      tr.append(el('td', key.replace(/_/g, ' ')));
      tr.append(el('td', String(counts[key]), 'num'));
      return tr;
    }));
  }

  show(0, false);
})();
