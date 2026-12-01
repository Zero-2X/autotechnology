from __future__ import annotations

import copy
import json
import sqlite3

import pytest

from modules.content_studio.draft_revisions import DraftRevisionStore


def test_draft_revision_store_appends_only_editorial_changes_and_redacts_images(tmp_path):
    store = DraftRevisionStore(tmp_path / "draft-revisions.sqlite3")
    original = {
        "contents": [{
            "id": "draft-c11", "status": "draft", "title": "First", "body": "Original text",
            "variants": [{"platform": "X", "title": "First", "body": "Thread text"}],
            "mediaAssets": [{"platform": "X", "data_uri": "data:image/png;base64,secret-bits", "source": "operator_import"}],
        }],
    }
    with store.transition(None, original, actor_id="editor-1") as first_refs:
        assert first_refs["draft-c11"]["revisionNo"] == 1
    first = store.list_revisions("draft-c11")
    assert len(first) == 1
    assert first[0]["event"] == "created"
    asset = first[0]["snapshot"]["mediaAssets"][0]["data_uri"]
    assert asset == {"sha256": __import__("hashlib").sha256(b"data:image/png;base64,secret-bits").hexdigest(), "bytes": 33}
    assert "secret-bits" not in json.dumps(first)

    changed = copy.deepcopy(original)
    changed["contents"][0].update(title="Second", body="Updated text", status="review", updated="now")
    changed["contents"][0]["variants"][0]["body"] = "Updated thread"
    changed["contents"][0]["editorialRevision"] = {"revisionNo": 999, "snapshotHash": "forged"}
    changed["contents"][0]["approval"] = {"contentRevisionNo": 999}
    with store.transition(original, changed, actor_id="editor-2") as second_refs:
        assert second_refs["draft-c11"]["revisionNo"] == 2
    history = store.list_revisions("draft-c11")
    assert [row["revisionNo"] for row in history] == [2, 1]
    assert {row["path"] for row in history[0]["changes"]} >= {"title", "body", "variants[0].body"}
    assert all("approval" not in row["snapshot"] and "status" not in row["snapshot"] for row in history)

    lifecycle_only = copy.deepcopy(changed)
    lifecycle_only["contents"][0].update(status="ready", updated="later", deliveries={"X": {"status": "submitted"}})
    with store.transition(changed, lifecycle_only, actor_id="operator-1") as unchanged_refs:
        assert unchanged_refs["draft-c11"]["revisionNo"] == 2
    assert len(store.list_revisions("draft-c11")) == 2

    connection = sqlite3.connect(tmp_path / "draft-revisions.sqlite3")
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        connection.execute("UPDATE local_draft_revisions SET actor_id='forged' WHERE draft_id='draft-c11'")
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        connection.execute("DELETE FROM local_draft_revisions WHERE draft_id='draft-c11'")
    connection.close()


def test_draft_revision_store_rolls_back_when_caller_cannot_commit_state(tmp_path):
    store = DraftRevisionStore(tmp_path / "draft-revisions.sqlite3")
    state = {"contents": [{"id": "draft-failed", "title": "Will roll back", "body": "Text"}]}
    with pytest.raises(RuntimeError, match="state write failed"):
        with store.transition(None, state, actor_id="editor"):
            raise RuntimeError("state write failed")
    assert store.list_revisions("draft-failed") == []


def test_draft_revision_store_rejects_oversized_snapshots(tmp_path):
    store = DraftRevisionStore(tmp_path / "draft-revisions.sqlite3")
    state = {"contents": [{"id": "draft-large", "body": "x" * 5_000_001}]}
    with pytest.raises(ValueError, match="超过 5 MB"):
        with store.transition(None, state, actor_id="editor"):
            pytest.fail("oversized revision must fail before yielding")
