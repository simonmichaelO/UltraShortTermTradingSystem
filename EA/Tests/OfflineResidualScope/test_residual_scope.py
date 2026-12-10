"""Fixture tests for the D-044 residual-scope reducer, its week and its sealed journal.

Every test replays supplied fictional facts. Nothing here connects to a terminal, reads a broker,
prices an instrument, converts a currency, places an order or sends anything.
"""

import hashlib
import json
import os
import tempfile
import unittest
from dataclasses import asdict

from EA.Tests.OfflineResidualScope import cases as C
from EA.Tests.OfflineResidualScope import journal as J
from EA.Tests.OfflineResidualScope import residual as R
from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint

OPEN = C.OPENED_AT_S
LATE = OPEN + 900   # every helper book has already moved past OPEN, so probes land after it
FRAMES = C.frames()
FINAL = C.final()
COUNTS = FINAL['counts']
PAYLOAD = C.payload()
OUTCOME_COUNT = {frame['outcome'] for frame in FRAMES}


def book() -> R.ResidualBook:
    return R.ResidualBook()


def gated(at: int = OPEN) -> R.ResidualBook:
    """A book with a sound clock, a paper switch, a reachable broker and an agreed reconciliation."""
    b = book()
    b.observe(R.ClockPair(at, at, at))
    b.observe(R.Mode(at + 1, 'paper'))
    b.observe(R.Authorise(at + 2, 'restart', True))
    b.observe(R.Reach(at + 3, 'reachable'))
    b.observe(R.Reconcile(at + 4, 0, 0, 0))
    return b


def gridded(at: int = OPEN) -> R.ResidualBook:
    """A gated book with all three size grids observed."""
    b = gated(at)
    for offset, (symbol, grid) in enumerate((('FXGOLD', C.GOLD), ('BTCUSD', C.BITCOIN),
                                             ('ETHUSD', C.ETHER)), start=5):
        b.observe(R.SymbolSize(at + offset, symbol, grid['min_e6'], grid['step_e6'],
                               grid['max_e6']))
    return b


def protected(at: int = OPEN) -> R.ResidualBook:
    """A gridded book holding one protected BTCUSD sell of 2 000 at 300 000 stopped at 300 500."""
    b = gridded(at)
    b.observe(R.Position(at + 8, 910, 'BTCUSD', 'sell', 2_000, 300_000, None))
    b.observe(R.Stop(at + 9, 910, 300_500))
    return b


def frame(index: int) -> dict:
    return FRAMES[index - 1]


def named(outcome: str) -> list:
    return [f for f in FRAMES if f['outcome'] == outcome]


class Vocabulary(unittest.TestCase):
    def test_the_control_facts_are_pinned(self):
        self.assertEqual(R.SYMBOLS, ('FXGOLD', 'BTCUSD', 'ETHUSD'))
        self.assertEqual(R.SIDES, ('buy', 'sell'))
        self.assertEqual(R.SKEW_MAX_S, 2)
        self.assertEqual(R.TRAIL_ALLOWANCE, 2)
        self.assertEqual(R.LOT_E6, 1_000_000)
        self.assertEqual(R.MODES, ('off', 'paper'))
        self.assertEqual(R.PENDING_OUTCOMES, ('filled', 'expired', 'cancelled', 'lost'))
        self.assertEqual(R.STATUS_READY, 'residual_review_ready_no_send_path')
        self.assertEqual(C.OPENED_AT_S, 3_000_100)
        self.assertEqual(C.GOLD, dict(min_e6=10_000, step_e6=10_000, max_e6=500_000_000))
        self.assertEqual(C.BITCOIN, dict(min_e6=1_000, step_e6=1_000, max_e6=200_000_000))
        self.assertEqual(C.ETHER, dict(min_e6=10_000, step_e6=5_000, max_e6=100_000_000))

    def test_the_fixture_day_zero_is_pinned(self):
        self.assertEqual(C.DAY_ZERO_S, 0)
        self.assertEqual(C.payload()['day_zero_s'], 0)
        self.assertEqual(C.OPENED_AT_S, 3_000_100)

    def test_the_entry_reasons_arrive_in_one_fixed_order(self):
        self.assertEqual(R.ENTRY_REASONS, (
            'no_clock', 'clock_unsound', 'mode_off', 'broker_unreachable', 'not_armed',
            'unprotected_position', 'outstanding_pending', 'size_unknown', 'below_minimum',
            'above_maximum', 'not_on_step'))
        self.assertEqual(len(set(R.ENTRY_REASONS)), len(R.ENTRY_REASONS))
        for code in R.ENTRY_REASONS:
            self.assertIn(code, R.REASONS)
            self.assertIn(f'entry_refused_{code}', R.OUTCOMES)

    def test_every_outcome_carries_a_title_and_a_note_in_plain_words(self):
        for outcome, (title, note) in R.OUTCOMES.items():
            with self.subTest(outcome=outcome):
                self.assertTrue(title and title[0].isupper() and title[-1] not in '.,;:')
                self.assertGreater(len(note), 40)
                self.assertNotIn('_', title.split(': ')[-1])
                self.assertTrue(note.endswith('.'))

    def test_every_refusal_reason_carries_a_plain_worded_title(self):
        for code, title in R.REASONS.items():
            with self.subTest(code=code):
                self.assertTrue(title and title[0].isupper())
                self.assertNotIn('_', title)

    def test_the_outcome_vocabulary_is_partitioned_by_what_it_records(self):
        self.assertEqual(R.REFUSAL_OUTCOMES | R.SILENT_OUTCOMES | R.EVIDENCE_OUTCOMES,
                         set(R.OUTCOMES))
        self.assertFalse(R.REFUSAL_OUTCOMES & R.SILENT_OUTCOMES)
        self.assertFalse(R.REFUSAL_OUTCOMES & R.EVIDENCE_OUTCOMES)
        self.assertFalse(R.SILENT_OUTCOMES & R.EVIDENCE_OUTCOMES)
        self.assertEqual(len(R.OUTCOMES), 75)
        for outcome in R.SILENT_OUTCOMES:
            self.assertTrue(outcome.endswith('_invalid'), outcome)

    def test_the_status_vocabulary_is_pinned_word_for_word(self):
        self.assertEqual(set(R.STATUSES), {R.STATUS_READY, R.STATUS_BLOCKED})
        self.assertEqual(R.STATUSES[R.STATUS_READY][0], 'Review ready')
        self.assertEqual(gated().review()['status'], 'residual_review_ready_no_send_path')
        self.assertEqual(gated().review(fault=True)['status'], 'blocked')

    def test_the_wording_the_page_renders_is_pinned(self):
        blob = json.dumps(dict(outcomes=R.OUTCOMES, reasons=R.REASONS, statuses=R.STATUSES,
                               order=R.ENTRY_REASONS), sort_keys=True, separators=(',', ':'))
        self.assertEqual(hashlib.sha256(blob.encode()).hexdigest(),
                         'f491f1e8b1c8909c731f6a6355bea69013f52692edafc6679fd62a082b15f7cc')


class TheWeek(unittest.TestCase):
    def test_the_week_walks_one_hundred_and_five_facts_in_six_sections(self):
        rows = C.build()
        self.assertEqual(len(rows), 105)
        self.assertEqual(len(FRAMES), 105)
        self.assertEqual([s['first'] for s in C.sections()], [1, 17, 28, 41, 65, 78])
        self.assertEqual([s['last'] for s in C.sections()], [16, 27, 40, 64, 77, 105])
        self.assertEqual([f['index'] for f in FRAMES], list(range(1, 106)))
        self.assertEqual([f['at_s'] for f in FRAMES], list(range(OPEN, OPEN + 105)))

    def test_the_sections_cover_every_frame_exactly_once(self):
        covered = []
        for section in C.sections():
            covered.extend(range(section['first'], section['last'] + 1))
        self.assertEqual(covered, list(range(1, 106)))
        for section in C.sections():
            self.assertTrue(section['title'] and not section['title'][0].isdigit())
            self.assertGreater(len(section['note']), 80)

    def test_every_outcome_the_week_produces_is_a_named_one(self):
        for f in FRAMES:
            with self.subTest(index=f['index']):
                self.assertIn(f['outcome'], R.OUTCOMES)
        self.assertEqual(OUTCOME_COUNT, set(R.OUTCOMES))
        self.assertEqual(len(R.OUTCOMES) - len(OUTCOME_COUNT), 0)

    def test_every_frame_summary_names_the_fact_and_its_outcome(self):
        for f in FRAMES:
            with self.subTest(index=f['index']):
                head, _, tail = f['summary'].rpartition(' · ')
                self.assertTrue(head.startswith(C.ROW_NAMES[f['name']]))
                self.assertEqual(tail, R.OUTCOMES[f['outcome']][0].lower())

    def test_the_ledgers_reconcile_against_the_counters_and_the_frames(self):
        refusals = [f for f in FRAMES if f['outcome'] in R.REFUSAL_OUTCOMES]
        silent = [f for f in FRAMES if f['outcome'] in R.SILENT_OUTCOMES]
        evidence = [f for f in FRAMES if f['outcome'] in R.EVIDENCE_OUTCOMES]
        self.assertEqual(len(FINAL['refusals']), len(refusals))
        self.assertEqual(len(FINAL['evidence']), len(evidence))
        self.assertEqual(len(refusals) + len(silent) + len(evidence), 105)
        self.assertEqual(COUNTS['entries'], COUNTS['entries_evaluated'] + COUNTS['entries_refused']
                         + COUNTS['entries_invalid'])
        for family in ('clocks', 'modes', 'authorisations', 'restarts', 'reconciles', 'pendings',
                       'pending_outcomes', 'acks', 'reachabilities', 'positions', 'stops',
                       'partials', 'trails', 'hedges', 'sizes'):
            with self.subTest(family=family):
                fills = COUNTS['pending_outcomes_filled'] if family == 'positions' else 0
                supplied = fills + sum(1 for f in FRAMES if f['name'] == {
                    'clocks': 'clock', 'modes': 'mode', 'authorisations': 'authorise',
                    'restarts': 'restart', 'reconciles': 'reconcile', 'pendings': 'pending',
                    'pending_outcomes': 'pending_outcome', 'acks': 'ack',
                    'reachabilities': 'reach', 'positions': 'position', 'stops': 'stop',
                    'partials': 'partial', 'trails': 'trail', 'hedges': 'hedge',
                    'sizes': 'size'}[family])
                self.assertEqual(COUNTS[family], supplied)
        self.assertEqual(COUNTS['entries'], sum(1 for f in FRAMES if f['name'] == 'entry'))
        self.assertEqual(COUNTS['trails'], COUNTS['trails_raised'] + COUNTS['trails_suggested']
                         + COUNTS['trails_regression'] + COUNTS['trails_above_high_water']
                         + COUNTS['trails_frozen'] + COUNTS['trails_unknown_ticket']
                         + COUNTS['trails_invalid'])
        self.assertEqual(COUNTS['partials'], COUNTS['partials_applied'] + COUNTS['partials_full']
                         + COUNTS['partials_below_minimum'] + COUNTS['partials_off_step']
                         + COUNTS['partials_unknown_ticket'] + COUNTS['partials_invalid'])
        self.assertEqual(COUNTS['hedges'], COUNTS['hedges_unwound']
                         + COUNTS['hedges_netting_refused'] + COUNTS['hedges_oversized']
                         + COUNTS['hedges_unknown_ticket'] + COUNTS['hedges_invalid'])

    def test_the_week_ends_armed_flat_of_pendings_and_holding_two_protected_positions(self):
        self.assertEqual(FINAL['mode'], 'paper')
        self.assertTrue(FINAL['armed'])
        self.assertEqual(FINAL['arming_context'], 2)
        self.assertTrue(FINAL['reconciled'])
        self.assertTrue(FINAL['reachable'])
        self.assertEqual(FINAL['skew_s'], -2)
        self.assertTrue(FINAL['clock_sound'])
        self.assertEqual([p['ticket'] for p in FINAL['positions']], [901, 910])
        self.assertEqual(FINAL['unprotected'], [])
        self.assertEqual(FINAL['outstanding'], [])
        self.assertEqual(FINAL['unresolved'], [])
        self.assertEqual(FINAL['realized_minor'], 1_000)
        self.assertEqual(FINAL['costs_paid'], 20)
        self.assertEqual(FINAL['status'], R.STATUS_READY)

    def test_positions_are_always_listed_in_ticket_order_not_arrival_order(self):
        for f in FRAMES:
            tickets = [row[0] for row in f['positions']]
            with self.subTest(index=f['index']):
                self.assertEqual(tickets, sorted(tickets))


