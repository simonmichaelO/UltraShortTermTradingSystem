"""One bounded fixture prefix for entries, close and account evidence; no live or native storage."""

from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path

from EA.Tests.OfflineEntryHistory.journal import MAX_BYTES, _as_list, _read, _scalar, _scalars
from EA.Tests.OfflineEntryHistory.model import Cue, Key, MAX_RECORDS
from EA.Tests.OfflineExecutionLab.lifecycle import MAX_STEPS, Quote
from EA.Tests.OfflinePairedOrders.book import Mark, Observation, OnOrder
from EA.Tests.OfflinePairedOrders.journal import decode as pair_decode, event_row, shape as pair_shape
from EA.Tests.OfflinePartialClose.close_ledger import CloseProof, Deal, MAX_DEALS
from EA.Tests.OfflinePositionContinuity.book import CloseFacts, CloseObserved, ContinuityBook, Event, TicketFacts, WholeRead
from EA.Tests.OfflineRecoveryLab.recovery_ledger import Head, InvalidCheckpoint, canonical_json, replace_scratch_file, unique_fields
from EA.Tests.OfflineWorkbench.portfolio_case import CANDIDATE, RiskRow

FORMAT = 'tickframe-fixture-position-continuity-v1'
PAIR_TYPES = (Cue, Quote, OnOrder, Mark)
EXTRA = {CloseObserved: 'close-observed', CloseProof: 'close-proof', WholeRead: 'residual-read'}
REOPENED = 'continuity_reopened_without_fresh_proof'


def _ids(value, cap):
    return type(value) is tuple and len(value) <= cap and all(map(_scalar, value))


def shape(e):
    if type(e) is not Event or not _scalar(e.at_s):
        return False
    d = e.data
    if type(d) in PAIR_TYPES:
        return pair_shape(Observation(e.at_s, d))
    if type(d) is CloseObserved:
        return type(d.key) is Key and _scalars(d.key) and _scalars(d, 'key')
    if type(d) is CloseProof:
        return (_scalars(d, 'deals') and type(d.deals) is tuple and len(d.deals) <= MAX_DEALS
                and all(type(v) is Deal and _scalars(v) for v in d.deals))
    if type(d) is WholeRead:
        return (_scalars(d, 'tickets', 'carry', 'close') and type(d.tickets) is tuple and len(d.tickets) <= 2
                and all(type(v) is TicketFacts and type(v.key) is Key and _scalars(v.key)
                        and _scalars(v, 'key', 'entry_deals') and _ids(v.entry_deals, MAX_STEPS) for v in d.tickets)
                and type(d.carry) is tuple and len(d.carry) <= 3 and all(type(v) is RiskRow and _scalars(v) for v in d.carry)
                and (d.close is None or (type(d.close) is CloseFacts and _scalars(d.close, 'exit_deals')
                                         and _ids(d.close.exit_deals, MAX_DEALS))))
    return False


def continuity_row(e):
    return (event_row(Observation(e.at_s, e.data)) if type(e.data) in PAIR_TYPES else
            dict(at=e.at_s, kind=EXTRA[type(e.data)], body=asdict(e.data)))


def encode(seed, events):
    return canonical_json(dict(format=FORMAT, seed=asdict(seed), events=[continuity_row(e) for e in events]))


def decode(row):
    if type(row) is not dict or set(row) != {'at', 'kind', 'body'} or type(row['body']) is not dict:
        raise InvalidCheckpoint('Invalid continuity journal row.')
    kind, at, body = row['kind'], row['at'], row['body']
    if kind == 'close-observed':
        return Event(at, CloseObserved(**{**body, 'key': Key(**body['key'])}))
    if kind == 'close-proof':
        return Event(at, CloseProof(**{**body, 'deals': tuple(Deal(**v) for v in _as_list(body['deals']))}))
    if kind == 'residual-read':
        close = body['close']
        if close is not None:
            close = CloseFacts(**{**close, 'exit_deals': tuple(_as_list(close['exit_deals']))})
        tickets = tuple(TicketFacts(**{**v, 'key': Key(**v['key']), 'entry_deals': tuple(_as_list(v['entry_deals']))})
                        for v in _as_list(body['tickets']))
        return Event(at, WholeRead(**{**body, 'tickets': tickets, 'close': close,
                                      'carry': tuple(RiskRow(**v) for v in _as_list(body['carry']))}))
    return Event(at, pair_decode(row).data)


def replay(seed, events):
    book, code = ContinuityBook(seed), None
    for event in events:
        code = book.observe(event)
    book.review(CANDIDATE)  # Check both quantity partitions, close and account cash conservation.
    return book, code


def load(path, seed, head):
    try:
        payload = _read(path, head)
        parsed = json.loads(payload.decode('ascii'), object_pairs_hook=unique_fields)
        if (type(parsed) is not dict or set(parsed) != {'format', 'seed', 'events'} or parsed['format'] != FORMAT
                or canonical_json(parsed['seed']) != canonical_json(asdict(seed))
                or len(_as_list(parsed['events'])) != head.revision):
            raise InvalidCheckpoint('Wrong continuity scope or head.')
        events = tuple(decode(row) for row in parsed['events'])
        if not all(shape(event) for event in events) or encode(seed, events) != payload:
            raise InvalidCheckpoint('Continuity journal is not canonical.')
        book, _ = replay(seed, events)
        return events, book
    except (ValueError, TypeError, OSError, KeyError, AttributeError, RecursionError) as exc:
        raise InvalidCheckpoint('Whole continuity journal refused.') from exc


class ContinuityJournal:
    """Rebuild before replacing one scratch file; never expose a half-booked close."""

    def __init__(self, path, seed, head, events, book):
        self.path, self.seed, self.head = path, seed, head
        self._events, self._book = events, book
        self.fault = False

    @classmethod
    def create(cls, path: Path, seed):
        if path.exists():
            raise InvalidCheckpoint('Use a new continuity journal.')
        book, _ = replay(seed, ())
        payload = encode(seed, ())
        replace_scratch_file(path, payload)
        return cls(path, seed, Head(0, sha256(payload).hexdigest()), (), book)

    @classmethod
    def reopen(cls, path: Path, seed, head: Head, at_s: int):
        events, book = load(path, seed, head)
        journal = cls(path, seed, head, events, book)
        if journal._append(Event(at_s, Cue('restart'))) != REOPENED:
            raise InvalidCheckpoint('Could not reopen the complete entry and close fixture.')
        return journal

    def review(self, candidate):
        return self._book.review(candidate, fault=self.fault)

    def observe(self, event):
        if not shape(event) or (type(event.data) is Cue and event.data.name == 'restart'):
            return 'continuity_observation_refused'
        return self._append(event)

    def _append(self, event):
        if self.fault:
            return 'continuity_checkpoint_unavailable'
        events = (*self._events, event)
        if len(events) > MAX_RECORDS:
            self.fault = True
            return 'continuity_journal_bound'
        try:
            book, code = replay(self.seed, events)
            payload = encode(self.seed, events)
        except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
            return 'continuity_observation_refused'
        if len(payload) > MAX_BYTES:
            self.fault = True
            return 'continuity_journal_bound'
        try:
            _read(self.path, self.head)  # Detect sequential stale writers, not a lock.
            replace_scratch_file(self.path, payload)
        except (OSError, InvalidCheckpoint):
            self.fault = True
            return 'continuity_checkpoint_unavailable'
        self.head = Head(len(events), sha256(payload).hexdigest())
        self._events, self._book = events, book
        return code
