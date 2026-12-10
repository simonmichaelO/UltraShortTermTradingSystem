"""Prove the D-039 protection suite actually fails when a protection rule is weakened.

Each mutation below breaks exactly one guarantee of the slice: a capital movement that is booked as
profit, a day start that is proved by a derived snapshot, a restart that keeps its arming, an
install that trades, an unapproved account mode that still opens entries, an impaired dependency
that does not disarm, a day roll that inherits yesterday's money, or an exit that gets trapped by a
protection gate. A mutation only counts as caught when the suite still collects every test (so the
failure is an assertion about behaviour, not an import or syntax accident), exits non-zero, and
names the failing test methods.

Four guards in this slice are deliberately *not* mutated as load bearing, because each was
verified inert by mutation before being excluded. They are consistency checks on the reducer
itself, not on supplied data: no journal tamper can reach them, because a tampered fact either
fails the row reader, fails a digest, or replays to a different review first.

  * `_anchor`'s "an applied capital movement must re-base the day".
  * `_anchor`'s "a re-based day must stay positive and keep its target above it".
  * `_anchor`'s "an accepted arming must clear the startup suppression".
  * `reopen`'s re-comparison of the proof rows. `load` already refused a journal whose replay
    differs from its stored review, so by the time `reopen` looks, the two cannot differ.

Nothing here connects to a terminal, sends an order, or leaves a file modified: every source file
is restored from an in-memory pristine copy and hash-verified in a `finally` block.

Run:  PYTHONPATH=Backend python3.13 -B -m EA.Tests.OfflineAccountProtection.mutation_battery
"""

import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SUITE = 'EA/Tests/OfflineAccountProtection'
HERE = ROOT / SUITE
PROTECTION, JOURNAL, CASES = (HERE / n for n in ('protection.py', 'journal.py', 'cases.py'))
FILES = (PROTECTION, JOURNAL, CASES)
EXPECTED_TESTS = 61
# Output that means the harness itself broke rather than the suite catching a mutation.
HARNESS_BREAKAGE = ('ModuleNotFoundError', 'SyntaxError', 'IndentationError', 'NO TESTS RAN')

