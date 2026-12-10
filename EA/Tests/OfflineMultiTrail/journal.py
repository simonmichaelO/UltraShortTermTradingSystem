"""Bounded two-residual trailing journal whose D-033 and D-034 prefixes stay read-only.

The anchor is inherited, never restated: both parent prefixes are re-read, the recorded D-034
proof history is replayed through the two-leg reducer, and the second residual is then proved on
the same synthetic second. Trailing suggestions are derived, so the stored rows are exactly the
supplied facts that follow. Replaying them regenerates every suggestion deterministically.
"""

from dataclasses import asdict, dataclass, replace
from hashlib import sha256
import json
from pathlib import Path

from EA.Tests.OfflineEntryHistory.journal import MAX_BYTES, _as_list, _read
from EA.Tests.OfflineEntryHistory.model import Cue, MAX_RECORDS
from EA.Tests.OfflineMultiTrail.book import MultiTrailBook, REOPENED
from EA.Tests.OfflineMultiTrail.pair import Pair, read_pair
from EA.Tests.OfflinePositionContinuity.book import Event as ContinuityEvent, WholeRead
from EA.Tests.OfflinePositionContinuity.cases import whole_read
from EA.Tests.OfflinePositionContinuity.journal import continuity_row
from EA.Tests.OfflineRecoveryLab.recovery_ledger import (
    Head, InvalidCheckpoint, canonical_json, replace_scratch_file, unique_fields,
)
from EA.Tests.OfflineStopRecovery.book import Event, StopRead, read_origin
from EA.Tests.OfflineStopRecovery.journal import (
    SHARED, TAGS, Source as StopSource, decode as decode_stop, load as load_stop, shape,
)
from EA.Tests.OfflineTrailingStop.journal import Source, _row
from EA.Tests.OfflineTrailingStop.policy import TrailPolicy

FORMAT = 'tickframe-fixture-multi-trail-v1'
SECOND_PROOF = ('known_stop_verified', 'account_read_joined')


def consolidated(book: MultiTrailBook, revision: int, at_s: int) -> WholeRead:
    """A whole-account read naming BOTH confirmed stops; anything less is refused."""
    base = whole_read(revision, at_s)
    return replace(base, tickets=tuple(replace(t, stop_points=st.confirmed)
                                      for t, st in zip(base.tickets, book.legs)))


def proof_rows(pair: Pair, at_s: int) -> tuple[Event, ...]:
    """Prove the second residual and re-join the consolidated account on the inherited second."""
    second = pair.legs[1]
    return (Event(at_s, StopRead(second.key, 1, at_s, True, second.open_e6, second.original_stop, 0)),)


def _anchor(source: Source, policy: TrailPolicy):
    """Read both parent prefixes and require a complete, current anchor. Fails closed on any drift."""
    origin = read_origin(source.stop.path, source.stop.seed, source.stop.head)
    stop_events, stop_book = load_stop(source.stop_path, origin, source.stop_head)
    inherited = stop_book.review()
    if not (inherited['stop_fresh'] and inherited['account_fresh'] and inherited['equity_fresh']
            and inherited['pending'] is None):
        raise InvalidCheckpoint('D-037 requires the complete, current D-034 stop anchor.')
    if not stop_events:
        raise InvalidCheckpoint('The inherited stop prefix is empty.')
    return read_pair(source.stop.path, source.stop.seed, source.stop.head), stop_events


def _seal(pair: Pair, stop_events, policy: TrailPolicy) -> MultiTrailBook:
    """Replay the inherited prefix, prove the second residual, re-join the account, then seal."""
    book = MultiTrailBook(pair, policy)
    for event in stop_events:
        book.observe(event)
    at = stop_events[-1].at_s
    rows = (*proof_rows(pair, at), Event(at, consolidated(book, 3, at)))
    for event, want in zip(rows, SECOND_PROOF, strict=True):
        if book.observe(event) != want:
            raise InvalidCheckpoint('The second residual could not be proved on the inherited anchor.')
    book.seal()
    return book


def encode(source: Source, events):
    return canonical_json({
        'format': FORMAT,
        'position_head': asdict(source.stop.head),
        'stop_head': asdict(source.stop_head),
        'events': [_row(event) for event in events],
    })


