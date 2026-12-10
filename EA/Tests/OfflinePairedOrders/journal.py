"""One replaceable scratch journal for BOTH orders, never a terminal data file."""

from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path

from EA.Tests.OfflineEntryHistory.journal import (
    MAX_BYTES, TAGS, _as_list, _event, _read, _scalar, _scalars, _shape as order_shape,
)
from EA.Tests.OfflineEntryHistory.model import Cue, Event, Key, MAX_RECORDS
from EA.Tests.OfflineExecutionLab.lifecycle import MAX_STEPS, Quote
from EA.Tests.OfflinePairedOrders.book import AccountRead, Mark, Observation, OnOrder, OrderFacts, PairBook, PairSeed
from EA.Tests.OfflineRecoveryLab.recovery_ledger import Head, InvalidCheckpoint, canonical_json, replace_scratch_file, unique_fields
from EA.Tests.OfflineWorkbench.portfolio_case import RiskRow

FORMAT = 'tickframe-fixture-paired-orders-v1'
ACCOUNT_TAGS = {Cue: 'cue', Quote: 'quote', Mark: 'mark', AccountRead: 'read', OnOrder: 'routed'}


def shape(event):
    if type(event) is not Observation or type(event.data) not in ACCOUNT_TAGS:
        return False
    d = event.data
    if type(d) is OnOrder:
        return type(d.key) is Key and _scalars(d.key) and order_shape(Event(event.at_s, d.data))
    if type(d) is AccountRead:
        return (_scalars(d, 'orders', 'carry') and type(d.orders) is tuple and len(d.orders) <= 2
                and type(d.carry) is tuple and len(d.carry) <= 3
                and all(type(r) is RiskRow and _scalars(r) for r in d.carry)
                and all(type(r) is OrderFacts and type(r.key) is Key and _scalars(r.key)
                        and _scalars(r, 'key', 'deal_ids') and type(r.deal_ids) is tuple
                        and len(r.deal_ids) <= MAX_STEPS and all(map(_scalar, r.deal_ids)) for r in d.orders))
    return _scalars(d)


def event_row(event: Observation) -> dict:
    data = event.data
    body = (dict(key=asdict(data.key), inner=TAGS[type(data.data)], order=asdict(data.data))
            if type(data) is OnOrder else asdict(data))
    return dict(at=event.at_s, kind=ACCOUNT_TAGS[type(data)], body=body)


def encode(seed: PairSeed, events: tuple[Observation, ...]) -> bytes:
    return canonical_json(dict(format=FORMAT, seed=asdict(seed), events=[event_row(e) for e in events]))


def decode(row) -> Observation:
    if type(row) is not dict or set(row) != {'at', 'kind', 'body'} or type(row['body']) is not dict:
        raise InvalidCheckpoint('Invalid paired row.')
    kind, at, body = row['kind'], row['at'], row['body']
    if kind == 'routed' and set(body) == {'key', 'inner', 'order'}:
        evidence = _event(dict(at=at, kind=body['inner'], body=body['order'])).data
        return Observation(at, OnOrder(Key(**body['key']), evidence))
    if kind == 'read':
        data = body.copy()
        data['orders'] = tuple(OrderFacts(**{**r, 'key': Key(**r['key']), 'deal_ids': tuple(_as_list(r['deal_ids']))})
                               for r in _as_list(body['orders']))
        data['carry'] = tuple(RiskRow(**r) for r in _as_list(body['carry']))
        return Observation(at, AccountRead(**data))
    return Observation(at, {'cue': Cue, 'quote': Quote, 'mark': Mark}[kind](**body))


def reduce_book(seed, events):
    book = PairBook(seed)
    code = None
    for e in events:
        code = book.observe(e)
    book.rows_for_check()  # Also verify both quantity conservation invariants before publishing.
    return book, code


def load(path: Path, seed: PairSeed, head: Head):
    try:
        payload = _read(path, head)
        parsed = json.loads(payload.decode('ascii'), object_pairs_hook=unique_fields)
        if (type(parsed) is not dict or set(parsed) != {'format', 'seed', 'events'} or parsed['format'] != FORMAT
                or canonical_json(parsed['seed']) != canonical_json(asdict(seed))
                or len(_as_list(parsed['events'])) != head.revision):
            raise InvalidCheckpoint('Wrong paired journal version, owner, or count.')
        items = tuple(decode(row) for row in parsed['events'])
        if not all(shape(e) for e in items) or encode(seed, items) != payload:
            raise InvalidCheckpoint('Invalid or noncanonical paired rows.')
        book, _ = reduce_book(seed, items)
        return items, book
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError) as exc:
        raise InvalidCheckpoint('Refused whole paired journal.') from exc


class PairJournal:
    """Commit both ledgers and the evidence cursor together in one single-writer prefix."""

    def __init__(self, path, seed, head, events, book):
        self.path, self.seed, self.head = path, seed, head
        self._events, self._book = events, book
        self.fault = False

    @classmethod
    def create(cls, path: Path, seed: PairSeed):
        if path.exists():
            raise InvalidCheckpoint('Fixture journal already exists.')
        book, _ = reduce_book(seed, ())
        payload = encode(seed, ())
        replace_scratch_file(path, payload)
        return cls(path, seed, Head(0, sha256(payload).hexdigest()), (), book)

    @classmethod
    def reopen(cls, path: Path, seed: PairSeed, head: Head, at_s: int):
        events, book = load(path, seed, head)
        session = cls(path, seed, head, events, book)
        if session._append(Observation(at_s, Cue('restart'))) != 'pair_reopened_without_fresh_proof':
            raise InvalidCheckpoint('Could not record a complete paired reopen.')
        return session

    def review(self, candidate):
        return self._book.review(candidate, storage_fault=self.fault)

    def rows_for_check(self):
        return self._book.rows_for_check()

    def observe(self, event):
        if not shape(event) or (type(event.data) is Cue and event.data.name == 'restart'):
            return 'paired_observation_refused'
        return self._append(event)

    def _append(self, event):
        if self.fault:
            return 'pair_checkpoint_unavailable'
        events = (*self._events, event)
        if len(events) > MAX_RECORDS:
            self.fault = True
            return 'pair_journal_bound'
        try:
            book, code = reduce_book(self.seed, events)
            payload = encode(self.seed, events)
        except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
            return 'paired_observation_refused'
        if len(payload) > MAX_BYTES:
            self.fault = True
            return 'pair_journal_bound'
        try:
            _read(self.path, self.head)  # Sequential stale-writer guard, not a multi-writer lock.
            replace_scratch_file(self.path, payload)
        except (InvalidCheckpoint, OSError):
            self.fault = True
            return 'pair_checkpoint_unavailable'
        self.head = Head(len(events), sha256(payload).hexdigest())
        self._events, self._book = events, book
        return code
