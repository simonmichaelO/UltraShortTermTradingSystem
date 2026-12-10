"""Prove the D-038 gate suite actually fails when a safety gate is weakened.

Each mutation below breaks exactly one guarantee of the slice. A mutation only counts as caught
when the suite still collects every test (so the failure is an assertion about behaviour, not an
import or syntax accident), exits non-zero, and names the failing test methods.

Three guards in this slice are deliberately *not* mutated as load bearing, because each was
verified inert by mutation before being excluded:

  * `journal.load`'s final comparison of the replayed symbol names against the journal's. The
    symbols come from the same session table both times, so the comparison cannot differ.
  * `_anchor`'s `feed_not_matched` cross-check. `_event` and the symbol-table check already refuse
    an unmatched symbol before the reducer ever sees it.
  * `proof_rows`' inclusion of the backup day list in the audit row. Nothing asserts it and the
    journal digest covers it either way.

Every journal digest check *is* load bearing, because the tamper test pins the message each one
produces: dropping the head, tail or row-count check would leave the parent digest to refuse the
same file with a different reason.

Nothing here connects to a terminal, sends an order, or leaves a file modified: every source file
is restored from an in-memory pristine copy and hash-verified in a `finally` block.

Run:  PYTHONPATH=Backend python3.13 -B -m EA.Tests.OfflineSafetyGates.mutation_battery
"""

import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SUITE = 'EA/Tests/OfflineSafetyGates'
HERE = ROOT / SUITE
GATES, JOURNAL, CASES = (HERE / n for n in ('gates.py', 'journal.py', 'cases.py'))
FILES = (GATES, JOURNAL, CASES)
EXPECTED_TESTS = 52
# Output that means the harness itself broke rather than the suite catching a mutation.
HARNESS_BREAKAGE = ('ModuleNotFoundError', 'SyntaxError', 'IndentationError', 'NO TESTS RAN')

