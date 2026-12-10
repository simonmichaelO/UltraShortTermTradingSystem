"""Prove the D-043 floating-target suite actually fails when a rule of the slice is weakened.

Each mutation below breaks exactly one guarantee: a control percentage, window or unit that moves,
an instrument that leaves the binding set, a side that stops being a side, a daily target that
stops being an equivalence to the day start, a target or a day start that may be restated, a
stressed-cost ceiling that gains a cent of slack or becomes exclusive at its own edge, a stress
multiplier that stops scaling or leaves its bounds, a blocking reason answered out of its fixed
order, a floating figure that stops flipping its sign for a sell, stops being floored to whole
cents, or is rounded instead of refused, a mark window that moves or admits the future, a mark for
an unknown symbol, a close that books the size of a loss, keeps the position, keeps the mark or
pays nothing, a roll that charges no swap, charges twice, does not advance the day, keeps the
latch, re-arms the latch it just cleared, or rolls before a day start, a latch that becomes
exclusive, fires twice, unlatches on a dip or records no evidence, a fault injection that leaves a
derived answer in place, a review that hands out its own ledgers or lists positions in arrival
order, an envelope that need not carry its fact's second, a clock that may run backwards or may
not stand still, a fixture figure that moves off its designed edge, a money rendering that loses
its sign, a summary that renders the note instead of the title, a reader that accepts a boolean or
an extra fact or an event before the week opened or a mark with no observed second, and a journal
that stops checking a digest, a row count, a write time or the review it re-opens.

A mutation only counts as caught when the suite still collects every test (so the failure is an
assertion about behaviour, not an import or syntax accident), exits non-zero, and names the failing
test methods.

Sixteen guards in this slice are deliberately *not* mutated as load bearing, because each was
verified inert by mutation before being excluded. They restate what the reducer already guarantees
during a replay of the pristine fixture, so removing the check changes nothing a test can observe.

  * R1-R14 `anchor`'s per-step cross-checks: a refused reading records nothing, an opened position
    holds exactly the supplied facts, an open pays exactly its supplied cost, an open never adds a
    second position to a symbol, a close books exactly the last floating profit, a close pays
    exactly its supplied cost, a roll advances the day by exactly one, a roll charges exactly the
    supplied swaps, a roll clears the latch it rolls past, a latch needs marked equity at or above
    the target, equity is the day start plus realised profit minus paid costs, marked equity is
    equity plus every open floating figure, the target stays equivalent to the day start, and the
    stress multiplier stays inside its bounds.
  * R15 `proof_rows`' per-row sequence numbers. Both the writer and the reader build their rows
    through the same function, so a missing `seq` agrees with itself.
  * R16 `_open`'s drop of a mark for the symbol it opens. A mark can only exist for a symbol that
    has a position, and a symbol that has a position refuses a second open, so there is never a
    mark for `_open` to drop.

Nothing here connects to a terminal, reads a broker, prices an instrument, converts a currency,
places an order or sends anything: every source file is restored from an in-memory pristine copy
and hash-verified in a `finally` block.

Run:  PYTHONPATH=Backend python3.13 -B -m EA.Tests.OfflineFloatingTarget.mutation_battery
"""

import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SUITE = 'EA/Tests/OfflineFloatingTarget'
HERE = ROOT / SUITE
FLOATING, JOURNAL, CASES = (HERE / n for n in ('floating.py', 'journal.py', 'cases.py'))
FILES = (FLOATING, JOURNAL, CASES)
EXPECTED_TESTS = 83
# Output that means the harness itself broke rather than the suite catching a mutation.
HARNESS_BREAKAGE = ('ModuleNotFoundError', 'SyntaxError', 'IndentationError', 'NO TESTS RAN')

