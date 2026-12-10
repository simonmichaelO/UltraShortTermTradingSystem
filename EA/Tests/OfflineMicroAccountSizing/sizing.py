"""A synthetic micro-account sizing reducer: $10 equity, three caps, round down or reject.

This models the checklist's smallest-account case as a set of refusals over supplied fictional
facts. Every amount is a whole number of minor units in **one** account currency; there is no FX,
no price, no leverage, no stop placement and no linear re-scaling of a supplied cost, exactly as in
the reviewed `OfflineSymbolSizing` oracle. Nothing here connects to a terminal, reads a broker,
sizes a real order or sends anything.
"""

from dataclasses import dataclass, asdict
import re

from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, whole

LOT_E6 = 1_000_000
# The checklist ties a $10 account to $1 single-entry risk, $4 aggregate risk and $7 projected
# margin, which are these three percentages of equity. They are the *sizing* caps; the D-038/D-039
# protection caps (1/4/7% of day-start equity) are a separate family and are not restated here.
NEW_RISK_PERCENT = 10
AGGREGATE_RISK_PERCENT = 40
PROJECTED_MARGIN_PERCENT = 70
# A stricter sub-limit for one correlation group, so two crypto legs cannot together use the whole
# aggregate allowance. This is a design choice of this fixture, not a broker or platform rule.
CORRELATED_RISK_PERCENT = 30

ACCOUNT_CURRENCY = 'USD'
EQUITY_MINOR = 1000                       # $10.00 in cents
SYMBOLS = ('FXGOLD', 'BTCUSD', 'ETHUSD')
GRIDS = {
    # min, max and step in 1e-6 lots. min and max are exact multiples of step, as the reviewed
    # oracle requires, so flooring a volume at or above the minimum can never go below it.
    'FXGOLD': dict(min_e6=10_000, max_e6=LOT_E6, step_e6=10_000),
    'BTCUSD': dict(min_e6=1_000, max_e6=LOT_E6, step_e6=1_000),
    'ETHUSD': dict(min_e6=10_000, max_e6=LOT_E6, step_e6=1_000),
}
CORRELATION_GROUPS = {'metals': ('FXGOLD',), 'crypto': ('BTCUSD', 'ETHUSD')}
GROUP_OF = {symbol: name for name, members in CORRELATION_GROUPS.items() for symbol in members}
# Account-level risk this fixture did not open: carried across a restart, or held on an instrument
# outside the supported three. It counts against the aggregate and margin caps, and against its own
# correlation group, but it is never a position this reducer may close.
GROUPS = ('none', 'metals', 'crypto')
CURRENCIES = ('USD', 'EUR', 'GBP', 'NGN', 'BTC')
CAPS = (('per_position_limit', NEW_RISK_PERCENT), ('aggregate_risk_limit', AGGREGATE_RISK_PERCENT),
        ('projected_margin_limit', PROJECTED_MARGIN_PERCENT),
        ('correlated_risk_limit', CORRELATED_RISK_PERCENT))


class Event:
    """One supplied observation: a whole second and the fact that arrived at it."""

    __slots__ = ('at_s', 'data')

    def __init__(self, at_s: int, data):
        self.at_s = at_s
        self.data = data


@dataclass(frozen=True, slots=True)
class Mark:
    at_s: int
    equity_minor: int


@dataclass(frozen=True, slots=True)
class Deposit:
    at_s: int
    currency: str
    minor: int


@dataclass(frozen=True, slots=True)
class Withdrawal:
    at_s: int
    minor: int


@dataclass(frozen=True, slots=True)
class Open:
    at_s: int
    symbol: str
    wanted_e6: int
    new_loss_minor: int          # Supplied for the floored volume; never derived or re-scaled here.
    margin_minor: int


@dataclass(frozen=True, slots=True)
class Close:
    at_s: int
    symbol: str


@dataclass(frozen=True, slots=True)
class Carried:
    at_s: int
    group: str
    risk_minor: int
    margin_minor: int


@dataclass(frozen=True, slots=True)
class Released:
    at_s: int
    group: str
    risk_minor: int
    margin_minor: int


def floor_volume(wanted_e6: int, grid: dict) -> int:
    """Round a wanted volume down to the grid step. Never up, and never past the ceiling."""
    return wanted_e6 - wanted_e6 % grid['step_e6']


