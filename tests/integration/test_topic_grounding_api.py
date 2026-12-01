from uuid import uuid4

from fastapi.testclient import TestClient

from apps.api.main import create_app
from apps.workspace_services import create_source_library as ContentSourceLibrary
from apps.workspace_services import create_topic_grounding as TopicGroundingService
from modules.topic import GroundedBriefPolicyGate, TopicBriefService, TopicOpportunityService, TopicSignalImportService


def test_grounding_api_rejects_forged_refs_and_requires_separate_human_approval(tmp_path):
    org_id, editor_id, grounder_id, reviewer_id = (str(uuid4()) for _ in range(4))
    signals = TopicSignalImportService()
    opportunities = TopicOpportunityService(signals)
    library = ContentSourceLibrary(tmp_path / "source-library.sqlite3", org_id=org_id)
    signal_id = signals.import_json(
        org_id=org_id, actor_id=editor_id, trace_id="grounding-api-setup",
        idempotency_key="grounding-api-signal", rows=[{
            "source_type": "manual", "source_ref": "synthetic:grounding-api",
            "captured_at": "2026-11-01T00:00:00Z", "locale": "en-US", "region": "US",
            "title": "Synthetic API fixture", "summary": "No external source is read.",
            "usage_rights_status": "verified", "terms_snapshot_ref": "synthetic:terms",
            "license_ref": None, "permitted_use": "editorial", "confidence": 0.9,
        }],
    )["results"][0]["signal_id"]
    opportunity = opportunities.score(
        org_id=org_id, actor_id=editor_id, trace_id="grounding-api-setup",
        idempotency_key="grounding-api-opportunity", signal_ids=[signal_id],
        canonical_topic="Synthetic engineering", scores={
            "demand": 80, "relevance": 90, "evidence_availability": 70,
            "differentiation": 60, "timeliness": 50, "cost": 20, "risk": 10,
        }, expires_at="2099-01-01T00:00:00Z",
    )["opportunity"]
    opportunities.shortlist(
        org_id=org_id, opportunity_id=opportunity["id"], actor_id=editor_id,
        trace_id="grounding-api-setup", idempotency_key="grounding-api-shortlist",
        expected_version=0, decision_reason="Synthetic test fixture",
    )

    source = library.capture({
        "title": "Synthetic API fixture", "author": "Synthetic Author", "language": "en-US",
        "topics": ["engineering"], "source_url": "https://example.org/synthetic-api-fixture",
        "excerpt": "Synthetic quote for API validation.", "method": "manual",
        "collection_basis": "owned", "collection_note": "Synthetic text for isolated API tests.",
        "terms_url": "https://example.org/synthetic-terms",
        "terms_excerpt": "Synthetic derivative text permission.",
    }, actor_id=editor_id, idempotency_key="grounding-api-source")
    source = library.transition(
        source["snapshot"]["id"], action="quarantine", expected_revision=source["revision"],
        reason="Synthetic source review", actor_id=grounder_id, idempotency_key="grounding-api-quarantine",
    )
    source = library.transition(
        source["snapshot"]["id"], action="mark_usable", expected_revision=source["revision"],
        reason="Synthetic source usable", actor_id=grounder_id, idempotency_key="grounding-api-usable",
    )
    source = library.declare_rights(source["snapshot"]["id"], {
        "rights_holder": "Synthetic Author", "license_ref": "https://example.org/synthetic-license",
        "permitted_regions": ["US"], "permitted_locales": ["en-US"],
        "permitted_media": ["text"], "permitted_use": "derivative",
    }, actor_id=editor_id, idempotency_key="grounding-api-rights")
    rights = source["rights_versions"][-1]
    library.change_rights(
        source["snapshot"]["id"], rights["id"], action="verify",
        reason="Synthetic rights review", expected_version=rights["version_no"],
        actor_id=grounder_id, idempotency_key="grounding-api-verify-rights",
    )

    briefs = TopicBriefService(opportunities, GroundedBriefPolicyGate())
    grounding = TopicGroundingService(briefs, library)
    briefs.grounding_gate = grounding.verify_brief
    app = create_app(
        topic_signal_service=signals, topic_opportunity_service=opportunities,
        topic_brief_service=briefs, topic_grounding_service=grounding,
    )
    create_headers = {"X-Org-Id": org_id, "X-Actor-Id": editor_id,
                      "Idempotency-Key": "grounding-api-brief"}
    content = {
        "audience": {"role": "engineer", "experience_level": "senior",
                     "job_to_be_done": "check a synthetic claim"},
        "problem_statement": "Teams need to check an engineering claim.",
        "core_claims": [{"claim_key": "claim-1", "statement": "The synthetic quote is testable.",
                         "evidence_plan_keys": ["plan-1"]}],
        "evidence_plan": [{"key": "plan-1", "required": True, "evidence_refs": []}],
        "original_angle": "Show the exact supporting passage.",
        "locales": ["en-US"], "markets": ["US"], "expected_channels": ["technical-blog"],
    }

    try:
        with TestClient(app) as client:
            forged = client.post("/internal/topic-briefs", headers=create_headers, json={
                "opportunity_id": opportunity["id"], "content": {
                    **content, "evidence_plan": [{"key": "plan-1", "required": True,
                                                   "evidence_refs": ["e:1"]}],
                },
            })
            assert forged.status_code == 409
            assert forged.json()["detail"]["code"] == "EVIDENCE_REFERENCES_SERVER_MANAGED"

            created = client.post("/internal/topic-briefs", headers={
                **create_headers, "Idempotency-Key": "grounding-api-brief-valid",
            }, json={"opportunity_id": opportunity["id"], "content": content})
            assert created.status_code == 200
            brief_id = created.json()["data"]["brief"]["id"]
            ground_body = {"expected_version_no": 1, "evidence": [{
                "claim_key": "claim-1", "plan_key": "plan-1",
                "source_snapshot_id": source["snapshot"]["id"],
                "quote": "Synthetic quote for API validation.", "occurrence": 0,
            }]}
            ground_headers = {"X-Org-Id": org_id, "X-Actor-Id": grounder_id,
                              "Idempotency-Key": "grounding-api-ground"}
            anonymous_ground = client.post(
                f"/internal/topic-briefs/{brief_id}:ground", headers=ground_headers, json=ground_body)
            assert anonymous_ground.status_code == 403
            assert anonymous_ground.json()["detail"]["code"] == "HUMAN_ACTOR_REQUIRED"

            grounded = client.post(
                f"/internal/topic-briefs/{brief_id}:ground",
                headers={**ground_headers, "X-Actor-Type": "user"}, json=ground_body,
            )
            assert grounded.status_code == 200
            assert grounded.json()["data"]["brief"]["grounding_snapshot"]

            approved = client.post(
                f"/v1/topic-briefs/{brief_id}/approve",
                headers={"X-Org-Id": org_id, "X-Actor-Id": reviewer_id,
                         "X-Actor-Type": "user", "Idempotency-Key": "grounding-api-approve",
                         "If-Match": '"1"'},
            )
            assert approved.status_code == 200
            assert approved.json()["data"]["brief"]["status"] == "approved"
    finally:
        library.close()
        opportunities.close()
        signals.close()
