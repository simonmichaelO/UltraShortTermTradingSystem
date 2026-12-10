"""Prove the D-044 residual-scope suite actually fails when a rule of the slice is weakened.

Each mutation below breaks exactly one guarantee of the twelve degraded conditions the slice
models: a skew tolerance that becomes exclusive at its own edge or widens, a measured skew that
stops disarming the week, a master switch that lets a later paper reading lift an off, a mode name
that leaves the vocabulary, an authorisation that may be withdrawn and still spent, a restart
reason outside the pinned vocabulary that is accepted, an authorised restart that fails to create a
new arming context or that keeps a proof it must spend, a reconciliation that overwrites the book
instead of agreeing with it or that re-arms while a gate is down, an outstanding pending that stops
blocking a second intent, a lost pending outcome that settles instead of staying outstanding, a
duplicate acknowledgement that overwrites the first, a lost acknowledgement that resolves its
request, an unreachable broker that turns management off too, a position for an unknown symbol that
is registered, a stop that may widen or that stops being refused on the wrong side of entry, a
residual that is rounded or snapped instead of refused, a minimum that becomes exclusive, a step
that stops being checked, a disputed size grid that replaces the observed one, a trail whose
confirmed high-water regresses, a suggestion above its own high-water, an allowance that stops
freezing the rule or that freezes it a suggestion early, a hedge credit that nets against the
opposite leg, an oversized unwind, an entry answered out of its fixed order or answered with every
reason at once, a review that lists tickets in arrival order or hands out its own ledgers, a fault
injection that leaves a derived answer in place, an envelope that need not carry its fact's second,
a clock that may run backwards, a fixture figure that moves off its designed edge, a journal age
tolerance that widens, a ledger-moving refusal that may move any ledger, and a proof row that stops
numbering itself.

A mutation only counts as caught when the suite still collects every test (so the failure is an
assertion about behaviour, not an import or syntax accident), exits non-zero, and names the failing
test methods.

Fifteen guards in this slice are deliberately *not* mutated as load bearing, because each was
verified inert by mutation before being excluded. They restate what the reducer already guarantees
during a replay of the pristine fixture, or name a ledger a refusal can never touch, so removing or
widening the check changes nothing a test can observe.

  * R1 `anchor`'s refusal cross-check: a refusal or a malformed reading moves only the ledger its
    own name allows. The pristine fixture never moves a ledger outside `LEDGER_INDICES` at all, so
    disabling the comparison agrees with itself.
  * R2-R3 the fill and close cross-checks: a fill becomes an unprotected position and stops being
    outstanding; a partial close books exactly its supplied figure and pays exactly its supplied
    cost. The reducer enforces each of these before `anchor` re-states it, and the tamper-sealed
    digest trips first on any row that would disagree.
  * R4-R5 the restart and unwind cross-checks: an authorised restart advances the arming context by
    exactly one, leaves the master switch unproved and proves nothing; an unwind never leaves a
    non-positive leg and books no credit, because a non-zero credit is refused long before an unwind
    is applied.
  * R6-R8 the trail, reconciliation and size-grid cross-checks: a confirmed high-water never
    regresses, an agreed reconciliation only re-arms while every gate still holds, and an adopted
    size grid is exactly the grid that was read.
  * The two `LEDGER_MOVING_REFUSALS` widenings: allowing `trail_frozen` to also move the request
    ledger names a move the pristine fixture never makes. Narrowing it, by contrast, is load
    bearing and is mutated in `MUTATIONS`.
  * R16 `LEDGER_INDICES`. R1 only ever compares the indices it names, and narrowing the tuple to the
    three ledgers the pristine fixture moves changes nothing.

Nothing here connects to a terminal, reads a broker, prices an instrument, converts a currency,
places an order or sends anything: every source file is restored from an in-memory pristine copy
and hash-verified in a `finally` block.

Run:  PYTHONPATH=Backend python3.13 -B -m EA.Tests.OfflineResidualScope.mutation_battery
"""

