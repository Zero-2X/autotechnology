from __future__ import annotations

import json
import sqlite3

import pytest

from modules.content_studio.impact_tracking import ContentImpactTracker, ImpactTrackingError


class FakeLibrary:
    def get(self, snapshot_id):
        return {
            "source": {"id": "source-1", "canonical_url": "https://example.test/article"},
            "snapshot": {"id": snapshot_id, "source_id": "source-1", "content_hash": "a" * 64, "status": "revoked"},
            "material": {"title": "Synthetic source", "excerpt": "private source excerpt"},
            "rights_record": {"status": "revoked", "current_version_id": "rights-2"},
        }


class FakeBriefs:
    def get(self, *, org_id, brief_id):
        if brief_id == "brief-source":
            return {"grounding_snapshot": {"evidence": [{"source_snapshot_id": "snapshot-1"}]}}
        raise ValueError("brief missing")


class FakeContributions:
    def list_for_draft(self, *, org_id, draft_id, limit):
        if draft_id == "draft-contribution":
            return [{"id": "contrib-1", "source_snapshot_ids": ["snapshot-1"]}]
        return []


class FakeRevisions:
    def list_revisions(self, draft_id):
        if draft_id == "draft-history":
            return [{"revisionNo": 1, "snapshot": {"sourceRecord": {"library": {"snapshot_id": "snapshot-1"}}}}]
        return []


def tracker(tmp_path, contents=None, reservations=None, receipts=None):
    return ContentImpactTracker(
        tmp_path / "impact.sqlite3", source_library=FakeLibrary(), topic_brief_service=FakeBriefs(),
        contribution_service=FakeContributions(), revision_store=FakeRevisions(), org_id="org-1",
        read_state=lambda: {"contents": contents or []},
        read_browser_reservations=lambda: reservations if reservations is not None else [],
        read_publish_receipts=lambda: receipts if receipts is not None else [],
    )


def test_scans_explicit_current_historical_brief_contribution_links_and_saved_receipts(tmp_path):
    contents = [
        {"id": "draft-direct", "title": "Direct", "body": "secret body", "status": "review",
         "sourceRecord": {"library": {"snapshot_id": "snapshot-1"}}},
        {"id": "draft-brief", "title": "Brief", "generation": {"topic_brief_id": "brief-source"}},
        {"id": "draft-contribution", "title": "Contribution"},
        {"id": "draft-history", "title": "History"},
        {"id": "draft-unrelated", "title": "Same title does not imply a link"},
    ]
    reservations = [{
        "content_id": "draft-direct", "platform": "X", "account_id": "acct-1", "job_id": "job-1",
        "state": "publish_submitted", "result": {"status": "publish_submitted", "job_id": "job-1", "external_id": "post-1",
            "confirmation": {"note": "https://platform.example/?token=synthetic-secret", "actor_id": "operator-1", "confirmed_at": "2026-11-03T00:00:00Z"}},
    }]
    receipts = [{
        "content_id": "draft-brief", "platform": "YouTube", "account_id": "acct-2",
        "approval_revision": "rev-2", "state": "outcome_unknown",
        "result": {"status": "submitted", "external_id": "video-1", "private_token": "must-not-leak"},
    }]
    service = tracker(tmp_path, contents, reservations, receipts)
    case = service.create_case(source_snapshot_id="snapshot-1", issue_type="correction", reason="Source correction received",
                               actor_id="reviewer-1", idempotency_key="create-case-001")

    by_id = {row["content_id"]: row for row in case["items"]}
    assert set(by_id) == {"draft-direct", "draft-brief", "draft-contribution", "draft-history"}
    assert "current_source_record" in by_id["draft-direct"]["match_basis"]
    assert "topic_brief_evidence" in by_id["draft-brief"]["match_basis"]
    assert "studio_contribution" in by_id["draft-contribution"]["match_basis"]
    assert "draft_revision_source_record" in by_id["draft-history"]["match_basis"]
    assert by_id["draft-direct"]["deliveries"][0]["status"] == "publish_submitted"
    assert by_id["draft-brief"]["deliveries"][0]["status"] == "outcome_unknown"
    assert "private_token" not in json.dumps(case)
    assert "secret body" not in json.dumps(case)
    assert "private source excerpt" not in json.dumps(case)
    assert "synthetic-secret" not in json.dumps(case)
    assert case["status"] == "open"


