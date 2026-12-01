from hashlib import sha256
import json
from uuid import uuid4

import pytest

from apps.workspace_services import create_source_library as ContentSourceLibrary
from apps.workspace_services import create_topic_grounding as TopicGroundingService
from modules.topic import GroundedBriefPolicyGate, TopicBriefError, TopicBriefService, TopicGroundingError, TopicOpportunityService, TopicSignalImportService


SCORES = {"demand": 80, "relevance": 90, "evidence_availability": 70,
          "differentiation": 60, "timeliness": 50, "cost": 20, "risk": 10}
EXCERPT = "Vector search adds latency. Vector search improves recall."


@pytest.fixture
def context(tmp_path):
    org_id, editor_id, grounder_id, approver_id = (str(uuid4()) for _ in range(4))
    signals = TopicSignalImportService()
    opportunities = TopicOpportunityService(signals)
    library = ContentSourceLibrary(tmp_path / "source-library.sqlite3", org_id=org_id)

    signal_id = signals.import_json(
        org_id=org_id, actor_id=editor_id, trace_id="c05-setup",
        idempotency_key="c05-signal", rows=[{
            "source_type": "manual", "source_ref": "synthetic:c05", "captured_at": "2026-11-01T00:00:00Z",
            "locale": "en-US", "region": "US", "title": "Synthetic retrieval note",
            "summary": "Synthetic source for isolated grounding tests.",
            "usage_rights_status": "verified", "terms_snapshot_ref": "synthetic:terms",
            "license_ref": None, "permitted_use": "editorial", "confidence": 0.9,
        }],
    )["results"][0]["signal_id"]
    opportunity = opportunities.score(
        org_id=org_id, actor_id=editor_id, trace_id="c05-setup",
        idempotency_key="c05-opportunity", signal_ids=[signal_id], canonical_topic="Vector retrieval",
        scores=SCORES, expires_at="2099-01-01T00:00:00Z",
    )["opportunity"]
    opportunities.shortlist(
        org_id=org_id, opportunity_id=opportunity["id"], actor_id=editor_id,
        trace_id="c05-setup", idempotency_key="c05-shortlist", expected_version=0,
        decision_reason="Synthetic fixture",
    )

    source = library.capture({
        "title": "Synthetic retrieval note", "author": "Synthetic Author", "language": "en-US",
        "topics": ["search"], "source_url": "https://example.org/synthetic-retrieval",
        "excerpt": EXCERPT, "method": "manual", "collection_basis": "owned",
        "collection_note": "Synthetic material for isolated tests.",
        "terms_url": "https://example.org/synthetic-terms",
        "terms_excerpt": "Synthetic permission covers derivative text use.",
    }, actor_id=editor_id, idempotency_key="c05-source")
    source = library.transition(
        source["snapshot"]["id"], action="quarantine", expected_revision=source["revision"],
        reason="Synthetic review", actor_id=grounder_id, idempotency_key="c05-source-quarantine",
    )
    source = library.transition(
        source["snapshot"]["id"], action="mark_usable", expected_revision=source["revision"],
        reason="Synthetic material is usable", actor_id=grounder_id, idempotency_key="c05-source-usable",
    )
    source = library.declare_rights(source["snapshot"]["id"], {
        "rights_holder": "Synthetic Author", "license_ref": "https://example.org/synthetic-license",
        "permitted_regions": ["US"], "permitted_locales": ["en-US"],
        "permitted_media": ["text"], "permitted_use": "derivative",
    }, actor_id=editor_id, idempotency_key="c05-rights")
    rights_version = source["rights_versions"][-1]
    source = library.change_rights(
        source["snapshot"]["id"], rights_version["id"], action="verify",
        reason="Synthetic rights review", expected_version=rights_version["version_no"],
        actor_id=grounder_id, idempotency_key="c05-rights-verify",
    )

    briefs = TopicBriefService(opportunities, GroundedBriefPolicyGate())
    grounding = TopicGroundingService(briefs, library)
    briefs.grounding_gate = grounding.verify_brief
    value = {
        "org_id": org_id, "editor_id": editor_id, "grounder_id": grounder_id,
        "approver_id": approver_id, "signals": signals, "opportunities": opportunities,
        "library": library, "briefs": briefs, "grounding": grounding,
        "opportunity": opportunity, "source": source,
    }
    yield value
    library.close()
    opportunities.close()
    signals.close()