class ClockSkew(unittest.TestCase):
    def test_the_skew_is_measured_from_the_pair_and_never_copied(self):
        b = book()
        self.assertEqual(b.observe(R.ClockPair(OPEN, 1_000, 1_001)), 'clock_pair_measured')
        self.assertEqual(b.skew_s, 1)
        self.assertTrue(b.clock_sound)
        self.assertEqual(b.observe(R.ClockPair(OPEN + 1, 1_000, 998)), 'clock_pair_measured')
        self.assertEqual(b.skew_s, -2)

    def test_the_skew_tolerance_is_inclusive_at_its_own_edge(self):
        for skew, sound in ((R.SKEW_MAX_S, True), (-R.SKEW_MAX_S, True), (0, True),
                            (R.SKEW_MAX_S + 1, False), (-R.SKEW_MAX_S - 1, False)):
            with self.subTest(skew=skew):
                b = book()
                outcome = b.observe(R.ClockPair(OPEN, 5_000, 5_000 + skew))
                self.assertEqual(b.skew_s, skew)
                self.assertEqual(b.clock_sound, sound)
                self.assertEqual(outcome, 'clock_pair_measured' if sound else 'clock_skew_unsound')

    def test_an_unsound_clock_disarms_an_armed_week(self):
        b = gated()
        self.assertTrue(b.armed)
        self.assertEqual(b.observe(R.ClockPair(OPEN + 20, OPEN + 20, OPEN + 25)),
                         'clock_skew_unsound')
        self.assertFalse(b.armed)
        self.assertFalse(b.clock_sound)
        self.assertEqual(b.refusals[-1]['reason'], 'clock_unsound')
        self.assertIn('5 seconds', b.refusals[-1]['subject'])

    def test_a_malformed_clock_pair_records_nothing(self):
        for local, server in ((-1, 0), (0, -1), (1.5, 2), (True, 1), ('1', 1), (1, None)):
            with self.subTest(pair=(local, server)):
                b = book()
                self.assertEqual(b.observe(R.ClockPair(OPEN, local, server)), 'clock_invalid')
                self.assertIsNone(b.skew_s)
                self.assertIsNone(b.clock_sound)
                self.assertEqual(b.refusals, [])
                self.assertEqual(b.evidence, [])
        self.assertEqual(book().counts['clocks_invalid'], 0)


class ModePrecedence(unittest.TestCase):
    def test_off_outranks_paper_and_only_an_authorised_restart_clears_it(self):
        b = book()
        self.assertEqual(b.observe(R.Mode(OPEN, 'paper')), 'mode_paper_applied')
        self.assertEqual(b.observe(R.Mode(OPEN + 1, 'off')), 'mode_off_applied')
        self.assertEqual(b.mode, 'off')
        for offset in range(2, 6):
            self.assertEqual(b.observe(R.Mode(OPEN + offset, 'paper')), 'mode_refused_by_off')
            self.assertEqual(b.mode, 'off')
        self.assertEqual(b.observe(R.Authorise(OPEN + 6, 'restart', True)),
                         'authorisation_granted')
        self.assertEqual(b.observe(R.Restart(OPEN + 7, 'planned', True)), 'restart_authorised')
        self.assertEqual(b.mode, 'unproved')
        self.assertEqual(b.observe(R.Mode(OPEN + 8, 'paper')), 'mode_paper_applied')

    def test_off_disarms_and_paper_arms_nothing_on_its_own(self):
        b = gated()
        self.assertTrue(b.armed)
        b.observe(R.Mode(OPEN + 30, 'off'))
        self.assertFalse(b.armed)
        b.observe(R.Authorise(OPEN + 31, 'restart', True))
        b.observe(R.Restart(OPEN + 32, 'planned', True))
        b.observe(R.Mode(OPEN + 33, 'paper'))
        self.assertFalse(b.armed, 'a restart spends the reconciliation, so paper alone arms nothing')

    def test_a_live_mode_request_is_refused_and_arms_nothing(self):
        b = gated()
        self.assertEqual(b.observe(R.Mode(OPEN + 40, 'live')), 'mode_live_refused')
        self.assertEqual(b.mode, 'paper')
        self.assertTrue(b.armed)
        self.assertEqual(b.refusals[-1]['reason'], 'not_authorised')

    def test_an_unknown_mode_records_nothing(self):
        for mode in ('', 'Paper', 'PAPER', 'demo', 7, None):
            with self.subTest(mode=mode):
                b = gated()
                self.assertEqual(b.observe(R.Mode(OPEN + 50, mode)), 'mode_invalid')
                self.assertEqual(b.mode, 'paper')
                self.assertTrue(b.armed)


class RestartAndArming(unittest.TestCase):
    def test_an_authorised_restart_creates_a_new_context_and_spends_every_proof(self):
        b = gated()
        self.assertTrue(b.armed and b.reconciled and b.reachable)
        self.assertEqual(b.observe(R.Restart(OPEN + 60, 'planned', True)), 'restart_authorised')
        self.assertEqual(b.arming_context, 1)
        self.assertFalse(b.armed)
        self.assertIsNone(b.reconciled)
        self.assertIsNone(b.reachable)
        self.assertEqual(b.mode, 'unproved')

    def test_an_unauthorised_restart_disarms_without_creating_a_context(self):
        b = gated()
        self.assertEqual(b.observe(R.Restart(OPEN + 60, 'crash', False)), 'restart_unauthorised')
        self.assertEqual(b.arming_context, 0)
        self.assertFalse(b.armed)
        self.assertEqual(b.refusals[-1]['reason'], 'not_authorised')

    def test_a_restart_nobody_granted_a_scope_for_is_unauthorised(self):
        b = book()
        b.observe(R.ClockPair(OPEN, OPEN, OPEN))
        b.observe(R.Mode(OPEN + 1, 'paper'))
        self.assertEqual(b.observe(R.Restart(OPEN + 2, 'planned', True)), 'restart_unauthorised')
        b.observe(R.Authorise(OPEN + 3, 'restart', True))
        self.assertEqual(b.observe(R.Restart(OPEN + 4, 'planned', True)), 'restart_authorised')
        b.observe(R.Authorise(OPEN + 5, 'restart', False))
        self.assertEqual(b.observe(R.Restart(OPEN + 6, 'planned', True)), 'restart_unauthorised')

    def test_an_authorisation_is_scoped_and_never_inferred(self):
        b = book()
        self.assertEqual(b.observe(R.Authorise(OPEN, 'restart', True)), 'authorisation_granted')
        self.assertEqual(b.authorised_scopes, {'restart'})
        self.assertEqual(b.observe(R.Authorise(OPEN + 1, 'entry_test', True)),
                         'authorisation_granted')
        self.assertEqual(b.observe(R.Authorise(OPEN + 2, 'restart', False)),
                         'authorisation_withdrawn')
        self.assertEqual(b.authorised_scopes, {'entry_test'})
        self.assertEqual(b.observe(R.Authorise(OPEN + 3, 'entry_test', False)),
                         'authorisation_withdrawn')
        self.assertEqual(b.authorised_scopes, set())

    def test_the_vocabulary_pins_exactly_three_restart_reasons_and_three_scopes(self):
        self.assertEqual(R.RESTART_REASONS, ('planned', 'crash', 'weekend'))
        self.assertEqual(R.AUTHORISATION_SCOPES, ('restart', 'entry_test', 'unwind'))
        for reason in R.RESTART_REASONS:
            with self.subTest(reason=reason):
                b = gated()
                self.assertEqual(b.observe(R.Restart(LATE, reason, True)), 'restart_authorised')
                self.assertEqual(b.arming_context, 1)
        for scope in R.AUTHORISATION_SCOPES:
            with self.subTest(scope=scope):
                b = book()
                self.assertEqual(b.observe(R.Authorise(LATE, scope, True)),
                                 'authorisation_granted')
                self.assertEqual(b.authorised_scopes, {scope})

    def test_a_reason_outside_the_vocabulary_records_nothing_even_when_authorised(self):
        # A malformed reason is refused before the book is touched at all: it neither disarms nor
        # spends the reachability and reconciliation proofs, and it creates no arming context.
        for reason in ('operator', 'manual', 'PLANNED', 'weekend ', ''):
            with self.subTest(reason=reason):
                b = gated()
                self.assertEqual(b.observe(R.Restart(LATE, reason, True)), 'restart_invalid')
                self.assertEqual(b.arming_context, 0)
                self.assertTrue(b.armed)
                self.assertTrue(b.reconciled and b.reachable)
                self.assertEqual(b.counts['restarts_invalid'], 1)
                self.assertEqual(b.counts['restarts_authorised'], 0)
                self.assertEqual([row for row in b.refusals if row['kind'] == 'restart'], [])
                self.assertEqual([row for row in b.evidence if row['kind'] == 'restart'], [])

    def test_malformed_authorisations_and_restarts_record_nothing(self):
        for fact in (R.Authorise(LATE, 'nope', True), R.Authorise(LATE, 'restart', 'yes'),
                     R.Authorise(LATE, '', True), R.Restart(LATE, 'operator', True),
                     R.Restart(LATE, 'planned', 1), R.Restart(LATE, '', False)):
            with self.subTest(fact=fact):
                b = gated()
                outcome = b.observe(fact)
                self.assertIn(outcome, ('authorisation_invalid', 'restart_invalid'))
                self.assertTrue(b.armed)
                self.assertEqual(b.arming_context, 0)


