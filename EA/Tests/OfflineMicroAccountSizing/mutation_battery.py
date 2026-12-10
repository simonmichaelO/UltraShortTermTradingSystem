"""Prove the D-041 micro-account sizing suite actually fails when a sizing rule is weakened.

Each mutation below breaks exactly one guarantee of the slice: a cap percentage that moves, a cap
compared with division instead of a cross-product, a volume rounded up or clamped instead of being
refused, a floored volume that is not the volume the caps are judged against, a candidate cost that
is re-scaled or invented, a second position added to an open symbol, a deposit in another currency
converted at a guessed rate, a withdrawal that empties the account, carried risk that stops
counting against the aggregate or the margin cap, a correlation group that ignores part of the book,
an open position that is silently closed, re-sized or margin-called when an equity mark puts it over
its cap, a shape problem counted as a judged candidate, a refusal that changes the book anyway, a
review that reports a price, a stop or a leverage, or a journal that can be edited without being
noticed. A mutation only counts as caught when the suite still collects every test (so the failure
is an assertion about behaviour, not an import or syntax accident), exits non-zero, and names the
failing test methods.

Eighteen guards in this slice are deliberately *not* mutated as load bearing, because each was
verified inert by mutation before being excluded. They are consistency checks on the reducer
itself, or a bound the supplied week never reaches, not checks on supplied data: no journal tamper
can reach them, because a tampered fact either fails the row reader, fails a digest, or replays to a
different review first.

  * R1 `anchor`'s check that an accepted candidate booked a volume at or above the grid minimum.
    `floor_volume` can only lower a volume by less than one step, and every grid minimum is an
    exact multiple of its step, so a floored volume below the minimum is unreachable.
  * R2 `anchor`'s check that a booked risk is the supplied risk. The reducer copies the supplied
    amount verbatim and never re-scales it, so no supplied row stream can reach the guard.
  * R3-R9 `anchor`'s per-step cross-checks on the counters: that an accepted candidate was counted
    once, that a refused candidate opened no position and was counted once, that a close removed
    exactly the position it named, that an applied deposit and an applied withdrawal each moved
    equity by exactly their amount, and that a refused fact changed nothing. The reducer already
    guarantees every one of these.
  * R10 `reopen`'s re-comparison of the proof rows. `load` already refused a journal whose replay
    differs from its stored review, so by the time `reopen` looks, the two cannot differ.
  * R11 `review`'s copy of the refusal list. The reducer never mutates a refusal after appending
    it, so returning the list itself rather than a copy changes no answer any test can observe.
  * R12-R17 `anchor`'s remaining per-step cross-checks: that an accepted candidate opened exactly
    one position and booked the floored volume, that a booked volume can be neither rounded up nor
    below the grid minimum, that a judged candidate was counted as either accepted or refused, that
    the fixture account never ends up empty, and that only an open position is ever reported over
    its cap. The reducer guarantees every one of these.
  * R18 `load`'s catch of a reducer crash while re-opening. The row reader types and bounds every
    fact before `anchor` sees it, so the only thing a typed row stream can still raise is an
    `InvalidCheckpoint`, which is re-raised unchanged.

Nothing here connects to a terminal, prices an instrument, converts a currency, sizes a real order
or leaves a file modified: every source file is restored from an in-memory pristine copy and
hash-verified in a `finally` block.

Run:  PYTHONPATH=Backend python3.13 -B -m EA.Tests.OfflineMicroAccountSizing.mutation_battery
"""

import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SUITE = 'EA/Tests/OfflineMicroAccountSizing'
HERE = ROOT / SUITE
SIZING, JOURNAL, CASES = (HERE / n for n in ('sizing.py', 'journal.py', 'cases.py'))
FILES = (SIZING, JOURNAL, CASES)
EXPECTED_TESTS = 95
# Output that means the harness itself broke rather than the suite catching a mutation.
HARNESS_BREAKAGE = ('ModuleNotFoundError', 'SyntaxError', 'IndentationError', 'NO TESTS RAN')

