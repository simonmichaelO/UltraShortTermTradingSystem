(() => {
  'use strict';
  const data = JSON.parse(document.getElementById('sizing-data').textContent);
  const frames = data.frames, sections = data.sections, outcomes = data.outcomes,
        reasons = data.reasons, statuses = data.statuses, grids = data.grids,
        symbols = data.symbols, refusals = data.refusals, ledger = data.ledger;
  const by = (id) => document.getElementById(id);
  const el = (tag, text, className) => {
    const node = document.createElement(tag);
    if (text !== undefined && text !== null) node.textContent = String(text);
    if (className) node.className = className;
    return node;
  };
  const badge = (text, kind) => el('span', text, 'badge ' + (kind || 'ghost'));

  const NAMES = { FXGOLD: 'gold', BTCUSD: 'bitcoin', ETHUSD: 'ether' };
  const GROUPS = { none: 'outside every group', metals: 'metals', crypto: 'crypto' };
  const ROW_NAMES = { mark: 'equity mark', deposit: 'deposit', withdrawal: 'withdrawal',
                      carried: 'carried risk', released: 'released risk', close: 'close',
                      open: 'candidate' };
  const FACT_LABELS = { at_s: 'Second', symbol: 'Symbol', wanted_e6: 'Wanted volume',
                        new_loss_minor: 'Risk supplied', margin_minor: 'Margin supplied',
                        equity_minor: 'Equity', currency: 'Currency', minor: 'Amount',
                        group: 'Bucket', risk_minor: 'Risk' };
  const CARRIED_LABELS = { risk_minor: 'Risk', margin_minor: 'Margin' };
  const MONEY_FACTS = new Set(['new_loss_minor', 'margin_minor', 'equity_minor', 'minor',
                               'risk_minor']);
  const CAP_ROWS = [['per_position_minor', 'Single-entry risk'],
                    ['aggregate_minor', 'Aggregate risk'],
                    ['projected_margin_minor', 'Projected margin'],
                    ['correlated_minor', 'Correlated group']];
  const GOOD = new Set(['candidate_fits', 'position_closed', 'mark_applied', 'deposit_applied',
                        'withdrawal_applied', 'carry_applied', 'carry_released']);
  const SOFT = new Set(['invalid_requested_volume', 'invalid_candidate_costs', 'mark_invalid',
                        'deposit_amount_invalid', 'withdrawal_amount_invalid',
                        'deposit_currency_unknown', 'carry_group_unknown', 'carry_amount_invalid',
                        'symbol_unknown', 'close_without_position', 'release_without_carry']);
  const METERS = [['candidates', 'Judged candidates', 'A shape problem is never counted here'],
                  ['fits', 'Accepted', 'Cleared every cap and grid rule'],
                  ['refused', 'Refused', 'A named cap or grid rule was breached'],
                  ['floored', 'Volumes floored', 'Rounded down to the step, never up']];
  const LEDGER_NAMES = { deposit: 'Deposit applied', withdrawal: 'Withdrawal applied',
                         close: 'Position closed', carried: 'Carried risk added',
                         released: 'Carried risk released' };
  const COUNTER_NAMES = {
    marks: 'Equity marks applied', deposits_applied: 'Deposits applied',
    deposits_refused: 'Deposits refused', currency_refused: 'Deposits in another currency',
    withdrawals_applied: 'Withdrawals applied', withdrawals_refused: 'Withdrawals refused',
    candidates: 'Candidates judged', fits: 'Candidates accepted', refused: 'Candidates refused',
    per_position_refusals: 'Single-entry cap breaches',
    aggregate_refusals: 'Aggregate cap breaches', margin_refusals: 'Projected margin breaches',
    correlated_refusals: 'Correlated group breaches', floored: 'Volumes rounded down',
    closed: 'Positions closed', newly_over_cap: 'Positions newly over cap',
    unknown_symbols: 'Symbols outside scope', carried: 'Carried risk added',
    released: 'Carried risk released', carry_refused: 'Carries refused',
  };
  const CAPITAL_REASONS = { deposit_currency_not_converted: 'Another currency, never converted',
                            withdrawal_would_empty_the_account: 'Would empty the account' };

  const sym = (code) => (NAMES[code] ? NAMES[code] + ' (' + code + ')' : String(code));
  const group = (code) => GROUPS[code] || String(code);
  const money = (minor) => {
    if (typeof minor !== 'number' || !Number.isInteger(minor)) return String(minor);
    const sign = minor < 0 ? '-' : '';
    const abs = Math.abs(minor);
    return '$' + sign + Math.floor(abs / 100) + '.' + String(abs % 100).padStart(2, '0');
  };
  const lots = (e6) => {
    if (typeof e6 !== 'number' || !Number.isInteger(e6)) return String(e6);
    let text = (e6 / 1000000).toFixed(6);
    text = text.replace(/0+$/, '').replace(/\.$/, '');
    return text + ' lots';
  };
  const tone = (outcome) => (GOOD.has(outcome) ? 'good' : SOFT.has(outcome) ? 'ghost' : 'caution');
  // A refused foreign deposit is never restated in the account currency's symbol: that would look
  // like a conversion this fixture refuses to perform.
  const inCurrency = (minor, currency) => (currency === data.currency ? money(minor)
    : (minor / 100).toFixed(2) + ' ' + currency);
  const title = (outcome) => (outcomes[outcome] ? outcomes[outcome][0] : String(outcome));
  const note = (outcome) => (outcomes[outcome] ? outcomes[outcome][1] : '');
  const reasonTitle = (code) => (reasons[code] ? reasons[code][0] : String(code));
  const reasonNote = (code) => (reasons[code] ? reasons[code][1] : '');
  const sectionOf = (index) => sections.find((s) => index >= s.first && index <= s.last) || null;
  const groupOf = (code) => {
    for (const name of Object.keys(data.groups)) {
      if (data.groups[name].indexOf(code) >= 0) return name;
    }
    return 'none';
  };
  const reasonFreeText = (code) => CAPITAL_REASONS[code] || String(code).replace(/_/g, ' ');

  function ledgerDetail(entry) {
    if (entry.kind === 'deposit') return money(entry.minor);
    if (entry.kind === 'withdrawal') return money(entry.minor);
    if (entry.kind === 'close') return sym(entry.symbol) + ' ' + lots(entry.volume_e6) + ' at '
      + money(entry.risk_minor);
    return group(entry.group) + ' ' + money(entry.risk_minor)
      + (entry.margin_minor ? ' and ' + money(entry.margin_minor) + ' margin' : '');
  }

  // --- static scaffolding -------------------------------------------------------------------------
  const last = frames[frames.length - 1];
  by('hero-fits').textContent = String(last.counts.fits);
  by('hero-refused').textContent = String(last.counts.refused);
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
    const copy = el('span', frame.summary, 'step-copy');
    copy.append(el('small', ROW_NAMES[frame.name] || frame.name));
    button.type = 'button';
    button.dataset.index = String(frame.index);
    button.append(el('span', String(frame.index).padStart(3, '0'), 'step-index'), copy);
    button.addEventListener('click', () => show(frame.index));
    stepButtons.push(button);
    item.append(button);
    return item;
  }));
  by('jump').replaceChildren(...frames.map((frame) => {
    const option = el('option', frame.index + '. t' + frame.at_s + ' · ' + frame.name + ' · '
      + frame.summary);
    option.value = String(frame.index);
    return option;
  }));
  const gridRows = by('grid-rows');
  symbols.forEach((code) => {
    const grid = grids[code];
    const row = el('tr');
    row.appendChild(el('td', sym(code)));
    row.appendChild(el('td', lots(grid.min_e6), 'num'));
    row.appendChild(el('td', lots(grid.step_e6), 'num'));
    row.appendChild(el('td', lots(grid.max_e6), 'num'));
    row.appendChild(el('td', group(groupOf(code))));
    gridRows.appendChild(row);
  });

  // --- per-step derivation ------------------------------------------------------------------------
  function clear(node) { while (node.firstChild) node.removeChild(node.firstChild); }

  const CARRIED = new Set(['carried', 'released']);
  function facts(frame) {
    const carried = CARRIED.has(frame.name);
    return Object.keys(frame.facts).filter((key) => key !== 'at_s').map((key) => {
      const value = frame.facts[key];
      if (key === 'symbol') return [FACT_LABELS.symbol, sym(value)];
      if (key === 'group') return [FACT_LABELS.bucket || FACT_LABELS.group, group(value)];
      if (key === 'wanted_e6') return [FACT_LABELS.wanted_e6, lots(value)];
      if (key === 'minor' && frame.name === 'deposit') {
        return ['Amount', inCurrency(value, frame.facts.currency)];
      }
      if (MONEY_FACTS.has(key)) {
        const label = carried ? CARRIED_LABELS[key] || key : FACT_LABELS[key] || key;
        return [label, money(value)];
      }
      return [FACT_LABELS[key] || key, value];
    });
  }

  function floored(frame) {
    if (frame.name !== 'open') return null;
    if (frame.refusal && frame.refusal.candidate_e6 !== null) return frame.refusal.candidate_e6;
    const booked = frame.positions.find((p) => p.symbol === frame.facts.symbol);
    return booked ? booked.volume_e6 : null;
  }

  function groupRisks(frame) {
    const totals = {};
    Object.keys(frame.carried).forEach((name) => { totals[name] = frame.carried[name].risk_minor; });
    frame.positions.forEach((position) => {
      totals[position.group] = (totals[position.group] || 0) + position.risk_minor;
    });
    return totals;
  }
  function largestGroupName(frame) {
    const totals = groupRisks(frame);
    let best = null;
    Object.keys(totals).sort().forEach((name) => {
      if (name === 'none') return;
      if (best === null || totals[name] > totals[best]) best = name;
    });
    return best === null ? 'metals' : best;
  }

  function caps(frame) {
    const name = largestGroupName(frame);
    const amounts = [null, frame.existing_risk_minor, frame.used_margin_minor,
                     groupRisks(frame)[name] || 0];
    return CAP_ROWS.map(([key, label], index) => ({
      key, label, limit: frame.caps[key], amount: amounts[index],
      over: amounts[index] !== null && amounts[index] > frame.caps[key],
      group: index === 3 ? name : null,
    }));
  }

  function candidateNote(frame) {
    const base = 'After this step the book holds ' + money(frame.existing_risk_minor) + ' of '
      + money(frame.caps.aggregate_minor) + ' aggregate risk, ' + money(frame.used_margin_minor)
      + ' of ' + money(frame.caps.projected_margin_minor) + ' projected margin and '
      + money(frame.free_risk_minor) + ' of free single-entry risk.';
    if (frame.refusal) {
      return frame.refusal.reasons
        .map((code) => reasonTitle(code) + ': ' + reasonNote(code)).join(' ') + ' ' + base;
    }
    return base;
  }

  function emptyRow(columns, text) {
    const row = el('tr');
    const cell = el('td', text);
    cell.colSpan = columns;
    row.appendChild(cell);
    return row;
  }

  // --- per-step rendering -------------------------------------------------------------------------
  function render(index) {
    const frame = frames[index - 1];
    const section = sectionOf(index);

    by('counter').textContent = 'Fact ' + index + ' of ' + frames.length;
    by('arrival').textContent = 't+' + frame.at_s + 's · ' + (section ? section.title : '');
    const status = by('status');
    clear(status);
    status.className = 'badge ' + tone(frame.outcome);
    status.appendChild(el('span', null, 'dot'));
    status.appendChild(document.createTextNode(title(frame.outcome)));
    by('event-title').textContent = title(frame.outcome);
    by('event-note').textContent = note(frame.outcome);
    by('event-code').textContent = frame.outcome + ' · ' + frame.name + ' · '
      + Object.keys(frame.facts).map((key) => key + '=' + frame.facts[key]).join(' ');

    const capList = by('caps-list');
    clear(capList);
    caps(frame).forEach((cap) => {
      const item = el('li');
      const text = cap.label + ' · ' + (cap.amount === null
        ? 'limit ' + money(cap.limit)
        : (cap.group ? group(cap.group) + ' ' : '') + money(cap.amount) + ' of '
          + money(cap.limit));
      item.appendChild(badge(text, cap.over ? 'caution' : 'violet'));
      capList.appendChild(item);
    });
    const noSend = el('li');
    noSend.appendChild(badge('No send path · refusals only', 'ghost'));
    capList.appendChild(noSend);
    by('caps-note').textContent = 'Equity ' + money(frame.equity_minor) + ' · free single-entry '
      + 'risk ' + money(frame.free_risk_minor) + ' · every cap is judged as a cross-product, so a '
      + 'fractional budget is never rounded to a whole cent.';

    const account = by('account-list');
    clear(account);
    [['Account currency', frame.currency], ['Equity', money(frame.equity_minor)],
     ['Risk on open positions', money(frame.position_risk_minor)],
     ['Carried account risk', money(frame.carried_risk_minor)],
     ['Risk already open', money(frame.existing_risk_minor)],
     ['Margin used', money(frame.used_margin_minor)],
     ['Free single-entry risk', money(frame.free_risk_minor)],
     ['Open positions', String(frame.positions.length)],
     ['Review status', statuses[frame.status] ? statuses[frame.status][0] : frame.status]
    ].forEach(([label, value]) => {
      const row = el('div');
      row.appendChild(el('dt', label));
      row.appendChild(el('dd', value));
      account.appendChild(row);
    });
    const overCap = by('over-cap');
    clear(overCap);
    frame.over_cap.forEach((code) => {
      overCap.appendChild(el('span', sym(code) + ' is over its single-entry cap', 'tag bad'));
    });
    by('over-cap-note').textContent = frame.over_cap.length
      ? 'A position over its cap is reported by name and counted. This fixture never closes it, '
        + 're-sizes it or margin-calls it, because it has no send path.'
      : 'No open position is over its single-entry cap at this step.';

    const verdict = by('verdict');
    clear(verdict);
    verdict.className = 'badge ' + tone(frame.outcome);
    verdict.textContent = frame.name !== 'open' ? 'No candidate at this step'
      : GOOD.has(frame.outcome) ? 'Candidate accepted'
        : frame.refusal ? 'Candidate refused' : 'Refused before any cap was read';
    const list = by('candidate-list');
    clear(list);
    const derived = frame.name === 'open'
      ? [['Correlation group', group(groupOf(frame.facts.symbol))],
         ['Floored volume', floored(frame) === null ? 'not judged' : lots(floored(frame))]]
      : frame.name === 'close'
        ? [['Correlation group', group(groupOf(frame.facts.symbol))]]
        : CARRIED.has(frame.name) ? [] : [['Correlation group', 'not applicable']];
    facts(frame).concat(derived).forEach(([label, value]) => {
      const row = el('div');
      row.appendChild(el('dt', label));
      row.appendChild(el('dd', value));
      list.appendChild(row);
    });

    const reasonList = by('reason-list');
    clear(reasonList);
    if (frame.refusal) {
      frame.refusal.reasons.forEach((code) => {
        const item = el('li');
        item.appendChild(badge(reasonTitle(code), 'caution'));
        reasonList.appendChild(item);
      });
    } else {
      const item = el('li');
      const text = frame.name !== 'open' ? 'No candidate at this step'
        : GOOD.has(frame.outcome) ? 'Cleared every cap and grid rule'
          : 'Refused before any cap was read';
      item.appendChild(badge(text, GOOD.has(frame.outcome) ? 'good' : 'ghost'));
      reasonList.appendChild(item);
    }
    by('candidate-note').textContent = candidateNote(frame);

    const positionRows = by('position-rows');
    clear(positionRows);
    if (!frame.positions.length) {
      positionRows.appendChild(emptyRow(5, 'No position is open at this step.'));
    }
    frame.positions.forEach((position) => {
      const row = el('tr');
      row.appendChild(el('td', sym(position.symbol)));
      row.appendChild(el('td', lots(position.volume_e6), 'num'));
      row.appendChild(el('td', money(position.risk_minor), 'num'));
      row.appendChild(el('td', money(position.margin_minor), 'num'));
      row.appendChild(el('td', group(position.group)));
      positionRows.appendChild(row);
    });
    const carriedRows = by('carried-rows');
    clear(carriedRows);
    Object.keys(frame.carried).sort().forEach((name) => {
      const bucket = frame.carried[name];
      const row = el('tr');
      row.appendChild(el('td', group(name)));
      row.appendChild(el('td', money(bucket.risk_minor), 'num'));
      row.appendChild(el('td', money(bucket.margin_minor), 'num'));
      carriedRows.appendChild(row);
    });

    const refusalRows = by('refusal-rows');
    clear(refusalRows);
    const seen = refusals.filter((refusal) => refusal.at_s <= frame.at_s);
    by('refusal-badge').textContent = seen.length + ' of ' + refusals.length + ' refusals';
    if (!seen.length) {
      refusalRows.appendChild(emptyRow(8, 'Nothing has been refused yet.'));
    }
    seen.forEach((refusal) => {
      const row = el('tr');
      row.appendChild(el('td', 't+' + refusal.at_s + 's', 'num'));
      row.appendChild(el('td', refusal.symbol ? sym(refusal.symbol)
        : refusal.currency ? refusal.currency + ' deposit' : 'withdrawal'));
      row.appendChild(el('td', refusal.wanted_e6 === undefined ? '—' : lots(refusal.wanted_e6),
                         'num'));
      row.appendChild(el('td', refusal.candidate_e6 === null || refusal.candidate_e6 === undefined
        ? '—' : lots(refusal.candidate_e6), 'num'));
      row.appendChild(el('td', refusal.new_loss_minor === undefined ? '—'
        : money(refusal.new_loss_minor), 'num'));
      row.appendChild(el('td', refusal.margin_minor === undefined ? '—'
        : money(refusal.margin_minor), 'num'));
      row.appendChild(el('td', refusal.equity_minor === undefined ? '—'
        : money(refusal.equity_minor), 'num'));
      row.appendChild(el('td', refusal.reasons ? refusal.reasons.map(reasonTitle).join(', ')
        : reasonFreeText(refusal.reason)));
      refusalRows.appendChild(row);
    });

    const ledgerRows = by('ledger-rows');
    clear(ledgerRows);
    const booked = ledger.filter((entry) => entry.at_s <= frame.at_s);
    if (!booked.length) {
      ledgerRows.appendChild(emptyRow(4, 'Nothing has changed the account yet.'));
    }
    booked.forEach((entry) => {
      const row = el('tr');
      row.appendChild(el('td', 't+' + entry.at_s + 's', 'num'));
      row.appendChild(el('td', LEDGER_NAMES[entry.kind] || entry.kind));
      row.appendChild(el('td', ledgerDetail(entry), 'num'));
      row.appendChild(el('td', money(entry.equity_minor), 'num'));
      ledgerRows.appendChild(row);
    });

    const meters = by('meters');
    clear(meters);
    METERS.forEach(([key, label, hint]) => {
      const metric = el('div', null, 'metric' + (key === 'fits' && frame.counts.fits ? ' cool'
        : key === 'refused' && frame.counts.refused ? ' hot' : ''));
      metric.appendChild(el('small', label));
      metric.appendChild(el('strong', String(frame.counts[key])));
      metric.appendChild(el('span', hint));
      meters.appendChild(metric);
    });
    const countRows = by('count-rows');
    clear(countRows);
    Object.keys(frame.counts).forEach((key) => {
      const row = el('tr');
      row.appendChild(el('td', COUNTER_NAMES[key] || key.replace(/_/g, ' ')));
      row.appendChild(el('td', String(frame.counts[key]), 'num'));
      countRows.appendChild(row);
    });

    stepButtons.forEach((button, i) => {
      if (frames[i].index === index) button.setAttribute('aria-current', 'step');
      else button.removeAttribute('aria-current');
    });
    caseButtons.forEach((button, i) => {
      button.setAttribute('aria-pressed', sections[i] === section ? 'true' : 'false');
    });
    jump.value = String(index);
    by('previous').disabled = index === 1;
    by('next').disabled = index === frames.length;
  }

  // --- navigation ---------------------------------------------------------------------------------
  let current = 1;
  function show(next, focus = true) {
    current = Math.min(frames.length, Math.max(1, next));
    render(current);
    if (focus) by('event-title').focus();
  }
  by('jump').addEventListener('change', (event) => show(Number(event.target.value)));
  by('previous').addEventListener('click', () => show(current - 1));
  by('next').addEventListener('click', () => show(current + 1));
  by('see-limits').addEventListener('click', () => {
    const found = frames.find((frame) => frame.outcome === 'candidate_refused');
    show(found ? found.index : 1);
  });
  document.addEventListener('keydown', (event) => {
    if (event.target.tagName === 'SELECT' || event.target.tagName === 'INPUT') return;
    if (event.key === 'ArrowRight') show(current + 1);
    if (event.key === 'ArrowLeft') show(current - 1);
  });
  show(1, false);
})();
