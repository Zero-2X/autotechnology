"""Durable claim for one browser publish attempt per content and account."""
from __future__ import annotations

from contextlib import closing
import json
from pathlib import Path
import sqlite3
from typing import Any, Mapping


_RETRYABLE = {"failed", "login_required", "operator_action_required"}
_TERMINAL = _RETRYABLE | {"publish_submitted", "submitted_unknown", "verification_required"}


class BrowserPublishReservations:
    def __init__(self, path: Path) -> None:
        self.path = path

    def _connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=10)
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
        return connection

    @staticmethod
    def _row(row: tuple[str, str | None, str | None] | None) -> dict[str, Any] | None:
        return {"state": row[0], "job_id": row[1], "result": json.loads(row[2]) if row[2] else None} if row else None

    def get(self, key: tuple[str, str, str]) -> dict[str, Any] | None:
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT state, job_id, result_json FROM browser_publish_reservations WHERE content_id=? AND platform=? AND account_id=?",
                key,
            ).fetchone()
        return self._row(row)

    def list_records(self) -> list[dict[str, Any]]:
        with closing(self._connect()) as connection:
            rows = connection.execute(
                "SELECT content_id,platform,account_id,state,job_id FROM browser_publish_reservations"
            ).fetchall()
        return [dict(zip(('content_id','platform','account_id','state','job_id'), row)) for row in rows]

    def reserve(self, key: tuple[str, str, str]) -> tuple[bool, dict[str, Any]]:
        """Claim an absent or proven pre-submit failure, atomically across requests."""
        with closing(self._connect()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT state FROM browser_publish_reservations WHERE content_id=? AND platform=? AND account_id=?",
                key,
            ).fetchone()
            claimed = row is None or row[0] in _RETRYABLE
            if row is None:
                connection.execute(
                    "INSERT INTO browser_publish_reservations (content_id,platform,account_id,state) VALUES (?,?,?,'dispatching')",
                    key,
                )
            elif claimed:
                connection.execute(
                    "UPDATE browser_publish_reservations SET state='dispatching',job_id=NULL,result_json=NULL WHERE content_id=? AND platform=? AND account_id=?",
                    key,
                )
            current = connection.execute(
                "SELECT state, job_id, result_json FROM browser_publish_reservations WHERE content_id=? AND platform=? AND account_id=?",
                key,
            ).fetchone()
        return claimed, self._row(current) or {}

    def attach_job(self, key: tuple[str, str, str], job_id: str) -> None:
        with closing(self._connect()) as connection, connection:
            connection.execute(
                "UPDATE browser_publish_reservations SET job_id=? WHERE content_id=? AND platform=? AND account_id=? AND state='dispatching'",
                (job_id, *key),
            )

    def record_status(self, job_id: str, result: Mapping[str, Any]) -> None:
        state = str(result.get("status") or "")
        if state not in _TERMINAL:
            return
        with closing(self._connect()) as connection, connection:
            connection.execute(
                "UPDATE browser_publish_reservations SET state=?,result_json=? WHERE job_id=? AND state IN ('dispatching','verification_required')",
                (state, json.dumps(dict(result), ensure_ascii=False), job_id),
            )

    def record_launch_failure(self, key: tuple[str, str, str], message: str) -> None:
        with closing(self._connect()) as connection, connection:
            connection.execute(
                "UPDATE browser_publish_reservations SET state='failed',result_json=? WHERE content_id=? AND platform=? AND account_id=? AND state='dispatching' AND job_id IS NULL",
                (json.dumps({"status": "failed", "error": message}, ensure_ascii=False), *key),
            )


__all__ = ["BrowserPublishReservations"]
