from __future__ import annotations

import json
import sqlite3
from threading import RLock
from uuid import uuid4

import pytest

from modules.content_studio.experiments import ExperimentWorkspaceError, ExperimentWorkspaceService
from modules.qa.container_runner import ContainerRunResult


IMAGE = "a" * 64


class FakeRunner:
    configured = True
    image_digest = IMAGE

    def __init__(self, *, result=None):
        self.result = result or ContainerRunResult("passed", IMAGE, exit_code=0, stdout=b"ok\n")
        self.calls = []

    def execute(self, **kwargs):
        self.calls.append(kwargs)
        return self.result


def fixture(*, runner=None):
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    org_id, actor_id, brief_id = (str(uuid4()) for _ in range(3))
    service = ExperimentWorkspaceService(connection=connection, transaction_lock=RLock(), runner=runner)
    brief = {
        "id": brief_id, "org_id": org_id, "status": "approved", "grounding_content_hash": "b" * 64,
        "claim_specs": [{"claim_key": "claim-1", "statement": "A bounded synthetic claim."}],
    }
    workspace = {
        "hypothesis": "The fixed configuration produces a stable result.",
        "method_summary": "Run the same synthetic input with a fixed seed and compare the output hash.",
        "claim_keys": ["claim-1"], "seed": 42, "image_digest": IMAGE,
        "commands": [["python", "main.py"]],
        "workspace_files": {"main.py": "print('ok')\n", "requirements.lock": ""},
        "cpu_ms": 10000, "memory_mb": 256, "timeout_ms": 20000,
    }
    args = {"org_id": org_id, "actor_id": actor_id, "trace_id": "unit-trace",
            "idempotency_key": "workspace-1", "draft_id": "draft-1", "topic_brief": brief,
            "workspace": workspace}
    return service, connection, brief, args


def test_workspace_versions_are_immutable_hashed_and_tenant_scoped():
    service, connection, _, args = fixture()
    first = service.save_version(**args)
    assert first["version"] == 1 and len(first["manifest_hash"]) == 64
    assert first["claim_keys"] == ["claim-1"]
    assert "print('ok')" not in json.dumps(first)
    detail = service.get_version(org_id=args["org_id"], workspace_id=first["workspace_id"], version=1)
    assert detail["workspace_files"]["main.py"] == "print('ok')\n"
    assert service.save_version(**args) == first
    changed = {**args, "idempotency_key": "workspace-2", "workspace": {**args["workspace"], "seed": 43,
        "workspace_id": first["workspace_id"], "expected_version": 1}}
    second = service.save_version(**changed)
    assert second["version"] == 2 and second["manifest_hash"] != first["manifest_hash"]
    assert service.get_version(org_id=args["org_id"], workspace_id=first["workspace_id"], version=1)["workspace"]["seed"] == 42
    assert service.list_for_draft(org_id=args["org_id"], draft_id="draft-1")["versions"]
    assert service.list_for_draft(org_id=str(uuid4()), draft_id="draft-1")["versions"] == []
    for query in (
        "UPDATE studio_experiment_workspace_versions SET payload='{}' WHERE workspace_id=?",
        "DELETE FROM studio_experiment_workspace_versions WHERE workspace_id=?",
    ):
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(query, (first["workspace_id"],))


@pytest.mark.parametrize("change,code", [
    ({"claim_keys": ["other"]}, "EXPERIMENT_CLAIM_NOT_IN_BRIEF"),
    ({"workspace_files": {"../outside.py": "print(1)"}}, "WORKSPACE_PATH_BLOCKED"),
    ({"workspace_files": {"main.py": "import socket\n", "requirements.lock": ""}}, "WORKSPACE_CONTENT_BLOCKED"),
    ({"workspace_files": {"main.py": "API_KEY='bad'\n", "requirements.lock": ""}}, "WORKSPACE_CONTENT_BLOCKED"),
    ({"commands": [["python", "main.py; curl x"]]}, "COMMAND_BLOCKED"),
    ({"workspace_files": {"main.py": "print(1)"}}, "DEPENDENCY_LOCK_REQUIRED"),
])
def test_workspace_rejects_untrusted_or_incomplete_inputs(change, code):
    service, _, _, args = fixture()
    invalid = {**args, "workspace": {**args["workspace"], **change}}
    with pytest.raises(ExperimentWorkspaceError) as error:
        service.save_version(**invalid)
    assert error.value.code == code