MUTATIONS = (
    # --- the control facts ------------------------------------------------------------------------
    ('the cost ceiling moves to four percent', FLOATING,
     'COST_PERCENT = 5', 'COST_PERCENT = 4'),
    ('the target equivalence moves to 150 percent', FLOATING,
     'TARGET_PERCENT = 160', 'TARGET_PERCENT = 150'),
    ('the greatest stress multiplier rises', FLOATING,
     'MAX_STRESS = 3', 'MAX_STRESS = 4'),
    ('the mark window widens', FLOATING,
     'MARK_MAX_AGE_S = 3', 'MARK_MAX_AGE_S = 4'),
    ('the lot unit shrinks', FLOATING,
     'LOT_E6 = 1_000_000', 'LOT_E6 = 100_000'),
    ('ether leaves the binding set', FLOATING,
     "SYMBOLS = ('FXGOLD', 'BTCUSD', 'ETHUSD')", "SYMBOLS = ('FXGOLD', 'BTCUSD')"),
    ('selling stops being a side', FLOATING,
     "SIDES = ('buy', 'sell')", "SIDES = ('buy',)"),
    ('the ready status is renamed', FLOATING,
     "STATUS_READY = 'floating_review_ready_no_send_path'",
     "STATUS_READY = 'floating_review_ready'"),
    ('the documented reason order changes', FLOATING,
     "OPEN_REASONS = ('no_day_start', 'no_target', 'target_reached', 'stressed_cost',\n"
     "                'symbol_already_open', 'shape')",
     "OPEN_REASONS = ('no_day_start', 'no_target', 'stressed_cost', 'target_reached',\n"
     "                'symbol_already_open', 'shape')"),

    # --- the daily target is an equivalence -------------------------------------------------------
    ('the target equivalence gains a cent of tolerance', FLOATING,
     'if not whole(d.minor, 1) or d.minor * 100 != self.day_start_minor * TARGET_PERCENT:',
     'if not whole(d.minor, 1) or abs(d.minor * 100\n'
     '                                     - self.day_start_minor * TARGET_PERCENT) > 100:'),
    ('a premature target is named as a mismatch', FLOATING,
     "            return 'target_before_day_start'", "            return 'target_mismatch'"),
    ('a restated target replaces the proved one', FLOATING,
     "        if self.target_minor is not None:\n"
     "            self.counts['targets_repeat'] += 1",
     "        if False:\n"
     "            self.counts['targets_repeat'] += 1"),
    ('a restated day start replaces the proved one', FLOATING,
     "        if self.day_start_minor is not None:\n"
     "            self.counts['day_starts_repeat'] += 1",
     "        if False:\n"
     "            self.counts['day_starts_repeat'] += 1"),
    ('a zero day start is proved', FLOATING,
     "        if not whole(d.minor, 1):\n"
     "            self.counts['day_starts_invalid'] += 1",
     "        if not whole(d.minor, 0):\n"
     "            self.counts['day_starts_invalid'] += 1"),

    # --- the stressed-cost ceiling ----------------------------------------------------------------
    ('the stressed ceiling gains a cent of slack', FLOATING,
     'if judged * 100 > self.marked_equity_minor * COST_PERCENT:',
     'if judged * 100 > self.marked_equity_minor * COST_PERCENT + 100:'),
    ('the stressed ceiling becomes exclusive at its edge', FLOATING,
     'if judged * 100 > self.marked_equity_minor * COST_PERCENT:',
     'if judged * 100 >= self.marked_equity_minor * COST_PERCENT:'),
    ('the stress multiplier stops scaling the cost', FLOATING,
     'return cost_minor * self.stress', 'return cost_minor'),
    ('a stress multiplier of zero is accepted', FLOATING,
     'if not whole(d.multiplier, 1) or d.multiplier > MAX_STRESS:',
     'if not whole(d.multiplier, 0) or d.multiplier > MAX_STRESS:'),
    ('a multiplier above the greatest is accepted', FLOATING,
     'if not whole(d.multiplier, 1) or d.multiplier > MAX_STRESS:',
     'if not whole(d.multiplier, 1) or d.multiplier > MAX_STRESS + 1:'),
    ('the blocking reasons are answered in reverse', FLOATING,
     '        return reasons', '        return reasons[::-1]'),
    ('the last reason is answered instead of the first', FLOATING,
     "first = reasons[0]['code']", "first = reasons[-1]['code']"),
    ('the latch stops blocking an entry', FLOATING,
     '        if self.latched_day == self.day:\n'
     "            reasons.append(dict(code='target_reached'",
     '        if False:\n'
     "            reasons.append(dict(code='target_reached'"),
    ('the shape check stops reading the swap', FLOATING,
     'and whole(d.cost_minor, 0) and whole(d.swap_minor, 0))',
     'and whole(d.cost_minor, 0))'),
    ('the shape check stops reading the volume', FLOATING,
     'and whole(d.volume_e6, 1) and whole(d.entry_minor, 0)',
     'and whole(d.volume_e6, -999) and whole(d.entry_minor, 0)'),
    ('a placed entry is counted as refused by the latch', FLOATING,
     "        self.counts['opens_placed'] += 1", "        self.counts['opens_target'] += 1"),
    ('an open does not pay its cost', FLOATING,
     "        self.costs_paid += d.cost_minor\n        self.counts['opens_placed'] += 1",
     "        self.counts['opens_placed'] += 1"),

    # --- marks and the floating figure ------------------------------------------------------------
    ('a sell stops flipping the sign of the floating figure', FLOATING,
     "        if position['side'] == 'sell':\n            delta = -delta\n"
     "        return delta * position['volume_e6'] // LOT_E6",
     "        return delta * position['volume_e6'] // LOT_E6"),
    ('a sell stops flipping the sign when a mark arrives', FLOATING,
     "        if position['side'] == 'sell':\n            delta = -delta\n"
     "        if (delta * position['volume_e6']) % LOT_E6:",
     "        if (delta * position['volume_e6']) % LOT_E6:"),
    ('the floating figure is divided rather than floored', FLOATING,
     "return delta * position['volume_e6'] // LOT_E6",
     "return delta * position['volume_e6'] / LOT_E6"),
    ('a fractional floating figure is rounded instead of refused', FLOATING,
     "        if (delta * position['volume_e6']) % LOT_E6:", '        if False:'),
    ('the mark window becomes exclusive at three seconds', FLOATING,
     'if gap > MARK_MAX_AGE_S:', 'if gap >= MARK_MAX_AGE_S:'),
    ('a mark one second in the future is fresh', FLOATING,
     'if gap < 0:', 'if gap < -1:'),
    ('a mark for an unknown symbol is refused as unpositioned', FLOATING,
     "if not _named(d.symbol, SYMBOLS) or not whole(d.minor, 0) or not whole(d.observed_s, 0):",
     "if not whole(d.minor, 0) or not whole(d.observed_s, 0):"),
    ('a stale mark is adopted anyway', FLOATING,
     "        if aged == 'stale':\n            self.counts['marks_stale'] += 1",
     "        if False:\n            self.counts['marks_stale'] += 1"),

    # --- closes -----------------------------------------------------------------------------------
    ('a close books the size of a loss', FLOATING,
     'self.realized_minor += floating', 'self.realized_minor += abs(floating)'),
    ('a close leaves the position open', FLOATING,
     '        del self.positions[d.symbol]', '        self.positions[d.symbol] = dict('
     "self.positions[d.symbol])"),
    ('a close keeps the mark', FLOATING,
     "        self.marks.pop(d.symbol, None)\n        self.counts['closes_applied'] += 1",
     "        self.counts['closes_applied'] += 1"),
    ('a negative close cost is accepted', FLOATING,
     "        if not whole(d.cost_minor, 0):\n            self.counts['closes_invalid'] += 1",
     "        if not whole(d.cost_minor, -999):\n            self.counts['closes_invalid'] += 1"),
    ('a close without a position is counted as booked', FLOATING,
     "            self.counts['closes_unpositioned'] += 1",
     "            self.counts['closes_applied'] += 1"),

    # --- rolls and the latch ----------------------------------------------------------------------
    ('a roll charges no swap', FLOATING,
     "charged += self.positions[symbol]['swap_minor']", 'charged += 0'),
    ('a roll charges every swap twice', FLOATING,
     'self.swaps_paid += charged', 'self.swaps_paid += charged * 2'),
    ('a roll does not advance the day', FLOATING,
     '        self.day += 1', '        self.day += 0'),
    ('a roll keeps the latch it rolls past', FLOATING,
     '        self.latched_day = None', '        self.latched_day = self.latched_day'),
    ('a roll re-arms the latch it just cleared', FLOATING,
     "        self._record(d.at_s, 'roll', dict(day=self.day, swaps=charged))",
     "        self._record(d.at_s, 'roll', dict(day=self.day, swaps=charged))\n"
     '        self._latch(d.at_s)'),
    ('a roll before the day start rolls anyway', FLOATING,
     "        if self.day_start_minor is None:\n            self.counts['rolls_premature'] += 1",
     "        if False:\n            self.counts['rolls_premature'] += 1"),
    ('the latch becomes exclusive at the target', FLOATING,
     'if marked is not None and marked >= self.target_minor:',
     'if marked is not None and marked > self.target_minor:'),
    ('a latched day latches again', FLOATING,
     'if self.latched_day == self.day or self.target_minor is None:',
     'if self.target_minor is None:'),
    ('a dip below the target unlatches the day', FLOATING,
     '        if self.latched_day == self.day or self.target_minor is None:\n'
     '            return\n'
     '        marked = self.marked_equity_minor\n'
     '        if marked is not None and marked >= self.target_minor:',
     '        if self.target_minor is None:\n'
     '            return\n'
     '        marked = self.marked_equity_minor\n'
     '        if marked is not None and marked < self.target_minor:\n'
     '            self.latched_day = None\n'
     '            return\n'
     '        if self.latched_day == self.day:\n'
     '            return\n'
     '        if marked is not None and marked >= self.target_minor:'),
    ('the latch records no evidence', FLOATING,
     "            self.counts['target_latches'] += 1\n"
     "            self._record(at_s, 'target_latch', dict(day=self.day, marked=marked,\n"
     '                                                    target=self.target_minor))',
     "            self.counts['target_latches'] += 1"),

    # --- observation, review and the vocabularies ---------------------------------------------------
    ('a fault injection leaves the equity in place', FLOATING,
     'equity_minor=None if fault else self.equity_minor,', 'equity_minor=self.equity_minor,'),
    ('a fault injection leaves the latch in place', FLOATING,
     'latched=False if fault else self.latched_day == self.day,',
     'latched=self.latched_day == self.day,'),
    ('a fault injection leaves the floating figures in place', FLOATING,
     "floating_minor=None if fault else self.floating_minor(symbol)))",
     "floating_minor=self.floating_minor(symbol)))"),
    ('the review hands out its own ledgers', FLOATING,
     'evidence=list(self.evidence), refusals=list(self.refusals),',
     'evidence=self.evidence, refusals=self.refusals,'),
    ('the review lists positions in arrival order', FLOATING,
     '        for symbol in SYMBOLS:', '        for symbol in self.positions:'),
    ('an envelope need not carry its fact second', FLOATING,
     '            if event.at_s != at_s:', '            if False:'),
    ('an unrecognised fact advances the clock', FLOATING,
     "        if type(data) not in handlers:\n"
     "            raise InvalidCheckpoint('Not a floating-target observation.')\n"
     '        handler = handlers[type(data)]\n'
     '        self.now_s = at_s',
     '        self.now_s = at_s\n'
     "        if type(data) not in handlers:\n"
     "            raise InvalidCheckpoint('Not a floating-target observation.')\n"
     '        handler = handlers[type(data)]'),
    ('the clock may run backwards', FLOATING,
     '        if at_s < self.now_s:', '        if at_s < 0:'),
    ('the clock may not stand still', FLOATING,
     '        if at_s < self.now_s:', '        if at_s <= self.now_s:'),
    ('a refusal outcome is reclassified as silent', FLOATING,
     "    'open_invalid', 'mark_without_position', 'mark_float_not_whole', 'close_without_position',\n"
     "    'roll_before_day_start',\n))",
     "    'mark_without_position', 'mark_float_not_whole', 'close_without_position',\n"
     "    'roll_before_day_start',\n))"),
    ('a silent outcome is reclassified as a refusal', FLOATING,
     "SILENT_OUTCOMES = frozenset((\n    'day_start_invalid', 'stress_invalid', 'mark_invalid',",
     "SILENT_OUTCOMES = frozenset((\n    'day_start_invalid', 'stress_invalid',"),
    ('the wording of a refusal is changed', FLOATING,
     "    'target_mismatch': (\n        'The supplied target is not equivalent',",
     "    'target_mismatch': (\n        'The supplied target disagrees',"),
    ('the wording of a blocking reason is changed', FLOATING,
     "    'stressed_cost': ('The stressed cost breaches the ceiling',",
     "    'stressed_cost': ('The stressed cost is too high',"),

    # --- the fixture week -------------------------------------------------------------------------
    ('the fixture target is no longer equivalent', CASES,
     'TARGET_MINOR = 16_000', 'TARGET_MINOR = 15_900'),
    ('the fixture opening balance moves by a cent', CASES,
     'DAY_START_MINOR = 10_000', 'DAY_START_MINOR = 10_001'),
    ('the one-cent-below-the-target mark lands on it', CASES,
     "w.observe('mark', Mark(at, at, 'BTCUSD', 297_111)); at += 1",
     "w.observe('mark', Mark(at, at, 'BTCUSD', 297_112)); at += 1"),
    ('the exact-target mark lands one cent short', CASES,
     "w.observe('mark', Mark(at, at, 'ETHUSD', 400_100)); at += 1",
     "w.observe('mark', Mark(at, at, 'ETHUSD', 400_099)); at += 1"),
    ('the refused cost edge moves by a cent', CASES,
     "w.observe('open', Open(at, 'BTCUSD', 'sell', LOT_E6, 300_000, 761, 40)); at += 1",
     "w.observe('open', Open(at, 'BTCUSD', 'sell', LOT_E6, 300_000, 762, 40)); at += 1"),
    ('the accepted cost edge moves by a cent', CASES,
     "w.observe('open', Open(at, 'BTCUSD', 'sell', LOT_E6, 300_000, 760, 40)); at += 1",
     "w.observe('open', Open(at, 'BTCUSD', 'sell', LOT_E6, 300_000, 759, 40)); at += 1"),
    ('the first stressed refusal becomes an acceptance', CASES,
     "w.observe('open', Open(at, 'BTCUSD', 'sell', LOT_E6, 300_000, 246, 40)); at += 1",
     "w.observe('open', Open(at, 'BTCUSD', 'sell', LOT_E6, 300_000, 244, 40)); at += 1"),
    ('a stale mark is supplied fresh', CASES,
     "w.observe('mark', Mark(at, at - MARK_MAX_AGE_S - 1, 'FXGOLD', 205_000)); at += 1",
     "w.observe('mark', Mark(at, at - MARK_MAX_AGE_S, 'FXGOLD', 205_000)); at += 1"),
    ('a future mark is supplied inside the window', CASES,
     "w.observe('mark', Mark(at, at + 1, 'FXGOLD', 205_000)); at += 1",
     "w.observe('mark', Mark(at, at, 'FXGOLD', 205_000)); at += 1"),
    ('the second day roll charges no swap because nothing is open', CASES,
     "w.observe('open', Open(at, 'BTCUSD', 'sell', LOT_E6, 300_000, 760, 40)); at += 1\n"
     "    w.observe('mark', Mark(at, at, 'FXGOLD', 201_000)); at += 1",
     "w.observe('open', Open(at, 'BTCUSD', 'sell', LOT_E6, 300_000, 760, 40)); at += 1\n"
     "    w.observe('mark', Mark(at, at, 'FXGOLD', 201_000)); at += 1\n"
     "    w.observe('close', Close(at, 'BTCUSD', 0)); at += 1"),
    ('the money rendering loses its minus sign', CASES,
     "sign = '\\u2212' if cents < 0 else ''", "sign = ''"),
    ('the money rendering drops the cents', CASES,
     "return f'{sign}${absolute // 100}.{absolute % 100:02d}'",
     "return f'{sign}${absolute // 100}'"),
    ('the summary renders the note instead of the title', CASES,
     "return head + ' · ' + OUTCOMES[outcome][0].lower()",
     "return head + ' · ' + OUTCOMES[outcome][1].lower()"),
    ('a position column is dropped', CASES,
     "POSITION_COLUMNS = ('symbol', 'side', 'volume_e6', 'entry_minor', 'swap_minor', 'mark_minor',\n"
     "                    'floating_minor')",
     "POSITION_COLUMNS = ('symbol', 'side', 'volume_e6', 'entry_minor', 'mark_minor',\n"
     "                    'floating_minor')"),
    ('the frame view never reports a latch', CASES,
     "latched=1 if view['latched'] else 0", 'latched=0'),
    ('a section title is emptied', CASES,
     "w.section('A day roll charges the supplied swap per open position and clears the latch',",
     "w.section('',"),

    # --- the journal reader and its digests ---------------------------------------------------------
    ('the reader accepts a boolean as a whole number', JOURNAL,
     'return type(value) is int and not isinstance(value, bool)',
     'return isinstance(value, int)'),
    ('the reader accepts extra supplied facts', JOURNAL,
     "if not isinstance(d, dict) or set(d) != set(FIELDS[name]):",
     "if not isinstance(d, dict) or not set(FIELDS[name]) <= set(d):"),
    ('the reader accepts an event before the week opened', JOURNAL,
     "if d['at_s'] < opened_s:", "if d['at_s'] < 0:"),
    ('the reader drops a mark observed second', JOURNAL,
     "return F.Event(d['at_s'], F.Mark(d['at_s'], d['observed_s'], d['symbol'], d['minor']))",
     "return F.Event(d['at_s'], F.Mark(d['at_s'], d['at_s'], d['symbol'], d['minor']))"),
    ('the reader stops typing a close', JOURNAL,
     "return F.Event(d['at_s'], F.Close(d['at_s'], d['symbol'], d['cost_minor']))",
     "return F.Event(d['at_s'], F.Close(d['at_s'], d['symbol'], 0))"),
    ('the journal never goes stale', JOURNAL,
     "if datetime.now(timezone.utc).timestamp() - meta['written_s'] > MAX_AGE_S:",
     "if datetime.now(timezone.utc).timestamp() - meta['written_s'] > MAX_AGE_S * 100_000:"),
    ('the journal accepts a future write time', JOURNAL,
     "if meta['written_s'] > datetime.now(timezone.utc).timestamp() + 1:", 'if False:'),
    ('the event digest is not checked', JOURNAL,
     "if _digest(canonical_json(events)) != meta['head']:", 'if False:'),
    ('the review digest is not checked', JOURNAL,
     "if not review or _digest(canonical_json(review)) != meta['tail']:", 'if not review:'),
    ('the parent digest is not checked', JOURNAL,
     "if _digest(canonical_json(dict(head=meta['head'], tail=meta['tail'], events=meta['events'],\n"
     "                                   rows=meta['rows']))) != meta['parent']:",
     'if False:'),
    ('the re-opened review is not compared', JOURNAL,
     'if proof_rows(book) != review:', 'if False:'),
    ('the journal row count is not checked', JOURNAL,
     "if not isinstance(rows, list) or len(rows) != meta['rows'] + meta['events']:",
     'if not isinstance(rows, list):'),
    ('the journal kind is not checked', JOURNAL,
     "if meta['kind'] != KIND:", 'if False:'),
    ('the anchor stops restating the instruments', JOURNAL,
     "if tuple(head['symbols']) != F.SYMBOLS:", 'if False:'),
    ('the anchor stops restating the ceiling', JOURNAL,
     "if (head['cost_percent'], head['target_percent'], head['max_stress']) != \\\n"
     '            (F.COST_PERCENT, F.TARGET_PERCENT, F.MAX_STRESS):',
     'if False:'),
    ('the anchor stops restating the mark window', JOURNAL,
     "if (head['mark_max_age_s'], head['lot_e6'], head['day_s']) != \\\n"
     '            (F.MARK_MAX_AGE_S, F.LOT_E6, F.DAY_S):',
     'if False:'),
    ('the anchor accepts a fractional opening second', JOURNAL,
     "if not whole(head['opened_at_s'], 1) or not whole(head['day_zero_s'], 0):", 'if False:'),
    ('the anchor accepts a week of one row', JOURNAL,
     'if len(rows) < 2:', 'if len(rows) < 1:'),
    ('the consolidated facts drop the ceiling', JOURNAL,
     "cost_percent=F.COST_PERCENT, target_percent=F.TARGET_PERCENT,\n"
     '                 max_stress=F.MAX_STRESS,',
     'max_stress=F.MAX_STRESS,'),
)