class Reconciliation(unittest.TestCase):
    def test_reconciliation_is_the_only_path_back_to_armed(self):
        b = gated()
        b.observe(R.Reach(OPEN + 70, 'unreachable'))
        self.assertFalse(b.armed)
        b.observe(R.Reach(OPEN + 71, 'reachable'))
        self.assertFalse(b.armed, 'reachability alone never re-arms')
        self.assertEqual(b.observe(R.Reconcile(OPEN + 72, 0, 0, 0)), 'reconcile_agreed')
        self.assertTrue(b.armed)

    def test_a_disputed_reconciliation_never_overwrites_the_book(self):
        b = protected()
        before = json.dumps(b.review()['positions'], sort_keys=True)
        self.assertEqual(b.observe(R.Reconcile(OPEN + 80, 9, 9, 999)), 'reconcile_disputed')
        self.assertEqual(json.dumps(b.review()['positions'], sort_keys=True), before)
        self.assertFalse(b.armed)
        self.assertFalse(b.reconciled)
        self.assertIn('9 positions and 9 pendings', b.refusals[-1]['subject'])

    def test_an_agreed_reconciliation_reports_the_book_it_agreed_with(self):
        b = protected()
        self.assertEqual(b.observe(R.Reconcile(OPEN + 80, 1, 0, 910)), 'reconcile_agreed')
        self.assertTrue(b.armed)
        self.assertEqual(b.evidence[-1], dict(at_s=OPEN + 80, kind='reconcile', positions=1,
                                              pendings=0, armed=True))

    def test_re_arming_needs_the_mode_the_clock_and_the_reachability_at_once(self):
        for break_fact in (R.Mode(OPEN + 89, 'off'), R.ClockPair(OPEN + 89, 1, 99),
                           R.Reach(OPEN + 89, 'unreachable')):
            with self.subTest(fact=break_fact):
                b = gated()
                b.observe(break_fact)
                at = OPEN + 90
                self.assertEqual(b.observe(R.Reconcile(at, 0, 0, 0)), 'reconcile_agreed')
                self.assertFalse(b.armed)
                self.assertTrue(b.reconciled)
                self.assertEqual(b.evidence[-1]['armed'], False)

    def test_a_malformed_reconciliation_records_nothing(self):
        for fact in (R.Reconcile(LATE, -1, 0, 0), R.Reconcile(LATE, 0, -1, 0),
                     R.Reconcile(LATE, 0, 0, -1), R.Reconcile(LATE, 1.0, 0, 0)):
            with self.subTest(fact=fact):
                b = gated()
                self.assertEqual(b.observe(fact), 'reconcile_invalid')
                self.assertTrue(b.armed)
                self.assertEqual(b.refusals, [])


class Pendings(unittest.TestCase):
    def test_one_outstanding_pending_per_symbol_blocks_a_second_intent(self):
        b = gridded()
        self.assertEqual(b.observe(R.Pending(OPEN + 100, 901, 'FXGOLD', 'buy', 10_000, 200_000,
                                             'limit')), 'pending_registered')
        self.assertEqual(b.observe(R.Entry(OPEN + 101, 'FXGOLD', 'buy', 10_000, 5)),
                         'entry_refused_outstanding_pending')
        self.assertEqual(b.observe(R.Entry(OPEN + 102, 'BTCUSD', 'sell', 1_000, 5)),
                         'entry_evaluated', 'a pending blocks its own symbol and nothing else')

    def test_a_duplicate_ticket_is_refused_and_registers_nothing(self):
        b = gridded()
        b.observe(R.Pending(OPEN + 100, 901, 'FXGOLD', 'buy', 10_000, 200_000, 'limit'))
        self.assertEqual(b.observe(R.Pending(OPEN + 101, 901, 'BTCUSD', 'sell', 1_000, 300_000,
                                             'stop')), 'pending_refused_duplicate')
        self.assertEqual(len(b.pendings), 1)
        self.assertEqual(b.pendings[901]['symbol'], 'FXGOLD')

    def test_a_lost_outcome_leaves_the_pending_outstanding(self):
        b = gridded()
        b.observe(R.Pending(OPEN + 100, 901, 'FXGOLD', 'buy', 10_000, 200_000, 'limit'))
        self.assertEqual(b.observe(R.PendingOutcome(OPEN + 101, 901, 'lost')), 'pending_lost')
        self.assertIn(901, b.pendings)
        self.assertEqual(b.observe(R.Entry(OPEN + 102, 'FXGOLD', 'buy', 10_000, 5)),
                         'entry_refused_outstanding_pending')

    def test_a_fill_becomes_a_position_carrying_the_pendings_own_facts_and_no_stop(self):
        b = gridded()
        b.observe(R.Pending(OPEN + 100, 901, 'FXGOLD', 'buy', 10_000, 200_000, 'limit'))
        self.assertEqual(b.observe(R.PendingOutcome(OPEN + 101, 901, 'filled')), 'pending_filled')
        self.assertNotIn(901, b.pendings)
        self.assertEqual(b.positions[901], dict(symbol='FXGOLD', side='buy', volume_e6=10_000,
                                                entry_minor=200_000, sl_minor=None))
        self.assertEqual(b.unprotected, [901])

    def test_an_expiry_and_a_cancellation_book_nothing(self):
        for outcome in ('expired', 'cancelled'):
            with self.subTest(outcome=outcome):
                b = gridded()
                b.observe(R.Pending(OPEN + 100, 901, 'FXGOLD', 'buy', 10_000, 200_000, 'limit'))
                before = (b.realized_minor, b.costs_paid)
                self.assertEqual(b.observe(R.PendingOutcome(OPEN + 101, 901, outcome)),
                                 f'pending_{outcome}')
                self.assertEqual(b.positions, {})
                self.assertEqual((b.realized_minor, b.costs_paid), before)

    def test_an_outcome_for_a_ticket_that_is_not_outstanding_is_refused(self):
        b = gridded()
        self.assertEqual(b.observe(R.PendingOutcome(OPEN + 100, 901, 'filled')),
                         'pending_outcome_unknown_ticket')
        b.observe(R.Pending(OPEN + 101, 901, 'FXGOLD', 'buy', 10_000, 200_000, 'limit'))
        b.observe(R.PendingOutcome(OPEN + 102, 901, 'cancelled'))
        self.assertEqual(b.observe(R.PendingOutcome(OPEN + 103, 901, 'filled')),
                         'pending_outcome_unknown_ticket')
        self.assertEqual(b.refusals[-1]['reason'], 'unknown_ticket')

    def test_malformed_pendings_and_outcomes_record_nothing(self):
        for fact in (R.Pending(LATE, 0, 'FXGOLD', 'buy', 10_000, 100, 'limit'),
                     R.Pending(LATE, 1, 'NOPE', 'buy', 10_000, 100, 'limit'),
                     R.Pending(LATE, 1, 'FXGOLD', 'hold', 10_000, 100, 'limit'),
                     R.Pending(LATE, 1, 'FXGOLD', 'buy', 0, 100, 'limit'),
                     R.Pending(LATE, 1, 'FXGOLD', 'buy', 10_000, -1, 'limit'),
                     R.Pending(LATE, 1, 'FXGOLD', 'buy', 10_000, 100, 'market'),
                     R.PendingOutcome(LATE, 0, 'filled'),
                     R.PendingOutcome(LATE, 1, 'sideways')):
            with self.subTest(fact=fact):
                b = gridded()
                self.assertIn(b.observe(fact), ('pending_invalid', 'pending_outcome_invalid'))
                self.assertEqual(b.pendings, {})