MUTATIONS = (
    # --- capital movements --------------------------------------------------------------------
    ('a deposit is booked as profit against an unchanged target', PROTECTION,
     """        self.day_start += signed
        self.target += signed""",
     """        self.day_start += signed"""),
    ('the peak does not move with the money', PROTECTION,
     """        self.equity += signed
        self.peak += signed""",
     """        self.equity += signed"""),
    ('equity does not move with the money', PROTECTION,
     """        self.equity += signed
        self.peak += signed""",
     """        self.peak += signed"""),
    ('the day start does not move with the money', PROTECTION,
     """        self.day_start += signed
        self.target += signed""",
     """        self.target += signed"""),
    ('a withdrawal is applied as a deposit', PROTECTION,
     "        signed = d.cents if d.kind == 'deposit' else -d.cents",
     "        signed = d.cents"),
    ('a withdrawal that would empty the day is applied', PROTECTION,
     "        if self.day_start + signed <= 0 or self.equity + signed <= 0:",
     "        if False:"),
    ('a movement while the clock is unsound is applied', PROTECTION,
     """        if not self.clock_sound:
            self.protection_counts['movements_refused'] += 1
            return 'capital_refused_clock'""",
     """        if False:
            self.protection_counts['movements_refused'] += 1
            return 'capital_refused_clock'"""),
    ('a movement before the audit row is applied', PROTECTION,
     """        if self.day not in self.audit_days:
            self.protection_counts['movements_refused'] += 1
            return 'capital_refused_missing_audit'""",
     """        if False:
            self.protection_counts['movements_refused'] += 1
            return 'capital_refused_missing_audit'"""),
    ('an unknown capital kind is applied as a deposit', PROTECTION,
     """        if d.kind not in CAPITAL_KINDS:
            return 'capital_kind_unknown'""",
     """        if False:
            return 'capital_kind_unknown'"""),
    ('a zero or fractional amount is applied', PROTECTION,
     """        if not whole(d.cents, 1):
            return 'capital_amount_invalid'""",
     """        if not whole(d.cents):
            return 'capital_amount_invalid'"""),
    ('a movement that trips the floor is not latched', PROTECTION,
     """        if not self.drawdown and self.peak > 0 and self.equity * 100 <= self.peak * 90:
            self.drawdown = True
            return 'capital_applied_drawdown_latched'""",
     """        if False:
            self.drawdown = True
            return 'capital_applied_drawdown_latched'"""),
    ('refused movements are not counted', PROTECTION,
     """            self.protection_counts['movements_refused'] += 1
            return 'capital_refused_clock'""",
     """            return 'capital_refused_clock'"""),
    ('an applied movement is recorded with the wrong kind', PROTECTION,
     """        self.movements.append(dict(at_s=d.at_s, day=self.day, kind=d.kind, cents=d.cents,""",
     """        self.movements.append(dict(at_s=d.at_s, day=self.day, kind='deposit', cents=d.cents,"""),
    # --- day-start snapshots -------------------------------------------------------------------
    ('a derived snapshot proves the day start', PROTECTION,
     """        if d.source == 'derived':
            self.day_start_proved = False""",
     """        if d.source == 'derived':
            self.day_start_proved = True"""),
    ('a proved snapshot does not prove the day start', PROTECTION,
     """        self.day_start = d.cents
        self.day_start_proved = True
        self.day_start_source = 'proved'""",
     """        self.day_start = d.cents
        self.day_start_proved = False
        self.day_start_source = 'proved'"""),
    ('a proved snapshot inherits the previous peak', PROTECTION,
     """            self.equity = self.peak = d.cents""",
     """            pass"""),
    ('a snapshot for an unrolled day is accepted', PROTECTION,
     """        if self.day != self.latched_day:
            return 'snapshot_before_day_roll'""",
     """        if False:
            return 'snapshot_before_day_roll'"""),
    ('a snapshot while the clock is unsound is accepted', PROTECTION,
     """        if not self.clock_sound:
            return 'snapshot_refused_clock'""",
     """        if False:
            return 'snapshot_refused_clock'"""),
    ('an invalid snapshot is accepted', PROTECTION,
     """        if not whole(d.cents, 1) or d.source not in SNAPSHOT_SOURCES:
            return 'snapshot_invalid'""",
     """        if False:
            return 'snapshot_invalid'"""),
    ('derived snapshots are not counted', PROTECTION,
     """            self.protection_counts['snapshots_derived'] += 1""",
     """            pass"""),
    # --- startups -------------------------------------------------------------------------------
    ('a startup keeps the previous arming', PROTECTION,
     """        self.rearmed = False
        self.armed, self.armed_s = False, None""",
     """        self.rearmed = False"""),
    ('a startup keeps the previous session and price freshness', PROTECTION,
     """        for state in self.symbols.values():          # A restart keeps records, never freshness.
            state.feed_s = None
            state.quote_s = None""",
     """        pass"""),
    ('a startup leaves entries unsuppressed', PROTECTION,
     """        self.startup, self.startup_s = d.kind, d.at_s
        self.rearmed = False""",
     """        self.startup, self.startup_s = d.kind, d.at_s
        self.rearmed = True"""),
    ('a startup across midnight proves the day', PROTECTION,
     """            self.day_start_proved = False
            self.day_start_source = 'missed_midnight'""",
     """            self.day_start_proved = True
            self.day_start_source = 'missed_midnight'"""),
    ('a startup with an unsound clock proves the day', PROTECTION,
     """            self.day_start_proved = False
            self.day_start_source = 'clock_unsound'""",
     """            self.day_start_proved = True
            self.day_start_source = 'clock_unsound'"""),
    ('an unknown startup kind is accepted as a restart', PROTECTION,
     """        if d.kind not in STARTUP_KINDS:
            return 'startup_kind_unknown'""",
     """        if False:
            return 'startup_kind_unknown'"""),
    ('an install is recorded as a restart', PROTECTION,
     "        self.startup, self.startup_s = d.kind, d.at_s",
     "        self.startup, self.startup_s = 'restart', d.at_s"),
    ('startups are not counted', PROTECTION,
     """        self.protection_counts['startups'] += 1""",
     """        pass"""),
    ('suppressed entries are not counted', PROTECTION,
     """            self.protection_counts['entries_suppressed'] += 1""",
     """            pass"""),
    ('the arming review is suppressed too, so it can never be cleared', PROTECTION,
     """        if intent.kind == 'arm':
            gates = [g for g in gates if g not in ('install_entry_suppressed',
                                                   'restart_entry_suppressed')]""",
     """        if False:
            gates = [g for g in gates if g not in ('install_entry_suppressed',
                                                   'restart_entry_suppressed')]"""),
    ('an arming that is refused still clears the suppression', PROTECTION,
     """        if outcome == 'intent_armed':
            self.rearmed = True""",
     """        if outcome in ('intent_armed', 'intent_refused'):
            self.rearmed = True"""),
    # --- account mode ---------------------------------------------------------------------------
    ('an unapproved account mode keeps the week armed', PROTECTION,
     """        if d.account != APPROVED_MODE or d.opposite != APPROVED_OPPOSITE:
            self.armed, self.armed_s = False, None      # An unapproved mode disarms.""",
     """        if d.account != APPROVED_MODE or d.opposite != APPROVED_OPPOSITE:
            pass"""),
    ('an unapproved account mode does not gate entries', PROTECTION,
     """        if self.account_mode != APPROVED_MODE:
            gates.append('account_mode_unapproved')""",
     """        if False:
            gates.append('account_mode_unapproved')"""),
    ('the opposite-position permission is not checked', PROTECTION,
     """        if self.opposite != APPROVED_OPPOSITE:
            gates.append('opposite_position_permission_unproved')""",
     """        if False:
            gates.append('opposite_position_permission_unproved')"""),
    ('an unreadable mode reading is accepted', PROTECTION,
     """        if d.account not in ('hedging', 'netting', 'unknown') or \\
                d.opposite not in ('granted', 'denied', 'unknown'):
            return 'account_mode_unreadable'""",
     """        if False:
            return 'account_mode_unreadable'"""),
    ('a fault injection leaves the mode gate open', PROTECTION,
     """                           and not fault),""",
     """                           and True),"""),
    # --- dependencies ---------------------------------------------------------------------------
    ('an unknown dependency counts as healthy', PROTECTION,
     """        return tuple(name for name in DEPENDENCIES if self.dependencies[name] != 'ok')""",
     """        return tuple(name for name in DEPENDENCIES if self.dependencies[name] == 'impaired')"""),
    ('every dependency starts healthy', PROTECTION,
     """        self.dependencies: dict[str, str] = {name: 'unknown' for name in DEPENDENCIES}""",
     """        self.dependencies: dict[str, str] = {name: 'ok' for name in DEPENDENCIES}"""),
    ('an impaired dependency does not disarm', PROTECTION,
     """            self.protection_counts['dependency_faults'] += 1
            self.armed, self.armed_s = False, None      # Protection stays; new entries do not.""",
     """            self.protection_counts['dependency_faults'] += 1"""),
    ('impaired dependencies do not gate entries', PROTECTION,
     """        if self.impaired():
            gates.append('dependencies_impaired')""",
     """        if False:
            gates.append('dependencies_impaired')"""),
    ('an unknown dependency name is accepted', PROTECTION,
     """        if d.name not in DEPENDENCIES or d.state not in ('ok', 'impaired', 'unknown'):
            return 'dependency_unknown'""",
     """        if False:
            return 'dependency_unknown'"""),
    ('dependency faults are not counted', PROTECTION,
     """            self.protection_counts['dependency_faults'] += 1""",
     """            pass"""),
    # --- exits under protection -----------------------------------------------------------------
    ('a protection gate traps the exposure already on the book', PROTECTION,
     """        elif intent.kind in ('close_eval', 'stop_amend_eval'):
            gates = [g for g in gates if g not in PROTECTION_GATES]""",
     """        elif False:
            gates = [g for g in gates if g not in PROTECTION_GATES]"""),
    # --- day rolls -------------------------------------------------------------------------------
    ('a day roll inherits the re-based day start', PROTECTION,
     """            self.day_start = self.base_day_start
            self.target = self.base_target""",
     """            self.target = self.base_target"""),
    ('a day roll inherits the re-based target', PROTECTION,
     """            self.day_start = self.base_day_start
            self.target = self.base_target""",
     """            self.day_start = self.base_day_start"""),
    ('a day roll keeps the previous day start proved', PROTECTION,
     """            self.day_start_proved = False
            self.day_start_source = 'awaiting_snapshot'""",
     """            self.day_start_proved = True
            self.day_start_source = 'awaiting_snapshot'"""),
    # --- journal row reader ----------------------------------------------------------------------
    ('the journal accepts an unrecorded event name', JOURNAL,
     """    if name not in NEW_NAMES:
        raise InvalidCheckpoint('Not a recorded protection event.')""",
     """    if False:
        raise InvalidCheckpoint('Not a recorded protection event.')"""),
    ('the journal accepts an inexact field set', JOURNAL,
     """    if not isinstance(d, dict) or set(d) != set(NEW_FIELDS[name]):""",
     """    if not isinstance(d, dict):"""),
    ('the journal accepts a fractional amount', JOURNAL,
     """        if not whole(d[key], 1 if key == 'cents' else 0):""",
     """        if not whole(d[key], 0):"""),
    ('the journal accepts an event before the week opened', JOURNAL,
     """    if d['at_s'] < opened_s:
        raise InvalidCheckpoint('An event cannot precede the week opening.')""",
     """    if False:
        raise InvalidCheckpoint('An event cannot precede the week opening.')"""),
    ('the journal accepts an unknown startup kind', JOURNAL,
     """        if d['kind'] not in STARTUP_KINDS:
            raise InvalidCheckpoint('A startup names an install or a restart.')""",
     """        if False:
            raise InvalidCheckpoint('A startup names an install or a restart.')"""),
    ('the journal accepts an unknown capital kind', JOURNAL,
     """        if d['kind'] not in CAPITAL_KINDS:
            raise InvalidCheckpoint('A capital movement names a deposit or a withdrawal.')""",
     """        if False:
            raise InvalidCheckpoint('A capital movement names a deposit or a withdrawal.')"""),
    ('the journal accepts an unknown account mode', JOURNAL,
     """        if d['account'] not in ACCOUNT_MODES or d['opposite'] not in OPPOSITE:""",
     """        if False:"""),
    ('the journal accepts an unknown dependency', JOURNAL,
     """        if d['name'] not in DEPENDENCIES or d['state'] not in DEPENDENCY_STATES:""",
     """        if False:"""),
    ('the journal accepts an unknown snapshot source', JOURNAL,
     """    if d['source'] not in SNAPSHOT_SOURCES:
        raise InvalidCheckpoint('A snapshot says whether the day start was proved or derived.')""",
     """    if False:
        raise InvalidCheckpoint('A snapshot says whether the day start was proved or derived.')"""),
    # --- journal persistence ---------------------------------------------------------------------
    ('the journal does not verify its event digest', JOURNAL,
     """    if _digest(canonical_json(events)) != meta['head']:
        raise InvalidCheckpoint('The protection week digest does not match its events.')""",
     """    if False:
        raise InvalidCheckpoint('The protection week digest does not match its events.')"""),
    ('the journal does not verify its review digest', JOURNAL,
     """    if not review or _digest(canonical_json(review)) != meta['tail']:
        raise InvalidCheckpoint('The protection review digest does not match its rows.')""",
     """    if not review:
        raise InvalidCheckpoint('The protection review digest does not match its rows.')"""),
    ('the journal does not compare the replayed review', JOURNAL,
     """    if rows_out != review:
        raise InvalidCheckpoint('Replaying the journal gives a different protection review.')""",
     """    if False:
        raise InvalidCheckpoint('Replaying the journal gives a different protection review.')"""),
    ('the journal does not verify its parent digest', JOURNAL,
     """                                   rows=meta['rows']))) != meta['parent']:""",
     """                                   rows=meta['rows']))) == meta['parent']:"""),
    ('the journal accepts a stale file', JOURNAL,
     """    if datetime.now(timezone.utc).timestamp() - meta['written_s'] > MAX_AGE_S:
        raise InvalidCheckpoint('The protection journal is stale; re-run the fixture in one sitting.')""",
     """    if False:
        raise InvalidCheckpoint('The protection journal is stale; re-run the fixture in one sitting.')"""),
    ('the reopen view claims a stale journal is fresh', JOURNAL,
     """                reopened_at_s=datetime.now(timezone.utc).timestamp(), fresh=True,""",
     """                reopened_at_s=datetime.now(timezone.utc).timestamp(), fresh=False,"""),
    # --- the fixture week ------------------------------------------------------------------------
    ('the fixture week approves an unapproved mode', CASES,
     """        w.mode('hedging', 'granted')
        w.all_ok()""",
     """        w.mode('netting', 'granted')
        w.all_ok()"""),
    ('the fixture week never installs', CASES,
     """        w.startup('install')
        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.add('intent', kind='send', symbol=FXGOLD)""",
     """        w.add('intent', kind='entry_eval', symbol=FXGOLD)
        w.add('intent', kind='send', symbol=FXGOLD)"""),
    ('the fixture week proves the derived snapshot', CASES,
     """        w.snap(12_000, 'derived')                                 # Derived does not prove a day.""",
     """        w.snap(12_000, 'proved')                                  # Derived does not prove a day."""),
    ('the fixture week re-bases nothing', CASES,
     """        w.capital('deposit', 5_000)""",
     """        w.capital('deposit', 0)"""),
)

