"""The synthetic residual-scope week (D-044): the last twelve checklist items in one walk.

One fictional account walked from an unmeasured clock, through a master switch, an authorised
restart, a reconciliation, outstanding pendings, a lost acknowledgement, an unreachable broker, an
unprotected position, a partial close judged against a supplied size grid, a trailing allowance that
freezes, and a hedge leg unwound on its own. Every number below is fiction; the reducer derives the
skew, the arming, the residual, the high-water and every refusal from them and nothing else.
"""

from dataclasses import asdict

from EA.Tests.OfflineResidualScope.residual import (
    EVIDENCE_OUTCOMES, ENTRY_REASONS, LOT_E6, MODES, OUTCOMES, PENDING_KINDS, PENDING_OUTCOMES,
    REASONS, REFUSAL_OUTCOMES, SILENT_OUTCOMES, SKEW_MAX_S, STATUSES, STATUS_READY, SYMBOLS,
    TRAIL_ALLOWANCE, Ack, Authorise, ClockPair, Entry, Event, HedgeUnwind, Mode, PartialClose,
    Pending, PendingOutcome, Position, Reach, Reconcile, ResidualBook, Restart, Stop, SymbolSize,
    Trail,
)

ROW_NAMES = {
    'clock': 'clock pair', 'mode': 'master switch', 'authorise': 'authorisation',
    'restart': 'restart', 'reconcile': 'reconciliation', 'pending': 'pending intent',
    'pending_outcome': 'pending outcome', 'ack': 'acknowledgement', 'reach': 'reachability',
    'position': 'position', 'stop': 'stop', 'partial': 'partial close', 'trail': 'trailing',
    'hedge': 'hedge unwind', 'size': 'size grid', 'entry': 'entry question',
}

DAY_ZERO_S = 0
OPENED_AT_S = 3_000_100

# The three size grids the fixture observes. A minimum must be a whole number of its own steps.
GOLD = dict(min_e6=10_000, step_e6=10_000, max_e6=500_000_000)
BITCOIN = dict(min_e6=1_000, step_e6=1_000, max_e6=200_000_000)
ETHER = dict(min_e6=10_000, step_e6=5_000, max_e6=100_000_000)


class Week:
    """Collects journal rows in order and refuses to run the fixture clock backwards."""

    def __init__(self) -> None:
        self.rows: list[dict] = []
        self.sections: list[dict] = []
        self.at = 0

    def section(self, title: str, note: str) -> None:
        if self.sections:
            self.sections[-1]['last'] = len(self.rows) - 1
        self.sections.append(dict(title=title, note=note, first=len(self.rows),
                                  last=len(self.rows) - 1))

    def observe(self, name: str, data, /) -> None:
        at = data.at_s
        assert at > self.at, f'the fixture clock never runs backwards: {at} after {self.at}'
        self.at = at
        self.rows.append(dict(name=name, data=asdict(data)))


