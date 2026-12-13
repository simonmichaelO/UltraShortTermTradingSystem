"""Single-operator local Paper access. Not a broker/native bridge or deployment approval.

Provisioning is local-only, never an HTTP enrollment endpoint. Requires private POSIX
files; Windows ACL/storage validation and account recovery remain separate work.
"""
from contextlib import contextmanager
from hashlib import sha256
from hmac import compare_digest, digest
import os
from pathlib import Path
import re
from secrets import token_bytes, token_urlsafe
import sqlite3
import stat
from time import time
from urllib.parse import urlsplit, quote

from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import pyotp

SESSION_TTL = 1800
IDLE_TTL = 900
FRESH_TTL = 120
CHALLENGE_TTL = 180
AUDIT_LIMIT = 2048
MAX_SESSIONS = 8
MAX_CHALLENGES = 32
TOKEN = re.compile(r'^[A-Za-z0-9_-]{43}$')
HASHER = PasswordHasher(time_cost=3, memory_cost=32768, parallelism=1, type=Type.ID)
AAD = b'tickframe.paper.operator.v1:'


class AccessError(Exception):
    def __init__(self, message='Authentication required', status=401):
        super().__init__(message)
        self.message, self.status = message, status


def private_file(path: Path):
    if os.name != 'posix':
        raise RuntimeError('Paper access storage requires the validated POSIX profile; Windows ACL validation remains open')
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise RuntimeError('Access files must be owner-only regular files')
    parent = path.parent.stat()
    if parent.st_uid != os.getuid() or parent.st_mode & 0o077:
        raise RuntimeError('Access directory must be private to its owner')


def exclusive_file(path: Path, content: bytes):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())


def provision(directory: Path, username: str, password: str, *, otp_secret: str | None = None):
    """Local provisioning only. Refuses any existing directory; returns local enrollment URI.

    No real operator credentials should be created in the sandbox. Tests use fixtures.
    """
    if os.name != 'posix' or not re.fullmatch(r'[a-z0-9][a-z0-9_.-]{2,31}', username):
        raise ValueError('Invalid local operator/profile')
    if not isinstance(password, str) or not 16 <= len(password) <= 128 or not password.strip():
        raise ValueError('Use a nonblank passphrase of 16 to 128 characters')
    secret = otp_secret if otp_secret is not None else pyotp.random_base32()
    if not re.fullmatch('[A-Z2-7]{32}', secret):
        raise ValueError('Invalid enrollment secret')
    directory = directory.absolute()
    directory.mkdir(mode=0o700, parents=False, exist_ok=False)
    key = token_bytes(32)
    key_path, db_path = directory/'operator.key', directory/'access.sqlite3'
    exclusive_file(key_path, key)
    exclusive_file(db_path, b'')
    nonce = token_bytes(12)
    cipher = nonce + AESGCM(key).encrypt(nonce, secret.encode('ascii'), AAD + username.encode('ascii'))
    with sqlite3.connect(db_path) as db:
        db.executescript('''
          CREATE TABLE owner (id INTEGER PRIMARY KEY CHECK(id=1), username TEXT NOT NULL,
            password_hash TEXT NOT NULL, otp_cipher BLOB NOT NULL, last_step INTEGER NOT NULL);
          CREATE TABLE meta (id INTEGER PRIMARY KEY CHECK(id=1), key_id TEXT NOT NULL, last_time INTEGER NOT NULL);
          CREATE TABLE challenges (id TEXT PRIMARY KEY, expires INTEGER NOT NULL, failures INTEGER NOT NULL);
          CREATE TABLE sessions (id TEXT PRIMARY KEY, boot TEXT NOT NULL, expires INTEGER NOT NULL,
            idle INTEGER NOT NULL, verified INTEGER NOT NULL);
          CREATE TABLE budgets (kind TEXT PRIMARY KEY, window INTEGER NOT NULL, count INTEGER NOT NULL);
          CREATE TABLE audit (sequence INTEGER PRIMARY KEY, at INTEGER NOT NULL, event TEXT NOT NULL);
          PRAGMA user_version=1;
        ''')
        db.execute('INSERT INTO owner VALUES (1,?,?,?,-1)', (username, HASHER.hash(password), cipher))
        db.execute('INSERT INTO meta VALUES (1,?,0)', (sha256(key).hexdigest(),))
    return {'database': db_path, 'key_file': key_path,
            'enrollment_uri': pyotp.TOTP(secret).provisioning_uri(name=username, issuer_name='Tickframe Local Paper')}


