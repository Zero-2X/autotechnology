"""Shared sqlite + idempotency + append-only event scaffold.

Both hotspot services write through the same tables with the same concurrency
discipline.  This mixin owns that scaffold so each service only carries its own
domain logic.  It is intentionally private: it is not part of the module API.
"""

from __future__ import annotations

from contextlib import contextmanager
import json
import sqlite3
from threading import RLock
from typing import Any, Iterator
from uuid import uuid4

from .domain import hash_json, now
from .errors import HotspotError
from .infrastructure import initialize


class HotspotStore:
    """Shared sqlite + idempotency + append-only event scaffold."""

    def __init__(self, database: str) -> None:
        self._connection = sqlite3.connect(
            str(database), timeout=30, check_same_thread=False,
        )
        self._connection.execute("PRAGMA foreign_keys=ON")
        self._connection.row_factory = sqlite3.Row
        initialize(self._connection)
        self._lock = RLock()

    def close(self) -> None:
        self._connection.close()

    @contextmanager
    def transaction(self) -> Iterator[None]:
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                yield
                self._connection.commit()
            except BaseException:
                self._connection.rollback()
                raise

    # -- command bookkeeping -------------------------------------------------

    def _prior(self, org: str, key: str, digest: str) -> dict[str, Any] | None:
        row = self._connection.execute(
            "SELECT payload_hash, response FROM hotspot_commands "
            "WHERE org_id = ? AND idempotency_key = ?",
            (org, key),
        ).fetchone()
        if row is None:
            return None
        if row["payload_hash"] != digest:
            raise HotspotError(
                "IDEMPOTENCY_KEY_REUSED", "command payload differs from prior request",
            )
        return json.loads(row["response"])

    def _save_command(
        self, org: str, key: str, digest: str, actor: str, trace: str,
        response: dict[str, Any],
    ) -> None:
        self._connection.execute(
            "INSERT INTO hotspot_commands "
            "(org_id, idempotency_key, payload_hash, actor_id, trace_id, response) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (org, key, digest, actor, trace,
             json.dumps(response, ensure_ascii=False, sort_keys=True)),
        )

    def _emit(
        self, *, org_id: str, hotspot_id: str, actor_id: str, trace_id: str,
        idempotency_key: str, event_type: str, payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Append a full-envelope event and return the envelope that was stored.

        The aggregate version is the candidate's current stored version; every
        caller emits after the row it describes has been inserted or updated in
        the same transaction.
        """
        version = self._connection.execute(
            "SELECT version FROM hotspot_candidates WHERE org_id = ? AND id = ?",
            (org_id, hotspot_id),
        ).fetchone()[0]
        envelope = {
            "event_id": str(uuid4()),
            "event_type": event_type,
            "event_schema_version": 1,
            "occurred_at": now(),
            "org_id": org_id,
            "trace_id": trace_id,
            "aggregate_type": "HotspotCandidate",
            "aggregate_id": hotspot_id,
            "aggregate_version": version,
            "actor_type": "user",
            "actor_id": actor_id,
            "idempotency_key": idempotency_key,
            "payload": payload,
            "payload_hash": hash_json(payload),
        }
        sequence = self._connection.execute(
            "SELECT COALESCE(MAX(sequence), 0) + 1 FROM hotspot_events "
            "WHERE org_id = ? AND hotspot_id = ?",
            (org_id, hotspot_id),
        ).fetchone()[0]
        self._connection.execute(
            "INSERT INTO hotspot_events "
            "(event_id, org_id, hotspot_id, event_type, sequence, envelope) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (envelope["event_id"], org_id, hotspot_id, event_type, sequence,
             json.dumps(envelope, ensure_ascii=False, sort_keys=True)),
        )
        return envelope