def _week() -> Week:
    w = Week()
    at = OPENED_AT_S

    # --- 1: a clock, a master switch and an authorisation, with nothing armed --------------------
    w.section('A clock, a master switch and an authorisation, with nothing armed yet',
              'The skew is measured from a paired local and server second and is inclusive at its '
              'own edge, so two seconds is sound and three is not. An unsound clock disarms the '
              'week. Off outranks paper: a later paper reading is recorded and refused, and only an '
              'authorised restart clears the switch — to unproved, never straight back to paper.')
    w.observe('entry', Entry(at, 'FXGOLD', 'buy', 10_000, 5)); at += 1
    w.observe('clock', ClockPair(at, at, at + 3)); at += 1
    w.observe('entry', Entry(at, 'FXGOLD', 'buy', 10_000, 5)); at += 1
    w.observe('clock', ClockPair(at, at, at - 3)); at += 1
    w.observe('clock', ClockPair(at, at, at + SKEW_MAX_S)); at += 1
    w.observe('clock', ClockPair(at, at, at - SKEW_MAX_S)); at += 1
    w.observe('clock', ClockPair(at, -1, 0)); at += 1
    w.observe('mode', Mode(at, 'live')); at += 1
    w.observe('mode', Mode(at, 'paper')); at += 1
    w.observe('entry', Entry(at, 'FXGOLD', 'buy', 10_000, 5)); at += 1
    w.observe('mode', Mode(at, 'off')); at += 1
    w.observe('entry', Entry(at, 'FXGOLD', 'buy', 10_000, 5)); at += 1
    w.observe('mode', Mode(at, 'paper')); at += 1
    w.observe('mode', Mode(at, '')); at += 1
    w.observe('authorise', Authorise(at, 'restart', True)); at += 1
    w.observe('authorise', Authorise(at, 'nope', True)); at += 1

    # --- 2: an authorised restart, and reconciliation as the only path back ----------------------
    w.section('An authorised restart, and reconciliation as the only path back to armed',
              'An authorised restart is recorded and still disarms: it creates a new arming context, '
              'spends the reachability and reconciliation proofs and leaves the master switch '
              'unproved. An unauthorised restart disarms without creating anything. Reconciliation '
              'is the only fact that can re-arm, and it must agree with the book rather than '
              'overwrite it.')
    w.observe('restart', Restart(at, 'planned', True)); at += 1
    w.observe('restart', Restart(at, 'crash', False)); at += 1
    w.observe('restart', Restart(at, 'weekend', True)); at += 1
    w.observe('mode', Mode(at, 'paper')); at += 1
    w.observe('reach', Reach(at, 'reachable')); at += 1
    w.observe('reconcile', Reconcile(at, 1, 0, 99)); at += 1
    w.observe('reconcile', Reconcile(at, -1, 0, 0)); at += 1
    w.observe('reconcile', Reconcile(at, 0, 0, 0)); at += 1
    w.observe('entry', Entry(at, 'FXGOLD', 'buy', 10_000, 5)); at += 1
    w.observe('authorise', Authorise(at, 'restart', False)); at += 1
    w.observe('restart', Restart(at, 'operator', True)); at += 1

    # --- 3: the size grid every volume and residual is judged against -----------------------------
    w.section('The size grid every volume and residual is judged against',
              'A minimum, a step and a maximum are observed per symbol and remembered. A re-read '
              'that disagrees is recorded and refused, and the first observed grid stands. Every '
              'entry volume is then judged below, at and above the minimum, above the maximum and '
              'off the step, each under its own name.')
    w.observe('mode', Mode(at, 'paper')); at += 1
    w.observe('reach', Reach(at, 'reachable')); at += 1
    w.observe('reconcile', Reconcile(at, 0, 0, 0)); at += 1
    w.observe('size', SymbolSize(at, 'FXGOLD', GOLD['min_e6'], GOLD['step_e6'], GOLD['max_e6'])); at += 1
    w.observe('size', SymbolSize(at, 'FXGOLD', 20_000, 10_000, 500_000_000)); at += 1
    w.observe('size', SymbolSize(at, 'BTCUSD', BITCOIN['min_e6'], BITCOIN['step_e6'],
                                 BITCOIN['max_e6'])); at += 1
    w.observe('size', SymbolSize(at, 'ETHUSD', ETHER['min_e6'], ETHER['step_e6'],
                                 ETHER['max_e6'])); at += 1
    w.observe('size', SymbolSize(at, 'ETHUSD', 10_000, 3_000, 100_000_000)); at += 1
    w.observe('entry', Entry(at, 'FXGOLD', 'buy', 5_000, 5)); at += 1
    w.observe('entry', Entry(at, 'FXGOLD', 'buy', 600_000_000, 5)); at += 1
    w.observe('entry', Entry(at, 'FXGOLD', 'buy', 15_000, 5)); at += 1
    w.observe('entry', Entry(at, 'NOPE', 'buy', 10_000, 5)); at += 1
    w.observe('entry', Entry(at, 'FXGOLD', 'buy', 10_000, 5)); at += 1

    # --- 4: outstanding pendings, their four outcomes and a lost acknowledgement ------------------
    w.section('Outstanding pendings, their four outcomes and a lost acknowledgement',
              'One outstanding pending per symbol blocks a second intent on that symbol and nothing '
              'else. A lost outcome leaves the pending outstanding rather than assuming a fill, and '
              'a lost acknowledgement leaves its request unresolved. A fill becomes a position with '
              'no stop, so it starts unprotected. An unreachable broker turns entries off and leaves '
              'management on.')
    w.observe('pending', Pending(at, 901, 'FXGOLD', 'buy', 10_000, 200_000, 'limit')); at += 1
    w.observe('pending', Pending(at, 901, 'FXGOLD', 'buy', 10_000, 200_000, 'limit')); at += 1
    w.observe('pending', Pending(at, 0, 'FXGOLD', 'buy', 10_000, 200_000, 'limit')); at += 1
    w.observe('pending', Pending(at, 902, 'BTCUSD', 'sell', 2_000, 300_000, 'stop')); at += 1
    w.observe('entry', Entry(at, 'FXGOLD', 'buy', 10_000, 5)); at += 1
    w.observe('pending_outcome', PendingOutcome(at, 901, 'lost')); at += 1
    w.observe('entry', Entry(at, 'FXGOLD', 'buy', 10_000, 5)); at += 1
    w.observe('pending_outcome', PendingOutcome(at, 901, 'filled')); at += 1
    w.observe('entry', Entry(at, 'FXGOLD', 'buy', 10_000, 5)); at += 1
    w.observe('pending_outcome', PendingOutcome(at, 902, 'expired')); at += 1
    w.observe('pending', Pending(at, 903, 'ETHUSD', 'buy', 10_000, 400_000, 'limit')); at += 1
    w.observe('pending_outcome', PendingOutcome(at, 903, 'cancelled')); at += 1
    w.observe('pending_outcome', PendingOutcome(at, 903, 'filled')); at += 1
    w.observe('pending_outcome', PendingOutcome(at, 901, 'sideways')); at += 1
    w.observe('ack', Ack(at, 7001, 'lost')); at += 1
    w.observe('ack', Ack(at, 7001, 'received')); at += 1
    w.observe('ack', Ack(at, 7001, 'duplicate')); at += 1
    w.observe('ack', Ack(at, 7002, 'received')); at += 1
    w.observe('ack', Ack(at, 0, 'received')); at += 1
    w.observe('reach', Reach(at, 'unreachable')); at += 1
    w.observe('entry', Entry(at, 'FXGOLD', 'buy', 10_000, 5)); at += 1
    w.observe('stop', Stop(at, 901, 199_000)); at += 1
    w.observe('reach', Reach(at, 'sideways')); at += 1
    w.observe('reach', Reach(at, 'reachable')); at += 1

    # --- 5: positions without a stop, and a stop that may only tighten ----------------------------
    w.section('Positions without a stop, and a stop that may only tighten',
              'A position registered without a stop is recorded exactly as supplied and vetoes every '
              'new entry until a stop is proved; it is never given an invented one. A stop may only '
              'tighten, so a wider stop and a stop on the wrong side of the entry are both refused '
              'and the previous stop stands.')
    w.observe('position', Position(at, 910, 'BTCUSD', 'sell', 2_000, 300_000, None)); at += 1
    w.observe('position', Position(at, 911, 'NOPE', 'buy', 10_000, 100, None)); at += 1
    w.observe('position', Position(at, 0, 'BTCUSD', 'buy', 1_000, 100, None)); at += 1
    w.observe('position', Position(at, 910, 'BTCUSD', 'buy', 1_000, 100, None)); at += 1
    w.observe('entry', Entry(at, 'ETHUSD', 'buy', 10_000, 5)); at += 1
    w.observe('stop', Stop(at, 910, 301_000)); at += 1
    w.observe('stop', Stop(at, 910, 302_000)); at += 1
    w.observe('stop', Stop(at, 910, 299_000)); at += 1
    w.observe('stop', Stop(at, 910, 300_500)); at += 1
    w.observe('stop', Stop(at, 999, 300_000)); at += 1
    w.observe('stop', Stop(at, 910, -1)); at += 1
    w.observe('entry', Entry(at, 'ETHUSD', 'buy', 10_000, 5)); at += 1
    w.observe('position', Position(at, 912, 'ETHUSD', 'buy', 20_000, 400_000, 399_000)); at += 1

    # --- 6: residuals, a frozen trail and a hedge leg unwound on its own --------------------------
    w.section('Residuals on the grid, a trailing allowance that freezes, and a hedge leg unwound '
              'alone',
              'A planned residual below the observed minimum is refused rather than rounded up, '
              'snapped or force-closed, and one off the step is refused rather than rounded to the '
              'nearest step. The confirmed high-water never regresses — not even once the trailing '
              'allowance is spent and the rule freezes instead of suggesting. Under the '
              'hedging-mode restriction one leg is unwound against its own ticket and volume, and a '
              'non-zero credit that would net it against the opposite leg is refused.')
    w.observe('partial', PartialClose(at, 912, 5_000, 10, 250)); at += 1
    w.observe('partial', PartialClose(at, 912, 10_000, 10, 500)); at += 1
    w.observe('partial', PartialClose(at, 912, 3_000, 10, 100)); at += 1
    w.observe('partial', PartialClose(at, 910, 3_000, 5, 100)); at += 1
    w.observe('partial', PartialClose(at, 0, 1_000, 0, 0)); at += 1
    w.observe('trail', Trail(at, 910, 302_000, 301_000)); at += 1
    w.observe('trail', Trail(at, 910, 303_000, 302_500)); at += 1
    w.observe('trail', Trail(at, 910, 304_000, 303_500)); at += 1
    w.observe('trail', Trail(at, 910, 301_000, 300_000)); at += 1
    w.observe('trail', Trail(at, 910, 305_000, 306_000)); at += 1
    w.observe('trail', Trail(at, 911, 305_000, 304_000)); at += 1
    w.observe('trail', Trail(at, 910, -1, 0)); at += 1
    w.observe('trail', Trail(at, 901, 201_000, 200_500)); at += 1
    w.observe('trail', Trail(at, 901, 201_000, 200_800)); at += 1
    w.observe('trail', Trail(at, 901, 202_000, 201_500)); at += 1
    w.observe('partial', PartialClose(at, 912, 15_000, 10, 750)); at += 1
    w.observe('partial', PartialClose(at, 912, 1_000, 0, 0)); at += 1
    w.observe('position', Position(at, 920, 'BTCUSD', 'buy', 5_000, 298_000, 297_000)); at += 1
    w.observe('position', Position(at, 921, 'BTCUSD', 'sell', 5_000, 302_000, 303_000)); at += 1
    w.observe('hedge', HedgeUnwind(at, 921, 5_000, 400)); at += 1
    w.observe('hedge', HedgeUnwind(at, 921, 6_000, 0)); at += 1
    w.observe('hedge', HedgeUnwind(at, 0, 1_000, 0)); at += 1
    w.observe('hedge', HedgeUnwind(at, 921, 5_000, 0)); at += 1
    w.observe('hedge', HedgeUnwind(at, 921, 1_000, 0)); at += 1
    w.observe('hedge', HedgeUnwind(at, 920, 1_000, -1)); at += 1
    w.observe('hedge', HedgeUnwind(at, 920, 5_000, 0)); at += 1
    w.observe('reconcile', Reconcile(at, 2, 0, 1_811)); at += 1
    w.observe('entry', Entry(at, 'BTCUSD', 'sell', 2_000, 5)); at += 1
    w.sections[-1]['last'] = len(w.rows) - 1
    return w


