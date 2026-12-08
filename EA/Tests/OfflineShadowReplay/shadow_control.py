"""Fictional account controls, computed without reading the paper tape or ledger."""

from dataclasses import dataclass

from EA.Tests.OfflineEntryControl.entry_control_fixture import AccountMark, EntryControl, SCOPE


@dataclass(frozen=True, slots=True)
class ControlMark:
    second: int
    requested: str
    effective: str
    reason: str
    equity_cents: int
    peak_cents: int
    target: bool
    drawdown: bool


def control_tape(duration: int, profile: str = 'drawdown') -> tuple[ControlMark, ...]:
    """Supply independent, invented marks to the existing D-022 entry-control model.

    There is no book adapter here: availability of reconciliation is a test fact.
    Even 'control_clear' means no-send; no real account or market gates were evaluated.
    """
    if type(duration) is not int or not 2 <= duration <= 360 or profile not in ('drawdown', 'target', 'off'):
        raise ValueError('Invalid fictional control tape.')
    marks = []
    model = EntryControl()
    requested = 'Off / Paper'
    for second in range(duration):
        if second == 100 and profile != 'off':
            model = EntryControl.restore(model.checkpoint())
        equity = 10_000
        if profile != 'off' and second >= 190:
            equity = 15_000 if second < 205 else (9_000 if second < 212 else 13_000)
            if profile == 'target' and second >= 205:
                equity = 160_000 if second < 212 else 155_000
        if not model.observe(AccountMark(SCOPE, second, equity, True, True, second == 0)):
            raise RuntimeError('The fixed account fixture must contain a verified day.')
        if second == 0 or (second == 155 and profile != 'off'):
            model.reconcile_fixture(True)
        if profile != 'off' and second in (60, 100, 165, 220):
            requested = 'On / Auto'
            model.arm_auto()
        if second == 285:
            requested = 'Off / Paper'
            model.turn_off()
        vetoes = model.risk_vetoes()
        armed = not model.entry_control_vetoes()
        if 'daily_drawdown' in vetoes:
            effective, reason = 'Daily lock', 'daily_drawdown'
        elif 'daily_target' in vetoes:
            effective, reason = 'Daily lock', 'daily_target'
        elif vetoes:
            effective, reason = 'Recovery pending', vetoes[0]
        elif armed:
            effective, reason = 'Auto · fixture only', 'control_clear'
        else:
            effective = 'Off confirmed'
            reason = 'manual_off' if requested == 'Off / Paper' else 'fresh_arm_required'
        day = model.day
        marks.append(ControlMark(second, requested, effective, reason, day.last_equity_cents,
                                 day.peak_cents, day.target_latched, day.drawdown_latched))
    return tuple(marks)