def create_brief(context, *, locales=None, markets=None):
    return context["briefs"].create(
        org_id=context["org_id"], opportunity_id=context["opportunity"]["id"],
        actor_id=context["editor_id"], trace_id="c05-create", idempotency_key="c05-brief-" + str(uuid4()),
        content={
            "audience": {"role": "engineer", "experience_level": "senior",
                         "job_to_be_done": "evaluate retrieval tradeoffs"},
            "problem_statement": "Teams need to evaluate retrieval tradeoffs.",
            "core_claims": [{"claim_key": "claim-1", "statement": "Vector search can improve recall.",
                             "evidence_plan_keys": ["plan-1"]}],
            "evidence_plan": [{"key": "plan-1", "required": True, "evidence_refs": []}],
            "original_angle": "Compare measurable tradeoffs.",
            "locales": locales or ["en-US"], "markets": markets or ["US"],
            "expected_channels": ["technical-blog"],
        },
    )["brief"]


def evidence_command(context, *, quote="Vector search", occurrence=1):
    return [{
        "claim_key": "claim-1", "plan_key": "plan-1",
        "source_snapshot_id": context["source"]["snapshot"]["id"],
        "quote": quote, "occurrence": occurrence,
    }]


def test_grounding_persists_exact_quote_locator_and_rechecks_as_approver(context):
    brief = create_brief(context)
    command = evidence_command(context)
    result = context["grounding"].ground(
        org_id=context["org_id"], brief_id=brief["id"], actor_id=context["grounder_id"],
        trace_id="c05-ground", idempotency_key="c05-ground", expected_version_no=1, evidence=command,
    )
    saved = result["brief"]
    citation = saved["grounding_snapshot"]["evidence"][0]
    start = EXCERPT.index("Vector search", EXCERPT.index("Vector search") + 1)
    assert citation["locator"] == f"excerpt:chars:{start}-{start + len('Vector search')}"
    assert citation["quote_hash"] == sha256(b"Vector search").hexdigest()
    assert "quote" not in citation and saved["evidence_plan"][0]["evidence_refs"] == [citation["evidence_id"]]
    assert context["grounding"].knowledge.get_evidence(
        org_id=context["org_id"], evidence_id=citation["evidence_id"],
    )["quote"] == "Vector search"

    assert context["grounding"].ground(
        org_id=context["org_id"], brief_id=brief["id"], actor_id=context["grounder_id"],
        trace_id="c05-ground-replay", idempotency_key="c05-ground", expected_version_no=1,
        evidence=command,
    ) == result
    with pytest.raises(TopicGroundingError) as reused:
        context["grounding"].ground(
            org_id=context["org_id"], brief_id=brief["id"], actor_id=context["grounder_id"],
            trace_id="c05-ground-replay", idempotency_key="c05-ground", expected_version_no=1,
            evidence=evidence_command(context, quote="improves recall", occurrence=0),
        )
    assert reused.value.code == "IDEMPOTENCY_KEY_REUSED"

    with pytest.raises(TopicBriefError) as creator_lock:
        context["briefs"].lock(
            org_id=context["org_id"], brief_id=brief["id"], actor_id=context["editor_id"],
            trace_id="c05-lock", idempotency_key="c05-creator-lock", expected_version_no=1,
            policy_snapshot_ref=GroundedBriefPolicyGate.snapshot_ref,
        )
    assert creator_lock.value.code == "BRIEF_CREATOR_CANNOT_APPROVE"

    approved = context["briefs"].approve(
        org_id=context["org_id"], brief_id=brief["id"], actor_id=context["approver_id"],
        trace_id="c05-approval-trace", idempotency_key="c05-approve", if_match='"1"',
        policy_snapshot_ref=GroundedBriefPolicyGate.snapshot_ref,
    )["brief"]
    assert approved["status"] == "approved"
    decision = json.loads(context["library"].connection.execute(
        "SELECT envelope FROM rights_guard_decisions ORDER BY rowid DESC LIMIT 1",
    ).fetchone()[0])
    assert decision["actor_id"] == context["approver_id"]
    assert decision["trace_id"] == "c05-approval-trace"


