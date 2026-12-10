"""Account protection under imperfect conditions: capital, snapshots, restarts, mode, dependencies.

This extends the D-038 gate week with the questions that only appear when the process is not a
clean single session: money moving in and out, a day-start snapshot that was missed, a restart
around midnight with no ticks, an install that must not trade, an account mode that was never
approved, and a dependency that went away. Every answer is a refusal list over supplied fictional
facts. Nothing here sends, arms a live path, or proves anything about a real account.
"""

from dataclasses import asdict, dataclass
from hashlib import sha256

from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, canonical_json, whole
from EA.Tests.OfflineSafetyGates.gates import (
    DAY_S, Event, GateBook, Intent, Mark, SessionSpec,
)
from EA.Tests.OfflineWeekendEligibility.weekend_fixture import Mode

APPROVED_MODE = 'hedging'                 # D-002: retail hedging with opposite-position permission.
APPROVED_OPPOSITE = 'granted'
DEPENDENCIES = ('api', 'ui', 'telegram', 'calendar', 'disk', 'network')
STARTUP_KINDS = ('install', 'restart')
CAPITAL_KINDS = ('deposit', 'withdrawal')
SNAPSHOT_SOURCES = ('proved', 'derived')
# Protection gates apply to new risk only. Managing the exposure already on the book must not
# depend on an account-mode reading, a dashboard, a notification path or a day-start snapshot.
PROTECTION_GATES = ('account_mode_unapproved', 'opposite_position_permission_unproved',
                    'install_entry_suppressed', 'restart_entry_suppressed',
                    'dependencies_impaired', 'day_start_unproved')


@dataclass(frozen=True, slots=True)
class Startup:
    at_s: int
    kind: str                            # 'install' | 'restart'


@dataclass(frozen=True, slots=True)
class Capital:
    at_s: int
    kind: str                            # 'deposit' | 'withdrawal'
    cents: int


@dataclass(frozen=True, slots=True)
class AccountMode:
    at_s: int
    account: str                         # 'hedging' | 'netting' | 'unknown'
    opposite: str                        # 'granted' | 'denied' | 'unknown'


@dataclass(frozen=True, slots=True)
class Dependency:
    at_s: int
    name: str
    state: str                           # 'ok' | 'impaired' | 'unknown'


@dataclass(frozen=True, slots=True)
class Snapshot:
    at_s: int
    cents: int
    source: str                          # 'proved' | 'derived'