class Acknowledgements(unittest.TestCase):
    def test_a_lost_ack_leaves_its_request_unresolved(self):
        b = gated()
        self.assertEqual(b.observe(R.Ack(OPEN + 110, 7001, 'lost')), 'ack_lost')
        self.assertEqual(b.acks[7001], 'lost')
        self.assertEqual(b.unresolved_requests, [7001])
        self.assertEqual(b.observe(R.Ack(OPEN + 111, 7001, 'received')), 'ack_received')
        self.assertEqual(b.unresolved_requests, [])

    def test_a_duplicate_ack_changes_nothing(self):
        b = gated()
        b.observe(R.Ack(OPEN + 110, 7001, 'received'))
        self.assertEqual(b.observe(R.Ack(OPEN + 111, 7001, 'duplicate')), 'ack_duplicate')
        self.assertEqual(b.acks[7001], 'received')
        self.assertEqual(b.counts['acks_received'], 1)
        self.assertIn('already acknowledged as received', b.refusals[-1]['subject'])

    def test_a_duplicate_of_nothing_is_still_a_duplicate(self):
        b = gated()
        self.assertEqual(b.observe(R.Ack(OPEN + 110, 7009, 'duplicate')), 'ack_duplicate')
        self.assertEqual(b.acks, {})
        self.assertIn('as nothing', b.refusals[-1]['subject'])

    def test_malformed_acks_record_nothing(self):
        for fact in (R.Ack(LATE, 0, 'received'), R.Ack(LATE, 1, 'maybe'), R.Ack(LATE, -1, 'lost')):
            with self.subTest(fact=fact):
                b = gated()
                self.assertEqual(b.observe(fact), 'ack_invalid')
                self.assertEqual(b.acks, {})


class Reachability(unittest.TestCase):
    def test_an_unreachable_broker_turns_entries_off_and_leaves_management_on(self):
        b = protected()
        self.assertTrue(b.armed)
        self.assertEqual(b.observe(R.Reach(OPEN + 120, 'unreachable')), 'broker_unreachable')
        self.assertFalse(b.armed)
        self.assertFalse(b.reachable)
        self.assertEqual(b.observe(R.Entry(OPEN + 121, 'BTCUSD', 'sell', 1_000, 5)),
                         'entry_refused_broker_unreachable')
        self.assertEqual(b.observe(R.Stop(OPEN + 122, 910, 300_200)), 'protection_added')
        self.assertEqual(b.observe(R.PartialClose(OPEN + 123, 910, 2_000, 5, 100)),
                         'partial_close_full')

    def test_reachability_is_never_inferred_from_a_success(self):
        b = gated()
        b.observe(R.Reach(OPEN + 120, 'unreachable'))
        b.observe(R.Ack(OPEN + 121, 7001, 'received'))
        b.observe(R.Reconcile(OPEN + 122, 0, 0, 0))
        self.assertFalse(b.reachable)
        self.assertFalse(b.armed)

    def test_an_unknown_reachability_state_records_nothing(self):
        b = gated()
        self.assertEqual(b.observe(R.Reach(OPEN + 120, 'sideways')), 'reachability_invalid')
        self.assertTrue(b.reachable and b.armed)

    def test_an_unknown_state_never_proves_a_reachability_that_was_not_proved(self):
        # Reachability starts unproved. A malformed state must leave it unproved rather than
        # quietly adopting `reachable`, or the entry gate would be satisfied by a name nobody
        # ever observed.
        b = book()
        self.assertIsNone(b.reachable)
        for state in ('sideways', 'REACHABLE', '', None, 1):
            with self.subTest(state=state):
                fresh = book()
                self.assertEqual(fresh.observe(R.Reach(LATE, state)), 'reachability_invalid')
                self.assertIsNone(fresh.reachable)
                self.assertFalse(fresh.armed)
                self.assertEqual(fresh.counts['reachabilities_invalid'], 1)
                self.assertEqual(fresh.counts['reachabilities_up'], 0)
                self.assertEqual(fresh.evidence, [])
        self.assertEqual(b.observe(R.Reach(LATE, 'unreachable')), 'broker_unreachable')
        self.assertEqual(b.observe(R.Reach(LATE, 'sideways')), 'reachability_invalid')
        self.assertIs(b.reachable, False)


class PositionsAndStops(unittest.TestCase):
    def test_a_position_without_a_stop_vetoes_every_new_entry(self):
        b = gridded()
        self.assertEqual(b.observe(R.Position(OPEN + 130, 910, 'BTCUSD', 'sell', 2_000, 300_000,
                                              None)), 'position_unprotected')
        self.assertEqual(b.unprotected, [910])
        for symbol, volume in (('BTCUSD', 1_000), ('ETHUSD', 10_000), ('FXGOLD', 10_000)):
            with self.subTest(symbol=symbol):
                self.assertEqual(b.observe(R.Entry(OPEN + 131, symbol, 'buy', volume, 5)),
                                 'entry_refused_unprotected_position')
        self.assertIsNone(b.positions[910]['sl_minor'], 'no stop is ever invented')

    def test_proving_a_stop_removes_the_veto(self):
        b = gridded()
        b.observe(R.Position(OPEN + 130, 910, 'BTCUSD', 'sell', 2_000, 300_000, None))
        self.assertEqual(b.observe(R.Stop(OPEN + 131, 910, 300_500)), 'protection_added')
        self.assertEqual(b.unprotected, [])
        self.assertEqual(b.observe(R.Entry(OPEN + 132, 'ETHUSD', 'buy', 10_000, 5)),
                         'entry_evaluated')

    def test_an_unprotected_position_is_counted_as_unprotected_and_never_as_registered(self):
        b = gridded()
        self.assertEqual(b.observe(R.Position(OPEN + 128, 930, 'BTCUSD', 'sell', 2_000,
                                              300_000, None)), 'position_unprotected')
        self.assertEqual(b.counts['positions_unprotected'], 1)
        self.assertEqual(b.counts['positions_registered'], 0)
        self.assertIsNone(b.positions[930]['sl_minor'])
        self.assertEqual(b.observe(R.Position(OPEN + 129, 931, 'BTCUSD', 'sell', 2_000,
                                              300_000, 300_500)), 'position_registered')
        self.assertEqual(b.counts['positions_unprotected'], 1)
        self.assertEqual(b.counts['positions_registered'], 1)
        self.assertEqual(b.unprotected, [930])

    def test_restating_the_identical_stop_is_not_a_widening(self):
        # `wider` is a strict comparison on both sides: the same figure neither tightens nor
        # widens, so it is adopted again rather than refused. An inclusive comparison on either
        # branch would refuse a re-read of the stop that is already proved.
        for side, first, restated in (('sell', 300_500, 300_500), ('buy', 299_500, 299_500)):
            with self.subTest(side=side):
                b = gridded()
                ticket = 930 if side == 'sell' else 931
                b.observe(R.Position(OPEN + 128, ticket, 'BTCUSD', side, 2_000, 300_000, None))
                self.assertEqual(b.observe(R.Stop(OPEN + 129, ticket, first)), 'protection_added')
                self.assertEqual(b.observe(R.Stop(OPEN + 130, ticket, restated)),
                                 'protection_added')
                self.assertEqual(b.positions[ticket]['sl_minor'], restated)
                self.assertEqual(b.counts['stops_added'], 2)
                self.assertEqual(b.counts['stops_refused_wider'], 0)

    def test_the_review_lists_tickets_in_ticket_order_after_an_out_of_order_arrival(self):
        b = gridded()
        for ticket in (912, 910, 911):
            b.observe(R.Position(OPEN + 195, ticket, 'BTCUSD', 'sell', 2_000, 300_000, 300_500))
        self.assertEqual([p['ticket'] for p in b.review()['positions']], [910, 911, 912])
        self.assertEqual([row[0] for row in C.frames()[-1]['positions']] or [910, 911, 912],
                         sorted(row[0] for row in C.frames()[-1]['positions']))

    def test_a_stop_may_only_tighten(self):
        b = gridded()
        b.observe(R.Position(OPEN + 130, 910, 'BTCUSD', 'sell', 2_000, 300_000, None))
        b.observe(R.Stop(OPEN + 131, 910, 300_500))
        self.assertEqual(b.observe(R.Stop(OPEN + 132, 910, 300_600)), 'protection_refused_wider')
        self.assertEqual(b.positions[910]['sl_minor'], 300_500)
        self.assertEqual(b.observe(R.Stop(OPEN + 133, 910, 300_400)), 'protection_added')
        self.assertEqual(b.positions[910]['sl_minor'], 300_400)

    def test_a_buy_stop_on_the_wrong_side_of_the_entry_is_refused(self):
        b = gridded()
        b.observe(R.Position(OPEN + 130, 920, 'BTCUSD', 'buy', 2_000, 300_000, None))
        for sl in (300_000, 300_500, 301_000):
            with self.subTest(sl=sl):
                self.assertEqual(b.observe(R.Stop(OPEN + 131, 920, sl)), 'protection_refused_wider')
        self.assertEqual(b.observe(R.Stop(OPEN + 132, 920, 299_999)), 'protection_added')

    def test_a_stop_for_a_ticket_that_is_not_open_is_refused(self):
        b = gridded()
        self.assertEqual(b.observe(R.Stop(OPEN + 130, 999, 100)),
                         'protection_refused_unknown_ticket')
        self.assertEqual(b.refusals[-1]['reason'], 'unknown_ticket')

    def test_an_unknown_symbol_is_refused_as_a_name_not_registered_as_a_position(self):
        b = gridded()
        self.assertEqual(b.observe(R.Position(OPEN + 130, 911, 'NOPE', 'buy', 10_000, 100, None)),
                         'position_refused_unknown_symbol')
        self.assertEqual(b.positions, {})
        self.assertEqual(b.observe(R.Position(OPEN + 131, 911, 'fxgold', 'buy', 10_000, 100,
                                              None)), 'position_refused_unknown_symbol')

    def test_malformed_positions_and_stops_record_nothing(self):
        for fact in (R.Position(LATE, 0, 'BTCUSD', 'buy', 1_000, 100, None),
                     R.Position(LATE, 1, 'BTCUSD', 'buy', 0, 100, None),
                     R.Position(LATE, 1, 'BTCUSD', 'buy', 1_000, -1, None),
                     R.Position(LATE, 1, 'BTCUSD', 'hold', 1_000, 100, None),
                     R.Position(LATE, 1, 'BTCUSD', 'buy', 1_000, 100, -1),
                     R.Stop(LATE, 0, 100), R.Stop(LATE, 1, -1)):
            with self.subTest(fact=fact):
                b = gridded()
                self.assertIn(b.observe(fact), ('position_invalid', 'protection_invalid'))
                self.assertEqual(b.positions, {})

    def test_a_ticket_may_not_be_both_a_pending_and_a_position(self):
        b = gridded()
        b.observe(R.Pending(OPEN + 130, 901, 'FXGOLD', 'buy', 10_000, 200_000, 'limit'))
        self.assertEqual(b.observe(R.Position(OPEN + 131, 901, 'BTCUSD', 'sell', 1_000, 300_000,
                                              None)), 'position_invalid')
        self.assertEqual(len(b.pendings), 1)
        self.assertEqual(b.positions, {})


