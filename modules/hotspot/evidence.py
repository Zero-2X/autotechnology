"""Gather real public statements as verbatim quotes and verify each one.

A model may propose a quote and a URL.  This service re-fetches the URL and
requires the quote to appear verbatim in the readable page text.  Rows that
fail are retained with `quote_verified = 0` for audit but never fed to the AI
panel or the exported draft.
"""

from __future__ import annotations

import json
import re
import sqlite3
from threading import RLock
from typing import Any, Mapping, Sequence
from uuid import uuid4

from .candidate import FetchPort
from .domain import (
    EVIDENCE_SOURCE_TYPES,
    hash_json,
    now,
    optional_text,
    text,
    timestamp,
    uuid_text,
)
from .errors import HotspotError
from .infrastructure import initialize

MAX_QUOTES = 20
MIN_QUOTE_LENGTH = 6
GATE_STATUSES = frozenset({"verified", "promoted"})
_LATIN_CHAR = re.compile(r"[A-Za-z]")


def _normalize(value: str) -> str:
    return " ".join(value.split())


def _quote_present(quote: str, body: str) -> bool:
    """True only when the quote appears as a whole phrase, not a fragment.

    - Too-short quotes are never accepted: they are indistinguishable from
      incidental common substrings.
    - Latin-containing quotes must match on word boundaries so `cat` does not
      match inside `category`.
    - Pure-CJK quotes have no word boundaries, so a substring match is used;
      the length floor is what keeps it specific.
    """
    normalized_quote = _normalize(quote)
    normalized_body = _normalize(body)
    if len(normalized_quote) < MIN_QUOTE_LENGTH:
        return False
    if _LATIN_CHAR.search(normalized_quote):
        pattern = r"(?<!\w)" + re.escape(normalized_quote) + r"(?!\w)"
        return re.search(pattern, normalized_body) is not None
    return normalized_quote in normalized_body


