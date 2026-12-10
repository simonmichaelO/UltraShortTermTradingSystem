"""No-send tests for the signed command channel: scope, authentication, expiry, sequence, limits.

Every assertion is about refusals over fictional facts signed with a fixture key. Nothing connects
to a terminal, reads a broker, opens a mailbox or produces an order, and no result here is evidence
about a real control path, a real account or a real authentication key.
"""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from EA.Tests.OfflineCommandChannel import cases
from EA.Tests.OfflineCommandChannel import channel as C
from EA.Tests.OfflineCommandChannel.channel import (
    ACCOUNT, Channel, Command, Event, Heartbeat, KEY_ID, MAX_COMMAND_AGE_S, MAX_HEARTBEAT_AGE_S,
    Reconcile, Request, Restart, SCHEMA, STATES, Sink, command_bytes, command_fields, sign,
)
from EA.Tests.OfflineCommandChannel.journal import (
    _digest, anchor, consolidated, event as journal_event, load, proof_rows, reopen, write,
)
from EA.Tests.OfflineRecoveryLab.recovery_ledger import InvalidCheckpoint, canonical_json

ROWS = cases.rows()
OPENED_S = ROWS[0]['data']['opened_at_s']


def ev(at_s: int, data) -> Event:
    return Event(at_s, data)


def send(b: C.ChannelBook, at_s: int, data) -> str:
    return b.observe(ev(at_s, data))


def signed(b: C.ChannelBook, at_s: int, kind: str, *, seq: int | None = None, symbol: str = '',
           level: int = 0, reauth: bool = False, nonce: str | None = None, mac: str | None = None,
           issued_s: int | None = None, **override) -> Command:
    """A correctly signed command for this book, unless a field is deliberately overridden."""
    fields = command_fields(b.last_seq + 1 if seq is None else seq, kind,
                            at_s if issued_s is None else issued_s, nonce=nonce, symbol=symbol,
                            level=level, reauth=reauth, context=b.context)
    good = sign(**fields)
    fields.update(override)
    return Command(at_s=at_s, mac=good if mac is None else mac, **fields)


def ready(b: C.ChannelBook | None = None, at_s: int = 100) -> C.ChannelBook:
    """Open the mailbox, prove a heartbeat and leave recovery, so one rule can be isolated."""
    b = b if b is not None else C.ChannelBook()
    send(b, at_s, Channel(at_s, 'open'))
    send(b, at_s + 1, Heartbeat(at_s + 1, 0))
    assert send(b, at_s + 2, signed(b, at_s + 2, 'disarm')) == 'command_applied'
    assert b.state == 'disarmed' and b.channel == 'open'
    return b


def replay(rows: list[dict] = ROWS) -> C.ChannelBook:
    return anchor(rows)


class TestAnchorFacts(unittest.TestCase):
    def test_the_anchor_names_every_control_fact_exactly_once(self):
        head = ROWS[0]
        self.assertEqual(head['name'], 'anchor')
        self.assertEqual(set(head['data']),
                         {'schema', 'key_id', 'account', 'environment', 'states',
                          'max_command_age_s', 'max_heartbeat_age_s', 'opened_at_s'})
        self.assertEqual(head['data']['schema'], SCHEMA)
        self.assertEqual(head['data']['key_id'], KEY_ID)
        self.assertEqual(head['data']['account'], ACCOUNT)
        self.assertEqual(tuple(head['data']['states']), STATES)
        self.assertEqual(len(ROWS) - 1, len({r['data']['at_s'] for r in ROWS[1:]}))

    def test_a_missing_or_wrong_anchor_fact_is_refused(self):
        for mutate, message in (
                (lambda d: d.pop('key_id'), 'The anchor names every control fact exactly once.'),
                (lambda d: d.update(extra=1), 'The anchor names every control fact exactly once.'),
                (lambda d: d.update(schema='other'), 'Not a tickframe mailbox anchor.'),
                (lambda d: d.update(key_id='k2'), 'Not a tickframe mailbox anchor.'),
                (lambda d: d.update(account='other'),
                 'The anchor names the fixture account and environment.'),
                (lambda d: d.update(environment='live'),
                 'The anchor names the fixture account and environment.'),
                (lambda d: d.update(states=list(reversed(STATES))),
                 'The anchor restates the state ladder in order.'),
                (lambda d: d.update(max_command_age_s=1),
                 'The anchor restates the expiry windows it is replayed under.'),
                (lambda d: d.update(max_heartbeat_age_s=1),
                 'The anchor restates the expiry windows it is replayed under.'),
                (lambda d: d.update(opened_at_s=0),
                 'The week opens at a whole positive second.')):
            with self.subTest(message=message):
                rows = [dict(name='anchor', data=dict(ROWS[0]['data']))] + ROWS[1:]
                mutate(rows[0]['data'])
                with self.assertRaises(InvalidCheckpoint) as ctx:
                    anchor(rows)
                self.assertIn(message, str(ctx.exception))

    def test_a_week_without_an_anchor_or_without_an_observation_is_refused(self):
        with self.assertRaises(InvalidCheckpoint) as ctx:
            anchor(ROWS[1:])
        self.assertIn('opens with its supplied anchor facts', str(ctx.exception))
        with self.assertRaises(InvalidCheckpoint) as ctx:
            anchor([ROWS[0]])
        self.assertIn('at least one observation', str(ctx.exception))


class TestRowShapes(unittest.TestCase):
    def test_every_event_kind_names_its_exact_fields(self):
        seen = {r['name'] for r in ROWS[1:]}
        self.assertEqual(seen, {'channel', 'sink', 'restart', 'heartbeat', 'request', 'command',
                                'reconcile'})
        for name in sorted(seen):
            row = next(r for r in ROWS[1:] if r['name'] == name)
            with self.subTest(name=name):
                journal_event(row, OPENED_S)
                variants = ({'at_s': OPENED_S}, dict(row['data'], extra=1),
                            {k: v for k, v in row['data'].items() if k != 'at_s'})
                for data in variants:
                    if set(data) == set(row['data']):
                        continue                      # That variant is the row itself.
                    with self.assertRaises(InvalidCheckpoint):
                        journal_event({'name': name, 'data': data}, OPENED_S)

    def test_an_unrecorded_event_name_is_refused_by_the_reader_itself(self):
        for name in ('command ', 'Command', 'mailbox', '', 'anchor'):
            with self.subTest(name=name):
                with self.assertRaises(InvalidCheckpoint):
                    journal_event({'name': name, 'data': dict(at_s=OPENED_S)}, OPENED_S)

    def test_supplied_strings_and_flags_must_come_from_the_known_vocabularies(self):
        good = {}
        for row in ROWS[1:]:
            good.setdefault(row['name'], row)
        for name, field, bad in (('channel', 'state', 'half-open'), ('sink', 'name', 'pager'),
                                 ('sink', 'state', 'degraded'), ('request', 'kind', 'launch'),
                                 ('command', 'kind', 'launch')):
            with self.subTest(name=name, field=field):
                row = dict(name=name, data=dict(good[name]['data']))
                row['data'][field] = bad
                with self.assertRaises(InvalidCheckpoint):
                    journal_event(row, OPENED_S)
        for name, field in (('request', 'reauth'), ('reconcile', 'confirmed'),
                            ('command', 'reauth')):
            with self.subTest(name=name, field=field):
                row = dict(name=name, data=dict(good[name]['data']))
                row['data'][field] = 'yes'
                with self.assertRaises(InvalidCheckpoint):
                    journal_event(row, OPENED_S)

    def test_non_whole_numbers_early_events_and_bad_signatures_are_refused(self):
        cmd = next(r for r in ROWS[1:] if r['name'] == 'command')
        for field, value in (('seq', 0), ('seq', 1.5), ('issued_s', -1), ('level', 0.5),
                             ('version', '1'), ('context', None), ('at_s', OPENED_S - 1),
                             ('at_s', OPENED_S + 0.5), ('nonce', ''), ('mac', 'abc'),
                             ('mac', 1), ('account', 2), ('symbol', None)):
            with self.subTest(field=field, value=value):
                row = dict(name='command', data=dict(cmd['data']))
                row['data'][field] = value
                with self.assertRaises(InvalidCheckpoint):
                    journal_event(row, OPENED_S)
        with self.assertRaises(InvalidCheckpoint):
            journal_event(dict(name='heartbeat', data=dict(at_s=OPENED_S, age_s=1.5)), OPENED_S)

    def test_the_reducer_refuses_a_clock_that_runs_backwards(self):
        b = ready()
        with self.assertRaises(InvalidCheckpoint) as ctx:
            send(b, 50, Heartbeat(50, 0))
        self.assertIn('never runs backwards', str(ctx.exception))
        with self.assertRaises(InvalidCheckpoint) as ctx:      # Ahead of the clock, still refused.
            send(b, b.now_s + 1.5, Heartbeat(b.now_s + 1.5, 0))
        self.assertIn('whole non-negative second', str(ctx.exception))
        with self.assertRaises(InvalidCheckpoint):
            send(b, b.now_s + 1, 'not-an-event')


