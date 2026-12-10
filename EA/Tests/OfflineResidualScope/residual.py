"""A synthetic residual-scope reducer: the twelve remaining checklist items in one running book.

This models the last offline-modelable items of the Stage 1/4/5/7 checklists as refusals over
supplied fictional facts, in one reducer rather than twelve: a measured clock skew that can make the
clock unsound, the master-switch precedence that keeps `off` above `paper`, an explicitly authorised
restart that creates a new arming context, reconciliation as the only path back to armed, an
outstanding pending that blocks a second intent on its own symbol, a lost acknowledgement that
leaves a request unresolved rather than assumed filled, a broker that is unreachable for entries but
never for management, a position without a stop that vetoes every new entry, a partial close whose
planned residual must clear the supplied minimum and step grid, trailing that never regresses its
high-water and freezes once its allowance is spent, a hedge-leg unwind under the hedging-mode
restriction that can never net one leg's locked profit against the other, and the per-symbol minimum
and step sizes the residual grid is judged against.

Nothing here connects to a terminal, reads a broker, prices an instrument, converts a currency,
places an order or sends anything. Every skew, mode, ticket, stop, residual, suggestion, ack and
size is supplied fiction.
"""

from dataclasses import dataclass

from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, whole

LOT_E6 = 1_000_000
DAY_S = 86_400

SYMBOLS = ('FXGOLD', 'BTCUSD', 'ETHUSD')
SIDES = ('buy', 'sell')
PENDING_KINDS = ('limit', 'stop')
PENDING_OUTCOMES = ('filled', 'expired', 'cancelled', 'lost')
ACK_STATES = ('received', 'lost', 'duplicate')
REACH_STATES = ('reachable', 'unreachable')
# A restart is only ever recorded under one of these names. Any other reason is malformed, is
# counted and records nothing, so an unnamed restart cannot create an arming context.
RESTART_REASONS = ('planned', 'crash', 'weekend')
# The scopes an authorisation may name. `restart` is the only one that can re-open an arming
# context; `entry_test` and `unwind` are recorded and never widen what this slice may do.
AUTHORISATION_SCOPES = ('restart', 'entry_test', 'unwind')

# The measured skew between a local and a server second, inclusive at its own edge. Beyond it the
# clock is unsound and the week is disarmed, because a stale or skewed clock cannot date a latch.
SKEW_MAX_S = 2
# The master switch. `off` outranks `paper`: a paper reading never lifts an off, and only an
# explicit authorisation can. There is no `live` in this slice at all.
MODES = ('off', 'paper')
# Trailing may suggest this many times per ticket. Once the allowance is spent the rule freezes and
# stops suggesting rather than sending anything further.
TRAIL_ALLOWANCE = 2

STATUS_READY = 'residual_review_ready_no_send_path'
STATUS_BLOCKED = 'blocked'

# One fixed order, so an entry question always gets exactly one answer and the first reason wins.
ENTRY_REASONS = ('no_clock', 'clock_unsound', 'mode_off', 'broker_unreachable', 'not_armed',
                 'unprotected_position', 'outstanding_pending', 'size_unknown', 'below_minimum',
                 'above_maximum', 'not_on_step')