MUTATIONS = (
    # --- the cap percentages and the account they are read against --------------------------------
    ('the single-entry cap moves to 11%', SIZING,
     "NEW_RISK_PERCENT = 10", "NEW_RISK_PERCENT = 11"),
    ('the aggregate cap moves to 41%', SIZING,
     "AGGREGATE_RISK_PERCENT = 40", "AGGREGATE_RISK_PERCENT = 41"),
    ('the projected-margin cap moves to 71%', SIZING,
     "PROJECTED_MARGIN_PERCENT = 70", "PROJECTED_MARGIN_PERCENT = 71"),
    ('the correlated sub-limit moves to 31%', SIZING,
     "CORRELATED_RISK_PERCENT = 30", "CORRELATED_RISK_PERCENT = 31"),
    ('the account currency is no longer USD', SIZING,
     "ACCOUNT_CURRENCY = 'USD'", "ACCOUNT_CURRENCY = 'EUR'"),
    ('the opening equity is not the ten dollars the week is replayed under', SIZING,
     "EQUITY_MINOR = 1000                       # $10.00 in cents",
     "EQUITY_MINOR = 1001                       # $10.00 in cents"),
    ('a supported symbol drops out of scope', SIZING,
     "SYMBOLS = ('FXGOLD', 'BTCUSD', 'ETHUSD')", "SYMBOLS = ('FXGOLD', 'BTCUSD')"),
    ('gold loses its grid minimum', SIZING,
     "    'FXGOLD': dict(min_e6=10_000, max_e6=LOT_E6, step_e6=10_000),",
     "    'FXGOLD': dict(min_e6=1_000, max_e6=LOT_E6, step_e6=10_000),"),
    ('bitcoin gains a finer volume step', SIZING,
     "    'BTCUSD': dict(min_e6=1_000, max_e6=LOT_E6, step_e6=1_000),",
     "    'BTCUSD': dict(min_e6=1_000, max_e6=LOT_E6, step_e6=500),"),
    ('ether loses its volume ceiling', SIZING,
     "    'ETHUSD': dict(min_e6=10_000, max_e6=LOT_E6, step_e6=1_000),",
     "    'ETHUSD': dict(min_e6=10_000, max_e6=2_000_000, step_e6=1_000),"),
    ('ether moves into the metals correlation group', SIZING,
     "CORRELATION_GROUPS = {'metals': ('FXGOLD',), 'crypto': ('BTCUSD', 'ETHUSD')}",
     "CORRELATION_GROUPS = {'metals': ('FXGOLD', 'ETHUSD'), 'crypto': ('BTCUSD',)}"),
    ('the account-level carried bucket disappears', SIZING,
     "GROUPS = ('none', 'metals', 'crypto')", "GROUPS = ('metals', 'crypto')"),
    ('a deposit currency drops out of the known list', SIZING,
     "CURRENCIES = ('USD', 'EUR', 'GBP', 'NGN', 'BTC')",
     "CURRENCIES = ('USD', 'GBP', 'NGN', 'BTC')"),
    ('the lot unit is no longer a millionth', SIZING,
     "LOT_E6 = 1_000_000", "LOT_E6 = 100_000"),

    # --- volumes round down or are refused -------------------------------------------------------
    ('a wanted volume rounds up to the next step', SIZING,
     """    return wanted_e6 - wanted_e6 % grid['step_e6']""",
     """    remainder = wanted_e6 % grid['step_e6']
    return wanted_e6 + (grid['step_e6'] - remainder if remainder else 0)"""),
    ('a volume above the ceiling is clamped down instead of refused', SIZING,
     """        if d.wanted_e6 > grid['max_e6']:
            self._refuse(d, ('above_maximum_volume',), None)
            return 'candidate_refused'""",
     """        if False:
            self._refuse(d, ('above_maximum_volume',), None)
            return 'candidate_refused'"""),
    ('a volume below the minimum is raised to it instead of refused', SIZING,
     """        if d.wanted_e6 < grid['min_e6']:
            self._refuse(d, ('below_minimum_volume',), None)
            return 'candidate_refused'""",
     """        if False:
            self._refuse(d, ('below_minimum_volume',), None)
            return 'candidate_refused'"""),
    ('the wanted volume is booked rather than the floored one', SIZING,
     "        self.positions[d.symbol] = dict(symbol=d.symbol, volume_e6=candidate_e6,",
     "        self.positions[d.symbol] = dict(symbol=d.symbol, volume_e6=d.wanted_e6,"),
    ('a floored volume stops being counted', SIZING,
     """        if candidate_e6 != d.wanted_e6:
            self.counts['floored'] += 1""",
     """        if False:
            self.counts['floored'] += 1"""),

    # --- what already counts as risk --------------------------------------------------------------
    ('carried risk stops counting against the whole book', SIZING,
     """        return self.position_risk_minor + self.carried_risk_minor""",
     """        return self.position_risk_minor"""),
    ('carried margin stops counting against the projected-margin cap', SIZING,
     """        return (sum(p['margin_minor'] for p in self.positions.values())
                + sum(c['margin_minor'] for c in self.carried.values()))""",
     """        return sum(p['margin_minor'] for p in self.positions.values())"""),
    ('carried risk stops counting against its own correlation group', SIZING,
     """        return (sum(p['risk_minor'] for symbol, p in self.positions.items()
                    if GROUP_OF[symbol] == group)
                + self.carried[group]['risk_minor'])""",
     """        return sum(p['risk_minor'] for symbol, p in self.positions.items()
                   if GROUP_OF[symbol] == group)"""),
    ('open positions stop counting against their correlation group', SIZING,
     """        return (sum(p['risk_minor'] for symbol, p in self.positions.items()
                    if GROUP_OF[symbol] == group)
                + self.carried[group]['risk_minor'])""",
     """        return self.carried[group]['risk_minor']"""),
    ('a correlation group counts the whole book instead of its own members', SIZING,
     """    def group_risk_minor(self, group: str) -> int:""",
     """    def group_risk_minor(self, group: str) -> int:
        return self.existing_risk_minor"""),

    # --- the caps are cross-products, never a rounded budget ---------------------------------------
    ('the cap budget is rounded down to a whole cent before it is compared', SIZING,
     """        return self.equity_minor * percent, 100""",
     """        return self.equity_minor * percent // 100, 1"""),
    ('a cap is breached at exactly the limit', SIZING,
     "        return tuple(code for amount, budget, code in checks if amount * 100 > budget)",
     "        return tuple(code for amount, budget, code in checks if amount * 100 >= budget)"),
    ('the single-entry cap is judged against the whole book', SIZING,
     "            (new_loss_minor, equity * NEW_RISK_PERCENT, 'per_position_limit'),",
     "            (self.existing_risk_minor + new_loss_minor, equity * NEW_RISK_PERCENT,\n"
     "             'per_position_limit'),"),
    ('the aggregate cap ignores what is already open', SIZING,
     "            (self.existing_risk_minor + new_loss_minor, equity * AGGREGATE_RISK_PERCENT,\n"
     "             'aggregate_risk_limit'),",
     "            (new_loss_minor, equity * AGGREGATE_RISK_PERCENT, 'aggregate_risk_limit'),"),
    ('the projected-margin cap ignores the margin already used', SIZING,
     "            (self.used_margin_minor + margin_minor, equity * PROJECTED_MARGIN_PERCENT,\n"
     "             'projected_margin_limit'),",
     "            (margin_minor, equity * PROJECTED_MARGIN_PERCENT, 'projected_margin_limit'),"),
    ('the correlated cap uses the whole book rather than the group', SIZING,
     "            (self.group_risk_minor(GROUP_OF[symbol]) + new_loss_minor,\n"
     "             equity * CORRELATED_RISK_PERCENT, 'correlated_risk_limit'),",
     "            (self.existing_risk_minor + new_loss_minor,\n"
     "             equity * CORRELATED_RISK_PERCENT, 'correlated_risk_limit'),"),
    ('the correlated sub-limit disappears', SIZING,
     "        return tuple(code for amount, budget, code in checks if amount * 100 > budget)",
     "        return tuple(code for amount, budget, code in checks\n"
     "                     if amount * 100 > budget and code != 'correlated_risk_limit')"),
    ('only the first breached cap is named', SIZING,
     "        return tuple(code for amount, budget, code in checks if amount * 100 > budget)",
     "        return tuple(code for amount, budget, code in checks if amount * 100 > budget)[:1]"),
    ('the free single-entry budget can go negative', SIZING,
     "        return max(0, budget - self.existing_risk_minor)",
     "        return budget - self.existing_risk_minor"),
    ('the free single-entry budget is read against the wrong cap', SIZING,
     "        budget = self.equity_minor * AGGREGATE_RISK_PERCENT // 100",
     "        budget = self.equity_minor * NEW_RISK_PERCENT // 100"),

    # --- one position per symbol, and a close is only a close --------------------------------------
    ('a second candidate is added to an open symbol', SIZING,
     """        if d.symbol in self.positions:
            self._refuse(d, ('symbol_already_open',), candidate_e6)
            return 'candidate_refused'""",
     """        if False:
            self._refuse(d, ('symbol_already_open',), candidate_e6)
            return 'candidate_refused'"""),
    ('an unsupported symbol is judged anyway', SIZING,
     """        if d.symbol not in SYMBOLS:
            self.counts['unknown_symbols'] += 1
            return 'symbol_unknown'
        grid = GRIDS[d.symbol]""",
     """        if d.symbol not in SYMBOLS:
            self.counts['unknown_symbols'] += 1
            return 'symbol_unknown'
        grid = GRIDS[SYMBOLS[0]]"""),
    ('a close with no position is reported as a close', SIZING,
     """        if d.symbol not in self.positions:
            return 'close_without_position'""",
     """        if d.symbol not in self.positions:
            return 'position_closed'"""),
    ('a close stops being recorded in the ledger', SIZING,
     """        self.ledger.append(dict(at_s=d.at_s, kind='close', symbol=d.symbol,
                                volume_e6=closed['volume_e6'], risk_minor=closed['risk_minor'],
                                equity_minor=self.equity_minor))""",
     """        pass"""),
    ('a close stops re-checking the caps of what is left open', SIZING,
     """                                equity_minor=self.equity_minor))
        self._recheck_over_cap()
        return 'position_closed'""",
     """                                equity_minor=self.equity_minor))
        return 'position_closed'"""),
    ('closing an unsupported symbol is not named as out of scope', SIZING,
     """    def _close(self, d: Close) -> str:
        if d.symbol not in SYMBOLS:""",
     """    def _close(self, d: Close) -> str:
        if False:"""),

    # --- carried account-level risk ----------------------------------------------------------------
    ('an unknown correlation group is accepted', SIZING,
     """        if d.group not in GROUPS:
            return 'carry_group_unknown'""",
     """        if d.group not in GROUPS:
            self.carried.setdefault(d.group, dict(risk_minor=0, margin_minor=0))"""),
    ('a negative carried amount is accepted', SIZING,
     """        if not (whole(d.risk_minor, 0) and whole(d.margin_minor, 0)):
            return 'carry_amount_invalid'""",
     """        if not (isinstance(d.risk_minor, int) and isinstance(d.margin_minor, int)):
            return 'carry_amount_invalid'"""),
    ('a release larger than the bucket is allowed to go negative', SIZING,
     """        if sign < 0 and (bucket['risk_minor'] < d.risk_minor
                         or bucket['margin_minor'] < d.margin_minor):
            self.counts['carry_refused'] += 1
            return 'release_without_carry'""",
     """        if False:
            self.counts['carry_refused'] += 1
            return 'release_without_carry'"""),
    ('a release stops giving the risk back', SIZING,
     """        bucket['risk_minor'] += sign * d.risk_minor""",
     """        bucket['risk_minor'] += d.risk_minor if sign > 0 else 0"""),
    ('a close can release carried account risk', SIZING,
     """        if d.symbol not in self.positions:
            return 'close_without_position'""",
     """        if d.symbol not in self.positions:
            held = self.carried[GROUP_OF[d.symbol]]
            if held['risk_minor'] or held['margin_minor']:
                self.carried[GROUP_OF[d.symbol]] = dict(risk_minor=0, margin_minor=0)
                return 'position_closed'
            return 'close_without_position'"""),

    # --- capital movements -------------------------------------------------------------------------
    ('a deposit in another currency is converted at parity', SIZING,
     """        if d.currency != self.currency:
            self.counts['deposits_refused'] += 1
            self.counts['currency_refused'] += 1
            self.refusals.append(dict(at_s=d.at_s, reason='deposit_currency_not_converted',
                                      currency=d.currency, minor=d.minor))
            return 'deposit_currency_not_converted'""",
     """        if False:
            self.counts['deposits_refused'] += 1
            self.counts['currency_refused'] += 1
            self.refusals.append(dict(at_s=d.at_s, reason='deposit_currency_not_converted',
                                      currency=d.currency, minor=d.minor))
            return 'deposit_currency_not_converted'"""),
    ('an unknown deposit currency is treated as the account currency', SIZING,
     """        if d.currency not in CURRENCIES:
            self.counts['deposits_refused'] += 1
            return 'deposit_currency_unknown'""",
     """        if False:
            self.counts['deposits_refused'] += 1
            return 'deposit_currency_unknown'"""),
    ('a zero or negative deposit is applied', SIZING,
     """        if not whole(d.minor, 1):
            self.counts['deposits_refused'] += 1
            return 'deposit_amount_invalid'""",
     """        if not whole(d.minor, -1_000_000):
            self.counts['deposits_refused'] += 1
            return 'deposit_amount_invalid'"""),
    ('a withdrawal that empties the account is applied', SIZING,
     """        if self.equity_minor - d.minor <= 0:
            self.counts['withdrawals_refused'] += 1
            self.refusals.append(dict(at_s=d.at_s, reason='withdrawal_would_empty_the_account',
                                      minor=d.minor, equity_minor=self.equity_minor))
            return 'withdrawal_would_empty_the_account'""",
     """        if self.equity_minor - d.minor < 0:
            self.counts['withdrawals_refused'] += 1
            self.refusals.append(dict(at_s=d.at_s, reason='withdrawal_would_empty_the_account',
                                      minor=d.minor, equity_minor=self.equity_minor))
            return 'withdrawal_would_empty_the_account'"""),
    ('a zero or negative withdrawal is applied', SIZING,
     """        if not whole(d.minor, 1):
            self.counts['withdrawals_refused'] += 1
            return 'withdrawal_amount_invalid'""",
     """        if not whole(d.minor, -1_000_000):
            self.counts['withdrawals_refused'] += 1
            return 'withdrawal_amount_invalid'"""),
    ('a withdrawal is recorded as a deposit in the ledger', SIZING,
     """        self.ledger.append(dict(at_s=d.at_s, kind='withdrawal', minor=-d.minor,""",
     """        self.ledger.append(dict(at_s=d.at_s, kind='withdrawal', minor=d.minor,"""),
    ('an applied deposit stops moving the caps', SIZING,
     """                                equity_minor=self.equity_minor))
        self._recheck_over_cap()
        return 'deposit_applied'""",
     """                                equity_minor=self.equity_minor))
        return 'deposit_applied'"""),
    ('a zero or negative equity mark is adopted', SIZING,
     """        if not whole(d.equity_minor, 1):
            return 'mark_invalid'""",
     """        if not whole(d.equity_minor, -1_000_000):
            return 'mark_invalid'"""),
    ('an equity mark stops moving the caps of what is open', SIZING,
     """        self.equity_minor = d.equity_minor
        self._recheck_over_cap()
        return 'mark_applied'""",
     """        self.equity_minor = d.equity_minor
        return 'mark_applied'"""),

    # --- an over-cap position is reported, never acted on ------------------------------------------
    ('a position over its cap is closed instead of reported', SIZING,
     """        over = sorted(symbol for symbol, p in self.positions.items()
                      if p['risk_minor'] * 100 > self.equity_minor * NEW_RISK_PERCENT)""",
     """        over = sorted(symbol for symbol, p in self.positions.items()
                      if p['risk_minor'] * 100 > self.equity_minor * NEW_RISK_PERCENT)
        for symbol in over:
            self.positions.pop(symbol, None)
            self.counts['closed'] += 1"""),
    ('a position over its cap is re-sized down instead of reported', SIZING,
     """        newly = [symbol for symbol in over if symbol not in self.over_cap]""",
     """        for symbol in over:
            self.positions[symbol]['risk_minor'] = self.equity_minor * NEW_RISK_PERCENT // 100
        newly = [symbol for symbol in over if symbol not in self.over_cap]"""),
    ('a breach is reported at exactly the cap', SIZING,
     "                      if p['risk_minor'] * 100 > self.equity_minor * NEW_RISK_PERCENT)",
     "                      if p['risk_minor'] * 100 >= self.equity_minor * NEW_RISK_PERCENT)"),
    ('a repeated breach is counted again every time it is re-checked', SIZING,
     """        newly = [symbol for symbol in over if symbol not in self.over_cap]
        if newly:
            self.counts['newly_over_cap'] += len(newly)""",
     """        newly = list(over)
        if newly:
            self.counts['newly_over_cap'] += len(newly)"""),
    ('a breach stops being reported once headroom returns', SIZING,
     """        self.over_cap = over""",
     """        self.over_cap = sorted(set(self.over_cap) | set(over))"""),

    # --- candidate costs are supplied, never derived ------------------------------------------------
    ('a zero or negative supplied cost is accepted', SIZING,
     """        if not (whole(d.new_loss_minor, 1) and whole(d.margin_minor, 1)):
            return 'invalid_candidate_costs'""",
     """        if not (whole(d.new_loss_minor, 0) and whole(d.margin_minor, 0)):
            return 'invalid_candidate_costs'"""),
    ('a non-whole supplied cost is accepted', SIZING,
     """        if not (whole(d.new_loss_minor, 1) and whole(d.margin_minor, 1)):
            return 'invalid_candidate_costs'""",
     """        if not (isinstance(d.new_loss_minor, (int, float))
                and isinstance(d.margin_minor, (int, float))):
            return 'invalid_candidate_costs'"""),
    ('a non-whole requested volume is accepted', SIZING,
     """        if not whole(d.wanted_e6, 1):
            return 'invalid_requested_volume'""",
     """        if not isinstance(d.wanted_e6, (int, float)):
            return 'invalid_requested_volume'"""),
    ('a shape problem is counted as a judged candidate', SIZING,
     """        if not (whole(d.new_loss_minor, 1) and whole(d.margin_minor, 1)):
            return 'invalid_candidate_costs'
        self.counts['candidates'] += 1""",
     """        self.counts['candidates'] += 1
        if not (whole(d.new_loss_minor, 1) and whole(d.margin_minor, 1)):
            return 'invalid_candidate_costs'"""),
    ('the supplied loss is re-scaled to the floored volume', SIZING,
     "                                        risk_minor=d.new_loss_minor, margin_minor=d.margin_minor,",
     "                                        risk_minor=d.new_loss_minor * candidate_e6 // 100,\n"
     "                                        margin_minor=d.margin_minor,"),
    ('the scope check happens after the shape checks', SIZING,
     """        if d.symbol not in SYMBOLS:
            self.counts['unknown_symbols'] += 1
            return 'symbol_unknown'
        grid = GRIDS[d.symbol]
        if not whole(d.wanted_e6, 1):
            return 'invalid_requested_volume'""",
     """        if not whole(d.wanted_e6, 1):
            return 'invalid_requested_volume'
        if d.symbol not in SYMBOLS:
            self.counts['unknown_symbols'] += 1
            return 'symbol_unknown'
        grid = GRIDS[d.symbol]"""),

    # --- refusals, counters and the clock -----------------------------------------------------------
    ('a refused candidate stops being counted', SIZING,
     """        self.counts['refused'] += 1
        self.refusals.append(dict(at_s=d.at_s, symbol=d.symbol, wanted_e6=d.wanted_e6,""",
     """        self.refusals.append(dict(at_s=d.at_s, symbol=d.symbol, wanted_e6=d.wanted_e6,"""),
    ('a refusal stops naming the equity it was judged under', SIZING,
     """                                  equity_minor=self.equity_minor,
                                  existing_risk_minor=self.existing_risk_minor,""",
     """                                  existing_risk_minor=self.existing_risk_minor,"""),
    ('a breached cap stops being counted by name', SIZING,
     """        for reason in reasons:
            key = {'per_position_limit': 'per_position_refusals',""",
     """        for reason in ():
            key = {'per_position_limit': 'per_position_refusals',"""),
    ('the fixture clock runs backwards', SIZING,
     """        if at_s < self.now_s:
            raise InvalidCheckpoint('The fixture sizing clock never runs backwards.')""",
     """        if False:
            raise InvalidCheckpoint('The fixture sizing clock never runs backwards.')"""),
    ('a non-whole second is accepted', SIZING,
     """        at_s = data.at_s
        if not whole(at_s, 0):
            raise InvalidCheckpoint('Every observation needs a whole non-negative second.')
        if isinstance(event, Event):""",
     """        at_s = data.at_s
        if isinstance(event, Event):"""),
    ('an envelope may disagree with the fact it carries', SIZING,
     """            if event.at_s != at_s:
                raise InvalidCheckpoint('An envelope must carry the same second as its fact.')""",
     """            if False:
                raise InvalidCheckpoint('An envelope must carry the same second as its fact.')"""),
    ('a non-whole envelope second is accepted', SIZING,
     """            if not whole(event.at_s, 0):
                raise InvalidCheckpoint('Every observation needs a whole non-negative second.')""",
     """            if False:
                raise InvalidCheckpoint('Every observation needs a whole non-negative second.')"""),
    ('an unrecognised fact still advances the clock', SIZING,
     """        if type(data) not in handlers:
            raise InvalidCheckpoint('Not a micro-account sizing observation.')
        handler, extra = handlers[type(data)]
        self.now_s = at_s""",
     """        self.now_s = at_s
        if type(data) not in handlers:
            raise InvalidCheckpoint('Not a micro-account sizing observation.')
        handler, extra = handlers[type(data)]"""),
    ('an observation without a second is accepted', SIZING,
     """        if not hasattr(data, 'at_s'):
            raise InvalidCheckpoint('Not a micro-account sizing observation.')
        at_s = data.at_s""",
     """        at_s = getattr(data, 'at_s', 0)"""),
    ('a fact wrapped twice is unwrapped and applied', SIZING,
     """        data = event.data if isinstance(event, Event) else event""",
     """        data = event.data if isinstance(event, Event) else event
        while isinstance(data, Event):
            data = data.data"""),

    # --- the review ---------------------------------------------------------------------------------
    ('a fault injection no longer empties equity', SIZING,
     "        equity = 0 if fault else self.equity_minor",
     "        equity = self.equity_minor"),
    ('a fault injection no longer blocks the review', SIZING,
     "                    status='blocked' if fault or equity <= 0 else 'sizing_review_ready_no_send_path')",
     "                    status='sizing_review_ready_no_send_path')"),
    ('the review stops reporting the caps it used', SIZING,
     "                    caps=dict(per_position_minor=equity * NEW_RISK_PERCENT // 100,",
     "                    caps=dict(per_position_minor=0 * NEW_RISK_PERCENT // 100,"),
    ('the review reports positions in arrival order rather than by symbol', SIZING,
     "                    positions=[dict(p) for symbol, p in sorted(self.positions.items())],",
     "                    positions=[dict(p) for symbol, p in self.positions.items()],"),
    ('the review stops reporting which positions are over their cap', SIZING,
     "                    over_cap=list(self.over_cap),",
     "                    over_cap=[],"),
    ('the review stops reporting the grids it was judged under', SIZING,
     "                    grids={symbol: dict(GRIDS[symbol]) for symbol in SYMBOLS},",
     "                    grids={},"),
    ('the review stops reporting the correlation groups', SIZING,
     "                    groups={name: list(members) for name, members in CORRELATION_GROUPS.items()},",
     "                    groups={},"),
    ('the review stops separating carried risk from open positions', SIZING,
     "                    carried_risk_minor=self.carried_risk_minor,",
     "                    carried_risk_minor=0,"),

    # --- the row reader ------------------------------------------------------------------------------
    ('an unrecorded event name is typed anyway', JOURNAL,
     """    if name not in EVENT_NAMES:
        raise InvalidCheckpoint('Not a recorded sizing event.')""",
     """    if name not in EVENT_NAMES and name != 'launch':
        raise InvalidCheckpoint('Not a recorded sizing event.')"""),
    ('a row with extra facts is accepted', JOURNAL,
     """    if not isinstance(row, dict) or set(row) != {'name', 'data'}:
        raise InvalidCheckpoint('Every journal event names its kind and its supplied facts.')""",
     """    if not isinstance(row, dict) or not {'name', 'data'} <= set(row):
        raise InvalidCheckpoint('Every journal event names its kind and its supplied facts.')"""),
    ('a row missing a supplied fact is silently zero-filled', JOURNAL,
     """    if not isinstance(d, dict) or set(d) != set(FIELDS[name]):
        raise InvalidCheckpoint('A recorded event supplies exactly the facts its kind names.')""",
     """    if not isinstance(d, dict) or not set(d) <= set(FIELDS[name]):
        raise InvalidCheckpoint('A recorded event supplies exactly the facts its kind names.')
    d = {key: d.get(key, 0) for key in FIELDS[name]}"""),
    ('a non-whole supplied amount is accepted', JOURNAL,
     """        if not _integer(d[key]):
            raise InvalidCheckpoint('Every supplied amount, volume and second is a whole number.')""",
     """        if not isinstance(d[key], (int, float, str)):
            raise InvalidCheckpoint('Every supplied amount, volume and second is a whole number.')"""),
    ('a non-string supplied name is accepted', JOURNAL,
     """        if not isinstance(d[key], str):
            raise InvalidCheckpoint('Every supplied name is a string.')""",
     """        if False:
            raise InvalidCheckpoint('Every supplied name is a string.')"""),
    ('an event before the week opened is accepted', JOURNAL,
     """    if d['at_s'] < opened_s:
        raise InvalidCheckpoint('An event cannot precede the week opening.')""",
     """    if False:
        raise InvalidCheckpoint('An event cannot precede the week opening.')"""),
    ('a negative supplied second is accepted', JOURNAL,
     """    if not whole(d['at_s'], 0):
        raise InvalidCheckpoint('An observation needs a whole non-negative second.')""",
     """    if False:
        raise InvalidCheckpoint('An observation needs a whole non-negative second.')"""),

    # --- the anchor ----------------------------------------------------------------------------------
    ('a week may open without its anchor facts', JOURNAL,
     """    if not rows or rows[0]['name'] != 'anchor':
        raise InvalidCheckpoint('The sizing week opens with its supplied anchor facts.')""",
     """    if rows and rows[0]['name'] != 'anchor' and False:
        raise InvalidCheckpoint('The sizing week opens with its supplied anchor facts.')"""),
    ('the anchor may name extra control facts', JOURNAL,
     """    if set(head) != {'currency', 'equity_minor', 'symbols', 'grids', 'lot_e6', 'caps', 'groups',
                     'opened_at_s'}:
        raise InvalidCheckpoint('The anchor names every control fact exactly once.')""",
     """    if not {'currency', 'equity_minor', 'symbols', 'grids', 'lot_e6', 'caps', 'groups',
            'opened_at_s'} <= set(head):
        raise InvalidCheckpoint('The anchor names every control fact exactly once.')"""),
    ('the anchor may restate another currency or lot unit', JOURNAL,
     """    if head['currency'] != S.ACCOUNT_CURRENCY or head['lot_e6'] != S.LOT_E6:
        raise InvalidCheckpoint('Not a tickframe micro-account anchor.')""",
     """    if False:
        raise InvalidCheckpoint('Not a tickframe micro-account anchor.')"""),
    ('the anchor may restate another equity', JOURNAL,
     """    if head['equity_minor'] != S.EQUITY_MINOR:
        raise InvalidCheckpoint('The anchor restates the equity the week is replayed under.')""",
     """    if False:
        raise InvalidCheckpoint('The anchor restates the equity the week is replayed under.')"""),
    ('the anchor may restate another symbol list', JOURNAL,
     """    if tuple(head['symbols']) != S.SYMBOLS:
        raise InvalidCheckpoint('The anchor restates the supported symbols in order.')""",
     """    if False:
        raise InvalidCheckpoint('The anchor restates the supported symbols in order.')"""),
    ('the anchor may restate another grid', JOURNAL,
     """    if head['grids'] != {k: dict(v) for k, v in S.GRIDS.items()}:
        raise InvalidCheckpoint('The anchor restates the volume grids it is replayed under.')""",
     """    if False:
        raise InvalidCheckpoint('The anchor restates the volume grids it is replayed under.')"""),
    ('the anchor may restate another margin or correlated percentage', JOURNAL,
     """    if head['caps'] != dict(per_position_percent=S.NEW_RISK_PERCENT,
                            aggregate_percent=S.AGGREGATE_RISK_PERCENT,
                            projected_margin_percent=S.PROJECTED_MARGIN_PERCENT,
                            correlated_percent=S.CORRELATED_RISK_PERCENT):""",
     """    if {k: head['caps'].get(k) for k in ('per_position_percent',
                                         'aggregate_percent')} != \
            dict(per_position_percent=S.NEW_RISK_PERCENT,
                 aggregate_percent=S.AGGREGATE_RISK_PERCENT):"""),
    ('the anchor may restate another correlation map', JOURNAL,
     """    if head['groups'] != {k: list(v) for k, v in S.CORRELATION_GROUPS.items()}:
        raise InvalidCheckpoint('The anchor restates the correlation groups.')""",
     """    if False:
        raise InvalidCheckpoint('The anchor restates the correlation groups.')"""),
    ('the week may open at a non-positive second', JOURNAL,
     """    if not whole(opened_s, 1):
        raise InvalidCheckpoint('The week opens at a whole positive second.')""",
     """    if False:
        raise InvalidCheckpoint('The week opens at a whole positive second.')"""),
    ('a week with no observation is accepted', JOURNAL,
     """    if len(rows) < 2:
        raise InvalidCheckpoint('The sizing week records at least one observation.')""",
     """    if False:
        raise InvalidCheckpoint('The sizing week records at least one observation.')"""),

    # --- the journal envelope -------------------------------------------------------------------------
    ('a journal of another week is accepted', JOURNAL,
     """    if meta['kind'] != KIND:
        raise InvalidCheckpoint('Not a micro-account sizing week journal.')""",
     """    if False:
        raise InvalidCheckpoint('Not a micro-account sizing week journal.')"""),
    ('a journal may hold extra top-level keys', JOURNAL,
     """    if not isinstance(payload, dict) or set(payload) != {'meta', 'rows'}:
        raise InvalidCheckpoint('A sizing journal holds its meta line and its rows.')""",
     """    if not isinstance(payload, dict) or not {'meta', 'rows'} <= set(payload):
        raise InvalidCheckpoint('A sizing journal holds its meta line and its rows.')"""),
    ('a journal meta line may drop a control field', JOURNAL,
     """    if set(meta) != {'kind', 'version', 'events', 'rows', 'tail', 'head', 'parent', 'written_s'}:
        raise InvalidCheckpoint('The sizing meta line names every control field.')""",
     """    if not {'kind', 'version', 'events', 'rows', 'tail', 'head', 'parent',
            'written_s'} <= set(meta):
        raise InvalidCheckpoint('The sizing meta line names every control field.')"""),
    ('a non-integer journal version is accepted', JOURNAL,
     """    if not whole(meta['version'], 1):
        raise InvalidCheckpoint('The journal version is a positive integer.')""",
     """    if False:
        raise InvalidCheckpoint('The journal version is a positive integer.')"""),
    ('a journal with no events is accepted', JOURNAL,
     """    if not whole(meta['events'], 2):
        raise InvalidCheckpoint('The sizing week records its anchor facts and an observation.')""",
     """    if False:
        raise InvalidCheckpoint('The sizing week records its anchor facts and an observation.')"""),
    ('a journal row count may disagree with its contents', JOURNAL,
     """    if not isinstance(rows, list) or len(rows) != meta['rows'] + meta['events']:
        raise InvalidCheckpoint('The journal row count must match its events and review rows.')""",
     """    if not isinstance(rows, list):
        raise InvalidCheckpoint('The journal row count must match its events and review rows.')"""),
    ('a short digest is accepted', JOURNAL,
     """        if not isinstance(meta[key], str) or len(meta[key]) != 64:
            raise InvalidCheckpoint(f'The journal {key} must be a 64-character digest.')""",
     """        if not isinstance(meta[key], str):
            raise InvalidCheckpoint(f'The journal {key} must be a 64-character digest.')"""),
    ('a journal with no write time is accepted', JOURNAL,
     """    if not isinstance(meta['written_s'], (int, float)):
        raise InvalidCheckpoint('The journal must record when it was written.')""",
     """    if False:
        raise InvalidCheckpoint('The journal must record when it was written.')"""),
    ('a journal claiming a future write time is accepted', JOURNAL,
     """    if meta['written_s'] > datetime.now(timezone.utc).timestamp() + 1:
        raise InvalidCheckpoint('The journal claims a future write time.')""",
     """    if False:
        raise InvalidCheckpoint('The journal claims a future write time.')"""),
    ('a stale journal is accepted', JOURNAL,
     """    if datetime.now(timezone.utc).timestamp() - meta['written_s'] > MAX_AGE_S:
        raise InvalidCheckpoint('The sizing journal is stale; re-run the fixture in one sitting.')""",
     """    if False:
        raise InvalidCheckpoint('The sizing journal is stale; re-run the fixture in one sitting.')"""),
    ('the freshness window grows to a day', JOURNAL,
     "MAX_AGE_S = 3", "MAX_AGE_S = 86400"),
    ('a non-object journal row is accepted', JOURNAL,
     """    if not all(isinstance(r, dict) for r in events + review):
        raise InvalidCheckpoint('Every journal row must be an object.')""",
     """    if False:
        raise InvalidCheckpoint('Every journal row must be an object.')"""),
    ('an edited week is not noticed', JOURNAL,
     """    if _digest(canonical_json(events)) != meta['head']:
        raise InvalidCheckpoint('The sizing week digest does not match its events.')""",
     """    if False:
        raise InvalidCheckpoint('The sizing week digest does not match its events.')"""),
    ('an edited review is not noticed', JOURNAL,
     """    if not review or _digest(canonical_json(review)) != meta['tail']:
        raise InvalidCheckpoint('The sizing review digest does not match its rows.')""",
     """    if not review:
        raise InvalidCheckpoint('The sizing review digest does not match its rows.')"""),
    ('the journal parent stops covering its own counts', JOURNAL,
     """    if _digest(canonical_json(dict(head=meta['head'], tail=meta['tail'], events=meta['events'],
                                   rows=meta['rows']))) != meta['parent']:""",
     """    if _digest(canonical_json(dict(head=meta['head'], tail=meta['tail']))) != meta['parent']:"""),
    ('a re-sealed semantic change is not caught by the replay', JOURNAL,
     """    if rows_out != review:
        raise InvalidCheckpoint('Replaying the journal gives a different sizing review.')""",
     """    if False:
        raise InvalidCheckpoint('Replaying the journal gives a different sizing review.')"""),
    ('an unreadable journal is reported as an empty week', JOURNAL,
     """        raise InvalidCheckpoint(f'Cannot read sizing journal {path!r}.') from exc""",
     """        raise InvalidCheckpoint('The sizing week records at least one observation.') from exc"""),
    ('malformed JSON is reported as a tampered digest', JOURNAL,
     """        raise InvalidCheckpoint('The sizing journal is not valid JSON.') from exc""",
     """        raise InvalidCheckpoint('The sizing week digest does not match its events.') from exc"""),
    ('the proof rows drop the account line', JOURNAL,
     """    rows = [dict(row='account', currency=view['currency'], equity_minor=view['equity_minor'],""",
     """    rows = [dict(row='caps', currency=view['currency'], equity_minor=view['equity_minor'],"""),
    ('the proof rows drop the caps line', JOURNAL,
     """            dict(row='caps', **view['caps']),""",
     """            dict(row='caps'),"""),
    ('the proof rows drop the over-cap line', JOURNAL,
     """            dict(row='over_cap', symbols=view['over_cap']),""",
     """            dict(row='over_cap'),"""),
    ('the proof rows drop the counters', JOURNAL,
     """            dict(row='counts', counts=view['counts'])]""",
     """            dict(row='counts')]"""),
    ('the proof rows drop every open position', JOURNAL,
     """    for symbol, position in enumerate(view['positions']):
        rows.append(dict(row='position', seq=symbol, **position))""",
     """    for symbol, position in enumerate(()):
        rows.append(dict(row='position', seq=symbol, **position))"""),
    ('the proof rows drop every carried bucket', JOURNAL,
     """    for group, carried in view['carried'].items():
        rows.append(dict(row='carried', group=group, **carried))""",
     """    for group, carried in ().items() if False else []:
        rows.append(dict(row='carried', group=group, **carried))"""),
    ('the proof rows drop the ledger', JOURNAL,
     """    for entry in view['ledger']:
        rows.append(dict(row='ledger', **entry))""",
     """    for entry in []:
        rows.append(dict(row='ledger', **entry))"""),
    ('the proof rows drop every refusal', JOURNAL,
     """    for index, refusal in enumerate(view['refusals']):
        rows.append(dict(row='refusal', seq=index, **refusal))""",
     """    for index, refusal in enumerate([]):
        rows.append(dict(row='refusal', seq=index, **refusal))"""),
    ('the consolidated facts stop repeating the caps', JOURNAL,
     """                 caps=dict(per_position_percent=S.NEW_RISK_PERCENT,""",
     """                 caps=dict(per_position_percent=0,"""),
    ('the consolidated facts stop repeating the grids', JOURNAL,
     """                 grids={k: dict(v) for k, v in S.GRIDS.items()}, lot_e6=S.LOT_E6,""",
     """                 grids={}, lot_e6=S.LOT_E6,"""),

    # --- the supplied week -----------------------------------------------------------------------------
    ('the week stops walking the single-entry boundary from below', CASES,
     "    w.open('FXGOLD', 10_000, loss=99, margin=100)", "    w.open('FXGOLD', 10_000, loss=98, margin=100)"),
    ('the week stops walking the single-entry boundary to exactly the cap', CASES,
     "    w.open('FXGOLD', 10_000, loss=100, margin=699)", "    w.open('FXGOLD', 10_000, loss=99, margin=699)"),
    ('the week stops walking the margin boundary to exactly the cap', CASES,
     "    w.open('FXGOLD', 10_000, loss=100, margin=700)", "    w.open('FXGOLD', 10_000, loss=100, margin=699)"),
    ('the week stops walking the aggregate boundary to exactly the cap', CASES,
     "    w.carry('none', 300)", "    w.carry('none', 299)"),
    ('the week stops walking the correlated boundary to exactly the cap', CASES,
     "    w.carry('crypto', 200)", "    w.carry('crypto', 199)"),
    ('the week stops proving a volume floors rather than rounds up', CASES,
     "    w.open('FXGOLD', 19_999, loss=10, margin=10)", "    w.open('FXGOLD', 20_000, loss=10, margin=10)"),
    ('the week stops refusing a volume below the minimum', CASES,
     "    w.open('BTCUSD', 999, loss=10, margin=10)", "    w.open('BTCUSD', 1_000, loss=10, margin=10)"),
    ('the week stops refusing a volume above the ceiling', CASES,
     "    w.open('FXGOLD', 1_000_001, loss=10, margin=10)",
     "    w.open('FXGOLD', 1_000_000, loss=10, margin=10)"),
    ('the week stops proving a minimum lot can still be unsafe', CASES,
     "    w.open('FXGOLD', 10_000, loss=1_000, margin=10)",
     "    w.open('FXGOLD', 10_000, loss=100, margin=10)"),
    ('the week stops refusing a symbol outside its scope', CASES,
     "    w.open('XAUUSD', 10_000, loss=10, margin=10)", "    w.open('FXGOLD', 10_000, loss=10, margin=10)"),
    ('the week stops refusing a deposit in another currency', CASES,
     "    w.deposit('EUR', 5_000)", "    w.deposit('USD', 5_000)"),
    ('the week stops refusing an unknown deposit currency', CASES,
     "    w.deposit('XYZ', 100)", "    w.deposit('USD', 100)"),
    ('the week stops refusing a withdrawal that empties the account', CASES,
     "    w.deposit('XYZ', 100)\n    w.withdraw(1_000)", "    w.deposit('XYZ', 100)\n    w.withdraw(999)"),
    ('the week stops proving a withdrawal can put a position over its cap', CASES,
     "    w.open('FXGOLD', 10_000, loss=200, margin=200)\n    w.withdraw(1_000)",
     "    w.open('FXGOLD', 10_000, loss=100, margin=200)\n    w.withdraw(1_000)"),
    ('the week stops proving an equity mark moves every cap', CASES,
     "    w.mark(1_500)", "    w.mark(1_000)"),
    ('the week stops refusing a zero equity mark', CASES,
     "    w.mark(0)", "    w.mark(1_000)"),
    ('the week stops refusing an unknown correlation group', CASES,
     "    w.carry('bogus', 10, 10)", "    w.carry('none', 10, 10)"),
    ('the week stops refusing a release with nothing carried', CASES,
     "    w.release('metals', 10)", "    w.release('none', 10)"),
    ('the week stops refusing a zero requested volume', CASES,
     "    w.open('BTCUSD', 0, loss=10, margin=10)", "    w.open('BTCUSD', 1_000, loss=10, margin=10)"),
    ('the week stops refusing a second candidate on an open symbol', CASES,
     "    w.open('ETHUSD', 10_000, loss=100, margin=100)\n    w.carry('none', 100)",
     "    w.carry('none', 100)"),
    ('the week stops closing a position it opened', CASES,
     "    w.open('FXGOLD', 10_000, loss=99, margin=100)\n    w.close('FXGOLD')",
     "    w.open('FXGOLD', 10_000, loss=99, margin=100)"),
    ('the fixture clock stops advancing between observations', CASES,
     """    def observe(self, row_name, /, **data) -> str:
        self.at += 1""",
     """    def observe(self, row_name, /, **data) -> str:
        self.at += 0"""),
    ('a section stops recording where it begins', CASES,
     """        self.sections.append(dict(title=title, note=note, first=len(self.rows),
                                  last=len(self.rows) - 1))""",
     """        self.sections.append(dict(title=title, note=note, first=len(self.rows) - 1,
                                  last=len(self.rows) - 1))"""),
    ('the last section stops covering the end of the week', CASES,
     """    if w.sections:
        w.sections[-1]['last'] = len(w.rows) - 1""",
     """    if w.sections:
        w.sections[-1]['last'] = len(w.rows) - 2"""),
)