class TestAuthentication(unittest.TestCase):
    def test_a_correctly_signed_command_is_applied_and_receipted(self):
        b = ready()
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'manage_only')), 'command_applied')
        receipt = b.receipts[-1]
        self.assertEqual((receipt['state'], receipt['reason'], receipt['acknowledged']),
                         ('applied', 'state_relaxed_to_managing_only', 'managing_only'))
        self.assertEqual(b.counts['applied'], 2)            # ready()'s disarm plus this one
        self.assertEqual(b.counts['rejected'], 0)

    def test_a_wrong_signature_is_refused_and_never_touches_the_sequence(self):
        b = ready()
        before = (b.last_seq, len(b.seen), len(b.nonces), b.state)
        for mac in ('0' * 64, 'f' * 64, '', 'x' * 63):
            with self.subTest(mac=str(mac)[:8]):
                at = b.now_s + 1
                self.assertEqual(send(b, at, signed(b, at, 'arm', reauth=True, mac=mac)),
                                 'command_rejected')
                self.assertEqual(b.receipts[-1]['reason'], 'command_unauthenticated')
                self.assertEqual((b.last_seq, len(b.seen), len(b.nonces), b.state), before)
        self.assertEqual(b.counts['unauthenticated'], 4)

    def test_any_change_to_a_signed_field_after_signing_is_refused(self):
        """Sign a well-formed disarm, then rewrite one field: only the signature stays behind.

        The table also pins the *order* of the checks. A rewritten scope field is named as a scope
        refusal rather than an authentication failure, because scope is checked first; a
        rewritten kind that is still a known kind is named as an authentication failure.
        Either way it is a refusal that advances nothing, and the name says which check
        stopped it first.
        """
        expected = {
            'kind': 'command_kind_unknown', 'schema': 'schema_unsupported',
            'version': 'schema_unsupported', 'account': 'account_scope_mismatch',
            'environment': 'environment_scope_mismatch', 'context': 'arming_context_superseded',
            'seq': 'command_unauthenticated', 'issued_s': 'command_unauthenticated',
            'nonce': 'command_unauthenticated', 'symbol': 'command_unauthenticated',
            'level': 'command_unauthenticated', 'reauth': 'command_unauthenticated',
        }
        self.assertEqual(set(expected), set(command_fields(1, 'disarm', 1)))
        values = dict(kind='launch', schema='other', version=2, account='other', environment='real',
                      context=9, seq=99, issued_s=1, nonce='stolen', symbol='BTCUSD', level=1,
                      reauth=True)
        for field, reason in expected.items():
            with self.subTest(field=field):
                b = ready()
                applied_before = b.counts['applied']
                at = b.now_s + 1
                fields = command_fields(b.last_seq + 1, 'disarm', at, context=b.context)
                good = sign(**fields)
                fields[field] = values[field]
                self.assertEqual(send(b, at, Command(at_s=at, mac=good, **fields)),
                                 'command_rejected')
                self.assertEqual(b.receipts[-1]['reason'], reason)
                self.assertEqual(b.state, 'disarmed')
                self.assertEqual(b.counts['applied'], applied_before)
                self.assertEqual(b.last_seq, 1)

    def test_the_signature_covers_the_field_set_not_its_order(self):
        fields = command_fields(1, 'arm', 10, reauth=True)
        first = command_bytes(**fields)
        shuffled = dict(reversed(list(fields.items())))
        self.assertEqual(command_bytes(**shuffled), first)   # canonical_json sorts keys
        self.assertNotEqual(first, canonical_json(fields))   # the envelope is not the bare dict
        self.assertEqual(len(sign(**fields)), 64)
        self.assertNotEqual(sign(**fields), sign(**{**fields, 'seq': 2}))

    def test_the_schema_and_key_id_are_part_of_the_signed_envelope(self):
        body = command_bytes(**command_fields(1, 'arm', 10)).decode()
        self.assertIn(KEY_ID, body)
        self.assertIn(SCHEMA, body)


class TestScopeAndSchema(unittest.TestCase):
    def test_another_account_or_environment_is_refused_by_name(self):
        b = ready()
        for reason, override in (('account_scope_mismatch', dict(account='fixture-real-0002')),
                                 ('environment_scope_mismatch', dict(environment='real')),
                                 ('environment_scope_mismatch', dict(environment='shadow'))):
            with self.subTest(reason=reason):
                at = b.now_s + 1
                self.assertEqual(send(b, at, signed(b, at, 'arm', reauth=True, **override)),
                                 'command_rejected')
                self.assertEqual(b.receipts[-1]['reason'], reason)
        self.assertEqual(b.counts['scope_refused'], 3)
        self.assertEqual(b.state, 'disarmed')

    def test_an_unknown_schema_or_version_is_refused(self):
        b = ready()
        for override in (dict(schema='tickframe-mailbox-v0'), dict(schema=''), dict(version=2),
                         dict(version=0)):
            with self.subTest(override=override):
                at = b.now_s + 1
                self.assertEqual(send(b, at, signed(b, at, 'arm', reauth=True, **override)),
                                 'command_rejected')
                self.assertEqual(b.receipts[-1]['reason'], 'schema_unsupported')
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'arm', reauth=True, version='1')),
                         'command_rejected')
        self.assertEqual(b.receipts[-1]['reason'], 'schema_unsupported')

    def test_a_command_whose_numbers_are_not_whole_is_refused_as_malformed(self):
        b = ready()
        for field, value in (('seq', 1.5), ('issued_s', 0.5), ('level', 0.5)):
            with self.subTest(field=field):
                at = b.now_s + 1
                fields = command_fields(b.last_seq + 1, 'disarm', at, context=b.context)
                fields[field] = value
                self.assertEqual(send(b, at, Command(at_s=at, mac=sign(**fields), **fields)),
                                 'command_rejected')
                self.assertEqual(b.receipts[-1]['reason'], 'command_malformed')

    def test_an_unknown_command_kind_is_refused(self):
        b = ready()
        at = b.now_s + 1
        fields = command_fields(b.last_seq + 1, 'launch_missiles', at, context=b.context)
        self.assertEqual(send(b, at, Command(at_s=at, mac=sign(**fields), **fields)),
                         'command_rejected')
        self.assertEqual(b.receipts[-1]['reason'], 'command_kind_unknown')

    def test_a_command_from_a_superseded_arming_context_is_refused(self):
        b = ready()
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'arm', reauth=True, context=b.context + 1)),
                         'command_rejected')
        self.assertEqual(b.receipts[-1]['reason'], 'arming_context_superseded')
        at = b.now_s + 1
        send(b, at, Restart(at))
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'disarm', context=1)), 'command_rejected')
        self.assertEqual(b.receipts[-1]['reason'], 'arming_context_superseded')
        self.assertEqual(b.context, 2)


