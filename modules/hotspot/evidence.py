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
from typing import Any, Mapping, Sequence
from uuid import uuid4

from ._store import HotspotStore
from .domain import (
    EVIDENCE_SOURCE_TYPES,
    PANEL_GATE_STATUSES,
    hash_json,
    now,
    optional_text,
    text,
    timestamp,
    uuid_text,
)
from .errors import HotspotError
from .ports import FetchPort

MAX_QUOTES = 20
MIN_QUOTE_LENGTH = 6
MAX_QUOTE_LENGTH = 1200
_ASCII_WORD_CHAR = re.compile(r"[0-9A-Za-z_]")


def _normalize(value: str) -> str:
    return " ".join(value.split())


def _word_edge(char: str) -> bool:
    return bool(_ASCII_WORD_CHAR.fullmatch(char))


def _display(value: object) -> str | None:
    """Best-effort display text for a field that may have failed validation."""
    if value is None:
        return None
    if isinstance(value, str):
        return value.strip() or None
    return str(value)


class _FetchFailure(Exception):
    """Marks a fetch that produced something unusable but raised nothing."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _quote_present(quote: str, body: str) -> bool:
    """True only when the quote appears as a whole phrase, not a fragment.

    - Too-short quotes are never accepted: they are indistinguishable from
      incidental common substrings.
    - An edge that is an ASCII word character must sit on a word boundary so
      `categor` does not match inside `category`.  `\\w` is deliberately not
      used: in Unicode mode it also matches CJK, which would make every quote
      adjacent to CJK text unmatchable.
    - Edges that are not ASCII word characters (for example CJK) have no word
      boundary, so they are matched literally; the length floor is what keeps
      a pure-CJK match specific.
    """
    normalized_quote = _normalize(quote)
    normalized_body = _normalize(body)
    if len(normalized_quote) < MIN_QUOTE_LENGTH:
        return False
    left = r"(?<![0-9A-Za-z_])" if _word_edge(normalized_quote[0]) else ""
    right = r"(?![0-9A-Za-z_])" if _word_edge(normalized_quote[-1]) else ""
    pattern = left + re.escape(normalized_quote) + right
    return re.search(pattern, normalized_body) is not None


class ExpertEvidenceService(HotspotStore):
    def __init__(self, database: str, *, fetcher: FetchPort) -> None:
        self._fetcher = fetcher
        super().__init__(database)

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
        # Hash only the caller-supplied fields, so the digest is independent of
        # the verification bookkeeping and stays stable across replays.
        digest = hash_json({
            "hotspot_id": identity,
            "quotes": [
                {k: v for k, v in quote.items()
                 if k not in {"verify_error", "verify_detail"}}
                for quote in normalized
            ],
        })
        # Replays must never touch the network, so the read-only idempotency
        # and gate checks run before any fetch and before the write lock.  The
        # lock is still held for these reads because one connection is shared
        # across threads; only the network work happens outside it.
        with self._lock:
            prior = self._prior(tenant, key, digest)
            if prior is not None:
                return prior
            self._candidate_version(tenant, identity)
        snapshots = self._fetch_snapshots(normalized)
        with self.transaction():
            prior = self._prior(tenant, key, digest)
            if prior is not None:
                return prior
            self._candidate_version(tenant, identity)
            stored: list[dict[str, Any]] = []
            for quote in normalized:
                record = self._record(tenant, identity, quote)
                if record["verify_error"] is None:
                    self._apply_snapshot(record, snapshots[quote["source_url"]])
                existing = None
                if record["quote_verified"]:
                    # A new key over the same hotspot must not duplicate an
                    # identical verified quote: the panel would count it twice.
                    existing = self._verified_match(tenant, identity, record)
                if existing is not None:
                    record = existing
                else:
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
                org_id=tenant, hotspot_id=identity, actor_id=actor,
                trace_id=trace, idempotency_key=key,
                event_type="hotspot.evidence_gathered",
                payload={
                    "hotspot_id": identity,
                    "at": now(),
                    "verified": sum(1 for row in stored if row["quote_verified"]),
                    "total": len(stored),
                },
            )
            response = {"evidence": stored}
            self._save_command(tenant, key, digest, actor, trace, response)
            return response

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

    def _verified_match(
        self, tenant: str, identity: str, record: Mapping[str, Any],
    ) -> dict[str, Any] | None:
        """Return an identical already-verified row, if one exists."""
        rows = self._connection.execute(
            "SELECT payload FROM hotspot_evidence "
            "WHERE org_id = ? AND hotspot_id = ? AND quote_verified = 1",
            (tenant, identity),
        ).fetchall()
        for row in rows:
            existing = json.loads(row["payload"])
            if (existing.get("speaker") == record["speaker"]
                    and existing.get("claim_quote") == record["claim_quote"]
                    and existing.get("source_url") == record["source_url"]):
                return existing
        return None

    def _candidate_version(self, tenant: str, identity: str) -> int:
        row = self._connection.execute(
            "SELECT status, version FROM hotspot_candidates WHERE org_id = ? AND id = ?",
            (tenant, identity),
        ).fetchone()
        if row is None:
            raise HotspotError("HOTSPOT_NOT_FOUND", "hotspot candidate does not exist")
        if row["status"] not in PANEL_GATE_STATUSES:
            raise HotspotError(
                "PIPELINE_GATE_BLOCKED",
                "expert evidence gathering requires a verified hotspot",
            )
        return row["version"]

    def _fetch_snapshots(
        self, quotes: Sequence[dict[str, Any]],
    ) -> dict[str, Mapping[str, Any] | Exception]:
        """Fetch each distinct URL once, before the write transaction opens.

        Deferring the network work means a crash mid-fetch leaves no partial
        writes, and a URL repeated across quotes costs a single fetch.  A
        fetcher that returns something other than a mapping is recorded as a
        failed snapshot instead of aborting the batch.
        """
        snapshots: dict[str, Mapping[str, Any] | Exception] = {}
        for quote in quotes:
            url = quote["source_url"]
            if quote["verify_error"] is not None or not url or url in snapshots:
                continue
            try:
                snapshot = self._fetcher(url)
                if not isinstance(snapshot, Mapping):
                    raise _FetchFailure("SOURCE_FETCH_FAILED")
                snapshots[url] = snapshot
            except Exception as exc:  # any fetch failure fails only this quote closed
                snapshots[url] = exc
        return snapshots

    @staticmethod
    def _record(tenant: str, identity: str, quote: Mapping[str, Any]) -> dict[str, Any]:
        record = dict(quote)
        record.update({
            "id": str(uuid4()), "org_id": tenant, "hotspot_id": identity,
            "quote_verified": 0, "fetched_hash": None, "captured_at": now(),
        })
        return record

    @staticmethod
    def _apply_snapshot(
        record: dict[str, Any], snapshot: Mapping[str, Any] | Exception,
    ) -> None:
        if isinstance(snapshot, Exception):
            record["verify_error"] = (
                getattr(snapshot, "code", None) or "SOURCE_FETCH_FAILED"
            )
            return
        body = str(snapshot.get("excerpt") or "")
        if not _quote_present(record["claim_quote"], body):
            record["verify_error"] = "QUOTE_NOT_FOUND_IN_PAGE"
            return
        content_hash = snapshot.get("content_hash")
        if not isinstance(content_hash, str) or not content_hash:
            # A verified row without a hash cannot be traced; fail closed.
            record["verify_error"] = "SOURCE_FETCH_FAILED"
            return
        record["quote_verified"] = 1
        record["fetched_hash"] = content_hash

    @staticmethod
    def _normalize_quote(raw: object) -> dict[str, Any]:
        """Structurally validate one quote, recording field failures in the row.

        A structurally invalid *request* still raises.  A quote object whose
        fields fail validation becomes an unverified row instead, so a single
        bad model output cannot discard the rest of the batch.  Failed fields
        are stored only as display-safe text and are never trusted.
        """
        if not isinstance(raw, Mapping):
            raise HotspotError("INVALID_HOTSPOT_COMMAND", "quote must be an object")
        error: str | None = None
        detail: str | None = None

        def fail(code: str, why: str) -> None:
            nonlocal error, detail
            if error is None:
                error, detail = code, why

        try:
            speaker: str | None = text(raw.get("speaker"), "speaker", 120)
        except HotspotError:
            speaker = None
            fail("INVALID_QUOTE", "speaker must be nonempty and at most 120 characters")

        claim_raw = raw.get("claim_quote")
        if not isinstance(claim_raw, str):
            claim_quote = ""
            fail("INVALID_QUOTE", "claim_quote must be a string")
        else:
            claim_quote = claim_raw.strip()
            if not MIN_QUOTE_LENGTH <= len(claim_quote) <= MAX_QUOTE_LENGTH:
                fail(
                    "INVALID_QUOTE",
                    f"claim_quote must be {MIN_QUOTE_LENGTH} to "
                    f"{MAX_QUOTE_LENGTH} characters",
                )

        try:
            source_url: str = text(raw.get("source_url"), "source_url", 2048)
        except HotspotError:
            source_url = ""
            fail("INVALID_QUOTE", "source_url must be nonempty and at most 2048 characters")

        published_at: str | None = None
        try:
            published_at = timestamp(raw.get("published_at"), "published_at", optional=True)
        except HotspotError:
            fail("INVALID_QUOTE", "published_at must be a UTC timestamp")

        optional_fields: dict[str, str | None] = {}
        for field, limit in (("speaker_role", 160), ("speaker_org", 160)):
            try:
                optional_fields[field] = optional_text(raw.get(field), field, limit)
            except HotspotError:
                optional_fields[field] = _display(raw.get(field))
                fail("INVALID_QUOTE", f"{field} must be at most {limit} characters")

        raw_type = raw.get("source_type", "other")
        if not isinstance(raw_type, str) or raw_type not in EVIDENCE_SOURCE_TYPES:
            fail(
                "INVALID_SOURCE_TYPE",
                f"source_type must be one of {sorted(EVIDENCE_SOURCE_TYPES)}",
            )
            source_type = _display(raw_type) or "other"
        else:
            source_type = raw_type

        return {
            "speaker": speaker if speaker is not None else "(invalid)",
            "speaker_role": optional_fields["speaker_role"],
            "speaker_org": optional_fields["speaker_org"],
            "claim_quote": claim_quote,
            "source_url": source_url,
            "source_type": source_type,
            "published_at": published_at,
            "verify_error": error,
            "verify_detail": detail,
        }


__all__ = ["ExpertEvidenceService"]
