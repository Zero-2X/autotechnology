"""SQLite local identities, revocable sessions and credential-free audit events.

Owner: IAM. Used by API composition and the local administration command.
Platform passwords, cookies and tokens must never enter this store.
"""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import hmac
import json
from pathlib import Path
import re
import secrets
import sqlite3
import time
from uuid import uuid4

from modules.iam.domain.models import PERMISSIONS, ROLES


ITERATIONS = 600_000
SESSION_SECONDS = 8 * 60 * 60
PARTNER_ROLE = 'partner'
CONSOLE_ROLES = ROLES | {PARTNER_ROLE}
_USERNAME = re.compile(r'[a-z0-9][a-z0-9_.-]{2,63}\Z')


class ConsoleAuthError(ValueError):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.status = code, status


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


def csrf_for(token: str) -> str:
    return _digest('console-csrf:' + token)


def _password_hash(password: str) -> str:
    if not isinstance(password, str) or not 15 <= len(password) <= 128:
        raise ConsoleAuthError('INVALID_PASSWORD', '密码需为 15–128 个字符')
    salt = secrets.token_hex(16)
    value = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), bytes.fromhex(salt), ITERATIONS).hex()
    return f'pbkdf2_sha256${ITERATIONS}${salt}${value}'


def _verify(password: str, encoded: str | None) -> bool:
    # Unknown users take the same slow path; never reveal account existence.
    algorithm, iterations, salt, expected = (encoded or f'pbkdf2_sha256${ITERATIONS}${"0" * 32}${"0" * 64}').split('$')
    if algorithm != 'pbkdf2_sha256' or int(iterations) != ITERATIONS:
        raise ConsoleAuthError('AUTH_STORE_INVALID', '身份存储格式无效', 503)
    actual = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), bytes.fromhex(salt), ITERATIONS).hex()
    return hmac.compare_digest(actual, expected) and encoded is not None


def _roles(roles) -> list[str]:
    if not isinstance(roles, (list, tuple)) or not roles or any(not isinstance(role, str) or role not in CONSOLE_ROLES for role in roles):
        raise ConsoleAuthError('INVALID_ROLES', '请选择有效角色')
    if PARTNER_ROLE in roles and set(roles) != {PARTNER_ROLE}:
        raise ConsoleAuthError('INVALID_ROLES', '合作身份需独立创建')
    return sorted(set(roles))


def _public(row) -> dict:
    roles = json.loads(row['roles'])
    return {'id': row['id'], 'username': row['username'], 'roles': roles,
            'active': bool(row['active']),
            'permissions': sorted({permission for role in roles for permission in PERMISSIONS.get(role, ())})}


