"""The v1 local replay archive. Missing on read; created only by an explicit save."""

from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
from threading import Lock
from typing import Iterator

from app.replay.model import ReplayInput, ReplayModel, ReplayResult, ReplaySummary

APPLICATION_ID = 0x54465231  # TFR1, distinct from the sample and auth stores.
STORE_VERSION = 1
MAX_RUNS = 100
MAX_PAYLOAD_BYTES = 96 * 1024
RUN_ID_PATTERN = r'^[a-f0-9]{64}$'
CREATE_TABLE = f"""CREATE TABLE replay_runs (
    run_id TEXT NOT NULL PRIMARY KEY CHECK (length(run_id) = 64),
    saved_at_utc TEXT NOT NULL CHECK (length(saved_at_utc) = 27),
    payload_json TEXT NOT NULL CHECK (length(CAST(payload_json AS BLOB)) BETWEEN 1 AND {MAX_PAYLOAD_BYTES})
) STRICT"""


class ArchiveUnavailable(RuntimeError):
    """Not suitable for use as the v1 replay archive, or temporarily inaccessible."""


class ArchiveFull(RuntimeError):
    """A full archive is kept as-is; there is no automatic eviction."""


class SavedRunInfo(ReplayModel):
    run_id: str
    saved_at_utc: str
    inputs: ReplayInput
    summary: ReplaySummary


class SavedRunDetail(ReplayModel):
    run: SavedRunInfo
    result: ReplayResult