OUTCOMES = {
    'clock_pair_measured': (
        'The clock skew is measured from a pair',
        'A paired local and server second is the only fact that can prove the skew. The skew is '
        'measured from the pair, never copied from an advertised figure.'),
    'clock_skew_unsound': (
        'The measured skew is beyond tolerance',
        'A skew outside the tolerance makes the clock unsound and disarms the week, because a '
        'skewed clock cannot date a latch or a day roll.'),
    'clock_invalid': (
        'The clock reading is malformed',
        'A fractional second, a non-number or a missing half of the pair proves nothing. It is '
        'counted and discarded, and it records no refusal.'),
    'mode_off_applied': (
        'The master switch is off',
        'Off outranks every other mode. It is applied and remembered, and nothing below it can '
        'lift it without an explicit authorisation.'),
    'mode_paper_applied': (
        'The mode is paper',
        'Paper is the only mode in which an entry question may be evaluated at all. It never '
        'becomes live: this slice has no live mode.'),
    'mode_refused_by_off': (
        'A paper reading cannot lift an off',
        'Precedence is not a vote: once the master switch is off, a later paper reading is recorded '
        'and refused, and the switch stays off.'),
    'mode_live_refused': (
        'A live mode was requested and refused',
        'There is no live mode in this slice. The request is recorded and refused under its own '
        'name, and it arms nothing.'),
    'mode_invalid': (
        'The mode reading is malformed',
        'A blank or unknown mode proves nothing. It is counted and discarded, and it records no '
        'refusal.'),
    'authorisation_granted': (
        'An explicit authorisation is granted',
        'Authorisation is its own fact, scoped and remembered. It is never inferred from a mode, a '
        'restart or a reconciliation.'),
    'authorisation_withdrawn': (
        'The authorisation is withdrawn',
        'A withdrawal clears the authorisation immediately and leaves everything else exactly as '
        'it was.'),
    'authorisation_invalid': (
        'The authorisation reading is malformed',
        'An unknown scope or a non-boolean grant proves nothing. It is counted and discarded.'),
    'restart_authorised': (
        'An authorised restart creates a new arming context',
        'The restart is authorised, so it is recorded — and it still disarms. A new arming context '
        'spends the previous arming, reconciliation and reachability proofs, and it leaves the '
        'master switch unproved rather than resuming a paper declaration.'),
    'restart_unauthorised': (
        'An unauthorised restart disarms the week',
        'A restart nobody authorised is recorded and refused. It disarms, creates no new context '
        'and re-arms nothing.'),
    'restart_invalid': (
        'The restart reading is malformed',
        'A blank reason or a non-boolean authorisation proves nothing. It is counted and '
        'discarded.'),
    'reconcile_agreed': (
        'The reconciliation agrees with the book',
        'Reconciliation is the only path back to armed: the supplied position count, pending count '
        'and ticket sum must equal the book\'s own, and the mode, clock and reachability must all '
        'still hold.'),
    'reconcile_disputed': (
        'The reconciliation disagrees with the book',
        'A disputed reconciliation is recorded and refused, and it leaves the week disarmed. It '
        'never overwrites the book with the supplied figures.'),
    'reconcile_invalid': (
        'The reconciliation reading is malformed',
        'A negative count or a non-number proves nothing. It is counted and discarded.'),
    'pending_registered': (
        'An outstanding pending is registered',
        'A pending intent is registered against its own ticket and symbol, and it blocks a second '
        'intent on that symbol until it is resolved.'),
    'pending_refused_duplicate': (
        'A second pending on the same symbol is refused',
        'One outstanding pending per symbol. The duplicate is recorded and refused, and it '
        'registers nothing.'),
    'pending_invalid': (
        'The pending reading is malformed',
        'An unknown symbol, an unknown kind, a non-positive ticket or a bad volume proves '
        'nothing. It is counted and discarded.'),
    'pending_filled': (
        'The pending is filled and becomes a position',
        'A fill converts the pending into a position carrying the pending\'s own side, volume and '
        'price — and no stop, so the position starts unprotected.'),
    'pending_expired': (
        'The pending expired',
        'An expiry removes the pending and books nothing. It is not a fill and it is not a '
        'cancellation.'),
    'pending_cancelled': (
        'The pending was cancelled',
        'A cancellation removes the pending and books nothing.'),
    'pending_lost': (
        'The pending outcome was lost',
        'A lost outcome leaves the pending outstanding. It is never assumed filled, expired or '
        'cancelled, because an unknown outcome is not an answer.'),
    'pending_outcome_unknown_ticket': (
        'The outcome names a ticket that is not outstanding',
        'A resolved or never-registered ticket cannot be resolved again. The outcome is recorded '
        'and refused.'),
    'pending_outcome_invalid': (
        'The pending outcome is malformed',
        'An unknown outcome word or a non-positive ticket proves nothing. It is counted and '
        'discarded.'),
    'ack_received': (
        'The acknowledgement is received',
        'A received ack resolves its request exactly once, and the request is remembered as '
        'resolved.'),
    'ack_lost': (
        'The acknowledgement was lost',
        'A lost ack leaves the request unresolved. It is never treated as a fill, a rejection or a '
        'success, and it can only be settled by a later reconciliation.'),
    'ack_duplicate': (
        'The acknowledgement is a duplicate',
        'A duplicate ack is recorded and refused, and it changes nothing: the request keeps the '
        'state its first ack gave it.'),
    'ack_invalid': (
        'The acknowledgement is malformed',
        'An unknown state or a non-positive request proves nothing. It is counted and discarded.'),
    'broker_reachable': (
        'The broker is reachable',
        'Reachability is its own fact. It is never inferred from a successful ack or a filled '
        'pending.'),
    'broker_unreachable': (
        'The broker is unreachable',
        'Unreachable turns entries off and leaves management on: an existing position may still be '
        'stopped, partially closed or unwound, and nothing is assumed to fill.'),
    'reachability_invalid': (
        'The reachability reading is malformed',
        'An unknown state proves nothing. It is counted and discarded.'),
    'position_registered': (
        'A position is registered with its stop',
        'A registered position carries its own ticket, symbol, side, volume, entry and stop.'),
    'position_unprotected': (
        'A position is registered without a stop',
        'An unprotected position is registered exactly as supplied and counted separately. It '
        'vetoes every new entry until a stop is proved, and it is never given an invented one.'),
    'position_refused_unknown_symbol': (
        'The position names a symbol outside the binding set',
        'A name outside the binding set is refused as a name, not registered as a position.'),
    'position_invalid': (
        'The position reading is malformed',
        'A non-positive ticket or volume, or a negative entry, proves nothing. It is counted and '
        'discarded.'),
    'protection_added': (
        'A stop protects the position',
        'The stop is proved against the position\'s own entry and side, and the position stops '
        'vetoing new entries.'),
    'protection_refused_wider': (
        'A wider stop is refused',
        'A stop may only tighten. A wider stop, or one on the wrong side of the entry, is recorded '
        'and refused, and the previous stop stands.'),
    'protection_refused_unknown_ticket': (
        'The stop names a ticket that is not open',
        'A stop for a closed or never-registered ticket is recorded and refused.'),
    'protection_invalid': (
        'The stop reading is malformed',
        'A non-positive ticket or a negative stop proves nothing. It is counted and discarded.'),
    'partial_close_applied': (
        'A partial close leaves a residual on the grid',
        'The residual clears the symbol\'s supplied minimum and sits on its step, so it is retained '
        'as its own exposure and the closed volume books its realised figure.'),
    'partial_close_full': (
        'The close takes the whole position',
        'A full close removes the position, books its realised figure and pays the supplied cost. '
        'There is no residual to judge.'),
    'partial_close_refused_below_minimum': (
        'The planned residual is below the minimum',
        'A planned below-minimum remainder is refused rather than rounded up, snapped to the '
        'minimum or force-closed. The position keeps its whole volume.'),
    'partial_close_refused_off_step': (
        'The planned residual is off the step grid',
        'A residual that does not sit on the symbol\'s step is refused. Nothing is rounded to the '
        'nearest step.'),
    'partial_close_refused_unknown_ticket': (
        'The close names a ticket that is not open',
        'A close for a closed or never-registered ticket is recorded and refused.'),
    'partial_close_invalid': (
        'The partial-close reading is malformed',
        'A non-positive ticket, a non-positive volume or a negative cost proves nothing. It is '
        'counted and discarded.'),
    'trail_high_water_raised': (
        'The confirmed high-water is raised',
        'A higher high-water is adopted, and the confirmed high-water never regresses afterwards.'),
    'trail_suggested': (
        'A trailing suggestion is derived inside its allowance',
        'A suggestion is only ever a price. It becomes a proposal that still needs separate '
        'verification to move the confirmed stop, and locked profit is never a credit.'),
    'trail_refused_regression': (
        'A lower high-water is refused',
        'The confirmed high-water never regresses. A lower reading is recorded and refused, and the '
        'previous high-water stands.'),
    'trail_refused_above_high_water': (
        'A suggestion above the high-water is refused',
        'A suggestion may never exceed the high-water it was derived from. It is recorded and '
        'refused, and it spends no allowance.'),
    'trail_frozen': (
        'The trailing allowance is spent, so the rule freezes',
        'Once the allowance is spent the rule stops suggesting rather than sending. Every later '
        'reading is recorded and refused, and the high-water still never regresses.'),
    'trail_refused_unknown_ticket': (
        'The trailing reading names a ticket that is not open',
        'A suggestion for a closed or never-registered ticket is recorded and refused.'),
    'trail_invalid': (
        'The trailing reading is malformed',
        'A non-positive ticket or a negative price proves nothing. It is counted and discarded.'),
    'hedge_leg_unwound': (
        'One hedge leg is unwound on its own',
        'The leg is unwound against its own ticket and volume, and the opposite leg keeps its own '
        'locked profit, its own risk and its own stop.'),
    'hedge_unwind_refused_netting': (
        'An unwind that would net the other leg is refused',
        'Under the hedging-mode restriction one leg\'s locked profit is never credited against the '
        'other\'s risk. A non-zero credit is recorded and refused, and neither leg moves.'),
    'hedge_unwind_refused_oversized': (
        'An unwind larger than the leg is refused',
        'A leg can only be unwound up to its own volume. The oversized unwind is recorded and '
        'refused.'),
    'hedge_unwind_refused_unknown_ticket': (
        'The unwind names a ticket that is not open',
        'An unwind for a closed or never-registered ticket is recorded and refused.'),
    'hedge_unwind_invalid': (
        'The unwind reading is malformed',
        'A non-positive ticket or volume, or a negative credit, proves nothing. It is counted and '
        'discarded.'),
    'size_observed': (
        'The symbol size grid is observed',
        'A minimum, step and maximum are observed for one symbol and remembered. They are the grid '
        'every residual and entry volume is judged against.'),
    'size_disputed': (
        'A re-read size grid disagrees with the observed one',
        'A disputed grid is recorded and refused, and the first observed grid stands. A brochure '
        'figure never silently replaces an observed one.'),
    'size_invalid': (
        'The size reading is malformed',
        'A non-positive minimum, step or maximum, a minimum above the maximum, an unknown symbol or '
        'a minimum that is not a whole number of steps proves nothing. It is counted and '
        'discarded.'),
    'entry_evaluated': (
        'The entry question may be evaluated',
        'Every gate holds, so the hypothetical intent may be evaluated. Evaluated is not sent: this '
        'slice has no send path at all.'),
    'entry_invalid': (
        'The entry reading is malformed',
        'An unknown symbol or side, a bad volume or a negative cost proves nothing. It is counted '
        'and discarded.'),
}
for _code in ENTRY_REASONS:
    OUTCOMES[f'entry_refused_{_code}'] = (
        f'The entry question is refused: {_code.replace("_", " ")}',
        'One fixed order decides the answer, so the first reason that holds is the only reason '
        'reported and nothing after it is ever reached.')

