"""Prove the D-042 symbol-specification suite actually fails when a specification rule is weakened.

Each mutation below breaks exactly one guarantee of the slice: an instrument name that leaves the
binding set, a family that loses a member, a specification field that stops being required, a
vocabulary word that stops being refused, a freshness window that moves, an offset that is copied
instead of measured, an advertised figure that wins its own dispute, a disputed offset that keeps
the weekday it should withdraw, a Calendar disagreement that keeps the agreement it should clear,
an advertised or absent field that counts as observed, a stale reading that counts as fresh, a
quote session read as the trade session, a closed market read as an open one, an overnight window
that stops wrapping, a maintenance day that stops blocking, a midnight that names the wrong weekday
or lands outside its window, a swap rollover or a maintenance reopening accepted as a daily reset,
a supplied name matched with case folding, blocking reasons reported out of their fixed
order, a derived weekday or minute computed from the wrong arithmetic, a journal that no longer
notices a tampered event or review row or a stale write time, an envelope whose second disagrees
with its fact, and a review file whose compact rows no longer match the reducer's own answer.

A mutation only counts as caught when the suite still collects every test (so the failure is an
assertion about behaviour, not an import or syntax accident), exits non-zero, and names the failing
test methods.

Fifteen guards in this slice are deliberately *not* mutated as load bearing, because each was
verified inert by mutation before being excluded. They restate what the reducer already guarantees
during a replay of the pristine fixture, or they sit behind a digest the tamper tests trip first:
no supplied or tampered row stream can reach them without failing an earlier check.

  * R1-R14 `anchor`'s per-step cross-checks: a refused reading records nothing, a proved offset is
    the measured pair and also proves a weekday, a disputed offset withdraws the weekday, a proved
    midnight advances the day by exactly one and names the next weekday, a swap rollover never
    advances the day, a recorded field or session is recorded exactly as read, an in-scope
    instrument has no blocking reason and an open market, an out-of-scope instrument names at least
    one reason, every judgement is counted once, the proved day is one of the seven weekdays, a
    weekday only follows a proved offset, and only a canonical instrument holds evidence. The
    reducer makes every one of these true on the pristine week, so removing the check changes
    nothing a test can observe.
  * R15 `review`'s copy of the evidence list. Nothing mutates an evidence entry after appending
    it, so returning the list itself rather than a copy changes no answer a test can observe.

Nothing here connects to a terminal, reads a broker, inspects a symbol, opens the Calendar, places
an order or sends anything: every source file is restored from an in-memory pristine copy and
hash-verified in a `finally` block.

Run:  PYTHONPATH=Backend python3.13 -B -m EA.Tests.OfflineSymbolSpecification.mutation_battery
"""

import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SUITE = 'EA/Tests/OfflineSymbolSpecification'
HERE = ROOT / SUITE
SPEC, JOURNAL, CASES = (HERE / n for n in ('specification.py', 'journal.py', 'cases.py'))
FILES = (SPEC, JOURNAL, CASES)
EXPECTED_TESTS = 112
# Output that means the harness itself broke rather than the suite catching a mutation.
HARNESS_BREAKAGE = ('ModuleNotFoundError', 'SyntaxError', 'IndentationError', 'NO TESTS RAN')