def _utc_text(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z')


def _payload(result: ReplayResult) -> str:
    return json.dumps(result.model_dump(mode='json'), sort_keys=True, separators=(',', ':'), ensure_ascii=True)


def _checksum(payload: str) -> str:
    return sha256(payload.encode('utf-8')).hexdigest()


@contextmanager
def _connect(path: Path, mode: str) -> Iterator[sqlite3.Connection]:
    with closing(sqlite3.connect(f'{path.as_uri()}?mode={mode}', uri=True, timeout=1.5)) as db:
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA trusted_schema = OFF')
        if mode == 'ro':
            db.execute('PRAGMA query_only = ON')
        yield db


def _check_identity(db: sqlite3.Connection) -> None:
    if (db.execute('PRAGMA application_id').fetchone()[0] != APPLICATION_ID or
            db.execute('PRAGMA user_version').fetchone()[0] != STORE_VERSION):
        raise ArchiveUnavailable('Unexpected database identity or version.')
    objects = db.execute("SELECT type, name, sql FROM sqlite_schema WHERE name NOT GLOB 'sqlite_*' LIMIT 2").fetchall()
    if [tuple(row) for row in objects] != [('table', 'replay_runs', CREATE_TABLE)]:
        raise ArchiveUnavailable('Unexpected replay archive schema.')


def _decode(row: sqlite3.Row) -> SavedRunDetail:
    key, stamp, payload = row['run_id'], row['saved_at_utc'], row['payload_json']
    try:
        if (re.fullmatch(RUN_ID_PATTERN, key) is None or len(stamp) != 27 or
                _utc_text(datetime.fromisoformat(stamp)) != stamp or
                not 0 < len(payload.encode('utf-8')) <= MAX_PAYLOAD_BYTES or _checksum(payload) != key):
            raise ValueError('Invalid saved replay metadata.')
        result = ReplayResult.model_validate_json(payload)
        if _payload(result) != payload:
            raise ValueError('Payload was not stored in canonical form.')
    except (TypeError, ValueError, AttributeError, OverflowError):
        raise ArchiveUnavailable('A saved replay failed validation.') from None
    return SavedRunDetail(run=SavedRunInfo(run_id=key, saved_at_utc=stamp, inputs=result.inputs, summary=result.summary),
                          result=result)


def _read_snapshot(db: sqlite3.Connection) -> tuple[SavedRunInfo, ...]:
    # Check metadata before reading payloads (an unexpected/corrupt store is not trusted).
    _check_identity(db)
    rows = db.execute('''SELECT run_id, saved_at_utc,
                               CASE WHEN length(CAST(payload_json AS BLOB)) <= ? THEN payload_json END AS payload_json
                        FROM replay_runs ORDER BY saved_at_utc DESC, run_id LIMIT ?''',
                      (MAX_PAYLOAD_BYTES, MAX_RUNS + 1)).fetchall()
    if len(rows) > MAX_RUNS:
        raise ArchiveUnavailable('Unexpected number of rows in the replay archive.')
    return tuple(_decode(row).run for row in rows)


class ReplayArchive:
    def __init__(self, path: Path):
        if path.suffix.lower() != '.sqlite3':
            raise ValueError('A local .sqlite3 filename is required for the replay archive.')
        self.path = path.absolute()
        self._gate = Lock()  # Serialise first-file creation and reads in this single server process.

    def _exists(self) -> bool:
        try:
            kind = self.path.lstat().st_mode
        except FileNotFoundError:
            return False
        if not stat.S_ISREG(kind):
            raise ArchiveUnavailable('The replay archive must be a regular file, not an alias or directory.')
        return True

    def list_runs(self) -> tuple[bool, tuple[SavedRunInfo, ...]]:
        with self._gate:
            try:
                if not self._exists():
                    return False, ()
                with _connect(self.path, 'ro') as db, db:
                    db.execute('BEGIN')
                    return True, _read_snapshot(db)
            except (OSError, sqlite3.Error) as exc:
                raise ArchiveUnavailable('Replay archive could not be read.') from exc

    def get_run(self, key: str) -> SavedRunDetail | None:
        if re.fullmatch(RUN_ID_PATTERN, key) is None:
            return None
        with self._gate:
            try:
                if not self._exists():
                    return None
                with _connect(self.path, 'ro') as db, db:
                    db.execute('BEGIN')
                    _check_identity(db)
                    row = db.execute('''SELECT run_id, saved_at_utc,
                                               CASE WHEN length(CAST(payload_json AS BLOB)) <= ? THEN payload_json END AS payload_json
                                        FROM replay_runs WHERE run_id = ?''', (MAX_PAYLOAD_BYTES, key)).fetchone()
                    return _decode(row) if row is not None else None
            except (OSError, sqlite3.Error) as exc:
                raise ArchiveUnavailable('Replay archive could not be read.') from exc

    def save(self, result: ReplayResult) -> tuple[bool, SavedRunInfo]:
        payload = _payload(result)
        key = _checksum(payload)
        if not 0 < len(payload) <= MAX_PAYLOAD_BYTES:
            raise ArchiveUnavailable('Generated replay is larger than the archive contract.')
        with self._gate:
            created_file = False
            committed = False
            try:
                if not self._exists():
                    self.path.parent.mkdir(parents=True, exist_ok=True)
                    fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                    created_file = True
                    os.close(fd)
                else:
                    # Protect unrelated databases before a write-capable SQLite connection is opened.
                    with _connect(self.path, 'ro') as check:
                        _check_identity(check)
                with _connect(self.path, 'rw') as db, db:
                    if created_file:
                        db.execute('PRAGMA journal_mode = DELETE')
                    db.execute('PRAGMA synchronous = FULL')
                    db.execute('BEGIN IMMEDIATE')
                    if created_file:
                        db.execute(CREATE_TABLE)
                        db.execute(f'PRAGMA application_id = {APPLICATION_ID}')
                        db.execute(f'PRAGMA user_version = {STORE_VERSION}')
                    existing = _read_snapshot(db)
                    same = next((run for run in existing if run.run_id == key), None)
                    if same is not None:
                        info = same
                    elif len(existing) == MAX_RUNS:
                        raise ArchiveFull('Replay archive is full; no existing run was changed.')
                    else:
                        stamp = _utc_text(datetime.now(timezone.utc))
                        info = SavedRunInfo(run_id=key, saved_at_utc=stamp, inputs=result.inputs, summary=result.summary)
                        db.execute('INSERT INTO replay_runs VALUES (?, ?, ?)', (key, stamp, payload))
                committed = True
                return same is None, info
            except (OSError, sqlite3.Error) as exc:
                raise ArchiveUnavailable('Replay archive could not be written.') from exc
            finally:
                if created_file and not committed:
                    self.path.unlink(missing_ok=True)
