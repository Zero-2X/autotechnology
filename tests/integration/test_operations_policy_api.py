from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from apps.api.main import create_app
from modules.operations import OperationsPolicyStore


def test_operations_policy_api_and_guard_use_console_state(tmp_path, monkeypatch):
    state_path = Path(tmp_path) / "workflow-state.json"
    policy_path = Path(tmp_path) / "operations-policy.json"
    monkeypatch.setattr("apps.api.main.CONSOLE_STATE_PATH", state_path)
    app = create_app(operations_policy_store=OperationsPolicyStore(policy_path))
    client = TestClient(app)
    state = {
        "accounts": [{"id": "acct-1", "name": "试点账号"}],
        "contents": [{"id":"fixture-published", "status": "published", "account": "试点账号", "publishedAt": datetime.now(timezone.utc).isoformat()}],
    }
    assert client.put("/internal/console/state", json={"state": state}).status_code == 200
    response = client.put("/internal/operations/policy", json={
        "default_limits": {"daily_publish": 1, "weekly_publish": 4},
        "accounts": {"acct-1": {"enabled": True, "limits": {"daily_publish": 1, "weekly_publish": 4}}},
    })
    assert response.status_code == 200
    guarded = client.post("/internal/operations/guard", json={"action": "prepare_publish", "account_key": "acct-1"})
    assert guarded.status_code == 200
    assert guarded.json()["data"]["allowed"] is False


def test_system_self_check_is_local_and_redacts_secrets(tmp_path, monkeypatch):
    state_path = Path(tmp_path) / "workflow-state.json"
    policy_path = Path(tmp_path) / "operations-policy.json"
    monkeypatch.setattr("apps.api.main.CONSOLE_STATE_PATH", state_path)
    client = TestClient(create_app(operations_policy_store=OperationsPolicyStore(policy_path)))

    response = client.get("/internal/system/self-check")

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["external_platform_tested"] is False
    assert {item["key"] for item in data["checks"]} >= {
        "api", "operations_policy", "model", "browser_dependency", "image_assets", "platform_access",
    }
    assert "OPENAI_API_KEY" not in response.text
    assert "token" not in response.text.lower()


def test_xhs_browser_route_honors_emergency_stop(monkeypatch, tmp_path):
    monkeypatch.setattr("apps.api.main.CONSOLE_STATE_PATH", Path(tmp_path) / "state.json")
    store = OperationsPolicyStore(Path(tmp_path) / "policy.json")
    store.update_stop(paused=True, reason="演练")
    called = False

    def fake_launch(*args, **kwargs):
        nonlocal called
        called = True
        return {"status": "browser_starting"}

    monkeypatch.setattr("apps.api.main.launch_operator_session", fake_launch)
    client = TestClient(create_app(operations_policy_store=store))
    client.put("/internal/console/state", json={"state": {
        "accounts": [{"id": "xhs-9653254890", "name": "试点账号", "platform": "小红书"}],
        "contents": [{"id": "CNT-TEST", "status": "ready", "accountId": "xhs-9653254890", "account": "试点账号",
                      "title": "标题", "body": "正文", "approval": {"reviewedAt": "2026-09-29T00:00:00Z", "facts_checked": True,
                      "style_checked": True, "rights_checked": True, "media_checked": True, "platforms": ["小红书"]},
                      "mediaAssets": [{"platform": "小红书", "source": "operator_import", "data_uri": "data:image/jpeg;base64,/9j/"}]}],
    }})
    response = client.post(
        "/internal/xhs/accounts/xhs-9653254890/browser:open",
        json={"target": "publish", "content": {"content_id": "CNT-TEST"}},
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "OPERATIONS_POLICY_BLOCKED"
    assert called is False


def test_dev_direct_publish_skips_approval_and_browser_toggle(monkeypatch, tmp_path):
    monkeypatch.setenv("WORKFLOW_DEV_DIRECT_PUBLISH", "1")
    monkeypatch.setattr("apps.api.main.CONSOLE_STATE_PATH", Path(tmp_path) / "state.json")
    store = OperationsPolicyStore(Path(tmp_path) / "policy.json")
    calls = []

    def fake_launch(*args, **kwargs):
        calls.append((args, kwargs))
        return {"status": "browser_starting", "job_id": "test-job"}

    monkeypatch.setattr("apps.api.main.launch_operator_session", fake_launch)
    client = TestClient(create_app(operations_policy_store=store))
    client.put("/internal/console/state", json={"state": {
        "accounts": [{"id": "xhs-9653254890", "name": "试点账号", "platform": "小红书"}],
        "contents": [{"id": "CNT-DEV", "status": "review", "accountId": "xhs-9653254890",
                      "account": "试点账号", "title": "标题", "body": "正文",
                      "mediaAssets": [{"platform": "小红书", "source": "codex_builtin_imagegen",
                                       "data_uri": "data:image/jpeg;base64,/9j/"}]}],
    }})
    response = client.post(
        "/internal/xhs/accounts/xhs-9653254890/browser:open",
        json={"target": "publish", "auto_publish": True, "content": {"content_id": "CNT-DEV"}},
    )
    assert response.status_code == 200
    assert len(calls) == 1
    assert calls[0][1]["auto_publish"] is True
    assert calls[0][1]["content"]["title"] == "标题"
