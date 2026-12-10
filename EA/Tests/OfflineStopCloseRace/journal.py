"""Bounded second-level journal whose D-033 and D-034 source prefixes stay read-only."""

from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from pathlib import Path

from EA.Tests.OfflineEntryHistory.journal import MAX_BYTES, _as_list, _read
from EA.Tests.OfflineEntryHistory.model import Cue, Key, MAX_RECORDS
from EA.Tests.OfflinePairedOrders.book import Mark
from EA.Tests.OfflinePositionContinuity.book import CloseFacts, CloseObserved, Event as ContinuityEvent, TicketFacts
from EA.Tests.OfflinePositionContinuity.journal import decode as decode_positions, continuity_row, shape as shape_positions
from EA.Tests.OfflinePartialClose.close_ledger import CloseProof, Deal
from EA.Tests.OfflineRecoveryLab.recovery_ledger import Head, InvalidCheckpoint, canonical_json, replace_scratch_file, unique_fields
from EA.Tests.OfflineStopRecovery.book import Event as StopEvent, Market, Proposal, Receipt, StopRead, read_origin
from EA.Tests.OfflineStopRecovery.journal import Source as StopSource, decode as decode_stop, load as load_stop
from EA.Tests.OfflineStopCloseRace.book import AccountRead, Event, StopCloseBook, shape

FORMAT = 'tickframe-fixture-stop-close-race-v1'
REOPENED = 'race_reopened_without_fresh_proof'
STOP_TAGS = {Market: 'market', Proposal: 'proposal', Receipt: 'receipt', StopRead: 'position-stop'}
STOP_TYPES = {value: key for key, value in STOP_TAGS.items()}


@dataclass(frozen=True, slots=True)
class Source:
    """Exact D-034 stop prefix plus its independently checked D-033 position source."""
    stop: StopSource
    stop_path: Path
    stop_head: Head


def _anchor(source: Source):
    origin = read_origin(source.stop.path, source.stop.seed, source.stop.head)
    events, stop_book = load_stop(source.stop_path, origin, source.stop_head)
    view = stop_book.review()
    if not (view['stop_fresh'] and view['account_fresh'] and view['equity_fresh'] and view['pending'] is None):
        raise InvalidCheckpoint('D-035 requires the complete, current D-034 stop anchor.')
    return origin, events, source.stop.seed.starting_cash_cents


def _continuity_event(event):
    return ContinuityEvent(event.at_s, event.data)


def _row(event: Event):
    data = event.data
    if type(data) in (Cue, Mark):
        return continuity_row(_continuity_event(event))
    if type(data) in STOP_TAGS:
        return dict(at=event.at_s, kind=STOP_TAGS[type(data)], body=asdict(data))
    if type(data) is CloseObserved:
        return dict(at=event.at_s, kind='close-observed', body=asdict(data))
    if type(data) is CloseProof:
        return dict(at=event.at_s, kind='close-proof', body=asdict(data))
    if type(data) is AccountRead:
        return dict(at=event.at_s, kind='whole-account', body=asdict(data))
    raise InvalidCheckpoint('Unsupported stop-close race row.')


def _decode(row):
    if type(row) is not dict or set(row) != {'at', 'kind', 'body'} or type(row['body']) is not dict:
        raise InvalidCheckpoint('Invalid stop-close race row.')
    kind, at, body = row['kind'], row['at'], row['body']
    if kind in ('cue', 'mark'):
        return Event(at, decode_positions(row).data)
    if kind in STOP_TYPES:
        return Event(at, decode_stop(row).data)
    if kind == 'close-observed':
        return Event(at, CloseObserved(**{**body, 'key': Key(**body['key'])}))
    if kind == 'close-proof':
        if type(body.get('deals')) is not list:
            raise InvalidCheckpoint('Invalid close deal list.')
        return Event(at, CloseProof(**{**body, 'deals': tuple(Deal(**v) for v in _as_list(body['deals']))}))
    if kind == 'whole-account':
        if any(type(body.get(key)) is not list for key in ('tickets', 'closes', 'carry')):
            raise InvalidCheckpoint('Invalid whole-account rows.')
        tickets = tuple(TicketFacts(**{**v, 'key': Key(**v['key']), 'entry_deals': tuple(_as_list(v['entry_deals']))})
                        for v in _as_list(body['tickets']))
        closes = tuple(CloseFacts(**{**v, 'exit_deals': tuple(_as_list(v['exit_deals']))})
                       for v in _as_list(body['closes']))
        from EA.Tests.OfflineWorkbench.portfolio_case import RiskRow
        return Event(at, AccountRead(**{**body, 'tickets': tickets, 'closes': closes,
                                        'carry': tuple(RiskRow(**v) for v in _as_list(body['carry']))}))
    raise InvalidCheckpoint('Unknown stop-close race row kind.')


