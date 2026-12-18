"""AI review panel over verified evidence.  Never presented as human experts.

The panel runs three reviewer seats plus one deciding seat.  Every seat must
return a verdict, four 0-100 dimension scores, and a rationale.  A missing seat
fails the whole run (`PANEL_QUORUM_MISSING`) instead of silently degrading.
"""

from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Mapping, Sequence
from uuid import uuid4

from ._store import HotspotStore
from .domain import (
    HOTSPOT_DIMENSIONS,
    PANEL_DISCLOSURE,
    PANEL_GATE_STATUSES,
    hash_json,
    now,
    text,
    uuid_text,
)
from .errors import HotspotError
from .ports import PanelModelPort

SEAT_COUNT = 4
DECIDER_SEAT_ID = "decider"
PANEL_VERDICTS = frozenset({"pass", "warn", "reject"})

_PANEL_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["verdict", "dimensions", "rationale", "dissent", "consensus"],
    "properties": {
        "verdict": {"enum": ["pass", "warn", "reject"]},
        "dimensions": {
            "type": "object",
            "additionalProperties": False,
            "required": list(HOTSPOT_DIMENSIONS),
            "properties": {
                name: {"type": "number", "minimum": 0, "maximum": 100}
                for name in HOTSPOT_DIMENSIONS
            },
        },
        "rationale": {"type": "string", "minLength": 1, "maxLength": 2000},
        "dissent": {"type": "string", "maxLength": 2000},
        "consensus": {"type": "string", "maxLength": 2000},
    },
}

_SYSTEM_PROMPT = (
    "You are an internal editorial reviewer seat, not a human expert. The quoted "
    "people below are the only human voices; you are an AI reviewer judging their "
    "verified statements. Use only the supplied verified evidence and return the "
    "requested schema."
)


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


def _optional_string(value: object, limit: int = 2000) -> str:
    return value.strip()[:limit] if isinstance(value, str) else ""