REDUNDANT = (
    ('R1 anchor: an applied movement must re-base the day', JOURNAL,
     """            if moved == before:
                raise InvalidCheckpoint('An applied capital movement must re-base the day.')""",
     """            if False:
                raise InvalidCheckpoint('An applied capital movement must re-base the day.')"""),
    ('R2 anchor: a re-based day must stay positive', JOURNAL,
     """            if book.day_start <= 0 or book.target <= book.day_start:
                raise InvalidCheckpoint('A re-based day must stay positive and keep its target above it.')""",
     """            if False:
                raise InvalidCheckpoint('A re-based day must stay positive and keep its target above it.')"""),
    ('R4 reopen re-checks the proof rows load already compared', JOURNAL,
     """    if rows != proof_rows(book):
        raise InvalidCheckpoint('The re-opened review differs from the stored proof rows.')""",
     """    if False:
        raise InvalidCheckpoint('The re-opened review differs from the stored proof rows.')"""),
    ('R3 anchor: an accepted arming clears the suppression', JOURNAL,
     """        elif outcome == 'intent_armed' and not book.rearmed:
            raise InvalidCheckpoint('An accepted arming must clear the startup suppression.')""",
     """        elif False:
            raise InvalidCheckpoint('An accepted arming must clear the startup suppression.')"""),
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
