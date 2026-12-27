"""SQLAlchemy account store for SQL Server, using the existing password/session policy.

Table creation is a separate setup operation. Runtime needs SELECT/INSERT/UPDATE/DELETE,
not schema creation permissions. SQLite engines are accepted only by offline unit tests.
"""
from __future__ import annotations

import hmac
import re
import secrets
import sqlite3
import time
from pathlib import Path

import sqlalchemy as sa
from sqlalchemy.engine import Engine
from sqlalchemy.dialects.mssql import VARBINARY
from .auth import AuthStore, email_key, password_hash, digest, SESSION_IDLE_SECONDS, SESSION_MAX_SECONDS


def account_schema(schema: str | None = 'dbo'):
    metadata = sa.MetaData(schema=schema)
    users = sa.Table('app_users', metadata,
        sa.Column('id', sa.Integer, primary_key=True, autoincrement=True),
        sa.Column('email', sa.String(254), nullable=False, unique=True),
        sa.Column('name', sa.Unicode(160), nullable=False),
        sa.Column('salt', sa.LargeBinary(16).with_variant(VARBINARY(16), 'mssql'), nullable=False),
        sa.Column('password_hash', sa.LargeBinary(32).with_variant(VARBINARY(32), 'mssql'), nullable=False),
        sa.Column('created_at', sa.BigInteger, nullable=False))
    sessions = sa.Table('app_sessions', metadata,
        sa.Column('token_hash', sa.String(64), primary_key=True),
        sa.Column('user_id', sa.Integer, sa.ForeignKey(users.c.id, ondelete='CASCADE'), nullable=False),
        sa.Column('created_at', sa.BigInteger, nullable=False),
        sa.Column('last_seen', sa.BigInteger, nullable=False),
        sa.Column('expires_at', sa.BigInteger, nullable=False))
    sa.Index('ix_app_sessions_user', sessions.c.user_id)
    return metadata, users, sessions


class SQLServerAuthStore(AuthStore):
    # Inherit only CSRF issue/validation methods; every account/session query is overridden.
    def __init__(self, engine: Engine, clock=time.time):
        self.engine = engine
        self.clock = clock
        self.csrf_secret = secrets.token_bytes(32)
        self.dummy_salt = secrets.token_bytes(16)
        self.metadata, self.users, self.sessions = account_schema('dbo' if engine.dialect.name == 'mssql' else None)
        with engine.connect() as connection:
            connection.execute(sa.select(self.users.c.id).where(sa.false()))
            connection.execute(sa.select(self.sessions.c.token_hash).where(sa.false()))

    def connect(self):
        # A connection/transaction per operation; pooled connections are not shared by threads.
        return self.engine.begin()

    def register(self, name, email, password, confirmation) -> None:
        key = email_key(email)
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
                connection.execute(self.users.insert().values(email=key, name=name.strip(), salt=salt,
                    password_hash=hashed, created_at=int(self.clock())))
        except sa.exc.IntegrityError as exc:
            raise ValueError('Unable to create this account. Check the details or sign in to an existing account.') from exc

    def login(self, email, password):
        try:
            key = email_key(email)
        except ValueError:
            key = ''
        if not isinstance(password, str) or len(password) > 128:
            password = ''
        with self.connect() as connection:
            row = connection.execute(sa.select(self.users).where(self.users.c.email == key)).mappings().first()
        hashed = password_hash(password, bytes(row['salt']) if row else self.dummy_salt)
        if row is None or not hmac.compare_digest(hashed, bytes(row['password_hash'])):
            return None
        now = int(self.clock())
        token = secrets.token_urlsafe(32)
        s, u = self.sessions, self.users
        with self.connect() as connection:
            # Serialize concurrent logins for this account on SQL Server.
            lock = sa.select(u.c.id).where(u.c.id == row['id']).with_hint(u, 'WITH (UPDLOCK, ROWLOCK)', 'mssql')
            if connection.execute(lock).first() is None:
                return None
            connection.execute(s.delete().where(sa.or_(s.c.expires_at <= now, s.c.last_seen <= now - SESSION_IDLE_SECONDS)))
            keep = list(connection.execute(sa.select(s.c.token_hash).where(s.c.user_id == row['id'])
                .order_by(s.c.created_at.desc(), s.c.token_hash.desc()).limit(4)).scalars())
            stale = s.delete().where(s.c.user_id == row['id'])
            if keep:
                stale = stale.where(s.c.token_hash.not_in(keep))
            connection.execute(stale)
            connection.execute(s.insert().values(token_hash=digest(token), user_id=row['id'],
                created_at=now, last_seen=now, expires_at=now + SESSION_MAX_SECONDS))
        return token, {key: row[key] for key in ('id', 'name', 'email')}

    def session(self, token: str, touch: bool = True):
        if not re.fullmatch(r'[A-Za-z0-9_-]{43}', token or ''):
            return None
        key, now = digest(token), int(self.clock())
        s, u = self.sessions, self.users
        with self.connect() as connection:
            query = sa.select(s, u.c.name, u.c.email).join(u, u.c.id == s.c.user_id).where(s.c.token_hash == key)
            query = query.with_hint(s, 'WITH (UPDLOCK, ROWLOCK)', 'mssql')
            row = connection.execute(query).mappings().first()
            if row is None:
                return None
            if row['expires_at'] <= now or row['last_seen'] + SESSION_IDLE_SECONDS <= now:
                connection.execute(s.delete().where(s.c.token_hash == key))
                return None
            if touch:
                connection.execute(s.update().where(s.c.token_hash == key).values(last_seen=now))
            return {'id': row['user_id'], 'name': row['name'], 'email': row['email']}

    def logout(self, token: str) -> None:
        if re.fullmatch(r'[A-Za-z0-9_-]{43}', token or ''):
            with self.connect() as connection:
                connection.execute(self.sessions.delete().where(self.sessions.c.token_hash == digest(token)))


def migrate_legacy_accounts(engine: Engine, source: Path) -> int:
    """Opt-in, read-only source. Preserve password hashes; never migrate browser sessions."""
    source = Path(source).resolve()
    if not source.is_file():
        raise ValueError('Legacy users.db was not found; no account data was changed.')
    with sqlite3.connect(source.as_uri() + '?mode=ro', uri=True) as old:
        old.row_factory = sqlite3.Row
        records = [dict(row) for row in old.execute('SELECT email,name,salt,password_hash,created_at FROM users')]
    for row in records:
        if email_key(row['email']) != row['email'] or not 2 <= len(row['name']) <= 80 \
                or len(row['salt']) != 16 or len(row['password_hash']) != 32:
            raise ValueError('Legacy account validation failed. Source accounts were not changed.')
    _, users, sessions = account_schema('dbo' if engine.dialect.name == 'mssql' else None)
    with engine.begin() as connection:
        if engine.dialect.name == 'mssql':
            connection.exec_driver_sql('SELECT COUNT(*) FROM dbo.app_users WITH (TABLOCKX, HOLDLOCK)')
        if connection.execute(sa.select(sa.func.count()).select_from(users)).scalar_one() \
                or connection.execute(sa.select(sa.func.count()).select_from(sessions)).scalar_one():
            raise ValueError('Account migration requires empty destination account/session tables. Nothing was overwritten.')
        if records:
            connection.execute(users.insert(), records)
    return len(records)