class SizingBook:
    """Reducer over a $10 synthetic account. Fail-closed, and it never invents a size."""

    def __init__(self, *, currency=ACCOUNT_CURRENCY, equity_minor=EQUITY_MINOR):
        self.currency = currency
        self.equity_minor = equity_minor
        self.now_s = 0
        self.positions: dict[str, dict] = {}
        self.carried: dict[str, dict] = {g: dict(risk_minor=0, margin_minor=0) for g in GROUPS}
        self.ledger: list[dict] = []
        self.refusals: list[dict] = []
        self.over_cap: list[str] = []
        self.counts = dict(marks=0, deposits_applied=0, deposits_refused=0,
                           currency_refused=0, withdrawals_applied=0, withdrawals_refused=0,
                           candidates=0, fits=0, refused=0, per_position_refusals=0,
                           aggregate_refusals=0, margin_refusals=0, correlated_refusals=0,
                           floored=0, closed=0, newly_over_cap=0, unknown_symbols=0,
                           carried=0, released=0, carry_refused=0)

    # --- derived facts ----------------------------------------------------------------------------
    @property
    def position_risk_minor(self) -> int:
        return sum(p['risk_minor'] for p in self.positions.values())

    @property
    def carried_risk_minor(self) -> int:
        return sum(c['risk_minor'] for c in self.carried.values())

    @property
    def existing_risk_minor(self) -> int:
        """Everything already at risk: this fixture's positions plus carried account-level risk."""
        return self.position_risk_minor + self.carried_risk_minor

    @property
    def used_margin_minor(self) -> int:
        return (sum(p['margin_minor'] for p in self.positions.values())
                + sum(c['margin_minor'] for c in self.carried.values()))

    def group_risk_minor(self, group: str) -> int:
        return (sum(p['risk_minor'] for symbol, p in self.positions.items()
                    if GROUP_OF[symbol] == group)
                + self.carried[group]['risk_minor'])

    def cap_minor(self, percent: int) -> tuple[int, int]:
        """The cap as a cross-product pair, so a fractional budget is never rounded to a unit."""
        return self.equity_minor * percent, 100

    def free_risk_minor(self) -> int:
        """How much single-entry risk is left before the aggregate cap, or zero."""
        budget = self.equity_minor * AGGREGATE_RISK_PERCENT // 100
        return max(0, budget - self.existing_risk_minor)

    # --- observation ------------------------------------------------------------------------------
    def observe(self, event) -> str:
        """Accept an `Event` envelope or the bare fact it carries, and nothing else."""
        data = event.data if isinstance(event, Event) else event
        if not hasattr(data, 'at_s'):
            raise InvalidCheckpoint('Not a micro-account sizing observation.')
        at_s = data.at_s
        if not whole(at_s, 0):
            raise InvalidCheckpoint('Every observation needs a whole non-negative second.')
        if isinstance(event, Event):
            # The envelope second is part of the supplied row, so it must agree with the fact's.
            if not whole(event.at_s, 0):
                raise InvalidCheckpoint('Every observation needs a whole non-negative second.')
            if event.at_s != at_s:
                raise InvalidCheckpoint('An envelope must carry the same second as its fact.')
        if at_s < self.now_s:
            raise InvalidCheckpoint('The fixture sizing clock never runs backwards.')
        # Resolve the handler before the clock moves, so an unrecognised fact cannot advance time.
        handlers = {Mark: (self._mark, ()), Deposit: (self._deposit, ()),
                    Withdrawal: (self._withdrawal, ()), Open: (self._open, ()),
                    Close: (self._close, ()), Carried: (self._carry, (1,)),
                    Released: (self._carry, (-1,))}
        if type(data) not in handlers:
            raise InvalidCheckpoint('Not a micro-account sizing observation.')
        handler, extra = handlers[type(data)]
        self.now_s = at_s
        return handler(data, *extra)

    def _mark(self, d: Mark) -> str:
        if not whole(d.equity_minor, 1):
            return 'mark_invalid'
        self.counts['marks'] += 1
        self.equity_minor = d.equity_minor
        self._recheck_over_cap()
        return 'mark_applied'

    def _deposit(self, d: Deposit) -> str:
        """A deposit in another currency is refused, not converted: this fixture has no FX."""
        if d.currency not in CURRENCIES:
            self.counts['deposits_refused'] += 1
            return 'deposit_currency_unknown'
        if d.currency != self.currency:
            self.counts['deposits_refused'] += 1
            self.counts['currency_refused'] += 1
            self.refusals.append(dict(at_s=d.at_s, reason='deposit_currency_not_converted',
                                      currency=d.currency, minor=d.minor))
            return 'deposit_currency_not_converted'
        if not whole(d.minor, 1):
            self.counts['deposits_refused'] += 1
            return 'deposit_amount_invalid'
        self.counts['deposits_applied'] += 1
        self.equity_minor += d.minor
        self.ledger.append(dict(at_s=d.at_s, kind='deposit', minor=d.minor,
                                equity_minor=self.equity_minor))
        self._recheck_over_cap()
        return 'deposit_applied'

    def _withdrawal(self, d: Withdrawal) -> str:
        if not whole(d.minor, 1):
            self.counts['withdrawals_refused'] += 1
            return 'withdrawal_amount_invalid'
        if self.equity_minor - d.minor <= 0:
            self.counts['withdrawals_refused'] += 1
            self.refusals.append(dict(at_s=d.at_s, reason='withdrawal_would_empty_the_account',
                                      minor=d.minor, equity_minor=self.equity_minor))
            return 'withdrawal_would_empty_the_account'
        self.counts['withdrawals_applied'] += 1
        self.equity_minor -= d.minor
        self.ledger.append(dict(at_s=d.at_s, kind='withdrawal', minor=-d.minor,
                                equity_minor=self.equity_minor))
        self._recheck_over_cap()
        return 'withdrawal_applied'

    def _recheck_over_cap(self) -> None:
        """An equity change can put an open position over its cap. Report it; never close it.

        There is no send path here, so the honest answer is a named breach in the review rather
        than an implied close, an implied re-size or an implied margin call.
        """
        over = sorted(symbol for symbol, p in self.positions.items()
                      if p['risk_minor'] * 100 > self.equity_minor * NEW_RISK_PERCENT)
        newly = [symbol for symbol in over if symbol not in self.over_cap]
        if newly:
            self.counts['newly_over_cap'] += len(newly)
        self.over_cap = over

    def _open(self, d: Open) -> str:
        """Judge one explicitly valued candidate. The reducer never searches for a size.

        A shape problem keeps its own outcome name and is not counted as a candidate; a rule
        problem is always `candidate_refused` with the list of caps or grid rules it breached, so
        `fits + refused == candidates` holds for every week.
        """
        if d.symbol not in SYMBOLS:
            self.counts['unknown_symbols'] += 1
            return 'symbol_unknown'
        grid = GRIDS[d.symbol]
        if not whole(d.wanted_e6, 1):
            return 'invalid_requested_volume'
        if not (whole(d.new_loss_minor, 1) and whole(d.margin_minor, 1)):
            return 'invalid_candidate_costs'
        self.counts['candidates'] += 1
        if d.wanted_e6 < grid['min_e6']:
            self._refuse(d, ('below_minimum_volume',), None)
            return 'candidate_refused'
        if d.wanted_e6 > grid['max_e6']:
            self._refuse(d, ('above_maximum_volume',), None)
            return 'candidate_refused'
        candidate_e6 = floor_volume(d.wanted_e6, grid)
        if candidate_e6 != d.wanted_e6:
            self.counts['floored'] += 1
        if d.symbol in self.positions:
            self._refuse(d, ('symbol_already_open',), candidate_e6)
            return 'candidate_refused'
        reasons = self.cap_reasons(d.symbol, d.new_loss_minor, d.margin_minor)
        if reasons:
            self._refuse(d, reasons, candidate_e6)
            return 'candidate_refused'
        self.positions[d.symbol] = dict(symbol=d.symbol, volume_e6=candidate_e6,
                                        risk_minor=d.new_loss_minor, margin_minor=d.margin_minor,
                                        at_s=d.at_s, group=GROUP_OF[d.symbol])
        self.counts['fits'] += 1
        self._recheck_over_cap()
        return 'candidate_fits'

    def cap_reasons(self, symbol: str, new_loss_minor: int, margin_minor: int) -> tuple[str, ...]:
        """Every cap that this candidate would breach, as names, using cross-products only."""
        equity = self.equity_minor
        checks = (
            (new_loss_minor, equity * NEW_RISK_PERCENT, 'per_position_limit'),
            (self.existing_risk_minor + new_loss_minor, equity * AGGREGATE_RISK_PERCENT,
             'aggregate_risk_limit'),
            (self.used_margin_minor + margin_minor, equity * PROJECTED_MARGIN_PERCENT,
             'projected_margin_limit'),
            (self.group_risk_minor(GROUP_OF[symbol]) + new_loss_minor,
             equity * CORRELATED_RISK_PERCENT, 'correlated_risk_limit'),
        )
        return tuple(code for amount, budget, code in checks if amount * 100 > budget)

    def _refuse(self, d: Open, reasons: tuple[str, ...], candidate_e6: int | None) -> None:
        for reason in reasons:
            key = {'per_position_limit': 'per_position_refusals',
                   'aggregate_risk_limit': 'aggregate_refusals',
                   'projected_margin_limit': 'margin_refusals',
                   'correlated_risk_limit': 'correlated_refusals'}.get(reason)
            if key:
                self.counts[key] += 1
        self.counts['refused'] += 1
        self.refusals.append(dict(at_s=d.at_s, symbol=d.symbol, wanted_e6=d.wanted_e6,
                                  candidate_e6=candidate_e6, reasons=list(reasons),
                                  new_loss_minor=d.new_loss_minor, margin_minor=d.margin_minor,
                                  equity_minor=self.equity_minor,
                                  existing_risk_minor=self.existing_risk_minor,
                                  used_margin_minor=self.used_margin_minor))

    def _close(self, d: Close) -> str:
        if d.symbol not in SYMBOLS:
            self.counts['unknown_symbols'] += 1
            return 'symbol_unknown'
        if d.symbol not in self.positions:
            return 'close_without_position'
        closed = self.positions.pop(d.symbol)
        self.counts['closed'] += 1
        self.ledger.append(dict(at_s=d.at_s, kind='close', symbol=d.symbol,
                                volume_e6=closed['volume_e6'], risk_minor=closed['risk_minor'],
                                equity_minor=self.equity_minor))
        self._recheck_over_cap()
        return 'position_closed'

    def _carry(self, d, sign: int) -> str:
        """Add or release account-level risk this fixture did not open."""
        if d.group not in GROUPS:
            return 'carry_group_unknown'
        if not (whole(d.risk_minor, 0) and whole(d.margin_minor, 0)):
            return 'carry_amount_invalid'
        bucket = self.carried[d.group]
        if sign < 0 and (bucket['risk_minor'] < d.risk_minor
                         or bucket['margin_minor'] < d.margin_minor):
            self.counts['carry_refused'] += 1
            return 'release_without_carry'
        bucket['risk_minor'] += sign * d.risk_minor
        bucket['margin_minor'] += sign * d.margin_minor
        self.counts['carried' if sign > 0 else 'released'] += 1
        self.ledger.append(dict(at_s=d.at_s, kind='carried' if sign > 0 else 'released',
                                group=d.group, risk_minor=sign * d.risk_minor,
                                margin_minor=sign * d.margin_minor,
                                equity_minor=self.equity_minor))
        self._recheck_over_cap()
        return 'carry_applied' if sign > 0 else 'carry_released'

    # --- review -------------------------------------------------------------------------------------
    def review(self, *, fault: bool = False) -> dict:
        equity = 0 if fault else self.equity_minor
        return dict(at_s=self.now_s, currency=self.currency, equity_minor=equity,
                    existing_risk_minor=self.existing_risk_minor,
                    used_margin_minor=self.used_margin_minor,
                    free_risk_minor=0 if fault else self.free_risk_minor(),
                    caps=dict(per_position_minor=equity * NEW_RISK_PERCENT // 100,
                              aggregate_minor=equity * AGGREGATE_RISK_PERCENT // 100,
                              projected_margin_minor=equity * PROJECTED_MARGIN_PERCENT // 100,
                              correlated_minor=equity * CORRELATED_RISK_PERCENT // 100,
                              per_position_percent=NEW_RISK_PERCENT,
                              aggregate_percent=AGGREGATE_RISK_PERCENT,
                              projected_margin_percent=PROJECTED_MARGIN_PERCENT,
                              correlated_percent=CORRELATED_RISK_PERCENT),
                    positions=[dict(p) for symbol, p in sorted(self.positions.items())],
                    carried={g: dict(c) for g, c in sorted(self.carried.items())},
                    position_risk_minor=self.position_risk_minor,
                    carried_risk_minor=self.carried_risk_minor,
                    over_cap=list(self.over_cap),
                    grids={symbol: dict(GRIDS[symbol]) for symbol in SYMBOLS},
                    groups={name: list(members) for name, members in CORRELATION_GROUPS.items()},
                    ledger=list(self.ledger), refusals=list(self.refusals),
                    counts=dict(self.counts),
                    status='blocked' if fault or equity <= 0 else 'sizing_review_ready_no_send_path')