def test_invalid_quote_does_not_create_claim_evidence_or_lockable_grounding(context):
    brief = create_brief(context)
    with pytest.raises(TopicGroundingError) as error:
        context["grounding"].ground(
            org_id=context["org_id"], brief_id=brief["id"], actor_id=context["grounder_id"],
            trace_id="c05-bad-quote", idempotency_key="c05-bad-quote", expected_version_no=1,
            evidence=evidence_command(context, quote="Text not present in source", occurrence=0),
        )
    assert error.value.code == "EVIDENCE_QUOTE_NOT_FOUND"
    assert context["briefs"].get(org_id=context["org_id"], brief_id=brief["id"])["grounding_snapshot"] is None
    assert context["library"].connection.execute("SELECT COUNT(*) FROM claims").fetchone()[0] == 0
    assert context["library"].connection.execute("SELECT COUNT(*) FROM evidences").fetchone()[0] == 0


def test_grounding_rejects_unlinked_plan_invalid_occurrence_and_other_tenant(context):
    brief = create_brief(context)
    wrong_plan = evidence_command(context)
    wrong_plan[0]["plan_key"] = "plan-not-linked"
    with pytest.raises(TopicGroundingError) as plan_error:
        context["grounding"].ground(
            org_id=context["org_id"], brief_id=brief["id"], actor_id=context["grounder_id"],
            trace_id="c05-wrong-plan", idempotency_key="c05-wrong-plan", expected_version_no=1,
            evidence=wrong_plan,
        )
    assert plan_error.value.code == "CLAIM_EVIDENCE_PLAN_MISSING"

    with pytest.raises(TopicGroundingError) as occurrence_error:
        context["grounding"].ground(
            org_id=context["org_id"], brief_id=brief["id"], actor_id=context["grounder_id"],
            trace_id="c05-bad-occurrence", idempotency_key="c05-bad-occurrence", expected_version_no=1,
            evidence=evidence_command(context, occurrence=2),
        )
    assert occurrence_error.value.code == "EVIDENCE_QUOTE_NOT_FOUND"

    with pytest.raises(TopicGroundingError) as tenant_error:
        context["grounding"].ground(
            org_id=str(uuid4()), brief_id=brief["id"], actor_id=context["grounder_id"],
            trace_id="c05-other-tenant", idempotency_key="c05-other-tenant", expected_version_no=1,
            evidence=evidence_command(context),
        )
    assert tenant_error.value.code == "TENANT_SCOPE_VIOLATION"
    assert context["library"].connection.execute("SELECT COUNT(*) FROM claims").fetchone()[0] == 0
    assert context["library"].connection.execute("SELECT COUNT(*) FROM evidences").fetchone()[0] == 0


def test_grounding_rejects_nonusable_source_snapshot(context):
    brief = create_brief(context)
    snapshot_id = context["source"]["snapshot"]["id"]
    current = context["library"].get(snapshot_id)
    context["library"].transition(
        snapshot_id, action="expire", expected_revision=current["revision"],
        reason="Synthetic expiration", actor_id=context["grounder_id"],
        idempotency_key="c05-expire-source",
    )
    with pytest.raises(TopicGroundingError) as error:
        context["grounding"].ground(
            org_id=context["org_id"], brief_id=brief["id"], actor_id=context["grounder_id"],
            trace_id="c05-ground-expired", idempotency_key="c05-ground-expired",
            expected_version_no=1, evidence=evidence_command(context),
        )
    assert error.value.code == "SOURCE_SNAPSHOT_NOT_USABLE"
    assert context["library"].connection.execute("SELECT COUNT(*) FROM claims").fetchone()[0] == 0
    assert context["library"].connection.execute("SELECT COUNT(*) FROM evidences").fetchone()[0] == 0


