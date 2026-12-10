"""Prove the D-036 suite actually fails when the trailing evidence rules are weakened.

Each mutation below breaks exactly one guarantee of the slice. A mutation only counts as caught
when the suite still collects every test (so the failure is an assertion about behaviour, not an
import or syntax accident), exits non-zero, and names the failing test methods.

Two guards in this slice are deliberately *not* mutated here, because they are redundant
defense in depth rather than the only thing standing between a fixture and a false claim:

  * `TrailBook.observe` re-syncs `opened_s` from the parent reducer on restart. Dropping the sync
    changes nothing observable: the parent `StopBook` applies the same freshness window first and
    refuses the pre-restart quote before the trailing rule is ever consulted.
  * `journal.load` compares the journal's recorded parent heads against the declared source.
    Dropping the comparison changes nothing observable: `encode(source, events) != raw` re-derives
    the whole record from the declared heads and rejects the same file.

Both were verified inert by mutation before being excluded. Everything below is load bearing.

Nothing here touches the D-033/D-034 prefixes, sends an order, or leaves a file modified: every
source file is restored from an in-memory pristine copy and hash-verified in a `finally` block.

Run:  PYTHONPATH=Backend python3.13 -B EA/Tests/OfflineTrailingStop/mutation_battery.py
"""

import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SUITE = 'EA/Tests/OfflineTrailingStop'
HERE = ROOT / SUITE
POLICY, BOOK, JOURNAL = (HERE / n for n in ('policy.py', 'book.py', 'journal.py'))
FILES = (POLICY, BOOK, JOURNAL)
EXPECTED_TESTS = 32
# Output that means the harness itself broke rather than the suite catching a mutation.
HARNESS_BREAKAGE = ('ModuleNotFoundError', 'SyntaxError', 'IndentationError', 'NO TESTS RAN')

WIDENING_PROPOSAL = """    if not basis.improves(target, confirmed):
        # Never widen: the confirmed high-water stop survives any retracement.
        return hold('would_widen', executable, trail, target)
"""
CROSSING_CLEAR = """                self._problem = code
                self._last = None
"""
PARENT_HEADS = """                or canonical_json(parsed['position_head']) != canonical_json(asdict(source.stop.head))
                or canonical_json(parsed['stop_head']) != canonical_json(asdict(source.stop_head))
"""

MUTATIONS = (
    # --- the trailing rule may only ever suggest a tightening ------------------------------
    ('M01 a retracement may suggest a wider stop', POLICY, WIDENING_PROPOSAL,
     """    if not basis.improves(target, confirmed):
        return Decision(at_s, PROPOSE, 'trail_target_suggested', executable, trail, target,
                        confirmed, basis.direction * (target - confirmed))
"""),
    ('M02 the churn gate is dropped', POLICY, '    if gain < policy.min_gain:',
     '    if gain < 0:'),
    ('M03 the trail is measured on the wrong side', POLICY,
     '    target = executable - basis.direction * trail',
     '    target = executable + basis.direction * trail'),
    ('M04 a stale quote may still suggest', POLICY, '    if quote is None or not quote_fresh:',
     '    if quote is None:'),
    ('M05 the adaptive distance is not clamped', POLICY,
     '    return max(policy.min_trail, min(policy.max_trail, policy.base_trail + span // 2))',
     '    return max(policy.min_trail, policy.base_trail + span // 2)'),
    ('M06 a held decision records no observed price', POLICY,
     "        return hold('proposal_pending', executable, trail)",
     "        return hold('proposal_pending')"),
    # --- a suggestion is never a booked fact ------------------------------------------------
    ('M07 a suggestion confirms the stop directly', BOOK, '        outcome = self._emit(decision)',
     '        outcome = self._emit(decision)\n        self._stop.confirmed = decision.target'),
    ('M08 a supplied proposal is accepted', BOOK, "            return 'trail_proposal_must_be_derived'",
     '            return self._stop.observe(event)'),
    ('M09 a stale suggestion stays shown after a crossing', BOOK, CROSSING_CLEAR,
     '                self._problem = code\n'),
    # --- bounds -----------------------------------------------------------------------------
    ('M10 the bounded history keeps every price', BOOK,
     '        self._history = (*self._history, price)[-MAX_HISTORY:]',
     '        self._history = (*self._history, price)'),
    ('M11 the proposal budget never exhausts', BOOK,
     '        if decision.kind == PROPOSE and self._counts.proposals >= MAX_SIGNALS:',
     '        if decision.kind == PROPOSE and self._counts.proposals >= 10 ** 9:'),
    # --- reported finance -------------------------------------------------------------------
    ('M12 a locked loss is reported as a credit', BOOK,
     '                    trailed_into_profit=locked > 0,\n                    modeled_lock_cents=max(0, locked),',
     '                    trailed_into_profit=locked != 0,\n                    modeled_lock_cents=abs(locked),'),
    ('M13 the break-even comparison is inverted', BOOK,
     """                    at_or_inside_break_even=self._stop.confirmed == self._basis.break_even
                    or self._basis.improves(self._stop.confirmed, self._basis.break_even),""",
     """                    at_or_inside_break_even=self._basis.improves(self._basis.break_even,
                                                                 self._stop.confirmed),"""),
    ('M14 widen refusals are not counted', BOOK,
     "        refused = self._counts.refused_widen + (1 if decision.reason == 'would_widen' else 0)",
     '        refused = self._counts.refused_widen'),
    ('M15 the last decision drops its outcome', BOOK, '                    last_decision=self._last,',
     "                    last_decision=None if self._last is None else"
     " {k: w for k, w in self._last.items() if k != 'outcome'},"),
    ('M16 the view does not name its residual', BOOK,
     '                    symbol=self._identity.symbol, side=self._basis.side, position_id=self._identity.ticket_id,',
     '                    position_id=self._identity.ticket_id,'),
    # --- journal integrity ------------------------------------------------------------------
    ('M17 a sequential stale writer still publishes', JOURNAL,
     '            _read(self.path, self.head)  # Sequential stale-writer check; not a lock.\n', ''),
)

# Kept as executable documentation of the two inert guards described in the module docstring.
REDUNDANT = (
    ('R1  a restart does not re-sync opened_s (parent gate already refuses)', BOOK,
     '                code = self._stop.observe(event)\n                self.opened_s = self._stop.opened_s\n',
     '                code = self._stop.observe(event)\n'),
    ('R2  load() does not compare the recorded parent heads (re-encode already refuses)', JOURNAL,
     PARENT_HEADS, ''),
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

    try:
        rc, ran, names, _ = run_suite()
        assert rc == 0 and ran == EXPECTED_TESTS and not names, f'Baseline is not green: rc={rc} ran={ran}'
        print(f'Baseline: rc=0, {ran} tests, 0 failures')

        caught, missed = [], []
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

        # Re-confirm the two excluded guards are still inert, so the docstring stays true.
        inert = []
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