def replay(pair: Pair, stop_events, events, policy: TrailPolicy):
    book = _seal(pair, stop_events, policy)
    code = None
    for event in events:
        code = book.observe(event)
    book.review()
    return book, code


def load(path, source: Source, pair: Pair, stop_events, head: Head, policy: TrailPolicy):
    try:
        raw = _read(path, head)
        parsed = json.loads(raw.decode('ascii'), object_pairs_hook=unique_fields)
        if (type(parsed) is not dict or set(parsed) != {'format', 'position_head', 'stop_head', 'events'}
                or parsed['format'] != FORMAT
                or len(_as_list(parsed['events'])) != head.revision):
            raise InvalidCheckpoint('Wrong multi-trail source heads or event count.')
        events = tuple(decode_stop(row) for row in parsed['events'])
        if not all(shape(event) for event in events) or encode(source, events) != raw:
            raise InvalidCheckpoint('Multi-trail journal is not canonical.')
        book, _ = replay(pair, stop_events, events, policy)
        return events, book
    except (ValueError, TypeError, OSError, KeyError, AttributeError, RecursionError) as exc:
        raise InvalidCheckpoint('Whole multi-trail journal refused.') from exc


class MultiTrailJournal:
    """Publish only a complete replay, and stop if either independent parent prefix changes."""

    def __init__(self, path, source, head, events, book, policy):
        self.path, self.source, self.head, self.policy = path, source, head, policy
        self._events, self._book = events, book
        self.fault = False

    @classmethod
    def create(cls, path: Path, source: Source, policy: TrailPolicy = TrailPolicy()):
        if path.exists():
            raise InvalidCheckpoint('Use a new multi-position trailing journal.')
        if type(policy) is not TrailPolicy:
            raise InvalidCheckpoint('Multi-position trailing needs one fixed policy.')
        pair, stop_events = _anchor(source, policy)
        book = _seal(pair, stop_events, policy)   # Refuse to publish an anchor that cannot be sealed.
        raw = encode(source, ())
        replace_scratch_file(path, raw)
        return cls(path, source, Head(0, sha256(raw).hexdigest()), (), book, policy)

    @classmethod
    def reopen(cls, path: Path, source: Source, head: Head, at_s: int, policy: TrailPolicy = TrailPolicy()):
        pair, stop_events = _anchor(source, policy)
        events, book = load(path, source, pair, stop_events, head, policy)
        journal = cls(path, source, head, events, book, policy)
        if journal._append(Event(at_s, Cue('restart'))) != REOPENED:
            raise InvalidCheckpoint('Could not reopen both source heads and the multi-trail journal.')
        return journal

    def review(self, **options):
        return self._book.review(fault=self.fault, **options)

    def observe(self, event):
        if not shape(event) or (type(event.data) is Cue and event.data.name == 'restart'):
            return 'pair_observation_refused'
        return self._append(event)

    def _append(self, event):
        if self.fault:
            return 'pair_checkpoint_unavailable'
        events = (*self._events, event)
        if len(events) > MAX_RECORDS:
            self.fault = True
            return 'pair_journal_bound'
        try:
            pair, stop_events = _anchor(self.source, self.policy)
        except (OSError, InvalidCheckpoint):
            self.fault = True
            return 'pair_checkpoint_unavailable'
        try:
            book, code = replay(pair, stop_events, events, self.policy)
            raw = encode(self.source, events)
        except (ValueError, TypeError, KeyError, AttributeError, RecursionError, InvalidCheckpoint):
            return 'pair_observation_refused'
        if len(raw) > MAX_BYTES:
            self.fault = True
            return 'pair_journal_bound'
        try:
            _read(self.source.stop.path, self.source.stop.head)  # D-033 position prefix.
            _read(self.source.stop_path, self.source.stop_head)  # D-034 stop prefix.
            _read(self.path, self.head)  # Sequential stale-writer check; not a lock.
            replace_scratch_file(self.path, raw)  # Both source prefixes remain read-only.
        except (OSError, InvalidCheckpoint):
            self.fault = True
            return 'pair_checkpoint_unavailable'
        self._events, self._book = events, book
        self.head = Head(len(events), sha256(raw).hexdigest())
        return code
