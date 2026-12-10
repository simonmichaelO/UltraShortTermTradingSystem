"""The supplied micro-account sizing week: $10 equity, four caps, and every boundary walked twice.

Every amount below is a whole number of cents in one account currency, and every candidate cost is
supplied rather than derived: this builder never prices an instrument, converts a currency, places a
stop or re-scales a cost. Nothing here is broker evidence.
"""

from EA.Tests.OfflineMicroAccountSizing import sizing as S
from EA.Tests.OfflineMicroAccountSizing.sizing import (
    ACCOUNT_CURRENCY, EQUITY_MINOR, Event, GRIDS, LOT_E6, SYMBOLS,
)

TITLE = 'Offline micro-account sizing: one synthetic $10 week'
SUBTITLE = ('A $10.00 account against the $1 single-entry, $4 aggregate, $7 projected-margin and $3 '
            'correlated boundaries: volumes round down or are refused, an unsafe minimum lot is '
            'never rounded up, a deposit in another currency is refused rather than converted, and '
            'risk added while another symbol still holds a position is judged against the whole '
            'book. Refusals only: no terminal, no broker, no order and no send path exists here.')
OPENED_AT_S = 1000


class Week:
    """Builds the supplied observation rows and the section map for the review file."""

    def __init__(self):
        self.rows: list[dict] = [dict(
            name='anchor',
            data=dict(currency=ACCOUNT_CURRENCY, equity_minor=EQUITY_MINOR, symbols=list(SYMBOLS),
                      grids={k: dict(v) for k, v in GRIDS.items()}, lot_e6=LOT_E6,
                      caps=dict(per_position_percent=S.NEW_RISK_PERCENT,
                                aggregate_percent=S.AGGREGATE_RISK_PERCENT,
                                projected_margin_percent=S.PROJECTED_MARGIN_PERCENT,
                                correlated_percent=S.CORRELATED_RISK_PERCENT),
                      groups={k: list(v) for k, v in S.CORRELATION_GROUPS.items()},
                      opened_at_s=OPENED_AT_S))]
        self.sections: list[dict] = []
        self.at = OPENED_AT_S
        self.book = S.SizingBook()

    def section(self, title: str, note: str) -> None:
        if self.sections:
            self.sections[-1]['last'] = len(self.rows) - 1
        # `rows` holds the anchor plus the observations so far, so its length is the number of the
        # observation this section will start with, and the last one already written is one less.
        self.sections.append(dict(title=title, note=note, first=len(self.rows),
                                  last=len(self.rows) - 1))

    def observe(self, row_name, /, **data) -> str:
        self.at += 1
        self.rows.append(dict(name=row_name, data=dict(at_s=self.at, **data)))
        return self.book.observe(Event(self.at, row_event(row_name, self.rows[-1]['data'])))

    def mark(self, equity_minor):
        return self.observe('mark', equity_minor=equity_minor)

    def deposit(self, currency, minor):
        return self.observe('deposit', currency=currency, minor=minor)

    def withdraw(self, minor):
        return self.observe('withdrawal', minor=minor)

    def carry(self, group, risk_minor, margin_minor=0):
        return self.observe('carried', group=group, risk_minor=risk_minor, margin_minor=margin_minor)

    def release(self, group, risk_minor, margin_minor=0):
        return self.observe('released', group=group, risk_minor=risk_minor,
                            margin_minor=margin_minor)

    def close(self, symbol):
        return self.observe('close', symbol=symbol)

    def open(self, symbol, /, wanted_e6, loss, margin):
        return self.observe('open', symbol=symbol, wanted_e6=wanted_e6, new_loss_minor=loss,
                            margin_minor=margin)


