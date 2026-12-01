from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient

from apps.api import main as api
from apps.workspace_services import create_source_library as ContentSourceLibrary
from apps.workspace_services import create_topic_grounding as TopicGroundingService
from modules.topic import GroundedBriefPolicyGate, TopicBriefService, TopicOpportunityService, TopicSignalImportService


def _fixture(tmp_path):
    org_id, editor_id, grounder_id, reviewer_id = (str(uuid4()) for _ in range(4))
    signals = TopicSignalImportService()
    opportunities = TopicOpportunityService(signals)
    library = ContentSourceLibrary(tmp_path / "source-library.sqlite3", org_id=org_id)
    signal_id = signals.import_json(org_id=org_id, actor_id=editor_id, trace_id="c08-setup",
        idempotency_key="c08-signal", rows=[{
            "source_type": "manual", "source_ref": "synthetic:c08", "captured_at": "2026-11-02T00:00:00Z",
            "locale": "en-US", "region": "US", "title": "Synthetic contribution source",
            "summary": "Synthetic evidence for an isolated test.", "usage_rights_status": "verified",
            "terms_snapshot_ref": "synthetic:terms", "license_ref": None, "permitted_use": "editorial", "confidence": 0.9,
        }],
    )["results"][0]["signal_id"]
    opportunity = opportunities.score(org_id=org_id, actor_id=editor_id, trace_id="c08-setup",
        idempotency_key="c08-opportunity", signal_ids=[signal_id], canonical_topic="Synthetic contribution topic",
        scores={"demand": 80, "relevance": 90, "evidence_availability": 70, "differentiation": 60,
                "timeliness": 50, "cost": 20, "risk": 10}, expires_at="2099-01-01T00:00:00Z")["opportunity"]
    opportunities.shortlist(org_id=org_id, opportunity_id=opportunity["id"], actor_id=editor_id,
        trace_id="c08-setup", idempotency_key="c08-shortlist", expected_version=0, decision_reason="Synthetic fixture")
    source = library.capture({
        "title": "Synthetic contribution source", "author": "Synthetic Author", "language": "en-US",
        "topics": ["engineering"], "source_url": "https://example.org/c08-source",
        "excerpt": "A synthetic source supports one bounded claim.", "method": "manual",
        "collection_basis": "owned", "collection_note": "Synthetic fixture; no external fetch.",
        "terms_url": "https://example.org/c08-terms", "terms_excerpt": "Synthetic derivative permission.",
    }, actor_id=editor_id, idempotency_key="c08-source")
    source = library.transition(source["snapshot"]["id"], action="quarantine", expected_revision=source["revision"],
        reason="Synthetic review", actor_id=grounder_id, idempotency_key="c08-quarantine")
    source = library.transition(source["snapshot"]["id"], action="mark_usable", expected_revision=source["revision"],
        reason="Synthetic usable", actor_id=grounder_id, idempotency_key="c08-usable")
    source = library.declare_rights(source["snapshot"]["id"], {
        "rights_holder": "Synthetic Author", "license_ref": "https://example.org/c08-license",
        "permitted_regions": ["US"], "permitted_locales": ["en-US", "zh-CN"],
        "permitted_media": ["text"], "permitted_use": "derivative",
    }, actor_id=editor_id, idempotency_key="c08-rights")
    rights = source["rights_versions"][-1]
    source = library.change_rights(source["snapshot"]["id"], rights["id"], action="verify",
        reason="Synthetic rights review", expected_version=rights["version_no"], actor_id=grounder_id,
        idempotency_key="c08-verify-rights")
    briefs = TopicBriefService(opportunities, GroundedBriefPolicyGate())
    grounding = TopicGroundingService(briefs, library)
    briefs.grounding_gate = grounding.verify_brief
    app = api.create_app(topic_signal_service=signals, topic_opportunity_service=opportunities,
        topic_brief_service=briefs, topic_grounding_service=grounding)
    client = TestClient(app)
    headers = {"X-Org-Id": org_id, "X-Actor-Id": editor_id}
    created = client.post("/internal/topic-briefs", headers={**headers, "Idempotency-Key": "c08-brief"}, json={
        "opportunity_id": opportunity["id"], "content": {
            "audience": {"role": "engineer", "experience_level": "senior", "job_to_be_done": "review one claim"},
            "problem_statement": "Compare a technical claim with an edited draft.",
            "core_claims": [{"claim_key": "claim-1", "statement": "A synthetic source supports one bounded claim.",
                             "evidence_plan_keys": ["plan-1"]}],
            "evidence_plan": [{"key": "plan-1", "required": True, "evidence_refs": []}],
            "original_angle": "Describe an independently testable contribution.",
            "locales": ["en-US", "zh-CN"], "markets": ["US"], "expected_channels": ["technical-blog"],
        },
    })
    assert created.status_code == 200, created.text
    brief_id = created.json()["data"]["brief"]["id"]
    grounded = client.post(f"/internal/topic-briefs/{brief_id}:ground", headers={
        **headers, "X-Actor-Id": grounder_id, "X-Actor-Type": "user", "Idempotency-Key": "c08-ground",
    }, json={"expected_version_no": 1, "evidence": [{
        "claim_key": "claim-1", "plan_key": "plan-1", "source_snapshot_id": source["snapshot"]["id"],
        "quote": "A synthetic source supports one bounded claim.", "occurrence": 0,
    }]})
    assert grounded.status_code == 200, grounded.text
    approved = client.post(f"/v1/topic-briefs/{brief_id}/approve", headers={
        **headers, "X-Actor-Id": reviewer_id, "X-Actor-Type": "user", "Idempotency-Key": "c08-approve", "If-Match": '"1"',
    })
    assert approved.status_code == 200, approved.text
    return client, library, source, {"org_id": org_id, "actor_id": reviewer_id}, brief_id, signals, opportunities


