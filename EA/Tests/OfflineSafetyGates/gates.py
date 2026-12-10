"""Session, clock, permission, config and audit gates over one synthetic week.

Nothing here can send, arm a live path or touch a terminal: every intent is answered with the list
of gates that would have to hold first, and the strongest possible answer is "this hypothetical
intent fits the fixture review". Modes, offsets, specs and permissions are supplied fictional facts;
the reducer's job is to refuse, name the missing proof and keep the daily latches honest through
maintenance, outages, clock trouble and restarts.
"""

from dataclasses import asdict, dataclass, field, replace
from hashlib import sha256
import json

from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, canonical_json, whole
from EA.Tests.OfflineWeekendEligibility.weekend_fixture import Mode

DAY_S = 86_400
MAX_AGE_S = 3            # Quote freshness window; fictional seconds.
SESSION_MAX_AGE_S = 30   # Session-state freshness window; a session fact ages slower than a price.
MAX_JUMP_S = 5           # Largest accepted step between two server-clock observations.
WEEKDAYS = 7
# Permissiveness rank: a session fact never grants more than the stricter of the supplied table
# and the observed feed. UNKNOWN is treated as closed for intents and named separately.
RANK = {Mode.CLOSED: 0, Mode.UNKNOWN: 0, Mode.MAINTENANCE: 1, Mode.QUOTE_ONLY: 2,
        Mode.CLOSE_ONLY: 3, Mode.OPEN: 4}
NEEDS = {'entry_eval': 4, 'arm': 4, 'stop_amend_eval': 3, 'close_eval': 3}
REQUIRED_CONFIG_KEYS = ('symbol_map', 'risk_caps', 'session_table', 'account_mode', 'audit_salt')
CAPS = (1, 4, 7)         # Per-entry / aggregate / projected-margin percent of day-start equity.


def stricter(a: Mode, b: Mode) -> Mode:
    return a if RANK[a] <= RANK[b] else b


@dataclass(frozen=True, slots=True)
class Window:
    """One traded interval inside a server day, in seconds from midnight."""
    start_s: int
    end_s: int


@dataclass(frozen=True, slots=True)
class SessionSpec:
    symbol: str
    weekdays: tuple[int, ...]          # Weekdays (Mon=0) on which the symbol trades at all.
    windows: tuple[Window, ...]        # Traded intervals inside such a day.
    offset_min: int                    # Supplied server offset from UTC, in minutes.


@dataclass(frozen=True, slots=True)
class Clock:
    at_s: int
    server_s: int


@dataclass(frozen=True, slots=True)
class Resync:
    at_s: int
    server_s: int


@dataclass(frozen=True, slots=True)
class Feed:
    at_s: int
    symbol: str
    mode: Mode


@dataclass(frozen=True, slots=True)
class Quote:
    at_s: int
    symbol: str
    bid: int
    ask: int


@dataclass(frozen=True, slots=True)
class Mark:
    at_s: int
    equity_cents: int


@dataclass(frozen=True, slots=True)
class Permission:
    at_s: int
    state: str                          # 'present' | 'absent' | 'revoked'


@dataclass(frozen=True, slots=True)
class Config:
    at_s: int
    keys: tuple[str, ...]
    keys_hash: str


@dataclass(frozen=True, slots=True)
class Audit:
    at_s: int
    day: int
    digest: str


@dataclass(frozen=True, slots=True)
class Backup:
    at_s: int


@dataclass(frozen=True, slots=True)
class Restore:
    at_s: int
    day: int
    digest: str


@dataclass(frozen=True, slots=True)
class NewDay:
    at_s: int
    day: int


@dataclass(frozen=True, slots=True)
class Intensity:
    at_s: int
    level: int


@dataclass(frozen=True, slots=True)
class Intent:
    at_s: int
    kind: str                           # entry_eval | close_eval | stop_amend_eval | arm | send
    symbol: str


@dataclass(frozen=True, slots=True)
class Event:
    at_s: int
    data: object