def build(week: 'Week | None' = None) -> list[dict]:
    """Build the supplied rows. `week` is filled in place so its section map can be reused."""
    w = Week() if week is None else week

    w.section('1 A $10.00 account and its single-entry and margin boundaries',
              'Equity is a supplied whole number of cents, so the caps are exact: $1.00 of '
              'single-entry risk, $4.00 aggregate, $7.00 projected margin and $3.00 for one '
              'correlation group. Each boundary is walked from one cent below, to exactly at, to one '
              'cent above, and the comparison is a cross-product so a fractional budget is never '
              'rounded to a whole cent.')
    w.mark(1000)
    w.open('FXGOLD', 10_000, loss=99, margin=100)
    w.close('FXGOLD')
    w.open('FXGOLD', 10_000, loss=100, margin=100)
    w.close('FXGOLD')
    w.open('FXGOLD', 10_000, loss=101, margin=100)
    w.open('FXGOLD', 10_000, loss=100, margin=699)
    w.close('FXGOLD')
    w.open('FXGOLD', 10_000, loss=100, margin=700)
    w.close('FXGOLD')
    w.open('FXGOLD', 10_000, loss=100, margin=701)
    w.open('FXGOLD', 10_000, loss=0, margin=100)

    w.section('2 The aggregate boundary needs risk this fixture did not open',
              'Three supported symbols at a 10% single-entry cap can only ever reach 30% of equity, '
              'so the 40% aggregate cap is structurally out of reach from positions alone. It is '
              'reached here with carried account-level risk: exposure already on the account that '
              'this fixture did not open and may never close. Carried risk counts against the '
              'aggregate, the margin cap and its own correlation group.')
    w.carry('none', 300)
    w.open('BTCUSD', 1_000, loss=100, margin=1)
    w.close('BTCUSD')
    w.carry('none', 1)
    w.open('BTCUSD', 1_000, loss=100, margin=1)
    w.release('none', 301)
    w.carry('none', 0, 600)
    w.open('BTCUSD', 1_000, loss=100, margin=100)
    w.close('BTCUSD')
    w.open('BTCUSD', 1_000, loss=100, margin=101)
    w.release('none', 0, 600)

    w.section('3 Round down or reject: never round up, never clamp',
              'A wanted volume floors to the grid step and the floor is what every cap is then '
              'judged against. A volume below the grid minimum is refused rather than raised to it, '
              'a volume above the ceiling is refused rather than clamped, and a minimum lot is not '
              'safe just because it is the minimum: gold at 0.01 lots still breaches the $1.00 cap '
              'when the supplied loss is larger. A zero cost is refused as a shape problem rather '
              'than treated as a free position.')
    w.open('BTCUSD', 999, loss=10, margin=10)
    w.open('BTCUSD', 1_000, loss=10, margin=10)
    w.close('BTCUSD')
    w.open('ETHUSD', 10_500, loss=10, margin=10)
    w.close('ETHUSD')
    w.open('ETHUSD', 9_999, loss=10, margin=10)
    w.open('FXGOLD', 19_999, loss=10, margin=10)
    w.close('FXGOLD')
    w.open('FXGOLD', 1_000_001, loss=10, margin=10)
    w.open('FXGOLD', 10_000, loss=1_000, margin=10)
    w.open('XAUUSD', 10_000, loss=10, margin=10)
    w.open('BTCUSD', 1_000, loss=10, margin=0)

    w.section('4 Adding risk while another symbol still holds a position',
              'Each new candidate is judged against the whole book, not on its own: the aggregate '
              'of every open position plus carried risk, the projected margin of all of them, and '
              'the correlation group of the symbol being added. Closing one symbol frees exactly '
              'its own risk and margin and nothing else, and a second position on a symbol that is '
              'already open is refused instead of being added to.')
    w.open('FXGOLD', 10_000, loss=100, margin=100)
    w.open('BTCUSD', 1_000, loss=100, margin=100)
    w.open('ETHUSD', 10_000, loss=100, margin=100)
    w.open('ETHUSD', 10_000, loss=100, margin=100)
    w.carry('none', 100)
    w.close('BTCUSD')
    w.open('BTCUSD', 1_000, loss=100, margin=100)
    w.close('ETHUSD')
    w.carry('crypto', 200)
    w.open('ETHUSD', 10_000, loss=100, margin=100)
    w.close('FXGOLD')
    w.release('crypto', 200)

    w.section('5 A deposit in another currency, and a withdrawal that moves every cap',
              'There is no FX in this fixture, so a deposit in any other currency is refused, named '
              'and counted rather than converted at a guessed rate. A withdrawal that would empty '
              'the account is refused. An applied deposit raises equity and therefore every cap, and '
              'a later withdrawal lowers them again: an open position that is now over its cap is '
              'reported by name and is never closed, re-sized or margin-called by this fixture, '
              'because it has no send path.')
    w.deposit('EUR', 5_000)
    w.deposit('NGN', 100_000)
    w.deposit('BTC', 1)
    w.deposit('USD', 0)
    w.deposit('XYZ', 100)
    w.withdraw(1_000)
    w.deposit('USD', 1_000)
    w.open('FXGOLD', 10_000, loss=200, margin=200)
    w.withdraw(1_000)
    w.open('ETHUSD', 10_000, loss=200, margin=200)
    w.close('FXGOLD')
    w.deposit('USD', 400)

    w.section('6 An equity mark moves every cap, and malformed rows are refused by name',
              'Equity is re-read as a supplied mark and all four caps move with it: at $15.00 the '
              'single-entry cap is $1.50, so a candidate at exactly $1.50 fits while $1.51 does not. '
              'A zero or negative mark, an unknown correlation group, a negative carried amount, a '
              'release with nothing carried, a zero withdrawal, a zero or negative volume and a '
              'close with no position are each refused under their own name and change nothing. The week ends with one position open at exactly '
              'the single-entry cap, $1.00 of carried risk this fixture did not open, and nothing '
              'sent.')
    w.mark(1_500)
    w.mark(0)
    w.mark(-5)
    w.close('BTCUSD')
    w.open('BTCUSD', 1_000, loss=150, margin=150)
    w.open('ETHUSD', 10_000, loss=150, margin=150)
    w.open('FXGOLD', 10_000, loss=151, margin=150)
    w.open('FXGOLD', 10_000, loss=150, margin=150)
    w.close('BTCUSD')
    w.close('ETHUSD')
    w.close('BTCUSD')
    w.release('metals', 10)
    w.carry('bogus', 10, 10)
    w.carry('none', -5, 0)
    w.withdraw(0)
    w.open('BTCUSD', 0, loss=10, margin=10)
    w.open('BTCUSD', -1_000, loss=10, margin=10)
    if w.sections:
        w.sections[-1]['last'] = len(w.rows) - 1
    return w.rows


