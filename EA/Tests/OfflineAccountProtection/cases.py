"""The synthetic protection week: capital, snapshots, restarts, mode and impaired dependencies.

Every number here is fictional. The week exists to show what the protection review refuses, and
why: money moving in and out, a missed day-start snapshot, a restart across midnight with no
ticks, an install that must not trade, an unapproved account mode, and dependencies going away.
Nothing in it is broker evidence, and nothing in it can send an order.
"""

from EA.Tests.OfflineAccountProtection.journal import anchor, consolidated, event as event_row
from EA.Tests.OfflineAccountProtection.protection import DEPENDENCIES, ProtectionBook
from EA.Tests.OfflineSafetyGates.cases import (
    BTCUSD, DAY_START_CENTS, ETHUSD, FXGOLD, GOOD_KEYS, OFFSET_MIN, TARGET_CENTS, Week as GateWeek,
    day_of, server,
)
from EA.Tests.OfflineSafetyGates.gates import CAPS, MAX_AGE_S, MAX_JUMP_S, SESSION_MAX_AGE_S

TITLE = 'Offline account protection: one synthetic week'
SUBTITLE = ('Capital movements, day-start snapshots, restarts across midnight, install suppression, '
            'account mode and impaired dependencies over the same fictional week. Refusals only: no '
            'terminal, no broker, no order and no send path exists here.')


