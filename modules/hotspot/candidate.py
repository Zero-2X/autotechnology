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
from typing import Any, Mapping, Sequence
from uuid import uuid4

from ._store import HotspotStore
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
from .ports import FetchPort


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


def _has_cjk(value: str) -> bool:
    return bool(_CJK_RUN.search(value))


def _match_score(summary_keywords: set[str], body: str) -> tuple[int, float]:
    """Return (hits, coverage) for a candidate keyword set against a page.

    Cross-language sources are common: a Chinese summary often cites an
    English official page.  CJK trigrams cannot match an English page, so when
    the candidate text contains Latin tokens and the page contains no CJK,
    compare on those tokens only.  The relative view keeps the near-miss guard
    working because an unrelated English page still misses the product names.
    """
    page_keywords = _keywords(body)
    hits = len(summary_keywords & page_keywords)
    coverage = hits / len(summary_keywords) if summary_keywords else 0.0
    if not _has_cjk(body):
        latin = {token for token in summary_keywords if token.isascii()}
        if latin:
            latin_hits = len(latin & page_keywords)
            latin_coverage = latin_hits / len(latin)
            # Compare on Latin tokens only when they carry the match; keep the
            # CJK-based coverage otherwise so a page that happens to contain a
            # common word does not pass on its own.
            if latin_hits > hits or latin_coverage > coverage:
                hits, coverage = latin_hits, latin_coverage
    return hits, coverage