REASONS = {
    'clock_unsound': 'The measured clock skew is beyond tolerance',
    'mode_off': 'The master switch outranks this mode',
    'not_authorised': 'Nobody authorised this action',
    'reconcile_disputed': 'The reconciliation disagrees with the book',
    'outstanding_pending': 'A pending intent is still outstanding',
    'ack_lost': 'The acknowledgement was lost',
    'ack_duplicate': 'The acknowledgement is a duplicate',
    'broker_unreachable': 'The broker is unreachable',
    'unknown_ticket': 'The ticket is not open',
    'unknown_symbol': 'The symbol is outside the binding set',
    'wider_stop': 'A stop may only tighten',
    'below_minimum_residual': 'The planned residual is below the minimum',
    'off_step_residual': 'The planned residual is off the step grid',
    'high_water_regression': 'The confirmed high-water never regresses',
    'above_high_water': 'A suggestion may not exceed the high-water',
    'trail_frozen': 'The trailing allowance is spent',
    'netting_refused': 'One leg may not net against the other',
    'oversized_unwind': 'An unwind may not exceed its own leg',
    'size_disputed': 'A re-read size grid disagrees',
    'no_clock': 'No clock skew has been measured',
    'not_armed': 'The week is not armed',
    'unprotected_position': 'A position has no proved stop',
    'size_unknown': 'No size grid has been observed',
    'below_minimum': 'The volume is below the observed minimum',
    'above_maximum': 'The volume is above the observed maximum',
    'not_on_step': 'The volume is not on the observed step',
}
STATUSES = {
    STATUS_READY: ('Review ready', 'Every gate holds and the book may be reviewed. There is still '
                                   'no send path.'),
    STATUS_BLOCKED: ('Blocked', 'A gate does not hold, so the derived answers are withheld rather '
                                'than shown stale.'),
}
# Outcomes that append a row to the refusal ledger. Everything else either appends to the evidence
# ledger or records nothing at all, and the fixture tests assert which of the three each one does.
REFUSAL_OUTCOMES = frozenset((
    'clock_skew_unsound', 'mode_refused_by_off', 'mode_live_refused', 'authorisation_withdrawn',
    'restart_unauthorised', 'reconcile_disputed', 'pending_refused_duplicate', 'pending_lost',
    'pending_outcome_unknown_ticket', 'ack_lost', 'ack_duplicate', 'broker_unreachable',
    'position_refused_unknown_symbol', 'protection_refused_wider',
    'protection_refused_unknown_ticket', 'partial_close_refused_below_minimum',
    'partial_close_refused_off_step', 'partial_close_refused_unknown_ticket',
    'trail_refused_regression', 'trail_refused_above_high_water', 'trail_frozen',
    'trail_refused_unknown_ticket', 'hedge_unwind_refused_netting',
    'hedge_unwind_refused_oversized', 'hedge_unwind_refused_unknown_ticket', 'size_disputed',
)) | frozenset(f'entry_refused_{code}' for code in ENTRY_REASONS)
# Outcomes that record nothing at all: a malformed reading is counted and discarded.
SILENT_OUTCOMES = frozenset(k for k in OUTCOMES if k.endswith('_invalid'))
EVIDENCE_OUTCOMES = frozenset(OUTCOMES) - REFUSAL_OUTCOMES - SILENT_OUTCOMES


def _named(value, allowed) -> bool:
    return type(value) is str and value in allowed