def test_grounding_rejects_source_material_hash_mismatch(context):
    brief = create_brief(context)
    snapshot_id = context["source"]["snapshot"]["id"]
    connection = context["library"].connection
    connection.execute("DROP TRIGGER studio_source_materials_no_update")
    row = connection.execute(
        "SELECT material_json FROM studio_source_materials WHERE snapshot_id = ?", (snapshot_id,),
    ).fetchone()
    tampered = row["material_json"].replace("Vector search", "Changed source", 1)
    connection.execute(
        "UPDATE studio_source_materials SET material_json = ? WHERE snapshot_id = ?", (tampered, snapshot_id),
    )

    with pytest.raises(TopicGroundingError) as error:
        context["grounding"].ground(
            org_id=context["org_id"], brief_id=brief["id"], actor_id=context["grounder_id"],
            trace_id="c05-tampered-material", idempotency_key="c05-tampered-material",
            expected_version_no=1, evidence=evidence_command(context),
        )
    assert error.value.code == "SOURCE_MATERIAL_HASH_MISMATCH"
    assert context["library"].connection.execute("SELECT COUNT(*) FROM claims").fetchone()[0] == 0
    assert context["library"].connection.execute("SELECT COUNT(*) FROM evidences").fetchone()[0] == 0


def test_grounding_rejects_uncovered_locale_without_creating_claims(context):
    brief = create_brief(context, locales=["en-US", "fr-FR"], markets=["US"])
    with pytest.raises(TopicGroundingError) as uncovered:
        context["grounding"].ground(
            org_id=context["org_id"], brief_id=brief["id"], actor_id=context["grounder_id"],
            trace_id="c05-rights-denied", idempotency_key="c05-rights-denied", expected_version_no=1,
            evidence=evidence_command(context),
        )
    assert uncovered.value.code == "RIGHTS_SCOPE_NOT_PERMITTED"
    assert context["library"].connection.execute("SELECT COUNT(*) FROM claims").fetchone()[0] == 0


def test_grounding_rechecks_revoked_rights(context):
    brief = create_brief(context)
    result = context["grounding"].ground(
        org_id=context["org_id"], brief_id=brief["id"], actor_id=context["grounder_id"],
        trace_id="c05-ground-before-revoke", idempotency_key="c05-ground-before-revoke",
        expected_version_no=1, evidence=evidence_command(context),
    )
    citation = result["brief"]["grounding_snapshot"]["evidence"][0]
    rights = context["source"]["effective_rights"]
    context["library"].change_rights(
        context["source"]["snapshot"]["id"], rights["id"], action="revoke",
        reason="Synthetic revocation", expected_version=rights["version_no"],
        actor_id=context["grounder_id"], idempotency_key="c05-rights-revoke",
    )
    with pytest.raises(TopicGroundingError) as stale:
        context["grounding"].verify_brief(
            context["org_id"], context["approver_id"], "c05-recheck-after-revoke", result["brief"],
        )
    assert stale.value.code in {"RIGHTS_VERSION_NOT_CURRENT", "RIGHTS_REVIEW_REQUIRED", "RIGHTS_SCOPE_NOT_PERMITTED"}

    for operation in ("lock", "approve"):
        with pytest.raises(TopicBriefError) as transition:
            if operation == "lock":
                context["briefs"].lock(
                    org_id=context["org_id"], brief_id=result["brief"]["id"], actor_id=context["approver_id"],
                    trace_id="c05-lock-after-revoke", idempotency_key="c05-lock-after-revoke",
                    expected_version_no=1, policy_snapshot_ref=GroundedBriefPolicyGate.snapshot_ref,
                )
            else:
                context["briefs"].approve(
                    org_id=context["org_id"], brief_id=result["brief"]["id"], actor_id=context["approver_id"],
                    trace_id="c05-approve-after-revoke", idempotency_key="c05-approve-after-revoke",
                    if_match='"1"', policy_snapshot_ref=GroundedBriefPolicyGate.snapshot_ref,
                )
        assert transition.value.code in {
            "RIGHTS_VERSION_NOT_CURRENT", "RIGHTS_REVIEW_REQUIRED", "RIGHTS_SCOPE_NOT_PERMITTED",
        }
        assert context["briefs"].get(org_id=context["org_id"], brief_id=result["brief"]["id"])["status"] == "draft"
    assert citation["evidence_id"]