class TestExpiry(unittest.TestCase):
    def test_the_expiry_window_is_inclusive_at_its_own_edge(self):
        b = ready()
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'manage_only',
                                            issued_s=at - MAX_COMMAND_AGE_S)), 'command_applied')
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'manage_only',
                                            issued_s=at - MAX_COMMAND_AGE_S - 1)),
                         'command_rejected')
        self.assertEqual(b.receipts[-1]['reason'], 'command_expired')
        self.assertEqual(b.counts['expired'], 1)

    def test_a_command_from_the_future_is_refused_separately(self):
        b = ready()
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'manage_only', issued_s=at + 1)),
                         'command_rejected')
        self.assertEqual(b.receipts[-1]['reason'], 'command_not_yet_valid')
        self.assertEqual(b.counts['expired'], 1)

    def test_an_expired_arm_cannot_re_enable_trading_even_with_every_other_proof(self):
        b = ready()
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'arm', reauth=True,
                                            issued_s=at - MAX_COMMAND_AGE_S - 1)),
                         'command_rejected')
        self.assertEqual((b.state, b.acknowledged), ('disarmed', 'disarmed'))


class TestSequenceAndIdempotency(unittest.TestCase):
    def test_a_replayed_sequence_number_is_refused_and_counted(self):
        b = ready()
        at = b.now_s + 1
        cmd = signed(b, at, 'manage_only')
        self.assertEqual(send(b, at, cmd), 'command_applied')
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'arm', reauth=True, seq=cmd.seq)),
                         'command_rejected')
        self.assertEqual(b.receipts[-1]['reason'], 'sequence_replayed')
        self.assertEqual(b.counts['replays'], 1)
        self.assertEqual(b.state, 'managing_only')

    def test_a_replayed_command_resent_byte_for_byte_changes_nothing(self):
        b = ready()
        at = b.now_s + 1
        cmd = signed(b, at, 'disarm')
        self.assertEqual(send(b, at, cmd), 'command_applied')
        view = b.review()
        fields = {k: getattr(cmd, k) for k in cmd.__slots__}
        at = b.now_s + 1
        self.assertEqual(send(b, at, Command(**fields)), 'command_rejected')
        self.assertEqual(b.receipts[-1]['reason'], 'sequence_replayed')
        self.assertEqual((b.last_seq, b.state, b.acknowledged),
                         (view['last_seq'], view['state'], view['acknowledged']))

    def test_a_late_out_of_order_number_is_refused_separately_from_a_replay(self):
        b = ready()
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'manage_only', seq=b.last_seq + 2)),
                         'command_applied')                       # A gap is counted, not refused.
        self.assertEqual(b.counts['gaps'], 1)
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'arm', reauth=True, seq=b.last_seq - 1)),
                         'command_rejected')
        self.assertEqual(b.receipts[-1]['reason'], 'sequence_out_of_order')
        self.assertEqual(b.counts['out_of_order'], 1)
        self.assertEqual(b.state, 'managing_only')

    def test_a_reused_nonce_under_a_fresh_number_is_refused(self):
        b = ready()
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'manage_only', nonce='fixed-nonce')),
                         'command_applied')
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'arm', reauth=True, nonce='fixed-nonce')),
                         'command_rejected')
        self.assertEqual(b.receipts[-1]['reason'], 'nonce_reused')
        self.assertEqual(b.counts['replays'], 1)

    def test_a_refused_command_never_advances_the_channel(self):
        b = ready()
        before = (b.last_seq, sorted(b.seen), sorted(b.nonces))
        at = b.now_s + 1
        send(b, at, signed(b, at, 'arm', reauth=True, mac='0' * 64))
        at = b.now_s + 1
        send(b, at, signed(b, at, 'arm', reauth=True, seq=b.last_seq))
        at = b.now_s + 1
        send(b, at, signed(b, at, 'config_update', level=9))
        at = b.now_s + 1
        send(b, at, signed(b, at, 'arm', reauth=True, issued_s=at - 999))
        self.assertEqual((b.last_seq, sorted(b.seen), sorted(b.nonces)), before)
        at = b.now_s + 1                                    # The next honest command still fits.
        self.assertEqual(send(b, at, signed(b, at, 'arm', reauth=True)), 'command_applied')
        self.assertEqual(b.last_seq, before[0] + 1)


class TestHardLimits(unittest.TestCase):
    def test_a_symbol_outside_the_scope_is_refused(self):
        b = ready()
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'close_position', symbol='XAUUSD')),
                         'command_rejected')
        self.assertEqual(b.receipts[-1]['reason'], 'symbol_not_in_scope')
        self.assertEqual(b.counts['limits_refused'], 1)

    def test_a_switch_without_a_symbol_is_refused(self):
        b = ready()
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'switch_symbol', reauth=True)),
                         'command_rejected')
        self.assertEqual(b.receipts[-1]['reason'], 'switch_needs_a_symbol')

    def test_no_command_can_move_the_caps(self):
        b = ready()
        for kind in ('config_update', 'arm'):
            with self.subTest(kind=kind):
                at = b.now_s + 1
                self.assertEqual(send(b, at, signed(b, at, kind, level=2, reauth=True)),
                                 'command_rejected')
                self.assertEqual(b.receipts[-1]['reason'], 'caps_cannot_move')
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'config_update', level=1)), 'command_applied')
        self.assertEqual(b.receipts[-1]['reason'], 'no_state_change')
        self.assertEqual(b.state, 'disarmed')


