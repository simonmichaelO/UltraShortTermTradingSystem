"""The synthetic gate week: one supplied session table walked from Wednesday to Tuesday.

Every number here is fictional. The week exists to show what the gate review refuses, and why:
maintenance and weekend sessions, an outage across a day boundary, stale quotes after a reopen, a
revoked arming permission, malformed config, a missing audit row, latched drawdown and target, and
an intensity level that tries to lift the caps. Nothing in it is broker evidence, and nothing in it
can send an order.
"""

from dataclasses import dataclass

from EA.Tests.OfflineSafetyGates.gates import (
    CAPS, DAY_S, MAX_AGE_S, MAX_JUMP_S, SESSION_MAX_AGE_S, GateBook, keys_hash_of,
)
from EA.Tests.OfflineSafetyGates.journal import _anchor, _event, _week, consolidated

OFFSET_MIN = 180                 # Supplied fictional server offset from UTC, in minutes.
DAY_START_CENTS = 10_000         # $100.00 of fictional equity at the start of the latched day.
TARGET_CENTS = 16_000            # $160.00 target equality case from the checklist.
OPENED_AT_S = 1_000              # The fixture's own monotone second counter.
FXGOLD, BTCUSD, ETHUSD = 'FXGOLD', 'BTCUSD', 'ETHUSD'
GOOD_KEYS = ('account_mode', 'audit_salt', 'risk_caps', 'session_table', 'symbol_map')
TITLE = 'Offline safety gates: one synthetic week'
SUBTITLE = ('Session, clock, permission, config, audit and latch gates across six fictional server '
            'days. Refusals only: no terminal, no broker, no order and no send path exists here.')


def server(day: int, second_in_day: int) -> int:
    """The absolute server second for a supplied day number and second inside that server day."""
    return day * DAY_S - OFFSET_MIN * 60 + second_in_day


def day_of(server_s: int) -> int:
    return (server_s + OFFSET_MIN * 60) // DAY_S