_WEEK = None


def build() -> list[dict]:
    """The journal rows of the week, in order, with the anchor row supplied by the journal."""
    return list(_week().rows)


def sections() -> list[dict]:
    """The six parts of the week, with one-based inclusive frame numbers the page can use as-is."""
    return [dict(title=s['title'], note=s['note'], first=s['first'] + 1, last=s['last'] + 1)
            for s in _week().sections]


POSITION_COLUMNS = ('ticket', 'symbol', 'side', 'volume_e6', 'entry_minor', 'sl_minor',
                    'high_water_minor', 'suggestions', 'frozen')
COUNTER_ORDER = tuple(ResidualBook().counts)


def position_row(row: dict) -> list:
    return [row[column] for column in POSITION_COLUMNS]


def frame_view(view: dict) -> dict:
    """The review this frame was rendered from, in fixed column order and never cumulative."""
    return dict(at_s=view['at_s'], skew=view['skew_s'], sound=view['clock_sound'],
                mode=view['mode'], armed=1 if view['armed'] else 0,
                context=view['arming_context'], reconciled=view['reconciled'],
                reachable=view['reachable'],
                authorized='|'.join(view['authorized_scopes']),
                unprotected='|'.join(str(t) for t in view['unprotected']),
                outstanding='|'.join(str(t) for t in view['outstanding']),
                unresolved='|'.join(str(t) for t in view['unresolved']),
                realized=view['realized_minor'], costs=view['costs_paid'],
                positions=len(view['positions']), evidence_n=len(view['evidence']),
                refusals_n=len(view['refusals']))


