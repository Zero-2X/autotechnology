from __future__ import annotations

import json
import sqlite3
from uuid import uuid4

import pytest

from modules.content_studio.contributions import StudioContributionError, StudioContributionService


def _fixture():
    org_id, actor_id, brief_id, source_id = (str(uuid4()) for _ in range(4))
    connection = sqlite3.connect(":memory:")
    service = StudioContributionService(connection=connection)
    brief = {
        "id": brief_id, "org_id": org_id, "status": "approved", "version_no": 3,
        "grounding_content_hash": "a" * 64, "locales": ["zh-CN", "en-US"],
        "claim_specs": [{"claim_key": "claim-1", "statement": "Synthetic claim."}],
        "grounding_snapshot": {"evidence": [
            {"claim_key": "claim-1", "source_snapshot_id": source_id},
            {"claim_key": "claim-1", "source_snapshot_id": source_id},
        ]},
    }
    variant = {"platform": "X", "title": "Synthetic title", "body": "Synthetic variant body.",
               "hashtags": ["#test"], "cta": ""}
    values = {
        "org_id": org_id, "actor_id": actor_id, "trace_id": "unit-trace", "idempotency_key": "contrib-1",
        "draft_id": "draft-1", "topic_brief": brief, "language": "en-US", "variant": variant,
        "contribution_kind": "analysis", "authoring_mode": "human_ai_assisted",
        "description": "Added a bounded analysis.", "method_summary": "Compared two synthetic cases.",
        "claim_keys": ["claim-1"],
    }
    return service, connection, brief, values, source_id


def test_record_is_tenant_scoped_immutable_and_stores_only_variant_hash():
    service, connection, brief, values, source_id = _fixture()
    record = service.create(**values)

    assert record["recorded_by"] == values["actor_id"]
    assert record["trace_id"] == values["trace_id"]
    assert record["topic_brief_id"] == brief["id"]
    assert record["brief_version_no"] == 3
    assert record["platform"] == "X" and record["locale"] == "en-US"
    assert len(record["variant_hash"]) == 64
    assert record["claim_keys"] == ["claim-1"]
    assert record["source_snapshot_ids"] == [source_id]
    assert record["attribution_basis"] == "author_declaration"
    assert record["verification_status"] == "self_reported_unverified"
    assert record["independently_verified"] is False
    assert "Synthetic variant body." not in json.dumps(record)
    stored = connection.execute("SELECT payload FROM studio_contribution_records").fetchone()[0]
    assert "Synthetic variant body." not in stored
    assert service.list_for_draft(org_id=values["org_id"], draft_id="draft-1") == [record]
    assert service.list_for_draft(org_id=str(uuid4()), draft_id="draft-1") == []

    with pytest.raises(sqlite3.IntegrityError):
        connection.execute("UPDATE studio_contribution_records SET payload='{}' WHERE id=?", (record["id"],))
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute("DELETE FROM studio_contribution_records WHERE id=?", (record["id"],))


def test_idempotency_replay_and_variant_revision_fingerprint():
    service, connection, _, values, _ = _fixture()
    first = service.create(**values)
    assert service.create(**values) == first

    changed = {**values, "variant": {**values["variant"], "body": "A later edit."}, "idempotency_key": "contrib-2"}
    second = service.create(**changed)
    assert first["variant_hash"] != second["variant_hash"]
    assert len(service.list_for_draft(org_id=values["org_id"], draft_id="draft-1")) == 2

    conflict = {**values, "description": "A different declaration."}
    with pytest.raises(StudioContributionError) as error:
        service.create(**conflict)
    assert error.value.code == "IDEMPOTENCY_KEY_REUSED"
    assert connection.execute("SELECT COUNT(*) FROM studio_contribution_records").fetchone()[0] == 2


def test_cross_claim_declaration_has_no_derived_source_references():
    service, _, _, values, _ = _fixture()
    record = service.create(**{**values, "claim_keys": [], "idempotency_key": "cross-claim"})
    assert record["claim_keys"] == []
    assert record["source_snapshot_ids"] == []


@pytest.mark.parametrize("patch,code", [
    ({"topic_brief": {"status": "draft"}}, "BRIEF_NOT_APPROVED"),
    ({"topic_brief": {"locales": ["zh-CN"]}}, "CONTRIBUTION_LOCALE_NOT_AUTHORIZED"),
    ({"claim_keys": ["invented-claim"]}, "CONTRIBUTION_CLAIM_NOT_IN_BRIEF"),
    ({"authoring_mode": "platform_verified"}, "CONTRIBUTION_INPUT_INVALID"),
    ({"contribution_kind": "originality_certified"}, "CONTRIBUTION_INPUT_INVALID"),
])
def test_invalid_brief_claim_and_declaration_values_fail_closed(patch, code):
    service, _, brief, values, _ = _fixture()
    changed = {**values, **patch}
    if "topic_brief" in patch:
        changed["topic_brief"] = {**brief, **patch["topic_brief"]}
    with pytest.raises(StudioContributionError) as error:
        service.create(**changed)
    assert error.value.code == code
