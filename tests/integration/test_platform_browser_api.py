from pathlib import Path

from fastapi.testclient import TestClient

from adapters.platform_browser.reservations import BrowserPublishReservations
from apps.api.main import create_app
from modules.operations import OperationsPolicyStore


def test_platform_browser_open_uses_reviewed_variant_and_returns_job(monkeypatch, tmp_path):
    monkeypatch.setenv("WORKFLOW_DEV_DIRECT_PUBLISH", "1")
    monkeypatch.setattr("apps.api.main.CONSOLE_STATE_PATH", Path(tmp_path) / "state.json")
    store = OperationsPolicyStore(Path(tmp_path) / "policy.json")
    calls = []

    def fake_launch(*args, **kwargs):
        calls.append((args, kwargs))
        return {"status": "browser_starting", "job_id": "x-job", "platform": "X"}

    monkeypatch.setattr("apps.api.main.launch_platform_session", fake_launch)
    monkeypatch.setattr("apps.api.main.read_browser_launch_status", lambda platform, job_id: {"status": "browser_starting", "job_id": job_id})
    client = TestClient(create_app(operations_policy_store=store))
    response = client.put("/internal/console/state", json={"state": {
        "accounts": [{"id": "acct-x", "name": "海外技术号", "platform": "X"}],
        "contents": [{"id": "CNT-X", "status": "review", "accountId": "acct-x", "account": "海外技术号",
                      "variants": [{"platform": "X", "title": "A field note", "body": "A real test", "hashtags": ["#buildinpublic"]}],
                      "mediaAssets": []}],
    }})
    assert response.status_code == 200
    response = client.post("/internal/platforms/X/browser:open", json={
        "target": "publish", "content_id": "CNT-X", "account": {"id": "acct-x"}, "auto_publish": True,
    })
    assert response.status_code == 200
    assert calls[0][0][0] == "X"
    assert calls[0][0][1] == "acct-x"
    assert calls[0][1]["auto_publish"] is True
    assert calls[0][1]["content"]["body"] == "A real test"
    replay = client.post("/internal/platforms/X/browser:open", json={
        "target": "publish", "content_id": "CNT-X", "account": {"id": "acct-x"}, "auto_publish": True,
    })
    assert replay.status_code == 200
    assert replay.json()["data"]["replayed"] is True
    assert replay.json()["data"]["job_id"] == "x-job"
    assert len(calls) == 1


def test_platform_browser_home_does_not_require_content(monkeypatch, tmp_path):
    monkeypatch.setattr("apps.api.main.launch_platform_session", lambda *args, **kwargs: {"status": "browser_starting", "job_id": "home"})
    client = TestClient(create_app(operations_policy_store=OperationsPolicyStore(Path(tmp_path) / "policy.json")))
    response = client.post("/internal/platforms/TikTok/browser:open", json={"target": "home", "account_key": "acct-tiktok"})
    assert response.status_code == 200


def test_browser_receipt_recovery_reads_latest_job_and_preserves_account(monkeypatch, tmp_path):
    state_path = tmp_path / 'state.json'
    monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH', state_path)
    store = BrowserPublishReservations(state_path.with_name('browser-publish-reservations.sqlite3'))
    store.reserve(('content-a', '抖音', 'account-a'))
    store.attach_job(('content-a', '抖音', 'account-a'), 'job-a')
    monkeypatch.setattr('apps.api.main.read_browser_launch_status', lambda platform, job: {'status':'verification_required','job_id':job})
    client = TestClient(create_app(operations_policy_store=OperationsPolicyStore(tmp_path / 'policy.json')))
    records = client.get('/internal/platforms/browser-deliveries').json()['data']['records']
    assert records[0]['content_id'] == 'content-a'
    assert records[0]['account_id'] == 'account-a'
    assert records[0]['result']['status'] == 'verification_required'
    assert store.reserve(('content-a', '抖音', 'account-a'))[0] is False


