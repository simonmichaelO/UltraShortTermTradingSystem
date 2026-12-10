"""Prove the D-037 suite actually fails when the two-position evidence rules are weakened.

Each mutation below breaks exactly one guarantee of the slice. A mutation only counts as caught
when the suite still collects every test (so the failure is an assertion about behaviour, not an
import or syntax accident), exits non-zero, and names the failing test methods.

Two guards in this slice are deliberately *not* mutated as load bearing, because they were verified
inert by mutation before being excluded:

  * `journal.load` compares the journal's recorded parent heads against the declared source.
    Dropping the comparison changes nothing observable: `encode(source, events) != raw` re-derives
    the whole record from the declared heads and rejects the same file.
  * `journal.replay` ends with a `book.review()` pass. Dropping the pass changes nothing
    observable: every published record is re-derived by `_seal` and by the caller's own review.

Six guards in this slice are deliberately *not* mutated as load bearing, because each was verified
inert by mutation before being excluded:

  * `journal.load` compares the journal's recorded parent heads against the declared source. The
    canonical re-encode of the parsed events already rejects the same file.
  * `journal.replay` ends with a review pass. Every published record is re-derived anyway.
  * The supplied-proposal request-ID reuse check. Post-seal proposals are derived-only, and the
    inherited pre-seal history carries strictly increasing IDs, so a reused ID cannot reach it.
  * `seal`'s per-leg freshness/pending scan. The consolidated join already requires every leg fresh
    with nothing pending, so the account gate implies it.
  * `pair._verify`'s loss tie and its whole-object comparison of the derived basis against the basis
    the attested deal implies. For a single-deal leg, entry price, size, side and the loss at the
    original stop already pin the fee exactly, so each of the two implies the other. A
    loss-equivalent wrong basis is still refused, and the suite pins that.

One behaviour is intentionally *not* reachable in this slice and therefore carries no mutation:
the shared `MAX_SIGNALS` downgrade. Two residuals 44 points apart close their own price corridor
long before 32 suggestions fit, and the suite asserts exactly that (`test_both_legs_draw_on_one_
allowance_until_the_corridor_closes`). The downgrade itself remains pinned by D-036, whose single
residual has an open corridor.

Nothing here touches the D-033/D-034 prefixes, sends an order, or leaves a file modified: every
source file is restored from an in-memory pristine copy and hash-verified in a `finally` block.

Run:  PYTHONPATH=Backend python3.13 -B EA/Tests/OfflineMultiTrail/mutation_battery.py
"""

import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SUITE = 'EA/Tests/OfflineMultiTrail'
HERE = ROOT / SUITE
PAIR, BOOK, JOURNAL = (HERE / n for n in ('pair.py', 'book.py', 'journal.py'))
FILES = (PAIR, BOOK, JOURNAL)
EXPECTED_TESTS = 36
# Output that means the harness itself broke rather than the suite catching a mutation.
HARNESS_BREAKAGE = ('ModuleNotFoundError', 'SyntaxError', 'IndentationError', 'NO TESTS RAN')

BOTH_STOPS = "                         tuple(replace(t, stop_points=st.confirmed) for t, st in zip(o.tickets, self.legs)),\n"
FLOORED = "                    trailed_loss_cents=sum(leg['managed_loss_cents'] for leg in legs),\n"
CROSSED = """        if crossed:
            self._problem = 'quote_reached_last_stop'
            return 'quote_reached_last_stop'
"""
PARENT_HEADS = """        if not all(shape(event) for event in events) or encode(source, events) != raw:
"""
REPLAY_REVIEW = "    book.review()\n"