class PaperAccess:
    def __init__(self, database: Path, key_file: Path, origin: str, *, clock=time):
        u = urlsplit(origin)
        if u.scheme not in ('http', 'https') or not u.netloc or u.path or u.query or u.fragment or u.username is not None or u.password is not None:
            raise ValueError('Configure one exact security origin')
        if u.scheme == 'http' and u.hostname != '127.0.0.1':
            raise ValueError('HTTP access is loopback-only; non-loopback requires HTTPS')
        self.origin, self.netloc, self.secure = origin, u.netloc, u.scheme == 'https'
        self.cookie = '__Host-tickframe-paper' if self.secure else 'tickframe-paper-local'
        self.database, self.key_file = database.absolute(), key_file.absolute()
        if self.database == self.key_file:
            raise ValueError('Separate database and key files required')
        private_file(self.database)
        private_file(self.key_file)
        fd = os.open(self.key_file, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, 'rb') as stream:
            self._key = stream.read(33)
        if len(self._key) != 32:
            raise ValueError('Invalid security key')
        self.clock = clock
        self.boot = token_urlsafe(32)
        import fcntl
        lock_path = Path(str(self.database) + '.writer.lock')
        fd = os.open(lock_path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        self._lock = os.fdopen(fd, 'a+b')
        try:
            private_file(lock_path)
            fcntl.flock(self._lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            self._dummy = HASHER.hash(token_urlsafe(32))
            with self.transaction() as db:
                if db.execute('PRAGMA user_version').fetchone()[0] != 1 or db.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                    raise ValueError('Unknown or damaged security schema')
                row = db.execute('SELECT key_id FROM meta WHERE id=1').fetchone()
                if row is None or not compare_digest(row[0], sha256(self._key).hexdigest()):
                    raise ValueError('Security key mismatch')
                owner = db.execute('SELECT username,password_hash,otp_cipher FROM owner WHERE id=1').fetchone()
                if owner is None or db.execute('SELECT count(*) FROM owner').fetchone()[0] != 1:
                    raise ValueError('Missing local owner')
                self.username, password_hash, cipher = owner
                if not re.fullmatch(r'[a-z0-9][a-z0-9_.-]{2,31}', self.username) or not password_hash.startswith('$argon2id$v=19$m=32768,t=3,p=1$') or len(password_hash)>160:
                    raise ValueError('Invalid local owner')
                secret = AESGCM(self._key).decrypt(cipher[:12], cipher[12:], AAD+self.username.encode('ascii')).decode('ascii')
                if not re.fullmatch('[A-Z2-7]{32}', secret):
                    raise ValueError('Invalid encrypted authenticator')
                self._otp = pyotp.TOTP(secret)
                now = self.now(db)
                db.execute('DELETE FROM sessions')
                db.execute('DELETE FROM challenges')
                self.record(db, now, 'service_boot_sessions_revoked')
        except BaseException:
            self._lock.close()
            raise

    def close(self):
        self._lock.close()

    @contextmanager
    def transaction(self):
        # No missing-file recreation or automatic schema repair.
        private_file(self.database)
        db = sqlite3.connect('file:'+quote(str(self.database), safe='/')+'?mode=rw', uri=True, timeout=2)
        try:
            db.execute('PRAGMA synchronous=FULL')
            db.execute('BEGIN IMMEDIATE')
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def now(self, db):
        now = int(self.clock())
        last = db.execute('SELECT last_time FROM meta WHERE id=1').fetchone()[0]
        if now < last:
            raise AccessError('Security clock moved backward; access blocked', 503)
        db.execute('UPDATE meta SET last_time=? WHERE id=1', (now,))
        return now

    def record(self, db, now, event, *, allow_full=False):
        if db.execute('SELECT count(*) FROM audit').fetchone()[0] >= AUDIT_LIMIT:
            if allow_full:
                return False
            raise AccessError('Access audit capacity reached; no records overwritten', 503)
        db.execute('INSERT INTO audit(at,event) VALUES (?,?)', (now, event))
        return True

    def budget(self, db, kind, now, limit):
        row = db.execute('SELECT window,count FROM budgets WHERE kind=?', (kind,)).fetchone()
        start, count = (now, 0) if row is None or now >= row[0]+60 else row
        db.execute('INSERT OR REPLACE INTO budgets VALUES (?,?,?)', (kind, start, count+1))
        return count < limit

    @staticmethod
    def token_id(token):
        return sha256(token.encode('ascii')).hexdigest() if isinstance(token, str) and TOKEN.fullmatch(token) else None

    def csrf(self, token):
        return digest(self._key, b'paper-csrf-v1:'+token.encode('ascii'), 'sha256').hex()

    def login(self, username, password):
        error, challenge = None, None
        with self.transaction() as db:
            now = self.now(db)
            db.execute('DELETE FROM challenges WHERE expires<=?', (now,))
            if not self.budget(db, 'password', now, 10):
                error = AccessError('Sign-in rate limit; wait before retrying', 429)
            else:
                row = db.execute('SELECT password_hash FROM owner WHERE id=1').fetchone()
                valid = False
                try:
                    valid = HASHER.verify(row[0] if username == self.username else self._dummy, password)
                except VerifyMismatchError:
                    pass
                if not valid or username != self.username:
                    self.record(db, now, 'password_refused')
                    error = AccessError('Sign-in refused')
                elif db.execute('SELECT count(*) FROM challenges').fetchone()[0] >= MAX_CHALLENGES:
                    error = AccessError('Sign-in challenge capacity reached', 429)
                else:
                    challenge = token_urlsafe(32)
                    db.execute('INSERT INTO challenges VALUES (?,?,0)', (self.token_id(challenge), now+CHALLENGE_TTL))
                    self.record(db, now, 'password_verified_challenge_created')
        if error:
            raise error
        return challenge

    def consume_otp(self, db, code, now):
        last = db.execute('SELECT last_step FROM owner WHERE id=1').fetchone()[0]
        step = now//30
        matches = [n for n in range(step-1, step+2) if n>last and compare_digest(self._otp.at(n*30), code)]
        if not matches:
            return False
        db.execute('UPDATE owner SET last_step=? WHERE id=1', (max(matches),))
        return True

    def complete(self, challenge, code):
        error, token = None, None
        with self.transaction() as db:
            now = self.now(db)
            db.execute('DELETE FROM sessions WHERE expires<=? OR idle<=?', (now, now))
            row = db.execute('SELECT expires,failures FROM challenges WHERE id=?', (self.token_id(challenge),)).fetchone()
            if not self.budget(db, 'otp', now, 20):
                error = AccessError('Verification rate limit; wait before retrying', 429)
            elif row is None or row[0]<=now or row[1]>=5:
                error = AccessError('Challenge unavailable; start sign-in again')
            elif db.execute('SELECT count(*) FROM sessions').fetchone()[0] >= MAX_SESSIONS:
                error = AccessError('Session capacity reached', 429)
            elif not self.consume_otp(db, code, now):
                db.execute('UPDATE challenges SET failures=failures+1 WHERE id=?', (self.token_id(challenge),))
                self.record(db, now, 'authenticator_refused')
                error = AccessError('Verification refused')
            else:
                db.execute('DELETE FROM challenges WHERE id=?', (self.token_id(challenge),))
                token = token_urlsafe(32)
                db.execute('INSERT INTO sessions VALUES (?,?,?,?,?)', (self.token_id(token), self.boot, now+SESSION_TTL, now+IDLE_TTL, now))
                self.record(db, now, 'session_created')
        if error:
            raise error
        return token

    def session_row(self, db, token, now):
        row = db.execute('SELECT boot,expires,idle,verified FROM sessions WHERE id=?', (self.token_id(token),)).fetchone()
        if row is None or row[0]!=self.boot or now>=row[1] or now>=row[2]:
            raise AccessError()
        return row

    def authorize(self, token, *, recent=False):
        with self.transaction() as db:
            now = self.now(db)
            row = self.session_row(db, token, now)
            if recent and now >= row[3]+FRESH_TTL:
                raise AccessError('Fresh authenticator verification required; pending command was not applied', 428)
            if recent and db.execute('SELECT count(*) FROM audit').fetchone()[0] >= AUDIT_LIMIT:
                raise AccessError('Access audit capacity reached; entry requests blocked', 503)
            db.execute('UPDATE sessions SET idle=? WHERE id=?', (min(row[1], now+IDLE_TTL), self.token_id(token)))
            return {'username': self.username, 'expires_at': row[1], 'fresh_until': row[3]+FRESH_TTL}

    def reauthenticate(self, token, code):
        error = None
        with self.transaction() as db:
            now = self.now(db)
            self.session_row(db, token, now)
            if not self.budget(db, 'reauth', now, 10):
                error = AccessError('Verification rate limit; wait before retrying', 429)
            elif not self.consume_otp(db, code, now):
                self.record(db, now, 'fresh_verification_refused')
                error = AccessError('Verification refused')
            else:
                db.execute('UPDATE sessions SET verified=? WHERE id=?', (now, self.token_id(token)))
                self.record(db, now, 'fresh_verification_accepted')
        if error:
            raise error

    def logout(self, token):
        with self.transaction() as db:
            now = self.now(db)
            db.execute('DELETE FROM sessions WHERE id=?', (self.token_id(token),))
            return self.record(db, now, 'session_revoked', allow_full=True)

    def history(self, token):
        self.authorize(token)
        with self.transaction() as db:
            return [{'sequence': r[0], 'at': r[1], 'event': r[2]} for r in db.execute('SELECT sequence,at,event FROM audit ORDER BY sequence DESC LIMIT 32')]