import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SUITE = 'EA/Tests/OfflineResidualScope'
HERE = ROOT / SUITE
RESIDUAL, JOURNAL, CASES = (HERE / n for n in ('residual.py', 'journal.py', 'cases.py'))
FILES = (RESIDUAL, JOURNAL, CASES)
EXPECTED_TESTS = 123
# Output that means the harness itself broke rather than the suite catching a mutation.
HARNESS_BREAKAGE = ('ModuleNotFoundError', 'SyntaxError', 'IndentationError', 'NO TESTS RAN')

MUTATIONS = (
    # --- the control facts ------------------------------------------------------------------------
    ('the skew tolerance widens to three seconds', RESIDUAL,
     'SKEW_MAX_S = 2', 'SKEW_MAX_S = 3'),
    ('the trailing allowance rises to three', RESIDUAL,
     'TRAIL_ALLOWANCE = 2', 'TRAIL_ALLOWANCE = 3'),
    ('the lot unit shrinks', RESIDUAL,
     'LOT_E6 = 1_000_000', 'LOT_E6 = 100_000'),
    ('paper leaves the mode vocabulary', RESIDUAL,
     "MODES = ('off', 'paper')", "MODES = ('off',)"),
    ('weekend leaves the restart vocabulary', RESIDUAL,
     "RESTART_REASONS = ('planned', 'crash', 'weekend')",
     "RESTART_REASONS = ('planned', 'crash')"),
    ('a removed restart reason is accepted again', RESIDUAL,
     "RESTART_REASONS = ('planned', 'crash', 'weekend')",
     "RESTART_REASONS = ('planned', 'crash', 'weekend', 'operator')"),
    ('unwind leaves the authorisation vocabulary', RESIDUAL,
     "AUTHORISATION_SCOPES = ('restart', 'entry_test', 'unwind')",
     "AUTHORISATION_SCOPES = ('restart', 'entry_test')"),
    ('ether leaves the binding set', RESIDUAL,
     "SYMBOLS = ('FXGOLD', 'BTCUSD', 'ETHUSD')", "SYMBOLS = ('FXGOLD', 'BTCUSD')"),
    ('selling stops being a side', RESIDUAL,
     "SIDES = ('buy', 'sell')", "SIDES = ('buy',)"),
    ('the ready status is renamed', RESIDUAL,
     "STATUS_READY = 'residual_review_ready_no_send_path'",
     "STATUS_READY = 'residual_review_ready'"),
    ('the documented reason order changes', RESIDUAL,
     "ENTRY_REASONS = ('no_clock', 'clock_unsound', 'mode_off', 'broker_unreachable', 'not_armed',",
     "ENTRY_REASONS = ('no_clock', 'mode_off', 'clock_unsound', 'broker_unreachable', 'not_armed',"),

    # --- 1: the clock ------------------------------------------------------------------------------
    ('the skew tolerance becomes exclusive at its own edge', RESIDUAL,
     'if abs(skew) > SKEW_MAX_S:', 'if abs(skew) >= SKEW_MAX_S:'),
    ('a skewed clock stops disarming the week', RESIDUAL,
     "        if abs(skew) > SKEW_MAX_S:\n            self.clock_sound = False\n"
     "            self.armed = False",
     "        if abs(skew) > SKEW_MAX_S:\n            self.clock_sound = False"),
    ('a skewed clock is still proved sound', RESIDUAL,
     "        if abs(skew) > SKEW_MAX_S:\n            self.clock_sound = False",
     "        if abs(skew) > SKEW_MAX_S:\n            self.clock_sound = True"),
    ('the skew sign is inverted', RESIDUAL,
     'skew = d.server_s - d.local_s', 'skew = d.local_s - d.server_s'),
    ('a malformed clock pair records a skew anyway', RESIDUAL,
     "        if not whole(d.local_s, 0) or not whole(d.server_s, 0):\n"
     "            self.counts['clocks_invalid'] += 1\n            return 'clock_invalid'",
     "        if not whole(d.local_s, 0) or not whole(d.server_s, 0):\n"
     "            self.counts['clocks_invalid'] += 1\n            self.skew_s = 0"),

    # --- 2: the master switch ----------------------------------------------------------------------
    ('a later paper reading lifts an off', RESIDUAL,
     "if self.mode == 'off' and d.mode == 'paper':",
     "if False and d.mode == 'paper':"),
    ('an off stops being applied', RESIDUAL,
     "        self.mode = d.mode\n        if d.mode == 'off':",
     "        if d.mode != 'off':\n            self.mode = d.mode\n        if d.mode == 'off':"),
    ('a live mode is served instead of refused', RESIDUAL,
     "        if d.mode == 'live':\n            self.counts['modes_live_refused'] += 1",
     "        if False:\n            self.counts['modes_live_refused'] += 1"),

    # --- 3: authorisation and restart --------------------------------------------------------------
    ('a withdrawn authorisation is still spent', RESIDUAL,
     "        self.authorised_scopes.discard(d.scope)\n"
     "        self.counts['authorisations_withdrawn'] += 1",
     "        self.counts['authorisations_withdrawn'] += 1"),
    ('an authorisation may name any scope', RESIDUAL,
     "if not _named(d.scope, AUTHORISATION_SCOPES) or type(d.authorised) is not bool:",
     'if type(d.authorised) is not bool:'),
    ('an unauthorised restart creates a context', RESIDUAL,
     "        if not (d.authorised and 'restart' in self.authorised_scopes):\n"
     "            self.counts['restarts_unauthorised'] += 1",
     "        if not (d.authorised and 'restart' in self.authorised_scopes):\n"
     "            self.arming_context += 1\n"
     "            self.counts['restarts_unauthorised'] += 1"),
    ('an authorised restart fails to advance the context', RESIDUAL,
     '        self.arming_context += 1\n        self.mode = \'unproved\'\n'
     "        self.counts['restarts_authorised'] += 1",
     "        self.mode = 'unproved'\n        self.counts['restarts_authorised'] += 1"),
    ('an authorised restart keeps the master switch proved', RESIDUAL,
     "        self.arming_context += 1\n        self.mode = 'unproved'",
     '        self.arming_context += 1'),
    ('an authorised restart keeps the week armed', RESIDUAL,
     "        self.armed = False\n        self.reconciled = None\n        self.reachable = None\n"
     "        if not (d.authorised and 'restart' in self.authorised_scopes):",
     "        self.reconciled = None\n        self.reachable = None\n"
     "        if not (d.authorised and 'restart' in self.authorised_scopes):"),
    ('a restart keeps the reconciliation proof it must spend', RESIDUAL,
     "        self.armed = False\n        self.reconciled = None\n        self.reachable = None",
     '        self.armed = False\n        self.reachable = None'),

    # --- 4: reconciliation -------------------------------------------------------------------------
    ('a disputed reconciliation overwrites the book', RESIDUAL,
     "        if supplied != mine:\n            self.reconciled = False",
     "        if supplied != mine:\n            self.reconciled = True"),
    ('a disputed reconciliation re-arms the week', RESIDUAL,
     "        if supplied != mine:\n            self.reconciled = False\n            self.armed = False",
     '        if supplied != mine:\n            self.reconciled = False'),
    ('an agreed reconciliation re-arms while a gate is down', RESIDUAL,
     "if self.mode != 'paper' or self.clock_sound is not True or self.reachable is not True:",
     'if False:'),
    ('a reconciliation that agrees stops re-arming', RESIDUAL,
     "        self.reconciled = True\n        self.armed = True\n"
     "        self.counts['reconciles_agreed'] += 1",
     "        self.reconciled = True\n        self.armed = False\n"
     "        self.counts['reconciles_agreed'] += 1"),
    ('the ticket sum leaves the reconciliation', RESIDUAL,
     "        mine = (len(self.positions), len(self.pendings),\n"
     '                sum(self.positions) + sum(self.pendings))',
     '        mine = (len(self.positions), len(self.pendings), 0)'),

    # --- 5: outstanding scope ----------------------------------------------------------------------
    ('an outstanding pending stops blocking a second intent', RESIDUAL,
     '        if d.ticket in self.pendings or d.ticket in self.positions:\n'
     "            self.counts['pendings_duplicate'] += 1",
     "        if d.ticket in self.positions:\n"
     "            self.counts['pendings_duplicate'] += 1"),
    ('a lost pending outcome settles as filled', RESIDUAL,
     "        if d.outcome == 'lost':\n            self.counts['pending_outcomes_lost'] += 1",
     "        if False:\n            self.counts['pending_outcomes_lost'] += 1"),
    ('a fill keeps its pending outstanding', RESIDUAL,
     "        del self.pendings[d.ticket]\n        self.counts[f'pending_outcomes_{d.outcome}'] += 1",
     "        self.counts[f'pending_outcomes_{d.outcome}'] += 1"),
    ('a fill becomes a protected position', RESIDUAL,
     "            self.positions[d.ticket] = dict(symbol=pending['symbol'], side=pending['side'],\n"
     "                                            volume_e6=pending['volume_e6'],\n"
     "                                            entry_minor=pending['price_minor'], sl_minor=None)",
     "            self.positions[d.ticket] = dict(symbol=pending['symbol'], side=pending['side'],\n"
     "                                            volume_e6=pending['volume_e6'],\n"
     "                                            entry_minor=pending['price_minor'],\n"
     "                                            sl_minor=pending['price_minor'])"),
    ('a duplicate acknowledgement overwrites the first', RESIDUAL,
     "        if d.state == 'duplicate':\n            self.counts['acks_duplicate'] += 1",
     "        if False:\n            self.counts['acks_duplicate'] += 1"),
    ('a lost acknowledgement resolves its request', RESIDUAL,
     "        self.acks[d.request_id] = d.state\n        if d.state == 'lost':",
     "        if d.state != 'lost':\n            self.acks[d.request_id] = d.state\n"
     "        if d.state == 'lost':"),

    # --- 6: reachability ---------------------------------------------------------------------------
    ('an unreachable broker keeps the week armed', RESIDUAL,
     "        self.armed = False\n        self.counts['reachabilities_down'] += 1",
     "        self.counts['reachabilities_down'] += 1"),
    ('an unreachable broker is proved reachable', RESIDUAL,
     "self.reachable = d.state == 'reachable'", 'self.reachable = True'),
    ('an unknown reachability state is adopted', RESIDUAL,
     "        if not _named(d.state, REACH_STATES):\n"
     "            self.counts['reachabilities_invalid'] += 1",
     "        if not _named(d.state, REACH_STATES):\n"
     "            self.counts['reachabilities_invalid'] += 1\n            self.reachable = True"),

    # --- 7: positions and protection ---------------------------------------------------------------
    ('a position outside the binding set is registered', RESIDUAL,
     "        if not _named(d.symbol, SYMBOLS):\n"
     "            self.counts['positions_unknown_symbol'] += 1",
     "        if False:\n            self.counts['positions_unknown_symbol'] += 1"),
    ('an unprotected position stops being counted', RESIDUAL,
     "        if d.sl_minor is None:\n            self.counts['positions_unprotected'] += 1",
     "        if d.sl_minor is None:\n            self.counts['positions_registered'] += 1"),
    ('a second position on one ticket replaces the first', RESIDUAL,
     '        if d.ticket in self.positions or d.ticket in self.pendings:\n'
     "            self.counts['positions_invalid'] += 1\n            return 'position_invalid'",
     "        if d.ticket in self.pendings:\n"
     "            self.counts['positions_invalid'] += 1\n            return 'position_invalid'"),
    ('a stop may widen', RESIDUAL,
     "        wider = current is not None and (d.sl_minor < current if side == 'buy'\n"
     "                                         else d.sl_minor > current)",
     '        wider = False'),
    ('a stop stops being refused on the wrong side of entry', RESIDUAL,
     "        wrong_side = d.sl_minor >= entry if side == 'buy' else d.sl_minor <= entry",
     '        wrong_side = False'),
    ('an equal stop is refused as a widening', RESIDUAL,
     "        wider = current is not None and (d.sl_minor < current if side == 'buy'",
     "        wider = current is not None and (d.sl_minor <= current if side == 'buy'"),
    ('a stop on an unknown ticket is registered', RESIDUAL,
     "        if position is None:\n            self.counts['stops_unknown_ticket'] += 1",
     "        if position is None:\n            self.counts['stops_unknown_ticket'] += 1\n"
     '            return \'protection_added\''),

    # --- 8: residuals and the size grid ------------------------------------------------------------
    ('a residual below the minimum is snapped up', RESIDUAL,
     "        if grid is None or residual < grid['min_e6']:\n"
     "            self.counts['partials_below_minimum'] += 1",
     "        if grid is None:\n            self.counts['partials_below_minimum'] += 1"),
    ('the residual minimum becomes exclusive', RESIDUAL,
     "        if grid is None or residual < grid['min_e6']:",
     "        if grid is None or residual <= grid['min_e6']:"),
    ('an off-step residual is rounded down', RESIDUAL,
     "        if residual % grid['step_e6']:\n            self.counts['partials_off_step'] += 1",
     "        if False:\n            self.counts['partials_off_step'] += 1"),
    ('a close books nothing', RESIDUAL,
     "        position['volume_e6'] = residual\n        self.realized_minor += d.realized_minor",
     "        position['volume_e6'] = residual"),
    ('a close pays no cost', RESIDUAL,
     "        position['volume_e6'] = residual\n        self.realized_minor += d.realized_minor\n"
     '        self.costs_paid += d.cost_minor',
     "        position['volume_e6'] = residual\n        self.realized_minor += d.realized_minor"),
    ('a close of the whole volume keeps the ticket', RESIDUAL,
     "        residual = position['volume_e6'] - d.volume_e6\n        if residual == 0:\n"
     '            del self.positions[d.ticket]',
     "        residual = position['volume_e6'] - d.volume_e6\n        if residual == 0:\n"
     '            pass'),
    ('an oversized close is applied', RESIDUAL,
     "        if d.volume_e6 > position['volume_e6']:\n"
     "            self.counts['partials_invalid'] += 1\n"
     "            return 'partial_close_invalid'",
     "        if d.volume_e6 > position['volume_e6'] * 2:\n"
     "            self.counts['partials_invalid'] += 1\n"
     "            return 'partial_close_invalid'"),
    ('a disputed size grid replaces the observed one', RESIDUAL,
     '        if d.symbol in self.sizes and self.sizes[d.symbol] != grid:\n'
     "            self.counts['sizes_disputed'] += 1",
     '        if False:\n            self.counts[\'sizes_disputed\'] += 1'),
    ('a minimum that is not a whole number of its own steps is adopted', RESIDUAL,
     "                or not whole(d.max_e6, 1) or d.min_e6 > d.max_e6 or d.min_e6 % d.step_e6):",
     '                or not whole(d.max_e6, 1) or d.min_e6 > d.max_e6):'),

    # --- 9: trailing -------------------------------------------------------------------------------
    ('a confirmed high-water may regress', RESIDUAL,
     "        if d.high_water_minor < state['high_water_minor']:\n"
     "            self.counts['trails_regression'] += 1",
     "        if False:\n            self.counts['trails_regression'] += 1"),
    ('a suggestion above its own high-water is adopted', RESIDUAL,
     "        if d.suggestion_minor > d.high_water_minor:\n"
     "            self.counts['trails_above_high_water'] += 1",
     "        if False:\n            self.counts['trails_above_high_water'] += 1"),
    ('the spent allowance stops freezing the rule', RESIDUAL,
     "        if state['suggestions'] >= TRAIL_ALLOWANCE:\n"
     "            self.counts['trails_frozen'] += 1",
     "        if False:\n            self.counts['trails_frozen'] += 1"),
    ('the rule freezes a suggestion early', RESIDUAL,
     "        if state['suggestions'] >= TRAIL_ALLOWANCE:",
     "        if state['suggestions'] >= TRAIL_ALLOWANCE - 1:"),
    ('the allowance is never spent', RESIDUAL,
     "        state['suggestions'] += 1\n        raised = d.high_water_minor > previous",
     '        raised = d.high_water_minor > previous'),
    ('a raised high-water is reported as a plain suggestion', RESIDUAL,
     '        raised = d.high_water_minor > previous',
     '        raised = d.high_water_minor >= previous'),
    ('a frozen trail keeps raising its high-water', RESIDUAL,
     "        previous = state['high_water_minor']\n"
     "        state['high_water_minor'] = max(previous, d.high_water_minor)",
     "        previous = state['high_water_minor']"),

    # --- 10: hedging -------------------------------------------------------------------------------
    ('a hedge credit nets against the opposite leg', RESIDUAL,
     "        if d.credit_minor != 0:\n            self.counts['hedges_netting_refused'] += 1",
     "        if False:\n            self.counts['hedges_netting_refused'] += 1"),
    ('an oversized unwind is applied', RESIDUAL,
     "        if d.volume_e6 > position['volume_e6']:\n"
     "            self.counts['hedges_oversized'] += 1",
     "        if False:\n            self.counts['hedges_oversized'] += 1"),
    ('a fully unwound leg keeps its trail', RESIDUAL,
     "        if position['volume_e6'] == 0:\n            del self.positions[d.ticket]\n"
     "            self.trails.pop(d.ticket, None)",
     "        if position['volume_e6'] == 0:\n            del self.positions[d.ticket]"),

    # --- 11: the entry question --------------------------------------------------------------------
    ('an entry is answered with every reason at once', RESIDUAL,
     "        first = reasons[0]\n        self.counts['entries_refused'] += 1\n"
     "        self._refuse(d.at_s, 'entry', first['code'], first['subject'])",
     "        first = reasons[0]\n        self.counts['entries_refused'] += 1\n"
     "        for reason in reasons:\n"
     "            self._refuse(d.at_s, 'entry', reason['code'], reason['subject'])"),
    ('an entry is answered with the last reason', RESIDUAL,
     '        first = reasons[0]', '        first = reasons[-1]'),
    ('the clock gate is dropped from the reason order', RESIDUAL,
     '        if self.skew_s is None:', '        if False:'),
    ('an unproved reachability stops blocking an entry', RESIDUAL,
     '        if self.reachable is not True:', '        if self.reachable is False:'),
    ('a disarmed week stops blocking an entry', RESIDUAL,
     '        if not self.armed:', '        if False and not self.armed:'),
    ('an unprotected position stops blocking an entry', RESIDUAL,
     '        if self.unprotected:', '        if False:'),
    ('an unobserved size grid stops blocking an entry', RESIDUAL,
     '        if shaped and grid is None:', '        if False:'),
    ('the entry minimum becomes exclusive', RESIDUAL,
     "            if d.volume_e6 < grid['min_e6']:", "            if d.volume_e6 <= grid['min_e6']:"),
    ('the entry step is never checked', RESIDUAL,
     "            if d.volume_e6 % grid['step_e6']:", '            if False:'),
    ('a malformed entry question is still evaluated', RESIDUAL,
     "        if not shaped:\n            self.counts['entries_invalid'] += 1\n"
     "            return 'entry_invalid'",
     "        if not shaped:\n            self.counts['entries_invalid'] += 1"),

    # --- 12: the review ----------------------------------------------------------------------------
    ('tickets are listed in arrival order', RESIDUAL,
     '        for ticket in sorted(self.positions):', '        for ticket in self.positions:'),
    ('a fault injection leaves the stops in place', RESIDUAL,
     "                                  sl_minor=None if fault else p['sl_minor'],",
     "                                  sl_minor=p['sl_minor'],"),
    ('a fault injection leaves the skew in place', RESIDUAL,
     "                    skew_s=None if fault else self.skew_s,", '                    skew_s=self.skew_s,'),
    ('a fault injection still reports ready', RESIDUAL,
     '                    status=STATUS_BLOCKED if fault else STATUS_READY)',
     '                    status=STATUS_READY)'),
    ('the review hands out its own evidence ledger', RESIDUAL,
     '                    evidence=list(self.evidence), refusals=list(self.refusals),',
     '                    evidence=self.evidence, refusals=self.refusals,'),
    ('the review reports a frozen trail one suggestion early', RESIDUAL,
     "                                  frozen=False if fault else trail is not None\n"
     "                                  and trail['suggestions'] >= TRAIL_ALLOWANCE))",
     "                                  frozen=False if fault else trail is not None\n"
     "                                  and trail['suggestions'] > 0))"),

    # --- observation discipline --------------------------------------------------------------------
    ('an envelope need not carry its fact second', RESIDUAL,
     '            if event.at_s != at_s:', '            if False:'),
    ('the fixture clock may run backwards', RESIDUAL,
     '        if at_s < self.now_s:', '        if at_s < self.now_s - 1:'),
    ('the clock may not stand still', RESIDUAL,
     '        if at_s < self.now_s:', '        if at_s <= self.now_s:'),
    ('an observation of an unknown kind is served', RESIDUAL,
     "        if type(data) not in handlers:\n"
     "            raise InvalidCheckpoint('Not a residual-scope observation.')",
     "        if type(data) not in handlers:\n            return 'entry_evaluated'"),

    # --- the fixture and the journal ---------------------------------------------------------------
    ('the week opens a second later', CASES,
     'OPENED_AT_S = 3_000_100', 'OPENED_AT_S = 3_000_101'),
    ('the day zero moves', CASES,
     'DAY_ZERO_S = 0', 'DAY_ZERO_S = 1'),
    ('the ether step moves off its designed edge', CASES,
     'ETHER = dict(min_e6=10_000, step_e6=5_000, max_e6=100_000_000)',
     'ETHER = dict(min_e6=10_000, step_e6=6_000, max_e6=100_000_000)'),
    ('the gold minimum moves off its designed edge', CASES,
     'GOLD = dict(min_e6=10_000, step_e6=10_000, max_e6=500_000_000)',
     'GOLD = dict(min_e6=20_000, step_e6=10_000, max_e6=500_000_000)'),
    ('the bitcoin maximum moves off its designed edge', CASES,
     'BITCOIN = dict(min_e6=1_000, step_e6=1_000, max_e6=200_000_000)',
     'BITCOIN = dict(min_e6=1_000, step_e6=1_000, max_e6=20_000_000)'),
    ('the disputed gold re-read agrees with the observed grid', CASES,
     "w.observe('size', SymbolSize(at, 'FXGOLD', 20_000, 10_000, 500_000_000)); at += 1",
     "w.observe('size', SymbolSize(at, 'FXGOLD', 10_000, 10_000, 500_000_000)); at += 1"),
    ('the journal age tolerance widens', JOURNAL,
     'MAX_AGE_S = 3', 'MAX_AGE_S = 4'),
    ('a lost acknowledgement may move no ledger at all', JOURNAL,
     "LEDGER_MOVING_REFUSALS = {'ack_lost': (12,), 'trail_frozen': (13,)}",
     "LEDGER_MOVING_REFUSALS = {'trail_frozen': (13,)}"),
    ('the anchor no longer restates the binding set', JOURNAL,
     "    if tuple(head['symbols']) != F.SYMBOLS:", '    if False:'),
    ('the anchor no longer restates the control figures', JOURNAL,
     "            (F.SKEW_MAX_S, F.TRAIL_ALLOWANCE, F.LOT_E6):",
     "            (F.SKEW_MAX_S, F.TRAIL_ALLOWANCE, F.LOT_E6 + 1):"),
    ('the anchor no longer names every control fact exactly once', JOURNAL,
     '    if head is None or set(head) != ANCHOR_KEYS:', '    if head is None:'),
    ('the anchor no longer names this journal kind and version', JOURNAL,
     "    if head['kind'] != KIND or not whole(head['version'], 1):", '    if False:'),
    ('a week that is only an anchor is replayed', JOURNAL,
     '    if len(rows) < 2:', '    if len(rows) < 1:'),
    ('the proof rows stop numbering themselves', JOURNAL,
     "rows.append(dict(row='evidence', seq=index, **entry))",
     "rows.append(dict(row='evidence', **entry))"),
    ('an event before the week opened is replayed', JOURNAL,
     "    if not whole(head['opened_at_s'], 1) or not whole(head['day_zero_s'], 0):",
     '    if False:'),
)