MUTATIONS = (
    # --- one tape, two executable sides -------------------------------------------------------
    ('M01 both legs execute on the same quote side', BOOK,
     "        return quote.bid if self.leg.side == 'buy' else quote.ask",
     "        return quote.ask"),
    # --- one read must name both confirmed stops ----------------------------------------------
    ('M02 the account read may name only one stop', BOOK, BOTH_STOPS,
     "                         tuple(replace(t, stop_points=self.legs[0].confirmed) for t in o.tickets),\n"),
    ('M03 the account joins while a proposal is unresolved', BOOK,
     "        if any(not self._fresh(st.stop_s) or st.pending is not None for st in self.legs):",
     "        if any(not self._fresh(st.stop_s) for st in self.legs):"),
    ('M04 the equity mark may join before the account read', BOOK,
     "        mark_fresh = not faulted and book_fresh and self._fresh(self._equity_s)",
     "        mark_fresh = not faulted and self._fresh(self._equity_s)"),
    # --- account-wide request IDs -------------------------------------------------------------
    ('M05 each leg keeps its own request-ID namespace', BOOK,
     "        proposal = Proposal(st.leg.key, self._request_rev + 1, st.confirmed, decision.target, st.leg.open_e6)",
     "        proposal = Proposal(st.leg.key, 971 + st.counts.proposals + 1, st.confirmed, decision.target,\n"
     "                            st.leg.open_e6)"),
    # --- evidence never crosses legs ----------------------------------------------------------
    ('M07 a receipt may acknowledge any pending target', BOOK,
     "                or not whole(d.target_stop, p.target_stop, p.target_stop)):",
     "                ):"),
    ('M08 a stop read may join under another leg\'s applied ID', BOOK,
     "            change = (p is not None and whole(d.applied_id, p.request_id, p.request_id)",
     "            change = (p is not None and True"),
    # --- locked profit is never a credit ------------------------------------------------------
    ('M09 account risk nets the two legs together', BOOK, FLOORED,
     "                    trailed_loss_cents=sum(leg['net_at_confirmed_cents'] for leg in legs),\n"),
    ('M10 a locked gain is credited against account risk', BOOK, FLOORED,
     "                    trailed_loss_cents=sum(max(0, leg['net_at_confirmed_cents'])\n"
     "                                         - leg['modeled_lock_cents'] for leg in legs),\n"),
    # --- a crossing on one leg is an account event --------------------------------------------
    ('M11 a crossing only suspends the crossed leg', BOOK, CROSSED,
     "        if False:\n            self._problem = 'quote_reached_last_stop'\n"
     "            return 'quote_reached_last_stop'\n"),
    # --- the seal gate ------------------------------------------------------------------------
    ('M12 trailing derives before the anchor is sealed', BOOK,
     "        if not self._sealed:\n            return 'executable_quote_observed'",
     "        if False:\n            return 'executable_quote_observed'"),
    # --- restart keeps records, drops proof ---------------------------------------------------
    ('M14 a restart drops the pending proposals', BOOK,
     "            st.stop_s, st.last, st.code = None, None, REOPENED",
     "            st.stop_s, st.last, st.code, st.pending = None, None, REOPENED, None"),
    # --- derived-only, bounded ledgers --------------------------------------------------------
    ('M15 the price window on a leg is unbounded', BOOK,
     "        self.history = (*self.history, price)[-MAX_HISTORY:]",
     "        self.history = (*self.history, price)"),
    ('M16 a leg reports no unresolved-proposal hold', BOOK,
     "            if st.pending is not None:\n                gates.append('proposal_still_unresolved')\n"
     "                gates.append('trailing_proposal_unverified')",
     "            if False:\n                gates.append('proposal_still_unresolved')\n"
     "                gates.append('trailing_proposal_unverified')"),
    # --- the second basis is derived and tied to the attested deal -----------------------------
    ('M18 the leg identity is not tied to the attested ticket', PAIR,
     "            and leg.key == ticket.key and leg.index >= 0",
     "            and leg.index >= 0"),
    ('M20 the second entry price is supplied, not attested', PAIR,
     "        basis = origin.basis if index == 0 else Basis(row.side, deal.price, ticket.open_e6, deal.fee_cents)",
     "        basis = origin.basis if index == 0 else Basis(row.side, deal.price + 1, ticket.open_e6,\n"
     "                                                      deal.fee_cents)"),
)

REDUNDANT = (
    ('R1 load compares the recorded parent heads', JOURNAL,
     PARENT_HEADS,
     "        if not all(shape(event) for event in events):\n"),
    ('R2 replay ends with a review pass', JOURNAL, REPLAY_REVIEW, "    pass\n"),
    ('R3 a supplied proposal may reuse a seen request ID', BOOK,
     "        if d.request_id <= self._request_rev:",
     "        if d.request_id < self._request_rev:"),
    ('R4 seal re-scans each leg for freshness and pending', BOOK,
     "        if any(not leg['stop_fresh'] or leg['pending'] is not None for leg in v['legs']) or not (",
     "        if False or not ("),
    ('R5 the loss tie on a derived basis', PAIR,
     "            and leg.basis.loss_at(ticket.stop_points) == row.loss_cents):",
     "            ):"),
    ('R6 the derived basis is compared with the attested deal as one object', PAIR,
     "            and (leg.basis == implied if derived else 0 < leg.basis.entry_fee_cents <= deal.fee_cents)",
     "            and (0 < leg.basis.entry_fee_cents <= deal.fee_cents)"),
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
