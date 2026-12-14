"""Hotspot candidate lifecycle: discover, verify, reject.

`discover` never fetches anything.  `verify` is the trust boundary: it
re-fetches every model-supplied URL with the shared SSRF guard and requires the
retrieved text to contain keywords from the candidate summary.  Only a
`verified` candidate may be handed to evidence gathering.
"""

from __future__ import annotations

import json
import re
import sqlite3
from threading import RLock
from typing import Any, Callable, Mapping, Sequence
from uuid import uuid4

from .domain import (
    CANDIDATE_STATUSES,
    category as check_category,
    hash_json,
    now,
    optional_text,
    text,
    timestamp,
    uuid_text,
)
from .errors import HotspotError
from .infrastructure import initialize


FetchPort = Callable[[str], Mapping[str, Any]]
_LATIN_WORD = re.compile(r"[A-Za-z0-9_]{2,}", re.UNICODE)
_CJK_RUN = re.compile(r"[\u4e00-\u9fff]+", re.UNICODE)
MIN_KEYWORD_HITS = 2
MIN_KEYWORD_COVERAGE = 0.5
CJK_NGRAM = 3
MAX_CANDIDATES = 50
MAX_SOURCES = 10


def _keywords(value: str) -> set[str]:
    """Latin/number tokens plus CJK n-grams.

    CJK text has no spaces, so a whitespace tokenizer would treat an entire
    sentence as one token and never match a paraphrased page.  N-grams of
    length 3 are specific enough to avoid bigram false positives while still
    matching exact phrases across minor edits.
    """
    lowered = value.lower()
    tokens = set(_LATIN_WORD.findall(lowered))
    for run in _CJK_RUN.findall(lowered):
        if len(run) <= CJK_NGRAM:
            tokens.add(run)
        else:
            tokens.update(run[i:i + CJK_NGRAM] for i in range(len(run) - CJK_NGRAM + 1))
    return tokens