REDUNDANT = (
    ('R1 a refused reading records nothing', JOURNAL,
     'if outcome in UNCHANGED:', 'if False:'),
    ('R2 an opened position holds the supplied facts', JOURNAL,
     'if position is None or position[\'entry_minor\'] != d[\'entry_minor\'] \\\n'
     '                    or position[\'side\'] != d[\'side\'] or position[\'volume_e6\'] != '
     'd[\'volume_e6\']:',
     'if position is None:'),
    ('R3 an open pays exactly its supplied cost', JOURNAL,
     "if book.costs_paid != before[6] + d['cost_minor']:\n"
     "                raise InvalidCheckpoint('An open pays exactly its supplied cost.')",
     'if False:\n'
     "                raise InvalidCheckpoint('An open pays exactly its supplied cost.')"),
    ('R4 an open never adds a second position', JOURNAL,
     'if d[\'symbol\'] in positions_before:\n'
     "                raise InvalidCheckpoint('An open never adds a second position to a symbol.')",
     'if False:\n'
     "                raise InvalidCheckpoint('An open never adds a second position to a symbol.')"),
    ('R5 a close books the last floating profit', JOURNAL,
     "if book.realized_minor != before[5] + (floating_before or 0):", 'if False:'),
    ('R6 a close pays exactly its supplied cost', JOURNAL,
     "if book.costs_paid != before[6] + d['cost_minor']:\n"
     "                raise InvalidCheckpoint('A close pays exactly its supplied cost.')",
     'if False:\n'
     "                raise InvalidCheckpoint('A close pays exactly its supplied cost.')"),
    ('R7 a roll advances the day by exactly one', JOURNAL,
     'if book.day != before[0] + 1:', 'if False:'),
    ('R8 a roll charges exactly the supplied swaps', JOURNAL,
     'if book.swaps_paid != before[7] + owed:', 'if False:'),
    ('R9 a roll clears the latch it rolls past', JOURNAL,
     'if book.latched_day == book.day:', 'if False:'),
    ('R10 a latch needs marked equity at the target', JOURNAL,
     "if book.latched_day != book.day or marked is None or book.target_minor is None \\\n"
     "                    or marked < book.target_minor:",
     'if False:'),
    ('R11 equity is the day start plus realised minus paid', JOURNAL,
     'if book.equity_minor is not None and book.equity_minor != \\\n'
     '                book.day_start_minor + book.realized_minor - book.costs_paid - '
     'book.swaps_paid:',
     'if False:'),
    ('R12 marked equity is equity plus every floating figure', JOURNAL,
     'if book.marked_equity_minor is not None and book.marked_equity_minor != \\\n'
     "                book.equity_minor + sum(book.floating_minor(s) or 0 for s in book.positions):",
     'if False:'),
    ('R13 the target stays equivalent to the day start', JOURNAL,
     'if book.target_minor is not None and \\\n'
     '                book.target_minor * 100 != book.day_start_minor * F.TARGET_PERCENT:',
     'if False:'),
    ('R14 the stress multiplier stays inside its bounds', JOURNAL,
     'if not 1 <= book.stress <= F.MAX_STRESS:', 'if False:'),
    ('R16 an open drops a mark it can never hold', FLOATING,
     "        self.marks.pop(d.symbol, None)\n        self.costs_paid += d.cost_minor",
     "        self.costs_paid += d.cost_minor"),
    ('R15 the proof rows number themselves', JOURNAL,
     "rows.append(dict(row='evidence', seq=index, **entry))",
     "rows.append(dict(row='evidence', **entry))"),
)


