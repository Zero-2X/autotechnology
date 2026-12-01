from __future__ import annotations

import sqlite3
from uuid import uuid4

import pytest

from orchestration import (
    ContentGraphPorts, GraphError, GraphRegistry, GraphRunner, HumanTaskService,
    SQLiteCheckpointer, SQLiteGraphPersistence, SQLiteHumanTaskStore, build_content_graph,
)


def _port(name):
    def call(**kwargs):
        return {"refs": {name: f"private://{name}/1"}}
    return call


def _build_runner(graph_connection, task_service, quality_port):
    registry = GraphRegistry()
    ports = ContentGraphPorts(
        _port("brief"), _port("canonical"), quality_port,
        _port("approval"), _port("export"), _port("fake"),
        human_tasks=task_service,
    )
    build_content_graph(registry=registry, ports=ports)
    return GraphRunner(
        registry, checkpointer=SQLiteCheckpointer(graph_connection),
        persistence=SQLiteGraphPersistence(graph_connection),
        human_task_authorizer=task_service.authorize_resume,
    )


def test_sqlite_restart_human_evidence_handoff_resolves_and_resumes(tmp_path):
    qa_calls = []

    def quality_port(**kwargs):
        state = kwargs["state"]
        qa_calls.append(state.get("result_refs", {}).copy())
        evidence_refs = state.get("evidence_refs", [])
        evidence = evidence_refs[-1] if evidence_refs else None
        if evidence:
            return {"refs": {"qa_report": "private://qa/report/1", "evidence": evidence}, "qa_passed": True}
        return {"refs": {"qa_report": "private://qa/report/1"}, "qa_passed": None}

    org, run_actor, reviewer = (str(uuid4()) for _ in range(3))
    task_path, graph_path = tmp_path / "tasks.sqlite", tmp_path / "graphs.sqlite"
    task_connection = sqlite3.connect(task_path)
    first_service = HumanTaskService(store=SQLiteHumanTaskStore(task_connection))
    graph_connection = sqlite3.connect(graph_path)
    first_runner = _build_runner(graph_connection, first_service, quality_port)
    waiting = first_runner.run(
        org_id=org, actor_id=run_actor, graph_key="content_pipeline",
        input_refs={"signal": "ref://signal/1"}, idempotency_key="content-1", trace_id="trace",
    )
    assert waiting["status"] == "waiting"
    assert waiting["human_interrupt_ref"].startswith("human://task/")
    task_id = waiting["human_interrupt_ref"].removeprefix("human://task/")
    task_connection.close()
    graph_connection.close()

    task_connection = sqlite3.connect(task_path)
    restored_service = HumanTaskService(store=SQLiteHumanTaskStore(task_connection))
    graph_connection = sqlite3.connect(graph_path)
    restored_runner = _build_runner(graph_connection, restored_service, quality_port)
    task = restored_service.get(org_id=org, task_id=task_id)
    assert task.task_type == "evidence_required"
    assert task.status == "waiting"
    with pytest.raises(GraphError) as error:
        restored_runner.resume(org_id=org, actor_id=reviewer, run_id=waiting["id"],
                               idempotency_key="bypass", trace_id="trace",
                               decision={"evidence": "evidence://source/1"},
                               context={"human_task_id": task_id})
    assert error.value.code == "FORBIDDEN"

    restored_service.claim(org_id=org, task_id=task_id, actor_id=reviewer)
    resolved = restored_service.resolve(org_id=org, task_id=task_id, actor_id=reviewer,
                                        result_refs={"evidence": "evidence://source/1"})
    assert resolved.status == "resolved"
    result = restored_service.resume_run(runner=restored_runner, org_id=org, actor_id=reviewer,
                                         task_id=task_id, idempotency_key="resume-evidence",
                                         trace_id="trace")
    assert result["status"] == "succeeded"
    assert result["state"]["result_refs"]["evidence"] == "evidence://source/1"
    assert result["state"]["evidence_refs"] == ["evidence://source/1"]
    assert len(qa_calls) == 2
    duplicate = restored_service.resume_run(runner=restored_runner, org_id=org, actor_id=reviewer,
                                            task_id=task_id, idempotency_key="resume-evidence",
                                            trace_id="retry")
    assert duplicate["id"] == result["id"]
    assert len(qa_calls) == 2
    task_connection.close()
    graph_connection.close()


def test_human_resolution_does_not_override_a_quality_failure():
    org, run_actor, reviewer = (str(uuid4()) for _ in range(3))
    service = HumanTaskService()

    def quality_port(**kwargs):
        return {"refs": {"qa_report": "private://qa/report/blocked"}, "qa_passed": False}

    registry = GraphRegistry()
    ports = ContentGraphPorts(_port("brief"), _port("canonical"), quality_port,
                              _port("approval"), _port("export"), _port("fake"), human_tasks=service)
    build_content_graph(registry=registry, ports=ports)
    runner = GraphRunner(registry, human_task_authorizer=service.authorize_resume)
    waiting = runner.run(org_id=org, actor_id=run_actor, graph_key="content_pipeline",
                         input_refs={"signal": "ref://signal/1"}, idempotency_key="review-1", trace_id="trace")
    assert waiting["status"] == "waiting"
    task_id = waiting["human_interrupt_ref"].removeprefix("human://task/")
    service.claim(org_id=org, task_id=task_id, actor_id=reviewer)
    service.resolve(org_id=org, task_id=task_id, actor_id=reviewer,
                    result_refs={"artifact": "artifact://variant/updated"})
    result = service.resume_run(runner=runner, org_id=org, actor_id=reviewer, task_id=task_id,
                                idempotency_key="resume-review", trace_id="trace")
    assert result["status"] == "failed"
    assert result["error_ref"].startswith("error://QUALITY_REVIEW_STILL_BLOCKED/")