class HotspotCandidateService:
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
        self, org: str, hotspot_id: str, event_type: str, envelope: dict[str, Any],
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
            (envelope["event_id"], org, hotspot_id, event_type, sequence,
             json.dumps(envelope, ensure_ascii=False, sort_keys=True)),
        )
        return sequence

    def _envelope(
        self, *, org: str, hotspot_id: str, event_type: str, trace: str,
        actor: str, key: str, version: int, payload: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "event_id": str(uuid4()),
            "event_type": event_type,
            "event_schema_version": 1,
            "occurred_at": now(),
            "org_id": org,
            "trace_id": trace,
            "aggregate_type": "HotspotCandidate",
            "aggregate_id": hotspot_id,
            "aggregate_version": version,
            "actor_type": "user",
            "actor_id": actor,
            "idempotency_key": key,
            "payload": payload,
            "payload_hash": hash_json(payload),
        }

    # -- row access ----------------------------------------------------------

    @staticmethod
    def _row_response(row: sqlite3.Row) -> dict[str, Any]:
        payload = json.loads(row["payload"])
        return {
            **payload,
            "sources": json.loads(row["sources_json"]),
            "status": row["status"],
        }

    @staticmethod
    def _payload_json(record: Mapping[str, Any]) -> str:
        payload = {k: v for k, v in record.items() if k not in {"status", "sources"}}
        return json.dumps(payload, ensure_ascii=False, sort_keys=True)

    def _get_row(self, org: str, identity: str) -> dict[str, Any]:
        row = self._connection.execute(
            "SELECT * FROM hotspot_candidates WHERE org_id = ? AND id = ?",
            (org, identity),
        ).fetchone()
        if row is None:
            raise HotspotError("HOTSPOT_NOT_FOUND", "hotspot candidate does not exist")
        return self._row_response(row)

    def get(self, *, org_id: str, hotspot_id: str) -> dict[str, Any]:
        return self._get_row(uuid_text(org_id, "org_id"), uuid_text(hotspot_id, "hotspot_id"))

    def list(
        self, *, org_id: str, status: str | None = None, category: str | None = None,
        limit: int = 50, offset: int = 0,
    ) -> dict[str, Any]:
        tenant = uuid_text(org_id, "org_id")
        clauses = ["org_id = ?"]
        params: list[Any] = [tenant]
        if status is not None:
            if status not in CANDIDATE_STATUSES:
                raise HotspotError("INVALID_HOTSPOT_COMMAND", "status filter is invalid")
            clauses.append("status = ?")
            params.append(status)
        if category is not None:
            clauses.append("category = ?")
            params.append(check_category(category))
        if type(limit) is not int or not 1 <= limit <= 200 or type(offset) is not int or offset < 0:
            raise HotspotError("INVALID_HOTSPOT_COMMAND", "pagination is invalid")
        where = " AND ".join(clauses)
        with self._lock:
            total = self._connection.execute(
                f"SELECT COUNT(*) FROM hotspot_candidates WHERE {where}", params,
            ).fetchone()[0]
            rows = self._connection.execute(
                f"SELECT * FROM hotspot_candidates WHERE {where} "
                "ORDER BY updated_at DESC, id LIMIT ? OFFSET ?",
                [*params, limit, offset],
            ).fetchall()
        return {
            "items": [self._row_response(row) for row in rows],
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    # -- commands ------------------------------------------------------------

    def discover(
        self, *, org_id: str, actor_id: str, trace_id: str, idempotency_key: str,
        candidates: Sequence[Mapping[str, Any]],
    ) -> dict[str, Any]:
        tenant, actor = uuid_text(org_id, "org_id"), uuid_text(actor_id, "actor_id")
        trace = text(trace_id, "trace_id", 256)
        key = text(idempotency_key, "idempotency_key", 200)
        if (isinstance(candidates, (str, bytes)) or not isinstance(candidates, Sequence)
                or not 1 <= len(candidates) <= MAX_CANDIDATES):
            raise HotspotError(
                "INVALID_HOTSPOT_COMMAND",
                f"candidates must contain 1 to {MAX_CANDIDATES} items",
            )
        normalized = [self._normalize_candidate(raw) for raw in candidates]
        digest = hash_json({"candidates": normalized})
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                prior = self._prior(tenant, key, digest)
                if prior is not None:
                    self._connection.commit()
                    return prior
                rows: list[dict[str, Any]] = []
                for candidate in normalized:
                    canonical_key = " ".join(candidate["title"].casefold().split())
                    existing = self._connection.execute(
                        "SELECT id FROM hotspot_candidates "
                        "WHERE org_id = ? AND canonical_key = ? "
                        "AND status IN ('detected', 'verified', 'promoted')",
                        (tenant, canonical_key),
                    ).fetchone()
                    if existing is not None:
                        deduplicated = self._get_row(tenant, existing["id"])
                        deduplicated["deduplicated"] = True
                        rows.append(deduplicated)
                        continue
                    candidate_id, at = str(uuid4()), now()
                    record = {
                        "id": candidate_id,
                        "org_id": tenant,
                        "canonical_key": canonical_key,
                        "title": candidate["title"],
                        "summary": candidate["summary"],
                        "category": candidate["category"],
                        "event_date": candidate["event_date"],
                        "version": 1,
                        "created_at": at,
                        "updated_at": at,
                        "verified_at": None,
                        "verification_failures": [],
                        "rejection": None,
                    }
                    sources = candidate["sources"]
                    self._connection.execute(
                        "INSERT INTO hotspot_candidates "
                        "(id, org_id, canonical_key, category, status, payload, "
                        "sources_json, version, created_at, updated_at) "
                        "VALUES (?, ?, ?, ?, 'detected', ?, ?, 1, ?, ?)",
                        (candidate_id, tenant, canonical_key, candidate["category"],
                         self._payload_json(record),
                         json.dumps(sources, ensure_ascii=False, sort_keys=True), at, at),
                    )
                    self._emit(
                        tenant, candidate_id, "hotspot.discovered",
                        self._envelope(
                            org=tenant, hotspot_id=candidate_id,
                            event_type="hotspot.discovered", trace=trace, actor=actor,
                            key=key, version=1,
                            payload={
                                "aggregate_id": candidate_id,
                                "aggregate_version": 1,
                                "canonical_key": canonical_key,
                                "category": candidate["category"],
                            },
                        ),
                    )
                    rows.append({
                        **record, "sources": sources, "status": "detected",
                        "deduplicated": False,
                    })
                response = {"candidates": rows}
                self._save_command(tenant, key, digest, actor, trace, response)
                self._connection.commit()
                return response
            except BaseException:
                self._connection.rollback()
                raise

    def verify(
        self, *, org_id: str, actor_id: str, trace_id: str, idempotency_key: str,
        hotspot_id: str,
    ) -> dict[str, Any]:
        tenant, actor = uuid_text(org_id, "org_id"), uuid_text(actor_id, "actor_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        trace = text(trace_id, "trace_id", 256)
        key = text(idempotency_key, "idempotency_key", 200)
        digest = hash_json({"hotspot_id": identity})
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                prior = self._prior(tenant, key, digest)
                if prior is not None:
                    self._connection.commit()
                    return prior
                record = self._get_row(tenant, identity)
                if record["status"] != "detected":
                    raise HotspotError(
                        "INVALID_STATUS_TRANSITION",
                        f"cannot verify a candidate in status {record['status']}",
                    )
                summary_keywords = _keywords(record["summary"]) | _keywords(record["title"])
                sources: list[dict[str, Any]] = []
                failures: list[dict[str, str]] = []
                for source in record["sources"]:
                    url = source["url"]
                    current = dict(source)
                    try:
                        snapshot = self._fetcher(url)
                    except Exception as exc:  # any fetch failure fails closed
                        code = getattr(exc, "code", None) or "SOURCE_FETCH_FAILED"
                        current.update(fetch_ok=False, fetch_error=code)
                        failures.append({"url": url, "code": code})
                        sources.append(current)
                        continue
                    hits = len(summary_keywords & _keywords(snapshot.get("excerpt") or ""))
                    coverage = (
                        hits / len(summary_keywords) if summary_keywords else 0.0
                    )
                    if hits < MIN_KEYWORD_HITS or coverage < MIN_KEYWORD_COVERAGE:
                        current.update(
                            fetch_ok=False,
                            fetch_error="SUMMARY_NOT_FOUND_IN_PAGE",
                            keyword_hits=hits,
                            coverage=round(coverage, 2),
                        )
                        failures.append({"url": url, "code": "SUMMARY_NOT_FOUND_IN_PAGE"})
                    else:
                        current.update(
                            fetch_ok=True,
                            fetch_error=None,
                            fetched_hash=snapshot.get("content_hash"),
                            fetched_at=now(),
                            http_status=snapshot.get("http_status"),
                        )
                    sources.append(current)
                verified = all(source["fetch_ok"] for source in sources)
                status = "verified" if verified else "unverified_source"
                at = now()
                record = {
                    **record,
                    "status": status,
                    "sources": sources,
                    "version": record["version"] + 1,
                    "updated_at": at,
                    "verified_at": at if verified else None,
                    "verification_failures": failures,
                }
                updated = self._connection.execute(
                    "UPDATE hotspot_candidates SET status = ?, payload = ?, "
                    "sources_json = ?, version = ?, updated_at = ? "
                    "WHERE org_id = ? AND id = ? AND version = ?",
                    (status, self._payload_json(record),
                     json.dumps(sources, ensure_ascii=False, sort_keys=True),
                     record["version"], at, tenant, identity, record["version"] - 1),
                )
                if updated.rowcount != 1:
                    raise HotspotError("INVALID_STATUS_TRANSITION", "candidate changed while verifying")
                self._emit(
                    tenant, identity, f"hotspot.{status}",
                    self._envelope(
                        org=tenant, hotspot_id=identity,
                        event_type=f"hotspot.{status}", trace=trace, actor=actor,
                        key=key, version=record["version"],
                        payload={
                            "aggregate_id": identity,
                            "aggregate_version": record["version"],
                            "status": status,
                            "verification_failures": failures,
                        },
                    ),
                )
                response = {"hotspot": {**record, "sources": sources, "status": status}}
                self._save_command(tenant, key, digest, actor, trace, response)
                self._connection.commit()
                return response
            except BaseException:
                self._connection.rollback()
                raise

    def reject(
        self, *, org_id: str, actor_id: str, trace_id: str, idempotency_key: str,
        hotspot_id: str, reason: str,
    ) -> dict[str, Any]:
        tenant, actor = uuid_text(org_id, "org_id"), uuid_text(actor_id, "actor_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        trace = text(trace_id, "trace_id", 256)
        key = text(idempotency_key, "idempotency_key", 200)
        normalized_reason = text(reason, "reason", 2048)
        digest = hash_json({"hotspot_id": identity, "reason": normalized_reason})
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                prior = self._prior(tenant, key, digest)
                if prior is not None:
                    self._connection.commit()
                    return prior
                record = self._get_row(tenant, identity)
                if record["status"] in {"rejected", "promoted"}:
                    raise HotspotError(
                        "INVALID_STATUS_TRANSITION",
                        f"cannot reject a candidate in status {record['status']}",
                    )
                at = now()
                record = {
                    **record,
                    "status": "rejected",
                    "version": record["version"] + 1,
                    "updated_at": at,
                    "rejection": {"reason": normalized_reason, "actor_id": actor, "at": at},
                }
                updated = self._connection.execute(
                    "UPDATE hotspot_candidates SET status = 'rejected', payload = ?, "
                    "version = ?, updated_at = ? "
                    "WHERE org_id = ? AND id = ? AND version = ?",
                    (self._payload_json(record), record["version"], at,
                     tenant, identity, record["version"] - 1),
                )
                if updated.rowcount != 1:
                    raise HotspotError("INVALID_STATUS_TRANSITION", "candidate changed while rejecting")
                self._emit(
                    tenant, identity, "hotspot.rejected",
                    self._envelope(
                        org=tenant, hotspot_id=identity, event_type="hotspot.rejected",
                        trace=trace, actor=actor, key=key, version=record["version"],
                        payload={
                            "aggregate_id": identity,
                            "aggregate_version": record["version"],
                            "reason": normalized_reason,
                        },
                    ),
                )
                response = {"hotspot": {**record, "status": "rejected"}}
                self._save_command(tenant, key, digest, actor, trace, response)
                self._connection.commit()
                return response
            except BaseException:
                self._connection.rollback()
                raise

    def save_draft(
        self, *, org_id: str, hotspot_id: str, draft: Mapping[str, Any],
    ) -> dict[str, Any]:
        tenant = uuid_text(org_id, "org_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        if not isinstance(draft, Mapping):
            raise HotspotError("INVALID_HOTSPOT_COMMAND", "draft must be an object")
        draft_id = text(draft.get("draft_id"), "draft_id", 200)
        content = {k: v for k, v in draft.items() if k != "draft_id"}
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                self._get_row(tenant, identity)
                existing = self._connection.execute(
                    "SELECT hotspot_id, created_at FROM hotspot_drafts "
                    "WHERE org_id = ? AND id = ?",
                    (tenant, draft_id),
                ).fetchone()
                if existing is not None and existing["hotspot_id"] != identity:
                    raise HotspotError(
                        "DRAFT_ID_CONFLICT",
                        "draft_id already belongs to another hotspot",
                    )
                created_at = existing["created_at"] if existing is not None else now()
                stored = {
                    "draft_id": draft_id,
                    "org_id": tenant,
                    "hotspot_id": identity,
                    "created_at": created_at,
                    "payload": content,
                }
                self._connection.execute(
                    "INSERT OR REPLACE INTO hotspot_drafts "
                    "(id, org_id, hotspot_id, payload, created_at) VALUES (?, ?, ?, ?, ?)",
                    (draft_id, tenant, identity,
                     json.dumps(stored, ensure_ascii=False, sort_keys=True), created_at),
                )
                self._connection.commit()
                return {"draft_id": draft_id, **content}
            except BaseException:
                self._connection.rollback()
                raise

    def latest_draft(self, *, org_id: str, hotspot_id: str) -> dict[str, Any] | None:
        tenant = uuid_text(org_id, "org_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        with self._lock:
            row = self._connection.execute(
                "SELECT payload FROM hotspot_drafts "
                "WHERE org_id = ? AND hotspot_id = ? "
                "ORDER BY created_at DESC, id DESC LIMIT 1",
                (tenant, identity),
            ).fetchone()
        if row is None:
            return None
        stored = json.loads(row["payload"])
        return {"draft_id": stored["draft_id"], **stored["payload"]}

    # -- helpers -------------------------------------------------------------

    @staticmethod
    def _normalize_candidate(raw: object) -> dict[str, Any]:
        if not isinstance(raw, Mapping):
            raise HotspotError("INVALID_HOTSPOT_COMMAND", "candidate must be an object")
        title = text(raw.get("title"), "title", 200)
        summary = text(raw.get("summary"), "summary", 2000)
        cat = check_category(raw.get("category"))
        event_date = timestamp(raw.get("event_date"), "event_date", optional=True)
        raw_sources = raw.get("sources")
        if (isinstance(raw_sources, (str, bytes)) or not isinstance(raw_sources, Sequence)
                or not 1 <= len(raw_sources) <= MAX_SOURCES):
            raise HotspotError(
                "INVALID_HOTSPOT_COMMAND",
                f"each candidate needs 1 to {MAX_SOURCES} sources",
            )
        sources: list[dict[str, Any]] = []
        for item in raw_sources:
            if not isinstance(item, Mapping):
                raise HotspotError("INVALID_HOTSPOT_COMMAND", "source must be an object")
            url = text(item.get("url"), "source.url", 2048)
            sources.append({
                "url": url,
                "title": optional_text(item.get("title"), "source.title", 300),
                "excerpt": optional_text(item.get("excerpt"), "source.excerpt", 2000),
                "fetch_ok": False,
                "fetch_error": None,
                "fetched_hash": None,
                "fetched_at": None,
                "http_status": None,
            })
        return {
            "title": title,
            "summary": summary,
            "category": cat,
            "event_date": event_date,
            "sources": sources,
        }


__all__ = ["HotspotCandidateService", "MIN_KEYWORD_HITS"]