def row_event(name: str, data: dict):
    """Type one supplied row. The journal validates shapes; this only constructs."""
    at = data['at_s']
    if name == 'mark':
        return S.Mark(at, data['equity_minor'])
    if name == 'deposit':
        return S.Deposit(at, data['currency'], data['minor'])
    if name == 'withdrawal':
        return S.Withdrawal(at, data['minor'])
    if name == 'carried':
        return S.Carried(at, data['group'], data['risk_minor'], data['margin_minor'])
    if name == 'released':
        return S.Released(at, data['group'], data['risk_minor'], data['margin_minor'])
    if name == 'close':
        return S.Close(at, data['symbol'])
    return S.Open(at, data['symbol'], data['wanted_e6'], data['new_loss_minor'],
                  data['margin_minor'])


def rows() -> list[dict]:
    return build()


def frames() -> list[dict]:
    """One rendered snapshot per supplied observation, replayed in order."""
    events = build()
    assert events
    book = S.SizingBook()
    out = []
    for index, row in enumerate(events[1:], start=1):
        outcome = book.observe(Event(row['data']['at_s'], row_event(row['name'], row['data'])))
        view = book.review()
        refusal = book.refusals[-1] if book.refusals and row['name'] == 'open' and \
            outcome == 'candidate_refused' else None
        out.append(dict(index=index, at_s=row['data']['at_s'], name=row['name'],
                        outcome=outcome, summary=summary(row), refusal=refusal,
                        facts=dict(row['data']),
                        currency=view['currency'], equity_minor=view['equity_minor'],
                        caps=view['caps'], existing_risk_minor=view['existing_risk_minor'],
                        position_risk_minor=view['position_risk_minor'],
                        carried_risk_minor=view['carried_risk_minor'],
                        used_margin_minor=view['used_margin_minor'],
                        free_risk_minor=view['free_risk_minor'],
                        positions=view['positions'], carried=view['carried'],
                        over_cap=view['over_cap'], counts=view['counts'], status=view['status']))
    return out


