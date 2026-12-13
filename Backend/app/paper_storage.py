"""POSIX single-writer file continuity for supplied-fiction stores, not trusted backup.

No terminal/broker access. In-process inode/head floors detect local disappearance,
replacement and rollback; deletion of all files or a cold whole-store rollback is
NOT authenticated anti-rollback. Existing database schemas/data are not migrated.
"""
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import sqlite3
import stat
from threading import RLock

from fastapi import HTTPException


class PaperStorageError(HTTPException):
    def __init__(self, scope, reason):
        self.scope = scope
        super().__init__(503, f'Paper {scope} storage frozen: {reason}; no reset or automatic retry')


class PaperFile:
    def __init__(self, path: Path, label: str):
        self.path = Path(os.path.abspath(path))  # Never resolve away a symlink.
        self.label = label
        self.fault = ''
        self.mutex = RLock()
        self.lock = None
        self.database_fd = None
        self.created = False
        self.lock_path = Path(str(self.path) + '.writer.lock')
        try:
            for ancestor in self.path.parents:
                if os.path.lexists(ancestor):
                    self.identity(ancestor, directory=True)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.parents = [(p, self.identity(p, directory=True)) for p in self.path.parents]
            witnessed = os.path.lexists(self.lock_path)
            existed = os.path.lexists(self.path)
            fd = os.open(self.lock_path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
            self.lock = os.fdopen(fd, 'r+b')
            self.lock_identity = self.identity(self.lock_path)
            if self.lock_identity != self.fd_identity(self.lock.fileno()):
                raise ValueError('writer lease changed during open')
            try:
                fcntl.flock(self.lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise ValueError('already has a writer; refusing second service') from None
            if not existed:
                if witnessed:
                    raise ValueError('database missing beside retained writer witness; no reset')
                fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
                try:
                    os.fsync(fd)
                finally:
                    os.close(fd)
                self.created = True
            self.file_identity = self.identity(self.path)
            self.database_fd = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            if self.fd_identity(self.database_fd) != self.file_identity:
                raise ValueError('database identity changed during open')
            directory_fd = os.open(self.path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
            self.check()
        except BaseException as error:
            self.close()
            raise RuntimeError(f'{label} storage refused: {error}') from None

    @staticmethod
    def fd_identity(fd):
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid():
            raise ValueError('storage must be an owned single-link regular file')
        return info.st_dev, info.st_ino

    @staticmethod
    def identity(path, directory=False):
        info = path.lstat()
        if directory:
            if not stat.S_ISDIR(info.st_mode):
                raise ValueError('symlink/non-directory storage ancestor')
        elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid():
            raise ValueError('storage must be an owned single-link regular file')
        return info.st_dev, info.st_ino

    def refuse(self, reason):
        if not self.fault:
            self.fault = reason
        raise PaperStorageError('workspace' if self.label == 'Paper workspace' else 'archive', self.fault)

    def check(self):
        if self.fault:
            self.refuse(self.fault)
        try:
            if any(self.identity(p, directory=True) != original for p, original in self.parents):
                raise ValueError('storage ancestor changed')
            if (self.identity(self.path) != self.file_identity
                    or self.fd_identity(self.database_fd) != self.file_identity):
                raise ValueError('database identity changed')
            if (self.identity(self.lock_path) != self.lock_identity
                    or self.fd_identity(self.lock.fileno()) != self.lock_identity):
                raise ValueError('writer witness identity changed')
            # SQLite rollback journals are legitimate; aliased sidecars are not.
            for suffix in ('-journal', '-wal', '-shm'):
                sidecar = Path(str(self.path) + suffix)
                if os.path.lexists(sidecar):
                    self.identity(sidecar)
        except (OSError, ValueError):
            self.refuse('file/lease identity unavailable or changed')

    def open(self):
        self.check()
        # mode=rw is essential: no runtime disappearance can create an empty DB.
        return sqlite3.connect(self.path.as_uri() + '?mode=rw', uri=True, timeout=2)

    @contextmanager
    def transaction(self, validate, initialise=None):
        with self.mutex:
            self.check()
            db = None
            committing = False
            validated = False
            try:
                db = self.open()
                db.execute('PRAGMA synchronous=FULL')
                db.execute('BEGIN IMMEDIATE')
                if initialise is not None:
                    initialise(db)
                validate(db)
                validated = True
                yield db
                self.check()
                committing = True
                db.commit()
                self.check()
            except BaseException as error:
                if db is not None:
                    try:
                        db.rollback()
                    except sqlite3.Error:
                        self.fault = 'rollback outcome unavailable'
                if committing:
                    self.fault = self.fault or 'commit outcome unavailable; reconcile retained request'
                if (not validated and isinstance(error, sqlite3.Error)
                        and getattr(error, 'sqlite_errorcode', None) not in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)):
                    self.refuse('database open/schema unavailable')
                raise
            finally:
                if db is not None:
                    db.close()

    def close(self):
        if self.database_fd is not None:
            os.close(self.database_fd)
            self.database_fd = None
        if self.lock is not None:
            self.lock.close()
            self.lock = None


def verify_schema(db, tables, version):
    """Exact column/index contract. No CREATE IF NOT EXISTS repair of existing DBs."""
    if db.execute('PRAGMA user_version').fetchone()[0] != version or db.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
        raise ValueError('unknown/damaged store version')
    objects = db.execute("SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchall()
    if set(objects) != {('table', name) for name in tables}:
        raise ValueError('unexpected/missing schema object')
    for name, (columns, unique) in tables.items():
        rows = db.execute(f'PRAGMA table_info({name})').fetchall()
        if [(r[1], r[2], r[3], r[4], r[5]) for r in rows] != columns:
            raise ValueError('column contract mismatch')
        indexes = db.execute(f'PRAGMA index_list({name})').fetchall()
        actual = set()
        for row in indexes:
            if row[2] != 1 or row[3] not in ('pk', 'u') or row[4] != 0:
                raise ValueError('unexpected index')
            actual.add(tuple(r[2] for r in db.execute(f'PRAGMA index_info("{row[1]}")')))
        if actual != set(unique):
            raise ValueError('unique key contract mismatch')
