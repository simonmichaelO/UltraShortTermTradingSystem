"""Closed scratch-file journal for one offline writer. No terminal storage or live evidence."""

from dataclasses import asdict, fields
from hashlib import sha256
import json
from pathlib import Path
import re

from EA.Tests.OfflineExecutionLab.lifecycle import Deal, MAX_STEPS, Quote
from EA.Tests.OfflineEntryHistory.model import Cue, Event, History, Key, Ledger, Leg, MAX_RECORDS, Notice, Seed
from EA.Tests.OfflineRecoveryLab.recovery_ledger import (
    Head, InvalidCheckpoint, canonical_json, replace_scratch_file, unique_fields, whole,
)

FORMAT = 'tickframe-fixture-entry-history-v1'
MAX_BYTES = 65_536
TYPES = {'cue': Cue, 'quote': Quote, 'leg': Leg, 'notice': Notice, 'history': History}
TAGS = {cls: tag for tag, cls in TYPES.items()}


def encode(seed: Seed, events: tuple[Event, ...]) -> bytes:
    rows = [dict(at=e.arrived_s, kind=TAGS[type(e.data)], body=asdict(e.data)) for e in events]
    return canonical_json(dict(format=FORMAT, seed=asdict(seed), events=rows))


def _as_list(value):
    if type(value) is not list:
        raise InvalidCheckpoint('Expected a fixture list.')
    return value


def _event(row) -> Event:
    if type(row) is not dict or set(row) != {'at', 'kind', 'body'} or type(row['body']) is not dict:
        raise InvalidCheckpoint('Invalid fixture row.')
    cls = TYPES[row['kind']]
    data = row['body'].copy()
    if cls is Leg:
        data['deal'] = Deal(**data['deal'])
    if cls in (Notice, History):
        data['key'] = Key(**data['key'])
    if cls is Notice:
        data['deal_ids'] = tuple(_as_list(data['deal_ids']))
    if cls is History:
        data['deals'] = tuple(Deal(**d) for d in _as_list(data['deals']))
    return Event(row['at'], cls(**data))


def _reduce(seed: Seed, events: tuple[Event, ...]):
    replay = Ledger(seed)
    last = None
    for row in events:
        last = replay.observe(row)
    replay.view()  # Verify quantity conservation before publishing any bytes.
    return replay, last


def _read(path: Path, expected: Head) -> bytes:
    if (type(expected) is not Head or not whole(expected.revision, 0, MAX_RECORDS)
            or type(expected.digest) is not str or re.fullmatch(r'[0-9a-f]{64}', expected.digest) is None):
        raise InvalidCheckpoint('Independent journal head missing.')
    with path.open('rb') as handle:
        payload = handle.read(MAX_BYTES + 1)
    if len(payload) > MAX_BYTES or sha256(payload).hexdigest() != expected.digest:
        raise InvalidCheckpoint('Journal differs from the independent head.')
    return payload


def load(path: Path, seed: Seed, expected: Head):
    """Refuse before returning any book if the independent bytes or replay do not match."""
    try:
        payload = _read(path, expected)
        data = json.loads(payload.decode('ascii'), object_pairs_hook=unique_fields)
        if (type(data) is not dict or set(data) != {'format', 'seed', 'events'} or data['format'] != FORMAT
                or canonical_json(data['seed']) != canonical_json(asdict(seed))
                or len(_as_list(data['events'])) != expected.revision):
            raise InvalidCheckpoint('Wrong journal version, binding or length.')
        events = tuple(_event(row) for row in data['events'])
        if not all(_shape(e) for e in events) or encode(seed, events) != payload:
            raise InvalidCheckpoint('Noncanonical journal rows.')
        book, _ = _reduce(seed, events)
        return events, book
    except (OSError, ValueError, TypeError, AttributeError, KeyError, RecursionError) as exc:
        raise InvalidCheckpoint('Refused fixture journal.') from exc


def _scalar(value) -> bool:
    # No caller-owned mutable values in a journal prefix. Field-level checks live in the reducer.
    return type(value) in (int, float, str, bool, type(None))


def _scalars(record, *except_names) -> bool:
    return all(_scalar(getattr(record, f.name)) for f in fields(record) if f.name not in except_names)


def _shape(event: Event) -> bool:
    if type(event) is not Event or type(event.data) not in TAGS:
        return False
    d = event.data
    if type(d) is Leg:
        return _scalars(d, 'deal') and type(d.deal) is Deal and _scalars(d.deal)
    if type(d) is Notice:
        return (type(d.key) is Key and _scalars(d.key) and _scalars(d, 'key', 'deal_ids')
                and type(d.deal_ids) is tuple and len(d.deal_ids) <= MAX_STEPS and all(map(_scalar, d.deal_ids)))
    if type(d) is History:
        return (type(d.key) is Key and _scalars(d.key) and _scalars(d, 'key', 'deals')
                and type(d.deals) is tuple and len(d.deals) <= MAX_STEPS
                and all(type(row) is Deal and _scalars(row) for row in d.deals))
    return _scalars(d)


class Journal:
    """Single writer; append by validating replay and replacing one bounded scratch file."""

    def __init__(self, path, seed, events, ledger, head):
        self.path, self.seed, self.head = path, seed, head
        self._events, self._ledger = events, ledger
        self.fault = False

    @classmethod
    def create(cls, path: Path, seed: Seed):
        if path.exists():
            raise InvalidCheckpoint('Will not replace an existing fixture journal.')
        ledger, _ = _reduce(seed, ())
        payload = encode(seed, ())
        replace_scratch_file(path, payload)
        return cls(path, seed, (), ledger, Head(0, sha256(payload).hexdigest()))

    @classmethod
    def reopen(cls, path: Path, seed: Seed, expected: Head, at_s: int):
        events, ledger = load(path, seed, expected)
        fresh_process = cls(path, seed, events, ledger, expected)
        if fresh_process._append(Event(at_s, Cue('restart'))) != 'reopened_without_fresh_history':
            raise InvalidCheckpoint('Could not record fixture reopen.')
        return fresh_process

    @property
    def offers(self):
        return self._ledger.offers

    @property
    def legs(self):
        return self._ledger.legs

    @property
    def notice(self):
        return self._ledger.notice

    def view(self):
        return self._ledger.view(storage_fault=self.fault)

    def observe(self, event: Event) -> str:
        if not _shape(event) or (type(event.data) is Cue and event.data.name == 'restart'):
            return 'observation_refused'
        return self._append(event)

    def _append(self, event: Event) -> str:
        if self.fault:
            return 'checkpoint_unavailable'
        events = (*self._events, event)
        if len(events) > MAX_RECORDS:
            self.fault = True
            return 'journal_bound_reached'
        try:
            ledger, code = _reduce(self.seed, events)
            payload = encode(self.seed, events)
        except (ValueError, TypeError, RecursionError, AttributeError):
            # Malformed or backdated inputs never replace the last usable scratch checkpoint.
            return 'observation_refused'
        if len(payload) > MAX_BYTES:
            self.fault = True
            return 'journal_bound_reached'
        try:
            _read(self.path, self.head)  # Refuse sequential stale writers; not a concurrent lock.
            replace_scratch_file(self.path, payload)
        except (InvalidCheckpoint, OSError):
            self.fault = True
            return 'checkpoint_unavailable'
        self.head = Head(len(events), sha256(payload).hexdigest())
        self._events, self._ledger = events, ledger
        return code
