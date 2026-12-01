"""Durable public-comment receipts for the local, account-scoped browser worker."""
from __future__ import annotations
from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
from zoneinfo import ZoneInfo


class BrowserReplyStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def _connect(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        db.executescript('''
            CREATE TABLE IF NOT EXISTS comments (
                account_id TEXT, comment_id TEXT, video_id TEXT, content_id TEXT,
                author TEXT, message TEXT, reply_count INTEGER, status TEXT,
                reply TEXT, reply_id TEXT, reason TEXT, attempted_at TEXT, updated_at TEXT,
                PRIMARY KEY(account_id,comment_id));
            CREATE TABLE IF NOT EXISTS comment_jobs (
                id TEXT PRIMARY KEY, account_id TEXT, status TEXT, started_at TEXT,
                updated_at TEXT, result TEXT, pid INTEGER);
        ''')
        return db

    def ingest(self, account_id, content_id, comment):
        with closing(self._connect()) as db, db:
            db.execute('''INSERT INTO comments
                (account_id,comment_id,video_id,content_id,author,message,reply_count,status,updated_at)
                VALUES(?,?,?,?,?,?,?,'pending',?) ON CONFLICT(account_id,comment_id) DO UPDATE SET
                reply_count=excluded.reply_count,updated_at=excluded.updated_at''',
                (account_id, comment['id'], comment['video_id'], content_id, comment['author'],
                 comment['text'], comment.get('reply_count') or 0, self.now()))

    @staticmethod
    def now():
        return datetime.now(timezone.utc).isoformat()

    def comments(self, account_id=None):
        with closing(self._connect()) as db:
            rows = db.execute('SELECT * FROM comments WHERE account_id=? ORDER BY updated_at DESC LIMIT 300', (account_id,)) if account_id else db.execute('SELECT * FROM comments ORDER BY updated_at DESC LIMIT 500')
            return [dict(row) for row in rows]

    def latest_verified_reply(self):
        with closing(self._connect()) as db:
            row = db.execute("""SELECT * FROM comments WHERE status='verified'
                                ORDER BY attempted_at DESC, rowid DESC LIMIT 1""").fetchone()
            return dict(row) if row else None

    def update(self, account_id, comment_id, status, **fields):
        allowed = {'reply', 'reply_id', 'reason'}
        if fields.keys() - allowed:
            raise ValueError('unsupported receipt fields')
        values = {'status': status, 'updated_at': self.now(), **fields}
        with closing(self._connect()) as db, db:
            db.execute(f"UPDATE comments SET {','.join(k+'=?' for k in values)} WHERE account_id=? AND comment_id=?", (*values.values(), account_id, comment_id))

    def claim(self, account_id, comment_id, reply, *, daily_limit, interval, timezone_name, now=None):
        """Reserve before clicking; ambiguous sends never become retryable."""
        now = now or datetime.now(timezone.utc)
        with closing(self._connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT status FROM comments WHERE account_id=? AND comment_id=?', (account_id, comment_id)).fetchone()
            if not row or row['status'] not in {'pending', 'deferred'}:
                return False, 'already_handled'
            stamps = [datetime.fromisoformat(r[0]) for r in db.execute('SELECT attempted_at FROM comments WHERE account_id=? AND attempted_at IS NOT NULL', (account_id,))]
            zone = ZoneInfo(timezone_name)
            if sum(s.astimezone(zone).date() == now.astimezone(zone).date() for s in stamps) >= daily_limit:
                return False, 'daily_reply_limit'
            if stamps and (now - max(stamps)).total_seconds() < interval:
                return False, 'reply_interval'
            db.execute("UPDATE comments SET status='dispatching',reply=?,attempted_at=?,updated_at=? WHERE account_id=? AND comment_id=?", (reply, now.isoformat(), now.isoformat(), account_id, comment_id))
        return True, None

    def release_unattempted(self,account_id,comment_id):
        """Only the pre-click policy gate may release a claim proven not sent."""
        with closing(self._connect()) as db, db:
            return db.execute("UPDATE comments SET status='deferred',attempted_at=NULL,reason=?,updated_at=? WHERE account_id=? AND comment_id=? AND status='dispatching' AND reply_id IS NULL",
                ('点击前被运营规则拦截，未尝试发送',self.now(),account_id,comment_id)).rowcount==1

    def start_job(self, job_id, account_id):
        self.recover_interrupted_jobs()
        with closing(self._connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute("SELECT 1 FROM comment_jobs WHERE account_id=? AND status IN ('launching','running')", (account_id,)).fetchone():
                return False
            db.execute('INSERT INTO comment_jobs VALUES(?,?,?,?,?,?,NULL)', (job_id, account_id, 'launching', self.now(), self.now(), '{}'))
        return True

    def recover_interrupted_jobs(self):
        """A dead worker may be restarted; its send claims remain non-retryable."""
        for job in self.jobs():
            if job['status'] not in {'running', 'launching'}: continue
            age = (datetime.now(timezone.utc) - datetime.fromisoformat(job['updated_at'])).total_seconds()
            if job['pid'] is None:
                alive = age < 120
            elif os.name == 'nt':
                import ctypes
                kernel = ctypes.WinDLL('kernel32', use_last_error=True)
                kernel.OpenProcess.restype = ctypes.c_void_p
                handle = kernel.OpenProcess(0x1000, False, job['pid'])
                if handle:
                    code = ctypes.c_ulong()
                    kernel.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
                    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
                    alive = bool(kernel.GetExitCodeProcess(handle, ctypes.byref(code))) and code.value == 259
                    kernel.CloseHandle(handle)
                else:
                    alive = ctypes.get_last_error() == 5  # permission denied is not proof of death
            else:
                try: os.kill(job['pid'], 0); alive = True
                except ProcessLookupError: alive = False
                except PermissionError: alive = True
            if not alive:
                self.update_job(job['id'], 'interrupted', {'reason': '评论进程已退出；已发送状态保留，下一次先回查'})

    def update_job(self, job_id, status, result=None, pid=None):
        with closing(self._connect()) as db, db:
            db.execute('UPDATE comment_jobs SET status=?,updated_at=?,result=?,pid=COALESCE(?,pid) WHERE id=?', (status, self.now(), json.dumps(result or {}, ensure_ascii=False), pid, job_id))

    def jobs(self):
        with closing(self._connect()) as db:
            rows = db.execute('SELECT * FROM comment_jobs ORDER BY started_at DESC LIMIT 100')
            return [{**dict(row), 'result': json.loads(row['result'])} for row in rows]