REDUNDANT = (
    ('R1 a refusal moves only its own ledger', JOURNAL,
     "            if moved != tuple(i for i in moved if i in allowed):\n"
     "                raise InvalidCheckpoint('A refusal records nothing.')",
     "            if False:\n                raise InvalidCheckpoint('A refusal records nothing.')"),
    ('R2 a fill becomes an unprotected position', JOURNAL,
     "            if position is None or position['sl_minor'] is not None:\n"
     "                raise InvalidCheckpoint('A fill becomes an unprotected position.')",
     "            if False:\n"
     "                raise InvalidCheckpoint('A fill becomes an unprotected position.')"),
    ('R2 a filled pending stops being outstanding', JOURNAL,
     "            if data['ticket'] in book.pendings:\n"
     "                raise InvalidCheckpoint('A filled pending is no longer outstanding.')",
     "            if False:\n"
     "                raise InvalidCheckpoint('A filled pending is no longer outstanding.')"),
    ('R3 a close books exactly its supplied figure', JOURNAL,
     "            if book.realized_minor != realized_before + data['realized_minor']:",
     '            if False:'),
    ('R3 a close pays exactly its supplied cost', JOURNAL,
     "            if book.costs_paid != costs_before + data['cost_minor']:\n"
     "                raise InvalidCheckpoint('A close pays exactly its supplied cost.')",
     "            if False:\n"
     "                raise InvalidCheckpoint('A close pays exactly its supplied cost.')"),
    ('R4 an authorised restart advances the context by one', JOURNAL,
     'if book.arming_context != context_before + 1 or book.armed or book.reconciled is not None:',
     'if False:'),
    ('R4 an authorised restart leaves the switch unproved', JOURNAL,
     "            if book.mode != 'unproved':\n"
     "                raise InvalidCheckpoint('An authorised restart leaves the master switch "
     "unproved.')",
     "            if False:\n"
     "                raise InvalidCheckpoint('An authorised restart leaves the master switch "
     "unproved.')"),
    ('R5 an unwind never leaves a non-positive leg', JOURNAL,
     "            if position is not None and position['volume_e6'] <= 0:",
     '            if False:'),
    ('R5 an unwind books no credit', JOURNAL,
     '            if book.realized_minor != realized_before:\n'
     "                raise InvalidCheckpoint('An unwind books no credit against the opposite "
     "leg.')",
     "            if False:\n                raise InvalidCheckpoint('An unwind books no credit "
     "against the opposite leg.')"),
    ('R6 a confirmed high-water never regresses', JOURNAL,
     "            if ticket in previous_trails and trail['high_water_minor'] < "
     'previous_trails[ticket]:',
     '            if False:'),
    ('an unwind books no credit because a credit is always refused first', RESIDUAL,
     "        position['volume_e6'] -= d.volume_e6\n        if position['volume_e6'] == 0:",
     "        position['volume_e6'] -= d.volume_e6\n"
     '        self.realized_minor += d.credit_minor\n'
     "        if position['volume_e6'] == 0:"),
    ('a frozen trail may also move the request ledger', JOURNAL,
     "LEDGER_MOVING_REFUSALS = {'ack_lost': (12,), 'trail_frozen': (13,)}",
     "LEDGER_MOVING_REFUSALS = {'ack_lost': (12,), 'trail_frozen': (12, 13)}"),
    ('R7 an agreed reconciliation only re-arms with every gate', JOURNAL,
     "            if book.mode != 'paper' or book.clock_sound is not True or book.reachable is not "
     'True:',
     '            if False:'),
    ('R8 an adopted size grid holds exactly what was read', JOURNAL,
     "        if outcome == 'size_observed':", '        if False:'),
    ('R16 the ledger indices are narrowed', JOURNAL,
     'LEDGER_INDICES = (10, 11, 12, 13, 14)', 'LEDGER_INDICES = (10, 11, 12)'),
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

    # Pre-flight: every anchor must be unique file-wide, or a mutation aborts mid-run.
    for label, path, old, _new in MUTATIONS + REDUNDANT:
        found = pristine[path].decode().count(old)
        if found != 1:
            print(f'BAD ANCTOR  {label}: {found} matches in {path.name}')
            return 2
    print(f'Anchor pre-flight: {len(MUTATIONS) + len(REDUNDANT)} anchors, all unique.')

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