class ConsoleAuthStore:
    def __init__(self, path: Path, *, clock=time.time):
        self.path, self.clock = Path(path), clock
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if version == 0:
                db.executescript(Path(__file__).with_name('console_auth_v1.sql').read_text(encoding='utf-8'))
            elif version != 1:
                raise ConsoleAuthError('AUTH_SCHEMA_UNSUPPORTED', '身份存储版本不受支持', 503)

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        try:
            with db:
                yield db
        finally:
            db.close()

    def _audit(self, db, action, *, actor=None, target=None, result='ok'):
        db.execute('INSERT INTO console_auth_audit(occurred_at,action,actor_id,target_id,result) VALUES(?,?,?,?,?)',
                   (self.clock(), action, actor, target, result))

    def list_users(self) -> list[dict]:
        with self._db() as db:
            return [_public(row) for row in db.execute('SELECT * FROM console_users ORDER BY username')]

    def create_user(self, username: str, password: str, roles: list[str]) -> dict:
        username = str(username).strip().lower()
        if not _USERNAME.fullmatch(username):
            raise ConsoleAuthError('INVALID_USERNAME', '用户名需为 3–64 个小写字母、数字、点、下划线或连字符')
        roles = _roles(roles)
        encoded = _password_hash(password)
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            if not db.execute('SELECT 1 FROM console_users LIMIT 1').fetchone() and 'owner' not in roles:
                raise ConsoleAuthError('INITIAL_OWNER_REQUIRED', '第一个本机用户必须包含 owner 角色')
            identifier = str(uuid4())
            try:
                db.execute('INSERT INTO console_users(id,username,password_hash,roles,created_at) VALUES(?,?,?,?,?)',
                           (identifier, username, encoded, json.dumps(roles), self.clock()))
            except sqlite3.IntegrityError as exc:
                raise ConsoleAuthError('USERNAME_EXISTS', '该用户名已存在') from exc
            self._audit(db, 'user.create', actor='local-cli', target=identifier)
            return _public(db.execute('SELECT * FROM console_users WHERE id=?', (identifier,)).fetchone())

    def update_user(self, username: str, *, roles=None, active: bool | None = None, password: str | None = None) -> dict:
        roles = _roles(roles) if roles is not None else None
        if active is not None and type(active) is not bool:
            raise ConsoleAuthError('INVALID_STATUS', 'active 必须是布尔值')
        encoded = _password_hash(password) if password is not None else None
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT * FROM console_users WHERE username=?', (username.strip().lower(),)).fetchone()
            if row is None:
                raise ConsoleAuthError('USER_NOT_FOUND', '找不到该用户', 404)
            current_roles = json.loads(row['roles'])
            next_roles = roles if roles is not None else current_roles
            if (PARTNER_ROLE in current_roles) != (PARTNER_ROLE in next_roles):
                raise ConsoleAuthError('INVALID_ROLES', '请分别创建合作身份和内部身份')
            next_active = active if active is not None else bool(row['active'])
            if row['active'] and 'owner' in current_roles and (not next_active or 'owner' not in next_roles):
                others = db.execute('SELECT roles FROM console_users WHERE active=1 AND id<>?', (row['id'],)).fetchall()
                if not any('owner' in json.loads(other['roles']) for other in others):
                    raise ConsoleAuthError('LAST_OWNER_REQUIRED', '至少保留一个启用的 owner 用户')
            db.execute('UPDATE console_users SET roles=?,active=?,password_hash=?,version=version+1 WHERE id=?',
                       (json.dumps(next_roles), int(next_active), encoded or row['password_hash'], row['id']))
            db.execute('DELETE FROM console_sessions WHERE user_id=?', (row['id'],))
            self._audit(db, 'user.update', actor='local-cli', target=row['id'])
            return _public(db.execute('SELECT * FROM console_users WHERE id=?', (row['id'],)).fetchone())

    def _login_attempt(self, username: str, peer: str) -> None:
        now, blocked = self.clock(), False
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('DELETE FROM console_login_limits WHERE started_at<?', (now - 300,))
            for key, window, limit in [('user:' + username, 300, 8), ('peer:' + peer, 60, 30)]:
                key_hash = _digest(key)
                row = db.execute('SELECT * FROM console_login_limits WHERE key_hash=?', (key_hash,)).fetchone()
                count = row['attempts'] + 1 if row and row['started_at'] > now - window else 1
                start = row['started_at'] if row and row['started_at'] > now - window else now
                blocked |= count > limit
                db.execute('INSERT OR REPLACE INTO console_login_limits VALUES(?,?,?)', (key_hash, start, count))
            if blocked:
                self._audit(db, 'login', result='rate_limited')
        if blocked:
            raise ConsoleAuthError('LOGIN_RATE_LIMITED', '尝试次数过多，请稍后再试', 429)

    def login(self, username: str, password: str, *, peer: str, partner: bool = False) -> dict:
        if not isinstance(username, str) or not isinstance(password, str) or len(username) > 64 or len(password) > 128:
            raise ConsoleAuthError('LOGIN_FAILED', '用户名或密码不正确', 401)
        username = username.strip().lower()
        self._login_attempt(username, peer)
        with self._db() as db:
            row = db.execute('SELECT * FROM console_users WHERE username=?', (username,)).fetchone()
        valid = _verify(password, row['password_hash'] if row else None)
        if row:
            roles = json.loads(row['roles'])
            valid = valid and (roles == [PARTNER_ROLE] if partner else PARTNER_ROLE not in roles)
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            current = db.execute('SELECT * FROM console_users WHERE username=?', (username,)).fetchone()
            if not valid or not row or not current or not current['active'] or current['version'] != row['version']:
                self._audit(db, 'login', result='denied')
                result = None
            else:
                token = secrets.token_urlsafe(32)
                expires = self.clock() + SESSION_SECONDS
                db.execute('DELETE FROM console_sessions WHERE expires_at<=?', (self.clock(),))
                db.execute('INSERT INTO console_sessions VALUES(?,?,?,?)', (_digest(token), current['id'], current['version'], expires))
                db.execute('DELETE FROM console_login_limits WHERE key_hash=?', (_digest('user:' + username),))
                self._audit(db, 'login', actor=current['id'])
                result = {'user': _public(current), 'session_token': token, 'csrf_token': csrf_for(token), 'expires_at': expires}
        if result is None:
            raise ConsoleAuthError('LOGIN_FAILED', '用户名或密码不正确', 401)
        return result

    def session(self, token: str | None) -> dict | None:
        if not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9_-]{43}', token):
            return None
        with self._db() as db:
            row = db.execute('SELECT u.*,s.expires_at FROM console_sessions s JOIN console_users u ON u.id=s.user_id '
                             'WHERE s.token_hash=? AND s.expires_at>? AND u.active=1 AND s.user_version=u.version',
                             (_digest(token), self.clock())).fetchone()
            return {'user': _public(row), 'csrf_token': csrf_for(token), 'expires_at': row['expires_at']} if row else None

    def logout(self, token: str) -> None:
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT user_id FROM console_sessions WHERE token_hash=?', (_digest(token),)).fetchone()
            db.execute('DELETE FROM console_sessions WHERE token_hash=?', (_digest(token),))
            if row:
                self._audit(db, 'logout', actor=row['user_id'])

    def audit(self, action: str, actor_id: str, *, result: str) -> None:
        with self._db() as db:
            self._audit(db, action, actor=actor_id, result=result)
