from __future__ import annotations

from datetime import datetime, timedelta, timezone
import sqlite3

import pytest

from orchestration import (
    GraphDefinition, GraphError, GraphInterrupt, GraphRegistry, GraphRunner,
    SQLiteCheckpointer, SQLiteGraphPersistence,
)


def _runner(path, nodes, *, clock=None, lease_seconds=300):
    connection = sqlite3.connect(path)
    registry = GraphRegistry()
    registry.register(GraphDefinition("content", 1, nodes=tuple(nodes)))
    runner = GraphRunner(
        registry, checkpointer=SQLiteCheckpointer(connection),
        persistence=SQLiteGraphPersistence(connection), clock=clock,
        lease_seconds=lease_seconds,
    )
    return runner, connection


def test_sqlite_restart_restores_run_and_start_idempotency(tmp_path):
    calls = []

    def node(state):
        calls.append(state["run_id"])
        return {"result_refs": {"content": "private://content/1"}}

    first, connection = _runner(tmp_path / "graph.sqlite", (node,))
    org, actor = "14d90c9e-d08f-4e32-8625-21394136e9c7", "822a96c8-04e5-4a50-b857-e653c58c86d0"
    result = first.run(org_id=org, actor_id=actor, graph_key="content", input_refs={},
                       idempotency_key="start-1", trace_id="trace")
    connection.close()

    restored, connection = _runner(tmp_path / "graph.sqlite", (node,))
    duplicate = restored.run(org_id=org, actor_id=actor, graph_key="content", input_refs={},
                             idempotency_key="start-1", trace_id="trace")
    assert duplicate["id"] == result["id"]
    assert duplicate["status"] == "succeeded"
    assert len(calls) == 1
    assert [attempt.status for attempt in restored.attempts[result["id"]]] == ["succeeded"]
    assert len(restored.nodes) == 1
    assert len(restored.checkpointer.list(org_id=org, run_id=result["id"])) == 4
    connection.close()


def test_sqlite_restart_resumes_waiting_run_and_replays_resume_idempotently(tmp_path):
    calls = []

    def node(state):
        calls.append(True)
        if len(calls) == 1:
            raise GraphInterrupt("human://approval/1")
        return {"result_refs": {"approved": "private://approved/1"}}

    path = tmp_path / "resume.sqlite"
    first, connection = _runner(path, (node,))
    org, actor = "14d90c9e-d08f-4e32-8625-21394136e9c7", "822a96c8-04e5-4a50-b857-e653c58c86d0"
    waiting = first.run(org_id=org, actor_id=actor, graph_key="content", input_refs={},
                        idempotency_key="start-wait", trace_id="trace")
    assert waiting["status"] == "waiting"
    connection.close()

    second, connection = _runner(path, (node,))
    resumed = second.resume(org_id=org, actor_id=actor, run_id=waiting["id"],
                            idempotency_key="resume-1", trace_id="trace")
    assert resumed["status"] == "succeeded"
    assert [attempt.attempt_no for attempt in second.attempts[waiting["id"]]] == [1, 2]
    assert [attempt.status for attempt in second.attempts[waiting["id"]]] == ["waiting", "succeeded"]
    assert len(calls) == 2
    connection.close()

    third, connection = _runner(path, (node,))
    duplicate = third.resume(org_id=org, actor_id=actor, run_id=waiting["id"],
                             idempotency_key="resume-1", trace_id="other")
    assert duplicate["id"] == resumed["id"]
    assert len(calls) == 2
    with pytest.raises(GraphError) as error:
        third.resume(org_id=org, actor_id=actor, run_id=waiting["id"],
                     idempotency_key="resume-1", trace_id="other", decision={"approve": "private://yes"})
    assert error.value.code == "IDEMPOTENCY_KEY_REUSED"
    connection.close()


def test_sqlite_restart_keeps_start_idempotency_tenant_scoped_and_hash_bound(tmp_path):
    calls = []

    def node(state):
        calls.append(state["org_id"])

    path = tmp_path / "tenant.sqlite"
    first, connection = _runner(path, (node,))
    org, actor = "14d90c9e-d08f-4e32-8625-21394136e9c7", "822a96c8-04e5-4a50-b857-e653c58c86d0"
    other_org = "e91353e7-0b5c-4e20-92b8-54eb966ae23d"
    first_result = first.run(org_id=org, actor_id=actor, graph_key="content",
                             input_refs={"source": "private://source/one"},
                             idempotency_key="shared-key", trace_id="trace")
    connection.close()

    restored, connection = _runner(path, (node,))
    other_tenant_result = restored.run(org_id=other_org, actor_id=actor, graph_key="content",
                                       input_refs={"source": "private://source/one"},
                                       idempotency_key="shared-key", trace_id="trace")
    assert other_tenant_result["id"] != first_result["id"]
    assert calls == [org, other_org]
    with pytest.raises(GraphError) as error:
        restored.run(org_id=org, actor_id=actor, graph_key="content",
                     input_refs={"source": "private://source/two"},
                     idempotency_key="shared-key", trace_id="trace")
    assert error.value.code == "IDEMPOTENCY_KEY_REUSED"
    assert calls == [org, other_org]
    connection.close()


