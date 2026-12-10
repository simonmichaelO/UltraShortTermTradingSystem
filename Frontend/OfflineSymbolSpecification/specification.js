(() => {
  'use strict';
  const data = JSON.parse(document.getElementById('specification-data').textContent);
  const frames = data.frames, sections = data.sections, outcomes = data.outcomes,
        reasons = data.reasons, statuses = data.statuses, anchor = data.anchor,
        evidence = data.evidence, refusals = data.refusals,
        COUNTERS = data.counter_order, CLOCK = data.clock_columns;
  const by = (id) => document.getElementById(id);
  const el = (tag, text, className) => {
    const node = document.createElement(tag);
    if (text !== undefined && text !== null) node.textContent = String(text);
    if (className) node.className = className;
    return node;
  };

  const NAMES = { EURUSD: 'euro', XAUUSD: 'gold', BTCUSD: 'bitcoin', ETHUSD: 'ether',
                  AUDUSD: 'aussie', GBPUSD: 'sterling', NZDUSD: 'kiwi', USDCAD: 'loonie',
                  USDCHF: 'swissie', USDJPY: 'yen' };
  const FAMILIES = { fx: 'FX pair', metal: 'Metal', crypto: 'Crypto CFD' };
  const ROW_NAMES = { entity: 'broker entity', account: 'account reading',
                      offset: 'offset pair', calendar: 'Calendar reading', field: 'spec field',
                      session: 'session window', maintenance: 'maintenance notice',
                      midnight: 'midnight claim', swap: 'swap rollover', query: 'scope question' };
  const FIELD_STATES = { observed: 'Observed', advertised: 'Advertised only',
                         absent: 'Reported absent', unavailable: 'Reported unavailable',
                         stale: 'Stale', unread: 'Never read' };
  const MARKET_STATES = { open: 'Open now', closed: 'Observed closed',
                          maintenance: 'Maintenance', unknown: 'Not proved' };
  const FIELD_LABELS = { contract_size: 'Contract size', volume_min_e6: 'Minimum volume',
                         volume_step_e6: 'Volume step', volume_max_e6: 'Maximum volume',
                         digits: 'Digits', point_e6: 'Point', trade_mode: 'Trade mode' };
  const FACT_LABELS = { at_s: 'Second', observed_s: 'Observed at', name: 'Entity name',
                        terms: 'Collection terms', mode: 'Account mode',
                        opposite_position: 'Opposite position', local_s: 'Local second',
                        server_s: 'Server second', advertised_s: 'Advertised offset',
                        day: 'Weekday', symbol: 'Instrument', field: 'Field',
                        availability: 'Availability', source: 'Source', value: 'Read as',
                        kind: 'Session kind', open_minute: 'Window opens',
                        close_minute: 'Window closes', long_cents: 'Long swap',
                        short_cents: 'Short swap' };
  const MONEY_FACTS = new Set(['long_cents', 'short_cents']);
  const VOLUME_FIELDS = new Set(['volume_min_e6', 'volume_step_e6', 'volume_max_e6']);
  const GOOD = new Set(['entity_confirmed', 'hedging_confirmed', 'offset_proved', 'calendar_read',
                        'field_recorded', 'session_recorded', 'maintenance_recorded',
                        'midnight_proved', 'swap_recorded', 'symbol_in_scope']);
  const SOFT = new Set(['entity_invalid', 'account_mode_invalid', 'offset_invalid',
                        'offset_stale', 'offset_from_the_future', 'calendar_invalid',
                        'calendar_stale', 'calendar_from_the_future', 'field_invalid',
                        'field_stale', 'field_from_the_future', 'session_invalid',
                        'session_stale', 'session_from_the_future', 'maintenance_invalid',
                        'maintenance_stale', 'maintenance_from_the_future', 'midnight_invalid',
                        'midnight_stale', 'midnight_from_the_future', 'swap_invalid',
                        'symbol_unknown', 'field_absent', 'field_unavailable']);
  const METERS = [['queries', 'Instruments judged', 'A refused name is never counted here'],
                  ['in_scope', 'In scope', 'Everything proved and the market open'],
                  ['out_of_scope', 'Out of scope', 'At least one named reason blocks it'],
                  ['midnights_refused', 'Midnights refused', 'Only a broker server advances the day']];
  const COUNTER_NAMES = {
    entities: 'Entity readings', entities_confirmed: 'Entities confirmed',
    terms_unverified: 'Terms unverified', terms_ambiguous: 'Terms ambiguous',
    account_modes: 'Account readings', hedging_confirmed: 'Hedging confirmed',
    netting_readings: 'Netting readings', mode_unproved: 'Mode unproved',
    permission_denied: 'Permission denied', permission_unproved: 'Permission unproved',
    offsets: 'Offset pairs measured', offsets_proved: 'Offsets proved',
    offsets_disputed: 'Offsets disputed', offsets_stale: 'Offset measurements stale',
    calendars: 'Calendar readings', calendars_read: 'Calendar readings adopted',
    calendars_disputed: 'Calendar readings disputed', calendars_stale: 'Calendar readings stale',
    fields: 'Specification readings', fields_observed: 'Fields observed',
    fields_advertised: 'Fields only advertised', fields_absent: 'Fields reported absent',
    fields_unavailable: 'Fields reported unavailable', fields_stale: 'Field readings stale',
    sessions: 'Session readings', sessions_observed: 'Sessions observed',
    sessions_advertised: 'Sessions only advertised', sessions_stale: 'Session readings stale',
    maintenance_windows: 'Maintenance windows recorded',
    maintenances_stale: 'Maintenance notices stale',
    midnights: 'Midnight claims', midnights_proved: 'Midnights proved',
    midnights_refused: 'Midnights refused', midnights_stale: 'Midnight observations stale',
    swaps: 'Swap rollovers offered', swaps_recorded: 'Swap rollovers recorded',
    queries: 'Instruments judged', in_scope: 'Instruments in scope',
    out_of_scope: 'Instruments out of scope', unknown_symbols: 'Names outside the binding set',
    evidence_from_the_future: 'Readings dated after arrival', evidence_stale: 'Readings too old',
    evidence_invalid: 'Readings malformed',
  };
  const EVIDENCE_NAMES = {
    entity: 'Entity read', account: 'Account read', offset: 'Offset proved',
    calendar: 'Calendar read', field_observed: 'Field observed',
    field_advertised: 'Field advertised', field_absent: 'Field absent',
    field_unavailable: 'Field unavailable', session_observed: 'Session observed',
    session_advertised: 'Session advertised', maintenance: 'Maintenance recorded',
    midnight: 'Broker midnight proved', swap: 'Swap rollover recorded',
    in_scope: 'Instrument in scope', out_of_scope: 'Instrument out of scope',
  };
  const REFUSAL_KINDS = { entity: 'Entity', account: 'Account', offset: 'Server offset',
                          calendar: 'Calendar', field: 'Specification field',
                          session: 'Session window', maintenance: 'Maintenance',
                          midnight: 'Daily reset', swap: 'Swap rollover', scope: 'Scope' };

  const sym = (code) => (NAMES[code] ? NAMES[code] + ' (' + code + ')' : String(code));
  const hhmm = (minute) => (typeof minute === 'number'
    ? String(Math.floor(minute / 60)).padStart(2, '0') + ':'
      + String(minute % 60).padStart(2, '0')
    : String(minute));
  const windowText = (open, close) => (open === close ? 'closed all day'
    : hhmm(open) + '–' + hhmm(close));
  // The inventory carries the reducer's own window string; only the dash is a view concern.
  const windowCell = (text) => String(text).replace(/^(\d{2}:\d{2})-(\d{2}:\d{2})$/,
                                                    '$1–$2');
  const money = (cents) => {
    if (typeof cents !== 'number' || !Number.isInteger(cents)) return String(cents);
    const sign = cents < 0 ? '−' : '';
    const abs = Math.abs(cents);
    return sign + '$' + Math.floor(abs / 100) + '.' + String(abs % 100).padStart(2, '0');
  };
  const lots = (e6) => (typeof e6 === 'number' && Number.isInteger(e6)
    ? (e6 / 1000000).toFixed(6).replace(/0+$/, '').replace(/\.$/, '') + ' lots' : String(e6));
  const fieldText = (field, value) => {
    if (value === null || value === undefined) return 'nothing supplied';
    if (field === 'trade_mode') return String(value).replace(/_/g, ' ');
    if (VOLUME_FIELDS.has(field)) return lots(value) + ' (' + value + ')';
    if (field === 'point_e6') return (value / 1000000).toFixed(6).replace(/0+$/, '')
                                     .replace(/\.$/, '');
    return String(value);
  };
  const tone = (outcome) => (GOOD.has(outcome) ? 'good' : SOFT.has(outcome) ? 'ghost' : 'caution');
  const title = (outcome) => (outcomes[outcome] ? outcomes[outcome][0] : String(outcome));
  const note = (outcome) => (outcomes[outcome] ? outcomes[outcome][1] : '');
  const reasonTitle = (code) => (reasons[code] ? reasons[code][0] : String(code).replace(/_/g, ' '));
  const reasonNote = (code) => (reasons[code] ? reasons[code][1] : '');
  const stateTag = (state) => el('span', FIELD_STATES[state] || String(state),
                                 'tag ' + (state === 'observed' ? 'good'
                                   : state === 'unread' ? 'plain' : 'bad'));
  const marketTag = (state) => el('span', MARKET_STATES[state] || String(state),
                                  'tag ' + (state === 'open' ? 'good'
                                    : state === 'closed' ? 'plain' : 'warn'));
  const sectionOf = (index) => sections.find((s) => index >= s.first && index <= s.last) || null;
  // A frame carries the review it was rendered from in compact column order; these read it back.
  const clockOf = (frame) => {
    const out = {};
    CLOCK.forEach((key, i) => { out[key] = frame.clock[i]; });
    return out;
  };
  const countsOf = (frame) => {
    const out = {};
    COUNTERS.forEach((key, i) => { out[key] = frame.counts[i]; });
    return out;
  };
  const evidenceOf = (frame) => evidence.slice(0, frame.evidence_n);
  const refusalsOf = (frame) => refusals.slice(0, frame.refusals_n);

  function factText(key, value) {
    if (value === null) return 'nothing supplied';
    if (key === 'symbol') return sym(value);
    if (key === 'field') return (FIELD_LABELS[value] || String(value)) + ' (' + value + ')';
    if (key === 'value') return String(value).replace(/_/g, ' ');
    if (MONEY_FACTS.has(key)) return money(value);
    if (key === 'open_minute' || key === 'close_minute') return hhmm(value);
    if (key === 'advertised_s') return value + ' s';
    if (typeof value === 'string') return value.replace(/_/g, ' ');
    return String(value);
  }

  function evidenceDetail(entry) {
    if (entry.kind === 'entity') return entry.name + ' · terms ' + entry.terms;
    if (entry.kind === 'account') return entry.mode.replace(/_/g, ' ') + ' · opposite position '
      + entry.opposite_position;
    if (entry.kind === 'offset') return entry.seconds + ' s · ' + entry.state
      + (entry.advertised_s === null ? '' : ' · advertised ' + entry.advertised_s + ' s');
    if (entry.kind === 'calendar') return 'the Calendar named ' + entry.day;
    if (entry.kind.indexOf('field_') === 0) {
      return sym(entry.symbol) + ' ' + (FIELD_LABELS[entry.field] || entry.field) + ' '
        + (entry.availability === 'present' ? fieldText(entry.field, entry.value)
                                            : 'reported ' + entry.availability)
        + ' · ' + entry.source;
    }
    if (entry.kind.indexOf('session_') === 0) {
      return sym(entry.symbol) + ' ' + entry.day + ' ' + entry.session_kind + ' session '
        + windowText(entry.open_minute, entry.close_minute) + ' · ' + entry.source;
    }
    if (entry.kind === 'maintenance') return sym(entry.symbol) + ' on ' + entry.day;
    if (entry.kind === 'midnight') return entry.day + ' · ' + entry.source.replace(/_/g, ' ');
    if (entry.kind === 'swap') return sym(entry.symbol) + ' ' + entry.day + ' · long '
      + money(entry.long_cents) + ', short ' + money(entry.short_cents);
    if (entry.kind === 'in_scope') return sym(entry.symbol) + ' · market ' + entry.state;
    const grouped = [];
    entry.reasons.forEach((code) => {
      const title = reasonTitle(code), hit = grouped.find((row) => row.title === title);
      if (hit) hit.n += 1;
      else grouped.push({ title: title, n: 1 });
    });
    return sym(entry.symbol) + ' · market ' + entry.state + ' · '
      + (grouped.length ? grouped.map((row) => row.title + (row.n > 1 ? ' ×' + row.n : ''))
        .join(', ') : 'no reason recorded');
  }

  // --- static scaffolding -------------------------------------------------------------------------
  const last = frames[frames.length - 1];
  const lastCounts = countsOf(last);
  by('hero-in-scope').textContent = String(lastCounts.in_scope);
  by('hero-out').textContent = String(lastCounts.out_of_scope);
  by('section-count').textContent = sections.length + ' sections · ' + frames.length
                                    + ' supplied facts';

  const stepButtons = [], caseButtons = [];
  by('cases').replaceChildren(...sections.map((section, i) => {
    const button = el('button');
    button.type = 'button';
    button.dataset.first = String(section.first);
    button.append(el('span', String(i + 1).padStart(2, '0'), 'case-index'),
                  el('span', section.title, 'step-copy'));
    button.addEventListener('click', () => show(section.first));
    caseButtons.push(button);
    return button;
  }));
  by('steps').replaceChildren(...frames.map((frame) => {
    const item = el('li'), button = el('button');
    button.type = 'button';
    button.dataset.index = String(frame.index);
    const copy = el('span', frame.summary, 'step-copy');
    button.append(el('span', String(frame.index).padStart(3, '0'), 'step-index'), copy);
    button.addEventListener('click', () => show(frame.index));
    stepButtons.push(button);
    item.append(button);
    return item;
  }));
  by('jump').replaceChildren(...frames.map((frame) => {
    const option = el('option', frame.index + '. t' + frame.at_s + ' · ' + ROW_NAMES[frame.name]
      + ' · ' + frame.summary);
    option.value = String(frame.index);
    return option;
  }));

  // --- per-frame rendering ------------------------------------------------------------------------
  function dl(target, pairs) {
    target.replaceChildren(...pairs.filter((pair) => pair).map((pair) => {
      const wrap = el('div');
      wrap.append(el('dt', pair[0]), el('dd', pair[1], pair[2]));
      return wrap;
    }));
  }

  function renderClock(frame) {
    const clock = clockOf(frame);
    const proved = clock.offset_state === 'proved';
    dl(by('clock-list'), [
      ['Offset state', clock.offset_state.replace(/_/g, ' '), proved ? 'tag good' : 'tag bad'],
      proved ? ['Measured offset', clock.offset_seconds + ' s ahead of the fixture clock'] : null,
      ['Advertised figure', clock.offset_advertised === null ? 'none supplied'
        : clock.offset_advertised + ' s'],
      proved && clock.offset_local !== null ? ['Timestamp pair', clock.offset_local + ' → '
        + clock.offset_server] : null,
      ['Proved weekday', clock.day || 'not derived'],
      ['Weekday the clock implies', clock.derived_day || 'not derived'],
      ['Minute of the server day', clock.minute_of_day === null ? 'not derived'
        : hhmm(clock.minute_of_day) + ' (' + clock.minute_of_day + ')'],
      ['Calendar reading', clock.calendar_day || 'none adopted'],
      ['Server second', proved ? String(frame.at_s + clock.offset_seconds) : 'not derivable'],
    ]);
    by('clock-note').textContent = proved
      ? 'The offset came from a paired local and server timestamp, so the weekday, the minute of '
        + 'the day and every session answer below are derived rather than assumed. The weekday '
        + 'convention is a fixture fact: server second ' + anchor.day_zero_s + ' began '
        + anchor.days[0] + '.'
      : 'No weekday, no minute of the day and no session answer exists while the offset is '
        + clock.offset_state + '. An advertised figure is not a measurement, and a dispute '
        + 'withdraws the derived weekday rather than picking a winner.';
  }

  function renderAccount(frame) {
    const clock = clockOf(frame), counts = countsOf(frame);
    dl(by('account-list'), [
      ['Broker entity', clock.entity_name || 'none read'],
      ['Collection terms', clock.entity_terms ? clock.entity_terms.replace(/_/g, ' ')
        : 'none read', clock.entity_terms === 'verified' ? 'tag good' : 'tag bad'],
      ['Account mode', clock.mode.replace(/_/g, ' '),
       clock.mode === 'hedging' ? 'tag good' : 'tag bad'],
      ['Opposite-position permission', clock.permission.replace(/_/g, ' '),
       clock.permission === 'granted' ? 'tag good' : 'tag bad'],
      ['Instruments in scope', String(counts.in_scope) + ' of ' + anchor.instruments.length],
    ]);
    by('account-note').textContent = 'Retail hedging mode and opposite-position permission are both '
      + 'required, and both come from authoritative account evidence: a netting reading, an '
      + 'unproved mode, a denied permission and unverified collection terms each block every '
      + 'instrument at once.';
  }

  function renderFact(frame) {
    const facts = frame.facts;
    const pairs = [['Supplied fact', ROW_NAMES[frame.name]]];
    for (const key of Object.keys(facts)) {
      if (key === 'at_s') continue;
      pairs.push([FACT_LABELS[key] || key, factText(key, facts[key])]);
    }
    pairs.push(['Age of the reading', facts.observed_s === undefined ? 'not dated'
      : (facts.at_s - facts.observed_s) + ' s']);
    dl(by('fact-list'), pairs);
    const verdict = by('fact-verdict');
    const blocked = frame.subject ? frame.subject.blocking.length : 0;
    verdict.textContent = frame.name === 'query'
      ? (frame.outcome === 'symbol_in_scope' ? 'In scope on the proved weekday'
        : frame.outcome === 'symbol_out_of_scope'
          ? 'Out of scope · ' + blocked + ' named reason' + (blocked === 1 ? '' : 's')
          : 'Name outside the binding set')
      : (GOOD.has(frame.outcome) ? 'Reading adopted' : 'Reading refused');
    verdict.className = 'badge ' + tone(frame.outcome);
    const seen = refusalsOf(frame);
    const own = seen.length && seen[seen.length - 1].at_s === frame.at_s
      ? seen[seen.length - 1] : null;
    const list = by('reason-list');
    if (frame.subject && frame.subject.blocking.length) {
      list.replaceChildren(...frame.subject.blocking.map((reason) => {
        const item = el('li');
        item.append(el('span', reasonTitle(reason.code) + ' · ' + reason.subject,
                       'badge caution'));
        return item;
      }));
    } else if (own) {
      const item = el('li'), said = String(own.reason).replace(/_/g, ' ');
      item.append(el('span', (REFUSAL_KINDS[own.kind] || own.kind) + ' refused · ' + said
        + (own.subject && own.subject !== said ? ' · ' + own.subject : ''), 'badge caution'));
      list.replaceChildren(item);
    } else {
      list.replaceChildren();
    }
    by('fact-note').textContent = note(frame.outcome);
  }

  function renderInventory(frame) {
    const clock = clockOf(frame), day = clock.day;
    by('inventory-badge').textContent = day ? 'proved weekday ' + day : 'no proved weekday';
    by('inventory-rows').replaceChildren(...frame.inventory.map((line) => {
      const row = {};
      data.inventory_columns.forEach((key, i) => { row[key] = line[i]; });
      const inScope = row.scope === 1;
      const tr = el('tr', null, inScope ? 'scope-in' : undefined);
      tr.append(el('td', sym(row.symbol)), el('td', FAMILIES[row.family] || row.family),
                  el('td', row.observed + ' of ' + anchor.fields.length, 'num'),
                  el('td', windowCell(row.quote), 'num'),
                  el('td', windowCell(row.trade), 'num'));
      const market = el('td');
      market.append(marketTag(row.state));
      tr.append(market);
      const scope = el('td');
      scope.append(el('span', inScope ? 'In scope' : 'Out of scope · ' + row.blocked,
                      'tag ' + (inScope ? 'good' : 'bad')));
      tr.append(scope);
      return tr;
    }));
    by('inventory-note').textContent = day
      ? 'Read on the proved server weekday "' + day + '" at ' + hhmm(clock.minute_of_day)
        + '. "Closed all day" is an observed closure and "never read" is missing proof, and the '
        + 'two are kept apart because a closed market is a session state, not an unread one.'
      : 'Without a proved offset there is no weekday to read a session against, so every market '
        + 'state is unproved rather than closed.';
  }

  function renderDetail(frame) {
    const row = frame.subject;
    const fields = by('field-rows'), sessions = by('session-rows'), detail = by('detail-note');
    if (!row) {
      fields.replaceChildren(emptyRow(3, 'No scope question was asked at this step.'));
      sessions.replaceChildren(emptyRow(4, 'Nothing to show until an instrument is judged.'));
      detail.textContent = 'The inventory above is re-derived at every step; this panel only '
        + 'opens for a step that asked about one instrument by name.';
      return;
    }
    fields.replaceChildren(...anchor.fields.map((field) => {
      const tr = el('tr');
      const state = el('td');
      state.append(stateTag(row.fields[field]));
      const held = row.fields[field] === 'observed' || row.fields[field] === 'advertised';
      tr.append(el('td', FIELD_LABELS[field] + ' (' + field + ')'), state,
                el('td', held && data.specs[row.symbol]
                  ? fieldText(field, data.specs[row.symbol][field]) : 'nothing adopted', 'num'));
      return tr;
    }));
    const keys = Object.keys(row.sessions).sort();
    sessions.replaceChildren(...(keys.length ? keys.map((key) => {
      const entry = row.sessions[key];
      const parts = key.split(':');
      const tr = el('tr');
      tr.append(el('td', parts[0]), el('td', parts[1]),
                el('td', windowText(entry.open_minute, entry.close_minute), 'num'),
                el('td', entry.source + (entry.state === 'stale' ? ' · stale' : '')));
      return tr;
    }) : [emptyRow(4, 'No session window has ever been read for this instrument.')]));
    detail.textContent = sym(row.symbol) + ' is a ' + (FAMILIES[row.family] || row.family)
      + '. Its market state on the proved weekday is "' + (MARKET_STATES[row.session_state]
      || row.session_state) + '", and ' + (row.blocking.length
        ? row.blocking.length + ' named reason' + (row.blocking.length === 1 ? '' : 's')
          + ' keep it out of scope.'
        : 'nothing blocks it.');
  }

  function emptyRow(span, text) {
    const tr = el('tr'), td = el('td', text, 'wrap');
    td.colSpan = span;
    tr.append(td);
    return tr;
  }

  function renderBlocking(frame) {
    const row = frame.subject;
    const badge = by('blocking-badge'), body = by('blocking-rows'), note2 = by('blocking-note');
    if (!row) {
      badge.textContent = 'no instrument judged';
      body.replaceChildren(emptyRow(3, 'This step supplied a reading rather than asking a '
        + 'question, so no instrument was judged here.'));
      note2.textContent = 'Blocking reasons are re-derived at every step from the readings '
        + 'adopted so far, in one fixed order: entity, terms, account mode, permission, server '
        + 'offset, Calendar, then this instrument\'s fields, trade mode, sessions and market.';
      return;
    }
    badge.textContent = row.blocking.length
      ? row.blocking.length + ' of ' + anchor.reasons.length + ' reasons'
      : 'nothing blocks it';
    badge.className = 'badge ' + (row.blocking.length ? 'caution' : 'good');
    body.replaceChildren(...(row.blocking.length ? row.blocking.map((reason) => {
      const tr = el('tr');
      tr.append(el('td', reasonTitle(reason.code)), el('td', reason.subject, 'num'),
                el('td', reasonNote(reason.code), 'wrap'));
      return tr;
    }) : [emptyRow(3, 'Every specification field was observed and is fresh, both of today\'s '
      + 'sessions were observed, the market is open, and the entity, the terms, the account mode, '
      + 'the permission, the offset and the Calendar all agree.')]));
    note2.textContent = 'A reason names its subject, so seven missing fields are seven reasons '
      + 'rather than one: the checklist asks for unavailable and missing fields to be noted '
      + 'individually, never defaulted.';
  }

  function renderRefusals(frame) {
    const seen = refusalsOf(frame);
    by('refusal-badge').textContent = seen.length + ' of ' + refusals.length + ' refusals';
    by('refusal-rows').replaceChildren(...(seen.length ? seen.map((refusal) => {
      const tr = el('tr');
      tr.append(el('td', String(refusal.at_s), 'num'),
                el('td', REFUSAL_KINDS[refusal.kind] || refusal.kind),
                el('td', refusal.symbol ? sym(refusal.symbol) : 'account-wide'),
                el('td', String(refusal.reason).replace(/_/g, ' ')),
                el('td', refusal.subject, 'wrap'));
      return tr;
    }) : [emptyRow(5, 'Nothing has been refused yet.')]));
  }

  function renderEvidence(frame) {
    const adopted = evidenceOf(frame);
    by('evidence-badge').textContent = adopted.length + ' of ' + evidence.length
      + ' adopted readings';
    by('evidence-rows').replaceChildren(...(adopted.length ? adopted.map((entry) => {
      const tr = el('tr');
      tr.append(el('td', String(entry.at_s), 'num'),
                el('td', EVIDENCE_NAMES[entry.kind] || entry.kind),
                el('td', evidenceDetail(entry), 'wrap'));
      return tr;
    }) : [emptyRow(3, 'No reading has been adopted yet.')]));
  }

  function renderCounts(frame) {
    const counts = countsOf(frame);
    by('meters').replaceChildren(...METERS.map(([key, label, hint]) => {
      const metric = el('div', null, 'metric ' + (key === 'in_scope' ? 'cool'
        : key === 'out_of_scope' || key === 'midnights_refused' ? 'hot' : ''));
      metric.append(el('small', label), el('strong', String(counts[key])), el('span', hint));
      return metric;
    }));
    by('count-rows').replaceChildren(...COUNTERS.map((key) => {
      const tr = el('tr');
      tr.append(el('td', COUNTER_NAMES[key] || key), el('td', String(counts[key]), 'num'));
      return tr;
    }));
  }

  function render(frame) {
    const section = sectionOf(frame.index);
    by('counter').textContent = 'Fact ' + frame.index + ' of ' + frames.length;
    by('arrival').textContent = 'T+' + frame.at_s + 'S · '
      + (section ? section.title.toUpperCase() : 'SUPPLIED FACT');
    by('status').textContent = statuses[frame.status] ? statuses[frame.status][0]
      : String(frame.status);
    by('event-title').textContent = title(frame.outcome);
    by('event-note').textContent = note(frame.outcome);
    by('event-code').textContent = frame.outcome + ' · ' + frame.name + ' · '
      + Object.keys(frame.facts).map((key) => key + '='
        + (frame.facts[key] === null ? 'none' : String(frame.facts[key]))).join(' ');
    renderClock(frame);
    renderAccount(frame);
    renderFact(frame);
    renderInventory(frame);
    renderDetail(frame);
    renderBlocking(frame);
    renderRefusals(frame);
    renderEvidence(frame);
    renderCounts(frame);
    by('previous').disabled = frame.index <= 1;
    by('next').disabled = frame.index >= frames.length;
    stepButtons.forEach((button) => {
      const on = Number(button.dataset.index) === frame.index;
      if (on) button.setAttribute('aria-current', 'step');
      else button.removeAttribute('aria-current');
    });
    caseButtons.forEach((button) => {
      const on = !!section && Number(button.dataset.first) === section.first;
      button.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    const active = stepButtons[frame.index - 1];
    if (active && active.scrollIntoView) active.scrollIntoView({ block: 'nearest' });
  }

  // --- navigation ---------------------------------------------------------------------------------
  let current = 1;
  function show(next, focus) {
    if (next < 1 || next > frames.length) return;
    current = next;
    render(frames[current - 1]);
    by('jump').value = String(current);
    if (focus !== false) by('event-title').focus();
  }
  by('previous').addEventListener('click', () => show(current - 1));
  by('next').addEventListener('click', () => show(current + 1));
  by('jump').addEventListener('change', (event) => show(Number(event.target.value)));
  by('see-limits').addEventListener('click', () => {
    const refused = frames.findIndex((frame) => !GOOD.has(frame.outcome));
    show(refused < 0 ? 1 : refused + 1);
  });
  document.addEventListener('keydown', (event) => {
    if (event.target && ['SELECT', 'INPUT', 'TEXTAREA'].indexOf(event.target.tagName) >= 0) return;
    if (event.key === 'ArrowRight') { event.preventDefault(); show(current + 1); }
    if (event.key === 'ArrowLeft') { event.preventDefault(); show(current - 1); }
  });
  show(1, false);
})();