class TestStateLadder(unittest.TestCase):
    def test_a_fresh_context_starts_in_recovery_and_refuses_to_arm(self):
        b = C.ChannelBook()
        self.assertEqual((b.state, b.acknowledged, b.channel), ('recovery', 'recovery', 'closed'))
        at = 10
        send(b, at, Channel(at, 'open'))
        send(b, at + 1, Heartbeat(at + 1, 0))
        for kind, reauth in (('arm', True), ('shadow', False), ('switch_symbol', True)):
            with self.subTest(kind=kind):
                at = b.now_s + 1
                self.assertEqual(send(b, at, signed(b, at, kind, reauth=reauth,
                                                    symbol='BTCUSD' if kind == 'switch_symbol'
                                                    else '')), 'command_rejected')
                self.assertEqual(b.receipts[-1]['reason'], 'recovery_needs_reconciliation')
        self.assertEqual(b.review()['status'], 'blocked')       # Recovery alone blocks the week.

    def test_leaving_recovery_needs_no_reauth_but_arming_does(self):
        b = C.ChannelBook()
        at = 10
        send(b, at, Channel(at, 'open'))
        send(b, at + 1, Heartbeat(at + 1, 0))
        self.assertEqual(send(b, at + 2, signed(b, at + 2, 'disarm')), 'command_applied')
        self.assertEqual(b.state, 'disarmed')
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'arm')), 'command_rejected')
        self.assertEqual(b.receipts[-1]['reason'], 'fresh_authorisation_required')
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'arm', reauth=True)), 'command_applied')
        self.assertEqual(b.state, 'armed')

    def test_stopping_needs_no_reauth_and_is_accepted_on_the_loosest_terms(self):
        for kind in ('shadow', 'manage_only', 'disarm', 'emergency_stop'):
            with self.subTest(kind=kind):
                b = ready()
                at = b.now_s + 1
                send(b, at, signed(b, at, 'arm', reauth=True))
                at = b.now_s + 1
                self.assertEqual(send(b, at, signed(b, at, kind)), 'command_applied')

    def test_an_emergency_stop_latches_until_it_is_explicitly_cleared(self):
        b = ready()
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'emergency_stop')), 'command_applied')
        self.assertEqual(b.state, 'emergency')
        self.assertEqual(b.counts['emergency_stops'], 1)
        for kind, reauth in (('arm', True), ('shadow', False), ('manage_only', False),
                             ('switch_symbol', True)):
            with self.subTest(kind=kind):
                at = b.now_s + 1
                self.assertEqual(send(b, at, signed(b, at, kind, reauth=reauth,
                                                    symbol='BTCUSD' if kind == 'switch_symbol'
                                                    else '')), 'command_rejected')
                self.assertEqual(b.receipts[-1]['reason'], 'emergency_latched')
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'clear_emergency')), 'command_rejected')
        self.assertEqual(b.receipts[-1]['reason'], 'fresh_authorisation_required')
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'clear_emergency', reauth=True)),
                         'command_applied')
        self.assertEqual(b.state, 'disarmed')

    def test_a_command_that_repeats_the_current_state_is_named_as_a_tightening(self):
        """Walking up the ladder is a relaxation; staying put or walking down is a tightening."""
        b = ready()
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'manage_only')), 'command_applied')
        self.assertEqual(b.receipts[-1]['reason'], 'state_relaxed_to_managing_only')
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'manage_only')), 'command_applied')
        self.assertEqual(b.receipts[-1]['reason'], 'state_tightened_to_managing_only')
        self.assertEqual(b.state, 'managing_only')

    def test_a_stale_heartbeat_blocks_only_the_commands_that_re_enable_trading(self):
        b = ready()
        at = b.now_s + 1
        send(b, at, Heartbeat(at, MAX_HEARTBEAT_AGE_S + 1))
        self.assertFalse(b.heartbeat_fresh())
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'arm', reauth=True)), 'command_rejected')
        self.assertEqual(b.receipts[-1]['reason'], 'heartbeat_stale')
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'emergency_stop')), 'command_applied')
        self.assertEqual(b.state, 'emergency')

    def test_the_heartbeat_window_is_inclusive_at_its_own_edge(self):
        b = ready()
        at = b.now_s + 1
        send(b, at, Heartbeat(at, MAX_HEARTBEAT_AGE_S))
        self.assertTrue(b.heartbeat_fresh())
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'arm', reauth=True)), 'command_applied')

    def test_a_never_proved_heartbeat_is_stale(self):
        b = C.ChannelBook()
        self.assertFalse(b.heartbeat_fresh())
        at = 10
        send(b, at, Channel(at, 'open'))
        send(b, at + 1, Heartbeat(at + 1, 0))
        send(b, at + 2, signed(b, at + 2, 'disarm'))
        send(b, at + 3, Heartbeat(at + 3, MAX_HEARTBEAT_AGE_S + 1))
        self.assertEqual(send(b, at + 4, signed(b, at + 4, 'arm', reauth=True)),
                         'command_rejected')
        self.assertEqual(b.receipts[-1]['reason'], 'heartbeat_stale')


class TestTransportAndSinks(unittest.TestCase):
    def test_a_closed_mailbox_refuses_commands_and_keeps_the_last_acknowledged_state(self):
        b = ready()
        at = b.now_s + 1
        send(b, at, signed(b, at, 'arm', reauth=True))
        self.assertEqual(b.acknowledged, 'armed')
        at = b.now_s + 1
        self.assertEqual(send(b, at, Channel(at, 'closed')), 'channel_unavailable')
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'disarm')), 'command_rejected')
        self.assertEqual(b.receipts[-1]['reason'], 'channel_closed')
        self.assertEqual((b.acknowledged, b.state), ('armed', 'armed'))   # Kept, not reported flat.

    def test_a_degraded_channel_is_named_separately_and_still_refuses_arming(self):
        b = ready()
        at = b.now_s + 1
        self.assertEqual(send(b, at, Channel(at, 'degraded')), 'channel_degraded')
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'arm', reauth=True)), 'command_rejected')
        self.assertEqual(b.receipts[-1]['reason'], 'channel_degraded')
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'disarm')), 'command_applied')

    def test_an_unknown_channel_state_changes_nothing(self):
        b = ready()
        at = b.now_s + 1
        self.assertEqual(send(b, at, Channel(at, 'half-open')), 'channel_state_unknown')
        self.assertEqual(b.channel, 'open')

    def test_every_sink_can_go_down_at_once_and_a_command_still_applies(self):
        b = ready()
        for name in C.SINKS:
            at = b.now_s + 1
            self.assertEqual(send(b, at, Sink(at, name, 'down')), 'sink_unavailable')
        self.assertEqual(set(b.sinks.values()), {'down'})
        self.assertEqual(b.counts['sink_faults'], 3)
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'manage_only')), 'command_applied')
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'arm', reauth=True)), 'command_applied')
        self.assertEqual(b.state, 'armed')
        for name in C.SINKS:
            at = b.now_s + 1
            self.assertEqual(send(b, at, Sink(at, name, 'up')), 'sink_restored')
        self.assertEqual(set(b.sinks.values()), {'up'})

    def test_an_unknown_sink_name_or_state_is_refused(self):
        b = ready()
        for name, state in (('pager', 'up'), ('dashboard', 'degraded'), ('', 'up')):
            with self.subTest(name=name, state=state):
                at = b.now_s + 1
                self.assertEqual(send(b, at, Sink(at, name, state)), 'sink_unknown')
                self.assertEqual(set(b.sinks.values()), {'down'})

    def test_a_heartbeat_age_must_be_a_whole_non_negative_number(self):
        b = ready()
        for age in (-1, 1.5, '0'):
            with self.subTest(age=age):
                at = b.now_s + 1
                try:
                    out = send(b, at, Heartbeat(at, age))
                except InvalidCheckpoint:
                    out = 'raised'
                self.assertIn(out, ('heartbeat_invalid', 'raised'))