def test_sqlite_restart_resumes_failed_run_without_losing_attempt_history(tmp_path):
    calls = []

    def node(state):
        calls.append(True)
        if len(calls) == 1:
            raise GraphError("SOURCE_TEMPORARY", "temporary source failure", retryable=True)
        return {"result_refs": {"content": "private://content/recovered"}}

    path = tmp_path / "failed.sqlite"
    first, connection = _runner(path, (node,))
    org, actor = "14d90c9e-d08f-4e32-8625-21394136e9c7", "822a96c8-04e5-4a50-b857-e653c58c86d0"
    failed = first.run(org_id=org, actor_id=actor, graph_key="content", input_refs={},
                       idempotency_key="start-failed", trace_id="trace")
    assert failed["status"] == "failed"
    connection.close()

    restored, connection = _runner(path, (node,))
    resumed = restored.resume(org_id=org, actor_id=actor, run_id=failed["id"],
                              idempotency_key="resume-failed", trace_id="trace")
    assert resumed["status"] == "succeeded"
    assert [attempt.attempt_no for attempt in restored.attempts[failed["id"]]] == [1, 2]
    assert [attempt.status for attempt in restored.attempts[failed["id"]]] == ["failed", "succeeded"]
    assert [node.status for node in restored.nodes] == ["failed", "succeeded"]
    assert len(calls) == 2
    connection.close()


def test_sqlite_persistence_rejects_raw_node_content_before_checkpoint(tmp_path):
    marker = "private-source-body-must-not-be-persisted"

    def node(state):
        return {"raw_content": marker}

    runner, connection = _runner(tmp_path / "sensitive.sqlite", (node,))
    org, actor = "14d90c9e-d08f-4e32-8625-21394136e9c7", "822a96c8-04e5-4a50-b857-e653c58c86d0"
    result = runner.run(org_id=org, actor_id=actor, graph_key="content", input_refs={},
                        idempotency_key="sensitive-output", trace_id="trace")
    assert result["status"] == "failed"
    checkpoint_rows = connection.execute(
        "SELECT state_json FROM graph_checkpoints WHERE org_id=? AND run_id=?",
        (org, result["id"]),
    ).fetchall()
    assert checkpoint_rows
    assert marker not in " ".join(row[0] for row in checkpoint_rows)
    assert all("raw_content" not in checkpoint.state for checkpoint in runner.checkpointer.list(
        org_id=org, run_id=result["id"],
    ))
    connection.close()


class _SimulatedProcessCrash(BaseException):
    pass


def test_recovery_requires_expired_lease_and_restarts_from_interrupted_node(tmp_path):
    calls = []
    now = [datetime(2026, 11, 3, tzinfo=timezone.utc)]

    def node(state):
        calls.append(True)
        if len(calls) == 1:
            raise _SimulatedProcessCrash()
        return {"result_refs": {"content": "private://content/recovered"}}

    path = tmp_path / "crash.sqlite"
    first, connection = _runner(path, (node,), clock=lambda: now[0], lease_seconds=20)
    org, actor = "14d90c9e-d08f-4e32-8625-21394136e9c7", "822a96c8-04e5-4a50-b857-e653c58c86d0"
    with pytest.raises(_SimulatedProcessCrash):
        first.run(org_id=org, actor_id=actor, graph_key="content", input_refs={},
                  idempotency_key="start-crash", trace_id="trace")
    run_id = next(iter(first.runs))
    connection.close()

    restored, connection = _runner(path, (node,), clock=lambda: now[0], lease_seconds=20)
    with pytest.raises(GraphError) as error:
        restored.resume(org_id=org, actor_id=actor, run_id=run_id, idempotency_key="resume-too-soon", trace_id="trace")
    assert error.value.code == "GRAPH_RECOVERY_REQUIRED"
    with pytest.raises(GraphError) as error:
        restored.recover(org_id=org, actor_id=actor, run_id=run_id)
    assert error.value.code == "LEASE_CONFLICT"

    now[0] += timedelta(seconds=21)
    recovered = restored.recover(org_id=org, actor_id=actor, run_id=run_id)
    assert recovered["status"] == "paused"
    resumed = restored.resume(org_id=org, actor_id=actor, run_id=run_id,
                              idempotency_key="resume-after-recover", trace_id="trace")
    assert resumed["status"] == "succeeded"
    assert len(calls) == 2
    assert [attempt.status for attempt in restored.attempts[run_id]] == ["failed", "succeeded"]
    assert [node.status for node in restored.nodes] == ["succeeded"]
    connection.close()


def test_production_runner_requires_postgres_dependencies():
    registry = GraphRegistry()
    registry.register(GraphDefinition("content", 1, nodes=(lambda state: {},)))
    with pytest.raises(ValueError, match="PostgreSQL"):
        GraphRunner(registry, production=True)
