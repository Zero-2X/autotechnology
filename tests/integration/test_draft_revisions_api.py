from __future__ import annotations

import copy
from contextlib import contextmanager
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from apps.api import main as api


def _approved(platform="X"):
    return {"facts_checked": True, "style_checked": True, "rights_checked": True,
            "media_checked": True, "platforms": [platform]}


def test_console_state_saves_revision_history_and_server_owned_current_pointer(monkeypatch, tmp_path):
    monkeypatch.setattr(api, "CONSOLE_STATE_PATH", Path(tmp_path) / "workflow-state.json")
    client = TestClient(api.create_app())
    state = {"contents": [{
        "id": "draft-c11-api", "status": "draft", "title": "A title", "body": "Original",
        "variants": [{"platform": "X", "title": "A title", "body": "Original variant"}],
        "mediaAssets": [{"platform": "X", "source": "operator_import", "data_uri": "data:image/png;base64,asset-secret"}],
    }]}
    created = client.put("/internal/console/state", json={"state": state})
    assert created.status_code == 200, created.text
    initial = created.json()["data"]
    row = initial["state"]["contents"][0]
    assert row["editorialRevision"]["revisionNo"] == 1

    edited_state = copy.deepcopy(initial["state"])
    edited_state["contents"][0]["title"] = "Changed title"
    edited_state["contents"][0]["body"] = "Changed body"
    edited_state["contents"][0]["variants"][0]["body"] = "Changed variant"
    edited_state["contents"][0]["editorialRevision"] = {"revisionNo": 900, "snapshotHash": "forged"}
    edited = client.put("/internal/console/state", json={"state": edited_state, "expected_revision": initial["revision"]})
    assert edited.status_code == 200, edited.text
    latest = edited.json()["data"]
    assert latest["state"]["contents"][0]["editorialRevision"]["revisionNo"] == 2

    response = client.get("/internal/content/drafts/draft-c11-api/revisions")
    assert response.status_code == 200, response.text
    revisions = response.json()["data"]["revisions"]
    assert [item["revisionNo"] for item in revisions] == [2, 1]
    assert {change["path"] for change in revisions[0]["changes"]} >= {"title", "body", "variants[0].body"}
    assert "asset-secret" not in response.text
    assert revisions[0]["revisionHash"] != revisions[1]["revisionHash"]
    assert revisions[0]["previousRevisionHash"] == revisions[1]["revisionHash"]

    lifecycle = copy.deepcopy(latest["state"])
    lifecycle["contents"][0].update(status="review", updated="now", deliveries={"X": {"status": "submitted"}})
    saved_lifecycle = client.put("/internal/console/state", json={"state": lifecycle, "expected_revision": latest["revision"]})
    assert saved_lifecycle.status_code == 200, saved_lifecycle.text
    assert saved_lifecycle.json()["data"]["state"]["contents"][0]["editorialRevision"]["revisionNo"] == 2
    assert len(client.get("/internal/content/drafts/draft-c11-api/revisions").json()["data"]["revisions"]) == 2


def test_approval_is_bound_to_current_revision_and_editing_invalidates_it(monkeypatch, tmp_path):
    monkeypatch.setattr(api, "CONSOLE_STATE_PATH", Path(tmp_path) / "workflow-state.json")
    initial = api._replace_console_state({"contents": [{
        "id": "draft-c11-approval", "status": "review", "title": "Ready for review", "body": "Text",
    }]}, None)
    reviewed_state = initial["state"]
    row = reviewed_state["contents"][0]
    row["approval"] = _approved()
    row["status"] = "ready"
    reviewed = api._replace_console_state(reviewed_state, initial["revision"], console_user={
        "id": "reviewer-1", "username": "reviewer", "roles": ["reviewer"],
    })
    reviewed_row = reviewed["state"]["contents"][0]
    assert reviewed_row["approval"]["contentRevisionNo"] == reviewed_row["editorialRevision"]["revisionNo"] == 1
    assert reviewed_row["approval"]["contentRevisionHash"] == reviewed_row["editorialRevision"]["snapshotHash"]

    edited_state = copy.deepcopy(reviewed["state"])
    edited_state["contents"][0]["body"] = "Changed after approval"
    edited = api._replace_console_state(edited_state, reviewed["revision"], console_user={
        "id": "editor-1", "username": "editor", "roles": ["editor"],
    })
    edited_row = edited["state"]["contents"][0]
    assert edited_row["status"] == "review"
    assert "approval" not in edited_row
    assert edited_row["editorialRevision"]["revisionNo"] == 2


def test_revision_api_returns_404_for_unknown_draft(monkeypatch, tmp_path):
    monkeypatch.setattr(api, "CONSOLE_STATE_PATH", Path(tmp_path) / "workflow-state.json")
    response = TestClient(api.create_app()).get("/internal/content/drafts/missing/revisions")
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "DRAFT_REVISION_NOT_FOUND"


def test_revision_transaction_failure_restores_console_state_file(monkeypatch, tmp_path):
    state_path = Path(tmp_path) / "workflow-state.json"
    monkeypatch.setattr(api, "CONSOLE_STATE_PATH", state_path)
    initial = api._replace_console_state({"contents": [{"id": "draft-c11-rollback", "title": "Initial", "body": "Text"}]}, None)
    before_bytes = state_path.read_bytes()
    original_transition = api.DraftRevisionStore.transition

    @contextmanager
    def fail_commit(self, previous_state, proposed_state, *, actor_id):
        with original_transition(self, previous_state, proposed_state, actor_id=actor_id) as refs:
            yield refs
            raise RuntimeError("synthetic history commit failure")

    monkeypatch.setattr(api.DraftRevisionStore, "transition", fail_commit)
    proposed = copy.deepcopy(initial["state"])
    proposed["contents"][0]["body"] = "Must be rolled back"
    with pytest.raises(RuntimeError, match="synthetic history commit failure"):
        api._replace_console_state(proposed, initial["revision"])
    assert state_path.read_bytes() == before_bytes
    assert len(api.DraftRevisionStore(state_path.with_name("draft-revisions.sqlite3")).list_revisions("draft-c11-rollback")) == 1
