"""Bounded trailing journal whose D-033 and D-034 source prefixes stay read-only.

Trail proposals are derived, so the stored rows are exactly the supplied facts: quotes, position
stop reads, receipts, whole-account reads, equity marks and clock/restart cues. Replaying them
regenerates every suggestion deterministically.
"""

from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from pathlib import Path

from EA.Tests.OfflineEntryHistory.journal import MAX_BYTES, _as_list, _read
from EA.Tests.OfflineEntryHistory.model import Cue, MAX_RECORDS
from EA.Tests.OfflinePositionContinuity.book import Event as ContinuityEvent
from EA.Tests.OfflinePositionContinuity.journal import continuity_row
from EA.Tests.OfflineRecoveryLab.recovery_ledger import (
    Head, InvalidCheckpoint, canonical_json, replace_scratch_file, unique_fields,
)
from EA.Tests.OfflineStopRecovery.book import Event, read_origin
from EA.Tests.OfflineStopRecovery.journal import (
    SHARED, TAGS, Source as StopSource, decode as decode_stop, load as load_stop, shape,
)
from EA.Tests.OfflineTrailingStop.book import REOPENED, TrailBook
from EA.Tests.OfflineTrailingStop.policy import TrailPolicy

FORMAT = 'tickframe-fixture-trailing-stop-v1'


@dataclass(frozen=True, slots=True)
class Source:
    """Exact D-034 stop prefix plus its independently checked D-033 position source."""
    stop: StopSource
    stop_path: Path
    stop_head: Head


def _anchor(source: Source, policy: TrailPolicy):
    origin = read_origin(source.stop.path, source.stop.seed, source.stop.head)
    events, stop_book = load_stop(source.stop_path, origin, source.stop_head)
    view = stop_book.review()
    if not (view['stop_fresh'] and view['account_fresh'] and view['equity_fresh'] and view['pending'] is None):
        raise InvalidCheckpoint('D-036 requires the complete, current D-034 stop anchor.')
    return origin, events


def _row(event: Event):
    if type(event.data) in SHARED:
        return continuity_row(ContinuityEvent(event.at_s, event.data))
    if type(event.data) in TAGS:
        return dict(at=event.at_s, kind=TAGS[type(event.data)], body=asdict(event.data))
    raise InvalidCheckpoint('Unsupported trailing row.')


def encode(source: Source, events):
    return canonical_json({
        'format': FORMAT,
        'position_head': asdict(source.stop.head),
        'stop_head': asdict(source.stop_head),
        'events': [_row(event) for event in events],
    })


def replay(origin, stop_events, events, policy):
    book = TrailBook(origin, stop_events, policy)
    code = None
    for event in events:
        code = book.observe(event)
    book.review()
    return book, code


def load(path, source: Source, origin, stop_events, head: Head, policy: TrailPolicy):
    try:
        raw = _read(path, head)
        parsed = json.loads(raw.decode('ascii'), object_pairs_hook=unique_fields)
        if (type(parsed) is not dict or set(parsed) != {'format', 'position_head', 'stop_head', 'events'}
                or parsed['format'] != FORMAT
                or canonical_json(parsed['position_head']) != canonical_json(asdict(source.stop.head))
                or canonical_json(parsed['stop_head']) != canonical_json(asdict(source.stop_head))
                or len(_as_list(parsed['events'])) != head.revision):
            raise InvalidCheckpoint('Wrong trailing source heads or event count.')
        events = tuple(decode_stop(row) for row in parsed['events'])
        if not all(shape(event) for event in events) or encode(source, events) != raw:
            raise InvalidCheckpoint('Trailing journal is not canonical.')
        book, _ = replay(origin, stop_events, events, policy)
        return events, book
    except (ValueError, TypeError, OSError, KeyError, AttributeError, RecursionError) as exc:
        raise InvalidCheckpoint('Whole trailing journal refused.') from exc


class TrailJournal:
    """Publish only a complete replay and stop if either independent parent prefix changes."""

    def __init__(self, path, source, head, events, book, policy):
        self.path, self.source, self.head, self.policy = path, source, head, policy
        self._events, self._book = events, book
        self.fault = False

    @classmethod
    def create(cls, path: Path, source: Source, policy: TrailPolicy = TrailPolicy()):
        if path.exists():
            raise InvalidCheckpoint('Use a new trailing journal.')
        if type(policy) is not TrailPolicy:
            raise InvalidCheckpoint('Trailing needs one fixed policy.')
        origin, stop_events = _anchor(source, policy)
        book, _ = replay(origin, stop_events, (), policy)
        raw = encode(source, ())
        replace_scratch_file(path, raw)
        return cls(path, source, Head(0, sha256(raw).hexdigest()), (), book, policy)

    @classmethod
    def reopen(cls, path: Path, source: Source, head: Head, at_s: int, policy: TrailPolicy = TrailPolicy()):
        origin, stop_events = _anchor(source, policy)
        events, book = load(path, source, origin, stop_events, head, policy)
        journal = cls(path, source, head, events, book, policy)
        if journal._append(Event(at_s, Cue('restart'))) != REOPENED:
            raise InvalidCheckpoint('Could not reopen both source heads and the trailing journal.')
        return journal

    def review(self, **options):
        return self._book.review(fault=self.fault, **options)

    def observe(self, event):
        if not shape(event) or (type(event.data) is Cue and event.data.name == 'restart'):
            return 'trail_observation_refused'
        return self._append(event)

    def _append(self, event):
        if self.fault:
            return 'trail_checkpoint_unavailable'
        events = (*self._events, event)
        if len(events) > MAX_RECORDS:
            self.fault = True
            return 'trail_journal_bound'
        try:
            origin, stop_events = _anchor(self.source, self.policy)
        except (OSError, InvalidCheckpoint):
            self.fault = True
            return 'trail_checkpoint_unavailable'
        try:
            book, code = replay(origin, stop_events, events, self.policy)
            raw = encode(self.source, events)
        except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
            return 'trail_observation_refused'
        if len(raw) > MAX_BYTES:
            self.fault = True
            return 'trail_journal_bound'
        try:
            _read(self.source.stop.path, self.source.stop.head)  # D-033 position prefix.
            _read(self.source.stop_path, self.source.stop_head)  # D-034 stop prefix.
            _read(self.path, self.head)  # Sequential stale-writer check; not a lock.
            replace_scratch_file(self.path, raw)  # Both source prefixes remain read-only.
        except (OSError, InvalidCheckpoint):
            self.fault = True
            return 'trail_checkpoint_unavailable'
        self._events, self._book = events, book
        self.head = Head(len(events), sha256(raw).hexdigest())
        return code