class TestRequestedVersusAcknowledged(unittest.TestCase):
    def test_an_operator_click_changes_what_is_requested_never_what_is_acknowledged(self):
        b = ready()
        at = b.now_s + 1
        self.assertEqual(send(b, at, Request(at, 'arm', reauth=True)), 'request_queued_for_signing')
        self.assertEqual(b.requested, 'armed')
        self.assertEqual(b.acknowledged, 'disarmed')
        self.assertFalse(b.review()['requested_matches_acknowledged'])
        self.assertEqual(b.state, 'disarmed')

    def test_a_request_on_a_closed_channel_is_recorded_but_not_delivered(self):
        b = ready()
        at = b.now_s + 1
        send(b, at, Channel(at, 'closed'))
        at = b.now_s + 1
        self.assertEqual(send(b, at, Request(at, 'arm', reauth=True)),
                         'request_not_delivered_channel_closed')
        self.assertEqual(b.requested, 'armed')
        self.assertEqual(b.acknowledged, 'disarmed')
        self.assertEqual(b.counts['requests'], 1)

    def test_an_unknown_request_kind_is_refused_and_changes_nothing(self):
        b = ready()
        before = (b.requested, b.requested_state)
        at = b.now_s + 1
        self.assertEqual(send(b, at, Request(at, 'launch')), 'request_kind_unknown')
        self.assertEqual((b.requested, b.requested_state), before)
        self.assertEqual(b.counts['requests'], 0)

    def test_a_state_changing_command_is_its_own_acknowledgement(self):
        b = ready()
        at = b.now_s + 1
        send(b, at, Request(at, 'arm', reauth=True))
        self.assertFalse(b.review()['requested_matches_acknowledged'])
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'arm', reauth=True)), 'command_applied')
        self.assertEqual(b.acknowledged, 'armed')
        self.assertTrue(b.review()['requested_matches_acknowledged'])

    def test_a_pending_switch_leaves_the_request_and_the_acknowledgement_diverged(self):
        """A switch never agrees with itself: the ask stays visible next to what is attested."""
        b = ready()
        at = b.now_s + 1
        send(b, at, signed(b, at, 'arm', reauth=True))
        self.assertTrue(b.review()['requested_matches_acknowledged'])
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'switch_symbol', symbol='BTCUSD', reauth=True)),
                         'command_pending')
        view = b.review()
        self.assertEqual(view['requested'], 'armed')
        self.assertEqual(view['acknowledged'], 'switch_pending')
        self.assertFalse(view['requested_matches_acknowledged'])
        self.assertEqual(b.state, 'armed')             # The last applied state is kept as it was.
        at = b.now_s + 1
        self.assertEqual(send(b, at, Reconcile(at, False)), 'switch_denied_still_pending_cancelled')
        view = b.review()
        self.assertEqual(view['requested'], 'armed')
        self.assertEqual(view['acknowledged'], 'disarmed')
        self.assertFalse(view['requested_matches_acknowledged'])

    def test_a_confirmed_switch_also_leaves_the_ask_next_to_the_state_attested(self):
        b = ready()
        at = b.now_s + 1
        send(b, at, signed(b, at, 'arm', reauth=True))
        at = b.now_s + 1
        send(b, at, signed(b, at, 'switch_symbol', symbol='ETHUSD', reauth=True))
        at = b.now_s + 1
        self.assertEqual(send(b, at, Reconcile(at, True)), 'switch_confirmed_not_armed')
        view = b.review()
        self.assertEqual((view['requested'], view['acknowledged']), ('armed', 'disarmed'))
        self.assertFalse(view['requested_matches_acknowledged'])
        self.assertEqual(b.state, 'disarmed')

    def test_a_request_for_a_kind_with_no_target_state_requests_no_state(self):
        b = ready()
        at = b.now_s + 1
        send(b, at, Request(at, 'arm', reauth=True))
        self.assertEqual(b.requested, 'armed')
        at = b.now_s + 1
        self.assertEqual(send(b, at, Request(at, 'heartbeat_ack')), 'request_queued_for_signing')
        self.assertEqual(b.requested, 'armed')        # No target state, so the ask is unchanged.
        self.assertEqual(b.requested_state, 'heartbeat_ack')
        self.assertEqual(b.counts['requests'], 2)

    def test_a_command_that_changes_no_state_still_receipts(self):
        b = ready()
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'heartbeat_ack')), 'command_applied')
        self.assertEqual(b.receipts[-1]['reason'], 'no_state_change')
        self.assertEqual(b.state, 'disarmed')


class TestSwitchAndRestart(unittest.TestCase):
    def test_a_switch_is_acknowledged_only_as_pending_and_never_as_applied(self):
        b = ready()
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'switch_symbol', symbol='BTCUSD', reauth=True)),
                         'command_pending')
        receipt = b.receipts[-1]
        self.assertEqual((receipt['state'], receipt['reason'], receipt['acknowledged']),
                         ('pending', 'switch_awaiting_reconciliation', 'switch_pending'))
        self.assertEqual(b.acknowledged, 'switch_pending')
        self.assertEqual(b.switch_pending, 'BTCUSD')
        self.assertEqual(b.pending, [dict(seq=receipt['seq'], symbol='BTCUSD', at_s=at)])
        self.assertNotEqual(b.state, 'armed')

    def test_everything_else_is_refused_until_the_switch_is_reconciled(self):
        b = ready()
        at = b.now_s + 1
        send(b, at, signed(b, at, 'switch_symbol', symbol='BTCUSD', reauth=True))
        for kind, reauth in (('arm', True), ('disarm', False), ('close_position', False),
                             ('emergency_stop', False)):
            with self.subTest(kind=kind):
                at = b.now_s + 1
                self.assertEqual(send(b, at, signed(b, at, kind, reauth=reauth, symbol='BTCUSD')),
                                 'command_rejected')
                self.assertEqual(b.receipts[-1]['reason'], 'switch_pending_reconcile_first')
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'heartbeat_ack')), 'command_applied')

    def test_a_confirmed_switch_clears_to_disarmed_and_arms_nothing(self):
        b = ready()
        at = b.now_s + 1
        send(b, at, signed(b, at, 'switch_symbol', symbol='BTCUSD', reauth=True))
        at = b.now_s + 1
        self.assertEqual(send(b, at, Reconcile(at, True)), 'switch_confirmed_not_armed')
        self.assertEqual((b.state, b.acknowledged), ('disarmed', 'disarmed'))
        self.assertIsNone(b.switch_pending)
        self.assertEqual(b.pending, [])
        self.assertEqual(b.counts['switches_confirmed'], 1)

    def test_a_denied_switch_clears_to_disarmed_and_drops_the_pending_symbol(self):
        b = ready()
        at = b.now_s + 1
        send(b, at, signed(b, at, 'switch_symbol', symbol='ETHUSD', reauth=True))
        at = b.now_s + 1
        self.assertEqual(send(b, at, Reconcile(at, False)), 'switch_denied_still_pending_cancelled')
        self.assertEqual(b.state, 'disarmed')
        self.assertIsNone(b.switch_pending)
        self.assertEqual(b.counts['switches_denied'], 1)

    def test_a_reconciliation_without_a_pending_switch_is_refused(self):
        b = ready()
        at = b.now_s + 1
        self.assertEqual(send(b, at, Reconcile(at, True)), 'reconcile_without_pending_switch')
        self.assertEqual(b.state, 'disarmed')

    def test_a_restart_creates_a_new_arming_context_and_carries_nothing_across(self):
        b = ready()
        at = b.now_s + 1
        send(b, at, signed(b, at, 'arm', reauth=True))
        at = b.now_s + 1
        send(b, at, signed(b, at, 'switch_symbol', symbol='BTCUSD', reauth=True))
        self.assertEqual(b.acknowledged, 'switch_pending')
        at = b.now_s + 1
        self.assertEqual(send(b, at, Restart(at)), 'restart_new_arming_context')
        self.assertEqual(b.context, 2)
        self.assertEqual((b.state, b.requested, b.acknowledged), ('recovery',) * 3)
        self.assertEqual(b.channel, 'closed')
        self.assertIsNone(b.switch_pending)
        self.assertEqual(b.pending, [])
        self.assertIsNone(b.heartbeat_age_s)
        self.assertEqual(b.counts['restarts'], 1)
        self.assertNotEqual(b.last_seq, 0)                 # The old numbers stay burned.

    def test_the_old_context_cannot_arm_the_new_one_even_with_a_valid_signature(self):
        b = ready()
        at = b.now_s + 1
        send(b, at, Restart(at))
        at = b.now_s + 1
        send(b, at, Channel(at, 'open'))
        at = b.now_s + 1
        send(b, at, Heartbeat(at, 0))
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'arm', reauth=True, context=1)),
                         'command_rejected')
        self.assertEqual(b.receipts[-1]['reason'], 'arming_context_superseded')
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'arm', reauth=True)), 'command_rejected')
        self.assertEqual(b.receipts[-1]['reason'], 'recovery_needs_reconciliation')
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'disarm')), 'command_applied')
        at = b.now_s + 1
        self.assertEqual(send(b, at, signed(b, at, 'arm', reauth=True)), 'command_applied')
        self.assertEqual(b.state, 'armed')


