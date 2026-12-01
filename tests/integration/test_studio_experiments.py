from __future__ import annotations

from copy import deepcopy
from threading import RLock
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient

from apps.api import main as api
from modules.qa.container_runner import ContainerRunResult
from modules.topic.grounding import TopicGroundingError


IMAGE = "a" * 64


class FakeRunner:
    configured = True
    image_digest = IMAGE

    def __init__(self):
        self.calls = []

    def execute(self, **kwargs):
        self.calls.append(kwargs)
        return ContainerRunResult("passed", IMAGE, exit_code=0, stdout=b"private synthetic output")


class FakeBriefService:
    policy_gate = None

    def __init__(self, brief):
        self.brief = brief

    def get(self, *, org_id, brief_id):
        if str(org_id) != self.brief["org_id"] or str(brief_id) != self.brief["id"]:
            raise ValueError("TOPIC_BRIEF_NOT_FOUND")
        return deepcopy(self.brief)


class FakeGrounding:
    def __init__(self):
        self.library = SimpleNamespace(lock=RLock())
        self.knowledge = SimpleNamespace()
        self.calls = []
        self.failure = None

    def verify_brief(self, org_id, actor_id, trace_id, brief):
        self.calls.append((org_id, actor_id, trace_id, brief["id"]))
        if self.failure:
            raise self.failure


def _setup():
    org_id, actor_id, brief_id = (str(uuid4()) for _ in range(3))
    brief = {
        "id": brief_id, "org_id": org_id, "status": "approved", "grounding_content_hash": "b" * 64,
        "claim_specs": [{"claim_key": "claim-1", "statement": "A synthetic claim with a bounded scope."}],
        "grounding_snapshot": {"claims": [{"claim_key": "claim-1"}], "evidence": []},
    }
    runner = FakeRunner(); grounding = FakeGrounding()
    app = api.create_app(experiment_runner=runner)
    app.state.topic_brief_service = FakeBriefService(brief)
    app.state.topic_grounding_service = grounding
    client = TestClient(app)
    headers = {"X-Org-Id": org_id, "X-Actor-Id": actor_id}
    body = {
        "draft_id": "draft-c09", "topic_brief_id": brief_id,
        "hypothesis": "A fixed seed produces the same output.",
        "method_summary": "Run the same local fixture twice and compare hashes.",
        "claim_keys": ["claim-1"], "seed": 7, "image_digest": IMAGE,
        "commands": [["python", "main.py"]],
        "workspace_files": {"main.py": "print('synthetic')\n", "requirements.lock": ""},
        "cpu_ms": 10_000, "memory_mb": 256, "timeout_ms": 20_000,
    }
    return client, headers, body, runner, grounding, brief_id


def test_studio_experiment_api_records_immutable_versions_and_current_grounding():
    client, headers, body, runner, grounding, brief_id = _setup()
    try:
        create_headers = {**headers, "Idempotency-Key": "api-c09-workspace"}
        created = client.post("/internal/content/studio:experiments", headers=create_headers, json=body)
        assert created.status_code == 201, created.text
        workspace = created.json()["data"]
        assert workspace["version"] == 1 and workspace["claim_keys"] == ["claim-1"]
        assert "print('synthetic')" not in created.text
        assert grounding.calls and grounding.calls[0][0] == headers["X-Org-Id"]
        replay = client.post("/internal/content/studio:experiments", headers=create_headers, json=body)
        assert replay.status_code == 201 and replay.json()["data"] == workspace

        listed = client.get("/internal/content/studio/experiments?draft_id=draft-c09", headers=headers)
        assert listed.status_code == 200 and len(listed.json()["data"]["versions"]) == 1
        assert listed.json()["data"]["runner_configured"] is True
        detail = client.get(f"/internal/content/studio/experiments/{workspace['workspace_id']}/versions/1", headers=headers)
        assert detail.status_code == 200
        assert detail.json()["data"]["workspace_files"]["main.py"] == "print('synthetic')\n"

        run_headers = {**headers, "Idempotency-Key": "api-c09-run"}
        run_path = f"/internal/content/studio/experiments/{workspace['workspace_id']}:run"
        run = client.post(run_path, headers=run_headers, json={"version": 1})
        assert run.status_code == 201, run.text
        result = run.json()["data"]
        assert result["status"] == "passed" and result["manifest_hash"] == workspace["manifest_hash"]
        assert result["network"] == "none" and result["secret_mounts"] == []
        assert "private synthetic output" not in run.text
        assert len(runner.calls) == 1 and grounding.calls[-1][3] == brief_id
        same_run = client.post(run_path, headers=run_headers, json={"version": 1})
        assert same_run.json()["data"] == result and len(runner.calls) == 1

        revision = {**body, "workspace_id": workspace["workspace_id"], "expected_version": 1, "seed": 8}
        revised = client.post("/internal/content/studio:experiments", headers={
            **headers, "Idempotency-Key": "api-c09-revision",
        }, json=revision)
        assert revised.status_code == 201 and revised.json()["data"]["version"] == 2
        assert revised.json()["data"]["manifest_hash"] != workspace["manifest_hash"]
    finally:
        client.close()


def test_studio_experiment_api_rejects_forged_claim_and_stale_rights():
    client, headers, body, runner, grounding, _ = _setup()
    try:
        bad = {**body, "claim_keys": ["not-in-brief"]}
        response = client.post("/internal/content/studio:experiments", headers={
            **headers, "Idempotency-Key": "api-c09-bad-claim",
        }, json=bad)
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "EXPERIMENT_CLAIM_NOT_IN_BRIEF"
        assert not runner.calls
        assert len(grounding.calls) == 1

        grounding.failure = TopicGroundingError("RIGHTS_VERSION_NOT_CURRENT", "synthetic rights were revoked")
        stale = client.post("/internal/content/studio:experiments", headers={
            **headers, "Idempotency-Key": "api-c09-stale-rights",
        }, json=body)
        assert stale.status_code == 409
        assert stale.json()["detail"]["code"] == "RIGHTS_VERSION_NOT_CURRENT"
        assert not client.app.state.studio_experiment_service.list_for_draft(
            org_id=headers["X-Org-Id"], draft_id="draft-c09",
        )["versions"]
    finally:
        client.close()


def test_studio_experiment_api_records_blocked_when_no_isolated_runner_is_configured():
    client, headers, body, runner, _, _ = _setup()
    try:
        client.app.state.studio_experiment_service.runner = None
        created = client.post("/internal/content/studio:experiments", headers={
            **headers, "Idempotency-Key": "no-runner-workspace",
        }, json=body)
        assert created.status_code == 201, created.text
        workspace = created.json()["data"]
        run = client.post(f"/internal/content/studio/experiments/{workspace['workspace_id']}:run", headers={
            **headers, "Idempotency-Key": "no-runner-execution",
        }, json={"version": 1})
        assert run.status_code == 201
        assert run.json()["data"]["status"] == "blocked"
        assert run.json()["data"]["blocked_reason"] == "ISOLATED_RUNNER_UNAVAILABLE"
        assert not runner.calls
    finally:
        client.close()