class HotspotCandidateService(HotspotStore):
    def __init__(self, database: str, *, fetcher: FetchPort) -> None:
        self._fetcher = fetcher
        super().__init__(database)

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
        with self.transaction():
            prior = self._prior(tenant, key, digest)
            if prior is not None:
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
                    org_id=tenant, hotspot_id=candidate_id, actor_id=actor,
                    trace_id=trace, idempotency_key=key,
                    event_type="hotspot.discovered",
                    payload={
                        "aggregate_id": candidate_id,
                        "aggregate_version": 1,
                        "canonical_key": canonical_key,
                        "category": candidate["category"],
                    },
                )
                rows.append({
                    **record, "sources": sources, "status": "detected",
                    "deduplicated": False,
                })
            response = {"candidates": rows}
            self._save_command(tenant, key, digest, actor, trace, response)
            return response

    def verify(
        self, *, org_id: str, actor_id: str, trace_id: str, idempotency_key: str,
        hotspot_id: str,
    ) -> dict[str, Any]:
        tenant, actor = uuid_text(org_id, "org_id"), uuid_text(actor_id, "actor_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        trace = text(trace_id, "trace_id", 256)
        key = text(idempotency_key, "idempotency_key", 200)
        digest = hash_json({"hotspot_id": identity})
        # Replays must never touch the network, so the read-only idempotency
        # and status checks run before any fetch and before the write lock.
        # Fetching while holding BEGIN IMMEDIATE would block every other writer
        # for the whole source batch (up to MAX_SOURCES timeouts).
        with self._lock:
            prior = self._prior(tenant, key, digest)
            if prior is not None:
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
            hits, coverage = _match_score(
                summary_keywords, snapshot.get("excerpt") or "",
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
        with self.transaction():
            prior = self._prior(tenant, key, digest)
            if prior is not None:
                return prior
            record = self._get_row(tenant, identity)
            if record["status"] != "detected":
                raise HotspotError(
                    "INVALID_STATUS_TRANSITION",
                    f"cannot verify a candidate in status {record['status']}",
                )
            at = now()
            payload = {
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
                (status, self._payload_json(payload),
                 json.dumps(sources, ensure_ascii=False, sort_keys=True),
                 payload["version"], at, tenant, identity, record["version"]),
            )
            if updated.rowcount != 1:
                raise HotspotError("INVALID_STATUS_TRANSITION", "candidate changed while verifying")
            self._emit(
                org_id=tenant, hotspot_id=identity, actor_id=actor,
                trace_id=trace, idempotency_key=key,
                event_type=f"hotspot.{status}",
                payload={
                    "aggregate_id": identity,
                    "aggregate_version": payload["version"],
                    "status": status,
                    "verification_failures": failures,
                },
            )
            response = {"hotspot": {**payload, "sources": sources}}
            self._save_command(tenant, key, digest, actor, trace, response)
            return response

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
        with self.transaction():
            prior = self._prior(tenant, key, digest)
            if prior is not None:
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
                org_id=tenant, hotspot_id=identity, actor_id=actor,
                trace_id=trace, idempotency_key=key,
                event_type="hotspot.rejected",
                payload={
                    "aggregate_id": identity,
                    "aggregate_version": record["version"],
                    "reason": normalized_reason,
                },
            )
            response = {"hotspot": {**record, "status": "rejected"}}
            self._save_command(tenant, key, digest, actor, trace, response)
            return response

    def save_draft(
        self, *, org_id: str, hotspot_id: str, draft: Mapping[str, Any],
    ) -> dict[str, Any]:
        tenant = uuid_text(org_id, "org_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        if not isinstance(draft, Mapping):
            raise HotspotError("INVALID_HOTSPOT_COMMAND", "draft must be an object")
        draft_id = text(draft.get("draft_id"), "draft_id", 200)
        content = {k: v for k, v in draft.items() if k != "draft_id"}
        with self.transaction():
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
            return {"draft_id": draft_id, **content}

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
        draft = {"draft_id": stored["draft_id"], **stored["payload"]}
        # Hide placeholder or flat single-colour covers from readers so the
        # desk never shows them as an imported cover.  The stored row is left
        # untouched; publish replaces an unusable cover with a topic one.
        if "media_assets" in draft:
            from .media import usable_media_assets
            draft["media_assets"] = usable_media_assets(draft.get("media_assets"))
        return draft

    def attach_draft_cover(
        self, *, org_id: str, hotspot_id: str, platform: str, data_uri: object,
        source: object,
    ) -> dict[str, Any]:
        """Validate and store an imported raster cover on the latest draft.

        The placeholder SVG generated by the content studio is never
        publishable.  This method replaces the platform's cover asset with the
        validated raster asset the operator imported.
        """
        from .media import COVER_PLATFORMS, COVER_SOURCES, validate_cover_data_uri

        tenant = uuid_text(org_id, "org_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        if platform not in COVER_PLATFORMS:
            raise HotspotError(
                "INVALID_HOTSPOT_COMMAND",
                f"platform must be one of {sorted(COVER_PLATFORMS)}",
            )
        cover_source = source if source in COVER_SOURCES else None
        if cover_source is None:
            raise HotspotError(
                "INVALID_MEDIA",
                f"source must be one of {sorted(COVER_SOURCES)}",
            )
        validated = validate_cover_data_uri(data_uri)
        with self.transaction():
            self._get_row(tenant, identity)
            row = self._connection.execute(
                "SELECT payload FROM hotspot_drafts "
                "WHERE org_id = ? AND hotspot_id = ? "
                "ORDER BY created_at DESC, id DESC LIMIT 1",
                (tenant, identity),
            ).fetchone()
            if row is None:
                raise HotspotError("DRAFT_REQUIRED", "run the pipeline before importing a cover")
            stored = json.loads(row["payload"])
            draft_id = stored["draft_id"]
            content = dict(stored["payload"])
            asset = {
                "kind": "cover",
                "platform": platform,
                "alt": str(content.get("canonical", {}).get("title") or "")[:120],
                "source": cover_source,
                "ai_generated": cover_source == "codex_builtin_imagegen",
                "model_confirmed": False,
                **validated,
            }
            if cover_source == "auto_illustration":
                from .cover import COVER_STYLE_VERSION
                asset["cover_version"] = COVER_STYLE_VERSION
            assets = [item for item in (content.get("media_assets") or [])
                      if not (isinstance(item, Mapping)
                              and item.get("platform") == platform
                              and item.get("kind") == "cover")]
            assets.append(asset)
            content["media_assets"] = assets
            self._connection.execute(
                "UPDATE hotspot_drafts SET payload = ? WHERE org_id = ? AND id = ?",
                (json.dumps({**stored, "payload": content}, ensure_ascii=False, sort_keys=True),
                 tenant, draft_id),
            )
        return {"draft_id": draft_id, **content}

    def attach_draft_video(
        self, *, org_id: str, hotspot_id: str, platform: str,
        video: Mapping[str, Any],
    ) -> dict[str, Any]:
        """Store a rendered video record on the latest draft for one platform."""
        tenant = uuid_text(org_id, "org_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        if platform not in {"小红书", "抖音"}:
            raise HotspotError("INVALID_HOTSPOT_COMMAND", "platform must be 小红书 or 抖音")
        if not isinstance(video, Mapping):
            raise HotspotError("INVALID_HOTSPOT_COMMAND", "video must be an object")
        output_path = text(video.get("output_path"), "output_path", 1024)
        with self.transaction():
            self._get_row(tenant, identity)
            row = self._connection.execute(
                "SELECT payload FROM hotspot_drafts "
                "WHERE org_id = ? AND hotspot_id = ? "
                "ORDER BY created_at DESC, id DESC LIMIT 1",
                (tenant, identity),
            ).fetchone()
            if row is None:
                raise HotspotError("DRAFT_REQUIRED", "run the pipeline before attaching a video")
            stored = json.loads(row["payload"])
            draft_id = stored["draft_id"]
            content = dict(stored["payload"])
            videos = dict(content.get("videos") or {})
            videos[platform] = {**dict(video), "output_path": output_path}
            content["videos"] = videos
            self._connection.execute(
                "UPDATE hotspot_drafts SET payload = ? WHERE org_id = ? AND id = ?",
                (json.dumps({**stored, "payload": content}, ensure_ascii=False, sort_keys=True),
                 tenant, draft_id),
            )
        return {"draft_id": draft_id, **content}

    # -- pipeline-level command bookkeeping ----------------------------------
    #
    # A pipeline run is a command in its own right: a same-key replay must not
    # invoke the search or quote models at all.  These helpers own the SQL so
    # the pipeline never writes to `hotspot_commands` directly.  The key carries
    # a `pipeline:` prefix so it cannot collide with a stage-level key.

    def pipeline_command_lookup(
        self, *, org_id: object, idempotency_key: str, digest: str,
    ) -> dict[str, Any] | None:
        """Read-only lookup of a completed pipeline response."""
        tenant = uuid_text(org_id, "org_id")
        key = text(idempotency_key, "idempotency_key", 200)
        with self._lock:
            return self._prior(tenant, key, digest)

    def pipeline_command_read(
        self, *, org_id: object, idempotency_key: str,
    ) -> dict[str, Any] | None:
        """Read a stored command response without checking its digest.

        Used only to route a pipeline retry: the pipeline must know whether its
        previous attempt blocked or reached the end before it can pick the next
        stage key.  The stored digest cannot be recomputed there (it covers the
        model's own output), so this helper returns the response as-is.  The
        strict digest check still governs the pipeline-level replay record.
        """
        tenant = uuid_text(org_id, "org_id")
        key = text(idempotency_key, "idempotency_key", 200)
        with self._lock:
            row = self._connection.execute(
                "SELECT response FROM hotspot_commands "
                "WHERE org_id = ? AND idempotency_key = ?",
                (tenant, key),
            ).fetchone()
        return json.loads(row["response"]) if row is not None else None

    def pipeline_command_save(
        self, *, org_id: object, actor_id: object, trace_id: str,
        idempotency_key: str, digest: str, response: Mapping[str, Any],
    ) -> dict[str, Any]:
        """Persist a completed pipeline response in one short transaction."""
        tenant, actor = uuid_text(org_id, "org_id"), uuid_text(actor_id, "actor_id")
        trace = text(trace_id, "trace_id", 256)
        key = text(idempotency_key, "idempotency_key", 200)
        with self.transaction():
            prior = self._prior(tenant, key, digest)
            if prior is not None:
                return prior
            self._save_command(tenant, key, digest, actor, trace, dict(response))
            return dict(response)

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


__all__ = ["FetchPort", "HotspotCandidateService", "MIN_KEYWORD_HITS"]
