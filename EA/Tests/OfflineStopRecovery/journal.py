"""Store one bounded stop-evidence prefix, linked to a closed and unchanged position journal."""

from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from pathlib import Path

from EA.Tests.OfflineEntryHistory.journal import MAX_BYTES, _as_list, _read, _scalar, _scalars
from EA.Tests.OfflineEntryHistory.model import Cue, Key, MAX_RECORDS
from EA.Tests.OfflinePairedOrders.book import Mark, PairSeed
from EA.Tests.OfflinePositionContinuity.book import Event as ContinuityEvent, WholeRead
from EA.Tests.OfflinePositionContinuity.journal import continuity_row, decode as decode_positions, shape as shape_positions
from EA.Tests.OfflineRecoveryLab.recovery_ledger import Head, InvalidCheckpoint, canonical_json, replace_scratch_file, unique_fields
from EA.Tests.OfflineStopRecovery.book import Event, Market, Proposal, Receipt, StopBook, StopRead, read_origin

FORMAT = 'tickframe-fixture-stop-recovery-v1'
REOPENED = 'reopened_with_historical_stop'
SHARED = (Cue, Mark, WholeRead)
TAGS = {Market: 'market', Proposal: 'proposal', Receipt: 'receipt', StopRead: 'position-stop'}
TYPES = {v: k for k, v in TAGS.items()}


@dataclass(frozen=True, slots=True)
class Source:
    path: Path
    seed: PairSeed
    head: Head


def shape(e):
    if type(e) is not Event or not _scalar(e.at_s):
        return False
    d = e.data
    if type(d) in SHARED:
        return shape_positions(ContinuityEvent(e.at_s, d))
    if type(d) is Market:
        return _scalars(d)
    return type(d) in TAGS and type(d.key) is Key and _scalars(d, 'key') and _scalars(d.key)


def encode(origin, events):
    return canonical_json(dict(format=FORMAT, source=asdict(origin.head), events=[
        continuity_row(ContinuityEvent(e.at_s, e.data)) if type(e.data) in SHARED else
        dict(at=e.at_s, kind=TAGS[type(e.data)], body=asdict(e.data)) for e in events]))


def decode(row):
    if type(row) is not dict or set(row) != {'at', 'kind', 'body'} or type(row['body']) is not dict:
        raise InvalidCheckpoint('Invalid stop fixture row.')
    cls, body = TYPES.get(row['kind']), row['body']
    if cls is None:
        return Event(row['at'], decode_positions(row).data)
    if cls is not Market:
        body = {**body, 'key': Key(**body['key'])}
    return Event(row['at'], cls(**body))


def replay(origin, events):
    book, code = StopBook(origin), None
    for event in events:
        code = book.observe(event)
    book.review()
    return book, code


def load(path, origin, head):
    try:
        raw = _read(path, head)
        data = json.loads(raw.decode('ascii'), object_pairs_hook=unique_fields)
        if (type(data) is not dict or set(data) != {'format', 'source', 'events'} or data['format'] != FORMAT
                or canonical_json(data['source']) != canonical_json(asdict(origin.head))
                or len(_as_list(data['events'])) != head.revision):
            raise InvalidCheckpoint('Stop fixture has the wrong source or count.')
        events = tuple(decode(row) for row in data['events'])
        if not all(shape(e) for e in events) or encode(origin, events) != raw:
            raise InvalidCheckpoint('Stop fixture rows are not canonical.')
        book, _ = replay(origin, events)
        return events, book
    except (ValueError, TypeError, KeyError, OSError, AttributeError, RecursionError) as exc:
        raise InvalidCheckpoint('Whole stop fixture refused.') from exc


class StopJournal:
    def __init__(self, path, source, origin, head, events, book):
        self.path, self.source, self.origin, self.head = path, source, origin, head
        self._events, self._book = events, book
        self.fault = False

    @classmethod
    def create(cls, path, source: Source):
        if path.exists():
            raise InvalidCheckpoint('Use a new stop fixture journal.')
        origin = read_origin(source.path, source.seed, source.head)
        book, _ = replay(origin, ())
        raw = encode(origin, ())
        replace_scratch_file(path, raw)
        return cls(path, source, origin, Head(0, sha256(raw).hexdigest()), (), book)

    @classmethod
    def reopen(cls, path, source: Source, head: Head, at_s):
        origin = read_origin(source.path, source.seed, source.head)
        events, book = load(path, origin, head)
        j = cls(path, source, origin, head, events, book)
        if j._append(Event(at_s, Cue('restart'))) != REOPENED:
            raise InvalidCheckpoint('Could not reopen the stop fixture.')
        return j

    def review(self, **options):
        return self._book.review(fault=self.fault, **options)

    def observe(self, event):
        if not shape(event) or (type(event.data) is Cue and event.data.name == 'restart'):
            return 'stop_observation_refused'
        return self._append(event)

    def _append(self, event):
        if self.fault:
            return 'stop_checkpoint_unavailable'
        events = (*self._events, event)
        if len(events) > MAX_RECORDS:
            self.fault = True
            return 'stop_journal_bound'
        try:
            book, code = replay(self.origin, events)
            raw = encode(self.origin, events)
        except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
            return 'stop_observation_refused'
        if len(raw) > MAX_BYTES:
            self.fault = True
            return 'stop_journal_bound'
        try:
            _read(self.source.path, self.source.head)
            _read(self.path, self.head)  # Sequential stale-writer check; not a lock or two-file transaction.
            replace_scratch_file(self.path, raw)  # The position prefix is never written by this fixture.
        except (OSError, InvalidCheckpoint):
            self.fault = True
            return 'stop_checkpoint_unavailable'
        self._events, self._book, self.head = events, book, Head(len(events), sha256(raw).hexdigest())
        return code