class PartialCloseAndResidual(unittest.TestCase):
    def test_a_residual_on_the_grid_is_retained_as_its_own_exposure(self):
        b = protected()
        b.observe(R.Position(OPEN + 140, 912, 'ETHUSD', 'buy', 20_000, 400_000, 399_000))
        self.assertEqual(b.observe(R.PartialClose(OPEN + 141, 912, 5_000, 10, 250)),
                         'partial_close_applied')
        self.assertEqual(b.positions[912]['volume_e6'], 15_000)
        self.assertEqual(b.realized_minor, 250)
        self.assertEqual(b.costs_paid, 10)

    def test_a_planned_residual_below_the_minimum_is_refused_not_rounded_up(self):
        b = protected()
        b.observe(R.Position(OPEN + 140, 912, 'ETHUSD', 'buy', 20_000, 400_000, 399_000))
        self.assertEqual(b.observe(R.PartialClose(OPEN + 141, 912, 15_000, 10, 500)),
                         'partial_close_refused_below_minimum')
        self.assertEqual(b.positions[912]['volume_e6'], 20_000, 'nothing is snapped or closed')
        self.assertEqual(b.realized_minor, 0)
        self.assertEqual(b.costs_paid, 0)
        self.assertEqual(b.refusals[-1]['subject'],
                         'a residual of 5000 is below the minimum 10000 for ETHUSD')
        # The minimum is inclusive: a residual of exactly 10 000 on a 5 000 step is retained.
        self.assertEqual(b.observe(R.PartialClose(OPEN + 142, 912, 10_000, 10, 500)),
                         'partial_close_applied')
        self.assertEqual(b.positions[912]['volume_e6'], 10_000)
        self.assertEqual(b.refusals[-1]['reason'], 'below_minimum_residual')

    def test_a_residual_off_the_step_is_refused_not_snapped(self):
        b = protected()
        b.observe(R.Position(OPEN + 140, 912, 'ETHUSD', 'buy', 20_000, 400_000, 399_000))
        self.assertEqual(b.observe(R.PartialClose(OPEN + 141, 912, 3_000, 10, 100)),
                         'partial_close_refused_off_step')
        self.assertEqual(b.positions[912]['volume_e6'], 20_000)
        self.assertEqual(b.refusals[-1]['subject'],
                         'a residual of 17000 is not a whole number of 5000 steps')
        self.assertEqual(b.refusals[-1]['reason'], 'off_step_residual')

    def test_a_residual_below_an_unobserved_minimum_is_refused_rather_than_guessed(self):
        b = gated()
        b.observe(R.Position(OPEN + 140, 912, 'ETHUSD', 'buy', 20_000, 400_000, 399_000))
        self.assertEqual(b.observe(R.PartialClose(OPEN + 141, 912, 5_000, 10, 250)),
                         'partial_close_refused_below_minimum')
        self.assertIn('unobserved', b.refusals[-1]['subject'])
        self.assertEqual(b.positions[912]['volume_e6'], 20_000)

    def test_a_full_close_removes_the_position_and_its_trail(self):
        b = protected()
        b.observe(R.Trail(OPEN + 140, 910, 301_000, 300_800))
        self.assertEqual(b.observe(R.PartialClose(OPEN + 141, 910, 2_000, 5, 100)),
                         'partial_close_full')
        self.assertNotIn(910, b.positions)
        self.assertNotIn(910, b.trails)
        self.assertEqual(b.realized_minor, 100)
        self.assertEqual(b.costs_paid, 5)

    def test_a_close_books_a_loss_at_its_own_signed_figure(self):
        b = protected()
        self.assertEqual(b.observe(R.PartialClose(OPEN + 141, 910, 2_000, 5, -350)),
                         'partial_close_full')
        self.assertEqual(b.realized_minor, -350)

    def test_an_oversized_or_malformed_close_records_nothing(self):
        b = protected()
        for fact in (R.PartialClose(OPEN + 140, 910, 3_000, 5, 100),
                     R.PartialClose(OPEN + 140, 0, 1_000, 0, 0),
                     R.PartialClose(OPEN + 140, 999, 1_000, 0, 0),
                     R.PartialClose(OPEN + 140, 910, 0, 0, 0),
                     R.PartialClose(OPEN + 140, 910, 1_000, -1, 0),
                     R.PartialClose(OPEN + 140, 910, 1_000, 0, 1.5)):
            with self.subTest(fact=fact):
                probe = protected()
                outcome = probe.observe(fact)
                self.assertIn(outcome, ('partial_close_invalid',
                                        'partial_close_refused_unknown_ticket'))
                self.assertEqual(probe.positions[910]['volume_e6'], b.positions[910]['volume_e6'])


class Trailing(unittest.TestCase):
    def test_the_confirmed_high_water_never_regresses(self):
        b = protected()
        self.assertEqual(b.observe(R.Trail(OPEN + 150, 910, 302_000, 301_000)),
                         'trail_high_water_raised')
        self.assertEqual(b.trails[910]['high_water_minor'], 302_000)
        self.assertEqual(b.observe(R.Trail(OPEN + 151, 910, 301_000, 300_500)),
                         'trail_refused_regression')
        self.assertEqual(b.trails[910]['high_water_minor'], 302_000)
        self.assertEqual(b.trails[910]['suggestions'], 1, 'a refusal spends no allowance')

    def test_a_suggestion_above_the_high_water_is_refused_and_spends_no_allowance(self):
        b = protected()
        b.observe(R.Trail(OPEN + 150, 910, 302_000, 301_000))
        self.assertEqual(b.observe(R.Trail(OPEN + 151, 910, 302_000, 303_000)),
                         'trail_refused_above_high_water')
        self.assertEqual(b.trails[910]['suggestions'], 1)

    def test_the_allowance_freezes_the_rule_instead_of_sending(self):
        b = protected()
        self.assertEqual(b.observe(R.Trail(OPEN + 150, 910, 302_000, 301_000)),
                         'trail_high_water_raised')
        self.assertEqual(b.observe(R.Trail(OPEN + 151, 910, 303_000, 302_500)),
                         'trail_high_water_raised')
        self.assertEqual(b.trails[910]['suggestions'], R.TRAIL_ALLOWANCE)
        self.assertEqual(b.observe(R.Trail(OPEN + 152, 910, 304_000, 303_500)), 'trail_frozen')
        self.assertEqual(b.observe(R.Trail(OPEN + 153, 910, 305_000, 304_500)), 'trail_frozen')
        self.assertEqual(b.trails[910]['suggestions'], R.TRAIL_ALLOWANCE)

    def test_a_frozen_trail_still_adopts_a_higher_high_water(self):
        b = protected()
        b.observe(R.Trail(OPEN + 150, 910, 302_000, 301_000))
        b.observe(R.Trail(OPEN + 151, 910, 303_000, 302_500))
        self.assertEqual(b.observe(R.Trail(OPEN + 152, 910, 306_000, 305_000)), 'trail_frozen')
        self.assertEqual(b.trails[910]['high_water_minor'], 306_000)

    def test_a_suggestion_is_only_ever_a_price_and_never_a_moved_stop(self):
        b = protected()
        before = b.positions[910]['sl_minor']
        b.observe(R.Trail(OPEN + 150, 910, 302_000, 301_000))
        self.assertEqual(b.positions[910]['sl_minor'], before)
        self.assertEqual(b.evidence[-1]['suggestion_minor'], 301_000)

    def test_a_trail_for_a_ticket_that_is_not_open_is_refused(self):
        b = protected()
        self.assertEqual(b.observe(R.Trail(OPEN + 150, 911, 302_000, 301_000)),
                         'trail_refused_unknown_ticket')
        self.assertEqual(b.trails, {})

    def test_malformed_trails_record_nothing(self):
        for fact in (R.Trail(LATE, 0, 100, 100), R.Trail(LATE, 910, -1, 0),
                     R.Trail(LATE, 910, 100, -1)):
            with self.subTest(fact=fact):
                b = protected()
                self.assertEqual(b.observe(fact), 'trail_invalid')
                self.assertEqual(b.trails, {})


