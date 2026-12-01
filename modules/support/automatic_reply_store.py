"""One-time authorization and durable attempt claims for browser replies."""
from __future__ import annotations

from contextlib import closing
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
from uuid import uuid4
from zoneinfo import ZoneInfo


class AutomaticReplyStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def _connect(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        db.executescript('''
            CREATE TABLE IF NOT EXISTS reply_authorizations (
                id TEXT PRIMARY KEY, account_id TEXT NOT NULL, thread_id TEXT NOT NULL,
                message_id TEXT NOT NULL, reply_hash TEXT NOT NULL, context_json TEXT NOT NULL,
                evidence_json TEXT NOT NULL, created_at TEXT NOT NULL, expires_at TEXT NOT NULL,
                status TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS reply_attempts (
                id TEXT PRIMARY KEY, authorization_id TEXT NOT NULL UNIQUE,
                account_id TEXT NOT NULL, thread_id TEXT NOT NULL, message_id TEXT NOT NULL,
                attempted_at TEXT NOT NULL, status TEXT NOT NULL, job_id TEXT,
                UNIQUE(account_id, message_id)
            );
            CREATE INDEX IF NOT EXISTS reply_attempts_account_time
                ON reply_attempts(account_id, attempted_at);
            CREATE INDEX IF NOT EXISTS reply_attempts_thread_time
                ON reply_attempts(account_id, thread_id, attempted_at);
        ''')
        return db

    @staticmethod
    def _reply_hash(reply: str) -> str:
        return sha256(reply.encode('utf-8')).hexdigest()

    def issue(self, *, account_id: str, thread_id: str, message_id: str,
              reply: str, context: dict, evidence: list, now: datetime | None = None) -> str:
        if not all(isinstance(value, str) and value.strip() for value in (account_id, thread_id, message_id, reply)):
            raise ValueError('reply authorization fields are required')
        if not re.fullmatch(r'[A-Za-z0-9._:-]{1,200}', message_id):
            raise ValueError('a stable platform message ID is required')
        if not isinstance(context, dict) or not context.get('knowledge_core_id') or not context.get('knowledge_core_version_id'):
            raise ValueError('verified KnowledgeCore context is required')
        if not isinstance(evidence, list) or not evidence:
            raise ValueError('verified evidence citations are required')
        current = now or datetime.now(timezone.utc)
        if current.tzinfo is None:
            current = current.replace(tzinfo=timezone.utc)
        authorization_id = 'rpa-' + uuid4().hex
        created_at = current.astimezone(timezone.utc).isoformat()
        expires_at = (current.astimezone(timezone.utc) + timedelta(minutes=15)).isoformat()
        with closing(self._connect()) as db, db:
            db.execute('''INSERT INTO reply_authorizations
                (id,account_id,thread_id,message_id,reply_hash,context_json,evidence_json,created_at,expires_at,status)
                VALUES(?,?,?,?,?,?,?,?,?,'issued')''', (
                authorization_id, account_id, thread_id, message_id, self._reply_hash(reply),
                json.dumps(context, ensure_ascii=False, separators=(',', ':'), allow_nan=False),
                json.dumps(evidence, ensure_ascii=False, separators=(',', ':'), allow_nan=False),
                created_at, expires_at,
            ))
        return authorization_id

    def claim(self, authorization_id: str, *, account_id: str, thread_id: str,
              message_id: str, reply: str, daily_limit: int,
              interval_seconds: int, timezone_name: str,
              now: datetime | None = None) -> tuple[bool, str | None]:
        current = now or datetime.now(timezone.utc)
        if current.tzinfo is None:
            current = current.replace(tzinfo=timezone.utc)
        current_utc = current.astimezone(timezone.utc)
        zone = ZoneInfo(timezone_name)
        with closing(self._connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            authorization = db.execute('SELECT * FROM reply_authorizations WHERE id=?', (authorization_id,)).fetchone()
            if not authorization or authorization['status'] != 'issued':
                return False, 'authorization_unavailable'
            if datetime.fromisoformat(authorization['expires_at']) <= current_utc:
                db.execute("UPDATE reply_authorizations SET status='expired' WHERE id=?", (authorization_id,))
                return False, 'authorization_expired'
            if (authorization['account_id'] != account_id or authorization['thread_id'] != thread_id or
                    authorization['message_id'] != message_id or authorization['reply_hash'] != self._reply_hash(reply)):
                return False, 'authorization_mismatch'
            if db.execute('SELECT 1 FROM reply_attempts WHERE account_id=? AND message_id=?', (account_id, message_id)).fetchone():
                return False, 'message_already_claimed'
            attempts = [datetime.fromisoformat(row[0]) for row in db.execute(
                'SELECT attempted_at FROM reply_attempts WHERE account_id=?', (account_id,))]
            thread_attempts = [datetime.fromisoformat(row[0]) for row in db.execute(
                'SELECT attempted_at FROM reply_attempts WHERE account_id=? AND thread_id=?', (account_id, thread_id))]
            local_day = current_utc.astimezone(zone).date()
            if sum(stamp.astimezone(zone).date() == local_day for stamp in attempts) >= daily_limit:
                return False, 'daily_reply_limit'
            if thread_attempts and (current_utc - max(thread_attempts)).total_seconds() < interval_seconds:
                return False, 'thread_reply_cooldown'
            attempt_id = 'rpa-attempt-' + uuid4().hex
            db.execute('''INSERT INTO reply_attempts
                (id,authorization_id,account_id,thread_id,message_id,attempted_at,status)
                VALUES(?,?,?,?,?,?,'dispatching')''', (
                attempt_id, authorization_id, account_id, thread_id, message_id, current_utc.isoformat(),
            ))
            db.execute("UPDATE reply_authorizations SET status='claimed' WHERE id=?", (authorization_id,))
        return True, attempt_id

    def get_authorization(self, authorization_id: str) -> dict | None:
        with closing(self._connect()) as db:
            row = db.execute('SELECT * FROM reply_authorizations WHERE id=?', (authorization_id,)).fetchone()
        if not row:
            return None
        result = dict(row)
        result['context'] = json.loads(result.pop('context_json'))
        result['evidence'] = json.loads(result.pop('evidence_json'))
        return result

    def attach_job(self, authorization_id: str, job_id: str) -> bool:
        """Bind a claimed attempt before its command can reach a browser worker."""
        if not isinstance(job_id,str) or not job_id:return False
        with closing(self._connect()) as db, db:
            return db.execute('''UPDATE reply_attempts SET job_id=?
                WHERE authorization_id=? AND status='dispatching' AND job_id IS NULL''',
                (job_id,authorization_id)).rowcount==1

    def begin_send(self, authorization_id: str, job_id: str, *, now: datetime | None = None) -> bool:
        """Durably close the retry boundary BEFORE the only permitted click."""
        current=now or datetime.now(timezone.utc)
        if current.tzinfo is None:current=current.replace(tzinfo=timezone.utc)
        with closing(self._connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT status,expires_at FROM reply_authorizations WHERE id=?',(authorization_id,)).fetchone()
            if not row or row['status']!='claimed' or datetime.fromisoformat(row['expires_at'])<=current:return False
            return db.execute('''UPDATE reply_attempts SET status='outcome_unknown'
                WHERE authorization_id=? AND job_id=? AND status='dispatching' ''',
                (authorization_id,job_id)).rowcount==1

    def release_pre_click(self, authorization_id: str, *, job_id: str | None = None) -> bool:
        """Release only a known pre-click block; unknown outcomes remain claimed."""
        with closing(self._connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT id,job_id FROM reply_attempts WHERE authorization_id=? AND status=?',
                             (authorization_id, 'dispatching')).fetchone()
            if not row or row['job_id']!=job_id:
                return False
            db.execute('DELETE FROM reply_attempts WHERE id=?', (row['id'],))
            db.execute("UPDATE reply_authorizations SET status='issued' WHERE id=?", (authorization_id,))
        return True

    def mark_outcome_unknown(self, authorization_id: str, job_id: str | None = None) -> bool:
        with closing(self._connect()) as db, db:
            return db.execute('''UPDATE reply_attempts SET status='outcome_unknown'
                WHERE authorization_id=? AND job_id IS ? AND status='dispatching' ''', (authorization_id, job_id)).rowcount == 1


__all__ = ['AutomaticReplyStore']
