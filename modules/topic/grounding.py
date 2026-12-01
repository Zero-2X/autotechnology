"""Human-reviewed TopicBrief grounding against persistent C01 source material."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import re
from typing import Any, Mapping, Sequence
from uuid import UUID, uuid5

from packages.contracts.knowledge_errors import KnowledgeError
from packages.contracts.source_library_errors import SourceLibraryError
from .ports.grounding import GroundingLibrary, GroundingKnowledge
from packages.contracts.rights_errors import RightsGuardError

from .brief import TopicBriefError, TopicBriefService, _hash
from .opportunity import TopicOpportunityError


class TopicGroundingError(ValueError):
    """Stable error code for quote, claim and rights checks in C05."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


_LOCATOR = re.compile(r"^excerpt:chars:(\d+)-(\d+)$")
_HASH = re.compile(r"^[0-9a-f]{64}$")
_EVIDENCE_FIELDS = {"claim_key", "plan_key", "source_snapshot_id", "quote", "occurrence"}


def _uuid(value: object, name: str) -> str:
    try:
        return str(UUID(str(value)))
    except (TypeError, ValueError) as exc:
        raise TopicGroundingError("INVALID_GROUNDING_COMMAND", f"{name} must be a UUID") from exc


def _text(value: object, name: str, maximum: int) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > maximum:
        raise TopicGroundingError("INVALID_GROUNDING_COMMAND", f"{name} must be nonempty and at most {maximum} characters")
    return value.strip()


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _derived_key(key: str, operation: str) -> str:
    return "c05:" + sha256(f"{key}:{operation}".encode("utf-8")).hexdigest()


def _locate(excerpt: str, quote: str, occurrence: int) -> tuple[str, int, int]:
    if type(occurrence) is not int or occurrence < 0:
        raise TopicGroundingError("EVIDENCE_LOCATOR_INVALID", "quote occurrence must be a nonnegative integer")
    positions: list[int] = []
    cursor = 0
    while True:
        found = excerpt.find(quote, cursor)
        if found < 0:
            break
        positions.append(found)
        cursor = found + 1
    if occurrence >= len(positions):
        raise TopicGroundingError("EVIDENCE_QUOTE_NOT_FOUND", "quote does not occur at the selected position in this source snapshot")
    start = positions[occurrence]
    end = start + len(quote)
    return f"excerpt:chars:{start}-{end}", start, end