LABELS = {
    'mark': lambda d: 'equity mark ' + cents(d['equity_minor']),
    'deposit': lambda d: 'deposit ' + cents(d['minor']) + ' in ' + d['currency'],
    'withdrawal': lambda d: 'withdrawal ' + cents(d['minor']),
    'carried': lambda d: 'carried ' + d['group'] + ' risk ' + cents(d['risk_minor'])
                         + (', margin ' + cents(d['margin_minor']) if d['margin_minor'] else ''),
    'released': lambda d: 'released ' + d['group'] + ' risk ' + cents(d['risk_minor'])
                          + (', margin ' + cents(d['margin_minor']) if d['margin_minor'] else ''),
    'close': lambda d: 'close ' + LABELS_SYMBOL(d['symbol']),
    'open': lambda d: 'candidate ' + LABELS_SYMBOL(d['symbol']) + ' '
                      + lots(d['wanted_e6']) + ' at risk ' + cents(d['new_loss_minor'])
                      + ', margin ' + cents(d['margin_minor']),
}
NAMES = {'FXGOLD': 'gold', 'BTCUSD': 'bitcoin', 'ETHUSD': 'ether', 'XAUUSD': 'XAUUSD'}

# Every outcome the reducer can name, as the words the review file shows. The codes stay in the
# reducer and the journal; nothing rendered to a reader repeats a snake_case outcome verbatim.
OUTCOMES = {
    'candidate_fits': ('Candidate fits every cap',
                       'The floored volume and both supplied costs clear the single-entry, '
                       'aggregate, projected-margin and correlated caps, so one position is booked.'),
    'candidate_refused': ('Candidate refused',
                          'At least one named cap or grid rule is breached, so nothing is booked.'),
    'position_closed': ('Position closed', 'The named symbol was open and is now gone.'),
    'close_without_position': ('No position to close',
                               'The symbol is supported but nothing was open on it, so the close '
                               'changes nothing.'),
    'symbol_unknown': ('Symbol outside the fixture scope',
                       'Only the three supported symbols are judged; anything else is refused by '
                       'name before any cap is looked at.'),
    'invalid_requested_volume': ('Requested volume is not a whole number',
                                 'A volume must be a positive whole number of millionths of a lot.'),
    'invalid_candidate_costs': ('Supplied costs are not whole positive numbers',
                                'A loss and a projected margin must each be a positive whole '
                                'number of minor units; zero is refused rather than treated as a '
                                'free position.'),
    'mark_applied': ('Equity mark applied', 'Equity was re-read and all four caps moved with it.'),
    'mark_invalid': ('Equity mark refused',
                     'Equity must stay a positive whole number of minor units, so a zero or '
                     'negative mark is refused and the previous equity stands.'),
    'deposit_applied': ('Deposit applied', 'A deposit in the account currency raised equity.'),
    'deposit_currency_not_converted': ('Deposit in another currency refused',
                                       'This fixture has no FX, so a deposit outside the account '
                                       'currency is named and counted rather than converted at a '
                                       'guessed rate.'),
    'deposit_currency_unknown': ('Deposit currency unknown',
                                 'The currency is not one the fixture names at all.'),
    'deposit_amount_invalid': ('Deposit amount invalid',
                               'A deposit must be a positive whole number of minor units.'),
    'withdrawal_applied': ('Withdrawal applied',
                           'A withdrawal lowered equity and therefore every cap.'),
    'withdrawal_amount_invalid': ('Withdrawal amount invalid',
                                  'A withdrawal must be a positive whole number of minor units.'),
    'withdrawal_would_empty_the_account': ('Withdrawal would empty the account',
                                           'Equity must stay positive, so the withdrawal is '
                                           'refused and the previous equity stands.'),
    'carry_applied': ('Carried risk added',
                      'Account-level risk this fixture did not open counts against the aggregate '
                      'cap, the margin cap and its own correlation group.'),
    'carry_released': ('Carried risk released', 'The named bucket gave back exactly what it held.'),
    'carry_group_unknown': ('Correlation group unknown',
                            'A carried amount must name one of the fixture groups.'),
    'carry_amount_invalid': ('Carried amount invalid',
                             'A carried risk and margin must each be a non-negative whole number '
                             'of minor units.'),
    'release_without_carry': ('Nothing carried to release',
                              'A release larger than what the bucket holds is refused rather than '
                              'allowed to go negative.'),
}
REASONS = {
    'per_position_limit': ('Single-entry risk', 'New risk on one position against its cap.'),
    'aggregate_risk_limit': ('Aggregate risk',
                             'Every open position plus carried risk against the whole-book cap.'),
    'projected_margin_limit': ('Projected margin',
                               'Used margin plus this candidate against the projected-margin cap.'),
    'correlated_risk_limit': ('Correlated group risk',
                              'This symbol\'s correlation group plus the candidate against the '
                              'group sub-limit.'),
    'below_minimum_volume': ('Below the minimum volume',
                             'Refused rather than raised to the minimum: a smaller step is not '
                             'assumed to exist.'),
    'above_maximum_volume': ('Above the maximum volume',
                             'Refused rather than clamped down to the ceiling.'),
    'symbol_already_open': ('Symbol already open',
                            'One position per supported symbol; a second is refused instead of '
                            'being added to the first.'),
}
STATUSES = {
    'sizing_review_ready_no_send_path': ('Sizing review ready — no send path',
                                         'The week was replayed and reviewed. Nothing here connects '
                                         'to a terminal, prices an instrument, converts a currency '
                                         'or places an order.'),
    'blocked': ('Blocked by a fault injection',
                'A dependency fault empties equity and every cap, so no candidate can fit.'),
}



