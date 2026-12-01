"""Durable claim for one browser publish attempt per content and account."""
from __future__ import annotations

from contextlib import closing, contextmanager
import json
from pathlib import Path
import sqlite3
import re
import time
from datetime import datetime, timezone
from uuid import uuid4
from typing import Any, Mapping
from packages.local_state.media_coordination import media_reference_guard
from .state import merge_job, POST_SUBMIT, ACTIVE, runtime_identity, process_state


_RETRYABLE = {"failed", "login_required", "operator_action_required"}
_TERMINAL = _RETRYABLE | POST_SUBMIT | ACTIVE | {'draft_prepared', 'verified'}


class BrowserPublishReservations:
    def __init__(self, path: Path) -> None:
        self.path = path

    @contextmanager
    def _coordinated_connection(self):
        # The coordinator precedes SQLite, including schema migration and commit.
        with media_reference_guard(self.path.parent):
            with closing(self._connect()) as connection:
                yield connection

    def _connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("""
            CREATE TABLE IF NOT EXISTS browser_publish_reservations (
                content_id TEXT NOT NULL,
                platform TEXT NOT NULL,
                account_id TEXT NOT NULL,
                state TEXT NOT NULL,
                job_id TEXT,
                result_json TEXT,
                PRIMARY KEY (content_id, platform, account_id)
            )
        """)
        connection.execute('BEGIN IMMEDIATE')
        columns = {row['name'] for row in connection.execute('PRAGMA table_info(browser_publish_reservations)')}
        for statement in Path(__file__).with_name('reservations_v2.sql').read_text().splitlines():
            column = statement.split(' ADD COLUMN ')[1].split()[0]
            if column not in columns:
                connection.execute(statement)
        connection.commit()
        return connection

    @staticmethod
    def _row(row) -> dict[str, Any] | None:
        if row is None:
            return None
        result = dict(row)
        result['result'] = json.loads(result.pop('result_json')) if result.get('result_json') else None
        result['owner'] = json.loads(result.pop('owner_json')) if result.get('owner_json') else {}
        result.pop('result_json', None); result.pop('owner_json', None)
        return result

    def get(self, key: tuple[str, str, str]) -> dict[str, Any] | None:
        with self._coordinated_connection() as connection:
            row = connection.execute(
                "SELECT * FROM browser_publish_reservations WHERE content_id=? AND platform=? AND account_id=?",
                key,
            ).fetchone()
        return self._row(row)

    def list_records(self, *, read_only: bool = False) -> list[dict[str, Any]]:
        if read_only:
            if not self.path.exists():
                return []
            manager = closing(sqlite3.connect(self.path.absolute().as_uri() + '?mode=ro', uri=True, timeout=10))
        else:
            manager = self._coordinated_connection()
        with manager as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                "SELECT * FROM browser_publish_reservations"
            ).fetchall()
        return [self._row(row) for row in rows]

    def reserve(self, key: tuple[str, str, str]) -> tuple[bool, dict[str, Any]]:
        """Claim an absent or proven pre-submit failure, atomically across requests."""
        with self._coordinated_connection() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT * FROM browser_publish_reservations WHERE content_id=? AND platform=? AND account_id=?",
                key,
            ).fetchone()
            record = self._row(row) or {}
            claimed = row is None or self.can_retry(record)
            attempt_id = uuid4().hex
            if row is None:
                connection.execute(
                    "INSERT INTO browser_publish_reservations (content_id,platform,account_id,state,attempt_id,protocol_version,owner_json,claimed_at) VALUES (?,?,?,'dispatching',?,2,?,?)",
                    (*key, attempt_id, json.dumps(runtime_identity()), time.time()),
                )
            elif claimed:
                connection.execute(
                    "UPDATE browser_publish_reservations SET state='dispatching',job_id=NULL,result_json=NULL,attempt_id=?,protocol_version=2,owner_json=?,claimed_at=? WHERE content_id=? AND platform=? AND account_id=?",
                    (attempt_id, json.dumps(runtime_identity()), time.time(), *key),
                )
            current = connection.execute(
                "SELECT * FROM browser_publish_reservations WHERE content_id=? AND platform=? AND account_id=?",
                key,
            ).fetchone()
        return claimed, self._row(current) or {}

    @staticmethod
    def can_retry(record: Mapping[str, Any]) -> bool:
        previous = record.get('result') or {}
        orphan = record.get('state') == 'dispatching' and not record.get('job_id') and record.get('protocol_version') == 2 and process_state(record.get('owner', {})) == 'stopped'
        return orphan or (record.get('state') in _RETRYABLE and not previous.get('requires_requery') and (previous.get('launch_not_started') is True or process_state(previous) == 'stopped'))

    def attach_job(self, key: tuple[str, str, str], job_id: str, attempt_id: str | None = None) -> None:
        with self._coordinated_connection() as connection, connection:
            changed = connection.execute(
                "UPDATE browser_publish_reservations SET job_id=? WHERE content_id=? AND platform=? AND account_id=? AND ((state='dispatching' AND job_id IS NULL) OR job_id=?) AND (? IS NULL OR attempt_id=?)",
                (job_id, *key, job_id, attempt_id, attempt_id),
            ).rowcount
            if changed != 1:
                raise ValueError('发布尝试已变化，不能绑定旧任务')

    def record_status(self, job_id: str, result: Mapping[str, Any]) -> None:
        state = str(result.get("status") or "")
        if state not in _TERMINAL:
            return
        with self._coordinated_connection() as connection, connection:
            connection.execute('BEGIN IMMEDIATE')
            rows = connection.execute(
                'SELECT content_id,platform,account_id,state,result_json FROM browser_publish_reservations WHERE job_id=?',
                (job_id,),
            ).fetchall()
            for content_id, platform, account_id, before, encoded in rows:
                previous = {**(json.loads(encoded) if encoded else {}), 'status': before}
                changes = dict(result)
                if changes.get('account_key', account_id) != account_id or changes.get('platform', platform) != platform or changes.get('job_id', job_id) != job_id:
                    changes = {'status':'submitted_unknown','requires_requery':True,'error':'原任务回执身份不一致'}
                merged = merge_job(previous, changes)
                connection.execute(
                    'UPDATE browser_publish_reservations SET state=?,result_json=? WHERE content_id=? AND platform=? AND account_id=? AND job_id=?',
                    (merged['status'], json.dumps(merged, ensure_ascii=False), content_id, platform, account_id, job_id),
                )

    def record_launch_failure(self, key: tuple[str, str, str], message: str, attempt_id: str | None = None) -> None:
        with self._coordinated_connection() as connection, connection:
            connection.execute(
                "UPDATE browser_publish_reservations SET state='failed',result_json=? WHERE content_id=? AND platform=? AND account_id=? AND state='dispatching' AND job_id IS NULL AND (? IS NULL OR attempt_id=?)",
                (json.dumps({"status": "failed", "error": message, "launch_not_started": True}, ensure_ascii=False), *key, attempt_id, attempt_id),
            )

    def confirm_published(self, job_id: str, *, external_id: str, note: str, actor_id: str) -> dict:
        if not isinstance(external_id, str) or not re.fullmatch(r'[A-Za-z0-9_:-]{1,200}', external_id) or not isinstance(note, str) or not 5 <= len(note.strip()) <= 1000:
            raise ValueError('请填写有效作品 ID 和 5–1000 字的核实说明')
        with self._coordinated_connection() as connection, connection:
            connection.execute('BEGIN IMMEDIATE')
            rows = connection.execute('SELECT * FROM browser_publish_reservations WHERE job_id=?', (job_id,)).fetchall()
            if len(rows) != 1:
                raise ValueError('找不到唯一的原发布任务')
            record = self._row(rows[0])
            if record['state'] == 'verified':
                if record['result']['external_id'] != external_id:
                    raise ValueError('已有核实记录，不能覆盖作品 ID')
                return record['result']
            result = {**(record['result'] or {}), 'job_id': job_id, 'status': 'verified', 'external_id': external_id,
                      'requires_requery': False, 'verification_source': 'operator_confirmation',
                      'confirmation': {'note': note.strip(), 'actor_id': actor_id, 'confirmed_at': datetime.now(timezone.utc).isoformat()}}
            connection.execute('UPDATE browser_publish_reservations SET state=?,result_json=? WHERE job_id=?', ('verified', json.dumps(result, ensure_ascii=False), job_id))
            return result


__all__ = ["BrowserPublishReservations"]