def run_suite():
    """Return (rc, tests_run, failing_test_names, raw_output) for one suite run."""
    proc = subprocess.run(
        [sys.executable, '-B', '-m', 'unittest', 'discover', '-s', SUITE, '-q'],
        cwd=ROOT, capture_output=True, text=True, timeout=900,
        env={**os.environ, 'PYTHONPATH': 'Backend'},
    )
    out = proc.stdout + proc.stderr
    ran = re.search(r'Ran (\d+) tests?', out)
    names = sorted(set(re.findall(r'^(?:FAIL|ERROR): (\w+)', out, re.M)))
    return proc.returncode, int(ran.group(1)) if ran else 0, names, out


def main():
    pristine = {p: p.read_bytes() for p in FILES}
    digests = {p: hashlib.sha256(b).hexdigest() for p, b in pristine.items()}

    def restore_all():
        for p, b in pristine.items():
            p.write_bytes(b)

    def inject(path, old, new, label):
        text = path.read_text()
        assert text.count(old) == 1, \
            f'{label}: anchor matched {text.count(old)} times in {path.name}'
        path.write_text(text.replace(old, new))

    caught, missed, inert = [], [], []
    try:
        rc, ran, names, _ = run_suite()
        assert rc == 0 and ran == EXPECTED_TESTS and not names, \
            f'Baseline is not green: rc={rc} ran={ran}'
        print(f'Baseline: rc=0, {ran} tests, 0 failures')

        for label, path, old, new in MUTATIONS:
            restore_all()
            inject(path, old, new, label)
            rc, ran, names, out = run_suite()
            broken = next((k for k in HARNESS_BREAKAGE if k in out), None)
            if rc != 0 and ran == EXPECTED_TESTS and names and not broken:
                caught.append(label)
                print(f'CAUGHT  {label} -> {len(names)} test(s): {", ".join(names[:3])}')
            else:
                missed.append(label)
                print(f'MISSED  {label} -> rc={rc} ran={ran} names={len(names)} breakage={broken}')

        # Re-confirm the excluded guards are still inert, so the docstring stays true.
        for label, path, old, new in REDUNDANT:
            restore_all()
            inject(path, old, new, label)
            rc, ran, names, out = run_suite()
            if rc == 0 and ran == EXPECTED_TESTS and not names:
                inert.append(label)
                print(f'INERT   {label}')
            else:
                print(f'LIVE    {label} -> rc={rc} ran={ran} names={len(names)}  (now load bearing!)')
    finally:
        restore_all()
        restored = all(hashlib.sha256(p.read_bytes()).hexdigest() == d for p, d in digests.items())

    rc, ran, names, _ = run_suite()
    print(f'Restored: {restored}; baseline re-run rc={rc} ran={ran} failures={len(names)}')
    print(f'Mutations caught: {len(caught)}/{len(MUTATIONS)}; redundant guards still inert: '
          f'{len(inert)}/{len(REDUNDANT)}')
    ok = restored and not missed and rc == 0 and ran == EXPECTED_TESTS and len(inert) == len(REDUNDANT)
    if missed:
        print('Not caught: ' + '; '.join(missed))
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
