from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from apps.api import main as api


def test_impact_tracking_api_scans_records_and_resolves_without_platform_calls(monkeypatch, tmp_path):
    monkeypatch.setattr(api, "PROJECT_ROOT", tmp_path)
    state_path = tmp_path / ".local" / "workflow-state.json"
    state_path.parent.mkdir(parents=True)
    monkeypatch.setattr(api, "CONSOLE_STATE_PATH", state_path)
    client = TestClient(api.create_app())

    source = client.post("/internal/content/sources", headers={"Idempotency-Key": str(uuid4())}, json={
        "title": "Synthetic C12 source", "author": "Synthetic", "language": "en-US", "topics": ["AI"],
        "source_url": "https://example.test/source", "excerpt": "private excerpt to keep out of impact responses",
        "method": "manual", "collection_basis": "owned", "collection_note": "Synthetic fixture",
        "terms_excerpt": "Synthetic permitted use.",
    })
    assert source.status_code == 200, source.text
    snapshot_id = source.json()["data"]["snapshot"]["id"]
    saved = client.put("/internal/console/state", json={"state": {"contents": [{
        "id": "draft-c12-api", "title": "Linked draft", "body": "private draft body", "status": "review",
        "sourceRecord": {"library": {"snapshot_id": snapshot_id}},
    }]}})
    assert saved.status_code == 200, saved.text

    response = client.post("/internal/content/impact-tracking/cases", headers={"Idempotency-Key": "create-c12-api-001"}, json={
        "source_snapshot_id": snapshot_id, "issue_type": "correction", "reason": "Synthetic correction notice",
    })
    assert response.status_code == 200, response.text
    case = response.json()["data"]
    assert case["source"]["title"] == "Synthetic C12 source"
    assert [item["content_id"] for item in case["items"]] == ["draft-c12-api"]
    assert "private excerpt to keep out of impact responses" not in response.text
    assert "private draft body" not in response.text

    item = case["items"][0]
    resolved = client.post(
        f"/internal/content/impact-tracking/cases/{case['id']}/items/{item['item_id']}:resolve",
        headers={"Idempotency-Key": "resolve-c12-api-001"},
        json={"outcome": "draft_updated", "note": "Updated synthetic draft after review"},
    )
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()["data"]["status"] == "completed"
    listed = client.get("/internal/content/impact-tracking/cases")
    assert listed.status_code == 200 and listed.json()["data"]["items"][0]["id"] == case["id"]

    bad = client.post("/internal/content/impact-tracking/cases", headers={"Idempotency-Key": "create-c12-api-002"}, json={
        "source_snapshot_id": str(uuid4()), "issue_type": "withdrawal", "reason": "Missing source",
    })
    assert bad.status_code == 404, bad.text
    store = Path(tmp_path) / ".local" / "content-impact-tracking.sqlite3"
    assert store.exists()
    assert json.loads(response.text)["data"]["latest_scan"]["complete"] is True
    client.close()