def LABELS_SYMBOL(symbol: str) -> str:
    return NAMES.get(symbol, symbol)


def cents(minor) -> str:
    """Render a whole number of cents, or the raw value when it is not one."""
    if type(minor) is not int:
        return str(minor)
    return '$' + ('-' if minor < 0 else '') + f'{abs(minor) // 100}.{abs(minor) % 100:02d}'


def lots(volume_e6) -> str:
    if type(volume_e6) is not int:
        return str(volume_e6)
    return f'{volume_e6 / 1_000_000:.4f}'.rstrip('0').rstrip('.') + ' lots'


def summary(row: dict) -> str:
    return LABELS[row['name']](row['data'])


def payload() -> dict:
    week = Week()
    events = build(week)
    book = week.book                      # `build` already replayed every row through it.
    view = book.review()
    return dict(title=TITLE, subtitle=SUBTITLE, view=view, frames=frames(),
                sections=week.sections, events=events[1:], anchor=events[0]['data'],
                refusals=book.refusals, ledger=view['ledger'], symbols=list(SYMBOLS),
                grids={k: dict(v) for k, v in GRIDS.items()},
                groups={k: list(v) for k, v in S.CORRELATION_GROUPS.items()},
                outcomes={k: list(v) for k, v in OUTCOMES.items()},
                reasons={k: list(v) for k, v in REASONS.items()},
                statuses={k: list(v) for k, v in STATUSES.items()},
                caps=view['caps'], currency=ACCOUNT_CURRENCY, lot_e6=LOT_E6)