class Week:
    """Builds the journal rows with a monotone fixture clock and explicit server-clock jumps."""

    def __init__(self) -> None:
        self.rows: list[dict] = []
        self.sections: list[dict] = []
        self.at = OPENED_AT_S
        self.server_s = server(100, 36_000)        # Wednesday, 10:00 server time.
        self.rows.append(dict(name='anchor', data=dict(
            specs=[
                dict(symbol=FXGOLD, weekdays=[0, 1, 2, 3, 4],
                     windows=[dict(start_s=0, end_s=DAY_S)], offset_min=OFFSET_MIN),
                dict(symbol=BTCUSD, weekdays=[0, 1, 2, 3, 4, 5, 6],
                     windows=[dict(start_s=0, end_s=DAY_S)], offset_min=OFFSET_MIN),
                dict(symbol=ETHUSD, weekdays=[0, 1, 2, 3, 4, 6],
                     windows=[dict(start_s=3_600, end_s=82_800)], offset_min=OFFSET_MIN),
            ],
            week_opened=dict(at_s=OPENED_AT_S, server_s=self.server_s),
            day_start_equity=DAY_START_CENTS, target_equity=TARGET_CENTS)))

    # --- helpers -----------------------------------------------------------------------------
    def add(self, name: str, **data) -> int:
        data['at_s'] = self.at
        self.at += 1
        self.rows.append(dict(name=name, data=data))
        return len(self.rows) - 1

    def section(self, title: str, note: str) -> None:
        if self.sections:
            self.sections[-1]['last'] = len(self.rows) - 1
        self.sections.append(dict(title=title, note=note, first=len(self.rows),
                                  last=len(self.rows) - 1))

    def jump(self, server_s: int) -> None:
        """A restart: the observed clock leaps, is refused, then is resynced from the terminal."""
        assert server_s - self.server_s > MAX_JUMP_S
        self.add('clock', server_s=server_s)
        self.server_s = server_s
        self.add('resync', server_s=server_s + 1)
        self.server_s += 1

    def tick(self, step: int = 1) -> None:
        """Advance both clocks by a believable amount inside one session."""
        assert 1 <= step <= MAX_JUMP_S
        self.add('clock', server_s=self.server_s + step)
        self.server_s += step

    def open_day(self, day: int, second_in_day: int) -> None:
        self.jump(server(day, second_in_day))
        self.add('audit', day=day, digest='%016x' % (day * 7919))
        self.add('new_day', day=day)

    def prove(self, symbol: str, mode: str = 'open', bid: int = 108_000, ask: int = 108_004) -> None:
        self.add('feed', symbol=symbol, mode=mode)
        self.add('quote', symbol=symbol, bid=bid, ask=ask)

    def config(self, keys=GOOD_KEYS, digest: str | None = None) -> None:
        self.add('config', keys=list(keys), keys_hash=digest or keys_hash_of(keys))

    # --- the week ----------------------------------------------------------------------------
    def build(self) -> list[dict]:
        w = self

        w.section('1 Wednesday, everything proved',
                  'The clock, the arming permission, the config bundle, the audit row, a current '
                  'feed and a current quote are all present, so a hypothetical entry review fits '
                  'and the week can be armed. A review requested before any feed exists is refused '
                  'for stale session evidence, and the send intent is refused outright: this '
                  'fixture has no send path at all.')
        w.add('clock', server_s=w.server_s)                       # Re-observed opening second.
        w.add('permission', state='present')
        w.config()
        w.add('audit', day=100, digest='%016x' % (100 * 7919))
        w.add('intent', kind='entry_eval', symbol=ETHUSD)         # Before any ETHUSD feed exists.
        w.add('feed', symbol=FXGOLD, mode='open')
        w.add('feed', symbol=BTCUSD, mode='open')
        w.add('feed', symbol=ETHUSD, mode='open')
        w.add('mark', equity_cents=DAY_START_CENTS)
        w.add('quote', symbol=FXGOLD, bid=108_000, ask=108_004)
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.add('intent', kind='arm', symbol=FXGOLD)
        w.add('intensity', level=1)
        w.add('intent', kind='send', symbol=FXGOLD)
        w.add('quote', symbol=BTCUSD, bid=6_400_000, ask=6_400_400)
        w.add('quote', symbol=ETHUSD, bid=310_000, ask=310_060)
        w.add('intent', kind='entry_eval', symbol=ETHUSD)

        w.section('2 Friday close-out and maintenance',
                  'The terminal reports close-only while the supplied table still says open, so the '
                  'disagreement is named. An entry review is refused, an exit review still fits '
                  'because closing is the safe direction, and once the feed reports maintenance '
                  'even the exit review is refused.')
        w.open_day(102, 75_540)                                   # 20:59 server time.
        w.add('permission', state='present')
        w.prove(FXGOLD)
        w.add('mark', equity_cents=DAY_START_CENTS)
        w.add('intent', kind='arm', symbol=FXGOLD)
        w.add('feed', symbol=FXGOLD, mode='close_only')
        w.add('quote', symbol=FXGOLD, bid=108_010, ask=108_014)
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.add('intent', kind='close_eval', symbol=FXGOLD)
        w.tick(2)
        w.add('feed', symbol=FXGOLD, mode='maintenance')
        w.add('quote', symbol=FXGOLD, bid=108_020, ask=108_024)
        w.add('intent', kind='close_eval', symbol=FXGOLD)

        w.section('3 Saturday, the weekend split and the latches',
                  'The table closes FX and gold and the terminal agrees, while it reports an open '
                  'crypto feed for a symbol whose table row is closed, so the stricter reading '
                  'wins. Equity is walked to one cent above the ten percent floor, then through it, '
                  'and the latch is proved to stop entries without stopping exits. The target is '
                  'then hit at exact equality and stays latched when equity falls back.')
        w.open_day(103, 43_200)                                   # Saturday noon.
        w.add('permission', state='present')
        w.add('feed', symbol=FXGOLD, mode='session_closed')
        w.add('quote', symbol=FXGOLD, bid=108_030, ask=108_034)
        w.add('feed', symbol=ETHUSD, mode='open')
        w.add('feed', symbol=BTCUSD, mode='open')
        w.add('quote', symbol=BTCUSD, bid=6_410_000, ask=6_410_400)
        w.add('intent', kind='entry_eval', symbol=BTCUSD)
        w.add('intent', kind='entry_eval', symbol=ETHUSD)
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.add('mark', equity_cents=15_000)                        # Peak of the fictional day.
        w.add('mark', equity_cents=13_501)                        # One cent above the floor.
        w.add('mark', equity_cents=13_400)                        # At the floor: latch.
        w.add('quote', symbol=BTCUSD, bid=6_410_100, ask=6_410_500)
        w.add('intent', kind='entry_eval', symbol=BTCUSD)
        w.add('quote', symbol=BTCUSD, bid=6_410_200, ask=6_410_600)
        w.add('intent', kind='close_eval', symbol=BTCUSD)
        w.add('mark', equity_cents=TARGET_CENTS)                  # Target equality.
        w.add('mark', equity_cents=15_000)                        # Falling back does not unlatch.
        w.add('quote', symbol=BTCUSD, bid=6_410_300, ask=6_410_700)
        w.add('intent', kind='entry_eval', symbol=BTCUSD)

        w.section('4 Outage across the Sunday boundary',
                  'The observed clock leaps, the week goes unsound and disarmed, and quotes, '
                  'backups and the day roll are all refused. Only a resync plus a fresh audit row '
                  'lets the latches reset. A restore is then attempted with a wrong digest, for a '
                  'day that was never backed up, and finally with the digest the backup really '
                  'filed.')
        w.add('clock', server_s=server(104, 43_200))              # Leap, not yet resynced.
        w.server_s = server(104, 43_200)
        w.add('feed', symbol=BTCUSD, mode='open')
        w.add('quote', symbol=BTCUSD, bid=6_420_000, ask=6_420_400)
        w.add('backup')
        w.add('intent', kind='entry_eval', symbol=BTCUSD)
        w.add('intent', kind='close_eval', symbol=BTCUSD)
        w.add('new_day', day=104)
        w.add('resync', server_s=w.server_s + 1)
        w.server_s += 1
        w.add('audit', day=104, digest='%016x' % (104 * 7919))
        w.add('new_day', day=104)
        w.add('permission', state='present')
        w.add('backup')
        w.add('restore', day=104, digest='0' * 16)
        w.add('restore', day=999, digest='0' * 16)
        restore_index = w.add('restore', day=104, digest='0' * 16)

        w.section('5 Monday reopen, then the config and permission attacks',
                  'The table and the feed agree again, but the last FX quote is from Friday, so the '
                  'entry review is refused until a current quote arrives. The arming permission is '
                  'then revoked, which disarms the week immediately, and the config bundle is '
                  'malformed three different ways before a clean bundle clears the gate again. An '
                  'intensity level above one is counted as a refused cap override and the caps '
                  'themselves do not move.')
        w.open_day(105, 36_000)
        w.add('permission', state='present')
        w.config()
        w.add('feed', symbol=FXGOLD, mode='open')
        w.add('intent', kind='entry_eval', symbol=FXGOLD)         # Stale Friday quote.
        w.add('quote', symbol=FXGOLD, bid=108_100, ask=108_104)
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.add('intent', kind='arm', symbol=FXGOLD)
        w.add('permission', state='revoked')
        w.add('quote', symbol=FXGOLD, bid=108_110, ask=108_114)
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.add('permission', state='present')
        w.config(keys=['account_mode', 'account_mode', 'audit_salt', 'risk_caps',
                       'session_table', 'symbol_map'])
        w.add('quote', symbol=FXGOLD, bid=108_120, ask=108_124)
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.config(keys=['risk_caps', 'session_table', 'symbol_map'])
        w.add('quote', symbol=FXGOLD, bid=108_130, ask=108_134)
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.config(keys=list(GOOD_KEYS), digest='f' * 16)
        w.add('quote', symbol=FXGOLD, bid=108_140, ask=108_144)
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.config()
        w.add('intensity', level=3)
        w.add('quote', symbol=FXGOLD, bid=108_150, ask=108_154)
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.add('mark', equity_cents=DAY_START_CENTS)

        w.section('6 Tuesday with no audit row',
                  'The week rolls into a new server day with no audit row for it. The day roll is '
                  'refused, entries and stop amendments are refused for missing audit data, and the '
                  'daily latches stay where the last proved day left them. An exit review still '
                  'fits once a current quote exists: losing the audit trail stops new risk, it does '
                  'not stop managing the risk already on the book.')
        w.jump(server(106, 36_000))                               # No audit row for day 106.
        w.add('new_day', day=106)
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.add('intent', kind='stop_amend_eval', symbol=FXGOLD)
        w.add('intent', kind='close_eval', symbol=FXGOLD)         # Still no current quote.
        w.prove(FXGOLD)
        w.add('intent', kind='close_eval', symbol=FXGOLD)
        w.add('intent', kind='entry_eval', symbol=FXGOLD)

        # Fill the honest restore digest from a replay of the prefix, which is deterministic.
        digest = _anchor(w.rows[:restore_index]).backups[104]
        at_s = w.rows[restore_index]['data']['at_s']
        w.rows[restore_index] = dict(name='restore', data=dict(at_s=at_s, day=104, digest=digest))
        if w.sections:
            w.sections[-1]['last'] = len(w.rows) - 1
        return w.rows