MUTATIONS = (
    # --- the binding set and the vocabularies every refusal names ---------------------------------
    ('ether leaves the binding set', SPEC,
     "INSTRUMENTS = ('AUDUSD', 'EURUSD', 'GBPUSD', 'NZDUSD', 'USDCAD', 'USDCHF', 'USDJPY', 'XAUUSD',\n"
     "               'BTCUSD', 'ETHUSD')",
     "INSTRUMENTS = ('AUDUSD', 'EURUSD', 'GBPUSD', 'NZDUSD', 'USDCAD', 'USDCHF', 'USDJPY', 'XAUUSD',\n"
     "               'BTCUSD')"),
    ('bitcoin is filed under metals', SPEC,
     "    'metal': ('XAUUSD',),\n    'crypto': ('BTCUSD', 'ETHUSD'),",
     "    'metal': ('XAUUSD', 'BTCUSD'),\n    'crypto': ('ETHUSD',),"),
    ('a required specification field stops being required', SPEC,
     "INTEGER_FIELDS = ('contract_size', 'volume_min_e6', 'volume_step_e6', 'volume_max_e6', 'digits',\n"
     "                  'point_e6')",
     "INTEGER_FIELDS = ('contract_size', 'volume_min_e6', 'volume_step_e6', 'volume_max_e6',\n"
     "                  'digits')"),
    ('an unavailable field stops being a named word', SPEC,
     "AVAILABILITY = ('present', 'absent', 'unavailable')",
     "AVAILABILITY = ('present', 'absent')"),
    ('an advertised source stops being a named word', SPEC,
     "SOURCES = ('observed', 'advertised')",
     "SOURCES = ('observed',)"),
    ('the trade session stops being a session kind', SPEC,
     "SESSION_KINDS = ('quote', 'trade')",
     "SESSION_KINDS = ('quote',)"),
    ('the server week starts on tuesday', SPEC,
     "DAYS = ('monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday')",
     "DAYS = ('tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday', 'monday')"),
    ('netting stops being an account mode', SPEC,
     "ACCOUNT_MODES = ('hedging', 'netting', 'unproved')",
     "ACCOUNT_MODES = ('hedging', 'unproved')"),
    ('a denied permission stops being a named word', SPEC,
     "PERMISSIONS = ('granted', 'denied', 'unproved')",
     "PERMISSIONS = ('granted', 'unproved')"),
    ('ambiguous terms stop being a named word', SPEC,
     "TERMS = ('verified', 'unverified', 'ambiguous')",
     "TERMS = ('verified', 'unverified')"),
    ('an advertised midnight stops being a named source', SPEC,
     "MIDNIGHT_SOURCES = ('broker_server', 'swap_rollover', 'maintenance_reopen', 'advertised')",
     "MIDNIGHT_SOURCES = ('broker_server', 'swap_rollover', 'maintenance_reopen')"),
    # --- the freshness windows ---------------------------------------------------------------------
    ('a specification reading one second past a day counts as fresh', SPEC,
     'SPEC_MAX_AGE_S = DAY_S       # a specification field, a weekly session window or a notice',
     'SPEC_MAX_AGE_S = DAY_S + 1   # a specification field, a weekly session window or a notice'),
    ('a Calendar reading 31 s old counts as fresh', SPEC,
     'CALENDAR_MAX_AGE_S = 30      # a Calendar tab reading, which the design treats as short-lived',
     'CALENDAR_MAX_AGE_S = 31      # a Calendar tab reading, which the design treats as short-lived'),
    ('an offset measured 4 s ago counts as fresh', SPEC,
     'OFFSET_MAX_AGE_S = 3         # a paired local/server timestamp measurement',
     'OFFSET_MAX_AGE_S = 4         # a paired local/server timestamp measurement'),
    ('a midnight observation is never too old', SPEC,
     'MIDNIGHT_MAX_AGE_S = 60      # a broker-server midnight observation, which must be reported promptly',
     'MIDNIGHT_MAX_AGE_S = 600_000  # a broker-server midnight observation, which must be reported promptly'),
    ('a midnight may land anywhere inside the day it names', SPEC,
     'MIDNIGHT_WINDOW_S = 60',
     'MIDNIGHT_WINDOW_S = DAY_S'),
    ('a swap charge above one million cents is accepted', SPEC,
     'MAX_CENTS = 1_000_000',
     'MAX_CENTS = 2_000_000_000'),
    # --- the server clock ---------------------------------------------------------------------------
    ('the offset is measured backwards', SPEC,
     '        derived = d.server_s - d.local_s',
     '        derived = d.local_s - d.server_s'),
    ('an advertised figure that disagrees no longer disputes', SPEC,
     '        if d.advertised_s is not None and d.advertised_s != derived:',
     '        if False:'),
    ('a disputed offset keeps the derived weekday', SPEC,
     'advertised_s=d.advertised_s)\n            self.day = None',
     '                               advertised_s=d.advertised_s)'),
    ('a proved offset derives the previous weekday', SPEC,
     '        self.day = self.day_name(d.at_s)',
     '        self.day = self.day_name(d.at_s - DAY_S)'),
    ('the derived weekday is one day ahead of the clock', SPEC,
     '        return DAYS[((server - self.day_zero_s) // DAY_S) % 7]',
     '        return DAYS[(((server - self.day_zero_s) // DAY_S) + 1) % 7]'),
    ('the minute of the server day divides by 61', SPEC,
     '        return (server - self.day_zero_s) % DAY_S // 60',
     '        return (server - self.day_zero_s) % DAY_S // 61'),
    ('the server second forgets the measured offset', SPEC,
     '        return at_s + self.offset[\'seconds\']',
     '        return at_s'),
    ('a reading dated after its arrival is fresh', SPEC,
     "        if gap < 0:\n            return 'future'",
     '        if False:\n            return \'future\''),
    ('a reading is never too old', SPEC,
     "        if gap > window:\n            return 'stale'",
     '        if False:\n            return \'stale\''),
    # --- the Calendar --------------------------------------------------------------------------------
    ('a Calendar disagreement keeps the agreement it should clear', SPEC,
     '            self.calendar = dict(day=None, at_s=d.at_s, observed_s=d.observed_s)',
     '            self.calendar = dict(day=d.day, at_s=d.at_s, observed_s=d.observed_s)'),
    ('a Calendar reading is adopted before any offset is proved', SPEC,
     "        if self.offset['state'] != 'proved':\n            self.refusals.append(dict(at_s=d.at_s, kind='calendar', reason='offset_unproved',",
     "        if False:\n            self.refusals.append(dict(at_s=d.at_s, kind='calendar', reason='offset_unproved',"),
    # --- specification fields ------------------------------------------------------------------------
    ('an advertised field counts as observed', SPEC,
     "        if d.source != 'observed':\n            self.counts['fields_advertised'] += 1",
     "        if False:\n            self.counts['fields_advertised'] += 1"),
    ('an absent field reads as merely unread', SPEC,
     "        if entry['availability'] != 'present':\n            return entry['availability']",
     "        if entry['availability'] != 'present':\n            return 'unread'"),
    ('a stale field reads as observed', SPEC,
     "        if at_s - entry['observed_s'] > SPEC_MAX_AGE_S:\n            return 'stale'",
     "        if at_s - entry['observed_s'] > SPEC_MAX_AGE_S:\n            return 'observed'"),
    ('a restrictive trade mode no longer blocks new entries', SPEC,
     "                and mode['value'] != 'full'):",
     "                and mode['value'] not in ('full', 'close_only')):"),
    # --- sessions and maintenance ---------------------------------------------------------------------
    ('an advertised session counts as observed', SPEC,
     "        if d.source != 'observed':\n            self.counts['sessions_advertised'] += 1",
     "        if False:\n            self.counts['sessions_advertised'] += 1"),
    ('a market observed closed all day reads as open', SPEC,
     "        if entry['open_minute'] == entry['close_minute']:\n            return 'closed'",
     "        if entry['open_minute'] == entry['close_minute']:\n            return 'open'"),
    ('the market state reads the quote session instead of the trade session', SPEC,
     "        entry = self.sessions[symbol].get((day, 'trade'))",
     "        entry = self.sessions[symbol].get((day, 'quote'))"),
    ('an overnight session window stops wrapping past midnight', SPEC,
     "        return 'open' if minute >= entry['open_minute'] or minute < entry['close_minute'] else 'closed'",
     "        return 'open' if minute >= entry['open_minute'] and minute < entry['close_minute'] else 'closed'"),
    ('a maintenance day no longer blocks the market', SPEC,
     '        if day in self.maintenance[symbol]:',
     '        if False:'),
    ('a stale session stops blocking new entries', SPEC,
     "            elif self.age(at_s, entry['observed_s'], SPEC_MAX_AGE_S) != 'fresh':\n                reasons.append(dict(code='session_stale', subject=f'{day}:{kind}'))",
     "            elif False:\n                reasons.append(dict(code='session_stale', subject=f'{day}:{kind}'))"),
    ('a closed market stops blocking new entries', SPEC,
     "        elif state == 'closed':\n            reasons.append(dict(code='session_closed', subject=day))",
     "        elif False:\n            reasons.append(dict(code='session_closed', subject=day))"),
    ('an unobserved session is reported as merely advertised', SPEC,
     "            if entry is None:\n                reasons.append(dict(code='session_unobserved', subject=f'{day}:{kind}'))",
     "            if entry is None:\n                reasons.append(dict(code='session_advertised_only', subject=f'{day}:{kind}'))"),
    # --- the daily reset -------------------------------------------------------------------------------
    ('a midnight may name the weekday already proved', SPEC,
     '        expected = DAYS[(DAY_OF[current] + 1) % 7]',
     '        expected = DAYS[DAY_OF[current]]'),
    ('a midnight outside its window still proves the day', SPEC,
     '        if into_day > MIDNIGHT_WINDOW_S:',
     '        if False:'),
    ('a swap rollover is accepted as a daily reset', SPEC,
     "        if d.source != 'broker_server':",
     '        if False:'),
    ('a proved midnight no longer advances the weekday', SPEC,
     "        self.counts['midnights_proved'] += 1\n        self.day = d.day",
     "        self.counts['midnights_proved'] += 1"),
    ('a proved midnight records no evidence', SPEC,
     "        self._record(d.at_s, 'midnight', dict(day=d.day, source=d.source))",
     '        pass'),
    # --- scope and blocking ----------------------------------------------------------------------------
    ('a supplied name is matched case-insensitively', SPEC,
     "        if type(symbol) is not str or symbol not in INSTRUMENTS:\n            self.counts['unknown_symbols'] += 1\n            self.refusals.append(dict(at_s=at_s, kind=kind, reason='symbol_unknown',\n                                      symbol=symbol if type(symbol) is str else None,\n                                      subject='exact name required'))\n            return None\n        return symbol",
     "        if type(symbol) is not str or symbol.upper() not in INSTRUMENTS:\n            self.counts['unknown_symbols'] += 1\n            self.refusals.append(dict(at_s=at_s, kind=kind, reason='symbol_unknown',\n                                      symbol=symbol if type(symbol) is str else None,\n                                      subject='exact name required'))\n            return None\n        return symbol if symbol in INSTRUMENTS else symbol.upper()"),
    ('an unconfirmed entity stops blocking', SPEC,
     "        if self.entity['name'] is None:",
     '        if False:'),
    ('the account facts are reported in the wrong order', SPEC,
     "        if self.account['mode'] != 'hedging':\n            reasons.append(dict(code='hedging_mode_unproved', subject=self.account['mode']))\n        if self.account['opposite_position'] != 'granted':",
     "        if self.account['opposite_position'] != 'granted':\n            reasons.append(dict(code='hedging_mode_unproved', subject=self.account['mode']))\n        if self.account['mode'] != 'hedging':"),
    ('a scope question is never counted as judged', SPEC,
     "        if reasons:\n            self.counts['out_of_scope'] += 1",
     "        if False:\n            self.counts['out_of_scope'] += 1"),
    # --- the journal -------------------------------------------------------------------------------------
    ('the journal stops noticing a tampered event row', JOURNAL,
     "    if _digest(canonical_json(events)) != meta['head']:\n        raise InvalidCheckpoint('The specification week digest does not match its events.')",
     "    if False:\n        raise InvalidCheckpoint('The specification week digest does not match its events.')"),
    ('the row reader accepts a fractional second', JOURNAL,
     "        if not _integer(d[key]):\n            raise InvalidCheckpoint('Every supplied second, minute and charge is a whole number.')",
     "        if False:\n            raise InvalidCheckpoint('Every supplied second, minute and charge is a whole number.')"),
    ('the row reader accepts an event before the week opened', JOURNAL,
     "    if d['at_s'] < opened_s:\n        raise InvalidCheckpoint('An event cannot precede the week opening.')",
     "    if False:\n        raise InvalidCheckpoint('An event cannot precede the week opening.')"),
    ('the journal never goes stale', JOURNAL,
     'MAX_AGE_S = 3',
     'MAX_AGE_S = 10_000_000'),
    ('the journal stops noticing a tampered review row', JOURNAL,
     "    if not review or _digest(canonical_json(review)) != meta['tail']:",
     '    if False:'),
    ('an envelope whose second disagrees with its fact is accepted', SPEC,
     '            if event.at_s != at_s:',
     '            if False:'),
    ('the anchor stops comparing the proved offset with the one it restates', JOURNAL,
     "    if book.offset['state'] == 'proved' and book.offset['seconds'] != head['offset_s']:",
     '    if False:'),
    # --- the review file's compact rows -------------------------------------------------------------------
    ('the last section stops covering the end of the week', CASES,
     "    if w.sections:\n        w.sections[-1]['last'] = len(w.rows) - 1",
     "    if w.sections:\n        w.sections[-1]['last'] = len(w.rows) - 2"),
    ('the clock columns arrive in a different order', CASES,
     "CLOCK_COLUMNS = ('offset_state', 'offset_seconds', 'offset_advertised', 'offset_local',\n"
     "                 'offset_server', 'day', 'derived_day', 'minute_of_day', 'calendar_day',\n"
     "                 'entity_name', 'entity_terms', 'mode', 'permission')",
     "CLOCK_COLUMNS = ('offset_state', 'offset_seconds', 'offset_advertised', 'offset_local',\n"
     "                 'offset_server', 'derived_day', 'day', 'minute_of_day', 'calendar_day',\n"
     "                 'entity_name', 'entity_terms', 'mode', 'permission')"),
    ('the inventory row drops the blocking count', CASES,
     "INVENTORY_COLUMNS = ('symbol', 'family', 'observed', 'quote', 'trade', 'state', 'scope',\n"
     "                     'blocked')",
     "INVENTORY_COLUMNS = ('symbol', 'family', 'observed', 'quote', 'trade', 'state', 'scope')"),
    ('the inventory row reports an open market as closed', CASES,
     "            cell('quote'), cell('trade'), row['session_state'], 1 if row['in_scope'] else 0,",
     "            cell('quote'), cell('trade'), 'closed' if row['session_state'] == 'open'\n            else row['session_state'], 1 if row['in_scope'] else 0,"),
)