def test_platform_browser_session_supports_unicode_platform_name(tmp_path):
    client = TestClient(create_app(operations_policy_store=OperationsPolicyStore(Path(tmp_path) / "policy.json")))
    response = client.get("/internal/platforms/%E6%8A%96%E9%9F%B3/browser:session", params={"account_key": "acct-douyin"})
    assert response.status_code == 200
    assert response.json()["data"]["platform"] == "抖音"
    assert response.json()["data"]["status"] == "pending"


def test_platform_browser_publish_blocks_unknown_prior_submission(monkeypatch, tmp_path):
    monkeypatch.setenv("WORKFLOW_DEV_DIRECT_PUBLISH", "1")
    monkeypatch.setattr("apps.api.main.CONSOLE_STATE_PATH", Path(tmp_path) / "state.json")
    store = OperationsPolicyStore(Path(tmp_path) / "policy.json")
    calls = []
    monkeypatch.setattr("apps.api.main.launch_platform_session", lambda *args, **kwargs: calls.append(args))
    client = TestClient(create_app(operations_policy_store=store))
    response = client.put("/internal/console/state", json={"state": {
        "accounts": [{"id": "acct-x", "name": "海外技术号", "platform": "X"}],
        "contents": [{"id": "CNT-X", "status": "review", "accountId": "acct-x", "account": "海外技术号",
                      "variants": [{"platform": "X", "title": "A field note", "body": "A real test", "hashtags": []}],
                      "deliveries": {"X": {"status": "outcome_unknown", "jobId": "x-job"}}, "mediaAssets": []}],
    }})
    assert response.status_code == 200
    response = client.post("/internal/platforms/X/browser:open", json={
        "target": "publish", "content_id": "CNT-X", "account": {"id": "acct-x"}, "auto_publish": True,
    })
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "PUBLISH_ALREADY_SUBMITTED"
    assert calls == []


def test_missing_browser_job_marks_reservation_unknown(monkeypatch, tmp_path):
    state_path = Path(tmp_path) / "state.json"
    monkeypatch.setattr("apps.api.main.CONSOLE_STATE_PATH", state_path)
    store = BrowserPublishReservations(state_path.with_name("browser-publish-reservations.sqlite3"))
    key = ("CNT-X", "X", "acct-x")
    assert store.reserve(key)[0]
    store.attach_job(key, "gone-job")

    def missing_job(*_args, **_kwargs):
        raise FileNotFoundError("gone-job")

    monkeypatch.setattr("apps.api.main.read_browser_launch_status", missing_job)
    client = TestClient(create_app(operations_policy_store=OperationsPolicyStore(Path(tmp_path) / "policy.json")))
    response = client.get("/internal/platforms/X/browser/launches/gone-job")
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "BROWSER_JOB_NOT_FOUND"
    assert store.get(key)["state"] == "submitted_unknown"


def test_studio_video_route_allows_only_manifest_image_assets(monkeypatch, tmp_path):
    captured = {}

    def fake_assemble(images, output, **kwargs):
        captured["images"] = [str(path) for path in images]
        captured["output"] = str(output)
        captured["kwargs"] = kwargs
        return {"output_path": str(output), "mime_type": "video/mp4", "orientation": kwargs["orientation"]}

    monkeypatch.setattr("apps.api.main.assemble_image_video", fake_assemble)
    client = TestClient(create_app(operations_policy_store=OperationsPolicyStore(Path(tmp_path) / "policy.json")))
    response = client.post("/internal/content/studio:assemble-video", json={
        "asset_ids": ["rag-retrieval-traceability-portrait"],
        "orientation": "vertical",
    })
    assert response.status_code == 200
    assert captured["images"]
    assert captured["kwargs"]["orientation"] == "vertical"
    bad = client.post("/internal/content/studio:assemble-video", json={"asset_ids": ["missing"]})
    assert bad.status_code == 400
    assert bad.json()["detail"]["code"] == "UNKNOWN_IMAGE_ASSET"