class ExpertEvidenceService:
    def __init__(self, database: str, *, fetcher: FetchPort) -> None:
        self._fetcher = fetcher
        self._connection = sqlite3.connect(
            str(database), timeout=30, check_same_thread=False,
        )
        self._connection.execute("PRAGMA foreign_keys=ON")
        self._connection.row_factory = sqlite3.Row
        initialize(self._connection)
        self._lock = RLock()

    def close(self) -> None:
        self._connection.close()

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
        self, org: str, hotspot_id: str, event_type: str, payload: dict[str, Any],
    ) -> int:
        sequence = self._connection.execute(
            "SELECT COALESCE(MAX(sequence), 0) + 1 FROM hotspot_events "
            "WHERE org_id = ? AND hotspot_id = ?",
            (org, hotspot_id),
        ).fetchone()[0]
        self._connection.execute(
            "INSERT INTO hotspot_events "
            "(event_id, org_id, hotspot_id, event_type, sequence, envelope) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (str(uuid4()), org, hotspot_id, event_type, sequence,
             json.dumps(payload, ensure_ascii=False, sort_keys=True)),
        )
        return sequence

    # -- commands ------------------------------------------------------------

    def gather(
        self, *, org_id: object, actor_id: object, trace_id: str,
        idempotency_key: str, hotspot_id: object,
        quotes: Sequence[Mapping[str, Any]],
    ) -> dict[str, Any]:
        tenant, actor = uuid_text(org_id, "org_id"), uuid_text(actor_id, "actor_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        trace = text(trace_id, "trace_id", 256)
        key = text(idempotency_key, "idempotency_key", 200)
        if (isinstance(quotes, (str, bytes)) or not isinstance(quotes, Sequence)
                or not 1 <= len(quotes) <= MAX_QUOTES):
            raise HotspotError(
                "INVALID_HOTSPOT_COMMAND",
                f"quotes must contain 1 to {MAX_QUOTES} items",
            )
        normalized = [self._normalize_quote(raw) for raw in quotes]
        digest = hash_json({"hotspot_id": identity, "quotes": normalized})
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                prior = self._prior(tenant, key, digest)
                if prior is not None:
                    self._connection.commit()
                    return prior
                row = self._connection.execute(
                    "SELECT status FROM hotspot_candidates WHERE org_id = ? AND id = ?",
                    (tenant, identity),
                ).fetchone()
                if row is None:
                    raise HotspotError(
                        "HOTSPOT_NOT_FOUND", "hotspot candidate does not exist",
                    )
                if row["status"] not in GATE_STATUSES:
                    raise HotspotError(
                        "PIPELINE_GATE_BLOCKED",
                        "expert evidence gathering requires a verified hotspot",
                    )
                stored: list[dict[str, Any]] = []
                for quote in normalized:
                    record = dict(quote)
                    record.update({
                        "id": str(uuid4()), "org_id": tenant, "hotspot_id": identity,
                        "quote_verified": 0, "verify_error": None,
                        "fetched_hash": None, "captured_at": now(),
                    })
                    try:
                        snapshot = self._fetcher(quote["source_url"])
                    except Exception as exc:  # any fetch failure fails this quote closed
                        record["verify_error"] = (
                            getattr(exc, "code", None) or "SOURCE_FETCH_FAILED"
                        )
                    else:
                        body = str(snapshot.get("excerpt") or "")
                        if _quote_present(quote["claim_quote"], body):
                            record["quote_verified"] = 1
                            record["fetched_hash"] = snapshot.get("content_hash")
                        else:
                            record["verify_error"] = "QUOTE_NOT_FOUND_IN_PAGE"
                    self._connection.execute(
                        "INSERT INTO hotspot_evidence "
                        "(id, org_id, hotspot_id, source_url, quote_verified, payload, captured_at) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (record["id"], tenant, identity, record["source_url"],
                         record["quote_verified"],
                         json.dumps(record, ensure_ascii=False, sort_keys=True),
                         record["captured_at"]),
                    )
                    stored.append({**record, "quote_verified": bool(record["quote_verified"])})
                self._emit(
                    tenant, identity, "hotspot.evidence_gathered",
                    {
                        "hotspot_id": identity,
                        "at": now(),
                        "verified": sum(1 for row in stored if row["quote_verified"]),
                        "total": len(stored),
                    },
                )
                response = {"evidence": stored}
                self._save_command(tenant, key, digest, actor, trace, response)
                self._connection.commit()
                return response
            except BaseException:
                self._connection.rollback()
                raise

    # -- reads ---------------------------------------------------------------

    @staticmethod
    def _row_response(row: sqlite3.Row) -> dict[str, Any]:
        payload = json.loads(row["payload"])
        return {**payload, "quote_verified": bool(payload["quote_verified"])}

    def list(self, *, org_id: object, hotspot_id: object) -> list[dict[str, Any]]:
        tenant = uuid_text(org_id, "org_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        with self._lock:
            rows = self._connection.execute(
                "SELECT payload FROM hotspot_evidence "
                "WHERE org_id = ? AND hotspot_id = ? ORDER BY captured_at, id",
                (tenant, identity),
            ).fetchall()
        return [self._row_response(row) for row in rows]

    def verified(self, *, org_id: object, hotspot_id: object) -> list[dict[str, Any]]:
        tenant = uuid_text(org_id, "org_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        with self._lock:
            rows = self._connection.execute(
                "SELECT payload FROM hotspot_evidence "
                "WHERE org_id = ? AND hotspot_id = ? AND quote_verified = 1 "
                "ORDER BY captured_at, id",
                (tenant, identity),
            ).fetchall()
        return [self._row_response(row) for row in rows]

    # -- helpers -------------------------------------------------------------

    @staticmethod
    def _normalize_quote(raw: object) -> dict[str, Any]:
        if not isinstance(raw, Mapping):
            raise HotspotError("INVALID_HOTSPOT_COMMAND", "quote must be an object")
        source_type = raw.get("source_type", "other")
        if not isinstance(source_type, str) or source_type not in EVIDENCE_SOURCE_TYPES:
            raise HotspotError(
                "INVALID_EVIDENCE_SOURCE_TYPE",
                f"source_type must be one of {sorted(EVIDENCE_SOURCE_TYPES)}",
            )
        claim_quote = text(raw.get("claim_quote"), "claim_quote", 1200)
        if len(claim_quote) < MIN_QUOTE_LENGTH:
            raise HotspotError(
                "INVALID_HOTSPOT_COMMAND",
                f"claim_quote must be at least {MIN_QUOTE_LENGTH} characters",
            )
        return {
            "speaker": text(raw.get("speaker"), "speaker", 120),
            "speaker_role": optional_text(raw.get("speaker_role"), "speaker_role", 160),
            "speaker_org": optional_text(raw.get("speaker_org"), "speaker_org", 160),
            "claim_quote": claim_quote,
            "source_url": text(raw.get("source_url"), "source_url", 2048),
            "source_type": source_type,
            "published_at": timestamp(raw.get("published_at"), "published_at", optional=True),
        }


__all__ = ["ExpertEvidenceService"]