class TestFixtureWeek(unittest.TestCase):
    def test_the_channel_week_records_the_expected_answer_for_every_step(self):
        expected = [
            ('request', 'request_not_delivered_channel_closed'), ('channel', 'channel_open'),
            ('heartbeat', 'heartbeat_current'), ('command', 'command_rejected'),
            ('command', 'command_applied'), ('command', 'command_applied'),
            ('request', 'request_queued_for_signing'), ('command', 'command_applied'),
            ('heartbeat', 'heartbeat_current'), ('command', 'command_applied'),
            ('command', 'command_rejected'), ('command', 'command_rejected'),
            ('command', 'command_rejected'), ('command', 'command_applied'),
            ('command', 'command_applied'), ('command', 'command_rejected'),
            ('heartbeat', 'heartbeat_current'), ('command', 'command_rejected'),
            ('command', 'command_rejected'), ('command', 'command_rejected'),
            ('command', 'command_rejected'), ('command', 'command_rejected'),
            ('command', 'command_rejected'), ('command', 'command_rejected'),
            ('command', 'command_rejected'), ('command', 'command_rejected'),
            ('command', 'command_rejected'), ('command', 'command_applied'),
            ('sink', 'sink_unavailable'), ('sink', 'sink_unavailable'),
            ('sink', 'sink_unavailable'), ('heartbeat', 'heartbeat_current'),
            ('command', 'command_applied'), ('channel', 'channel_unavailable'),
            ('request', 'request_not_delivered_channel_closed'), ('command', 'command_rejected'),
            ('channel', 'channel_degraded'), ('heartbeat', 'heartbeat_current'),
            ('command', 'command_rejected'), ('command', 'command_applied'),
            ('channel', 'channel_open'), ('sink', 'sink_restored'),
            ('sink', 'sink_restored'), ('sink', 'sink_restored'),
            ('heartbeat', 'heartbeat_stale'), ('command', 'command_rejected'),
            ('heartbeat', 'heartbeat_current'), ('command', 'command_applied'),
            ('heartbeat', 'heartbeat_current'), ('command', 'command_applied'),
            ('command', 'command_rejected'), ('command', 'command_rejected'),
            ('command', 'command_applied'), ('command', 'command_pending'),
            ('command', 'command_rejected'), ('command', 'command_rejected'),
            ('reconcile', 'switch_confirmed_not_armed'), ('command', 'command_applied'),
            ('command', 'command_pending'), ('reconcile', 'switch_denied_still_pending_cancelled'),
            ('heartbeat', 'heartbeat_current'), ('restart', 'restart_new_arming_context'),
            ('channel', 'channel_unavailable'), ('heartbeat', 'heartbeat_current'),
            ('command', 'command_rejected'), ('command', 'command_rejected'),
            ('channel', 'channel_open'), ('command', 'command_rejected'),
            ('command', 'command_applied'), ('command', 'command_applied'),
            ('request', 'request_queued_for_signing'), ('command', 'command_applied'),
        ]
        self.assertEqual(len(expected), len(ROWS) - 1)
        b = C.ChannelBook()
        got = [(row['name'], b.observe(journal_event(row, OPENED_S))) for row in ROWS[1:]]
        for index, (want, have) in enumerate(zip(expected, got)):
            with self.subTest(index=index + 1, name=want[0]):
                self.assertEqual(have, want)
        self.assertEqual(len(got), len(expected))

    def test_the_week_ends_armed_with_every_counter_accounted_for(self):
        b = replay()
        view = b.review()
        self.assertEqual(view['state'], 'armed')
        self.assertEqual(view['acknowledged'], 'armed')
        self.assertEqual(view['requested'], 'disarmed')
        self.assertFalse(view['requested_matches_acknowledged'])
        self.assertEqual(view['status'], 'channel_ready_no_send_path')
        self.assertEqual(view['context'], 2)
        self.assertEqual(view['counts'], dict(
            requests=4, commands=43, applied=16, rejected=25, pending=2, replays=1,
            out_of_order=1, unauthenticated=1, expired=2, scope_refused=7, limits_refused=13,
            restarts=1, gaps=1, emergency_stops=1, switches_confirmed=1, switches_denied=1,
            sink_faults=3, channel_faults=3))
        self.assertEqual(view['last_seq'], 19)
        self.assertNotIn(6, view['seen'])                  # The lost command's number stays unused.
        self.assertEqual(len(b.receipts), view['counts']['commands'])
        self.assertEqual(len(b.nonces), len(b.seen))

    def test_replaying_the_same_week_twice_gives_the_identical_review(self):
        self.assertEqual(json.dumps(replay().review(), sort_keys=True),
                         json.dumps(replay().review(), sort_keys=True))
        self.assertEqual(proof_rows(replay()), proof_rows(replay()))

    def test_a_fault_injection_closes_the_channel_and_the_acknowledged_state(self):
        b = replay()
        self.assertEqual(b.review()['channel'], 'open')
        view = b.review(fault=True)
        self.assertEqual(view['channel'], 'closed')
        self.assertEqual(view['acknowledged'], 'recovery')
        self.assertFalse(view['heartbeat_fresh'])
        self.assertFalse(view['requested_matches_acknowledged'])
        self.assertEqual(view['status'], 'blocked')
        self.assertEqual(b.review()['status'], 'channel_ready_no_send_path')

    def test_the_proof_rows_cover_context_transport_state_sequence_counts_and_receipts(self):
        rows = proof_rows(replay())
        tags = [r['row'] for r in rows]
        self.assertEqual(tags[:5], ['context', 'transport', 'state', 'sequence', 'counts'])
        self.assertEqual(tags[5:], ['receipt'] * 12)
        self.assertEqual(rows[0]['context'], 2)
        self.assertEqual(rows[2]['matches'], False)
        self.assertEqual(rows[3]['last_seq'], 19)
        self.assertIn('n00000019', rows[3]['nonces'])
        self.assertEqual(rows[-1]['seq'], 19)                 # The last twelve, not the first.
        self.assertEqual(rows[5]['seq'], 13)
        self.assertTrue(all(r['reason'] for r in rows[5:]))
        self.assertTrue(all(r['state'] in ('applied', 'rejected', 'pending') for r in rows[5:]))

    def test_consolidated_facts_repeat_the_supplied_vocabulary(self):
        b = replay()
        facts, rows = consolidated(b, ROWS)
        self.assertEqual(facts['schema'], SCHEMA)
        self.assertEqual(facts['key_id'], KEY_ID)
        self.assertEqual(facts['account'], ACCOUNT)
        self.assertEqual(facts['states'], list(STATES))
        self.assertEqual(facts['sinks'], list(C.SINKS))
        self.assertIn('emergency_stop', facts['command_kinds'])
        self.assertEqual(facts['events'], len(ROWS))
        self.assertEqual(rows, proof_rows(b))

    def test_frames_give_one_rendered_snapshot_per_observation(self):
        frames = cases.frames()
        self.assertEqual(len(frames), len(ROWS) - 1)
        self.assertEqual([f['index'] for f in frames], list(range(1, len(ROWS))))
        known = {'channel_open', 'channel_unavailable', 'channel_degraded', 'channel_state_unknown',
                 'sink_unavailable', 'sink_restored', 'sink_unknown',
                 'restart_new_arming_context', 'heartbeat_current', 'heartbeat_stale',
                 'heartbeat_invalid', 'request_queued_for_signing',
                 'request_not_delivered_channel_closed', 'request_kind_unknown',
                 'command_applied', 'command_rejected', 'command_pending',
                 'switch_confirmed_not_armed', 'switch_denied_still_pending_cancelled',
                 'reconcile_without_pending_switch'}
        for frame in frames:
            with self.subTest(index=frame['index']):
                self.assertIn(frame['outcome'], known)
                self.assertTrue(frame['summary'])
                self.assertIn(frame['state'], STATES)
                self.assertIn(frame['channel'], C.CHANNELS)
                self.assertIn(frame['status'], ('channel_ready_no_send_path', 'blocked'))
        self.assertEqual(frames[-1]['outcome'], 'command_applied')
        self.assertEqual(frames[-1]['receipt']['reason'], 'no_state_change')
        self.assertEqual(frames[0]['status'], 'blocked')

    def test_the_labels_never_leak_a_raw_outcome_or_reason_code(self):
        codes = {f['outcome'] for f in cases.frames()}
        codes |= {r['reason'] for r in replay().receipts}
        self.assertGreater(len(codes), 30)
        for row in ROWS[1:]:
            text = cases.summary(row)
            with self.subTest(name=row['name']):
                self.assertTrue(text)
                for code in codes:
                    self.assertNotIn(code, text)

    def test_the_rendered_payload_carries_the_whole_week(self):
        data = cases.payload()
        self.assertEqual(set(data), {'title', 'subtitle', 'view', 'frames', 'sections', 'events',
                                     'anchor', 'receipts', 'states', 'sinks', 'limits', 'kinds',
                                     'symbols', 'environments', 'channels', 'account',
                                     'environment'})
        self.assertEqual(len(data['frames']), len(ROWS) - 1)
        self.assertEqual(len(data['events']), len(ROWS) - 1)
        self.assertEqual(len(data['receipts']), 43)
        self.assertEqual(data['view']['status'], 'channel_ready_no_send_path')
        self.assertEqual(data['anchor']['schema'], SCHEMA)
        self.assertEqual(data['limits']['max_command_age_s'], MAX_COMMAND_AGE_S)
        self.assertEqual([(s['first'], s['last']) for s in data['sections']],
                         [(1, 8), (9, 16), (17, 28), (29, 48), (49, 61), (62, 72)])
        self.assertEqual(data['sections'][0]['first'], 1)
        self.assertEqual(data['sections'][-1]['last'], len(ROWS) - 1)
        # The sections tile the week: no observation is left out and none is counted twice.
        covered = [i for s in data['sections'] for i in range(s['first'], s['last'] + 1)]
        self.assertEqual(covered, list(range(1, len(ROWS))))
        for section in data['sections']:
            with self.subTest(section=section['title']):
                self.assertTrue(section['title'][0].isdigit())
                self.assertTrue(section['note'])
        self.assertEqual(set(data['kinds']), set(C.KINDS))
        self.assertTrue(all(len(v) == 3 for v in data['kinds'].values()))
        self.assertEqual(data['symbols'], list(C.SYMBOLS))
        self.assertEqual(data['channels'], list(C.CHANNELS))
        self.assertEqual(data['account'], ACCOUNT)
        self.assertTrue(all('seen' in f and 'nonces' in f for f in data['frames']))


