"""Human-led scoring bridge from current bilingual candidates to topic opportunities."""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping, Sequence
from uuid import UUID

from .opportunity import COMPONENTS, TopicOpportunityError, TopicOpportunityService
from .pool import TopicPoolError, TopicPoolService
from .signal import TopicSignalError, TopicSignalImportService


class TopicEvaluationError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _uuid(value: object, name: str) -> str:
    try:
        return str(UUID(str(value)))
    except (TypeError, ValueError) as exc:
        raise TopicEvaluationError("INVALID_EVALUATION_COMMAND", f"{name} must be a UUID") from exc


def _validate_scores(value: object) -> dict[str, float | int]:
    if not isinstance(value, Mapping) or set(value) != set(COMPONENTS):
        raise TopicEvaluationError("INVALID_SCORE_COMPONENT", "七项评分必须全部由编辑填写")
    normalized: dict[str, float | int] = {}
    for name, score in value.items():
        if isinstance(score, bool) or not isinstance(score, (int, float)):
            raise TopicEvaluationError("INVALID_SCORE_COMPONENT", f"{name} 必须在 0 到 100 之间")
        try:
            number = Decimal(str(score))
        except InvalidOperation as exc:
            raise TopicEvaluationError("INVALID_SCORE_COMPONENT", f"{name} 必须在 0 到 100 之间") from exc
        if not number.is_finite() or number < 0 or number > 100:
            raise TopicEvaluationError("INVALID_SCORE_COMPONENT", f"{name} 必须在 0 到 100 之间")
        normalized[name] = int(number) if number == number.to_integral_value() else float(number)
    return normalized


def _expiry(value: object) -> str:
    if not isinstance(value, str):
        raise TopicEvaluationError("INVALID_EXPIRY", "评估有效期必须是 UTC 日期时间")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise TopicEvaluationError("INVALID_EXPIRY", "评估有效期必须是 UTC 日期时间") from exc
    if parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        raise TopicEvaluationError("INVALID_EXPIRY", "评估有效期必须使用 UTC")
    normalized = parsed.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
    if normalized <= datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z"):
        raise TopicEvaluationError("INVALID_EXPIRY", "评估有效期必须晚于当前时间")
    return normalized


def _candidate_ref(value: object) -> tuple[str, str, int] | None:
    if not isinstance(value, str):
        return None
    parts = value.split(":")
    if len(parts) != 4 or parts[0] != "c03" or not parts[3].startswith("r"):
        return None
    try:
        return str(UUID(parts[1])), str(UUID(parts[2])), int(parts[3][1:])
    except (TypeError, ValueError):
        return None