class ProtectionBook(GateBook):
    """The D-038 gate week plus capital, snapshot, startup, mode and dependency protection."""

    def __init__(self, specs, opened_s, opened_server_s, day_start_equity_cents,
                 target_equity_cents, account: str = 'unknown', opposite: str = 'unknown'):
        super().__init__(tuple(specs), opened_s, opened_server_s, day_start_equity_cents,
                         target_equity_cents)
        self.base_day_start = day_start_equity_cents
        self.base_target = target_equity_cents
        self.account_mode = account
        self.opposite = opposite
        self.mode_s: int | None = None
        self.dependencies: dict[str, str] = {name: 'unknown' for name in DEPENDENCIES}
        self.dependency_s: dict[str, int] = {}
        self.startup: str | None = None
        self.startup_s: int | None = None
        self.rearmed = False
        self.day_start_proved = True          # The opening facts supply a proved day start.
        self.day_start_source = 'supplied'
        self.movements: list[dict] = []        # The whole week's applied movements, in order.
        self.protection_counts = dict(movements_applied=0, movements_refused=0,
                                      startups=0, entries_suppressed=0,
                                      dependency_faults=0, snapshots_derived=0)

    # --- gates ----------------------------------------------------------------------------------
    def mode_approved_now(self) -> bool:
        return self.account_mode == APPROVED_MODE and self.opposite == APPROVED_OPPOSITE

    def impaired(self) -> tuple[str, ...]:
        """Dependencies that are not proved healthy. Unknown counts as impaired."""
        return tuple(name for name in DEPENDENCIES if self.dependencies[name] != 'ok')

    def mode_gates(self) -> list[str]:
        gates = []
        if self.account_mode != APPROVED_MODE:
            gates.append('account_mode_unapproved')
        if self.opposite != APPROVED_OPPOSITE:
            gates.append('opposite_position_permission_unproved')
        return gates

    def startup_gates(self) -> list[str]:
        if self.startup is None:
            return []
        if self.startup == 'install':
            return [] if self.rearmed else ['install_entry_suppressed']
        return [] if self.rearmed else ['restart_entry_suppressed']

    def base_gates(self) -> list[str]:
        gates = super().base_gates()
        gates.extend(self.mode_gates())
        gates.extend(self.startup_gates())
        if self.impaired():
            gates.append('dependencies_impaired')
        if not self.day_start_proved:
            gates.append('day_start_unproved')
        return gates

    def intent_gates(self, intent: Intent) -> tuple[str, ...]:
        """Exits stay judged on the short list, and re-arming is how suppression is cleared.

        A startup suppression that also blocked the arming review could never be lifted, so the
        suppression applies to new entries only. Everything a fresh process still has to prove --
        mode, dependencies, config, audit, session, price and a proved day start -- gates the
        arming itself.
        """
        gates = list(super().intent_gates(intent))
        if intent.kind == 'arm':
            gates = [g for g in gates if g not in ('install_entry_suppressed',
                                                   'restart_entry_suppressed')]
        elif intent.kind in ('close_eval', 'stop_amend_eval'):
            gates = [g for g in gates if g not in PROTECTION_GATES]
        if intent.kind in ('entry_eval', 'send') and self.startup is not None and not self.rearmed:
            self.protection_counts['entries_suppressed'] += 1
        return tuple(gates)

    # --- observation ------------------------------------------------------------------------------
    def observe(self, event: Event) -> str:
        if type(event) is not Event or not whole(event.at_s, self.now_s, 10 ** 9):
            raise InvalidCheckpoint('Protection uses one monotone fixture clock.')
        data = event.data
        if type(data) in (Startup, Capital, AccountMode, Dependency, Snapshot):
            self.now_s = event.at_s
        else:
            return super().observe(event)
        if type(data) is Startup:
            return self._startup(data)
        if type(data) is Capital:
            return self._capital(data)
        if type(data) is AccountMode:
            return self._mode(data)
        if type(data) is Dependency:
            return self._dependency(data)
        return self._snapshot(data)

    def _startup(self, d: Startup) -> str:
        if d.kind not in STARTUP_KINDS:
            return 'startup_kind_unknown'
        self.startup, self.startup_s = d.kind, d.at_s
        self.rearmed = False
        self.armed, self.armed_s = False, None
        self.protection_counts['startups'] += 1
        for state in self.symbols.values():          # A restart keeps records, never freshness.
            state.feed_s = None
            state.quote_s = None
        if self.day != self.latched_day:
            # The process was down across midnight and nothing proves the new day yet.
            self.day_start_proved = False
            self.day_start_source = 'missed_midnight'
            return 'startup_across_unproved_day'
        if not self.clock_sound:
            self.day_start_proved = False
            self.day_start_source = 'clock_unsound'
            return 'startup_with_unsound_clock'
        return 'startup_recovered_same_day'

    def _capital(self, d: Capital) -> str:
        if d.kind not in CAPITAL_KINDS:
            return 'capital_kind_unknown'
        if not whole(d.cents, 1):
            return 'capital_amount_invalid'
        if not self.clock_sound:
            self.protection_counts['movements_refused'] += 1
            return 'capital_refused_clock'
        if self.day not in self.audit_days:
            self.protection_counts['movements_refused'] += 1
            return 'capital_refused_missing_audit'
        signed = d.cents if d.kind == 'deposit' else -d.cents
        if self.day_start + signed <= 0 or self.equity + signed <= 0:
            self.protection_counts['movements_refused'] += 1
            return 'capital_would_empty_the_day'
        # Re-based, never booked as profit or loss: the target and the peak move with the money.
        self.day_start += signed
        self.target += signed
        self.equity += signed
        self.peak += signed
        self.protection_counts['movements_applied'] += 1
        self.movements.append(dict(at_s=d.at_s, day=self.day, kind=d.kind, cents=d.cents,
                                   day_start=self.day_start, target=self.target,
                                   peak=self.peak, equity=self.equity))
        if not self.drawdown and self.peak > 0 and self.equity * 100 <= self.peak * 90:
            self.drawdown = True
            return 'capital_applied_drawdown_latched'
        return 'capital_movement_rebased'

    def _mode(self, d: AccountMode) -> str:
        if d.account not in ('hedging', 'netting', 'unknown') or \
                d.opposite not in ('granted', 'denied', 'unknown'):
            return 'account_mode_unreadable'
        self.account_mode, self.opposite, self.mode_s = d.account, d.opposite, d.at_s
        if d.account != APPROVED_MODE or d.opposite != APPROVED_OPPOSITE:
            self.armed, self.armed_s = False, None      # An unapproved mode disarms.
            return 'account_mode_refused'
        return 'account_mode_approved'

    def _dependency(self, d: Dependency) -> str:
        if d.name not in DEPENDENCIES or d.state not in ('ok', 'impaired', 'unknown'):
            return 'dependency_unknown'
        self.dependencies[d.name] = d.state
        self.dependency_s[d.name] = d.at_s
        if d.state != 'ok':
            self.protection_counts['dependency_faults'] += 1
            self.armed, self.armed_s = False, None      # Protection stays; new entries do not.
            return 'dependency_impaired'
        return 'dependency_healthy'

    def _snapshot(self, d: Snapshot) -> str:
        if not whole(d.cents, 1) or d.source not in SNAPSHOT_SOURCES:
            return 'snapshot_invalid'
        if self.day != self.latched_day:
            return 'snapshot_before_day_roll'
        if not self.clock_sound:
            return 'snapshot_refused_clock'
        if d.source == 'derived':
            self.day_start_proved = False
            self.day_start_source = 'derived'
            self.protection_counts['snapshots_derived'] += 1
            return 'day_start_derived_not_proved'
        rebased = self.day_start_source in ('awaiting_snapshot', 'missed_midnight', 'derived',
                                            'clock_unsound')
        self.day_start = d.cents
        self.day_start_proved = True
        self.day_start_source = 'proved'
        if rebased:
            # The snapshot is this day's baseline, so the peak cannot be inherited from yesterday.
            self.equity = self.peak = d.cents
            if self.drawdown and d.cents * 100 > d.cents * 90:
                pass                                        # Latches only clear on a proved roll.
        return 'day_start_snapshot_proved'

    # --- arming -----------------------------------------------------------------------------------
    def _intent(self, d: Intent) -> str:
        outcome = super()._intent(d)
        if outcome == 'intent_armed':
            self.rearmed = True                          # Only a proved arming clears suppression.
        return outcome

    def _new_day(self, d) -> str:
        outcome = super()._new_day(d)
        if outcome == 'day_rolled_latches_reset':
            # Yesterday's capital movements re-based yesterday. A new day starts from the supplied
            # base again and waits for its own proved snapshot before an entry may be evaluated.
            self.day_start = self.base_day_start
            self.target = self.base_target
            self.day_start_proved = False
            self.day_start_source = 'awaiting_snapshot'
        return outcome

    # --- review ---------------------------------------------------------------------------------------
    def review(self, *, fault=False) -> dict:
        view = super().review(fault=fault)
        view.update(
            account_mode=self.account_mode, opposite=self.opposite,
            mode_approved=(self.account_mode == APPROVED_MODE and self.opposite == APPROVED_OPPOSITE
                           and not fault),
            dependencies={name: self.dependencies[name] for name in DEPENDENCIES},
            impaired=list(self.impaired()),
            startup=self.startup, rearmed=self.rearmed,
            day_start_proved=self.day_start_proved and not fault,
            day_start_source=self.day_start_source,
            movements=list(self.movements), protection_counts=dict(self.protection_counts),
        )
        view['gates'] = self.base_gates()
        view['status'] = 'blocked' if view['gates'] else 'gates_green_no_send_path'
        return view