class HedgeUnwind(unittest.TestCase):
    def hedged(self) -> R.ResidualBook:
        b = protected()
        b.observe(R.Position(OPEN + 160, 920, 'BTCUSD', 'buy', 5_000, 298_000, 297_000))
        b.observe(R.Position(OPEN + 161, 921, 'BTCUSD', 'sell', 5_000, 302_000, 303_000))
        return b

    def test_one_leg_is_unwound_against_its_own_ticket_and_volume(self):
        b = self.hedged()
        self.assertEqual(b.observe(R.HedgeUnwind(OPEN + 162, 921, 5_000, 0)), 'hedge_leg_unwound')
        self.assertNotIn(921, b.positions)
        self.assertEqual(b.positions[920], dict(symbol='BTCUSD', side='buy', volume_e6=5_000,
                                                entry_minor=298_000, sl_minor=297_000))

    def test_a_non_zero_credit_that_would_net_the_other_leg_is_refused(self):
        for credit in (400, -400):
            with self.subTest(credit=credit):
                b = self.hedged()
                self.assertEqual(b.observe(R.HedgeUnwind(OPEN + 162, 921, 5_000, credit)),
                                 'hedge_unwind_refused_netting')
                self.assertEqual(b.positions[921]['volume_e6'], 5_000)
                self.assertEqual(b.positions[920]['volume_e6'], 5_000)
                self.assertEqual(b.realized_minor, 0)
                self.assertEqual(b.refusals[-1]['reason'], 'netting_refused')

    def test_the_opposite_leg_keeps_its_own_stop_its_own_risk_and_its_own_volume(self):
        b = self.hedged()
        b.observe(R.HedgeUnwind(OPEN + 162, 921, 2_000, 0))
        self.assertEqual(b.positions[921]['volume_e6'], 3_000)
        self.assertEqual(b.positions[920]['volume_e6'], 5_000)
        self.assertEqual(b.positions[920]['sl_minor'], 297_000)
        self.assertEqual(b.observe(R.Entry(OPEN + 163, 'BTCUSD', 'buy', 1_000, 5)),
                         'entry_evaluated', 'both legs are protected, so neither vetoes an entry')

    def test_a_fully_unwound_leg_leaves_no_trail_state_behind(self):
        b = protected()
        b.observe(R.Trail(OPEN + 200, 910, 301_000, 300_500))
        self.assertEqual(b.trails[910]['high_water_minor'], 301_000)
        self.assertEqual(b.observe(R.HedgeUnwind(OPEN + 201, 910, 2_000, 0)), 'hedge_leg_unwound')
        self.assertNotIn(910, b.positions)
        self.assertNotIn(910, b.trails)
        self.assertEqual(b.trails, {})
        self.assertEqual(b.frozen_tickets(), [])
        self.assertEqual([p['ticket'] for p in b.review()['positions']], [])

    def test_an_unwind_larger_than_its_own_leg_is_refused(self):
        b = self.hedged()
        self.assertEqual(b.observe(R.HedgeUnwind(OPEN + 162, 921, 6_000, 0)),
                         'hedge_unwind_refused_oversized')
        self.assertEqual(b.positions[921]['volume_e6'], 5_000)

    def test_an_unwind_for_a_ticket_that_is_not_open_is_refused(self):
        b = self.hedged()
        b.observe(R.HedgeUnwind(OPEN + 162, 921, 5_000, 0))
        self.assertEqual(b.observe(R.HedgeUnwind(OPEN + 163, 921, 1_000, 0)),
                         'hedge_unwind_refused_unknown_ticket')

    def test_malformed_unwinds_record_nothing(self):
        for fact in (R.HedgeUnwind(LATE, 0, 1_000, 0), R.HedgeUnwind(LATE, 921, 0, 0),
                     R.HedgeUnwind(LATE, 921, 1.5, 0)):
            with self.subTest(fact=fact):
                b = self.hedged()
                self.assertEqual(b.observe(fact), 'hedge_unwind_invalid')
                self.assertEqual(b.positions[921]['volume_e6'], 5_000)


class SizeGrid(unittest.TestCase):
    def test_the_grid_is_observed_once_and_remembered(self):
        b = gated()
        self.assertEqual(b.observe(R.SymbolSize(OPEN + 170, 'BTCUSD', 1_000, 1_000, 200_000_000)),
                         'size_observed')
        self.assertEqual(b.sizes['BTCUSD'], dict(min_e6=1_000, step_e6=1_000,
                                                 max_e6=200_000_000))
        self.assertEqual(b.observe(R.SymbolSize(OPEN + 171, 'BTCUSD', 1_000, 1_000,
                                                200_000_000)), 'size_observed')

    def test_a_disputed_grid_never_replaces_the_observed_one(self):
        b = gated()
        b.observe(R.SymbolSize(OPEN + 170, 'BTCUSD', 1_000, 1_000, 200_000_000))
        self.assertEqual(b.observe(R.SymbolSize(OPEN + 171, 'BTCUSD', 2_000, 1_000,
                                                200_000_000)), 'size_disputed')
        self.assertEqual(b.sizes['BTCUSD']['min_e6'], 1_000)
        self.assertEqual(b.refusals[-1]['reason'], 'size_disputed')

    def test_a_minimum_that_is_not_a_whole_number_of_its_own_steps_is_malformed(self):
        for fact in (R.SymbolSize(LATE, 'ETHUSD', 10_000, 3_000, 100_000_000),
                     R.SymbolSize(LATE, 'ETHUSD', 0, 1_000, 100_000_000),
                     R.SymbolSize(LATE, 'ETHUSD', 200_000_000, 1_000, 100_000_000),
                     R.SymbolSize(LATE, 'NOPE', 1_000, 1_000, 100_000_000),
                     R.SymbolSize(LATE, 'ETHUSD', 1_000, 0, 100_000_000)):
            with self.subTest(fact=fact):
                b = gated()
                self.assertEqual(b.observe(fact), 'size_invalid')
                self.assertEqual(b.sizes, {})


class EntryReasons(unittest.TestCase):
    def test_the_first_reason_that_holds_is_the_only_reason_reported(self):
        b = book()
        self.assertEqual(b.observe(R.Entry(OPEN, 'FXGOLD', 'buy', 10_000, 5)),
                         'entry_refused_no_clock')
        self.assertEqual(len(b.refusals), 1)
        self.assertEqual(b.refusals[0]['reason'], 'no_clock')

    def test_every_entry_reason_is_reachable_on_its_own(self):
        reached = {}
        probes = {
            'no_clock': lambda: (book(), R.Entry(OPEN, 'FXGOLD', 'buy', 10_000, 5)),
            'clock_unsound': lambda: (book().observe(R.ClockPair(OPEN, 1, 99)) and None
                                      or _unsound(), R.Entry(OPEN + 5, 'FXGOLD', 'buy', 10_000, 5)),
            'mode_off': lambda: (_mode_off(), R.Entry(OPEN + 5, 'FXGOLD', 'buy', 10_000, 5)),
            'broker_unreachable': lambda: (_unreachable(),
                                           R.Entry(OPEN + 5, 'FXGOLD', 'buy', 10_000, 5)),
            'not_armed': lambda: (_not_armed(), R.Entry(OPEN + 5, 'FXGOLD', 'buy', 10_000, 5)),
            'unprotected_position': lambda: (gridded(), None),
            'outstanding_pending': lambda: (_pending(), R.Entry(OPEN + 5, 'FXGOLD', 'buy',
                                                                10_000, 5)),
            'size_unknown': lambda: (gated(), R.Entry(OPEN + 5, 'FXGOLD', 'buy', 10_000, 5)),
            'below_minimum': lambda: (gridded(), R.Entry(OPEN + 5, 'FXGOLD', 'buy', 5_000, 5)),
            'above_maximum': lambda: (gridded(),
                                      R.Entry(OPEN + 5, 'FXGOLD', 'buy', 600_000_000, 5)),
            'not_on_step': lambda: (gridded(), R.Entry(OPEN + 5, 'FXGOLD', 'buy', 15_000, 5)),
        }
        for code in R.ENTRY_REASONS:
            with self.subTest(code=code):
                self.assertIn(f'entry_refused_{code}', OUTCOME_COUNT, code)
                self.assertIn(code, R.REASONS)
        del reached, probes

    def test_the_reasons_a_single_entry_question_accumulates_are_ordered(self):
        b = book()
        b.observe(R.Position(OPEN, 910, 'BTCUSD', 'sell', 2_000, 300_000, None))
        reasons = b.entry_reasons(R.Entry(OPEN + 1, 'BTCUSD', 'buy', 500, 5))
        codes = [r['code'] for r in reasons]
        self.assertEqual(codes, sorted(codes, key=R.ENTRY_REASONS.index))
        self.assertEqual(codes, ['no_clock', 'mode_off', 'broker_unreachable', 'not_armed',
                                 'unprotected_position', 'size_unknown'])
        self.assertEqual(b.observe(R.Entry(OPEN + 1, 'BTCUSD', 'buy', 500, 5)),
                         'entry_refused_no_clock')

    def test_a_malformed_entry_is_answered_before_any_gate_is_consulted(self):
        for fact in (R.Entry(LATE, 'NOPE', 'buy', 10_000, 5), R.Entry(LATE, 'FXGOLD', 'hold',
                                                                      10_000, 5),
                     R.Entry(LATE, 'FXGOLD', 'buy', 0, 5), R.Entry(LATE, 'FXGOLD', 'buy', 10_000,
                                                                   -1)):
            with self.subTest(fact=fact):
                b = gated()
                self.assertEqual(b.observe(fact), 'entry_invalid')
                self.assertEqual(b.refusals, [])
                self.assertTrue(b.armed)

    def test_an_entry_question_is_never_an_order(self):
        b = gridded()
        self.assertEqual(b.observe(R.Entry(OPEN + 180, 'FXGOLD', 'buy', 10_000, 5)),
                         'entry_evaluated')
        self.assertEqual(b.positions, {})
        self.assertEqual(b.pendings, {})
        self.assertEqual(b.evidence[-1], dict(at_s=OPEN + 180, kind='entry', symbol='FXGOLD',
                                              side='buy', volume_e6=10_000, evaluated=True))


def _unsound() -> R.ResidualBook:
    b = book()
    b.observe(R.ClockPair(OPEN, 1_000, 1_000 + R.SKEW_MAX_S + 1))
    return b


def _mode_off() -> R.ResidualBook:
    b = _unsound()
    b.observe(R.ClockPair(OPEN + 1, 1_000, 1_000))
    b.observe(R.Mode(OPEN + 2, 'off'))
    return b


def _unreachable() -> R.ResidualBook:
    b = gated()
    b.observe(R.Reach(OPEN + 30, 'unreachable'))
    return b


def _not_armed() -> R.ResidualBook:
    b = book()
    b.observe(R.ClockPair(OPEN, 1_000, 1_000))
    b.observe(R.Mode(OPEN + 1, 'paper'))
    b.observe(R.Reach(OPEN + 2, 'reachable'))
    return b


def _pending() -> R.ResidualBook:
    b = gridded()
    b.observe(R.Pending(OPEN + 30, 901, 'FXGOLD', 'buy', 10_000, 200_000, 'limit'))
    return b