MUTATIONS = (
    # --- the session reading ------------------------------------------------------------------
    ('stricter prefers the looser fact', GATES,
     '    return a if RANK[a] <= RANK[b] else b',
     '    return a if RANK[a] >= RANK[b] else b'),
    ('a feed can widen the session', GATES,
     """        if self._fresh(st.feed_s, SESSION_MAX_AGE_S):
            return stricter(table, st.feed_mode), 'feed', True""",
     """        if self._fresh(st.feed_s, SESSION_MAX_AGE_S):
            return st.feed_mode, 'feed', True"""),
    ('the table ignores its windows', GATES,
     """        if any(w.start_s <= server_s - within < w.end_s for w in spec.windows):
            return Mode.OPEN
        return Mode.CLOSED""",
     """        return Mode.OPEN"""),
    ('the table ignores its weekdays', GATES,
     """        if self._weekday(server_s) not in spec.weekdays:
            return Mode.CLOSED""",
     """        if False:
            return Mode.CLOSED"""),
    ('session evidence never ages', GATES,
     '        if self._fresh(st.feed_s, SESSION_MAX_AGE_S):',
     '        if st.feed_s is not None:'),
    ('an unproved table is treated as proved', GATES,
     "            return table, 'table_only', False",
     "            return table, 'table_only', True"),
    # --- clock soundness -----------------------------------------------------------------------
    ('a clock leap is accepted', GATES,
     '        elif d.server_s - self.server_s > MAX_JUMP_S:',
     '        elif False:'),
    ('a clock rollback is accepted', GATES,
     """        if d.server_s < self.server_s:
            self.clock_sound, self.clock_problem = False, 'clock_rollback'""",
     """        if False:
            self.clock_sound, self.clock_problem = False, 'clock_rollback'"""),
    ('an unsound clock keeps the week armed', GATES,
     """        self.counts.clock_faults += 1
        self.armed = False
        self.armed_s = None
        return 'clock_unsound'""",
     """        self.counts.clock_faults += 1
        return 'clock_unsound'"""),
    ('an unsound clock still accepts quotes', GATES,
     """        if not self.clock_sound:
            return 'quote_refused_clock'""",
     """        if False:
            return 'quote_refused_clock'"""),
    ('a resync may move the clock backwards', GATES,
     '            if not whole(d.server_s) or d.server_s <= self.server_s:',
     '            if not whole(d.server_s):'),
    # --- session mode versus intent kind ---------------------------------------------------------
    ('a close review needs a fully open session', GATES,
     "NEEDS = {'entry_eval': 4, 'arm': 4, 'stop_amend_eval': 3, 'close_eval': 3}",
     "NEEDS = {'entry_eval': 4, 'arm': 4, 'stop_amend_eval': 3, 'close_eval': 4}"),
    ('a close review is judged on the entry gates', GATES,
     """        if intent.kind != 'close_eval':
            gates.extend(g for g in self.base_gates()""",
     """        if True:
            gates.extend(g for g in self.base_gates()"""),
    ('a quote may be accepted in a closed session', GATES,
     """        if RANK[mode] < RANK[Mode.QUOTE_ONLY]:
            st.problem = mode.value
            return 'quote_refused_session'""",
     """        if False:
            st.problem = mode.value
            return 'quote_refused_session'"""),
    ('a stale quote still counts as current', GATES,
     '        return self._fresh(self.symbols[symbol].quote_s, MAX_AGE_S)',
     '        return self._fresh(self.symbols[symbol].quote_s, SESSION_MAX_AGE_S)'),
    ('an inverted quote is accepted', GATES,
     '        if st is None or not whole(d.bid, 1) or not whole(d.ask, 1) or d.bid >= d.ask:',
     '        if st is None or not whole(d.bid, 1) or not whole(d.ask, 1):'),
    ('arming does not need an open session', GATES,
     """            elif mode is not Mode.OPEN:
                gates.append('arm_requires_open_session')""",
     """            elif False:
                gates.append('arm_requires_open_session')"""),
    ('a send intent is judged like any other', GATES,
     """        if intent.kind == 'send':
            return ('no_send_path_in_fixture',)""",
     """        if False:
            return ('no_send_path_in_fixture',)"""),
    # --- daily latches ---------------------------------------------------------------------------
    ('the drawdown floor is exclusive', GATES,
     '        if not self.drawdown and self.peak > 0 and d.equity_cents * 100 <= self.peak * 90:',
     '        if not self.drawdown and self.peak > 0 and d.equity_cents * 100 < self.peak * 90:'),
    ('the drawdown floor is five percent', GATES,
     'd.equity_cents * 100 <= self.peak * 90:',
     'd.equity_cents * 100 <= self.peak * 95:'),
    ('the peak follows equity down', GATES,
     '        self.peak = max(self.peak, d.equity_cents)',
     '        self.peak = d.equity_cents'),
    ('the target unlatches when equity falls', GATES,
     """        if not self.target_hit and d.equity_cents >= self.target:
            self.target_hit = True
            return 'daily_target_latched'""",
     """        if d.equity_cents >= self.target:
            self.target_hit = True
            return 'daily_target_latched'
        self.target_hit = False"""),
    ('a mark from another day is accepted', GATES,
     """        if day != self.latched_day:
            return 'equity_mark_before_day_roll'""",
     """        if False:
            return 'equity_mark_before_day_roll'"""),
    ('a day roll needs no audit row', GATES,
     '        if not self.clock_sound or self.day not in self.audit_days:',
     '        if not self.clock_sound:'),
    ('a day roll keeps the latches', GATES,
     """        self.latched_day = d.day
        self.drawdown = self.target_hit = False""",
     """        self.latched_day = d.day"""),
    # --- permission, config, audit, caps -----------------------------------------------------------
    ('revoking the permission keeps the week armed', GATES,
     """        if d.state != 'present' and was == 'present':
            self.armed, self.armed_s = False, None     # Revocation disarms immediately.""",
     """        if False:
            self.armed, self.armed_s = False, None     # Revocation disarms immediately."""),
    ('an unknown permission state is accepted', GATES,
     """        if d.state not in ('present', 'absent', 'revoked'):
            return 'permission_state_unknown'""",
     """        if False:
            return 'permission_state_unknown'"""),
    ('a duplicated config key is accepted', GATES,
     """        if len(keys) != len(set(keys)):
            problem = 'config_duplicate_key'""",
     """        if False:
            problem = 'config_duplicate_key'"""),
    ('the config key hash is not compared', GATES,
     """        elif d.keys_hash != keys_hash_of(keys):
            problem = 'config_hash_mismatch'""",
     """        elif False:
            problem = 'config_hash_mismatch'"""),
    ('a missing config key is accepted', GATES,
     """        elif set(keys) != set(REQUIRED_CONFIG_KEYS):
            problem = 'config_keys_missing'""",
     """        elif False:
            problem = 'config_keys_missing'"""),
    ('a missing audit row blocks nothing', GATES,
     """        if self.day not in self.audit_days:
            gates.append('audit_missing_for_day')""",
     """        if False:
            gates.append('audit_missing_for_day')"""),
    ('an intensity level lifts the caps', GATES,
     """        if d.level > 1:
            self.counts.cap_overrides_refused += 1
            return 'cap_override_refused'""",
     """        if False:
            self.counts.cap_overrides_refused += 1
            return 'cap_override_refused'"""),
    ('the caps move with the intensity level', GATES,
     """                    caps=dict(per_entry_percent=CAPS[0], aggregate_percent=CAPS[1],
                              projected_margin_percent=CAPS[2]),""",
     """                    caps=dict(per_entry_percent=CAPS[0] * 3, aggregate_percent=CAPS[1],
                              projected_margin_percent=CAPS[2]),"""),
    # --- backup and restore ------------------------------------------------------------------------
    ('a backup is taken with an unsound clock', GATES,
     """        if not self.clock_sound:
            return 'backup_refused_clock'""",
     """        if False:
            return 'backup_refused_clock'"""),
    ('a restore does not compare digests', GATES,
     """        if d.digest != want:
            self.counts.restores_refused += 1
            return 'restore_digest_mismatch'""",
     """        if False:
            self.counts.restores_refused += 1
            return 'restore_digest_mismatch'"""),
    ('a restore works for a day never backed up', GATES,
     """        want = self.backups.get(d.day)
        if want is None:""",
     """        want = self.backups.get(d.day, 'x' * 16)
        if False:"""),
    # --- journal integrity ---------------------------------------------------------------------------
    ('the journal head digest is not checked', JOURNAL,
     """    if _digest(canonical_json(events)) != meta['head']:
        raise InvalidCheckpoint('The gate week digest does not match its events.')""",
     """    if False:
        raise InvalidCheckpoint('The gate week digest does not match its events.')"""),
    ('the journal tail digest is not checked', JOURNAL,
     """    if not review or _digest(canonical_json(review)) != meta['tail']:
        raise InvalidCheckpoint('The gate review digest does not match its rows.')""",
     """    if not review:
        raise InvalidCheckpoint('The gate review digest does not match its rows.')"""),
    ('the parent digest is not checked', JOURNAL,
     """    if _digest(canonical_json(dict(head=meta['head'], tail=meta['tail'], events=meta['events'],
                                   rows=meta['rows']))) != meta['parent']:
        raise InvalidCheckpoint('The journal parent does not match its own contents.')""",
     """    if False:
        raise InvalidCheckpoint('The journal parent does not match its own contents.')"""),
    ('a stale journal is accepted', JOURNAL,
     """    if datetime.now(timezone.utc).timestamp() - meta['written_s'] > MAX_AGE_S:
        raise InvalidCheckpoint('The gate journal is stale; re-run the fixture in one sitting.')""",
     """    if False:
        raise InvalidCheckpoint('The gate journal is stale; re-run the fixture in one sitting.')"""),
    ('a replayed review is not compared', JOURNAL,
     """    if rows_out != review:
        raise InvalidCheckpoint('Replaying the journal gives a different gate review.')""",
     """    if False:
        raise InvalidCheckpoint('Replaying the journal gives a different gate review.')"""),
    ('the row count is not checked', JOURNAL,
     """    if not isinstance(rows, list) or len(rows) != meta['rows'] + meta['events']:
        raise InvalidCheckpoint('The journal row count must match its events and review rows.')""",
     """    if not isinstance(rows, list):
        raise InvalidCheckpoint('The journal row count must match its events and review rows.')"""),
    ('an event may name an unknown symbol', JOURNAL,
     """        if type(data) in (Feed, Quote, Intent) and data.symbol not in names:
            raise InvalidCheckpoint('Every observation names a symbol from the session table.')""",
     """        if False:
            raise InvalidCheckpoint('Every observation names a symbol from the session table.')"""),
    ('a session window may end before it starts', JOURNAL,
     """        if any(w.end_s <= w.start_s for w in windows):
            raise InvalidCheckpoint('A session window must end after it starts.')""",
     """        if False:
            raise InvalidCheckpoint('A session window must end after it starts.')"""),
    ('the target may sit below day-start equity', JOURNAL,
     """    if facts[TARGET] <= facts[EQUITY]:
        raise InvalidCheckpoint('The day target must sit above day-start equity.')""",
     """    if False:
        raise InvalidCheckpoint('The day target must sit above day-start equity.')"""),
    ('the fixture week drops its maintenance refusal', CASES,
     """        w.add('feed', symbol=FXGOLD, mode='maintenance')""",
     """        w.add('feed', symbol=FXGOLD, mode='close_only')"""),
    ('the journal accepts a non-positive price', JOURNAL,
     """    for key in ('bid', 'ask', 'equity_cents', 'server_s'):
        if key in d and not whole(d[key], 1 if key != 'server_s' else 0):
            raise InvalidCheckpoint('Supplied prices and equity are positive whole cents.')""",
     """    for key in ('equity_cents', 'server_s'):
        if key in d and not whole(d[key], 1 if key != 'server_s' else 0):
            raise InvalidCheckpoint('Supplied prices and equity are positive whole cents.')"""),
)

REDUNDANT = (
    ('R1 load compares replayed symbol names', JOURNAL,
     """    if facts['symbols'] != sorted(book.symbols):
        raise InvalidCheckpoint('The journal and the replay name different symbols.')""",
     """    if False:
        raise InvalidCheckpoint('The journal and the replay name different symbols.')"""),
    ('R2 anchor cross-checks an unmatched feed', JOURNAL,
     """        elif outcome == 'feed_not_matched' and data.symbol in names:
            raise InvalidCheckpoint('A matched symbol cannot be refused as unmatched.')""",
     """        elif False:
            raise InvalidCheckpoint('A matched symbol cannot be refused as unmatched.')"""),
    ('R3 proof rows list the backup days', JOURNAL,
     """                 days=sorted(book.audit_days), backups=sorted(book.backups)),""",
     """                 days=sorted(book.audit_days)),"""),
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
        assert text.count(old) == 1, f'{label}: anchor matched {text.count(old)} times in {path.name}'
        path.write_text(text.replace(old, new))

    caught, missed, inert = [], [], []
    try:
        rc, ran, names, _ = run_suite()
        assert rc == 0 and ran == EXPECTED_TESTS and not names, f'Baseline is not green: rc={rc} ran={ran}'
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