def _command(brief_id):
    return {
        "draft_id": "draft-c08-1", "topic_brief_id": brief_id, "language": "en-US",
        "variant": {"platform": "X", "title": "Synthetic title", "body": "Synthetic variant body.", "hashtags": ["#test"], "cta": ""},
        "contribution_kind": "analysis", "authoring_mode": "human_ai_assisted",
        "description": "Added a bounded comparison for this draft.", "method_summary": "Compared two synthetic cases.",
        "claim_keys": ["claim-1"],
    }


def test_studio_contribution_api_records_current_grounded_author_declaration(tmp_path):
    client, library, source, actor, brief_id, signals, opportunities = _fixture(tmp_path)
    headers = {"X-Org-Id": actor["org_id"], "X-Actor-Id": actor["actor_id"], "Idempotency-Key": "c08-record-1"}
    try:
        response = client.post("/internal/content/studio:contributions", headers=headers, json=_command(brief_id))
        assert response.status_code == 201, response.text
        record = response.json()["data"]
        assert record["recorded_by"] == actor["actor_id"]
        assert record["trace_id"]
        assert record["topic_brief_id"] == brief_id
        assert record["claim_keys"] == ["claim-1"]
        assert record["source_snapshot_ids"] == [source["snapshot"]["id"]]
        assert record["attribution_basis"] == "author_declaration"
        assert record["verification_status"] == "self_reported_unverified"
        assert record["independently_verified"] is False
        assert "Synthetic variant body." not in response.text
        replay = client.post("/internal/content/studio:contributions", headers=headers, json=_command(brief_id))
        assert replay.status_code == 201
        assert replay.json()["data"] == record
        listing = client.get("/internal/content/studio/contributions?draft_id=draft-c08-1", headers=headers)
        assert listing.status_code == 200
        assert listing.json()["data"]["records"] == [record]
        stored = client.app.state.studio_contribution_service.connection.execute(
            "SELECT payload FROM studio_contribution_records WHERE id=?", (record["id"],),
        ).fetchone()["payload"]
        assert "Synthetic variant body." not in stored
    finally:
        client.close(); library.close(); opportunities.close(); signals.close()


def test_studio_contribution_rejects_forged_refs_and_stale_rights(tmp_path):
    client, library, source, actor, brief_id, signals, opportunities = _fixture(tmp_path)
    headers = {"X-Org-Id": actor["org_id"], "X-Actor-Id": actor["actor_id"], "Idempotency-Key": "c08-record-bad"}
    try:
        forged = _command(brief_id)
        forged["source_snapshot_ids"] = [str(uuid4())]
        denied = client.post("/internal/content/studio:contributions", headers=headers, json=forged)
        assert denied.status_code == 400
        assert denied.json()["detail"]["code"] == "CONTRIBUTION_INPUT_INVALID"

        for index, (field, value) in enumerate((
            ("recorded_by", str(uuid4())), ("verification_status", "verified"),
            ("independently_verified", True), ("locale", "en-US"),
        ), start=1):
            forged = _command(brief_id)
            if field == "locale":
                forged["variant"][field] = value
            else:
                forged[field] = value
            denied = client.post("/internal/content/studio:contributions", headers={
                **headers, "Idempotency-Key": f"c08-forged-{index}",
            }, json=forged)
            assert denied.status_code == 400
            assert denied.json()["detail"]["code"] == "CONTRIBUTION_INPUT_INVALID"

        bad_claim = _command(brief_id)
        bad_claim["claim_keys"] = ["not-in-this-brief"]
        denied = client.post("/internal/content/studio:contributions", headers={**headers, "Idempotency-Key": "c08-record-claim"}, json=bad_claim)
        assert denied.status_code == 409
        assert denied.json()["detail"]["code"] == "CONTRIBUTION_CLAIM_NOT_IN_BRIEF"

        current = source["effective_rights"]
        library.change_rights(source["snapshot"]["id"], current["id"], action="revoke",
            reason="Synthetic revoke test", expected_version=current["version_no"], actor_id=actor["actor_id"],
            idempotency_key="c08-revoke")
        denied = client.post("/internal/content/studio:contributions", headers={**headers, "Idempotency-Key": "c08-record-revoked"}, json=_command(brief_id))
        assert denied.status_code in {400, 409}
        assert denied.json()["detail"]["code"] in {"RIGHTS_REVIEW_REQUIRED", "RIGHTS_VERSION_NOT_CURRENT", "RIGHTS_SCOPE_NOT_PERMITTED"}

        foreign = client.post("/internal/content/studio:contributions", headers={
            **headers, "X-Org-Id": str(uuid4()), "Idempotency-Key": "c08-record-foreign",
        }, json=_command(brief_id))
        assert foreign.status_code == 403
        assert foreign.json()["detail"]["code"] == "TENANT_SCOPE_VIOLATION"
    finally:
        client.close(); library.close(); opportunities.close(); signals.close()