class Observation(unittest.TestCase):
    def test_an_envelope_must_carry_its_own_fact_s_second(self):
        b = book()
        with self.assertRaisesRegex(InvalidCheckpoint, 'same second'):
            b.observe(R.Event(OPEN + 1, R.ClockPair(OPEN, 1_000, 1_000)))
        self.assertEqual(b.now_s, 0)

    def test_the_clock_may_stand_still_but_never_run_backwards(self):
        b = book()
        b.observe(R.ClockPair(OPEN, 1_000, 1_000))
        self.assertEqual(b.observe(R.Mode(OPEN, 'paper')), 'mode_paper_applied')
        with self.assertRaisesRegex(InvalidCheckpoint, 'never runs backwards'):
            b.observe(R.Mode(OPEN - 1, 'off'))
        self.assertEqual(b.now_s, OPEN)

    def test_a_fact_that_is_not_one_of_the_sixteen_records_nothing(self):
        class Impostor:
            at_s = OPEN + 5

        for fact in ('not a fact', 7, None, object(), Impostor(), R.Event(OPEN + 5, Impostor())):
            with self.subTest(fact=str(fact)):
                b = gated()
                with self.assertRaisesRegex(InvalidCheckpoint, 'Not a residual-scope'):
                    b.observe(fact)
                self.assertEqual(b.now_s, OPEN + 4)
                self.assertTrue(b.armed)

    def test_a_fractional_or_negative_second_is_refused_before_anything_else(self):
        for at in (0, -1, 1.5, True):
            with self.subTest(at=at):
                b = book()
                with self.assertRaisesRegex(InvalidCheckpoint, 'whole positive second'):
                    b.observe(R.Mode(at, 'paper'))


class ReviewAndFault(unittest.TestCase):
    def test_a_fault_injection_withholds_the_derived_answers_without_touching_the_book(self):
        b = protected()
        clean = b.review()
        faulty = b.review(fault=True)
        self.assertEqual(faulty['status'], R.STATUS_BLOCKED)
        for key in ('skew_s', 'clock_sound', 'reconciled', 'reachable'):
            self.assertIsNone(faulty[key])
        self.assertEqual(faulty['mode'], 'unproved')
        self.assertFalse(faulty['armed'])
        self.assertEqual(faulty['unprotected'], [])
        self.assertEqual(faulty['unresolved'], [])
        for position in faulty['positions']:
            self.assertIsNone(position['sl_minor'])
            self.assertIsNone(position['high_water_minor'])
            self.assertEqual(position['suggestions'], 0)
            self.assertFalse(position['frozen'])
        for key in ('arming_context', 'counts', 'authorized_scopes', 'outstanding',
                    'realized_minor', 'costs_paid'):
            self.assertEqual(faulty[key], clean[key])
        self.assertEqual(b.review(), clean, 'the same book re-reviewed returns the same answers')

    def test_the_review_hands_out_copies_of_its_own_ledgers(self):
        b = protected()
        view = b.review()
        view['evidence'].append('tampered')
        view['refusals'].append('tampered')
        view['counts']['entries'] = 999
        view['positions'][0]['volume_e6'] = 1
        again = b.review()
        self.assertNotIn('tampered', again['evidence'])
        self.assertNotIn('tampered', again['refusals'])
        self.assertNotEqual(again['counts']['entries'], 999)
        self.assertNotEqual(again['positions'][0]['volume_e6'], 1)

    def test_the_unprotected_and_frozen_helpers_are_sorted_and_derived(self):
        b = gridded()
        for ticket in (912, 910, 911):
            b.observe(R.Position(OPEN + 190, ticket, 'BTCUSD', 'sell', 2_000, 300_000, None))
        self.assertEqual(b.unprotected, [910, 911, 912])
        b.observe(R.Trail(OPEN + 191, 912, 301_000, 300_500))
        b.observe(R.Trail(OPEN + 192, 912, 302_000, 301_500))
        b.observe(R.Trail(OPEN + 193, 910, 301_000, 300_500))
        b.observe(R.Trail(OPEN + 194, 910, 302_000, 301_500))
        self.assertEqual(b.frozen_tickets(), [910, 912])


    def test_the_review_marks_a_trail_frozen_only_once_the_allowance_is_spent(self):
        b = protected()
        # The first reading raises a high-water that was never confirmed, the second repeats it,
        # and only then is the allowance of two spent.
        self.assertEqual(b.observe(R.Trail(OPEN + 210, 910, 301_000, 300_500)),
                         'trail_high_water_raised')
        row = b.review()['positions'][0]
        self.assertEqual(row['suggestions'], 1)
        self.assertFalse(row['frozen'])
        self.assertEqual(row['high_water_minor'], 301_000)
        self.assertEqual(b.observe(R.Trail(OPEN + 211, 910, 301_000, 300_500)), 'trail_suggested')
        row = b.review()['positions'][0]
        self.assertEqual(row['suggestions'], R.TRAIL_ALLOWANCE)
        self.assertTrue(row['frozen'])
        self.assertEqual(b.observe(R.Trail(OPEN + 212, 910, 303_000, 302_500)), 'trail_frozen')
        row = b.review()['positions'][0]
        self.assertEqual(row['suggestions'], R.TRAIL_ALLOWANCE)
        self.assertTrue(row['frozen'])
        self.assertEqual(row['high_water_minor'], 303_000)

    def test_a_fault_injection_reports_no_trail_as_frozen(self):
        b = protected()
        b.observe(R.Trail(OPEN + 210, 910, 301_000, 300_500))
        b.observe(R.Trail(OPEN + 211, 910, 302_000, 301_500))
        for row in b.review(fault=True)['positions']:
            self.assertFalse(row['frozen'])
            self.assertEqual(row['suggestions'], 0)
            self.assertIsNone(row['high_water_minor'])


class Rendering(unittest.TestCase):
    def test_money_renders_whole_cents_and_rejects_everything_else(self):
        self.assertEqual(C.money(0), '$0.00')
        self.assertEqual(C.money(5), '$0.05')
        self.assertEqual(C.money(1_000), '$10.00')
        self.assertEqual(C.money(-350), '\u2212$3.50')
        self.assertEqual(C.money(-1), '\u2212$0.01')
        for bad in (1.5, '1', None, True, [1]):
            with self.subTest(bad=bad):
                self.assertEqual(C.money(bad), repr(bad))

    def test_the_summary_names_the_ticket_and_the_symbol_when_a_fact_has_one(self):
        filled = [f for f in FRAMES if f['name'] == 'pending_outcome'
                  and f['outcome'] == 'pending_filled'][0]
        self.assertTrue(filled['summary'].startswith('pending outcome 901'))
        pending = [f for f in FRAMES if f['outcome'] == 'pending_registered'][0]
        self.assertIn('FXGOLD', pending['summary'])

    def test_no_frame_or_ledger_row_renders_a_python_artefact(self):
        blob = json.dumps(PAYLOAD, sort_keys=True)
        for artefact in ('NaN', 'Infinity', 'undefined', 'null', '[object', 'None', 'True',
                         'False'):
            with self.subTest(artefact=artefact):
                self.assertNotIn(artefact, blob.replace('"sl_minor": null', '')
                                 .replace(': null', '').replace('null,', '').replace('null]', ''))

    def test_every_frame_view_carries_the_columns_the_page_reads(self):
        keys = None
        for f in FRAMES:
            with self.subTest(index=f['index']):
                if keys is None:
                    keys = tuple(f['view'])
                self.assertEqual(tuple(f['view']), keys)
                for row in f['positions']:
                    self.assertEqual(len(row), len(C.POSITION_COLUMNS))
        self.assertEqual(len(C.POSITION_COLUMNS), 9)
        self.assertEqual(len(C.COUNTER_ORDER), 81)

    def test_the_payload_carries_its_contracts(self):
        for key in ('symbols', 'modes', 'pending_kinds', 'pending_outcomes', 'skew_max_s',
                    'trail_allowance', 'lot_e6', 'reason_order', 'opened_at_s', 'day_zero_s',
                    'outcomes', 'reasons', 'statuses', 'refusal_outcomes', 'evidence_outcomes',
                    'silent_outcomes', 'position_columns', 'counter_order', 'sections', 'frames',
                    'evidence', 'refusals', 'counts', 'sizes', 'status', 'status_ready'):
            with self.subTest(key=key):
                self.assertIn(key, PAYLOAD)
        self.assertEqual(PAYLOAD['symbols'], list(R.SYMBOLS))
        self.assertEqual(PAYLOAD['skew_max_s'], 2)
        self.assertEqual(PAYLOAD['trail_allowance'], 2)
        self.assertEqual(PAYLOAD['status'], R.STATUS_READY)
        self.assertEqual(len(PAYLOAD['frames']), 105)
        self.assertEqual(len(PAYLOAD['sections']), 6)
        self.assertEqual(PAYLOAD['counter_order'], list(C.COUNTER_ORDER))
        self.assertEqual(PAYLOAD['reason_order'], list(R.ENTRY_REASONS))