def test_scans_are_append_only_and_manual_resolution_is_an_operator_record(tmp_path):
    contents = [{"id": "draft-only", "title": "Draft", "sourceRecord": {"library": {"snapshot_id": "snapshot-1"}}}]
    service = tracker(tmp_path, contents)
    created = service.create_case(source_snapshot_id="snapshot-1", issue_type="withdrawal", reason="Rights were revoked",
                                 actor_id="reviewer-1", idempotency_key="create-case-002")
    same = service.create_case(source_snapshot_id="snapshot-1", issue_type="withdrawal", reason="Rights were revoked",
                               actor_id="reviewer-1", idempotency_key="create-case-002")
    assert same["id"] == created["id"]
    with pytest.raises(ImpactTrackingError, match="Idempotency-Key"):
        service.create_case(source_snapshot_id="snapshot-1", issue_type="correction", reason="Changed issue",
                            actor_id="reviewer-1", idempotency_key="create-case-002")

    item_id = created["items"][0]["item_id"]
    resolved = service.resolve_item(case_id=created["id"], item_id=item_id, outcome="draft_cancelled",
                                    note="Draft was cancelled after review", evidence_url=None,
                                    actor_id="reviewer-1", idempotency_key="resolve-draft-001")
    assert resolved["status"] == "completed"
    contents.append({"id": "newly-linked", "title": "Newly found", "sourceRecord": {"library": {"snapshot_id": "snapshot-1"}}})
    rescanned = service.scan_case(case_id=created["id"], actor_id="reviewer-1", idempotency_key="scan-case-002")
    assert rescanned["status"] == "open"
    assert [row["sequence"] for row in rescanned["scan_history"]] == [1, 2]
    item_map = {item["content_id"]: item for item in rescanned["items"]}
    assert item_map["draft-only"]["resolution"]["outcome"] == "draft_cancelled"
    assert item_map["newly-linked"]["resolution"] is None
    assert rescanned["status"] == "open"

    with sqlite3.connect(tmp_path / "impact.sqlite3") as connection:
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            connection.execute("UPDATE impact_cases SET reason='changed' WHERE id=?", (created["id"],))


def test_manual_legacy_association_and_unresolved_delivery_do_not_claim_completion(tmp_path):
    reservation_rows = []
    service = tracker(tmp_path, [{"id": "legacy-draft", "title": "Legacy"}], reservation_rows)
    created = service.create_case(source_snapshot_id="snapshot-1", issue_type="withdrawal", reason="Rights complaint",
                                 actor_id="reviewer-1", idempotency_key="create-case-003")
    assert created["status"] == "needs_mapping"
    linked = service.link_content(case_id=created["id"], content_id="legacy-draft", reason="Operator checked source log",
                                 actor_id="reviewer-1", idempotency_key="link-legacy-001")
    draft = linked["items"][0]
    assert "operator_association" in draft["match_basis"]
    reservation_rows.append({
        "content_id": "legacy-draft", "platform": "X", "account_id": "acct-1", "job_id": "job-unknown",
        "state": "submitted_unknown", "result": {"status": "submitted_unknown", "requires_requery": True},
    })
    rescanned = service.scan_case(case_id=created["id"], actor_id="reviewer-1", idempotency_key="rescan-linked-001")
    draft = rescanned["items"][0]
    delivery = draft["deliveries"][0]
    pending = service.resolve_item(case_id=created["id"], item_id=delivery["item_id"], outcome="not_found",
                                   note="Post not located yet; follow-up required", evidence_url=None,
                                   actor_id="reviewer-1", idempotency_key="resolve-delivery-001")
    assert pending["status"] == "open"
    assert pending["items"][0]["resolution"] is None
    assert pending["items"][0]["deliveries"][0]["resolution"]["outcome"] == "not_found"


def test_rescan_retains_previously_found_deleted_draft_until_operator_resolves_it(tmp_path):
    contents = [{"id": "draft-disappears", "title": "Historical match",
                 "sourceRecord": {"library": {"snapshot_id": "snapshot-1"}}}]
    service = tracker(tmp_path, contents)
    case = service.create_case(source_snapshot_id="snapshot-1", issue_type="correction", reason="A correction arrived",
                               actor_id="reviewer-1", idempotency_key="create-case-004")
    contents.clear()
    rescanned = service.scan_case(case_id=case["id"], actor_id="reviewer-1", idempotency_key="scan-case-004")
    assert len(rescanned["items"]) == 1
    assert rescanned["items"][0]["record_presence"] == "not_in_current_state"
    assert rescanned["status"] == "open"


def test_rejects_mismatched_platform_outcome_and_sensitive_evidence_urls(tmp_path):
    service = tracker(tmp_path, [{"id": "draft-public", "title": "Public item",
        "sourceRecord": {"library": {"snapshot_id": "snapshot-1"}}}], [{
        "content_id": "draft-public", "platform": "X", "account_id": "acct-1", "job_id": "job-2",
        "state": "publish_submitted", "result": {"status": "publish_submitted", "job_id": "job-2"},
    }])
    case = service.create_case(source_snapshot_id="snapshot-1", issue_type="correction", reason="Correction needed",
                               actor_id="reviewer-1", idempotency_key="create-case-005")
    delivery = case["items"][0]["deliveries"][0]
    with pytest.raises(ImpactTrackingError) as mismatch:
        service.resolve_item(case_id=case["id"], item_id=delivery["item_id"], outcome="withdrawal_verified",
                             note="Wrong action for correction", evidence_url=None,
                             actor_id="reviewer-1", idempotency_key="resolve-wrong-action")
    assert mismatch.value.code == "IMPACT_OUTCOME_INVALID"
    with pytest.raises(ImpactTrackingError) as unsafe_url:
        service.resolve_item(case_id=case["id"], item_id=delivery["item_id"], outcome="correction_verified",
                             note="Public page was corrected", evidence_url="https://platform.example/?access_token=secret",
                             actor_id="reviewer-1", idempotency_key="resolve-secret-url")
    assert unsafe_url.value.code == "IMPACT_INPUT_INVALID"
    assert service.get_case(case["id"])["status"] == "open"