class TopicGroundingService:
    """Coordinates KnowledgeService writes with a draft TopicBrief.

    Knowledge records and C01 source snapshots share one SQLite connection. The
    TopicBrief stays in the topic-intelligence database; only stable IDs and
    hashes cross that boundary. Repeated partial commands use derived, stable
    Knowledge idempotency keys so an interrupted request can resume safely.
    """

    def __init__(self, briefs: TopicBriefService, library: GroundingLibrary,
                 knowledge: GroundingKnowledge) -> None:
        self.briefs = briefs
        self.library = library
        self.knowledge = knowledge

    def _scope(self, *, org_id: str, actor_id: str, trace_id: str, key: str,
               entry: Mapping[str, Any], brief: Mapping[str, Any], snapshot_id: str,
               action: str) -> str:
        source = entry.get("source") or {}
        snapshot = entry.get("snapshot") or {}
        material = entry.get("material")
        if snapshot.get("id") != snapshot_id or snapshot.get("status") != "usable":
            raise TopicGroundingError("SOURCE_SNAPSHOT_NOT_USABLE", "evidence requires a usable C01 source snapshot")
        if source.get("status") in {"expired", "revoked", "blocked"} or not entry.get("material_available") or not isinstance(material, Mapping):
            raise TopicGroundingError("SOURCE_MATERIAL_UNAVAILABLE", "source snapshot has no usable, hash-verified material")
        rights = entry.get("effective_rights")
        record = entry.get("rights_record")
        if not isinstance(rights, Mapping) or rights.get("status") != "verified" or not isinstance(record, Mapping):
            raise TopicGroundingError("RIGHTS_REVIEW_REQUIRED", "source has no current verified usage-rights version")
        if record.get("status") != "verified" or record.get("current_version_id") != rights.get("id"):
            raise TopicGroundingError("RIGHTS_VERSION_NOT_CURRENT", "source rights version is no longer current")
        if snapshot_id not in rights.get("source_snapshot_ids", []):
            raise TopicGroundingError("RIGHTS_SNAPSHOT_MISMATCH", "current rights version does not cover this source snapshot")
        authorization_time = datetime.now(timezone.utc)
        scope_index = 0
        permitted_regions = rights.get("permitted_regions", [])
        permitted_locales = rights.get("permitted_locales", [])
        for locale in brief["locales"]:
            for market in brief["markets"]:
                # rights_guard_decisions is unique by rights version, checked_at
                # and decision. Give checks within this one scope sweep distinct
                # microsecond timestamps so bilingual briefs do not collide.
                now = (authorization_time + timedelta(microseconds=scope_index)).isoformat(
                    timespec="microseconds").replace("+00:00", "Z")
                scope_index += 1
                request_id = _derived_key(key, f"rights:{action}:{rights['id']}:{market}:{locale}:{now}")
                checked_market = market if market in permitted_regions else "GLOBAL" if "GLOBAL" in permitted_regions else market
                checked_locale = locale if locale in permitted_locales else "GLOBAL" if "GLOBAL" in permitted_locales else locale
                try:
                    decision = self.library.guard.check_authorization(
                        org_id=org_id, rights_record_version_id=rights["id"], actor_id=actor_id,
                        trace_id=trace_id, idempotency_key=request_id, region=checked_market, locale=checked_locale,
                        media="text", use="derivative", as_of=now,
                    )
                except RightsGuardError as exc:
                    raise TopicGroundingError(exc.code, str(exc)) from exc
                if not decision["allowed"]:
                    raise TopicGroundingError("RIGHTS_SCOPE_NOT_PERMITTED",
                                              "current rights do not cover every brief locale, market and derivative text use")
        return str(rights["id"])

    def _prepared_evidence(self, *, org_id: str, actor_id: str, trace_id: str,
                           key: str, brief: Mapping[str, Any], rows: Sequence[object]) -> list[dict[str, Any]]:
        if isinstance(rows, (str, bytes, Mapping)) or not isinstance(rows, Sequence) or not 1 <= len(rows) <= 100:
            raise TopicGroundingError("INVALID_GROUNDING_COMMAND", "evidence must contain 1 to 100 references")
        claim_specs = {item["claim_key"]: item for item in brief["claim_specs"]}
        plans = {item["key"]: item for item in brief["evidence_plan"]}
        seen: set[tuple[str, str, str, str, int]] = set()
        prepared: list[dict[str, Any]] = []
        for index, item in enumerate(rows):
            if not isinstance(item, Mapping) or set(item) != _EVIDENCE_FIELDS:
                raise TopicGroundingError("INVALID_GROUNDING_COMMAND", "each evidence entry must contain only claim, plan, snapshot, quote and occurrence")
            claim_key = _text(item["claim_key"], "claim_key", 128)
            plan_key = _text(item["plan_key"], "plan_key", 128)
            if claim_key not in claim_specs or plan_key not in plans:
                raise TopicGroundingError("CLAIM_EVIDENCE_PLAN_MISSING", "evidence refers to an unknown claim or plan")
            if plan_key not in claim_specs[claim_key]["evidence_plan_refs"]:
                raise TopicGroundingError("CLAIM_EVIDENCE_PLAN_MISSING", "evidence plan is not linked to this claim")
            snapshot_id = _uuid(item["source_snapshot_id"], "source_snapshot_id")
            quote = _text(item["quote"], "quote", 16384)
            occurrence = item["occurrence"]
            if type(occurrence) is not int or occurrence < 0:
                raise TopicGroundingError("EVIDENCE_LOCATOR_INVALID", "occurrence must be a nonnegative integer")
            identity = (claim_key, plan_key, snapshot_id, quote, occurrence)
            if identity in seen:
                raise TopicGroundingError("DUPLICATE_EVIDENCE", "duplicate evidence references are not allowed")
            seen.add(identity)
            try:
                entry = self.library.get(snapshot_id)
            except (SourceLibraryError, ValueError) as exc:
                raise TopicGroundingError(getattr(exc, "code", "SOURCE_SNAPSHOT_UNAVAILABLE"), str(exc)) from exc
            if entry["snapshot"].get("org_id") not in (None, org_id):
                raise TopicGroundingError("TENANT_SCOPE_VIOLATION", "source snapshot is outside this organization")
            if not entry.get("material_available") or not isinstance(entry.get("material"), Mapping):
                raise TopicGroundingError("SOURCE_MATERIAL_UNAVAILABLE", "source snapshot has no hash-verified excerpt")
            excerpt = entry["material"].get("excerpt")
            if not isinstance(excerpt, str):
                raise TopicGroundingError("SOURCE_MATERIAL_UNAVAILABLE", "source excerpt is unavailable")
            locator, start, end = _locate(excerpt, quote, occurrence)
            rights_id = self._scope(org_id=org_id, actor_id=actor_id, trace_id=trace_id,
                                    key=key, entry=entry, brief=brief,
                                    snapshot_id=snapshot_id, action=f"ground-{index}")
            prepared.append({"claim_key": claim_key, "plan_key": plan_key,
                "source_snapshot_id": snapshot_id, "quote": quote, "locator": locator,
                "start": start, "end": end, "source_hash": entry["snapshot"]["content_hash"],
                "rights_record_version_id": rights_id,
                "rights_snapshot_hash": entry["effective_rights"]["snapshot_hash"], "index": index})
        covered_claims = {item["claim_key"] for item in prepared}
        if covered_claims != set(claim_specs):
            raise TopicGroundingError("CLAIM_EVIDENCE_PLAN_MISSING", "each core Claim needs at least one exact source citation")
        covered_plans = {item["plan_key"] for item in prepared}
        if any(plan["required"] and key not in covered_plans for key, plan in plans.items()):
            raise TopicGroundingError("EVIDENCE_PLAN_INCOMPLETE", "every required evidence plan needs a source citation")
        return prepared

    def _claim(self, *, org_id: str, actor_id: str, trace_id: str,
               key: str, brief: Mapping[str, Any], claim_spec: Mapping[str, Any]) -> dict[str, Any]:
        claim_key = claim_spec["claim_key"]
        claim_id = _derived_key(key, "claim:" + sha256(claim_key.encode()).hexdigest())
        try:
            created = self.knowledge.create_claim(org_id=org_id, actor_id=actor_id, trace_id=trace_id,
                idempotency_key=claim_id, entity_ids=[], statement=claim_spec["statement"], fact_type="fact",
                applicable_regions=brief["markets"], applicable_locales=brief["locales"])
            claim = self.knowledge.get_claim(org_id=org_id, claim_id=created["claim"]["id"])
            if claim["status"] not in {"draft", "verified"} or claim["statement"] != claim_spec["statement"]:
                raise TopicGroundingError("CLAIM_NOT_VERIFIED", "claim is not usable or differs from this brief")
            return claim
        except KnowledgeError as exc:
            raise TopicGroundingError(exc.code, str(exc)) from exc

    def ground(self, *, org_id: UUID | str, brief_id: UUID | str, actor_id: UUID | str,
               trace_id: str, idempotency_key: str, expected_version_no: int,
               evidence: Sequence[object]) -> dict[str, Any]:
        tenant, actor = _uuid(org_id, "org_id"), _uuid(actor_id, "actor_id")
        brief_identity = _uuid(brief_id, "brief_id")
        if not isinstance(trace_id, str) or not trace_id.strip() or len(trace_id) > 256:
            raise TopicGroundingError("INVALID_GROUNDING_COMMAND", "trace_id is invalid")
        if not isinstance(idempotency_key, str) or not 1 <= len(idempotency_key.strip()) <= 160:
            raise TopicGroundingError("IDEMPOTENCY_KEY_REQUIRED", "a valid idempotency key is required")
        key = idempotency_key.strip()
        if type(expected_version_no) is not int or expected_version_no < 1:
            raise TopicGroundingError("VERSION_CONFLICT", "expected_version_no must be positive")
        if tenant != self.library.org_id:
            raise TopicGroundingError("TENANT_SCOPE_VIOLATION", "C01 source library belongs to a different organization")
        command_payload = {"brief_id": brief_identity, "expected_version_no": expected_version_no,
                           "evidence": list(evidence) if isinstance(evidence, Sequence) and not isinstance(evidence, (str, bytes)) else evidence}
        with self.library.lock, self.briefs._lock:
            try:
                prior = self.briefs.reserve_grounding_command(org_id=tenant, actor_id=actor,
                    trace_id=trace_id, idempotency_key=key, payload=command_payload)
            except (TopicBriefError, TypeError, ValueError) as exc:
                raise TopicGroundingError(getattr(exc, "code", "INVALID_GROUNDING_COMMAND"), str(exc)) from exc
            if prior is not None:
                return prior
            brief = self.briefs.get(org_id=tenant, brief_id=brief_identity)
            if brief["version_no"] != expected_version_no:
                raise TopicGroundingError("VERSION_CONFLICT", "brief version changed")
            if brief["status"] != "draft":
                raise TopicGroundingError("IMMUTABLE_GROUNDING", "only a draft brief can be grounded")
            try:
                self.briefs.opportunities.assert_brief_eligible(org_id=tenant,
                                                                 opportunity_id=brief["opportunity_id"])
            except TopicOpportunityError as exc:
                raise TopicGroundingError("TOPIC_BRIEF_NOT_ELIGIBLE", "opportunity is no longer shortlisted") from exc
            prepared = self._prepared_evidence(org_id=tenant, actor_id=actor,
                trace_id=trace_id, key=key, brief=brief, rows=evidence)
            claim_rows = {item["claim_key"]: self._claim(org_id=tenant, actor_id=actor,
                trace_id=trace_id, key=key, brief=brief, claim_spec=item)
                for item in brief["claim_specs"]}
            evidence_rows: list[dict[str, Any]] = []
            for item in prepared:
                claim = claim_rows[item["claim_key"]]
                evidence_key = _derived_key(key, f"evidence:{item['index']}:{claim['id']}")
                try:
                    created = self.knowledge.create_evidence(org_id=tenant, actor_id=actor,
                        trace_id=trace_id, idempotency_key=evidence_key,
                        source_snapshot_id=item["source_snapshot_id"], claim_id=claim["id"],
                        rights_record_version_id=item["rights_record_version_id"],
                        quote=item["quote"], locator=item["locator"], evidence_type="quote",
                        applicable_regions=brief["markets"], applicable_locales=brief["locales"])
                    current = self.knowledge.get_evidence(org_id=tenant,
                                                         evidence_id=created["evidence"]["id"])
                    if current["status"] == "captured":
                        self.knowledge.validate_evidence(org_id=tenant, evidence_id=current["id"],
                            actor_id=actor, trace_id=trace_id,
                            idempotency_key=_derived_key(key, "validate-evidence:" + current["id"]),
                            expected_version=current["version"], reason="C05 人工定位与授权核验")
                        current = self.knowledge.get_evidence(org_id=tenant, evidence_id=current["id"])
                    if current["status"] != "valid" or current["claim_id"] != claim["id"]:
                        raise TopicGroundingError("EVIDENCE_NOT_VALID", "evidence is not valid for this claim")
                except KnowledgeError as exc:
                    raise TopicGroundingError(exc.code, str(exc)) from exc
                evidence_rows.append({"claim_key": item["claim_key"], "plan_key": item["plan_key"],
                    "evidence_id": current["id"], "source_snapshot_id": current["source_snapshot_id"],
                    "source_hash": item["source_hash"],
                    "rights_record_version_id": current["rights_record_version_id"],
                    "rights_snapshot_hash": item["rights_snapshot_hash"],
                    "evidence_hash": current["content_hash"], "evidence_version": current["version"],
                    "quote_hash": sha256(current["quote"].encode("utf-8")).hexdigest(),
                    "locator": current["locator"]})
            for claim in claim_rows.values():
                if claim["status"] == "draft":
                    try:
                        self.knowledge.transition_claim(org_id=tenant, claim_id=claim["id"], actor_id=actor,
                            trace_id=trace_id,
                            idempotency_key=_derived_key(key, "verify-claim:" + claim["id"]),
                            action="verify", expected_version=claim["version"], reason="C05 人工事实核证")
                        claim.update(self.knowledge.get_claim(org_id=tenant, claim_id=claim["id"]))
                    except KnowledgeError as exc:
                        raise TopicGroundingError(exc.code, str(exc)) from exc
                if claim["status"] != "verified":
                    raise TopicGroundingError("CLAIM_NOT_VERIFIED", "claim verification is incomplete")
            snapshot = {
                "brief_id": brief_identity, "brief_version_no": expected_version_no,
                "claims": [{"claim_key": claim_spec["claim_key"],
                            "claim_id": claim_rows[claim_spec["claim_key"]]["id"],
                            "claim_hash": claim_rows[claim_spec["claim_key"]]["content_hash"],
                            "claim_version": claim_rows[claim_spec["claim_key"]]["version"]}
                           for claim_spec in brief["claim_specs"]],
                "evidence": evidence_rows,
            }
            snapshot_hash = _hash(snapshot)
            package_id = str(uuid5(UUID(brief_identity), "c05-grounding:" + snapshot_hash))
            try:
                result = self.briefs.attach_grounding(org_id=tenant, brief_id=brief_identity,
                    actor_id=actor, trace_id=trace_id, idempotency_key=_derived_key(key, "attach-brief"),
                    expected_version_no=expected_version_no, grounding_package_id=package_id,
                    grounding_content_hash=snapshot_hash, grounding_snapshot=snapshot)
            except TopicBriefError as exc:
                raise TopicGroundingError(exc.code, str(exc)) from exc
            response = {"brief": result["brief"], "grounding_snapshot": snapshot,
                        "grounding_package_id": package_id, "grounding_content_hash": snapshot_hash}
            try:
                self.briefs.complete_grounding_command(org_id=tenant, actor_id=actor,
                    trace_id=trace_id, idempotency_key=key, payload=command_payload, result=response)
            except TopicBriefError as exc:
                raise TopicGroundingError(exc.code, str(exc)) from exc
            return response

    def verify_brief(self, org_id: str, actor_id: str, trace_id: str,
                     brief: Mapping[str, Any]) -> None:
        with self.library.lock:
            self._verify_brief_locked(org_id, actor_id, trace_id, brief)

    def _verify_brief_locked(self, org_id: str, actor_id: str, trace_id: str,
                             brief: Mapping[str, Any]) -> None:
        tenant = _uuid(org_id, "org_id")
        actor = _uuid(actor_id, "actor_id")
        if tenant != self.library.org_id:
            raise TopicGroundingError("TENANT_SCOPE_VIOLATION", "C01 source library belongs to a different organization")
        snapshot = brief.get("grounding_snapshot")
        if (not isinstance(snapshot, Mapping) or snapshot.get("brief_id") != brief.get("id") or
                snapshot.get("brief_version_no") != brief.get("version_no")):
            raise TopicGroundingError("GROUNDING_REQUIRED", "brief has no C05 verified grounding snapshot")
        content_hash = _hash(snapshot)
        if content_hash != brief.get("grounding_content_hash"):
            raise TopicGroundingError("GROUNDING_HASH_MISMATCH", "grounding snapshot has changed")
        package_id = str(uuid5(UUID(str(brief["id"])), "c05-grounding:" + content_hash))
        if package_id != brief.get("grounding_package_id") or int(brief.get("grounding_revision", 0)) < 1:
            raise TopicGroundingError("GROUNDING_HASH_MISMATCH", "grounding package identity is invalid")
        claim_rows = snapshot.get("claims")
        evidence_rows = snapshot.get("evidence")
        if not isinstance(claim_rows, list) or not isinstance(evidence_rows, list) or not claim_rows or not evidence_rows:
            raise TopicGroundingError("GROUNDING_REQUIRED", "brief has no complete claim and evidence mapping")
        specs = {item["claim_key"]: item for item in brief["claim_specs"]}
        claims = {item.get("claim_key"): item for item in claim_rows if isinstance(item, Mapping)}
        if set(claims) != set(specs) or list(brief.get("claim_ids", [])) != [claims[key]["claim_id"] for key in specs]:
            raise TopicGroundingError("GROUNDING_CLAIM_MISMATCH", "grounding claims do not match the brief")
        allowed_evidence = {item.get("evidence_id"): item for item in evidence_rows if isinstance(item, Mapping)}
        if len(allowed_evidence) != len(evidence_rows):
            raise TopicGroundingError("GROUNDING_EVIDENCE_MISMATCH", "grounding contains duplicate evidence IDs")
        plan_to_evidence: dict[str, set[str]] = {item["key"]: set(item["evidence_refs"]) for item in brief["evidence_plan"]}
        if any(not refs <= set(allowed_evidence) for refs in plan_to_evidence.values()):
            raise TopicGroundingError("GROUNDING_EVIDENCE_MISMATCH", "brief evidence references are outside the grounding snapshot")
        now = datetime.now(timezone.utc)
        for claim_key, mapping in claims.items():
            claim_id = _uuid(mapping.get("claim_id"), "claim_id")
            spec = specs[claim_key]
            try:
                claim = self.knowledge.get_claim(org_id=tenant, claim_id=claim_id)
            except KnowledgeError as exc:
                raise TopicGroundingError(exc.code, str(exc)) from exc
            if (claim.get("status") != "verified" or claim.get("freshness_status") != "fresh" or
                    claim.get("statement") != spec.get("statement") or
                    claim.get("content_hash") != mapping.get("claim_hash") or
                    claim.get("version") != mapping.get("claim_version") or
                    spec.get("knowledge_claim_id") != claim_id):
                raise TopicGroundingError("CLAIM_NOT_VERIFIED", "a brief Claim is missing, stale or has changed")
            claim_evidence = {item["evidence_id"] for item in evidence_rows if item["claim_key"] == claim_key}
            if not claim_evidence or not claim_evidence <= set(allowed_evidence):
                raise TopicGroundingError("CLAIM_EVIDENCE_PLAN_MISSING", "each core Claim needs linked evidence")
            if not any(plan_to_evidence[plan_key] & claim_evidence for plan_key in spec["evidence_plan_refs"]):
                raise TopicGroundingError("CLAIM_EVIDENCE_PLAN_MISSING", "Claim evidence is not attached to its declared plan")
        for plan in brief["evidence_plan"]:
            if plan["required"] and not plan_to_evidence[plan["key"]]:
                raise TopicGroundingError("EVIDENCE_PLAN_INCOMPLETE", "required plan has no evidence")
        for evidence_id, saved in allowed_evidence.items():
            try:
                item = self.knowledge.get_evidence(org_id=tenant, evidence_id=evidence_id)
            except KnowledgeError as exc:
                raise TopicGroundingError(exc.code, str(exc)) from exc
            claim = claims.get(saved.get("claim_key"))
            if (item.get("status") != "valid" or claim is None or item.get("claim_id") != claim.get("claim_id") or
                    item.get("source_snapshot_id") != saved.get("source_snapshot_id") or
                    item.get("rights_record_version_id") != saved.get("rights_record_version_id") or
                    item.get("locator") != saved.get("locator") or
                    item.get("content_hash") != saved.get("evidence_hash") or
                    item.get("version") != saved.get("evidence_version") or
                    sha256(item.get("quote", "").encode("utf-8")).hexdigest() != saved.get("quote_hash")):
                raise TopicGroundingError("EVIDENCE_NOT_VALID", "a linked Evidence record is missing or has changed")
            locator = _LOCATOR.fullmatch(str(item.get("locator") or ""))
            if not locator:
                raise TopicGroundingError("EVIDENCE_LOCATOR_INVALID", "evidence locator is not a server-generated excerpt position")
            start, end = int(locator.group(1)), int(locator.group(2))
            try:
                entry = self.library.get(item["source_snapshot_id"])
            except (SourceLibraryError, ValueError) as exc:
                raise TopicGroundingError(getattr(exc, "code", "SOURCE_SNAPSHOT_UNAVAILABLE"), str(exc)) from exc
            excerpt = (entry.get("material") or {}).get("excerpt") if entry.get("material_available") else None
            if (entry["snapshot"].get("content_hash") != saved.get("source_hash") or
                    entry["snapshot"].get("status") != "usable" or not isinstance(excerpt, str) or
                    excerpt[start:end] != item.get("quote") or end - start != len(item.get("quote", ""))):
                raise TopicGroundingError("EVIDENCE_SOURCE_MISMATCH", "quote or locator no longer matches the hash-verified source excerpt")
            rights_id = self._scope(org_id=tenant, actor_id=actor,
                trace_id=trace_id, key=brief["grounding_content_hash"],
                entry=entry, brief=brief, snapshot_id=item["source_snapshot_id"], action="lock-check")
            if rights_id != item.get("rights_record_version_id"):
                raise TopicGroundingError("RIGHTS_VERSION_NOT_CURRENT", "current rights version changed after grounding")
            if entry["effective_rights"].get("snapshot_hash") != saved.get("rights_snapshot_hash"):
                raise TopicGroundingError("RIGHTS_VERSION_NOT_CURRENT", "current rights snapshot hash changed after grounding")
            for field in ("valid_from", "valid_to", "review_due_at"):
                value = item.get(field)
                if value:
                    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                    if field == "valid_from" and parsed > now or field != "valid_from" and parsed <= now:
                        raise TopicGroundingError("EVIDENCE_STALE", "evidence is outside its active review period")


__all__ = ["TopicGroundingError", "TopicGroundingService"]