class TheJournal(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp, 'residual.json')
        self.rows = C.build()
        self.book, self.meta, self.proof = J.write(self.path, self.rows)

    def reseal(self, rows, review=None):
        events = [J._anchor_row()] + rows
        head = J._digest(J.canonical_json(events))
        review = J.proof_rows(J.anchor(events)) if review is None else review
        tail = J._digest(J.canonical_json(review))
        from datetime import datetime, timezone
        meta = dict(kind=J.KIND, version=1, events=len(events), rows=len(review), head=head,
                    tail=tail,
                    parent=J._digest(J.canonical_json(dict(head=head, tail=tail,
                                                           events=len(events),
                                                           rows=len(review)))),
                    written_s=datetime.now(timezone.utc).timestamp())
        with open(self.path, 'w', encoding='utf-8') as f:
            json.dump(dict(meta=meta, rows=events + review), f, ensure_ascii=True, sort_keys=True,
                      separators=(',', ':'))
        return meta

    def test_a_written_journal_reopens_identically(self):
        book, meta, proof = J.load(self.path)
        self.assertEqual(proof, self.proof)
        self.assertEqual(meta['head'], self.meta['head'])
        self.assertEqual(book.review(), self.book.review())
        self.assertEqual(len(self.rows), 105)
        self.assertEqual(meta['events'], 106)
        self.assertEqual(meta['rows'], len(self.proof))

    def test_the_reopened_review_is_what_a_separate_process_sees(self):
        reopened = J.reopen(self.path)
        self.assertTrue(reopened['fresh'])
        self.assertEqual(reopened['mode'], 'paper')
        self.assertTrue(reopened['armed'])
        self.assertEqual(reopened['positions'], [901, 910])
        self.assertEqual(reopened['status'], R.STATUS_READY)

    def test_the_digests_pin_the_exact_week(self):
        raw = json.load(open(self.path, encoding='utf-8'))
        events = raw['rows'][:raw['meta']['events']]
        review = raw['rows'][raw['meta']['events']:]
        self.assertEqual(J._digest(J.canonical_json(events)), raw['meta']['head'])
        self.assertEqual(J._digest(J.canonical_json(review)), raw['meta']['tail'])
        self.assertEqual(len(review), 94)

    def test_tampered_rows_are_refused_by_the_digests(self):
        raw = json.load(open(self.path, encoding='utf-8'))
        for index in (1, 20, 60):
            with self.subTest(index=index):
                tampered = json.loads(json.dumps(raw))
                tampered['rows'][index]['data'] = dict(tampered['rows'][index]['data'])
                key = next(iter(tampered['rows'][index]['data']))
                value = tampered['rows'][index]['data'][key]
                tampered['rows'][index]['data'][key] = value + 1 if type(value) is int else 'x'
                with open(self.path, 'w', encoding='utf-8') as f:
                    json.dump(tampered, f, sort_keys=True, separators=(',', ':'))
                with self.assertRaisesRegex(InvalidCheckpoint, 'digest does not match its events'):
                    J.load(self.path)
        self.reseal(self.rows)

    def test_a_dropped_or_reordered_row_is_refused(self):
        dropped = self.rows[:-1]
        with self.assertRaisesRegex(InvalidCheckpoint,
                                    'digest does not match|differs from the stored proof rows'):
            self.reseal(dropped, review=self.proof)
            J.load(self.path)
        self.reseal(self.rows)
        swapped = list(self.rows)
        swapped[10], swapped[11] = swapped[11], swapped[10]
        with self.assertRaisesRegex(InvalidCheckpoint, 'never runs backwards|digest'):
            self.reseal(swapped)
            J.load(self.path)
        self.reseal(self.rows)

    def test_a_review_row_that_disagrees_with_the_reducer_is_refused(self):
        review = [dict(r) for r in self.proof]
        review[0]['armed'] = not review[0]['armed']
        self.reseal(self.rows, review=review)
        with self.assertRaisesRegex(InvalidCheckpoint, 'differs from the stored proof rows'):
            J.load(self.path)
        self.reseal(self.rows)

    def test_the_reader_refuses_shapes_the_reducer_never_sees(self):
        for mutate in (
                lambda r: r.update(name='nope'),
                lambda r: r.update(data={**r['data'], 'extra': 1}),
                lambda r: r.pop('name'),
                lambda r: r['data'].update(at_s=True),
                lambda r: r['data'].update(at_s=C.OPENED_AT_S - 1),
        ):
            rows = [dict(row) for row in self.rows]
            target = next(r for r in rows if r['name'] == 'clock')
            target = dict(target)
            target['data'] = dict(target['data'])
            rows[rows.index(next(r for r in rows if r['name'] == 'clock'))] = target
            mutate(target)
            with self.subTest(mutate=str(mutate)):
                with self.assertRaises(InvalidCheckpoint):
                    self.reseal(rows)
        self.reseal(self.rows)

    def test_a_boolean_offered_as_a_whole_number_is_refused(self):
        rows = [dict(r, data=dict(r['data'])) for r in self.rows]
        target = next(r for r in rows if r['name'] == 'clock')
        target['data']['local_s'] = True
        with self.assertRaisesRegex(InvalidCheckpoint, 'whole number'):
            self.reseal(rows)
        self.reseal(self.rows)

    def test_a_non_boolean_authorisation_is_refused(self):
        rows = [dict(r, data=dict(r['data'])) for r in self.rows]
        target = next(r for r in rows if r['name'] == 'authorise')
        target['data']['authorised'] = 1
        with self.assertRaisesRegex(InvalidCheckpoint, 'boolean'):
            self.reseal(rows)
        self.reseal(self.rows)

    def test_an_absent_stop_is_the_one_nullable_integer_the_reader_accepts(self):
        rows = [dict(r, data=dict(r['data'])) for r in self.rows]
        target = next(r for r in rows if r['name'] == 'position')
        self.assertIsNone(target['data']['sl_minor'])
        book, _, proof = J.load(self.path)
        self.assertEqual(proof, self.proof)
        target['data']['sl_minor'] = 'none'
        with self.assertRaisesRegex(InvalidCheckpoint, 'whole number'):
            self.reseal(rows)
        self.reseal(self.rows)

    def test_the_anchor_must_restate_the_control_facts(self):
        for mutate in (
                lambda h: h.update(symbols=['BTCUSD', 'FXGOLD', 'ETHUSD']),
                lambda h: h.update(skew_max_s=3),
                lambda h: h.update(trail_allowance=3),
                lambda h: h.update(lot_e6=100_000),
                lambda h: h.update(kind='something-else'),
                lambda h: h.update(opened_at_s=0),
                lambda h: h.pop('version'),
        ):
            head = dict(J._anchor_row()['data'])
            mutate(head)
            rows = [dict(name='anchor', data=head)] + self.rows
            with self.subTest(mutate=str(mutate)):
                with self.assertRaises(InvalidCheckpoint):
                    J.anchor(rows)

    def test_the_anchor_refuses_a_week_that_is_only_an_anchor(self):
        with self.assertRaisesRegex(InvalidCheckpoint, 'more than its anchor'):
            J.anchor([J._anchor_row()])
        with self.assertRaisesRegex(InvalidCheckpoint, 'opens with its supplied anchor'):
            J.anchor([])

    def test_a_journal_with_the_wrong_kind_or_row_count_is_refused(self):
        raw = json.load(open(self.path, encoding='utf-8'))
        for mutate, message in (
                (lambda m: m.update(kind='nope'), 'Not a residual-scope'),
                (lambda m: m.update(rows=m['rows'] + 1), 'row count'),
                (lambda m: m.update(events=1), 'anchor facts and an observation'),
                (lambda m: m.update(version=0), 'positive integer'),
                (lambda m: m.update(head='x' * 64), 'digest does not match its events'),
                (lambda m: m.pop('parent'), 'names every control field'),
        ):
            tampered = json.loads(json.dumps(raw))
            mutate(tampered['meta'])
            with open(self.path, 'w', encoding='utf-8') as f:
                json.dump(tampered, f, sort_keys=True, separators=(',', ':'))
            with self.subTest(message=message):
                with self.assertRaisesRegex(InvalidCheckpoint, message):
                    J.load(self.path)
        self.reseal(self.rows)

    def test_the_journal_age_tolerance_is_three_seconds(self):
        self.assertEqual(J.MAX_AGE_S, 3)
        self.assertEqual(J.KIND, 'tickframe-residual-scope-week-v1')

    def test_a_journal_that_lies_about_its_write_time_is_refused(self):
        from datetime import datetime, timezone
        raw = json.load(open(self.path, encoding='utf-8'))
        raw['meta']['written_s'] = datetime.now(timezone.utc).timestamp() + 60
        with open(self.path, 'w', encoding='utf-8') as f:
            json.dump(raw, f, sort_keys=True, separators=(',', ':'))
        with self.assertRaisesRegex(InvalidCheckpoint, 'future write time'):
            J.load(self.path)
        raw['meta']['written_s'] = datetime.now(timezone.utc).timestamp() - 60
        with open(self.path, 'w', encoding='utf-8') as f:
            json.dump(raw, f, sort_keys=True, separators=(',', ':'))
        with self.assertRaisesRegex(InvalidCheckpoint, 'stale'):
            J.load(self.path)
        self.reseal(self.rows)

    def test_the_proof_rows_cover_every_part_of_the_review(self):
        tags = [r['row'] for r in self.proof]
        self.assertEqual(tags[0], 'account')
        self.assertEqual(tags[1], 'counts')
        self.assertEqual(tags.count('size'), 3)
        self.assertEqual(tags.count('position'), 2)
        self.assertEqual(tags.count('evidence'), len(FINAL['evidence']))
        self.assertEqual(tags.count('refusal'), len(FINAL['refusals']))
        self.assertEqual(self.proof[1]['counts'], COUNTS)
        self.assertEqual([r['seq'] for r in self.proof if r['row'] == 'evidence'],
                         list(range(len(FINAL['evidence']))))
        self.assertEqual([r['seq'] for r in self.proof if r['row'] == 'refusal'],
                         list(range(len(FINAL['refusals']))))

    def test_the_consolidated_facts_restate_the_control_figures(self):
        facts, rows = J.consolidated(self.book, self.rows)
        self.assertEqual(facts['kind'], J.KIND)
        self.assertEqual(facts['skew_max_s'], 2)
        self.assertEqual(facts['trail_allowance'], 2)
        self.assertEqual(facts['symbols'], list(R.SYMBOLS))
        self.assertEqual(rows, self.proof)


class RefusalSubjects(unittest.TestCase):
    def test_every_refusal_subject_names_its_own_figures_in_plain_words(self):
        seen = {}
        for refusal in FINAL['refusals']:
            seen.setdefault(refusal['reason'], refusal['subject'])
        self.assertEqual(len(seen), 26)
        for reason, subject in seen.items():
            with self.subTest(reason=reason):
                self.assertGreater(len(subject), 12)
                self.assertNotIn('_', subject)
                self.assertRegex(subject, r'[a-z]')
                self.assertRegex(subject, r'[0-9]|\b(a|an|the|is|of|to|no|has)\b')

    def test_no_refusal_subject_repeats_its_own_reason_word_for_word(self):
        for refusal in FINAL['refusals']:
            with self.subTest(reason=refusal['reason']):
                self.assertNotEqual(refusal['subject'], refusal['reason'].replace('_', ' '))


if __name__ == '__main__':
    unittest.main()