@dataclass
class SymbolState:
    spec: SessionSpec
    feed_mode: Mode | None = None
    feed_s: int | None = None
    quote_s: int | None = None
    bid: int | None = None
    ask: int | None = None
    problem: str | None = None


@dataclass
class Counts:
    intents_fit: int = 0
    intents_refused: int = 0
    cap_overrides_refused: int = 0
    restores_refused: int = 0
    clock_faults: int = 0


def config_hash(keys) -> str:
    return sha256(canonical_json(sorted(keys))).hexdigest()[:16]


def keys_hash_of(bundle) -> str:
    return config_hash(tuple(bundle))


class GateBook:
    """Answer 'may this intent even be evaluated?' fail-closed, and keep the latches honest."""

    def __init__(self, specs: tuple[SessionSpec, ...], opened_s: int, opened_server_s: int,
                 day_start_equity_cents: int, target_equity_cents: int):
        if not specs or any(type(s) is not SessionSpec for s in specs):
            raise InvalidCheckpoint('Safety gates need one supplied session table.')
        if len({s.symbol for s in specs}) != len(specs):
            raise InvalidCheckpoint('Session table names a symbol twice.')
        self.symbols = {s.symbol: SymbolState(s) for s in specs}
        self.now_s = opened_s
        self.server_s = opened_server_s
        self.clock_sound = True
        self.clock_problem: str | None = None
        self.offset_min = specs[0].offset_min
        if any(s.offset_min != self.offset_min for s in specs):
            raise InvalidCheckpoint('One synthetic server offset per fixture week.')
        self.day_start = day_start_equity_cents
        self.target = target_equity_cents
        self.equity = day_start_equity_cents
        self.peak = day_start_equity_cents
        self.latched_day = self.day
        self.drawdown = False
        self.target_hit = False
        self.permission: str = 'absent'
        self.permission_s: int | None = None
        self.config_ok = False
        self.config_problem: str | None = 'config_missing'
        self.config_s: int | None = None
        self.audit_days: dict[int, str] = {}
        self.backups: dict[int, str] = {}
        self.armed = False
        self.armed_s: int | None = None
        self.counts = Counts()
        self.last_intent: dict | None = None
        self.fault = False

    # --- supplied facts ---------------------------------------------------------------------
    def _day(self, server_s: int) -> int:
        return (server_s + self.offset_min * 60) // DAY_S

    @property
    def day(self) -> int:
        """The server day the observed clock currently implies."""
        return self._day(self.server_s)

    def _weekday(self, server_s: int) -> int:
        return self._day(server_s) % WEEKDAYS

    def table_mode(self, symbol: str, server_s: int) -> Mode:
        spec = self.symbols[symbol].spec
        if self._weekday(server_s) not in spec.weekdays:
            return Mode.CLOSED
        within = self._day(server_s) * DAY_S - self.offset_min * 60
        if any(w.start_s <= server_s - within < w.end_s for w in spec.windows):
            return Mode.OPEN
        return Mode.CLOSED

    def session_evidence(self, symbol: str) -> tuple[Mode, str, bool]:
        """Effective session mode, where it came from and whether the feed proof is current."""
        st = self.symbols[symbol]
        table = self.table_mode(symbol, self.server_s)
        if st.feed_mode is None:
            return table, 'table_only', False
        if self._fresh(st.feed_s, SESSION_MAX_AGE_S):
            return stricter(table, st.feed_mode), 'feed', True
        return table, 'stale_feed', False

    def effective_mode(self, symbol: str) -> Mode:
        return self.session_evidence(symbol)[0]

    def _fresh(self, capture: int | None, window: int) -> bool:
        return capture is not None and capture <= self.now_s <= capture + window

    def quote_fresh(self, symbol: str) -> bool:
        return self._fresh(self.symbols[symbol].quote_s, MAX_AGE_S)

    # --- gate bundles ------------------------------------------------------------------------
    def base_gates(self) -> list[str]:
        gates = []
        if self.fault:
            gates.append('gate_journal_unavailable')
        if not self.clock_sound:
            gates.append('clock_unsound')
        if self.permission != 'present':
            gates.append('arming_permission_absent' if self.permission == 'absent'
                         else 'arming_permission_revoked')
        if not self.config_ok:
            gates.append(self.config_problem or 'config_invalid')
        if self.day not in self.audit_days:
            gates.append('audit_missing_for_day')
        if self.drawdown:
            gates.append('daily_drawdown')
        if self.target_hit:
            gates.append('daily_target')
        return gates

    def intent_gates(self, intent: Intent) -> tuple[str, ...]:
        """The named gates between this hypothetical intent and even being evaluated.

        Closing existing exposure is deliberately judged on a shorter list than opening it: a
        drawdown or target latch, a missing config or audit row and a revoked arming permission all
        stop new entries, but none of them may stop the review of an exit. Only an unsound clock,
        an unavailable journal and the session mode itself gate a close.
        """
        if intent.kind == 'send':
            return ('no_send_path_in_fixture',)
        if intent.kind not in NEEDS:
            return ('unknown_intent_kind',)
        st = self.symbols.get(intent.symbol)
        if st is None:
            return ('symbol_not_in_session_table',)
        gates = []
        if self.fault:
            gates.append('gate_journal_unavailable')
        if not self.clock_sound:
            gates.append('clock_unsound')
        if intent.kind != 'close_eval':
            gates.extend(g for g in self.base_gates()
                         if g not in ('gate_journal_unavailable', 'clock_unsound'))
        mode, source, fresh = self.session_evidence(intent.symbol)
        if mode is Mode.UNKNOWN:
            gates.append('session_unknown')
        elif RANK[mode] < NEEDS[intent.kind]:
            gates.append(mode.value)
        if intent.kind != 'close_eval':
            if not fresh and intent.kind in ('entry_eval', 'arm'):
                gates.append('session_evidence_stale')   # No entry or arming on table assumptions.
            if st.feed_mode is not None and st.feed_s is not None \
                    and st.feed_mode != self.table_mode(intent.symbol, self.server_s):
                gates.append('feed_disagrees_with_table')
        if intent.kind in ('entry_eval', 'close_eval', 'stop_amend_eval') \
                and not self.quote_fresh(intent.symbol):
            gates.append('current_quote_needed')
        if intent.kind == 'arm':
            if self.armed:
                gates.append('already_armed')
            elif self.permission != 'present':
                gates.append('arm_requires_permission')
            elif mode is not Mode.OPEN:
                gates.append('arm_requires_open_session')
        return tuple(gates)

    # --- observation -------------------------------------------------------------------------
    def observe(self, event: Event) -> str:
        if type(event) is not Event or not whole(event.at_s, self.now_s, 10 ** 9):
            raise InvalidCheckpoint('Safety gates use one monotone fixture clock.')
        if event.at_s < self.now_s:
            raise InvalidCheckpoint('Fixture clock may not run backwards between events.')
        self.now_s = event.at_s
        d = event.data
        if type(d) is Clock:
            return self._clock(d)
        if type(d) is Resync:
            return self._resync(d)
        if type(d) is Feed:
            return self._feed(d)
        if type(d) is Quote:
            return self._quote(d)
        if type(d) is Mark:
            return self._mark(d)
        if type(d) is Permission:
            return self._permission(d)
        if type(d) is Config:
            return self._config(d)
        if type(d) is Audit:
            return self._audit(d)
        if type(d) is Backup:
            return self._backup(d)
        if type(d) is Restore:
            return self._restore(d)
        if type(d) is NewDay:
            return self._new_day(d)
        if type(d) is Intensity:
            return self._intensity(d)
        if type(d) is Intent:
            return self._intent(d)
        raise InvalidCheckpoint('Not a safety-gate observation.')

    def _clock(self, d: Clock) -> str:
        if not whole(d.server_s):
            self.clock_sound, self.clock_problem = False, 'clock_invalid'
            self.counts.clock_faults += 1
            return 'clock_unsound'
        if d.server_s == self.server_s:
            return 'clock_reobserved'                  # A repeated second is not a fault.
        if d.server_s < self.server_s:
            self.clock_sound, self.clock_problem = False, 'clock_rollback'
        elif d.server_s - self.server_s > MAX_JUMP_S:
            self.clock_sound, self.clock_problem = False, 'clock_jump'
        else:
            self.server_s = d.server_s
            return 'clock_observed'
        self.counts.clock_faults += 1
        self.armed = False
        self.armed_s = None
        return 'clock_unsound'

    def _resync(self, d: Resync) -> str:
        if not self.clock_sound:
            if not whole(d.server_s) or d.server_s <= self.server_s:
                return 'resync_not_monotonic'
            self.server_s, self.clock_sound, self.clock_problem = d.server_s, True, None
            return 'clock_resynced'
        return 'resync_not_needed'

    def _feed(self, d: Feed) -> str:
        st = self.symbols.get(d.symbol)
        if st is None or not isinstance(d.mode, Mode):
            return 'feed_not_matched'
        st.feed_mode, st.feed_s = d.mode, d.at_s
        if d.mode != self.table_mode(d.symbol, self.server_s):
            st.problem = 'feed_disagrees_with_table'
            return 'feed_disagrees_with_table'
        st.problem = None
        return 'feed_observed'

    def _quote(self, d: Quote) -> str:
        st = self.symbols.get(d.symbol)
        if st is None or not whole(d.bid, 1) or not whole(d.ask, 1) or d.bid >= d.ask:
            return 'quote_not_matched'
        mode = self.effective_mode(d.symbol)
        if RANK[mode] < RANK[Mode.QUOTE_ONLY]:
            st.problem = mode.value
            return 'quote_refused_session'
        if not self.clock_sound:
            return 'quote_refused_clock'
        st.bid, st.ask, st.quote_s = d.bid, d.ask, d.at_s
        return 'quote_observed'

    def _mark(self, d: Mark) -> str:
        if not whole(d.equity_cents, 1):
            return 'equity_mark_invalid'
        day = self._day(self.server_s)
        if day != self.latched_day:
            return 'equity_mark_before_day_roll'
        self.equity = d.equity_cents
        self.peak = max(self.peak, d.equity_cents)
        if not self.drawdown and self.peak > 0 and d.equity_cents * 100 <= self.peak * 90:
            self.drawdown = True
            return 'daily_drawdown_latched'
        if not self.target_hit and d.equity_cents >= self.target:
            self.target_hit = True
            return 'daily_target_latched'
        return 'equity_mark_observed'

    def _permission(self, d: Permission) -> str:
        if d.state not in ('present', 'absent', 'revoked'):
            return 'permission_state_unknown'
        was = self.permission
        self.permission, self.permission_s = d.state, d.at_s
        if d.state != 'present' and was == 'present':
            self.armed, self.armed_s = False, None     # Revocation disarms immediately.
            return 'permission_revoked_disarmed'
        return 'permission_observed'

    def _config(self, d: Config) -> str:
        keys = tuple(d.keys)
        if len(keys) != len(set(keys)):
            problem = 'config_duplicate_key'
        elif set(keys) != set(REQUIRED_CONFIG_KEYS):
            problem = 'config_keys_missing'
        elif d.keys_hash != keys_hash_of(keys):
            problem = 'config_hash_mismatch'
        else:
            problem = None
        self.config_ok = problem is None
        self.config_problem = problem
        self.config_s = d.at_s
        return 'config_verified' if problem is None else problem

    def _audit(self, d: Audit) -> str:
        if not whole(d.day) or len(d.digest) != 16:
            return 'audit_row_invalid'
        self.audit_days[d.day] = d.digest
        return 'audit_observed'

    def _backup(self, d: Backup) -> str:
        if not self.clock_sound:
            return 'backup_refused_clock'
        self.backups[self.latched_day] = self.state_digest()
        return 'daily_state_backed_up'

    def state_digest(self) -> str:
        return sha256(canonical_json(dict(day=self.latched_day, drawdown=self.drawdown,
                                          target=self.target_hit, equity=self.equity,
                                          peak=self.peak,
                                          start=self.day_start))).hexdigest()[:16]

    def _restore(self, d: Restore) -> str:
        want = self.backups.get(d.day)
        if want is None:
            self.counts.restores_refused += 1
            return 'restore_without_backup'
        if d.digest != want:
            self.counts.restores_refused += 1
            return 'restore_digest_mismatch'
        if not self.clock_sound:
            self.counts.restores_refused += 1
            return 'restore_refused_clock'
        return 'daily_state_restored'

    def _new_day(self, d: NewDay) -> str:
        actual = self._day(self.server_s)
        if d.day != actual:
            return 'day_boundary_not_reached'
        if d.day == self.latched_day:
            return 'day_already_current'
        if not self.clock_sound or self.day not in self.audit_days:
            return 'day_roll_needs_sound_clock_and_audit'
        self.latched_day = d.day
        self.drawdown = self.target_hit = False
        self.peak = self.equity = self.day_start
        self.armed, self.armed_s = False, None
        return 'day_rolled_latches_reset'

    def _intensity(self, d: Intensity) -> str:
        # Caps derive from day-start equity only; no intensity level may move them.
        if not whole(d.level, 0):
            return 'intensity_invalid'
        if d.level > 1:
            self.counts.cap_overrides_refused += 1
            return 'cap_override_refused'
        return 'intensity_observed'

    def _intent(self, d: Intent) -> str:
        gates = self.intent_gates(d)
        self.last_intent = dict(at_s=d.at_s, kind=d.kind, symbol=d.symbol, gates=list(gates))
        if gates:
            self.counts.intents_refused += 1
            return 'intent_refused'
        if d.kind == 'arm':
            self.armed, self.armed_s = True, d.at_s
            self.counts.intents_fit += 1
            return 'intent_armed'
        self.counts.intents_fit += 1
        return 'intent_fits_offline_review'

    # --- review ------------------------------------------------------------------------------
    def review(self, *, fault=False) -> dict:
        if fault:
            self.fault = True
        symbols = {}
        for name, st in self.symbols.items():
            mode, source, fresh = self.session_evidence(name)
            symbols[name] = dict(
                table_mode=self.table_mode(name, self.server_s).value,
                feed_mode=None if st.feed_mode is None else st.feed_mode.value,
                effective_mode=mode.value, session_source=source, session_fresh=fresh,
                quote_fresh=self.quote_fresh(name) and not self.fault,
                bid=st.bid, ask=st.ask, problem=st.problem)
        return dict(at_s=self.now_s, server_s=self.server_s, day=self.day,
                    weekday=self._weekday(self.server_s), latched_day=self.latched_day,
                    windows=dict(quote_s=MAX_AGE_S, session_s=SESSION_MAX_AGE_S,
                                 clock_jump_s=MAX_JUMP_S),
                    clock=dict(sound=self.clock_sound and not self.fault, problem=self.clock_problem),
                    permission=self.permission, config_ok=self.config_ok and not self.fault,
                    config_problem=self.config_problem, audit_ok=self.day in self.audit_days,
                    armed=self.armed, equity_cents=self.equity, peak_cents=self.peak,
                    day_start_cents=self.day_start, target_cents=self.target,
                    drawdown=self.drawdown, target_hit=self.target_hit,
                    caps=dict(per_entry_percent=CAPS[0], aggregate_percent=CAPS[1],
                              projected_margin_percent=CAPS[2]),
                    symbols=symbols, gates=self.base_gates(), last_intent=self.last_intent,
                    counts=asdict(self.counts), backups=sorted(self.backups),
                    status='blocked' if self.base_gates() else 'gates_green_no_send_path')