def encode(source: Source, events):
    return canonical_json({
        'format': FORMAT,
        'position_head': asdict(source.stop.head),
        'stop_head': asdict(source.stop_head),
        'events': [_row(event) for event in events],
    })


def replay(source: Source, origin, stop_events, starting_cash, events):
    book = StopCloseBook(origin, stop_events, starting_cash)
    code = None
    for event in events:
        code = book.observe(event)
    book.review()
    return book, code


def load(path, source: Source, origin, stop_events, starting_cash, head: Head):
    try:
        raw = _read(path, head)
        parsed = json.loads(raw.decode('ascii'), object_pairs_hook=unique_fields)
        if (type(parsed) is not dict or set(parsed) != {'format', 'position_head', 'stop_head', 'events'}
                or parsed['format'] != FORMAT
                or canonical_json(parsed['position_head']) != canonical_json(asdict(source.stop.head))
                or canonical_json(parsed['stop_head']) != canonical_json(asdict(source.stop_head))
                or len(_as_list(parsed['events'])) != head.revision):
            raise InvalidCheckpoint('Wrong stop-close source heads or event count.')
        events = tuple(_decode(row) for row in parsed['events'])
        if not all(shape(event) for event in events) or encode(source, events) != raw:
            raise InvalidCheckpoint('Stop-close race journal is not canonical.')
        book, _ = replay(source, origin, stop_events, starting_cash, events)
        return events, book
    except (ValueError, TypeError, OSError, KeyError, AttributeError, RecursionError) as exc:
        raise InvalidCheckpoint('Whole stop-close race journal refused.') from exc


class RaceJournal:
    """Publish only a complete replay and stop if either independent parent prefix changes."""

    def __init__(self, path, source, head, events, book):
        self.path, self.source, self.head = path, source, head
        self._events, self._book = events, book
        self.fault = False

    @classmethod
    def create(cls, path: Path, source: Source):
        if path.exists():
            raise InvalidCheckpoint('Use a new stop-close race journal.')
        origin, stop_events, starting_cash = _anchor(source)
        book, _ = replay(source, origin, stop_events, starting_cash, ())
        raw = encode(source, ())
        replace_scratch_file(path, raw)
        return cls(path, source, Head(0, sha256(raw).hexdigest()), (), book)

    @classmethod
    def reopen(cls, path: Path, source: Source, head: Head, at_s: int):
        origin, stop_events, starting_cash = _anchor(source)
        events, book = load(path, source, origin, stop_events, starting_cash, head)
        journal = cls(path, source, head, events, book)
        if journal._append(Event(at_s, Cue('restart'))) != REOPENED:
            raise InvalidCheckpoint('Could not reopen both source heads and the race journal.')
        return journal

    def review(self):
        return self._book.review(fault=self.fault)

    def observe(self, event):
        if not shape(event) or (type(event.data) is Cue and event.data.name == 'restart'):
            return 'race_observation_refused'
        return self._append(event)

    def _append(self, event):
        if self.fault:
            return 'race_checkpoint_unavailable'
        events = (*self._events, event)
        if len(events) > MAX_RECORDS:
            self.fault = True
            return 'race_journal_bound'
        try:
            origin, stop_events, starting_cash = _anchor(self.source)
        except (OSError, InvalidCheckpoint):
            self.fault = True
            return 'race_checkpoint_unavailable'
        try:
            book, code = replay(self.source, origin, stop_events, starting_cash, events)
            raw = encode(self.source, events)
        except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
            return 'race_observation_refused'
        if len(raw) > MAX_BYTES:
            self.fault = True
            return 'race_journal_bound'
        try:
            _read(self.source.stop.path, self.source.stop.head)  # D-033 position prefix.
            _read(self.source.stop_path, self.source.stop_head)  # D-034 stop prefix.
            _read(self.path, self.head)  # Sequential stale-writer check; not a lock.
            replace_scratch_file(self.path, raw)  # Both source prefixes remain read-only.
        except (OSError, InvalidCheckpoint):
            self.fault = True
            return 'race_checkpoint_unavailable'
        self._events, self._book = events, book
        self.head = Head(len(events), sha256(raw).hexdigest())
        return code