class Week(GateWeek):
    """The D-038 week builder, extended with the protection observations."""

    def startup(self, kind: str) -> None:
        self.add('startup', kind=kind)

    def capital(self, kind: str, cents: int) -> None:
        self.add('capital', kind=kind, cents=cents)

    def mode(self, account: str, opposite: str) -> None:
        self.add('account_mode', account=account, opposite=opposite)

    def raw(self, kind: str, **data) -> int:
        """Append a row whose facts may include a field called 'name'."""
        data['at_s'] = self.at
        self.at += 1
        self.rows.append(dict(name=kind, data=data))
        return len(self.rows) - 1

    def dep(self, dependency: str, state: str) -> None:
        self.raw('dependency', **{'name': dependency, 'state': state})

    def snap(self, cents: int, source: str) -> None:
        self.add('snapshot', cents=cents, source=source)

    def all_ok(self) -> None:
        for name in DEPENDENCIES:
            self.dep(name, 'ok')

    def reprove(self, symbol: str = FXGOLD, bid: int = 108_000, ask: int = 108_004) -> None:
        """A startup drops freshness, so the session and the price must be proved again."""
        self.prove(symbol, bid=bid, ask=ask)

    def build(self) -> list[dict]:
        w = self

        w.section('1 Wednesday, approved and proved',
                  'The account mode is read as retail hedging with opposite-position permission '
                  'granted, every dependency reports healthy, the day-start snapshot is proved, and '
                  'the session and price are current. Only then does a hypothetical entry review '
                  'fit and the week arm. A send intent is still refused outright.')
        w.add('clock', server_s=w.server_s)
        w.mode('hedging', 'granted')
        w.all_ok()
        w.add('permission', state='present')
        w.config()
        w.add('audit', day=100, digest='%016x' % (100 * 7919))
        w.snap(DAY_START_CENTS, 'proved')
        w.add('feed', symbol=FXGOLD, mode='open')
        w.add('quote', symbol=FXGOLD, bid=108_000, ask=108_004)
        w.add('mark', equity_cents=DAY_START_CENTS)
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.add('intent', kind='arm', symbol=FXGOLD)
        w.add('intent', kind='send', symbol=FXGOLD)

        w.section('2 Money moves, the day re-bases',
                  'A deposit and then a withdrawal re-base day-start equity, the target, the peak '
                  'and equity together, so neither is ever booked as strategy profit or loss. A '
                  'withdrawal that would empty the day is refused and changes nothing, and a '
                  'movement offered while the clock is unsound is refused too. An equity mark '
                  'afterwards is compared with the re-based peak, so a 7.7 percent dip after a '
                  'withdrawal is not mistaken for the 20 percent fall the old peak would imply. A '
                  'bigger balance is not a bigger cap: an intensity override is still refused.')
        w.capital('deposit', 5_000)
        w.add('mark', equity_cents=15_000)
        w.capital('withdrawal', 2_000)
        w.add('quote', symbol=FXGOLD, bid=108_010, ask=108_014)
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.capital('withdrawal', 99_000)
        w.add('clock', server_s=w.server_s + 900)                 # Unsound until resynced.
        w.capital('deposit', 1_000)
        w.add('resync', server_s=w.server_s + 1)
        w.server_s += 1
        w.add('mark', equity_cents=13_000)
        w.add('mark', equity_cents=12_000)   # A 7.7% dip from the re-based peak: no latch.
        w.add('intensity', level=2)          # A bigger balance is not a bigger cap.
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.add('quote', symbol=FXGOLD, bid=108_020, ask=108_024)
        w.add('intent', kind='close_eval', symbol=FXGOLD)

        w.section('3 A dependency goes away',
                  'An impaired notification path, then an impaired disk, each disarm the week and '
                  'stop new entries. Managing the exposure already on the book continues: an exit '
                  'review still fits with a current quote. Health is restored one dependency at a '
                  'time and only a proved arming clears the suppression.')
        w.dep('telegram', 'impaired')
        w.add('quote', symbol=FXGOLD, bid=108_030, ask=108_034)
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.add('intent', kind='close_eval', symbol=FXGOLD)
        w.dep('disk', 'unknown')
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.dep('telegram', 'ok')
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.dep('disk', 'ok')
        w.add('permission', state='present')
        w.reprove(bid=108_040, ask=108_044)
        w.add('intent', kind='arm', symbol=FXGOLD)
        w.add('intent', kind='entry_eval', symbol=FXGOLD)

        w.section('4 The account mode is not approved',
                  'A netting reading disarms the week and refuses every entry, and so does hedging '
                  'without the opposite-position permission. Only the approved combination clears '
                  'both mode gates, and even then a fresh arming is needed before an entry review '
                  'fits again.')
        w.mode('netting', 'granted')
        w.add('quote', symbol=FXGOLD, bid=108_050, ask=108_054)
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.add('intent', kind='close_eval', symbol=FXGOLD)
        w.mode('hedging', 'denied')
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.mode('unknown', 'unknown')
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.mode('hedging', 'granted')
        w.reprove(bid=108_060, ask=108_064)
        w.add('intent', kind='arm', symbol=FXGOLD)
        w.add('intent', kind='entry_eval', symbol=FXGOLD)

        w.section('5 A restart across midnight with no ticks',
                  'The process comes back after the day boundary with no ticks and no audit row for '
                  'the new day. Freshness is gone, the day start is unproved, the latches stay '
                  'exactly where the proved day left them, and there is no early drawdown reset. A '
                  'derived snapshot does not repair that, and even a proved arming is refused while '
                  'the day start is unproved. Only an audit row, a proved day roll and a proved '
                  'snapshot bring entries back, and an exit review fits before all of it.')
        w.add('clock', server_s=server(101, 600))                 # Past midnight, unsound leap.
        w.server_s = server(101, 600)
        w.add('resync', server_s=w.server_s + 1)                  # The terminal proves the new day.
        w.server_s += 1
        w.startup('restart')                                      # No ticks, no audit row for 101.
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.snap(12_000, 'derived')                                 # Refused: the day has not rolled.
        w.add('feed', symbol=FXGOLD, mode='open')
        w.add('quote', symbol=FXGOLD, bid=108_070, ask=108_074)
        w.add('intent', kind='close_eval', symbol=FXGOLD)
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.add('audit', day=101, digest='%016x' % (101 * 7919))
        w.add('new_day', day=101)
        w.snap(12_000, 'derived')                                 # Derived does not prove a day.
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.add('permission', state='present')
        w.reprove(bid=108_076, ask=108_080)
        w.add('intent', kind='arm', symbol=FXGOLD)
        w.snap(DAY_START_CENTS, 'proved')
        w.reprove(bid=108_080, ask=108_084)
        w.add('intent', kind='arm', symbol=FXGOLD)
        w.add('intent', kind='entry_eval', symbol=FXGOLD)

        w.section('6 A same-day restart, then an install',
                  'A restart inside the same proved day recovers the day start but still drops '
                  'arming and freshness, so entries wait for a proved arming. An install is treated '
                  'the same way and never trades on its own: the entry review is suppressed until a '
                  'fresh arming succeeds, and a send intent is refused whatever else is proved.')
        w.startup('restart')
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.reprove(bid=108_090, ask=108_094)
        w.add('intent', kind='arm', symbol=FXGOLD)
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.startup('install')
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.add('intent', kind='send', symbol=FXGOLD)
        w.reprove(bid=108_100, ask=108_104)
        w.add('intent', kind='arm', symbol=FXGOLD)
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.add('mark', equity_cents=DAY_START_CENTS)
        if w.sections:
            w.sections[-1]['last'] = len(w.rows) - 1
        return w.rows