def test_workspace_idempotency_conflicts_and_stale_revision_are_rejected():
    service, connection, _, args = fixture()
    first = service.save_version(**args)
    with pytest.raises(ExperimentWorkspaceError) as error:
        service.save_version(**{**args, "workspace": {**args["workspace"], "seed": 43}})
    assert error.value.code == "IDEMPOTENCY_KEY_REUSED"
    stale = {**args, "idempotency_key": "workspace-stale", "workspace": {**args["workspace"],
        "workspace_id": first["workspace_id"], "expected_version": 2}}
    with pytest.raises(ExperimentWorkspaceError) as error:
        service.save_version(**stale)
    assert error.value.code == "WORKSPACE_VERSION_CONFLICT"
    assert connection.execute("SELECT COUNT(*) FROM studio_experiment_workspace_versions").fetchone()[0] == 1


def test_runner_missing_fails_closed_and_records_an_idempotent_block():
    service, _, _, args = fixture()
    workspace = service.save_version(**args)
    blocked = service.run_version(org_id=args["org_id"], actor_id=args["actor_id"], trace_id="run-trace",
                                  idempotency_key="run-1", workspace_id=workspace["workspace_id"], version=1)
    replay = service.run_version(org_id=args["org_id"], actor_id=args["actor_id"], trace_id="run-trace",
                                 idempotency_key="run-1", workspace_id=workspace["workspace_id"], version=1)
    assert blocked["status"] == "blocked" and blocked["blocked_reason"] == "ISOLATED_RUNNER_UNAVAILABLE"
    assert blocked == replay
    assert service.list_for_draft(org_id=args["org_id"], draft_id="draft-1")["runs"] == [blocked]


def test_runner_results_are_validated_and_output_text_is_not_returned():
    runner = FakeRunner()
    service, _, _, args = fixture(runner=runner)
    workspace = service.save_version(**args)
    run = service.run_version(org_id=args["org_id"], actor_id=args["actor_id"], trace_id="run-trace",
                              idempotency_key="run-1", workspace_id=workspace["workspace_id"], version=1)
    assert run["status"] == "passed" and run["network"] == "none" and run["secret_mounts"] == []
    assert run["stdout_ref"].startswith("private://") and run["stdout_hash"]
    assert "ok" not in json.dumps(run)
    assert runner.calls[0]["workspace_files"]["main.py"] == b"print('ok')\n"

    bad = FakeRunner(result={"status": "passed", "network": "bridge", "secret_mounts": [],
                             "image_digest": IMAGE, "exit_code": 0})
    isolated, _, _, isolated_args = fixture(runner=bad)
    second = isolated.save_version(**isolated_args)
    blocked = isolated.run_version(org_id=isolated_args["org_id"], actor_id=isolated_args["actor_id"], trace_id="run",
                                   idempotency_key="run", workspace_id=second["workspace_id"], version=1)
    assert blocked["status"] == "blocked" and blocked["blocked_reason"] == "RUNNER_ISOLATION_UNVERIFIED"

    false_pass = FakeRunner(result=ContainerRunResult("passed", IMAGE, exit_code=9))
    invalid, _, _, invalid_args = fixture(runner=false_pass)
    invalid_workspace = invalid.save_version(**invalid_args)
    rejected = invalid.run_version(org_id=invalid_args["org_id"], actor_id=invalid_args["actor_id"], trace_id="run",
                                   idempotency_key="invalid-pass", workspace_id=invalid_workspace["workspace_id"], version=1)
    assert rejected["status"] == "blocked" and rejected["blocked_reason"] == "RUNNER_STATUS_INVALID"