REDUNDANT = (
    ('R1 anchor: a refused reading already records nothing', JOURNAL,
     "            if _state(book) != before:\n                raise InvalidCheckpoint('A refused reading must record nothing at all.')",
     "            if False:\n                raise InvalidCheckpoint('A refused reading must record nothing at all.')"),
    ('R2 anchor: a proved offset is already the measured pair', JOURNAL,
     "            if book.offset['seconds'] != d['server_s'] - d['local_s']:",
     '            if False:'),
    ('R3 anchor: a disputed offset already withdrew the weekday', JOURNAL,
     "            if book.offset['state'] != 'disputed' or book.day is not None:",
     '            if False:'),
    ('R4 anchor: a proved midnight already advances the day by one', JOURNAL,
     "            if book.day != d['day'] or book.day == day_before:",
     '            if False:'),
    ('R5 anchor: a swap rollover already never advances the day', JOURNAL,
     "        elif outcome == 'swap_recorded' and book.day != day_before:",
     '        elif False:'),
    ('R6 anchor: a recorded field already holds the supplied value', JOURNAL,
     "            if entry['value'] != d['value'] or entry['source'] != 'observed':",
     '            if False:'),
    ('R7 anchor: an advertised field is already recorded as advertised', JOURNAL,
     "            if entry['source'] != 'advertised':",
     '            if False:'),
    ('R8 anchor: a recorded session is already recorded as observed', JOURNAL,
     "            if entry['source'] != 'observed':\n                raise InvalidCheckpoint('A recorded session is recorded as observed.')",
     "            if False:\n                raise InvalidCheckpoint('A recorded session is recorded as observed.')"),
    ('R9 anchor: an in-scope instrument already has no blocking reason', JOURNAL,
     "            if book.blocking(d['symbol'], d['at_s']) \\\n                    or book.session_state(d['symbol'], d['at_s']) != 'open':",
     '            if False:'),
    ('R10 anchor: an out-of-scope instrument already names a reason', JOURNAL,
     "            if not book.blocking(d['symbol'], d['at_s']):",
     '            if False:'),
    ('R11 anchor: every judgement is already counted once', JOURNAL,
     "        if book.counts['in_scope'] + book.counts['out_of_scope'] != book.counts['queries']:",
     '        if False:'),
    ('R12 anchor: the proved day is already one of the seven weekdays', JOURNAL,
     "        if book.day is not None and book.day not in S.DAYS:",
     '        if False:'),
    ('R13 anchor: a weekday already only follows a proved offset', JOURNAL,
     "        if book.offset['state'] != 'proved' and book.day is not None:",
     '        if False:'),
    ('R14 anchor: only a canonical instrument already holds evidence', JOURNAL,
     "        if set(book.fields) != set(S.INSTRUMENTS) or set(book.sessions) != set(S.INSTRUMENTS):",
     '        if False:'),
    ('R15 review returns a copy of an evidence list nothing mutates', SPEC,
     '                    evidence=list(self.evidence), refusals=list(self.refusals),',
     '                    evidence=self.evidence, refusals=list(self.refusals),'),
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
