(() => {
  'use strict';
  const data = JSON.parse(document.getElementById('protection-data').textContent);
  const frames = data.frames, sections = data.sections, limits = data.limits, caps = data.caps;
  const by = (id) => document.getElementById(id);
  const el = (tag, text, className) => {
    const node = document.createElement(tag);
    if (text !== undefined && text !== null) node.textContent = String(text);
    if (className) node.className = className;
    return node;
  };
  const badge = (text, kind) => el('span', text, 'badge ' + (kind || 'ghost'));
  const money = (cents) => '$' + (cents / 100).toFixed(2);
  const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
  const clockOf = (server_s) => {
    const within = ((server_s + limits.offset_min * 60) % 86400 + 86400) % 86400;
    const h = String(Math.floor(within / 3600)).padStart(2, '0');
    const m = String(Math.floor((within % 3600) / 60)).padStart(2, '0');
    const s = String(within % 60).padStart(2, '0');
    return h + ':' + m + ':' + s;
  };
  const TITLES = {
    clock_observed: ['Server clock advanced', 'The observed server second moved by a believable step, so the week keeps its day number.'],
    clock_reobserved: ['Same server second re-observed', 'A repeated second is not a fault; it simply proves nothing new.'],
    clock_unsound: ['Clock refused: the week is unsound', 'The observed server time rolled back, leapt or was not a whole second. Everything that depends on the day number stops until a resync.'],
    clock_resynced: ['Clock resynced from the terminal', 'A later, monotonic server second was supplied, so the week is sound again. Arming is not restored automatically.'],
    resync_not_needed: ['No resync needed', 'The clock was already sound, so the resync changes nothing.'],
    resync_not_monotonic: ['Resync refused: not monotonic', 'A resync may only move the server time forward from where it was.'],
    feed_observed: ['Session feed recorded', 'The terminal session state agrees with the supplied table for this symbol and second.'],
    feed_disagrees_with_table: ['Feed disagrees with the supplied table', 'The stricter of the two readings wins, and the disagreement is named rather than averaged away.'],
    feed_not_matched: ['Feed not matched', 'The observation names a symbol that is not in the session table.'],
    quote_observed: ['Quote recorded', 'A whole, non-inverted price inside a session that at least allows quotes.'],
    quote_refused_session: ['Quote refused by the session', 'The effective session is below quote-only, so the price is not accepted as evidence.'],
    quote_refused_clock: ['Quote refused by the clock', 'The week is unsound, so no price can be dated honestly.'],
    quote_not_matched: ['Quote not matched', 'The quote names an unknown symbol or is not a usable whole price pair.'],
    equity_mark_observed: ['Equity mark recorded', 'A whole positive equity reading inside the latched day.'],
    equity_mark_invalid: ['Equity mark invalid', 'Equity must be a whole positive number of cents.'],
    equity_mark_before_day_roll: ['Equity mark refused before the day roll', 'The observed day has moved on but the latched day has not, so this mark belongs to no proved day.'],
    daily_drawdown_latched: ['Daily drawdown latched', 'Equity reached ten percent below the day peak. The latch holds until the day is proved to have rolled.'],
    daily_target_latched: ['Daily target latched', 'Equity reached the day target. New entries stay off even if equity falls back afterwards.'],
    permission_observed: ['Arming permission recorded', 'The supplied permission state was read; only "present" clears the gate.'],
    permission_revoked_disarmed: ['Permission revoked: disarmed', 'Revocation disarms the week immediately and names its own gate afterwards.'],
    permission_state_unknown: ['Unknown permission state ignored', 'An unrecognised state is refused and leaves the previous state untouched.'],
    config_verified: ['Config bundle verified', 'Every required key is present exactly once and the supplied key hash matches.'],
    config_duplicate_key: ['Config refused: duplicate key', 'A key appears twice, so the bundle cannot be trusted even if the hash matches.'],
    config_keys_missing: ['Config refused: keys missing', 'The bundle does not carry every required key.'],
    config_hash_mismatch: ['Config refused: hash mismatch', 'The supplied hash does not match the supplied keys.'],
    audit_observed: ['Audit row filed', 'An audit digest was filed for the day it names.'],
    audit_row_invalid: ['Audit row invalid', 'An audit row needs a whole day number and a sixteen-character digest.'],
    daily_state_backed_up: ['Daily state backed up', 'The latched day state was filed under that day with a digest of its own contents.'],
    backup_refused_clock: ['Backup refused by the clock', 'A backup taken while the clock is unsound could not be dated honestly.'],
    daily_state_restored: ['Daily state restored', 'The day was really backed up, the digest matches and the clock is sound.'],
    restore_digest_mismatch: ['Restore refused: digest mismatch', 'The claimed digest is not the one that backup filed.'],
    restore_without_backup: ['Restore refused: no backup for that day', 'Nothing was ever filed for the day this restore claims.'],
    restore_refused_clock: ['Restore refused by the clock', 'Recovery state is not restored while the clock is unsound.'],
    day_rolled_latches_reset: ['Day rolled, latches reset', 'The boundary was reached with a sound clock and an audit row for the day, so the latches reset and arming is dropped.'],
    day_boundary_not_reached: ['Day roll refused: boundary not reached', 'The observed server time has not actually entered the day this roll names.'],
    day_already_current: ['Day already current', 'The latched day is already the day named.'],
    day_roll_needs_sound_clock_and_audit: ['Day roll refused: clock or audit', 'A day roll needs both a sound clock and an audit row for the day it enters.'],
    intensity_observed: ['Intensity recorded', 'A level within the allowed range was read; it changes no cap.'],
    intensity_invalid: ['Intensity invalid', 'An intensity level must be a whole number from zero.'],
    cap_override_refused: ['Cap override refused', 'A level above one is counted as an attempt to widen the caps and is refused. The caps themselves do not move.'],
    intent_fits_offline_review: ['Intent fits the offline review', 'Every gate that applies to this kind of intent is clear, so the review could run. No order exists and none is sent.'],
    intent_armed: ['Intent armed the week', 'Arming needs the permission, a proved open session, the config bundle and the audit row, all at once.'],
    intent_refused: ['Intent refused', 'At least one named gate is closed. The refusal is the whole answer.'],
    no_send_path_in_fixture: ['Send refused before any gate is read', 'This fixture has no send path, so the answer does not depend on any supplied fact.'],
    startup_recovered_same_day: ['Process restarted inside the same proved day', 'Arming and freshness are dropped, so new entries wait for a proved arming. The day start it recovered is still proved.'],
    startup_across_unproved_day: ['Restart across an unproved midnight', 'The process was down over the day boundary with no ticks. Nothing proves the new day yet, so the day start is unproved and the latches stay exactly where the proved day left them.'],
    startup_with_unsound_clock: ['Restart while the clock is unsound', 'A restart cannot prove a day start it cannot date, so the day is left unproved until the clock is resynced.'],
    startup_kind_unknown: ['Startup refused: unknown kind', 'Only an install or a restart is a recognised startup, and an unrecognised one keeps the previous arming.'],
    capital_movement_rebased: ['Capital movement re-based the day', 'Day-start equity, the target, the peak and equity all moved by the same amount, so the movement is neither profit nor loss.'],
    capital_would_empty_the_day: ['Capital movement refused: it would empty the day', 'The withdrawal is larger than the day can absorb, so it is refused and nothing moves.'],
    capital_refused_clock: ['Capital movement refused by the clock', 'Money cannot be dated honestly while the week is unsound, so the movement is refused and counted.'],
    capital_refused_missing_audit: ['Capital movement refused: no audit row', 'A movement is only applied to a day that has an audit row filed for it.'],
    capital_kind_unknown: ['Capital movement refused: unknown kind', 'Only a deposit or a withdrawal is recognised. A bonus or an adjustment is not a movement this fixture will book.'],
    capital_amount_invalid: ['Capital movement refused: invalid amount', 'An amount must be a whole positive number of cents.'],
    account_mode_approved: ['Account mode approved', 'Retail hedging with opposite-position permission granted is the only approved combination.'],
    account_mode_refused: ['Account mode refused: not approved', 'The reading is not the approved combination, so the week disarms and new entries stop. Managing existing exposure continues.'],
    account_mode_unreadable: ['Account mode unreadable', 'An unrecognised reading is refused and leaves the previous mode untouched.'],
    dependency_healthy: ['Dependency reported healthy', 'A proved-healthy dependency is one fewer reason to refuse an entry.'],
    dependency_impaired: ['Dependency impaired: disarmed', 'An impaired or unknown dependency disarms the week and stops new entries. The exposure already on the book can still be managed.'],
    dependency_unknown: ['Dependency reading refused', 'An unrecognised dependency or state is refused and changes nothing.'],
    day_start_snapshot_proved: ['Day-start snapshot proved', 'The day start is proved from a snapshot rather than derived, so the latches have a real baseline.'],
    day_start_derived_not_proved: ['Day start derived, not proved', 'A derived snapshot is recorded but does not prove the day. Entries stay refused until a proved one arrives.'],
    snapshot_before_day_roll: ['Snapshot refused before the day roll', 'The observed day has moved on but the latched day has not, so this snapshot belongs to no proved day.'],
    snapshot_invalid: ['Snapshot refused: invalid', 'A snapshot needs a whole positive number of cents and must say whether it was proved or derived.'],
    snapshot_refused_clock: ['Snapshot refused by the clock', 'A day start cannot be dated honestly while the week is unsound.'],
  };
  const GATE_LABELS = {
    gate_journal_unavailable: 'journal unavailable', clock_unsound: 'clock unsound',
    arming_permission_absent: 'arming permission absent', arming_permission_revoked: 'arming permission revoked',
    config_missing: 'config missing', config_duplicate_key: 'config duplicate key',
    config_keys_missing: 'config keys missing', config_hash_mismatch: 'config hash mismatch',
    audit_missing_for_day: 'audit missing for day', daily_drawdown: 'daily drawdown latched',
    daily_target: 'daily target latched', session_unknown: 'session unknown',
    session_closed: 'session closed', close_only: 'close only', quote_only: 'quote only',
    maintenance: 'maintenance', session_evidence_stale: 'session evidence stale',
    feed_disagrees_with_table: 'feed disagrees with table', current_quote_needed: 'current quote needed',
    already_armed: 'already armed', arm_requires_permission: 'arm needs permission',
    arm_requires_open_session: 'arm needs an open session',
    no_send_path_in_fixture: 'no send path in this fixture', unknown_intent_kind: 'unknown intent kind',
    symbol_not_in_session_table: 'symbol not in session table',
    account_mode_unapproved: 'account mode unapproved',
    opposite_position_permission_unproved: 'opposite-position permission unproved',
    install_entry_suppressed: 'install entry suppressed',
    restart_entry_suppressed: 'restart entry suppressed',
    dependencies_impaired: 'dependencies impaired',
    day_start_unproved: 'day start unproved',
  };
  const CLOCK_LABELS = {
    clock_rollback: 'rolled backwards', clock_jump: 'leapt forward', clock_invalid: 'not a whole second',
  };
  const CONFIG_LABELS = {
    config_missing: 'no bundle supplied', config_duplicate_key: 'duplicate key',
    config_keys_missing: 'keys missing', config_hash_mismatch: 'hash mismatch',
  };
  const MODE_LABELS = { hedging: 'retail hedging', netting: 'netting', unknown: 'unknown' };
  const OPPOSITE_LABELS = { granted: 'granted', denied: 'denied', unknown: 'unknown' };
  const STARTUP_LABELS = { install: 'fresh install', restart: 'restart' };
  const CAPITAL_LABELS = { deposit: 'deposit', withdrawal: 'withdrawal' };
  const DEP_LABELS = { api: 'terminal api', ui: 'dashboard', telegram: 'notifications',
    calendar: 'calendar', disk: 'local disk', network: 'network' };
  const DEP_STATE = { ok: 'healthy', impaired: 'impaired', unknown: 'unknown' };
  const SOURCE_LABELS = {
    proved: 'proved by a snapshot', derived: 'derived only', supplied: 'supplied with the week',
    awaiting_snapshot: 'awaiting this day\u2019s snapshot', missed_midnight: 'missed midnight',
    clock_unsound: 'clock unsound at startup',
  };
  const gateLabel = (code) => GATE_LABELS[code] || code.replace(/_/g, ' ');
  const MODE_KIND = { open: 'open', close_only: 'narrow', quote_only: 'narrow',
    maintenance: 'shut', session_closed: 'shut', session_unknown: 'stale' };

  let index = 0;
  const stepButtons = [];

  // --- static chrome -------------------------------------------------------------------------
  by('section-count').textContent = sections.length + ' sections · ' + frames.length + ' observations';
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
    const option = el('option', (i + 1) + '. t' + frame.at_s + ' · ' + frame.name + ' · ' + frame.summary);
    option.value = String(i);
    return option;
  }));
  by('jump').addEventListener('change', (event) => show(Number(event.target.value)));
  by('previous').addEventListener('click', () => show(index - 1));
  by('next').addEventListener('click', () => show(index + 1));
  by('see-gates').addEventListener('click', () => {
    const first = frames.findIndex((f) => f.outcome === 'intent_refused');
    show(first < 0 ? 0 : first);
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'ArrowRight') show(index + 1);
    if (event.key === 'ArrowLeft') show(index - 1);
  });

  const final = frames[frames.length - 1];
  by('hero-fit').textContent = String(final.counts.intents_fit);
  by('hero-refused').textContent = String(final.counts.intents_refused);

  // --- per-frame rendering --------------------------------------------------------------------
  function sessionCard(name, s) {
    const card = el('article', null, 'panel details');
    const head = el('div', null, 'panel-head');
    const left = el('div');
    left.append(el('p', 'SESSION READING', 'eyebrow'), el('h2', name));
    head.append(left, badge(s.effective_mode.replace(/_/g, ' '),
      s.effective_mode === 'open' ? 'good' : 'caution'));
    card.append(head);
    const values = el('div', null, 'session-values');
    const cell = (label, value, note, kind) => {
      const box = el('div', null, 'session-value' + (kind ? ' ' + kind : ''));
      box.append(el('h3', label), el('strong', value), el('small', note));
      return box;
    };
    values.append(
      cell('Supplied table', s.table_mode.replace(/_/g, ' '), 'What the fixture table says now',
           MODE_KIND[s.table_mode]),
      cell('Terminal feed', s.feed_mode === null ? 'none yet' : s.feed_mode.replace(/_/g, ' '),
           s.session_source.replace(/_/g, ' ') + (s.session_fresh ? ' · current' : ' · not current'),
           s.feed_mode === null ? 'stale' : MODE_KIND[s.feed_mode]),
      cell('Quote', s.quote_fresh ? 'current' : 'not current',
           s.bid === null ? 'no accepted price' : s.bid + ' / ' + s.ask,
           s.quote_fresh ? 'open' : 'narrow'),
      cell('Effective', s.effective_mode.replace(/_/g, ' '), 'the stricter reading always wins',
           MODE_KIND[s.effective_mode]));
    card.append(values);
    const flags = el('ul', null, 'session-flag');
    const flag = (text, kind) => {
      const li = el('li');
      li.append(badge(text, kind));
      flags.append(li);
    };
    if (s.problem) flag(s.problem.replace(/_/g, ' '), 'caution');
    if (!s.session_fresh) flag('session evidence not current', 'ghost');
    if (!flags.children.length) flag('nothing outstanding', 'good');
    card.append(flags);
    return card;
  }

  function show(next, focus = true) {
    index = Math.max(0, Math.min(frames.length - 1, next));
    if (focus) by('event-title').focus();
    const frame = frames[index];
    const section = sections.find((s) => frame.index >= s.first && frame.index <= s.last) || sections[0];
    const [title, note] = TITLES[frame.outcome] || [frame.outcome.replace(/_/g, ' '), ''];
    by('counter').textContent = (index + 1) + ' / ' + frames.length;
    by('arrival').textContent = 't' + frame.at_s + ' · day ' + frame.day + ' · ' +
      DAYS[frame.weekday] + ' ' + clockOf(frame.server_s) + ' server';
    const status = by('status');
    status.textContent = frame.name.replace(/_/g, ' ') + ' · ' + frame.outcome.replace(/_/g, ' ');
    status.className = 'badge ' + (frame.gates.length || frame.outcome === 'intent_refused' ? 'caution' : 'good');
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

    const gates = by('gates');
    gates.replaceChildren(...(frame.gates.length ? frame.gates : [null]).map((code) => {
      const li = el('li');
      li.append(code === null ? badge('every entry gate is clear', 'good')
                              : badge(gateLabel(code), 'caution'));
      return li;
    }));
    by('gates-note').textContent = frame.gates.length
      ? 'A new entry could not even be evaluated at this step. Closing existing exposure is judged on a shorter list: only the clock, the journal and the session mode gate an exit.'
      : 'No gate blocks a new entry review at this step. That is still not an order: this fixture has no send path, no broker and no terminal.';

    const intent = frame.intent;
    by('intent-badge').textContent = intent
      ? (frame.intent_now ? 'just asked · ' : 'last answer · ') +
        (intent.gates.length ? 'refused' : 'fits review')
      : 'none yet';
    by('intent-badge').className = 'badge ' + (intent ? (intent.gates.length ? 'caution' : 'good') : 'ghost');
    const intentList = by('intent-list');
    intentList.replaceChildren();
    const row = (term, value) => {
      const wrap = el('div');
      wrap.append(el('dt', term), el('dd', value));
      intentList.append(wrap);
    };
    if (intent) {
      row('Intent', intent.kind.replace(/_/g, ' ') + ' on ' + intent.symbol);
      row('Asked at', 't' + intent.at_s + (frame.intent_now ? ' · this step' : ' · earlier'));
      row('Answer', intent.gates.length ? 'refused' : 'fits the offline review');
      row('Gates named', intent.gates.length ? intent.gates.map(gateLabel).join(', ') : 'none');
    } else {
      row('Intent', 'no intent has been asked yet');
      row('Answer', 'nothing to answer');
    }

    by('sessions').replaceChildren(...Object.keys(frame.symbols).sort()
      .map((name) => sessionCard(name, frame.symbols[name])));

    const protect = by('protect-list');
    protect.replaceChildren();
    const trow = (term, value) => {
      const wrap = el('div');
      wrap.append(el('dt', term), el('dd', value));
      protect.append(wrap);
    };
    trow('Account mode', MODE_LABELS[frame.account_mode] || frame.account_mode);
    trow('Opposite-position permission', OPPOSITE_LABELS[frame.opposite] || frame.opposite);
    trow('Mode approved', frame.mode_approved ? 'approved' : 'not approved');
    trow('Last startup', frame.startup === null ? 'none recorded'
         : STARTUP_LABELS[frame.startup] + (frame.rearmed ? ' · re-armed since'
                                                          : ' · not re-armed since'));
    trow('Entries suppressed', String(frame.protection_counts.entries_suppressed));
    trow('Day start', frame.day_start_proved ? 'proved · ' + money(frame.day_start_cents)
         : 'unproved · ' + SOURCE_LABELS[frame.day_start_source]);
    trow('Impaired dependencies', frame.impaired.length
         ? frame.impaired.map((name) => DEP_LABELS[name] || name).join(', ') : 'none');
    by('deps').replaceChildren(...data.dependencies.map((name) => {
      const state = frame.dependencies[name];
      const li = el('li');
      li.append(badge((DEP_LABELS[name] || name) + ' · ' + DEP_STATE[state],
                      state === 'ok' ? 'good' : state === 'impaired' ? 'caution' : 'ghost'));
      return li;
    }));

    by('capital-rows').replaceChildren(...frame.movements.map((m) => {
      const tr = el('tr');
      tr.append(el('td', 't' + m.at_s, 'num'), el('td', String(m.day), 'num'),
                el('td', CAPITAL_LABELS[m.kind] || m.kind), el('td', money(m.cents), 'num'),
                el('td', money(m.day_start), 'num'), el('td', money(m.target), 'num'),
                el('td', money(m.peak), 'num'));
      return tr;
    }));
    if (!frame.movements.length) {
      const tr = el('tr'), td = el('td', 'no capital movement has been applied yet');
      td.colSpan = 7;
      tr.append(td);
      by('capital-rows').append(tr);
    }
    const capital = by('capital-list');
    capital.replaceChildren();
    const crow = (term, value) => {
      const wrap = el('div');
      wrap.append(el('dt', term), el('dd', value));
      capital.append(wrap);
    };
    crow('Day start now', money(frame.day_start_cents) + ' · supplied base ' +
         money(data.facts.day_start_equity_cents));
    crow('Target now', money(frame.target_cents));
    crow('Movements applied', String(frame.protection_counts.movements_applied));
    crow('Movements refused', String(frame.protection_counts.movements_refused));
    crow('Booked as profit or loss', 'never');

    const floor = Math.floor(frame.peak_cents * 90 / 100);
    by('meters').replaceChildren(
      metric('Equity now', money(frame.equity_cents), 'latched day ' + frame.latched_day,
             frame.drawdown ? 'hot' : ''),
      metric('Day peak', money(frame.peak_cents), 'drawdown floor ' + money(floor),
             frame.drawdown ? 'hot' : 'cool'),
      metric('Day target', money(frame.target_cents),
             frame.target_hit ? 'reached and latched' : 'not reached', frame.target_hit ? 'hot' : ''));
    const latches = by('latch-list');
    latches.replaceChildren();
    const lrow = (term, value) => {
      const wrap = el('div');
      wrap.append(el('dt', term), el('dd', value));
      latches.append(wrap);
    };
    lrow('Day start equity', money(frame.day_start_cents) +
         (frame.day_start_cents === data.facts.day_start_equity_cents ? '' : ' · re-based'));
    lrow('Observed day / latched day', frame.day + ' / ' + frame.latched_day);
    lrow('Drawdown latch', frame.drawdown ? 'latched' : 'clear');
    lrow('Target latch', frame.target_hit ? 'latched' : 'clear');
    lrow('Per-entry cap', caps.per_entry_percent + '% of day-start equity');
    lrow('Aggregate cap', caps.aggregate_percent + '% of day-start equity');
    lrow('Projected margin cap', caps.projected_margin_percent + '% of day-start equity');
    lrow('Refused cap overrides', String(frame.counts.cap_overrides_refused));

    const proofs = by('proof-list');
    proofs.replaceChildren();
    const prow = (term, value) => {
      const wrap = el('div');
      wrap.append(el('dt', term), el('dd', value));
      proofs.append(wrap);
    };
    prow('Server clock', frame.clock.sound ? 'sound'
         : 'unsound · ' + (CLOCK_LABELS[frame.clock.problem] || 'refused'));
    prow('Clock faults seen', String(frame.counts.clock_faults));
    prow('Arming permission', frame.permission);
    prow('Armed', frame.armed ? 'armed' : 'not armed');
    prow('Config bundle', frame.config_ok ? 'verified'
         : 'refused · ' + (CONFIG_LABELS[frame.config_problem] || 'not supplied'));
    prow('Audit row for this day', frame.audit_ok ? 'filed' : 'missing');
    prow('Quote window', limits.max_age_s + 's · session window ' + limits.session_max_age_s + 's');
    prow('Largest accepted clock step', limits.max_jump_s + 's');
    prow('Restores refused', String(frame.counts.restores_refused));
    prow('Startups seen', String(frame.protection_counts.startups));
    prow('Dependency faults seen', String(frame.protection_counts.dependency_faults));
    prow('Derived snapshots refused as proof', String(frame.protection_counts.snapshots_derived));
    prow('Week status', frame.status.replace(/_/g, ' '));

    const counters = Object.keys(frame.counts).sort().map((key) => [key, frame.counts[key]])
      .concat(Object.keys(frame.protection_counts).sort()
        .map((key) => [key, frame.protection_counts[key]]));
    by('count-rows').replaceChildren(...counters.map(([key, value]) => {
      const tr = el('tr');
      tr.append(el('td', key.replace(/_/g, ' ')), el('td', String(value), 'num'));
      return tr;
    }));
  }

  function metric(label, value, note, kind) {
    const box = el('div', null, 'metric' + (kind ? ' ' + kind : ''));
    box.append(el('small', label), el('strong', value), el('span', note));
    return box;
  }

  show(0, false);
})();