def _counts() -> dict:
    return dict(
        clocks=0, clocks_measured=0, clocks_unsound=0, clocks_invalid=0,
        modes=0, modes_off=0, modes_paper=0, modes_refused_by_off=0, modes_live_refused=0,
        modes_invalid=0,
        authorisations=0, authorisations_granted=0, authorisations_withdrawn=0,
        authorisations_invalid=0,
        restarts=0, restarts_authorised=0, restarts_unauthorised=0, restarts_invalid=0,
        reconciles=0, reconciles_agreed=0, reconciles_disputed=0, reconciles_invalid=0,
        pendings=0, pendings_registered=0, pendings_duplicate=0, pendings_invalid=0,
        pending_outcomes=0, pending_outcomes_filled=0, pending_outcomes_expired=0,
        pending_outcomes_cancelled=0, pending_outcomes_lost=0,
        pending_outcomes_unknown_ticket=0, pending_outcomes_invalid=0,
        acks=0, acks_received=0, acks_lost=0, acks_duplicate=0, acks_invalid=0,
        reachabilities=0, reachabilities_up=0, reachabilities_down=0, reachabilities_invalid=0,
        positions=0, positions_registered=0, positions_unprotected=0,
        positions_unknown_symbol=0, positions_invalid=0,
        stops=0, stops_added=0, stops_refused_wider=0, stops_unknown_ticket=0, stops_invalid=0,
        partials=0, partials_applied=0, partials_full=0, partials_below_minimum=0,
        partials_off_step=0, partials_unknown_ticket=0, partials_invalid=0,
        trails=0, trails_raised=0, trails_suggested=0, trails_regression=0,
        trails_above_high_water=0, trails_frozen=0, trails_unknown_ticket=0, trails_invalid=0,
        hedges=0, hedges_unwound=0, hedges_netting_refused=0, hedges_oversized=0,
        hedges_unknown_ticket=0, hedges_invalid=0,
        sizes=0, sizes_observed=0, sizes_disputed=0, sizes_invalid=0,
        entries=0, entries_evaluated=0, entries_refused=0, entries_invalid=0,
    )


@dataclass(frozen=True, slots=True)
class Event:
    at_s: int
    data: object


@dataclass(frozen=True, slots=True)
class ClockPair:
    at_s: int
    local_s: int
    server_s: int


@dataclass(frozen=True, slots=True)
class Mode:
    at_s: int
    mode: str


@dataclass(frozen=True, slots=True)
class Authorise:
    at_s: int
    scope: str
    authorised: bool


@dataclass(frozen=True, slots=True)
class Restart:
    at_s: int
    reason: str
    authorised: bool


@dataclass(frozen=True, slots=True)
class Reconcile:
    at_s: int
    positions_n: int
    pendings_n: int
    ticket_sum: int


@dataclass(frozen=True, slots=True)
class Pending:
    at_s: int
    ticket: int
    symbol: str
    side: str
    volume_e6: int
    price_minor: int
    kind: str


@dataclass(frozen=True, slots=True)
class PendingOutcome:
    at_s: int
    ticket: int
    outcome: str


@dataclass(frozen=True, slots=True)
class Ack:
    at_s: int
    request_id: int
    state: str


@dataclass(frozen=True, slots=True)
class Reach:
    at_s: int
    state: str


@dataclass(frozen=True, slots=True)
class Position:
    at_s: int
    ticket: int
    symbol: str
    side: str
    volume_e6: int
    entry_minor: int
    sl_minor: object


@dataclass(frozen=True, slots=True)
class Stop:
    at_s: int
    ticket: int
    sl_minor: int


@dataclass(frozen=True, slots=True)
class PartialClose:
    at_s: int
    ticket: int
    volume_e6: int
    cost_minor: int
    realized_minor: int


@dataclass(frozen=True, slots=True)
class Trail:
    at_s: int
    ticket: int
    high_water_minor: int
    suggestion_minor: int


@dataclass(frozen=True, slots=True)
class HedgeUnwind:
    at_s: int
    ticket: int
    volume_e6: int
    credit_minor: int


@dataclass(frozen=True, slots=True)
class SymbolSize:
    at_s: int
    symbol: str
    min_e6: int
    step_e6: int
    max_e6: int


@dataclass(frozen=True, slots=True)
class Entry:
    at_s: int
    symbol: str
    side: str
    volume_e6: int
    cost_minor: int


