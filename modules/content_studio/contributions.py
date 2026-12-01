"""Append-only, author-declared contribution records for studio variants.

These records preserve editorial context and provenance references. They do
not assess originality, authorship rights, or whether the declaration is true.
"""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
from threading import RLock
from typing import Any, Mapping, Sequence
from uuid import UUID, uuid4

from jsonschema import Draft202012Validator, FormatChecker

from .service import ContentStudioError, locale_for_platform


_ROOT = Path(__file__).resolve().parents[2]
_SCHEMA = json.loads(
    (_ROOT / "packages/contracts/jsonschema/content-contribution-record.schema.json").read_text(encoding="utf-8")
)
_VALIDATOR = Draft202012Validator(_SCHEMA, format_checker=FormatChecker())
_HASH = re.compile(r"^[0-9a-f]{64}$")
_DRAFT_ID = re.compile(r"^[A-Za-z0-9:_-]{1,128}$")

CONTRIBUTION_KINDS = frozenset({
    "analysis", "experiment", "implementation", "synthesis", "critique", "explanation", "translation_adaptation",
})
AUTHORING_MODES = frozenset({
    "human_authored", "human_ai_assisted", "ai_generated", "human_translation_adaptation",
})


class StudioContributionError(ValueError):
    """Stable error code for author-declared contribution records."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _uuid(value: object, name: str) -> str:
    try:
        return str(UUID(str(value)))
    except (TypeError, ValueError) as exc:
        raise StudioContributionError("CONTRIBUTION_INPUT_INVALID", f"{name} must be a UUID") from exc


def _text(value: object, name: str, limit: int, *, required: bool = True) -> str:
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise StudioContributionError("CONTRIBUTION_INPUT_INVALID", f"{name} must be text")
    normalized = value.strip()
    if (required and not normalized) or len(normalized) > limit:
        raise StudioContributionError("CONTRIBUTION_INPUT_INVALID", f"{name} is empty or exceeds its length limit")
    return normalized


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _hash(value: Any) -> str:
    return sha256(_json(value).encode("utf-8")).hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _sequence(value: object, name: str, *, maximum: int) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, (str, bytes, Mapping)) or not isinstance(value, Sequence) or len(value) > maximum:
        raise StudioContributionError("CONTRIBUTION_INPUT_INVALID", f"{name} must be an array of at most {maximum} items")
    return list(value)


def _initialize(connection: sqlite3.Connection) -> None:
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS studio_contribution_records ("
        "id TEXT PRIMARY KEY, org_id TEXT NOT NULL, draft_id TEXT NOT NULL, topic_brief_id TEXT NOT NULL, "
        "variant_hash TEXT NOT NULL, idempotency_key TEXT NOT NULL, request_hash TEXT NOT NULL, "
        "recorded_by TEXT NOT NULL, recorded_at TEXT NOT NULL, trace_id TEXT NOT NULL, payload TEXT NOT NULL, "
        "UNIQUE(org_id, idempotency_key), CHECK(length(variant_hash)=64), CHECK(length(request_hash)=64))"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS ix_studio_contribution_records_draft "
        "ON studio_contribution_records(org_id, draft_id, recorded_at, id)"
    )
    for action in ("UPDATE", "DELETE"):
        connection.execute(
            f"CREATE TRIGGER IF NOT EXISTS studio_contribution_records_no_{action.lower()} "
            f"BEFORE {action} ON studio_contribution_records BEGIN "
            "SELECT RAISE(ABORT, 'studio_contribution_records is append-only'); END"
        )
    connection.commit()


class StudioContributionService:
    """Persist declarations against a precise studio variant fingerprint."""

    def __init__(self, *, connection: sqlite3.Connection, transaction_lock: RLock | None = None) -> None:
        self.connection = connection
        self.connection.row_factory = sqlite3.Row
        self._lock = transaction_lock or RLock()
        _initialize(connection)

    @staticmethod
    def _variant(value: object, *, language: str, allowed_locales: Sequence[str]) -> tuple[dict[str, Any], str, str]:
        if not isinstance(value, Mapping) or set(value) != {"platform", "title", "body", "hashtags", "cta"}:
            raise StudioContributionError("CONTRIBUTION_INPUT_INVALID", "variant must contain only platform, title, body, hashtags and cta")
        platform = _text(value.get("platform"), "variant.platform", 64)
        try:
            locale = locale_for_platform(platform, language)
        except ContentStudioError as exc:
            raise StudioContributionError(exc.code, str(exc)) from exc
        if locale not in allowed_locales:
            raise StudioContributionError("CONTRIBUTION_LOCALE_NOT_AUTHORIZED", "variant locale is outside the approved TopicBrief")
        title = _text(value.get("title", ""), "variant.title", 512, required=False)
        body = _text(value.get("body"), "variant.body", 10000)
        hashtags = [_text(item, "variant.hashtags[]", 100) for item in _sequence(value.get("hashtags"), "variant.hashtags", maximum=32)]
        cta = _text(value.get("cta", ""), "variant.cta", 1000, required=False)
        normalized = {"platform": platform, "locale": locale, "title": title, "body": body, "hashtags": hashtags, "cta": cta}
        return normalized, locale, _hash(normalized)

    @staticmethod
    def _claim_sources(brief: Mapping[str, Any], claim_keys: object) -> tuple[list[str], list[str]]:
        supplied = _sequence(claim_keys, "claim_keys", maximum=25)
        if any(not isinstance(item, str) for item in supplied):
            raise StudioContributionError("CONTRIBUTION_INPUT_INVALID", "claim_keys must contain strings")
        keys = list(dict.fromkeys(item.strip() for item in supplied))
        specs = brief.get("claim_specs")
        if not isinstance(specs, list):
            raise StudioContributionError("CONTRIBUTION_BRIEF_INVALID", "approved TopicBrief has no Claim list")
        allowed = {str(item.get("claim_key", "")) for item in specs if isinstance(item, Mapping)}
        if any(not key or key not in allowed for key in keys):
            raise StudioContributionError("CONTRIBUTION_CLAIM_NOT_IN_BRIEF", "claim_keys must belong to the approved TopicBrief")
        snapshot = brief.get("grounding_snapshot")
        evidence = snapshot.get("evidence") if isinstance(snapshot, Mapping) else None
        if not isinstance(evidence, list):
            raise StudioContributionError("CONTRIBUTION_GROUNDING_REQUIRED", "approved TopicBrief has no verified Evidence map")
        sources = list(dict.fromkeys(
            str(row["source_snapshot_id"])
            for row in evidence
            if isinstance(row, Mapping) and row.get("claim_key") in keys and row.get("source_snapshot_id")
        ))
        return keys, sources

    def create(
        self, *, org_id: UUID | str, actor_id: UUID | str, trace_id: str, idempotency_key: str,
        draft_id: str, topic_brief: Mapping[str, Any], language: str, variant: Mapping[str, Any],
        contribution_kind: str, authoring_mode: str, description: str, method_summary: str = "",
        claim_keys: object = None,
    ) -> dict[str, Any]:
        tenant, actor = _uuid(org_id, "org_id"), _uuid(actor_id, "actor_id")
        trace = _text(trace_id, "trace_id", 256)
        idem = _text(idempotency_key, "idempotency_key", 200)
        if not isinstance(draft_id, str) or not _DRAFT_ID.fullmatch(draft_id):
            raise StudioContributionError("CONTRIBUTION_INPUT_INVALID", "draft_id must be a stable local draft identifier")
        brief_id = _uuid(topic_brief.get("id"), "topic_brief_id")
        if topic_brief.get("org_id") != tenant:
            raise StudioContributionError("TENANT_SCOPE_VIOLATION", "TopicBrief belongs to a different organization")
        if topic_brief.get("status") != "approved":
            raise StudioContributionError("BRIEF_NOT_APPROVED", "contribution records require an approved TopicBrief")
        grounding_hash = topic_brief.get("grounding_content_hash")
        if not isinstance(grounding_hash, str) or not _HASH.fullmatch(grounding_hash):
            raise StudioContributionError("CONTRIBUTION_GROUNDING_REQUIRED", "approved TopicBrief has no verified grounding hash")
        language = _text(language, "language", 32)
        if language not in {"zh-CN", "en-US", "zh-CN + en-US"}:
            raise StudioContributionError("CONTRIBUTION_INPUT_INVALID", "language is unsupported")
        normalized_variant, locale, variant_hash = self._variant(
            variant, language=language, allowed_locales=topic_brief.get("locales", []),
        )
        if contribution_kind not in CONTRIBUTION_KINDS:
            raise StudioContributionError("CONTRIBUTION_INPUT_INVALID", "contribution_kind is unsupported")
        if authoring_mode not in AUTHORING_MODES:
            raise StudioContributionError("CONTRIBUTION_INPUT_INVALID", "authoring_mode is unsupported")
        note = _text(description, "description", 1500)
        method = _text(method_summary, "method_summary", 2000, required=False)
        claim_ids, source_ids = self._claim_sources(topic_brief, claim_keys)
        request_hash = _hash({
            "draft_id": draft_id, "topic_brief_id": brief_id, "grounding_content_hash": grounding_hash,
            "language": language, "variant_hash": variant_hash, "contribution_kind": contribution_kind,
            "authoring_mode": authoring_mode, "description": note, "method_summary": method,
            "claim_keys": claim_ids,
        })

        with self._lock:
            self.connection.execute("BEGIN IMMEDIATE")
            try:
                prior = self.connection.execute(
                    "SELECT request_hash, payload FROM studio_contribution_records WHERE org_id=? AND idempotency_key=?",
                    (tenant, idem),
                ).fetchone()
                if prior is not None:
                    if prior["request_hash"] != request_hash:
                        raise StudioContributionError("IDEMPOTENCY_KEY_REUSED", "idempotency key was used for a different contribution")
                    self.connection.commit()
                    return json.loads(prior["payload"])
                now = _now()
                record = {
                    "id": str(uuid4()), "org_id": tenant, "draft_id": draft_id,
                    "topic_brief_id": brief_id, "brief_version_no": topic_brief.get("version_no"),
                    "grounding_content_hash": grounding_hash, "platform": normalized_variant["platform"],
                    "locale": locale, "variant_hash": variant_hash,
                    "contribution_kind": contribution_kind, "authoring_mode": authoring_mode,
                    "description": note, "method_summary": method, "claim_keys": claim_ids,
                    "source_snapshot_ids": source_ids, "recorded_by": actor, "recorded_at": now, "trace_id": trace,
                    "attribution_basis": "author_declaration", "verification_status": "self_reported_unverified",
                    "independently_verified": False,
                }
                errors = list(_VALIDATOR.iter_errors(record))
                if errors:
                    raise StudioContributionError("CONTRIBUTION_OUTPUT_INVALID", errors[0].message)
                self.connection.execute(
                    "INSERT INTO studio_contribution_records "
                    "(id, org_id, draft_id, topic_brief_id, variant_hash, idempotency_key, request_hash, recorded_by, recorded_at, trace_id, payload) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (record["id"], tenant, draft_id, brief_id, variant_hash, idem, request_hash, actor, now, trace, _json(record)),
                )
                self.connection.commit()
                return deepcopy(record)
            except Exception:
                self.connection.rollback()
                raise

    def list_for_draft(self, *, org_id: UUID | str, draft_id: str, limit: int = 100) -> list[dict[str, Any]]:
        tenant = _uuid(org_id, "org_id")
        if not isinstance(draft_id, str) or not _DRAFT_ID.fullmatch(draft_id):
            raise StudioContributionError("CONTRIBUTION_INPUT_INVALID", "draft_id must be a stable local draft identifier")
        if type(limit) is not int or not 1 <= limit <= 100:
            raise StudioContributionError("CONTRIBUTION_INPUT_INVALID", "limit must be between 1 and 100")
        with self._lock:
            rows = self.connection.execute(
                "SELECT payload FROM studio_contribution_records WHERE org_id=? AND draft_id=? "
                "ORDER BY recorded_at DESC, id DESC LIMIT ?", (tenant, draft_id, limit),
            ).fetchall()
        return [json.loads(row["payload"]) for row in rows]


__all__ = ["AUTHORING_MODES", "CONTRIBUTION_KINDS", "StudioContributionError", "StudioContributionService"]