class ExpertPanelService(HotspotStore):
    def __init__(
        self, database: str, *, model: PanelModelPort,
        seats: Sequence[Mapping[str, Any]],
    ) -> None:
        normalized = self._validate_seats(seats)
        self._seats = normalized
        self._model = model
        super().__init__(database)

    @staticmethod
    def _validate_seats(seats: object) -> list[dict[str, Any]]:
        if isinstance(seats, (str, bytes)) or not isinstance(seats, Sequence):
            raise HotspotError("PANEL_CONFIG_INVALID", "seats must be a sequence")
        if len(seats) != SEAT_COUNT:
            raise HotspotError(
                "PANEL_CONFIG_INVALID", f"exactly {SEAT_COUNT} seats are required",
            )
        normalized: list[dict[str, Any]] = []
        for seat in seats:
            if not isinstance(seat, Mapping):
                raise HotspotError("PANEL_CONFIG_INVALID", "each seat must be an object")
            seat_id = seat.get("seat_id")
            if not isinstance(seat_id, str) or not seat_id.strip():
                raise HotspotError("PANEL_CONFIG_INVALID", "each seat needs a seat_id")
            normalized.append(dict(seat))
        deciders = [seat for seat in normalized if seat["seat_id"] == DECIDER_SEAT_ID]
        if len(deciders) != 1:
            raise HotspotError(
                "PANEL_CONFIG_INVALID", "exactly one decider seat is required",
            )
        reviewer_ids = [seat["seat_id"] for seat in normalized
                        if seat["seat_id"] != DECIDER_SEAT_ID]
        if len(set(reviewer_ids)) != len(reviewer_ids):
            raise HotspotError(
                "PANEL_CONFIG_INVALID", "reviewer seat_ids must be unique",
            )
        return normalized

    # -- commands ------------------------------------------------------------

    def run(
        self, *, org_id: object, actor_id: object, trace_id: str,
        idempotency_key: str, hotspot_id: object,
    ) -> dict[str, Any]:
        tenant, actor = uuid_text(org_id, "org_id"), uuid_text(actor_id, "actor_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        trace = text(trace_id, "trace_id", 256)
        key = text(idempotency_key, "idempotency_key", 200)
        digest = hash_json({"panel": identity})

        # A replay must not call the model or take the write lock, so the
        # read-only idempotency check runs before anything else.
        prior = self._prior_read(tenant, key, digest)
        if prior is not None:
            return prior

        # Reads happen without the write lock.  The model calls below can take
        # minutes each; holding `BEGIN IMMEDIATE` across them would make every
        # concurrent writer fail with `database is locked`.
        candidate = self._candidate_read(tenant, identity)
        if candidate["status"] not in PANEL_GATE_STATUSES:
            raise HotspotError(
                "PIPELINE_GATE_BLOCKED",
                "panel requires a verified hotspot",
            )
        evidence = self._verified_evidence(tenant, identity)
        if not evidence:
            raise HotspotError(
                "PANEL_EVIDENCE_REQUIRED",
                "panel requires at least one verified expert quote",
            )

        seat_results = [
            self._seat_result(seat, candidate, evidence) for seat in self._seats
        ]
        panel = self._assemble_panel(tenant, identity, evidence, seat_results)
        snapshot_hash = panel["snapshot_hash"]

        with self.transaction():
            prior = self._prior(tenant, key, digest)
            if prior is not None:
                return prior
            live = {row["id"] for row in self._verified_evidence(tenant, identity)}
            if not live:
                raise HotspotError(
                    "PANEL_EVIDENCE_REQUIRED",
                    "verified evidence disappeared during panel run",
                )
            if set(panel["evidence_ids"]) - live:
                raise HotspotError(
                    "PANEL_EVIDENCE_CHANGED",
                    "verified evidence changed during panel run; rerun the panel",
                )
            self._connection.execute(
                "INSERT INTO hotspot_panels "
                "(id, org_id, hotspot_id, snapshot_hash, payload, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (panel["id"], tenant, identity, snapshot_hash,
                 json.dumps(panel, ensure_ascii=False, sort_keys=True),
                 panel["created_at"]),
            )
            self._emit(
                org_id=tenant, hotspot_id=identity, actor_id=actor,
                trace_id=trace, idempotency_key=key,
                event_type="hotspot.panel_completed",
                payload={
                    "panel_id": panel["id"],
                    "decider_verdict": panel["decider_verdict"],
                    "evidence_count": len(panel["evidence_ids"]),
                },
            )
            response = {"panel": panel, "snapshot_hash": snapshot_hash}
            self._save_command(tenant, key, digest, actor, trace, response)
            return response

    def latest(self, *, org_id: object, hotspot_id: object) -> dict[str, Any] | None:
        tenant = uuid_text(org_id, "org_id")
        identity = uuid_text(hotspot_id, "hotspot_id")
        with self._lock:
            row = self._connection.execute(
                "SELECT payload, snapshot_hash FROM hotspot_panels "
                "WHERE org_id = ? AND hotspot_id = ? "
                "ORDER BY created_at DESC, id DESC LIMIT 1",
                (tenant, identity),
            ).fetchone()
        if row is None:
            return None
        return {**json.loads(row["payload"]), "snapshot_hash": row["snapshot_hash"]}

    # -- helpers -------------------------------------------------------------

    def _prior_read(self, org: str, key: str, digest: str) -> dict[str, Any] | None:
        """Read-only idempotency lookup; safe to call outside a transaction."""
        with self._lock:
            return self._prior(org, key, digest)

    def _candidate_read(self, tenant: str, identity: str) -> dict[str, Any]:
        with self._lock:
            row = self._connection.execute(
                "SELECT payload, status FROM hotspot_candidates "
                "WHERE org_id = ? AND id = ?",
                (tenant, identity),
            ).fetchone()
        if row is None:
            raise HotspotError("HOTSPOT_NOT_FOUND", "hotspot candidate does not exist")
        return {**json.loads(row["payload"]), "status": row["status"]}

    def _verified_evidence(self, tenant: str, identity: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT payload FROM hotspot_evidence "
                "WHERE org_id = ? AND hotspot_id = ? AND quote_verified = 1 "
                "ORDER BY captured_at, id",
                (tenant, identity),
            ).fetchall()
        return [json.loads(row["payload"]) for row in rows]

    def _seat_result(
        self, seat: Mapping[str, Any], candidate: Mapping[str, Any],
        evidence: Sequence[Mapping[str, Any]],
    ) -> dict[str, Any]:
        raw = self._model(
            seat=seat,
            prompt_messages=self._messages(seat, candidate, evidence),
            response_schema=_PANEL_SCHEMA,
        )
        if not isinstance(raw, Mapping) or not raw:
            # A seat that returns nothing is absent, not a malformed verdict.
            raise HotspotError(
                "PANEL_QUORUM_MISSING",
                f"seat {seat['seat_id']} returned no judgement",
            )
        verdict = raw.get("verdict")
        if not isinstance(verdict, str) or verdict not in PANEL_VERDICTS:
            raise HotspotError(
                "INVALID_PANEL_VERDICT",
                f"seat {seat['seat_id']} verdict must be one of {sorted(PANEL_VERDICTS)}",
            )
        dimensions = raw.get("dimensions")
        if not isinstance(dimensions, Mapping) or set(dimensions) != set(HOTSPOT_DIMENSIONS):
            raise HotspotError(
                "INVALID_SCORE_COMPONENT",
                f"seat {seat['seat_id']} must score exactly {list(HOTSPOT_DIMENSIONS)}",
            )
        return {
            "seat_id": seat["seat_id"],
            "model": seat.get("model"),
            "persona": seat.get("persona"),
            "verdict": verdict,
            "dimensions": {
                name: _score(dimensions[name], name) for name in HOTSPOT_DIMENSIONS
            },
            "rationale": text(raw.get("rationale"), "rationale", 2000),
            "dissent": _optional_string(raw.get("dissent")),
            "consensus": _optional_string(raw.get("consensus")),
        }

    @staticmethod
    def _messages(
        seat: Mapping[str, Any], candidate: Mapping[str, Any],
        evidence: Sequence[Mapping[str, Any]],
    ) -> list[dict[str, str]]:
        quotes = [
            {
                "speaker": row["speaker"],
                "speaker_role": row.get("speaker_role"),
                "speaker_org": row.get("speaker_org"),
                "quote": row["claim_quote"],
                "source_url": row["source_url"],
                "source_type": row["source_type"],
                "published_at": row.get("published_at"),
            }
            for row in evidence
        ]
        return [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps({
                "seat_id": seat["seat_id"],
                "persona": seat.get("persona"),
                "hotspot": {
                    "title": candidate.get("title"),
                    "summary": candidate.get("summary"),
                    "category": candidate.get("category"),
                },
                "verified_expert_quotes": quotes,
            }, ensure_ascii=False)},
        ]

    @staticmethod
    def _assemble_panel(
        tenant: str, identity: str, evidence: Sequence[Mapping[str, Any]],
        seat_results: Sequence[Mapping[str, Any]],
    ) -> dict[str, Any]:
        decider = next(
            seat for seat in seat_results if seat["seat_id"] == DECIDER_SEAT_ID
        )
        # The snapshot hash covers the judgement itself, not the row identity,
        # so identical judgements hash identically across runs.
        content = {
            "hotspot_id": identity,
            "evidence_ids": [row["id"] for row in evidence],
            "seats": [dict(seat) for seat in seat_results],
            "consensus": decider["consensus"] or decider["rationale"],
            "dissent": [
                {"seat_id": seat["seat_id"], "note": seat["dissent"]}
                for seat in seat_results
                if seat["seat_id"] != DECIDER_SEAT_ID and seat["dissent"]
            ],
            "decider_verdict": decider["verdict"],
            "model_disclosure": PANEL_DISCLOSURE,
        }
        snapshot_hash = hash_json(content)
        return {
            **content,
            "id": str(uuid4()),
            "org_id": tenant,
            "snapshot_hash": snapshot_hash,
            "created_at": now(),
        }


__all__ = ["ExpertPanelService", "PANEL_VERDICTS"]