SUMMARY = {
    'startup': lambda d: f"process {d['kind']}",
    'capital': lambda d: f"{d['kind']} {d['cents']}c",
    'account_mode': lambda d: f"account mode {d['account']}/{d['opposite']}",
    'dependency': lambda d: f"{d['name']} {d['state']}",
    'snapshot': lambda d: f"day-start snapshot {d['source']} {d['cents']}c",
}


def rows() -> list[dict]:
    return Week().build()


def frames() -> list[dict]:
    """One rendered snapshot per supplied observation, replayed in order."""
    from EA.Tests.OfflineSafetyGates.cases import SUMMARY as BASE_SUMMARY
    from EA.Tests.OfflineSafetyGates.journal import _week
    events = rows()
    specs, opened_s, opened_server_s, day_start, target = _week(events)
    book = ProtectionBook(specs, opened_s, opened_server_s, day_start, target)
    table = dict(BASE_SUMMARY)
    table.update(SUMMARY)
    out = []
    for index, row in enumerate(events[1:], start=1):
        ev = event_row(row, opened_s)
        outcome = book.observe(ev)
        view = book.review()
        out.append(dict(index=index, at_s=ev.at_s, name=row['name'], outcome=outcome,
                        summary=table[row['name']](dict(row['data'])),
                        server_s=view['server_s'], day=view['day'], weekday=view['weekday'],
                        latched_day=view['latched_day'], gates=view['gates'],
                        clock=view['clock'], permission=view['permission'], armed=view['armed'],
                        config_ok=view['config_ok'], config_problem=view['config_problem'],
                        audit_ok=view['audit_ok'], drawdown=view['drawdown'],
                        target_hit=view['target_hit'], equity_cents=view['equity_cents'],
                        peak_cents=view['peak_cents'], day_start_cents=view['day_start_cents'],
                        target_cents=view['target_cents'], status=view['status'],
                        account_mode=view['account_mode'], opposite=view['opposite'],
                        mode_approved=view['mode_approved'], dependencies=view['dependencies'],
                        impaired=view['impaired'], startup=view['startup'], rearmed=view['rearmed'],
                        day_start_proved=view['day_start_proved'],
                        day_start_source=view['day_start_source'], movements=view['movements'],
                        symbols=view['symbols'], counts=view['counts'],
                        protection_counts=view['protection_counts'],
                        intent=view['last_intent'], intent_now=row['name'] == 'intent'))
    return out


def payload() -> dict:
    """Everything the review file renders: the supplied week, its sections and the proof rows."""
    week = Week()
    events = week.build()
    book = anchor(events)
    facts, review = consolidated(book, events)
    return dict(title=TITLE, subtitle=SUBTITLE, facts=facts, review=review, view=book.review(),
                events=events, sections=week.sections, frames=frames(),
                dependencies=list(DEPENDENCIES),
                caps=dict(per_entry_percent=CAPS[0], aggregate_percent=CAPS[1],
                          projected_margin_percent=CAPS[2]),
                limits=dict(max_age_s=MAX_AGE_S, session_max_age_s=SESSION_MAX_AGE_S,
                            max_jump_s=MAX_JUMP_S, offset_min=OFFSET_MIN))
