"""Dual scoring: hotspot value and deliverable quality.

Both scores are computed from blind multi-model judgements and aggregated by
median (robust to one judge going off the rails).  Snapshots are immutable and
content-addressed, in the same spirit as `modules/topic/opportunity.py`.

The scores are model judgements of model output.  A rising score is not proof
of quality; it is a signal for an editor to check.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import json
from statistics import median
from typing import Any, Mapping, Sequence
from uuid import uuid4

from ._store import HotspotStore
from .domain import (
    HOTSPOT_DIMENSIONS,
    OUTPUT_DIMENSIONS,
    PANEL_GATE_STATUSES,
    SCORING_VERSIONS,
    hash_json,
    now,
    text,
    uuid_text,
)
from .errors import HotspotError
from .ports import JudgeModelPort

MIN_JUDGES = 3
MIN_MODELS = 2
SYSTEM_PROMPT = (
    "You are a blind editorial judge. Score each dimension from 0 to 100 using "
    "only the supplied material. Return exactly the requested schema."
)


def _judge_schema(dimensions: Sequence[str]) -> dict[str, Any]:
    return {
        "type": "object",
        "additionalProperties": False,
        "required": list(dimensions),
        "properties": {
            name: {"type": "number", "minimum": 0, "maximum": 100}
            for name in dimensions
        },
    }


def _score(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise HotspotError("INVALID_SCORE_COMPONENT", f"{name} must be a number")
    try:
        number = Decimal(str(value))
    except InvalidOperation as exc:
        raise HotspotError("INVALID_SCORE_COMPONENT", f"{name} must be a number") from exc
    if not number.is_finite() or not 0 <= number <= 100:
        raise HotspotError("INVALID_SCORE_COMPONENT", f"{name} must be between 0 and 100")
    return float(number.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


class HotspotScoreService(HotspotStore):
    def __init__(
        self, database: str, *, judge: JudgeModelPort,
        judges: Sequence[Mapping[str, Any]],
    ) -> None:
        self._judges = self._validate_judges(judges)
        self._judge = judge
        super().__init__(database)

    @staticmethod
    def _validate_judges(judges: object) -> list[dict[str, Any]]:
        if isinstance(judges, (str, bytes)) or not isinstance(judges, Sequence):
            raise HotspotError("SCORING_CONFIG_INVALID", "judges must be a sequence")
        if len(judges) < MIN_JUDGES:
            raise HotspotError(
                "SCORING_CONFIG_INVALID", f"at least {MIN_JUDGES} judges are required",
            )
        normalized: list[dict[str, Any]] = []
        for judge in judges:
            if not isinstance(judge, Mapping):
                raise HotspotError("SCORING_CONFIG_INVALID", "each judge must be an object")
            judge_id = judge.get("judge_id")
            if not isinstance(judge_id, str) or not judge_id.strip():
                raise HotspotError("SCORING_CONFIG_INVALID", "each judge needs a judge_id")
            model = judge.get("model")
            if not isinstance(model, str) or not model.strip():
                raise HotspotError("SCORING_CONFIG_INVALID", "each judge needs a model")
            normalized.append(dict(judge))
        if len({judge["model"] for judge in normalized}) < MIN_MODELS:
            raise HotspotError(
                "SCORING_CONFIG_INVALID", "judges must span at least two models",
            )
        if len({judge["judge_id"] for judge in normalized}) != len(normalized):
            raise HotspotError(
                "SCORING_CONFIG_INVALID", "judge_ids must be unique",
            )
        return normalized

    # -- commands ------------------------------------------------------------

    def score_hotspot(
        self, *, org_id: object, actor_id: object, trace_id: str,
        idempotency_key: str, hotspot_id: object,
    ) -> dict[str, Any]:
        tenant, actor = uuid_text(org_id, "org_id"), uuid_text(actor_id, "actor_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        trace = text(trace_id, "trace_id", 256)
        key = text(idempotency_key, "idempotency_key", 200)
        digest = hash_json({"kind": "hotspot", "hotspot_id": identity})

        # A replay must neither call the judges nor take the write lock.
        prior = self._prior_read(tenant, key, digest)
        if prior is not None:
            return prior

        # Reads happen without the write lock.  The judge calls below can take
        # minutes each; holding `BEGIN IMMEDIATE` across them would make every
        # concurrent writer fail with `database is locked`.
        candidate = self._candidate_read(tenant, identity)
        if candidate["status"] not in PANEL_GATE_STATUSES:
            raise HotspotError(
                "PIPELINE_GATE_BLOCKED", "hotspot scoring requires a verified candidate",
            )
        subject = {
            "title": candidate.get("title"),
            "summary": candidate.get("summary"),
            "category": candidate.get("category"),
            "event_date": candidate.get("event_date"),
            "sources": [
                {"url": source.get("url"), "title": source.get("title")}
                for source in candidate["sources"]
                if source.get("fetch_ok")
            ],
        }
        raw_scores = self._blind_judge(
            kind="hotspot", dimensions=HOTSPOT_DIMENSIONS, subject=subject,
        )

        with self.transaction():
            prior = self._prior(tenant, key, digest)
            if prior is not None:
                return prior
            # The judge calls can take minutes; the candidate may have been
            # rejected in that window.  Re-read the gate before persisting.
            self._require_gate(tenant, identity, "hotspot scoring")
            record = self._persist(
                tenant, identity, kind="hotspot", deliverable_ref=None,
                dimensions=HOTSPOT_DIMENSIONS, raw_scores=raw_scores,
            )
            self._emit(
                org_id=tenant, hotspot_id=identity, actor_id=actor,
                trace_id=trace, idempotency_key=key,
                event_type="hotspot.score_hotspot",
                payload={
                    "hotspot_id": identity,
                    "score_id": record["id"],
                    "aggregate": record["aggregate"],
                    "at": record["created_at"],
                },
            )
            response = {"score": record}
            self._save_command(tenant, key, digest, actor, trace, response)
            return response

    def score_output(
        self, *, org_id: object, actor_id: object, trace_id: str,
        idempotency_key: str, hotspot_id: object, deliverable_ref: str,
        deliverable: Mapping[str, Any],
    ) -> dict[str, Any]:
        tenant, actor = uuid_text(org_id, "org_id"), uuid_text(actor_id, "actor_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        trace = text(trace_id, "trace_id", 256)
        key = text(idempotency_key, "idempotency_key", 200)
        reference = text(deliverable_ref, "deliverable_ref", 200)
        if not isinstance(deliverable, Mapping):
            raise HotspotError("INVALID_HOTSPOT_COMMAND", "deliverable must be an object")
        title = text(deliverable.get("title"), "deliverable.title", 300)
        body = text(deliverable.get("body"), "deliverable.body", 20000)
        platform = deliverable.get("platform")
        if platform is not None and not isinstance(platform, str):
            raise HotspotError(
                "INVALID_HOTSPOT_COMMAND", "deliverable.platform must be a string",
            )
        digest = hash_json({
            "kind": "output", "hotspot_id": identity, "deliverable_ref": reference,
            "deliverable": {"title": title, "body": body, "platform": platform},
        })

        prior = self._prior_read(tenant, key, digest)
        if prior is not None:
            return prior

        candidate = self._candidate_read(tenant, identity)
        if candidate["status"] not in PANEL_GATE_STATUSES:
            raise HotspotError(
                "PIPELINE_GATE_BLOCKED", "output scoring requires a verified candidate",
            )
        verified_quotes = self._verified_quote_count(tenant, identity)
        subject = {
            "title": title,
            "body": body,
            "platform": platform,
            "verified_expert_quotes": verified_quotes,
        }
        raw_scores = self._blind_judge(
            kind="output", dimensions=OUTPUT_DIMENSIONS, subject=subject,
        )

        with self.transaction():
            prior = self._prior(tenant, key, digest)
            if prior is not None:
                return prior
            # The judge calls can take minutes; the candidate may have been
            # rejected in that window.  Re-read the gate before persisting.
            self._require_gate(tenant, identity, "output scoring")
            record = self._persist(
                tenant, identity, kind="output", deliverable_ref=reference,
                dimensions=OUTPUT_DIMENSIONS, raw_scores=raw_scores,
            )
            self._emit(
                org_id=tenant, hotspot_id=identity, actor_id=actor,
                trace_id=trace, idempotency_key=key,
                event_type="hotspot.score_output",
                payload={
                    "hotspot_id": identity,
                    "score_id": record["id"],
                    "deliverable_ref": reference,
                    "aggregate": record["aggregate"],
                    "at": record["created_at"],
                },
            )
            response = {"score": record}
            self._save_command(tenant, key, digest, actor, trace, response)
            return response

    # -- reads ---------------------------------------------------------------

    def history(self, *, org_id: object, hotspot_id: object) -> list[dict[str, Any]]:
        tenant = uuid_text(org_id, "org_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        with self._lock:
            rows = self._connection.execute(
                "SELECT payload, snapshot_hash FROM hotspot_scores "
                "WHERE org_id = ? AND hotspot_id = ? ORDER BY created_at, id",
                (tenant, identity),
            ).fetchall()
        return [
            {**json.loads(row["payload"]), "snapshot_hash": row["snapshot_hash"]}
            for row in rows
        ]

    def latest(
        self, *, org_id: object, hotspot_id: object,
    ) -> dict[str, dict[str, Any]]:
        latest: dict[str, dict[str, Any]] = {}
        for item in self.history(org_id=org_id, hotspot_id=hotspot_id):
            latest[item["kind"]] = item
        return latest

    # -- helpers -------------------------------------------------------------

    def _prior_read(self, org: str, key: str, digest: str) -> dict[str, Any] | None:
        """Read-only idempotency lookup; safe to call outside a transaction."""
        with self._lock:
            return self._prior(org, key, digest)

    def _require_gate(self, tenant: str, identity: str, action: str) -> None:
        """Re-check the candidate status while holding the write lock."""
        row = self._connection.execute(
            "SELECT status FROM hotspot_candidates WHERE org_id = ? AND id = ?",
            (tenant, identity),
        ).fetchone()
        if row is None:
            raise HotspotError("HOTSPOT_NOT_FOUND", "hotspot candidate does not exist")
        if row["status"] not in PANEL_GATE_STATUSES:
            raise HotspotError(
                "PIPELINE_GATE_BLOCKED",
                f"{action} requires a verified candidate",
            )

    def _candidate_read(self, tenant: str, identity: str) -> dict[str, Any]:
        with self._lock:
            row = self._connection.execute(
                "SELECT payload, status, sources_json FROM hotspot_candidates "
                "WHERE org_id = ? AND id = ?",
                (tenant, identity),
            ).fetchone()
        if row is None:
            raise HotspotError("HOTSPOT_NOT_FOUND", "hotspot candidate does not exist")
        return {
            **json.loads(row["payload"]),
            "status": row["status"],
            "sources": json.loads(row["sources_json"]),
        }

    def _verified_quote_count(self, tenant: str, identity: str) -> int:
        with self._lock:
            return self._connection.execute(
                "SELECT COUNT(*) FROM hotspot_evidence "
                "WHERE org_id = ? AND hotspot_id = ? AND quote_verified = 1",
                (tenant, identity),
            ).fetchone()[0]

    def _blind_judge(
        self, *, kind: str, dimensions: Sequence[str], subject: Mapping[str, Any],
    ) -> list[dict[str, Any]]:
        schema = _judge_schema(dimensions)
        raw_scores: list[dict[str, Any]] = []
        for judge_row in self._judges:
            prompt_messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps({
                    "kind": kind,
                    "judge_id": judge_row["judge_id"],
                    "subject": subject,
                }, ensure_ascii=False)},
            ]
            scored = self._judge(
                judge=judge_row, prompt_messages=prompt_messages,
                response_schema=schema,
            )
            # A judge port may return provider bookkeeping alongside the
            # scores, so the requested dimensions are a required subset.
            if not isinstance(scored, Mapping) or not set(dimensions) <= set(scored):
                raise HotspotError(
                    "INVALID_SCORE_COMPONENT",
                    f"judge {judge_row['judge_id']} must score exactly {list(dimensions)}",
                )
            raw_scores.append({
                "judge_id": judge_row["judge_id"],
                "model": judge_row["model"],
                "per_dimension": {
                    name: _score(scored[name], name) for name in dimensions
                },
            })
        return raw_scores

    @staticmethod
    def _aggregate(
        raw_scores: Sequence[Mapping[str, Any]], dimensions: Sequence[str],
    ) -> dict[str, float]:
        return {
            name: float(median(row["per_dimension"][name] for row in raw_scores))
            for name in dimensions
        }

    def _persist(
        self, org: str, identity: str, *, kind: str, deliverable_ref: str | None,
        dimensions: Sequence[str], raw_scores: Sequence[Mapping[str, Any]],
    ) -> dict[str, Any]:
        aggregate = self._aggregate(raw_scores, dimensions)
        # The snapshot hash covers the judgement itself, not the row identity,
        # so identical judgements hash identically across runs.
        content = {
            "hotspot_id": identity,
            "kind": kind,
            "deliverable_ref": deliverable_ref,
            "scoring_version": SCORING_VERSIONS[kind],
            "dimensions": list(dimensions),
            "aggregate": aggregate,
            "raw_scores": [dict(row) for row in raw_scores],
        }
        snapshot_hash = hash_json(content)
        record = {
            **content,
            "id": str(uuid4()),
            "org_id": org,
            "created_at": now(),
            "snapshot_hash": snapshot_hash,
        }
        self._connection.execute(
            "INSERT INTO hotspot_scores "
            "(id, org_id, hotspot_id, kind, deliverable_ref, scoring_version, "
            "snapshot_hash, payload, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (record["id"], org, identity, kind, deliverable_ref,
             SCORING_VERSIONS[kind], snapshot_hash,
             json.dumps(record, ensure_ascii=False, sort_keys=True),
             record["created_at"]),
        )
        return record


__all__ = ["HotspotScoreService"]
