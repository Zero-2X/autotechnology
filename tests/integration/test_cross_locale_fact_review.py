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
    signal_id = signals.import_json(
        org_id=org_id, actor_id=editor_id, trace_id="c07-setup",
        idempotency_key="c07-signal", rows=[{
            "source_type": "manual", "source_ref": "synthetic:c07",
            "captured_at": "2026-11-02T00:00:00Z", "locale": "en-US", "region": "US",
            "title": "Synthetic cross-locale fact", "summary": "Synthetic engineering evidence.",
            "usage_rights_status": "verified", "terms_snapshot_ref": "synthetic:terms",
            "license_ref": None, "permitted_use": "editorial", "confidence": 0.9,
        }],
    )["results"][0]["signal_id"]
    opportunity = opportunities.score(
        org_id=org_id, actor_id=editor_id, trace_id="c07-setup",
        idempotency_key="c07-opportunity", signal_ids=[signal_id],
        canonical_topic="Synthetic cross-locale fact", scores={
            "demand": 80, "relevance": 90, "evidence_availability": 70,
            "differentiation": 60, "timeliness": 50, "cost": 20, "risk": 10,
        }, expires_at="2099-01-01T00:00:00Z",
    )["opportunity"]
    opportunities.shortlist(org_id=org_id, opportunity_id=opportunity["id"], actor_id=editor_id,
        trace_id="c07-setup", idempotency_key="c07-shortlist", expected_version=0,
        decision_reason="Synthetic test fixture")
    source = library.capture({
        "title": "Synthetic cross-locale fact", "author": "Synthetic Author", "language": "en-US",
        "topics": ["engineering"], "source_url": "https://example.org/c07-source",
        "excerpt": "A small test set can expose a failure boundary.", "method": "manual",
        "collection_basis": "owned", "collection_note": "Synthetic quote for isolated C07 tests.",
        "terms_url": "https://example.org/c07-terms", "terms_excerpt": "Synthetic derivative permission.",
    }, actor_id=editor_id, idempotency_key="c07-source")
    source = library.transition(source["snapshot"]["id"], action="quarantine", expected_revision=source["revision"],
        reason="Synthetic source review", actor_id=grounder_id, idempotency_key="c07-quarantine")
    source = library.transition(source["snapshot"]["id"], action="mark_usable", expected_revision=source["revision"],
        reason="Synthetic source usable", actor_id=grounder_id, idempotency_key="c07-usable")
    source = library.declare_rights(source["snapshot"]["id"], {
        "rights_holder": "Synthetic Author", "license_ref": "https://example.org/c07-license",
        "permitted_regions": ["US"], "permitted_locales": ["en-US", "zh-CN"],
        "permitted_media": ["text"], "permitted_use": "derivative",
    }, actor_id=editor_id, idempotency_key="c07-rights")
    rights = source["rights_versions"][-1]
    source = library.change_rights(source["snapshot"]["id"], rights["id"], action="verify",
        reason="Synthetic rights review", expected_version=rights["version_no"],
        actor_id=grounder_id, idempotency_key="c07-verify-rights")
    briefs = TopicBriefService(opportunities, GroundedBriefPolicyGate())
    grounding = TopicGroundingService(briefs, library)
    briefs.grounding_gate = grounding.verify_brief
    app = api.create_app(topic_signal_service=signals, topic_opportunity_service=opportunities,
                         topic_brief_service=briefs, topic_grounding_service=grounding)
    client = TestClient(app)
    created = client.post("/internal/topic-briefs", headers={"X-Org-Id": org_id, "X-Actor-Id": editor_id,
        "Idempotency-Key": "c07-brief"}, json={
        "opportunity_id": opportunity["id"], "content": {
            "audience": {"role": "engineer", "experience_level": "senior", "job_to_be_done": "review a claim"},
            "problem_statement": "Teams need to compare translated engineering claims.",
            "core_claims": [{"claim_key": "claim-1", "statement": "Small test sets can expose failure boundaries.",
                             "evidence_plan_keys": ["plan-1"]}],
            "evidence_plan": [{"key": "plan-1", "required": True, "evidence_refs": []}],
            "original_angle": "Show a bounded, testable result.",
            "locales": ["zh-CN", "en-US"], "markets": ["US"],
            "expected_channels": ["technical-blog"],
        },
    })
    assert created.status_code == 200, created.text
    brief_id = created.json()["data"]["brief"]["id"]
    grounded = client.post(f"/internal/topic-briefs/{brief_id}:ground", headers={
        "X-Org-Id": org_id, "X-Actor-Id": grounder_id, "X-Actor-Type": "user",
        "Idempotency-Key": "c07-ground",
    }, json={"expected_version_no": 1, "evidence": [{
        "claim_key": "claim-1", "plan_key": "plan-1", "source_snapshot_id": source["snapshot"]["id"],
        "quote": "A small test set can expose a failure boundary.", "occurrence": 0,
    }]})
    assert grounded.status_code == 200, grounded.text
    approved = client.post(f"/v1/topic-briefs/{brief_id}/approve", headers={
        "X-Org-Id": org_id, "X-Actor-Id": reviewer_id, "X-Actor-Type": "user",
        "Idempotency-Key": "c07-approve", "If-Match": '"1"',
    })
    assert approved.status_code == 200, approved.text
    return client, library, source, {"org_id": org_id, "actor_id": reviewer_id}, brief_id, signals, opportunities