def money(cents) -> str:
    """Render whole cents as a signed dollar figure, and refuse anything else."""
    if type(cents) is not int or isinstance(cents, bool):
        return repr(cents)
    sign = '\u2212' if cents < 0 else ''
    absolute = abs(cents)
    return f'{sign}${absolute // 100}.{absolute % 100:02d}'


def summary(name: str, outcome: str, facts: dict) -> str:
    """The one-line human summary the timeline and the jump list show for one supplied fact."""
    head = ROW_NAMES[name]
    ticket = facts.get('ticket')
    if ticket is not None:
        head = f'{head} {ticket}'
    symbol = facts.get('symbol')
    if type(symbol) is str and symbol:
        head = f'{head} {symbol}'
    return head + ' · ' + OUTCOMES[outcome][0].lower()


def frames() -> list[dict]:
    """Replay the week, capturing the judgement before and the review after every supplied fact."""
    book = ResidualBook()
    out = []
    for index, row in enumerate(_week().rows, start=1):
        event = Event(row['data']['at_s'], row_event(row['name'], row['data']))
        judgement = None
        if row['name'] == 'entry':
            judgement = book.entry_reasons(_entry_fact(row['data']))
        outcome = book.observe(event)
        view = book.review()
        out.append(dict(index=index, name=row['name'], at_s=row['data']['at_s'],
                        facts=row['data'], outcome=outcome, summary=summary(
                            row['name'], outcome, row['data']),
                        judgement=[r['code'] for r in (judgement or [])],
                        reasons=[r['subject'] for r in (judgement or [])],
                        status=view['status'], view=frame_view(view),
                        positions=[position_row(p) for p in view['positions']],
                        counts=dict(view['counts'])))
    return out


