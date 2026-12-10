"""Prove the D-040 command-channel suite actually fails when a channel rule is weakened.

Each mutation below breaks exactly one guarantee of the slice: a command that is applied without a
matching signature, an expired or future-dated command that is still honoured, a replayed sequence
number or a reused nonce that is accepted, a command for another account, another environment or a
superseded arming context that is applied, a refused command that still advances the channel, a cap
that a command can move, an emergency latch that lifts itself, a stale heartbeat or a closed mailbox
that still allows arming, a symbol switch reported as applied, a restart that carries its
authorisation across, a sink failure that blocks a command, or a journal that can be edited without
being noticed. A mutation only counts as caught when the suite still collects every test (so the
failure is an assertion about behaviour, not an import or syntax accident), exits non-zero, and
names the failing test methods.

Twelve guards in this slice are deliberately *not* mutated as load bearing, because each was
verified inert by mutation before being excluded. They are consistency checks on the reducer
itself, or a bound the fixture never reaches, not checks on supplied data: no journal tamper can
reach them, because a tampered fact either fails the row reader, fails a digest, or replays to a
different review first.

  * R1 `_limits`' `target == 'armed'` arm of the re-enabling test. Every kind whose target is
    `armed` also sets `needs_reauth`, so `needs_reauth` alone already covers it.
  * R2 `_record`'s bound on the pending list. A second switch is refused while one is pending, so
    the list never reaches the bound in any supplied week.
  * R3-R10 `anchor`'s per-step cross-checks: that an accepted command advanced the sequence and
    consumed its number and nonce, that a pending switch was recorded, that a refused command
    advanced nothing and changed no state, that a restart returned the week to recovery with a
    closed mailbox and no pending switch, and that a reconciled switch cleared to disarmed. The
    reducer already guarantees every one of these, so no supplied row stream can reach them.
  * R11 `command_bytes`' context field. A command signed for a superseded context is already
    refused by the scope check before its signature is read, so signing a fixed context changes
    no answer any test can observe.
  * R12 `reopen`'s re-comparison of the proof rows. `load` already refused a journal whose replay
    differs from its stored review, so by the time `reopen` looks, the two cannot differ.

Nothing here connects to a terminal, opens a mailbox, sends an order, or leaves a file modified:
every source file is restored from an in-memory pristine copy and hash-verified in a `finally`
block.

Run:  PYTHONPATH=Backend python3.13 -B -m EA.Tests.OfflineCommandChannel.mutation_battery
"""

import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SUITE = 'EA/Tests/OfflineCommandChannel'
HERE = ROOT / SUITE
CHANNEL, JOURNAL, CASES = (HERE / n for n in ('channel.py', 'journal.py', 'cases.py'))
FILES = (CHANNEL, JOURNAL, CASES)
EXPECTED_TESTS = 73
# Output that means the harness itself broke rather than the suite catching a mutation.
HARNESS_BREAKAGE = ('ModuleNotFoundError', 'SyntaxError', 'IndentationError', 'NO TESTS RAN')