class ResidualBook:
    """One running book over supplied fictional facts. It answers, it never sends."""

    def __init__(self) -> None:
        self.now_s = 0
        self.skew_s = None
        self.clock_sound = None
        self.mode = 'unproved'
        self.authorised_scopes = set()
        self.armed = False
        self.arming_context = 0
        self.reconciled = None
        self.reachable = None
        self.pendings = {}
        self.acks = {}
        self.positions = {}
        self.trails = {}
        self.sizes = {}
        self.realized_minor = 0
        self.costs_paid = 0
        self.counts = _counts()
        self.evidence = []
        self.refusals = []

    # --- derived answers ------------------------------------------------------------------------
    @property
    def unprotected(self) -> list:
        """Every open ticket with no proved stop, in ticket order."""
        return sorted(t for t, p in self.positions.items() if p['sl_minor'] is None)

    @property
    def outstanding_symbols(self) -> set:
        return {p['symbol'] for p in self.pendings.values()}

    @property
    def unresolved_requests(self) -> list:
        return sorted(r for r, state in self.acks.items() if state == 'lost')

    def frozen_tickets(self) -> list:
        return sorted(t for t, s in self.trails.items() if s['suggestions'] >= TRAIL_ALLOWANCE)

    def entry_reasons(self, d: Entry) -> list:
        """Every reason this entry question cannot be evaluated, in one fixed order."""
        reasons = []
        shaped = (_named(d.symbol, SYMBOLS) and _named(d.side, SIDES)
                  and whole(d.volume_e6, 1) and whole(d.cost_minor, 0))
        if not shaped:
            return reasons
        if self.skew_s is None:
            reasons.append(dict(code='no_clock', subject='no clock skew has been measured'))
        elif self.clock_sound is False:
            reasons.append(dict(code='clock_unsound',
                                subject=f'the measured skew is {self.skew_s} seconds'))
        if self.mode != 'paper':
            subject = ('the master switch is off' if self.mode == 'off'
                       else 'no mode has been proved')
            reasons.append(dict(code='mode_off', subject=subject))
        if self.reachable is not True:
            subject = ('the broker is unreachable' if self.reachable is False
                       else 'reachability has not been proved')
            reasons.append(dict(code='broker_unreachable', subject=subject))
        if not self.armed:
            reasons.append(dict(code='not_armed',
                                subject=f'arming context {self.arming_context} is not armed'))
        if self.unprotected:
            reasons.append(dict(code='unprotected_position',
                                subject=f'ticket {self.unprotected[0]} has no proved stop'))
        if shaped and d.symbol in self.outstanding_symbols:
            reasons.append(dict(code='outstanding_pending',
                                subject=f'{d.symbol} has an outstanding pending'))
        grid = self.sizes.get(d.symbol) if shaped else None
        if shaped and grid is None:
            reasons.append(dict(code='size_unknown', subject=f'no size grid for {d.symbol}'))
        if grid is not None:
            if d.volume_e6 < grid['min_e6']:
                reasons.append(dict(code='below_minimum',
                                    subject=f'{d.volume_e6} is below the minimum {grid["min_e6"]}'))
            if d.volume_e6 > grid['max_e6']:
                reasons.append(dict(code='above_maximum',
                                    subject=f'{d.volume_e6} is above the maximum {grid["max_e6"]}'))
            if d.volume_e6 % grid['step_e6']:
                reasons.append(dict(code='not_on_step',
                                    subject=f'{d.volume_e6} is not a whole number of '
                                            f'{grid["step_e6"]} steps'))
        return reasons

    def review(self, fault: bool = False) -> dict:
        """The whole book, or the book with every derived answer withheld under a display fault."""
        positions = []
        for ticket in sorted(self.positions):
            p = self.positions[ticket]
            trail = self.trails.get(ticket)
            positions.append(dict(ticket=ticket, symbol=p['symbol'], side=p['side'],
                                  volume_e6=p['volume_e6'], entry_minor=p['entry_minor'],
                                  sl_minor=None if fault else p['sl_minor'],
                                  high_water_minor=None if fault or trail is None
                                  else trail['high_water_minor'],
                                  suggestions=0 if fault or trail is None else trail['suggestions'],
                                  frozen=False if fault else trail is not None
                                  and trail['suggestions'] >= TRAIL_ALLOWANCE))
        return dict(at_s=self.now_s,
                    skew_s=None if fault else self.skew_s,
                    clock_sound=None if fault else self.clock_sound,
                    mode='unproved' if fault else self.mode,
                    armed=False if fault else self.armed,
                    arming_context=self.arming_context,
                    reconciled=None if fault else self.reconciled,
                    reachable=None if fault else self.reachable,
                    authorized_scopes=sorted(self.authorised_scopes),
                    unprotected=[] if fault else self.unprotected,
                    outstanding=sorted(self.pendings),
                    unresolved=[] if fault else self.unresolved_requests,
                    positions=positions,
                    sizes={s: dict(self.sizes[s]) for s in SYMBOLS if s in self.sizes},
                    realized_minor=self.realized_minor, costs_paid=self.costs_paid,
                    counts=dict(self.counts),
                    evidence=list(self.evidence), refusals=list(self.refusals),
                    status=STATUS_BLOCKED if fault else STATUS_READY)

    # --- observation ------------------------------------------------------------------------------
    def observe(self, event) -> str:
        data = event.data if isinstance(event, Event) else event
        if not hasattr(data, 'at_s'):
            raise InvalidCheckpoint('Not a residual-scope observation.')
        at_s = data.at_s
        if not whole(at_s, 1):
            raise InvalidCheckpoint('Every observation needs a whole positive second.')
        if isinstance(event, Event):
            if not whole(event.at_s, 1):
                raise InvalidCheckpoint('Every observation needs a whole positive second.')
            if event.at_s != at_s:
                raise InvalidCheckpoint('An envelope must carry the same second as its fact.')
        if at_s < self.now_s:
            raise InvalidCheckpoint('The fixture residual clock never runs backwards.')
        handlers = {ClockPair: self._clock, Mode: self._mode, Authorise: self._authorise,
                    Restart: self._restart, Reconcile: self._reconcile, Pending: self._pending,
                    PendingOutcome: self._pending_outcome, Ack: self._ack, Reach: self._reach,
                    Position: self._position, Stop: self._stop, PartialClose: self._partial,
                    Trail: self._trail, HedgeUnwind: self._hedge, SymbolSize: self._size,
                    Entry: self._entry}
        if type(data) not in handlers:
            raise InvalidCheckpoint('Not a residual-scope observation.')
        handler = handlers[type(data)]
        self.now_s = at_s
        return handler(data)

    def _record(self, at_s: int, kind: str, detail: dict) -> None:
        self.evidence.append(dict(at_s=at_s, kind=kind, **detail))

    def _refuse(self, at_s: int, kind: str, reason: str, subject: str, ticket=None) -> None:
        self.refusals.append(dict(at_s=at_s, kind=kind, reason=reason, ticket=ticket,
                                  subject=subject))

    def _clock(self, d: ClockPair) -> str:
        self.counts['clocks'] += 1
        if not whole(d.local_s, 0) or not whole(d.server_s, 0):
            self.counts['clocks_invalid'] += 1
            return 'clock_invalid'
        skew = d.server_s - d.local_s
        self.skew_s = skew
        if abs(skew) > SKEW_MAX_S:
            self.clock_sound = False
            self.armed = False
            self.counts['clocks_unsound'] += 1
            self._refuse(d.at_s, 'clock', 'clock_unsound',
                         f'a skew of {skew} seconds is beyond {SKEW_MAX_S} seconds')
            return 'clock_skew_unsound'
        self.clock_sound = True
        self.counts['clocks_measured'] += 1
        self._record(d.at_s, 'clock', dict(skew_s=skew))
        return 'clock_pair_measured'

    def _mode(self, d: Mode) -> str:
        self.counts['modes'] += 1
        if d.mode == 'live':
            self.counts['modes_live_refused'] += 1
            self._refuse(d.at_s, 'mode', 'not_authorised',
                         'a live mode was requested and this slice has no live mode')
            return 'mode_live_refused'
        if not _named(d.mode, MODES):
            self.counts['modes_invalid'] += 1
            return 'mode_invalid'
        if self.mode == 'off' and d.mode == 'paper':
            self.counts['modes_refused_by_off'] += 1
            self._refuse(d.at_s, 'mode', 'mode_off',
                         'a paper reading cannot lift an off, so the master switch stays off')
            return 'mode_refused_by_off'
        self.mode = d.mode
        if d.mode == 'off':
            self.armed = False
            self.counts['modes_off'] += 1
        else:
            self.counts['modes_paper'] += 1
        self._record(d.at_s, 'mode', dict(mode=d.mode))
        return 'mode_off_applied' if d.mode == 'off' else 'mode_paper_applied'

    def _authorise(self, d: Authorise) -> str:
        self.counts['authorisations'] += 1
        if not _named(d.scope, AUTHORISATION_SCOPES) or type(d.authorised) is not bool:
            self.counts['authorisations_invalid'] += 1
            return 'authorisation_invalid'
        if d.authorised:
            self.authorised_scopes.add(d.scope)
            self.counts['authorisations_granted'] += 1
            self._record(d.at_s, 'authorisation', dict(scope=d.scope, authorised=True))
            return 'authorisation_granted'
        self.authorised_scopes.discard(d.scope)
        self.counts['authorisations_withdrawn'] += 1
        self._refuse(d.at_s, 'authorisation', 'not_authorised',
                     f'the {d.scope} authorisation is withdrawn')
        return 'authorisation_withdrawn'

    def _restart(self, d: Restart) -> str:
        self.counts['restarts'] += 1
        if not _named(d.reason, RESTART_REASONS) or type(d.authorised) is not bool:
            self.counts['restarts_invalid'] += 1
            return 'restart_invalid'
        self.armed = False
        self.reconciled = None
        self.reachable = None
        if not (d.authorised and 'restart' in self.authorised_scopes):
            self.counts['restarts_unauthorised'] += 1
            self._refuse(d.at_s, 'restart', 'not_authorised',
                         f'a {d.reason} restart nobody authorised disarms the week')
            return 'restart_unauthorised'
        self.arming_context += 1
        self.mode = 'unproved'
        self.counts['restarts_authorised'] += 1
        self._record(d.at_s, 'restart', dict(reason=d.reason, context=self.arming_context))
        return 'restart_authorised'

    def _reconcile(self, d: Reconcile) -> str:
        self.counts['reconciles'] += 1
        if (not whole(d.positions_n, 0) or not whole(d.pendings_n, 0)
                or not whole(d.ticket_sum, 0)):
            self.counts['reconciles_invalid'] += 1
            return 'reconcile_invalid'
        mine = (len(self.positions), len(self.pendings),
                sum(self.positions) + sum(self.pendings))
        supplied = (d.positions_n, d.pendings_n, d.ticket_sum)
        if supplied != mine:
            self.reconciled = False
            self.armed = False
            self.counts['reconciles_disputed'] += 1
            self._refuse(d.at_s, 'reconcile', 'reconcile_disputed',
                         f'{supplied[0]} positions and {supplied[1]} pendings were supplied where '
                         f'the book holds {mine[0]} and {mine[1]}')
            return 'reconcile_disputed'
        if self.mode != 'paper' or self.clock_sound is not True or self.reachable is not True:
            self.reconciled = True
            self.armed = False
            self.counts['reconciles_agreed'] += 1
            self._record(d.at_s, 'reconcile', dict(positions=mine[0], pendings=mine[1],
                                                   armed=False))
            return 'reconcile_agreed'
        self.reconciled = True
        self.armed = True
        self.counts['reconciles_agreed'] += 1
        self._record(d.at_s, 'reconcile', dict(positions=mine[0], pendings=mine[1], armed=True))
        return 'reconcile_agreed'

    def _pending(self, d: Pending) -> str:
        self.counts['pendings'] += 1
        if (not whole(d.ticket, 1) or not _named(d.symbol, SYMBOLS) or not _named(d.side, SIDES)
                or not whole(d.volume_e6, 1) or not whole(d.price_minor, 0)
                or not _named(d.kind, PENDING_KINDS)):
            self.counts['pendings_invalid'] += 1
            return 'pending_invalid'
        if d.ticket in self.pendings or d.ticket in self.positions:
            self.counts['pendings_duplicate'] += 1
            self._refuse(d.at_s, 'pending', 'outstanding_pending',
                         f'ticket {d.ticket} is already registered', ticket=d.ticket)
            return 'pending_refused_duplicate'
        self.pendings[d.ticket] = dict(symbol=d.symbol, side=d.side, volume_e6=d.volume_e6,
                                       price_minor=d.price_minor, kind=d.kind)
        self.counts['pendings_registered'] += 1
        self._record(d.at_s, 'pending', dict(ticket=d.ticket, symbol=d.symbol,
                                             pending_kind=d.kind))
        return 'pending_registered'

    def _pending_outcome(self, d: PendingOutcome) -> str:
        self.counts['pending_outcomes'] += 1
        if not whole(d.ticket, 1) or not _named(d.outcome, PENDING_OUTCOMES):
            self.counts['pending_outcomes_invalid'] += 1
            return 'pending_outcome_invalid'
        if d.ticket not in self.pendings:
            self.counts['pending_outcomes_unknown_ticket'] += 1
            self._refuse(d.at_s, 'pending_outcome', 'unknown_ticket',
                         f'ticket {d.ticket} is not outstanding', ticket=d.ticket)
            return 'pending_outcome_unknown_ticket'
        pending = self.pendings[d.ticket]
        if d.outcome == 'lost':
            self.counts['pending_outcomes_lost'] += 1
            self._refuse(d.at_s, 'pending_outcome', 'outstanding_pending',
                         f'a lost outcome leaves ticket {d.ticket} outstanding rather than assumed '
                         f'filled', ticket=d.ticket)
            return 'pending_lost'
        del self.pendings[d.ticket]
        self.counts[f'pending_outcomes_{d.outcome}'] += 1
        if d.outcome == 'filled':
            self.positions[d.ticket] = dict(symbol=pending['symbol'], side=pending['side'],
                                            volume_e6=pending['volume_e6'],
                                            entry_minor=pending['price_minor'], sl_minor=None)
            self.counts['positions'] += 1
            self.counts['positions_unprotected'] += 1
            self._record(d.at_s, 'pending_outcome',
                         dict(ticket=d.ticket, settled='filled', symbol=pending['symbol'],
                              volume_e6=pending['volume_e6']))
            return 'pending_filled'
        self._record(d.at_s, 'pending_outcome', dict(ticket=d.ticket, settled=d.outcome))
        return f'pending_{d.outcome}'

    def _ack(self, d: Ack) -> str:
        self.counts['acks'] += 1
        if not whole(d.request_id, 1) or not _named(d.state, ACK_STATES):
            self.counts['acks_invalid'] += 1
            return 'ack_invalid'
        if d.state == 'duplicate':
            self.counts['acks_duplicate'] += 1
            self._refuse(d.at_s, 'ack', 'ack_duplicate',
                         f'request {d.request_id} was already acknowledged as '
                         f'{self.acks.get(d.request_id, "nothing")}', ticket=None)
            return 'ack_duplicate'
        self.acks[d.request_id] = d.state
        if d.state == 'lost':
            self.counts['acks_lost'] += 1
            self._refuse(d.at_s, 'ack', 'ack_lost',
                         f'a lost ack leaves request {d.request_id} unresolved rather than assumed '
                         f'filled')
            return 'ack_lost'
        self.counts['acks_received'] += 1
        self._record(d.at_s, 'ack', dict(request_id=d.request_id, state='received'))
        return 'ack_received'

    def _reach(self, d: Reach) -> str:
        self.counts['reachabilities'] += 1
        if not _named(d.state, REACH_STATES):
            self.counts['reachabilities_invalid'] += 1
            return 'reachability_invalid'
        self.reachable = d.state == 'reachable'
        if self.reachable:
            self.counts['reachabilities_up'] += 1
            self._record(d.at_s, 'reachability', dict(state='reachable'))
            return 'broker_reachable'
        self.armed = False
        self.counts['reachabilities_down'] += 1
        self._refuse(d.at_s, 'reachability', 'broker_unreachable',
                     'the broker is unreachable, so entries are off while management stays on')
        return 'broker_unreachable'

    def _position(self, d: Position) -> str:
        self.counts['positions'] += 1
        if (not whole(d.ticket, 1) or not whole(d.volume_e6, 1) or not whole(d.entry_minor, 0)
                or not _named(d.side, SIDES)
                or (d.sl_minor is not None and not whole(d.sl_minor, 0))):
            self.counts['positions_invalid'] += 1
            return 'position_invalid'
        if not _named(d.symbol, SYMBOLS):
            self.counts['positions_unknown_symbol'] += 1
            self._refuse(d.at_s, 'position', 'unknown_symbol',
                         f'{d.symbol} is outside the binding set', ticket=d.ticket)
            return 'position_refused_unknown_symbol'
        if d.ticket in self.positions or d.ticket in self.pendings:
            self.counts['positions_invalid'] += 1
            return 'position_invalid'
        self.positions[d.ticket] = dict(symbol=d.symbol, side=d.side, volume_e6=d.volume_e6,
                                        entry_minor=d.entry_minor, sl_minor=d.sl_minor)
        if d.sl_minor is None:
            self.counts['positions_unprotected'] += 1
            self._record(d.at_s, 'position', dict(ticket=d.ticket, symbol=d.symbol,
                                                  volume_e6=d.volume_e6, protected=False))
            return 'position_unprotected'
        self.counts['positions_registered'] += 1
        self._record(d.at_s, 'position', dict(ticket=d.ticket, symbol=d.symbol,
                                              volume_e6=d.volume_e6, protected=True))
        return 'position_registered'

    def _stop(self, d: Stop) -> str:
        self.counts['stops'] += 1
        if not whole(d.ticket, 1) or not whole(d.sl_minor, 0):
            self.counts['stops_invalid'] += 1
            return 'protection_invalid'
        position = self.positions.get(d.ticket)
        if position is None:
            self.counts['stops_unknown_ticket'] += 1
            self._refuse(d.at_s, 'stop', 'unknown_ticket',
                         f'ticket {d.ticket} is not open', ticket=d.ticket)
            return 'protection_refused_unknown_ticket'
        entry, side = position['entry_minor'], position['side']
        current = position['sl_minor']
        wrong_side = d.sl_minor >= entry if side == 'buy' else d.sl_minor <= entry
        wider = current is not None and (d.sl_minor < current if side == 'buy'
                                         else d.sl_minor > current)
        if wrong_side or wider:
            self.counts['stops_refused_wider'] += 1
            self._refuse(d.at_s, 'stop', 'wider_stop',
                         f'{d.sl_minor} does not tighten the stop on ticket {d.ticket} from '
                         f'{current if current is not None else "no stop"}', ticket=d.ticket)
            return 'protection_refused_wider'
        position['sl_minor'] = d.sl_minor
        self.counts['stops_added'] += 1
        self._record(d.at_s, 'stop', dict(ticket=d.ticket, sl_minor=d.sl_minor))
        return 'protection_added'

    def _grid(self, symbol: str):
        return self.sizes.get(symbol)

    def _partial(self, d: PartialClose) -> str:
        self.counts['partials'] += 1
        if (not whole(d.ticket, 1) or not whole(d.volume_e6, 1) or not whole(d.cost_minor, 0)
                or not whole(d.realized_minor, -10**12)):
            self.counts['partials_invalid'] += 1
            return 'partial_close_invalid'
        position = self.positions.get(d.ticket)
        if position is None:
            self.counts['partials_unknown_ticket'] += 1
            self._refuse(d.at_s, 'partial', 'unknown_ticket',
                         f'ticket {d.ticket} is not open', ticket=d.ticket)
            return 'partial_close_refused_unknown_ticket'
        if d.volume_e6 > position['volume_e6']:
            self.counts['partials_invalid'] += 1
            return 'partial_close_invalid'
        residual = position['volume_e6'] - d.volume_e6
        if residual == 0:
            del self.positions[d.ticket]
            self.trails.pop(d.ticket, None)
            self.realized_minor += d.realized_minor
            self.costs_paid += d.cost_minor
            self.counts['partials_full'] += 1
            self._record(d.at_s, 'partial', dict(ticket=d.ticket, residual_e6=0,
                                                 realized=d.realized_minor))
            return 'partial_close_full'
        grid = self._grid(position['symbol'])
        if grid is None or residual < grid['min_e6']:
            self.counts['partials_below_minimum'] += 1
            self._refuse(d.at_s, 'partial', 'below_minimum_residual',
                         f'a residual of {residual} is below the minimum '
                         f'{grid["min_e6"] if grid else "unobserved"} for '
                         f'{position["symbol"]}', ticket=d.ticket)
            return 'partial_close_refused_below_minimum'
        if residual % grid['step_e6']:
            self.counts['partials_off_step'] += 1
            self._refuse(d.at_s, 'partial', 'off_step_residual',
                         f'a residual of {residual} is not a whole number of '
                         f'{grid["step_e6"]} steps', ticket=d.ticket)
            return 'partial_close_refused_off_step'
        position['volume_e6'] = residual
        self.realized_minor += d.realized_minor
        self.costs_paid += d.cost_minor
        self.counts['partials_applied'] += 1
        self._record(d.at_s, 'partial', dict(ticket=d.ticket, residual_e6=residual,
                                             realized=d.realized_minor))
        return 'partial_close_applied'

    def _trail(self, d: Trail) -> str:
        self.counts['trails'] += 1
        if (not whole(d.ticket, 1) or not whole(d.high_water_minor, 0)
                or not whole(d.suggestion_minor, 0)):
            self.counts['trails_invalid'] += 1
            return 'trail_invalid'
        position = self.positions.get(d.ticket)
        if position is None:
            self.counts['trails_unknown_ticket'] += 1
            self._refuse(d.at_s, 'trail', 'unknown_ticket',
                         f'ticket {d.ticket} is not open', ticket=d.ticket)
            return 'trail_refused_unknown_ticket'
        state = self.trails.setdefault(d.ticket, dict(high_water_minor=0, suggestions=0))
        if d.high_water_minor < state['high_water_minor']:
            self.counts['trails_regression'] += 1
            self._refuse(d.at_s, 'trail', 'high_water_regression',
                         f'{d.high_water_minor} is below the confirmed high-water '
                         f'{state["high_water_minor"]} on ticket {d.ticket}', ticket=d.ticket)
            return 'trail_refused_regression'
        if d.suggestion_minor > d.high_water_minor:
            self.counts['trails_above_high_water'] += 1
            self._refuse(d.at_s, 'trail', 'above_high_water',
                         f'a suggestion of {d.suggestion_minor} exceeds the high-water '
                         f'{d.high_water_minor} it was derived from', ticket=d.ticket)
            return 'trail_refused_above_high_water'
        previous = state['high_water_minor']
        state['high_water_minor'] = max(previous, d.high_water_minor)
        if state['suggestions'] >= TRAIL_ALLOWANCE:
            self.counts['trails_frozen'] += 1
            self._refuse(d.at_s, 'trail', 'trail_frozen',
                         f'the allowance of {TRAIL_ALLOWANCE} suggestions on ticket {d.ticket} is '
                         f'spent, so the rule freezes instead of suggesting', ticket=d.ticket)
            return 'trail_frozen'
        state['suggestions'] += 1
        raised = d.high_water_minor > previous
        self.counts['trails_raised' if raised else 'trails_suggested'] += 1
        self._record(d.at_s, 'trail', dict(ticket=d.ticket,
                                           high_water_minor=state['high_water_minor'],
                                           suggestion_minor=d.suggestion_minor,
                                           spent=state['suggestions']))
        return 'trail_high_water_raised' if raised else 'trail_suggested'

    def _hedge(self, d: HedgeUnwind) -> str:
        self.counts['hedges'] += 1
        if (not whole(d.ticket, 1) or not whole(d.volume_e6, 1)
                or not whole(d.credit_minor, -10**12)):
            self.counts['hedges_invalid'] += 1
            return 'hedge_unwind_invalid'
        position = self.positions.get(d.ticket)
        if position is None:
            self.counts['hedges_unknown_ticket'] += 1
            self._refuse(d.at_s, 'hedge', 'unknown_ticket',
                         f'ticket {d.ticket} is not open', ticket=d.ticket)
            return 'hedge_unwind_refused_unknown_ticket'
        if d.credit_minor != 0:
            self.counts['hedges_netting_refused'] += 1
            self._refuse(d.at_s, 'hedge', 'netting_refused',
                         f'a credit of {d.credit_minor} cents would net ticket {d.ticket} against '
                         f'the opposite leg', ticket=d.ticket)
            return 'hedge_unwind_refused_netting'
        if d.volume_e6 > position['volume_e6']:
            self.counts['hedges_oversized'] += 1
            self._refuse(d.at_s, 'hedge', 'oversized_unwind',
                         f'{d.volume_e6} exceeds the {position["volume_e6"]} of ticket '
                         f'{d.ticket}', ticket=d.ticket)
            return 'hedge_unwind_refused_oversized'
        position['volume_e6'] -= d.volume_e6
        if position['volume_e6'] == 0:
            del self.positions[d.ticket]
            self.trails.pop(d.ticket, None)
        self.counts['hedges_unwound'] += 1
        self._record(d.at_s, 'hedge', dict(ticket=d.ticket, unwound_e6=d.volume_e6,
                                           symbol=position['symbol']))
        return 'hedge_leg_unwound'

    def _size(self, d: SymbolSize) -> str:
        self.counts['sizes'] += 1
        if (not _named(d.symbol, SYMBOLS) or not whole(d.min_e6, 1) or not whole(d.step_e6, 1)
                or not whole(d.max_e6, 1) or d.min_e6 > d.max_e6 or d.min_e6 % d.step_e6):
            self.counts['sizes_invalid'] += 1
            return 'size_invalid'
        grid = dict(min_e6=d.min_e6, step_e6=d.step_e6, max_e6=d.max_e6)
        if d.symbol in self.sizes and self.sizes[d.symbol] != grid:
            self.counts['sizes_disputed'] += 1
            self._refuse(d.at_s, 'size', 'size_disputed',
                         f'{d.symbol} was observed as a minimum of '
                         f'{self.sizes[d.symbol]["min_e6"]} and a step of '
                         f'{self.sizes[d.symbol]["step_e6"]}')
            return 'size_disputed'
        self.sizes[d.symbol] = grid
        self.counts['sizes_observed'] += 1
        self._record(d.at_s, 'size', dict(symbol=d.symbol, **grid))
        return 'size_observed'

    def _entry(self, d: Entry) -> str:
        self.counts['entries'] += 1
        shaped = (_named(d.symbol, SYMBOLS) and _named(d.side, SIDES)
                  and whole(d.volume_e6, 1) and whole(d.cost_minor, 0))
        if not shaped:
            self.counts['entries_invalid'] += 1
            return 'entry_invalid'
        reasons = self.entry_reasons(d)
        if not reasons:
            self.counts['entries_evaluated'] += 1
            self._record(d.at_s, 'entry', dict(symbol=d.symbol, side=d.side,
                                               volume_e6=d.volume_e6, evaluated=True))
            return 'entry_evaluated'
        first = reasons[0]
        self.counts['entries_refused'] += 1
        self._refuse(d.at_s, 'entry', first['code'], first['subject'])
        return f'entry_refused_{first["code"]}'