class TopicEvaluationService:
    """Coordinates candidate references, signal snapshots and human score commands."""

    def __init__(self, pool: TopicPoolService, signals: TopicSignalImportService,
                 opportunities: TopicOpportunityService):
        self.pool = pool
        self.signals = signals
        self.opportunities = opportunities

    def score_family(self, *, org_id: object, actor_id: object, trace_id: str,
                     idempotency_key: str, family_id: object, candidate_ids: Sequence[object],
                     scores: Mapping[str, object], expires_at: str) -> dict[str, Any]:
        tenant, actor, family_identity = _uuid(org_id, "org_id"), _uuid(actor_id, "actor_id"), _uuid(family_id, "family_id")
        if not isinstance(idempotency_key, str) or not idempotency_key.strip() or len(idempotency_key) > 160:
            raise TopicEvaluationError("IDEMPOTENCY_KEY_REQUIRED", "请提供有效幂等键")
        idempotency_key = idempotency_key.strip()
        if not isinstance(trace_id, str) or not trace_id.strip():
            raise TopicEvaluationError("INVALID_EVALUATION_COMMAND", "trace_id is required")
        values, expiry = _validate_scores(scores), _expiry(expires_at)
        if isinstance(candidate_ids, (str, bytes)) or not isinstance(candidate_ids, Sequence) or not 1 <= len(candidate_ids) <= 100:
            raise TopicEvaluationError("INVALID_CANDIDATE_IDS", "请选择 1 到 100 个候选")
        identities = [_uuid(value, "candidate_id") for value in candidate_ids]
        if len(identities) != len(set(identities)):
            raise TopicEvaluationError("INVALID_CANDIDATE_IDS", "候选列表不能重复")
        family = self.pool.get_family(org_id=tenant, family_id=family_identity)
        selected: list[dict[str, Any]] = []
        for identity in identities:
            item = self.pool.evaluation_input(org_id=tenant, candidate_id=identity)
            if item["candidate"]["family_id"] != family_identity:
                raise TopicEvaluationError("TOPIC_CANDIDATE_FAMILY_MISMATCH", "所选候选不属于当前主题系列")
            selected.append(item)
        signal_rows = [{key: item[key] for key in (
            "source_type", "source_ref", "captured_at", "locale", "region", "title", "summary",
            "usage_rights_status", "terms_snapshot_ref", "license_ref", "permitted_use", "confidence",
        )} for item in selected]
        signal_import_key = "topic-evaluation:" + sha256(idempotency_key.encode("utf-8")).hexdigest()
        imported = self.signals.import_json(org_id=tenant, actor_id=actor, trace_id=trace_id,
            idempotency_key=signal_import_key, rows=signal_rows)
        if imported["rejected"] or len(imported["results"]) != len(identities):
            raise TopicEvaluationError("TOPIC_SIGNAL_IMPORT_FAILED", "候选评分输入无法写入 TopicSignal")
        signal_ids = [row["signal_id"] for row in imported["results"] if row["status"] in {"accepted", "duplicate"}]
        if len(signal_ids) != len(identities):
            raise TopicEvaluationError("TOPIC_SIGNAL_IMPORT_FAILED", "候选评分输入缺少稳定 signal 引用")
        result = self.opportunities.score(org_id=tenant, actor_id=actor, trace_id=trace_id,
            idempotency_key=idempotency_key, signal_ids=signal_ids,
            canonical_topic=family["canonical_topic"], scores=values, expires_at=expiry)
        return {**result, "family_id": family_identity,
                "candidate_ids": [item["candidate"]["id"] for item in selected]}

    def scoring_config(self) -> dict[str, Any]:
        return self.opportunities.scoring_config()

    def list_opportunities(self, *, org_id: object, status: str = "all", query: str = "",
                           limit: int = 30, offset: int = 0) -> dict[str, Any]:
        tenant = _uuid(org_id, "org_id")
        result = self.opportunities.list(org_id=tenant, status=status, query=query, limit=limit, offset=offset)
        items = []
        for opportunity in result["items"]:
            snapshot = self.opportunities.get_snapshot(org_id=tenant, snapshot_id=opportunity["score_snapshot_id"])
            refs = []
            family_id = None
            for signal_id in opportunity["signal_ids"]:
                signal = self.signals.get(org_id=tenant, signal_id=signal_id)
                parsed = _candidate_ref(signal["source_ref"])
                if parsed is None:
                    continue
                linked_family, candidate_id, revision = parsed
                family_id = family_id or linked_family
                ref: dict[str, Any] = {"family_id": linked_family, "candidate_id": candidate_id, "candidate_revision": revision}
                try:
                    candidate = self.pool.get_candidate(org_id=tenant, candidate_id=candidate_id)
                    ref.update(status=candidate["status"], snapshot_id=candidate["snapshot_id"],
                               rights_status=candidate["source"]["rights_status"], title=candidate["source"]["title"])
                except TopicPoolError:
                    ref.update(status="unavailable", rights_status="unavailable")
                refs.append(ref)
            items.append({**opportunity, "family_id": family_id, "candidate_refs": refs, "score_snapshot": snapshot})
        return {**result, "items": items}

    def shortlist(self, *, org_id: object, opportunity_id: object, actor_id: object, trace_id: str,
                  idempotency_key: str, expected_version: int, decision_reason: str) -> dict[str, Any]:
        tenant = _uuid(org_id, "org_id")
        # Hold a C01 write reservation through the opportunity transition so a
        # concurrent rights update cannot land between the recheck and shortlist.
        with self.pool.lock:
            connection = self.pool.connection
            connection.execute("BEGIN IMMEDIATE")
            try:
                opportunity = self.opportunities.get(org_id=tenant, opportunity_id=opportunity_id)
                for signal_id in opportunity["signal_ids"]:
                    signal = self.signals.get(org_id=tenant, signal_id=signal_id)
                    parsed = _candidate_ref(signal["source_ref"])
                    if parsed is None:
                        continue
                    family_id, candidate_id, revision = parsed
                    try:
                        current = self.pool.evaluation_input(org_id=tenant, candidate_id=candidate_id)
                    except TopicPoolError as exc:
                        raise TopicEvaluationError("TOPIC_SOURCE_RIGHTS_CHANGED", "C03 候选或当前 C01 快照已不可用") from exc
                    candidate = current["candidate"]
                    if (candidate["family_id"] != family_id or candidate["revision"] != revision or
                            candidate["status"] != "active" or current["usage_rights_status"] != "verified" or
                            current["permitted_use"] not in {"editorial", "commercial"} or
                            not current["rights_evidence_present"]):
                        raise TopicEvaluationError("TOPIC_SOURCE_RIGHTS_CHANGED", "C01 当前来源、版本或用途状态不再允许入围")
                result = self.opportunities.shortlist(org_id=tenant, opportunity_id=opportunity_id,
                    actor_id=actor_id, trace_id=trace_id, idempotency_key=idempotency_key,
                    expected_version=expected_version, decision_reason=decision_reason)
                connection.commit()
                return result
            except Exception:
                connection.rollback()
                raise


__all__ = ["TopicEvaluationError", "TopicEvaluationService"]