MUTATIONS = (
    # --- schema, scope and authentication -------------------------------------------------------
    ('an unknown schema or version is applied', CHANNEL,
     """        if d.schema != SCHEMA or d.version not in VERSIONS:
            self.counts['scope_refused'] += 1
            return self._receipt(d, 'rejected', 'schema_unsupported')""",
     """        if False:
            self.counts['scope_refused'] += 1
            return self._receipt(d, 'rejected', 'schema_unsupported')"""),
    ('an unknown command kind is applied', CHANNEL,
     """        if d.kind not in KINDS:
            return self._receipt(d, 'rejected', 'command_kind_unknown')""",
     """        if False:
            return self._receipt(d, 'rejected', 'command_kind_unknown')"""),
    ('a malformed command is applied', CHANNEL,
     """        if not whole(d.seq, 1) or not whole(d.issued_s, 0) or not whole(d.level, 0):
            return self._receipt(d, 'rejected', 'command_malformed')""",
     """        if False:
            return self._receipt(d, 'rejected', 'command_malformed')"""),
    ('a command for another account is applied', CHANNEL,
     """        if d.account != self.account:""",
     """        if False:"""),
    ('a command for another environment is applied', CHANNEL,
     """        if d.environment != self.environment:""",
     """        if False:"""),
    ('a command from a superseded arming context is applied', CHANNEL,
     """        if d.context != self.context:""",
     """        if False:"""),
    ('an unauthenticated command is applied', CHANNEL,
     """        if not hmac.compare_digest(expected, d.mac or ''):""",
     """        if False:"""),
    # --- expiry ---------------------------------------------------------------------------------
    ('a command issued in the future is applied', CHANNEL,
     """        if d.issued_s > d.at_s:""",
     """        if False:"""),
    ('an expired command is applied', CHANNEL,
     """        if d.at_s - d.issued_s > MAX_COMMAND_AGE_S:""",
     """        if False:"""),
    ('the expiry window gains a second', CHANNEL,
     """        if d.at_s - d.issued_s > MAX_COMMAND_AGE_S:""",
     """        if d.at_s - d.issued_s > MAX_COMMAND_AGE_S + 1:"""),
    ('the expiry window is no longer inclusive at its edge', CHANNEL,
     """        if d.at_s - d.issued_s > MAX_COMMAND_AGE_S:""",
     """        if d.at_s - d.issued_s >= MAX_COMMAND_AGE_S:"""),
    # --- sequence, replay and idempotency --------------------------------------------------------
    ('a replayed sequence number is applied', CHANNEL,
     """        if d.seq in self.seen:""",
     """        if False:"""),
    ('a late out-of-order number is applied', CHANNEL,
     """        if d.seq <= self.last_seq:""",
     """        if False:"""),
    ('a reused nonce is applied', CHANNEL,
     """        if d.nonce in self.nonces:""",
     """        if False:"""),
    ('a refused command consumes its sequence number', CHANNEL,
     """        refusal = self._limits(d)
        if refusal:
            self.counts['limits_refused'] += 1
            return self._receipt(d, 'rejected', refusal)
        self.seen.add(d.seq)""",
     """        self.seen.add(d.seq)
        refusal = self._limits(d)
        if refusal:
            self.counts['limits_refused'] += 1
            return self._receipt(d, 'rejected', refusal)"""),
    ('a refused command consumes its nonce', CHANNEL,
     """        self.seen.add(d.seq)
        self.nonces.add(d.nonce)""",
     """        self.seen.add(d.seq)"""),
    ('a gap in the sequence is no longer counted', CHANNEL,
     """        if d.seq > self.last_seq + 1:
            self.counts['gaps'] += 1""",
     """        if False:
            self.counts['gaps'] += 1"""),
    # --- hard limits -----------------------------------------------------------------------------
    ('a symbol outside the scope is accepted', CHANNEL,
     """        if d.symbol and d.symbol not in SYMBOLS:
            return 'symbol_not_in_scope'""",
     """        if False:
            return 'symbol_not_in_scope'"""),
    ('a switch with no symbol is accepted', CHANNEL,
     """        if d.kind == 'switch_symbol' and not d.symbol:
            return 'switch_needs_a_symbol'""",
     """        if False:
            return 'switch_needs_a_symbol'"""),
    ('a command can move the caps', CHANNEL,
     """        if d.kind in ('config_update', 'arm') and d.level > 1:
            return 'caps_cannot_move'""",
     """        if False:
            return 'caps_cannot_move'"""),
    ('a level of one is enough to move the caps', CHANNEL,
     """        if d.kind in ('config_update', 'arm') and d.level > 1:""",
     """        if d.kind in ('config_update', 'arm') and d.level > 0:"""),
    ('only config_update is refused a cap move', CHANNEL,
     """        if d.kind in ('config_update', 'arm') and d.level > 1:""",
     """        if d.kind in ('config_update',) and d.level > 1:"""),
    ('an emergency latch lifts itself', CHANNEL,
     """        if self.state == 'emergency' and not in_emergency:
            return 'emergency_latched'""",
     """        if False:
            return 'emergency_latched'"""),
    ('recovery no longer needs reconciliation', CHANNEL,
     """        if self.state == 'recovery' and d.kind not in ('disarm', 'emergency_stop', 'heartbeat_ack',
                                                       'manage_only', 'close_position'):""",
     """        if False:"""),
    ('recovery also lets a switch through', CHANNEL,
     """                                                       'manage_only', 'close_position'):""",
     """                                                       'manage_only', 'close_position',
                                                       'switch_symbol'):"""),
    ('a closed mailbox still accepts commands', CHANNEL,
     """        if self.channel == 'closed':
            return 'channel_closed'""",
     """        if False:
            return 'channel_closed'"""),
    ('arming no longer needs fresh authorisation', CHANNEL,
     """            if not d.reauth:
                return 'fresh_authorisation_required'""",
     """            if False:
                return 'fresh_authorisation_required'"""),
    ('arming no longer needs a current heartbeat', CHANNEL,
     """            if not self.heartbeat_fresh():
                return 'heartbeat_stale'""",
     """            if False:
                return 'heartbeat_stale'"""),
    ('arming no longer needs an open mailbox', CHANNEL,
     """            if self.channel != 'open':
                return 'channel_degraded'""",
     """            if False:
                return 'channel_degraded'"""),
    ('a pending switch no longer blocks other commands', CHANNEL,
     """        if self.switch_pending is not None and d.kind != 'heartbeat_ack':
            return 'switch_pending_reconcile_first'""",
     """        if False:
            return 'switch_pending_reconcile_first'"""),
    ('a pending switch also blocks a heartbeat acknowledgement', CHANNEL,
     """        if self.switch_pending is not None and d.kind != 'heartbeat_ack':""",
     """        if self.switch_pending is not None:"""),
    # --- applying a command ----------------------------------------------------------------------
    ('a symbol switch is reported as applied', CHANNEL,
     """            return self._receipt(d, 'pending', 'switch_awaiting_reconciliation',
                                 acknowledged='switch_pending')""",
     """            return self._receipt(d, 'applied', 'switch_awaiting_reconciliation',
                                 acknowledged='switch_pending')"""),
    ('a symbol switch is acknowledged as armed', CHANNEL,
     """            self.acknowledged = 'switch_pending'""",
     """            self.acknowledged = 'armed'"""),
    ('a symbol switch is not recorded as pending', CHANNEL,
     """            self.switch_pending = d.symbol
            self.pending.append(dict(seq=d.seq, symbol=d.symbol, at_s=d.at_s))""",
     """            self.pending.append(dict(seq=d.seq, symbol=d.symbol, at_s=d.at_s))"""),
    ('a command that changes no state is reported as refused', CHANNEL,
     """            return self._receipt(d, 'applied', 'no_state_change')""",
     """            return self._receipt(d, 'rejected', 'no_state_change')"""),
    ('an applied command no longer moves the acknowledged state', CHANNEL,
     """        self.state = target
        self.requested = target
        self.acknowledged = target""",
     """        self.state = target
        self.requested = target"""),
    ('relaxing and tightening are named the same way', CHANNEL,
     """        if RANK[target] < RANK[previous]:""",
     """        if RANK[target] <= RANK[previous]:"""),
    ('an emergency stop is no longer counted', CHANNEL,
     """        if d.kind == 'emergency_stop':
            self.counts['emergency_stops'] += 1""",
     """        if False:
            self.counts['emergency_stops'] += 1"""),
    # --- restart ---------------------------------------------------------------------------------
    ('a restart keeps the old arming context', CHANNEL,
     """        self.context += 1""",
     """        self.context += 0"""),
    ('a restart keeps the mailbox open', CHANNEL,
     """        self.channel = 'closed'
        return 'restart_new_arming_context'""",
     """        return 'restart_new_arming_context'"""),
    ('a restart keeps the pending switch', CHANNEL,
     """        self.switch_pending = None
        self.pending = []""",
     """        self.pending = []"""),
    ('a restart keeps the heartbeat', CHANNEL,
     """        self.pending = []
        self.heartbeat_s = None
        self.heartbeat_age_s = None""",
     """        self.pending = []
        self.heartbeat_s = None"""),
    ('a restart does not return the week to recovery', CHANNEL,
     """        self.state = 'recovery'
        self.requested = 'recovery'
        self.acknowledged = 'recovery'""",
     """        self.requested = 'recovery'
        self.acknowledged = 'recovery'"""),
    ('a restart keeps the acknowledged state', CHANNEL,
     """        self.state = 'recovery'
        self.requested = 'recovery'
        self.acknowledged = 'recovery'""",
     """        self.state = 'recovery'
        self.requested = 'recovery'"""),
    # --- heartbeat, channel and sinks -------------------------------------------------------------
    ('an invalid heartbeat age is accepted', CHANNEL,
     """        if not whole(d.age_s, 0):
            return 'heartbeat_invalid'""",
     """        if False:
            return 'heartbeat_invalid'"""),
    ('a stale heartbeat is reported as current', CHANNEL,
     """        if d.age_s > MAX_HEARTBEAT_AGE_S:
            return 'heartbeat_stale'""",
     """        if False:
            return 'heartbeat_stale'"""),
    ('the heartbeat window is no longer inclusive at its edge', CHANNEL,
     """        return self.heartbeat_age_s <= MAX_HEARTBEAT_AGE_S""",
     """        return self.heartbeat_age_s < MAX_HEARTBEAT_AGE_S"""),
    ('a heartbeat that was never proved counts as fresh', CHANNEL,
     """        if self.heartbeat_age_s is None:
            return False""",
     """        if self.heartbeat_age_s is None:
            return True"""),
    ('an unknown channel state is adopted', CHANNEL,
     """        if d.state not in CHANNELS:
            return 'channel_state_unknown'""",
     """        if False:
            return 'channel_state_unknown'"""),
    ('a channel fault is no longer counted', CHANNEL,
     """        if d.state != 'open':
            self.counts['channel_faults'] += 1""",
     """        if False:
            self.counts['channel_faults'] += 1"""),
    ('an unknown sink is adopted', CHANNEL,
     """        if d.name not in SINKS or d.state not in ('up', 'down'):
            return 'sink_unknown'""",
     """        if False:
            return 'sink_unknown'"""),
    ('a sink failure is no longer counted', CHANNEL,
     """        if d.state == 'down':
            self.counts['sink_faults'] += 1""",
     """        if False:
            self.counts['sink_faults'] += 1"""),
    # --- operator requests ------------------------------------------------------------------------
    ('an unknown operator request is adopted', CHANNEL,
     """        if d.kind not in KINDS:
            return 'request_kind_unknown'""",
     """        if False:
            return 'request_kind_unknown'"""),
    ('a request on a closed channel is reported as delivered', CHANNEL,
     """        if self.channel != 'open':
            # Keep the last known safe local configuration; the request is recorded, not delivered.
            return 'request_not_delivered_channel_closed'""",
     """        if False:
            return 'request_not_delivered_channel_closed'"""),
    ('a request with no target state clears the request', CHANNEL,
     """        self.requested = KINDS[d.kind][0] or self.requested""",
     """        self.requested = KINDS[d.kind][0]"""),
    ('an operator request changes the acknowledged state', CHANNEL,
     """        self.requested = KINDS[d.kind][0] or self.requested""",
     """        self.requested = KINDS[d.kind][0] or self.requested
        self.acknowledged = self.requested"""),
    # --- reconciliation ---------------------------------------------------------------------------
    ('a reconciliation without a pending switch is applied', CHANNEL,
     """        if self.switch_pending is None:
            return 'reconcile_without_pending_switch'""",
     """        if False:
            return 'reconcile_without_pending_switch'"""),
    ('a confirmed switch arms the week', CHANNEL,
     """        self.state = 'disarmed'
        self.acknowledged = 'disarmed'
        if not d.confirmed:""",
     """        self.state = 'armed' if d.confirmed else 'disarmed'
        self.acknowledged = 'armed' if d.confirmed else 'disarmed'
        if not d.confirmed:"""),
    ('a denied switch is reported as confirmed', CHANNEL,
     """        if not d.confirmed:
            self.counts['switches_denied'] += 1""",
     """        if d.confirmed:
            self.counts['switches_denied'] += 1"""),
    ('a reconciled switch keeps the pending entry', CHANNEL,
     """        self.pending = [p for p in self.pending if p['symbol'] != symbol]""",
     """        self.pending = list(self.pending)"""),
    # --- the clock and the dispatch ----------------------------------------------------------------
    ('a clock that runs backwards is accepted', CHANNEL,
     """        if at_s < self.now_s:
            raise InvalidCheckpoint('The fixture channel clock never runs backwards.')""",
     """        if False:
            raise InvalidCheckpoint('The fixture channel clock never runs backwards.')"""),
    ('a fractional second is accepted', CHANNEL,
     """        if not whole(at_s, 0):
            raise InvalidCheckpoint('Every observation needs a whole non-negative second.')""",
     """        if False:
            raise InvalidCheckpoint('Every observation needs a whole non-negative second.')"""),
    ('the outcome vocabulary no longer names commands', CHANNEL,
     """        return 'command_' + receipt.state""",
     """        return receipt.state"""),
    # --- the review --------------------------------------------------------------------------------
    ('a fault injection no longer closes the channel', CHANNEL,
     """                    context=self.context, channel='closed' if fault else self.channel,""",
     """                    context=self.context, channel=self.channel,"""),
    ('a fault injection no longer drops the acknowledged state', CHANNEL,
     """                    acknowledged='recovery' if fault else self.acknowledged,""",
     """                    acknowledged=self.acknowledged,"""),
    ('a fault injection no longer stales the heartbeat', CHANNEL,
     """                    heartbeat_fresh=self.heartbeat_fresh() and not fault,""",
     """                    heartbeat_fresh=self.heartbeat_fresh(),"""),
    ('requested and acknowledged are compared loosely', CHANNEL,
     """                    requested_matches_acknowledged=(self.requested == self.acknowledged
                                                    and not fault),""",
     """                    requested_matches_acknowledged=(self.requested == self.acknowledged
                                                    or not fault),"""),
    ('recovery and an emergency latch no longer block the review', CHANNEL,
     """                    status='blocked' if (self.state in ('recovery', 'emergency') or fault)""",
     """                    status='blocked' if fault"""),
    ('the review reports the first receipts instead of the last', CHANNEL,
     """                    receipts=list(self.receipts[-12:]), counts=dict(self.counts),""",
     """                    receipts=list(self.receipts[:12]), counts=dict(self.counts),"""),
    # --- the journal reader ------------------------------------------------------------------------
    ('a foreign journal kind is accepted', JOURNAL,
     """    if meta['kind'] != KIND:
        raise InvalidCheckpoint('Not a command-channel week journal.')""",
     """    if False:
        raise InvalidCheckpoint('Not a command-channel week journal.')"""),
    ('a journal meta line may omit a control field', JOURNAL,
     """    if set(meta) != {'kind', 'version', 'events', 'rows', 'tail', 'head', 'parent', 'written_s'}:""",
     """    if False:"""),
    ('the event digest is not verified', JOURNAL,
     """    if _digest(canonical_json(events)) != meta['head']:""",
     """    if False:"""),
    ('the review digest is not verified', JOURNAL,
     """    if not review or _digest(canonical_json(review)) != meta['tail']:""",
     """    if not review:"""),
    ('the parent digest is not verified', JOURNAL,
     """                                   rows=meta['rows']))) != meta['parent']:""",
     """                                   rows=meta['rows']))) == meta['parent']:"""),
    ('the row count is not checked against the meta line', JOURNAL,
     """    if not isinstance(rows, list) or len(rows) != meta['rows'] + meta['events']:""",
     """    if not isinstance(rows, list):"""),
    ('an empty event list is accepted', JOURNAL,
     """    if not whole(meta['events'], 2):""",
     """    if not whole(meta['events'], 0):"""),
    ('a future write time is accepted', JOURNAL,
     """    if meta['written_s'] > datetime.now(timezone.utc).timestamp() + 1:""",
     """    if False:"""),
    ('a stale journal is accepted', JOURNAL,
     """    if datetime.now(timezone.utc).timestamp() - meta['written_s'] > MAX_AGE_S:""",
     """    if datetime.now(timezone.utc).timestamp() - meta['written_s'] > MAX_AGE_S * 100:"""),
    ('an unrecorded event name is accepted', JOURNAL,
     """    if name not in EVENT_NAMES:
        raise InvalidCheckpoint('Not a recorded command-channel event.')""",
     """    if False:
        raise InvalidCheckpoint('Not a recorded command-channel event.')"""),
    ('an event may omit or add a supplied fact', JOURNAL,
     """    if not isinstance(d, dict) or set(d) != set(FIELDS[name]):""",
     """    if not isinstance(d, dict):"""),
    ('an event before the week opening is accepted', JOURNAL,
     """    if d['at_s'] < opened_s:""",
     """    if False:"""),
    ('a zero sequence number passes the row reader', JOURNAL,
     """        if not whole(d[key], 1 if key in ('seq',) else 0):""",
     """        if not whole(d[key], 0):"""),
    ('an unknown channel state passes the row reader', JOURNAL,
     """        if d['state'] not in C.CHANNELS:""",
     """        if False:"""),
    ('an unknown sink passes the row reader', JOURNAL,
     """        if d['name'] not in C.SINKS or d['state'] not in SINK_STATES:""",
     """        if False:"""),
    ('an unknown request kind passes the row reader', JOURNAL,
     """        if d['kind'] not in C.KINDS:
            raise InvalidCheckpoint('An operator request names a known command kind.')""",
     """        if False:
            raise InvalidCheckpoint('An operator request names a known command kind.')"""),
    ('a request flag of the wrong type passes the row reader', JOURNAL,
     """        if not isinstance(d['symbol'], str) or not isinstance(d['reauth'], bool):""",
     """        if not isinstance(d['symbol'], str):"""),
    ('a reconciliation flag of the wrong type passes the row reader', JOURNAL,
     """        if not isinstance(d['confirmed'], bool):""",
     """        if False:"""),
    ('an unknown command kind passes the row reader', JOURNAL,
     """    if d['kind'] not in C.KINDS:
        raise InvalidCheckpoint('A command names a known command kind.')""",
     """    if False:
        raise InvalidCheckpoint('A command names a known command kind.')"""),
    ('an empty nonce passes the row reader', JOURNAL,
     """    if not isinstance(d['nonce'], str) or not d['nonce']:""",
     """    if not isinstance(d['nonce'], str):"""),
    ('a short signature passes the row reader', JOURNAL,
     """    if not isinstance(d['mac'], str) or len(d['mac']) != 64:""",
     """    if not isinstance(d['mac'], str):"""),
    ('a command scope field of the wrong type passes the row reader', JOURNAL,
     """    for key in ('account', 'environment', 'schema', 'symbol'):""",
     """    for key in ('account', 'environment', 'schema'):"""),
    ('the anchor no longer checks the anchor field set', JOURNAL,
     """    if set(head) != {'schema', 'key_id', 'account', 'environment', 'states', 'max_command_age_s',
                     'max_heartbeat_age_s', 'opened_at_s'}:""",
     """    if False:"""),
    ('the anchor no longer checks the schema and key', JOURNAL,
     """    if head['schema'] != C.SCHEMA or head['key_id'] != C.KEY_ID:""",
     """    if False:"""),
    ('the anchor no longer checks the account and environment', JOURNAL,
     """    if head['account'] != C.ACCOUNT or head['environment'] not in C.ENVIRONMENTS:""",
     """    if False:"""),
    ('the anchor no longer checks the state ladder', JOURNAL,
     """    if tuple(head['states']) != C.STATES:""",
     """    if False:"""),
    ('the anchor no longer checks the expiry windows', JOURNAL,
     """    if head['max_command_age_s'] != C.MAX_COMMAND_AGE_S or \\
            head['max_heartbeat_age_s'] != C.MAX_HEARTBEAT_AGE_S:""",
     """    if False:"""),
    ('a week with no observation is accepted', JOURNAL,
     """    if len(rows) < 2:
        raise InvalidCheckpoint('The channel week records at least one observation.')""",
     """    if False:
        raise InvalidCheckpoint('The channel week records at least one observation.')"""),
    ('a journal without an anchor is accepted', JOURNAL,
     """    if not rows or rows[0]['name'] != 'anchor':""",
     """    if not rows:"""),
    ('a replay that differs from the stored review is accepted', JOURNAL,
     """    if rows_out != review:
        raise InvalidCheckpoint('Replaying the journal gives a different channel review.')""",
     """    if False:
        raise InvalidCheckpoint('Replaying the journal gives a different channel review.')"""),
    ('the written journal omits its review rows', JOURNAL,
     """                   rows=events + list(review))""",
     """                   rows=list(events))"""),
    # --- the fixture builder -----------------------------------------------------------------------
    ('the fixture week stops exercising a refused command', CASES,
     """        w.cmd('arm', reauth=True, context=1)                # Superseded arming context.""",
     """        w.cmd('arm', reauth=True)                           # Superseded arming context."""),
    ('the fixture week never lets a switch be reconciled', CASES,
     """        w.reconcile(True)""",
     """        w.beat(0)"""),
    ('the fixture week never restarts', CASES,
     """        w.restart()""",
     """        w.beat(0)"""),
)