def _entry_fact(data: dict) -> Entry:
    return Entry(data['at_s'], data['symbol'], data['side'], data['volume_e6'], data['cost_minor'])


def row_event(name: str, d: dict):
    """Build the reducer fact one journal row names, from exactly the stored shape."""
    kinds = {
        'clock': lambda: ClockPair(d['at_s'], d['local_s'], d['server_s']),
        'mode': lambda: Mode(d['at_s'], d['mode']),
        'authorise': lambda: Authorise(d['at_s'], d['scope'], d['authorised']),
        'restart': lambda: Restart(d['at_s'], d['reason'], d['authorised']),
        'reconcile': lambda: Reconcile(d['at_s'], d['positions_n'], d['pendings_n'],
                                       d['ticket_sum']),
        'pending': lambda: Pending(d['at_s'], d['ticket'], d['symbol'], d['side'], d['volume_e6'],
                                   d['price_minor'], d['kind']),
        'pending_outcome': lambda: PendingOutcome(d['at_s'], d['ticket'], d['outcome']),
        'ack': lambda: Ack(d['at_s'], d['request_id'], d['state']),
        'reach': lambda: Reach(d['at_s'], d['state']),
        'position': lambda: Position(d['at_s'], d['ticket'], d['symbol'], d['side'],
                                     d['volume_e6'], d['entry_minor'], d['sl_minor']),
        'stop': lambda: Stop(d['at_s'], d['ticket'], d['sl_minor']),
        'partial': lambda: PartialClose(d['at_s'], d['ticket'], d['volume_e6'], d['cost_minor'],
                                        d['realized_minor']),
        'trail': lambda: Trail(d['at_s'], d['ticket'], d['high_water_minor'],
                               d['suggestion_minor']),
        'hedge': lambda: HedgeUnwind(d['at_s'], d['ticket'], d['volume_e6'], d['credit_minor']),
        'size': lambda: SymbolSize(d['at_s'], d['symbol'], d['min_e6'], d['step_e6'], d['max_e6']),
        'entry': lambda: _entry_fact(d),
    }
    if name not in kinds:
        raise ValueError(f'Not a residual-scope row: {name!r}')
    return kinds[name]()


def final() -> dict:
    """The end state of the week, replayed from the fixture rows alone."""
    book = ResidualBook()
    for row in _week().rows:
        book.observe(Event(row['data']['at_s'], row_event(row['name'], row['data'])))
    return book.review()


def payload() -> dict:
    """Everything the standalone page renders, in one JSON blob with sorted keys."""
    week = _week()
    book = ResidualBook()
    frames_out = frames()
    view = book.review()
    for row in week.rows:
        book.observe(Event(row['data']['at_s'], row_event(row['name'], row['data'])))
    view = book.review()
    return dict(
        symbols=list(SYMBOLS), modes=list(MODES), pending_kinds=list(PENDING_KINDS),
        pending_outcomes=list(PENDING_OUTCOMES), skew_max_s=SKEW_MAX_S,
        trail_allowance=TRAIL_ALLOWANCE, lot_e6=LOT_E6,
        reason_order=list(ENTRY_REASONS), opened_at_s=OPENED_AT_S, day_zero_s=DAY_ZERO_S,
        outcomes={k: list(v) for k, v in OUTCOMES.items()},
        reasons=dict(REASONS), statuses={k: list(v) for k, v in STATUSES.items()},
        refusal_outcomes=sorted(REFUSAL_OUTCOMES), evidence_outcomes=sorted(EVIDENCE_OUTCOMES),
        silent_outcomes=sorted(SILENT_OUTCOMES),
        position_columns=list(POSITION_COLUMNS), counter_order=list(COUNTER_ORDER),
        sections=sections(), frames=frames_out,
        evidence=view['evidence'], refusals=view['refusals'], counts=view['counts'],
        sizes={s: dict(view['sizes'][s]) for s in view['sizes']},
        status=view['status'], status_ready=STATUS_READY,
    )