def rows() -> list[dict]:
    return Week().build()


SUMMARY = {
    'clock': lambda d: f"server second {d['server_s']}",
    'resync': lambda d: f"resynced to {d['server_s']}",
    'feed': lambda d: f"{d['symbol']} reports {d['mode']}",
    'quote': lambda d: f"{d['symbol']} {d['bid']}/{d['ask']}",
    'mark': lambda d: f"equity {d['equity_cents']}c",
    'permission': lambda d: f"arming permission {d['state']}",
    'config': lambda d: f"{len(d['keys'])} config keys",
    'audit': lambda d: f"audit row for day {d['day']}",
    'backup': lambda d: 'daily state backed up',
    'restore': lambda d: f"restore day {d['day']}",
    'new_day': lambda d: f"roll to day {d['day']}",
    'intensity': lambda d: f"intensity level {d['level']}",
    'intent': lambda d: f"{d['kind']} on {d['symbol']}",
}


def frames() -> list[dict]:
    """One rendered snapshot per supplied observation, replayed in order."""
    events = rows()
    specs, opened_s, opened_server_s, day_start, target = _week(events)
    b = GateBook(tuple(specs), opened_s, opened_server_s, day_start, target)
    out = []
    for index, row in enumerate(events[1:], start=1):
        event = _event(row, opened_s)
        outcome = b.observe(event)
        view = b.review()
        data = row['data']
        out.append(dict(index=index, at_s=event.at_s, name=row['name'], outcome=outcome,
                        summary=SUMMARY[row['name']]({k: v for k, v in data.items()}),
                        server_s=view['server_s'], day=view['day'], weekday=view['weekday'],
                        latched_day=view['latched_day'], gates=view['gates'],
                        clock=view['clock'], permission=view['permission'], armed=view['armed'],
                        config_ok=view['config_ok'], config_problem=view['config_problem'],
                        audit_ok=view['audit_ok'], drawdown=view['drawdown'],
                        target_hit=view['target_hit'], equity_cents=view['equity_cents'],
                        peak_cents=view['peak_cents'], status=view['status'],
                        symbols=view['symbols'], counts=view['counts'],
                        intent=view['last_intent'], intent_now=row['name'] == 'intent'))
    return out


def payload() -> dict:
    """Everything the review file renders: the supplied week, its sections and the proof rows."""
    week = Week()
    events = week.build()
    book = _anchor(events)
    facts, review = consolidated(book, events)
    return dict(title=TITLE, subtitle=SUBTITLE, facts=facts, review=review, view=book.review(),
                events=events, sections=week.sections, frames=frames(),
                caps=dict(per_entry_percent=CAPS[0], aggregate_percent=CAPS[1],
                          projected_margin_percent=CAPS[2]),
                limits=dict(max_age_s=MAX_AGE_S, session_max_age_s=SESSION_MAX_AGE_S,
                            max_jump_s=MAX_JUMP_S, offset_min=OFFSET_MIN))