def _body(brief_id):
    return {"topic_brief_id": brief_id, "language": "zh-CN + en-US", "variants": [
        {"platform": "小红书", "locale": "zh-CN", "title": "一个小评测能发现什么",
         "body": "小样本测试能暴露失败边界。", "hashtags": ["#工程"], "cta": ""},
        {"platform": "X", "locale": "en-US", "title": "What a small evaluation can show",
         "body": "A small evaluation helps expose where the system fails.", "hashtags": ["#Engineering"], "cta": ""},
    ]}


def test_fact_review_rechecks_approved_grounding_and_returns_review_only_result(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(api, "generate_structured", lambda **kwargs: calls.append(kwargs) or {"reviews": [
        {"platform": "小红书", "locale": "zh-CN", "claims": [{"claim_key": "claim-1", "status": "consistent",
            "explanation": "译文保留了底稿的范围。", "variant_excerpt": "小样本测试能暴露失败边界。"}], "unmapped_assertions": []},
        {"platform": "X", "locale": "en-US", "claims": [{"claim_key": "claim-1", "status": "qualified",
            "explanation": "核心判断相符，语气和范围有变化。", "variant_excerpt": "A small evaluation helps expose where the system fails."}], "unmapped_assertions": []},
    ]})
    client, library, source, actor, brief_id, signals, opportunities = _fixture(tmp_path)
    try:
        response = client.post("/internal/content/studio:fact-review", headers={
            "X-Org-Id": actor["org_id"], "X-Actor-Id": actor["actor_id"],
        }, json=_body(brief_id))
        assert response.status_code == 200, response.text
        result = response.json()["data"]
        assert result["status"] == "needs_human_review"
        assert result["decision"] == "review_only"
        assert result["needs_human_review"] is True
        assert result["approved"] is False and result["published"] is False
        assert [row["platform"] for row in result["variants"]] == ["小红书", "X"]
        assert result["variants"][1]["claims"][0]["status"] == "qualified"
        assert "A small test set can expose a failure boundary." not in str(result)
        assert len(calls) == 1
        assert "A small test set can expose a failure boundary." in calls[0]["messages"][1]["content"]
    finally:
        client.close()
        library.close()
        opportunities.close()
        signals.close()


def test_fact_review_fails_closed_when_current_rights_are_revoked(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(api, "generate_structured", lambda **kwargs: calls.append(kwargs) or {})
    client, library, source, actor, brief_id, signals, opportunities = _fixture(tmp_path)
    try:
        current_rights = source["effective_rights"]
        library.change_rights(source["snapshot"]["id"], current_rights["id"], action="revoke",
            reason="Synthetic revocation test", expected_version=current_rights["version_no"],
            actor_id=actor["actor_id"], idempotency_key="c07-revoke")
        response = client.post("/internal/content/studio:fact-review", headers={
            "X-Org-Id": actor["org_id"], "X-Actor-Id": actor["actor_id"],
        }, json=_body(brief_id))
        assert response.status_code in {409, 400}
        assert response.json()["detail"]["code"] in {"RIGHTS_REVIEW_REQUIRED", "RIGHTS_VERSION_NOT_CURRENT", "RIGHTS_SCOPE_NOT_PERMITTED"}
        assert calls == []
    finally:
        client.close()
        library.close()
        opportunities.close()
        signals.close()


def test_fact_review_rejects_forged_locale_before_calling_model(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(api, "generate_structured", lambda **kwargs: calls.append(kwargs) or {})
    client, library, source, actor, brief_id, signals, opportunities = _fixture(tmp_path)
    try:
        wrong_tenant = client.post("/internal/content/studio:fact-review", headers={
            "X-Org-Id": str(uuid4()), "X-Actor-Id": actor["actor_id"],
        }, json=_body(brief_id))
        assert wrong_tenant.status_code == 403
        assert wrong_tenant.json()["detail"]["code"] == "TENANT_SCOPE_VIOLATION"
        body = _body(brief_id)
        body["variants"][0]["locale"] = "en-US"
        response = client.post("/internal/content/studio:fact-review", headers={
            "X-Org-Id": actor["org_id"], "X-Actor-Id": actor["actor_id"],
        }, json=body)
        assert response.status_code == 400
        assert response.json()["detail"]["code"] == "FACT_REVIEW_LOCALE_MISMATCH"
        assert calls == []
    finally:
        client.close()
        library.close()
        opportunities.close()
        signals.close()