class TestJournalPersistence(unittest.TestCase):
    def test_write_then_load_replays_the_identical_review(self):
        with TemporaryDirectory() as tmp:
            path = str(Path(tmp) / 'channel.json')
            book_out, facts, review = write(path, ROWS)
            again, facts2, review2 = load(path)
            self.assertEqual(review2, review)
            self.assertEqual(facts2, facts)
            self.assertEqual(again.review(), book_out.review())
            self.assertEqual(reopen(path)['status'], 'channel_ready_no_send_path')

    def test_a_tampered_journal_is_refused_whatever_was_changed(self):
        attacks = {
            'meta kind': (lambda d: d['meta'].update(kind='tickframe-safety-gate-week-v1'),
                          'Not a command-channel week journal.', False),
            'meta field set': (lambda d: d['meta'].pop('head'),
                               'The channel meta line names every control field.', False),
            'version': (lambda d: d['meta'].update(version='1'),
                        'The journal version is a positive integer.', False),
            'zero events': (lambda d: d['meta'].update(events=0),
                            'The channel week records its anchor facts and an observation.', False),
            'row count': (lambda d: d['rows'].pop(),
                          'The journal row count must match its events and review rows.', False),
            'head': (lambda d: d['meta'].update(head='0' * 64),
                     'The channel week digest does not match its events.', False),
            'tail': (lambda d: d['meta'].update(tail='0' * 64),
                     'The channel review digest does not match its rows.', False),
            'parent': (lambda d: d['meta'].update(parent='0' * 64),
                       'The journal parent does not match its own contents.', False),
            'short digest': (lambda d: d['meta'].update(head='abc'),
                             'The journal head must be a 64-character digest.', False),
            'future write': (lambda d: d['meta'].update(written_s=9e18),
                             'The journal claims a future write time.', False),
            'written_s type': (lambda d: d['meta'].update(written_s='now'),
                               'The journal must record when it was written.', False),
            'non-row object': (lambda d: d['rows'].__setitem__(2, 'x'),
                               'Every journal row must be an object.', False),
            'extra top key': (lambda d: d.update(extra=1),
                              'A channel journal holds its meta line and its rows.', False),
            # Unknown words are refused by the row reader itself, after a re-seal.
            'channel state': (lambda d: self._mutate(d, 'channel', 'state', 'half-open'),
                              'A channel reading names an open, closed or degraded mailbox.', True),
            'sink name': (lambda d: self._mutate(d, 'sink', 'name', 'pager'),
                          'A sink reading names a known alert sink and state.', True),
            'command kind': (lambda d: self._mutate(d, 'command', 'kind', 'launch'),
                             'A command names a known command kind.', True),
            'short mac': (lambda d: self._mutate(d, 'command', 'mac', 'abc'),
                          'A command carries a 64-character signature.', True),
            'empty nonce': (lambda d: self._mutate(d, 'command', 'nonce', ''),
                            'A command carries a non-empty nonce.', True),
            'request flag': (lambda d: self._mutate(d, 'request', 'reauth', 'yes'),
                             'A request carries a string symbol and a boolean re-auth flag.', True),
            # Re-sealed semantic changes: only the replay-then-compare proof can catch them.
            'replayed sequence': (lambda d: self._mutate(d, 'command', 'seq', 1, nth=3),
                                  'different channel review', True),
            'unauthenticated command': (lambda d: self._mutate(d, 'command', 'mac', '0' * 64),
                                        'different channel review', True),
            'superseded context': (lambda d: self._mutate(d, 'command', 'context', 99),
                                   'different channel review', True),
            'reconcile flipped': (lambda d: self._mutate(d, 'reconcile', 'confirmed', False),
                                  'different channel review', True),
            'heartbeat aged': (lambda d: self._mutate(d, 'heartbeat', 'age_s', 99),
                               'different channel review', True),
        }
        with TemporaryDirectory() as tmp:
            good = Path(tmp) / 'good.json'
            write(str(good), ROWS)
            raw = good.read_bytes()
            for name, (mutate, message, reseal) in attacks.items():
                with self.subTest(attack=name):
                    broken = json.loads(raw)
                    mutate(broken)
                    if reseal:
                        self._reseal(broken)
                    target = Path(tmp) / 'broken.json'
                    target.write_text(json.dumps(broken, sort_keys=True))
                    with self.assertRaises(InvalidCheckpoint) as ctx:
                        load(str(target))
                    self.assertIn(message, str(ctx.exception))
            malformed = Path(tmp) / 'malformed.json'
            malformed.write_bytes(b'{')
            with self.assertRaises(InvalidCheckpoint) as ctx:
                load(str(malformed))
            self.assertIn('not valid JSON', str(ctx.exception))
            with self.assertRaises(InvalidCheckpoint) as ctx:
                load(str(Path(tmp) / 'absent.json'))
            self.assertIn('Cannot read channel journal', str(ctx.exception))
            stale = json.loads(raw)
            stale['meta']['written_s'] -= 10
            target = Path(tmp) / 'stale.json'
            target.write_text(json.dumps(stale, sort_keys=True))
            with self.assertRaises(InvalidCheckpoint) as ctx:
                load(str(target))
            self.assertIn('stale', str(ctx.exception))

    def test_a_long_refusal_run_never_advances_the_channel_and_the_next_honest_one_still_fits(self):
        """Refusals must not wedge the mailbox: this is what the anchor re-checks at every step."""
        b = C.ChannelBook()
        at = 10
        send(b, at, Channel(at, 'open'))
        send(b, at + 1, Heartbeat(at + 1, 0))
        rows = [dict(name='anchor', data=dict(ROWS[0]['data'], opened_at_s=10)),
                dict(name='channel', data=dict(at_s=at, state='open')),
                dict(name='heartbeat', data=dict(at_s=at + 1, age_s=0))]
        at += 2
        for i in range(20):                     # Twenty refusals in a row, every one a fresh nonce.
            fields = command_fields(1, 'arm', at + i, nonce='refused-%d' % i, reauth=False,
                                    context=1)
            rows.append(dict(name='command', data=dict(at_s=at + i, mac='0' * 64, **fields)))
        book = anchor(rows)
        self.assertEqual(book.last_seq, 0)
        self.assertEqual(book.seen, set())
        self.assertEqual(book.counts['applied'], 0)
        self.assertEqual(book.counts['rejected'], 20)
        self.assertEqual(book.state, 'recovery')
        # And an honest command afterwards still takes number 1.
        at += 20
        fields = command_fields(1, 'disarm', at, nonce='n00000001', context=1)
        rows.append(dict(name='command', data=dict(at_s=at, mac=sign(**fields), **fields)))
        book = anchor(rows)
        self.assertEqual(book.last_seq, 1)
        self.assertEqual(book.state, 'disarmed')

    def test_an_anchor_that_replays_to_a_different_review_is_refused(self):
        with TemporaryDirectory() as tmp:
            path = str(Path(tmp) / 'c.json')
            write(path, ROWS)
            payload = json.loads(Path(path).read_text())
            n = payload['meta']['events']
            review = payload['rows'][n:]
            review[2]['acknowledged'] = 'emergency'
            payload['meta']['tail'] = _digest(canonical_json(review))
            payload['meta']['parent'] = _digest(canonical_json(
                dict(head=payload['meta']['head'], tail=payload['meta']['tail'],
                     events=n, rows=len(review))))
            target = Path(tmp) / 'q.json'
            target.write_text(json.dumps(payload, sort_keys=True))
            with self.assertRaises(InvalidCheckpoint) as ctx:
                load(str(target))
            self.assertIn('different channel review', str(ctx.exception))

    def test_the_reopen_view_names_what_a_separate_process_would_need(self):
        with TemporaryDirectory() as tmp:
            path = str(Path(tmp) / 'c.json')
            write(path, ROWS)
            view = reopen(path)
            self.assertEqual(view['kind'], 'separate-process-reopen')
            self.assertTrue(view['fresh'])
            self.assertEqual(view['context'], 2)
            self.assertEqual(view['channel'], 'open')
            self.assertEqual(view['state'], 'armed')
            self.assertEqual(view['acknowledged'], 'armed')
            self.assertEqual(view['requested'], 'disarmed')
            self.assertFalse(view['requested_matches_acknowledged'])
            self.assertEqual(view['last_seq'], 19)
            self.assertIsNone(view['switch_pending'])
            self.assertEqual(view['counts']['restarts'], 1)

    def test_a_written_journal_survives_a_byte_for_byte_copy(self):
        with TemporaryDirectory() as tmp:
            src = Path(tmp) / 'c.json'
            write(str(src), ROWS)
            dst = Path(tmp) / 'copy.json'
            dst.write_bytes(src.read_bytes())
            self.assertEqual(load(str(dst))[1:], load(str(src))[1:])

    @staticmethod
    def _reseal(payload):
        """Recompute the digests so a semantic change is caught by the replay, not by the hash."""
        n = payload['meta']['events']
        events, review = payload['rows'][:n], payload['rows'][n:]
        head, tail = _digest(canonical_json(events)), _digest(canonical_json(review))
        payload['meta'].update(head=head, tail=tail, rows=len(review),
                               parent=_digest(canonical_json(dict(head=head, tail=tail, events=n,
                                                                  rows=len(review)))))

    def _mutate(self, payload, name, field, value, nth=0):
        seen = 0
        for row in payload['rows']:
            if row.get('name') != name:
                continue
            if seen == nth:
                before = row['data'][field]
                row['data'][field] = value
                if before == value:
                    raise AssertionError(f'{name}.{field} already held {value!r}')
                return
            seen += 1
        raise AssertionError(f'no {name} row {nth} to mutate')


if __name__ == '__main__':
    unittest.main()