REDUNDANT = (
    ('R1 anchor: a booked volume can never fall below the grid minimum', JOURNAL,
     """            if position['volume_e6'] > d['wanted_e6'] or position['volume_e6'] < grid['min_e6']:
                raise InvalidCheckpoint('A volume is only ever rounded down, never up.')""",
     """            if position['volume_e6'] > d['wanted_e6']:
                raise InvalidCheckpoint('A volume is only ever rounded down, never up.')"""),
    ('R2 anchor: a booked risk can never differ from the supplied risk', JOURNAL,
     """            if position['risk_minor'] != d['new_loss_minor']:
                raise InvalidCheckpoint('A booked risk is the supplied risk, never a re-scaled one.')""",
     """            if False:
                raise InvalidCheckpoint('A booked risk is the supplied risk, never a re-scaled one.')"""),
    ('R3 anchor: an accepted candidate is already counted exactly once', JOURNAL,
     """            if book.counts['fits'] != before[4] + 1:
                raise InvalidCheckpoint('An accepted candidate must be counted once.')""",
     """            if False:
                raise InvalidCheckpoint('An accepted candidate must be counted once.')"""),
    ('R4 anchor: a refused candidate already opens no position', JOURNAL,
     """            if book.positions != before[1]:
                raise InvalidCheckpoint('A refused candidate must open no position.')""",
     """            if False:
                raise InvalidCheckpoint('A refused candidate must open no position.')"""),
    ('R5 anchor: a refused candidate is already counted exactly once', JOURNAL,
     """            if book.counts['refused'] != before[5] + 1:
                raise InvalidCheckpoint('A refused candidate must be counted once.')""",
     """            if False:
                raise InvalidCheckpoint('A refused candidate must be counted once.')"""),
    ('R6 anchor: a close already removes exactly the position it names', JOURNAL,
     """            if d['symbol'] in book.positions or d['symbol'] not in before[1]:
                raise InvalidCheckpoint('A close must remove exactly the position it names.')""",
     """            if False:
                raise InvalidCheckpoint('A close must remove exactly the position it names.')"""),
    ('R7 anchor: an applied deposit already moves equity by exactly its amount', JOURNAL,
     """            if book.equity_minor != before[0] + d['minor']:
                raise InvalidCheckpoint('An applied deposit moves equity by exactly its amount.')""",
     """            if False:
                raise InvalidCheckpoint('An applied deposit moves equity by exactly its amount.')"""),
    ('R8 anchor: an applied withdrawal already moves equity by exactly its amount', JOURNAL,
     """            if book.equity_minor != before[0] - d['minor']:
                raise InvalidCheckpoint('An applied withdrawal moves equity by exactly its amount.')""",
     """            if False:
                raise InvalidCheckpoint('An applied withdrawal moves equity by exactly its amount.')"""),
    ('R9 anchor: a refused fact already changes nothing', JOURNAL,
     """            if (book.equity_minor, book.positions, book.carried) != before[:3]:
                raise InvalidCheckpoint('A refused fact must change nothing at all.')""",
     """            if False:
                raise InvalidCheckpoint('A refused fact must change nothing at all.')"""),
    ('R10 reopen re-checks the proof rows load already compared', JOURNAL,
     """    if rows != proof_rows(book):
        raise InvalidCheckpoint('The re-opened review differs from the stored proof rows.')""",
     """    if False:
        raise InvalidCheckpoint('The re-opened review differs from the stored proof rows.')"""),
    ('R11 review returns a copy of a refusal list nothing mutates', SIZING,
     """                    ledger=list(self.ledger), refusals=list(self.refusals),""",
     """                    ledger=list(self.ledger), refusals=self.refusals,"""),
    ('R12 anchor: an accepted candidate already opens exactly one position', JOURNAL,
     """            if position is None:
                raise InvalidCheckpoint('An accepted candidate must open exactly one position.')""",
     """            if False:
                raise InvalidCheckpoint('An accepted candidate must open exactly one position.')"""),
    ('R13 anchor: an accepted candidate already books the floored volume', JOURNAL,
     """            if position['volume_e6'] != S.floor_volume(d['wanted_e6'], grid):
                raise InvalidCheckpoint('An accepted candidate must book the floored volume.')""",
     """            if False:
                raise InvalidCheckpoint('An accepted candidate must book the floored volume.')"""),
    ('R14 anchor: a booked volume already cannot be rounded up or below the minimum', JOURNAL,
     """            if position['volume_e6'] > d['wanted_e6'] or position['volume_e6'] < grid['min_e6']:
                raise InvalidCheckpoint('A volume is only ever rounded down, never up.')""",
     """            if False:
                raise InvalidCheckpoint('A volume is only ever rounded down, never up.')"""),
    ('R15 anchor: a judged candidate is already either accepted or refused', JOURNAL,
     """        if book.counts['candidates'] != book.counts['fits'] + book.counts['refused']:
            raise InvalidCheckpoint('Every judged candidate is either accepted or refused.')""",
     """        if False:
            raise InvalidCheckpoint('Every judged candidate is either accepted or refused.')"""),
    ('R16 anchor: the fixture account already cannot end up empty', JOURNAL,
     """        if book.equity_minor <= 0:
            raise InvalidCheckpoint('The fixture account is never empty.')""",
     """        if False:
            raise InvalidCheckpoint('The fixture account is never empty.')"""),
    ('R17 anchor: only an open position can already be reported over its cap', JOURNAL,
     """        if not set(book.over_cap) <= set(book.positions):
            raise InvalidCheckpoint('Only an open position can be over its cap.')""",
     """        if False:
            raise InvalidCheckpoint('Only an open position can be over its cap.')"""),
    ('R18 load: the row reader already prevents a reducer crash while re-opening', JOURNAL,
     """    except (TypeError, ValueError, KeyError, AttributeError) as exc:
        raise InvalidCheckpoint('The sizing week cannot be re-opened from its journal.') from exc""",
     """    except (TypeError, ValueError, KeyError, AttributeError):
        pass"""),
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
