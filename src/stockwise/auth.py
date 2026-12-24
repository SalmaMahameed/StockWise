"""Local account storage and expiring sessions, separate from retail datasets.

No default accounts, plaintext passwords, email delivery or production deployment.
"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import sqlite3
import threading
import time
from collections import defaultdict, deque
from contextlib import contextmanager
from pathlib import Path

SESSION_IDLE_SECONDS = 30 * 60
SESSION_MAX_SECONDS = 8 * 60 * 60
CSRF_SECONDS = 60 * 60
SCRYPT_N = 2**17
SCRYPT_R = 8
SCRYPT_P = 1
_HASH_SLOTS = threading.BoundedSemaphore(2)
_EMAIL = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")


def email_key(value: object) -> str:
    if not isinstance(value, str) or len(value) > 254:
        raise ValueError('Enter a valid email address.')
    value = value.strip().lower()
    if not _EMAIL.fullmatch(value) or len(value.split('@')[0]) > 64:
        raise ValueError('Enter a valid email address.')
    return value


def password_hash(password: str, salt: bytes) -> bytes:
    # Parameters follow the OWASP scrypt minimum. Never silently downgrade them.
    with _HASH_SLOTS:
        return hashlib.scrypt(password.encode('utf-8'), salt=salt, n=SCRYPT_N,
                              r=SCRYPT_R, p=SCRYPT_P, maxmem=256 * 1024**2, dklen=32)


def digest(value: str) -> str:
    return hashlib.sha256(value.encode('ascii')).hexdigest()


class RateLimiter:
    """Bounded process-local throttling. Restarting the server clears this state."""
    def __init__(self, clock=time.time):
        self.clock = clock
        self.buckets = defaultdict(deque)
        self.lock = threading.Lock()

    def allow(self, keys: list[tuple[str, int]], window: int = 600) -> bool:
        now = self.clock()
        with self.lock:
            for key in list(self.buckets):
                bucket = self.buckets[key]
                while bucket and bucket[0] <= now - window:
                    bucket.popleft()
                if not bucket:
                    del self.buckets[key]
            if len(self.buckets) > 4096:
                return False
            if any(len(self.buckets[key]) >= limit for key, limit in keys):
                return False
            for key, _ in keys:
                self.buckets[key].append(now)
            return True


class AuthStore:
    """Each request opens its own SQLite connection; raw session tokens are not stored."""
    def __init__(self, path: Path, clock=time.time):
        self.path = Path(path)
        self.clock = clock
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.csrf_secret = secrets.token_bytes(32)
        self.dummy_salt = secrets.token_bytes(16)
        with self.connect() as connection:
            connection.executescript('''
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY,
                    email TEXT NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    salt BLOB NOT NULL,
                    password_hash BLOB NOT NULL,
                    created_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    created_at INTEGER NOT NULL,
                    last_seen INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS sessions_user ON sessions(user_id);
            ''')
        # Best effort on platforms with POSIX permissions; use OS account controls on Windows.
        try:
            self.path.chmod(0o600)
        except OSError:
            pass

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute('PRAGMA foreign_keys=ON')
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def register(self, name: object, email: object, password: object, confirmation: object) -> None:
        email = email_key(email)
        if not isinstance(name, str) or not 2 <= len(name.strip()) <= 80 or any(ord(c) < 32 for c in name):
            raise ValueError('Enter a name between 2 and 80 characters.')
        if not isinstance(password, str) or not 15 <= len(password) <= 128:
            raise ValueError('Use a password or passphrase with 15 to 128 characters.')
        if password != confirmation:
            raise ValueError('The passwords do not match.')
        if len(set(password)) < 5 or password.casefold() in {
            'password123456789', '123456789012345', 'qwertyuiop123456', 'abcdefghijklmnop'}:
            raise ValueError('Choose a less predictable password or passphrase.')
        salt = secrets.token_bytes(16)
        hashed = password_hash(password, salt)
        try:
            with self.connect() as connection:
                connection.execute('INSERT INTO users(email,name,salt,password_hash,created_at) VALUES(?,?,?,?,?)',
                                   (email, name.strip(), salt, hashed, int(self.clock())))
        except sqlite3.IntegrityError as exc:
            raise ValueError('Unable to create this account. Check the details or sign in to an existing account.') from exc

    def login(self, email: object, password: object) -> tuple[str, dict] | None:
        try:
            key = email_key(email)
        except ValueError:
            key = ''
        # Bound input without accidentally truncating a valid password.
        if not isinstance(password, str) or len(password) > 128:
            password = ''
        with self.connect() as connection:
            row = connection.execute('SELECT * FROM users WHERE email=?', (key,)).fetchone()
        hashed = password_hash(password, bytes(row['salt']) if row else self.dummy_salt)
        if row is None or not hmac.compare_digest(hashed, bytes(row['password_hash'])):
            return None
        token = secrets.token_urlsafe(32)
        now = int(self.clock())
        with self.connect() as connection:
            connection.execute('DELETE FROM sessions WHERE expires_at<=? OR last_seen<=?',
                               (now, now - SESSION_IDLE_SECONDS))
            # Keep at most five browser sessions per user.
            connection.execute('DELETE FROM sessions WHERE token_hash IN (SELECT token_hash FROM sessions '
                               'WHERE user_id=? ORDER BY created_at DESC LIMIT -1 OFFSET 4)', (row['id'],))
            connection.execute('INSERT INTO sessions VALUES(?,?,?,?,?)',
                               (digest(token), row['id'], now, now, now + SESSION_MAX_SECONDS))
        return token, {'id': row['id'], 'name': row['name'], 'email': row['email']}

    def session(self, token: str, touch: bool = True) -> dict | None:
        if not re.fullmatch(r'[A-Za-z0-9_-]{43}', token or ''):
            return None
        now = int(self.clock())
        key = digest(token)
        with self.connect() as connection:
            row = connection.execute('SELECT s.*,u.name,u.email FROM sessions s JOIN users u ON u.id=s.user_id '
                                     'WHERE token_hash=?', (key,)).fetchone()
            if row is None:
                return None
            if row['expires_at'] <= now or row['last_seen'] + SESSION_IDLE_SECONDS <= now:
                connection.execute('DELETE FROM sessions WHERE token_hash=?', (key,))
                return None
            if touch:
                connection.execute('UPDATE sessions SET last_seen=? WHERE token_hash=?', (now, key))
            return {'id': row['user_id'], 'name': row['name'], 'email': row['email']}

    def logout(self, token: str) -> None:
        if re.fullmatch(r'[A-Za-z0-9_-]{43}', token or ''):
            with self.connect() as connection:
                connection.execute('DELETE FROM sessions WHERE token_hash=?', (digest(token),))

    def issue_csrf(self) -> str:
        value = f'{int(self.clock())}.{secrets.token_urlsafe(24)}'
        signature = hmac.new(self.csrf_secret, value.encode(), hashlib.sha256).hexdigest()
        return f'{value}.{signature}'

    def valid_csrf(self, header: str, cookie: str) -> bool:
        if not header or not cookie or len(header) > 200 or not hmac.compare_digest(header, cookie):
            return False
        try:
            stamp, nonce, signature = header.split('.')
            age = self.clock() - int(stamp)
            expected = hmac.new(self.csrf_secret, f'{stamp}.{nonce}'.encode(), hashlib.sha256).hexdigest()
            return 0 <= age < CSRF_SECONDS and hmac.compare_digest(signature, expected)
        except (ValueError, TypeError):
            return False