REDUNDANT = (
    ('R1 limits: the armed target is already covered by needs_reauth', CHANNEL,
     """        if needs_reauth or target == 'armed':""",
     """        if needs_reauth:"""),
    ('R2 record: the pending list never reaches its bound', CHANNEL,
     """        if len(self.pending) > MAX_PENDING:
            raise InvalidCheckpoint('The pending list is bounded.')""",
     """        if False:
            raise InvalidCheckpoint('The pending list is bounded.')"""),
    ('R3 anchor: an accepted command must advance the sequence', JOURNAL,
     """            if book.last_seq <= before[2]:
                raise InvalidCheckpoint('An accepted command must advance the sequence.')""",
     """            if False:
                raise InvalidCheckpoint('An accepted command must advance the sequence.')"""),
    ('R4 anchor: an accepted command must consume its number and nonce', JOURNAL,
     """            if len(book.seen) <= before[3] or len(book.nonces) <= before[4]:
                raise InvalidCheckpoint('An accepted command must consume its number and nonce.')""",
     """            if False:
                raise InvalidCheckpoint('An accepted command must consume its number and nonce.')"""),
    ('R5 anchor: a refused command must never advance the channel', JOURNAL,
     """            if (book.last_seq, len(book.seen), len(book.nonces)) != before[2:]:
                raise InvalidCheckpoint('A refused command must never advance the channel.')""",
     """            if False:
                raise InvalidCheckpoint('A refused command must never advance the channel.')"""),
    ('R6 anchor: a refused command must not change the acknowledged state', JOURNAL,
     """            if book.state != before[0] and row['data']['kind'] != 'switch_symbol':
                raise InvalidCheckpoint('A refused command must not change the acknowledged state.')""",
     """            if False:
                raise InvalidCheckpoint('A refused command must not change the acknowledged state.')"""),
    ('R7 anchor: a pending switch must be recorded as pending', JOURNAL,
     """            if outcome == 'command_pending' and book.switch_pending is None:
                raise InvalidCheckpoint('A pending switch must be recorded as pending.')""",
     """            if False:
                raise InvalidCheckpoint('A pending switch must be recorded as pending.')"""),
    ('R8 anchor: a restart must return the week to recovery', JOURNAL,
     """            if book.state != 'recovery' or book.acknowledged != 'recovery':
                raise InvalidCheckpoint('A restart must return the week to recovery.')""",
     """            if False:
                raise InvalidCheckpoint('A restart must return the week to recovery.')"""),
    ('R9 anchor: a restart must close the mailbox and drop a pending switch', JOURNAL,
     """            if book.channel != 'closed' or book.switch_pending is not None:
                raise InvalidCheckpoint('A restart must close the mailbox and drop a pending switch.')""",
     """            if False:
                raise InvalidCheckpoint('A restart must close the mailbox and drop a pending switch.')"""),
    ('R10 anchor: a reconciled switch clears to disarmed', JOURNAL,
     """            if book.state != 'disarmed' or book.switch_pending is not None:
                raise InvalidCheckpoint('A reconciled switch clears to disarmed, never to armed.')""",
     """            if False:
                raise InvalidCheckpoint('A reconciled switch clears to disarmed, never to armed.')"""),
    ('R11 the signed envelope no longer covers the arming context', CHANNEL,
     """                               nonce=nonce, symbol=symbol, level=level, reauth=bool(reauth),
                               context=context))""",
     """                               nonce=nonce, symbol=symbol, level=level, reauth=bool(reauth),
                               context=1))"""),
    ('R12 reopen re-checks the proof rows load already compared', JOURNAL,
     """    if rows != proof_rows(book):
        raise InvalidCheckpoint('The re-opened review differs from the stored proof rows.')""",
     """    if False:
        raise InvalidCheckpoint('The re-opened review differs from the stored proof rows.')"""),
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
