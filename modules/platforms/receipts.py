"""Durable, credential-free receipts for outbound platform publish calls."""
from __future__ import annotations

import json
from contextlib import closing
from pathlib import Path
import sqlite3
from typing import Any, Mapping


class PublishReceiptStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def _connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=10)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS publish_receipts (
                content_id TEXT NOT NULL,
                platform TEXT NOT NULL,
                account_id TEXT NOT NULL,
                approval_revision TEXT NOT NULL,
                state TEXT NOT NULL,
                result_json TEXT,
                PRIMARY KEY (content_id, platform, account_id, approval_revision)
            )
        """)
        return connection

    def get(self, key: tuple[str, str, str, str]) -> dict[str, Any] | None:
        with closing(self._connect()) as connection, connection:
            row = connection.execute(
                "SELECT state, result_json FROM publish_receipts WHERE content_id=? AND platform=? AND account_id=? AND approval_revision=?",
                key,
            ).fetchone()
        return {"state": row[0], "result": json.loads(row[1]) if row[1] else None} if row else None

    def reserve(self, key: tuple[str, str, str, str]) -> tuple[bool, dict[str, Any]]:
        with closing(self._connect()) as connection, connection:
            cursor = connection.execute(
                "INSERT OR IGNORE INTO publish_receipts (content_id, platform, account_id, approval_revision, state) VALUES (?, ?, ?, ?, 'dispatching')",
                key,
            )
            created = cursor.rowcount == 1
            row = connection.execute(
                "SELECT state, result_json FROM publish_receipts WHERE content_id=? AND platform=? AND account_id=? AND approval_revision=?",
                key,
            ).fetchone()
        return created, {"state": row[0], "result": json.loads(row[1]) if row[1] else None}

    def finish(self, key: tuple[str, str, str, str], result: Mapping[str, Any]) -> None:
        with closing(self._connect()) as connection, connection:
            connection.execute(
                "UPDATE publish_receipts SET state='submitted', result_json=? WHERE content_id=? AND platform=? AND account_id=? AND approval_revision=? AND state='dispatching'",
                (json.dumps(dict(result), ensure_ascii=False), *key),
            )

    def mark_uncertain(self, key: tuple[str, str, str, str], partial_external_ids: list[str] | None = None) -> None:
        details = {"partial_external_ids": partial_external_ids} if partial_external_ids else None
        with closing(self._connect()) as connection, connection:
            connection.execute(
                "UPDATE publish_receipts SET state='outcome_unknown', result_json=? WHERE content_id=? AND platform=? AND account_id=? AND approval_revision=? AND state='dispatching'",
                (json.dumps(details) if details else None, *key),
            )

    def record_verification(self, key: tuple[str, str, str, str], verification: Mapping[str, Any]) -> bool:
        """Persist a read-only platform status check without replacing the original ID."""
        next_state = {"processing": "submitted", "published": "verified", "failed": "failed"}.get(str(verification.get("status")))
        if not next_state:
            return False
        with closing(self._connect()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT state, result_json FROM publish_receipts WHERE content_id=? AND platform=? AND account_id=? AND approval_revision=?",
                key,
            ).fetchone()
            if not row or row[0] != "submitted" or not row[1]:
                return False
            result = json.loads(row[1])
            result["verification"] = dict(verification)
            connection.execute(
                "UPDATE publish_receipts SET state=?, result_json=? WHERE content_id=? AND platform=? AND account_id=? AND approval_revision=?",
                (next_state, json.dumps(result, ensure_ascii=False), *key),
            )
        return True

    def list_receipts(self) -> list[dict[str, Any]]:
        with closing(self._connect()) as connection, connection:
            rows = connection.execute(
                "SELECT content_id, platform, account_id, approval_revision, state, result_json FROM publish_receipts ORDER BY rowid"
            ).fetchall()
        return [
            {
                "content_id": row[0], "platform": row[1], "account_id": row[2],
                "approval_revision": row[3], "state": row[4],
                "result": json.loads(row[5]) if row[5] else None,
            }
            for row in rows
        ]


__all__ = ["PublishReceiptStore"]
