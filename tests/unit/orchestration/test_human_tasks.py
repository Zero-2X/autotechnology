from datetime import datetime, timedelta, timezone
import sqlite3
from uuid import uuid4

import pytest

from orchestration import GraphError, HumanTaskService, SQLiteHumanTaskStore
from orchestration.routers import route_quality


def _stamp(value):
    return value.isoformat(timespec="microseconds").replace("+00:00", "Z")


def test_sqlite_human_task_restart_idempotency_and_tenant_scope(tmp_path):
    path = tmp_path / "human.sqlite"
    org, other_org, run_id = str(uuid4()), str(uuid4()), str(uuid4())
    connection = sqlite3.connect(path)
    first = HumanTaskService(store=SQLiteHumanTaskStore(connection))
    task = first.interrupt(org_id=org, run_id=run_id, task_type="evidence_required",
                           input_refs={"qa_report": "private://qa/report/1"},
                           idempotency_key="quality:run-1")
    connection.close()

    connection = sqlite3.connect(path)
    restored = HumanTaskService(store=SQLiteHumanTaskStore(connection))
    duplicate = restored.interrupt(org_id=org, run_id=run_id, task_type="evidence_required",
                                   input_refs={"qa_report": "private://qa/report/1"},
                                   idempotency_key="quality:run-1")
    assert duplicate.id == task.id
    assert duplicate.status == "waiting"
    with pytest.raises(GraphError) as error:
        restored.interrupt(org_id=org, run_id=run_id, task_type="evidence_required",
                           input_refs={"qa_report": "private://qa/report/2"},
                           idempotency_key="quality:run-1")
    assert error.value.code == "IDEMPOTENCY_KEY_REUSED"
    with pytest.raises(GraphError) as error:
        restored.get(org_id=other_org, task_id=task.id)
    assert error.value.code == "HUMAN_TASK_NOT_FOUND"
    assert connection.execute("SELECT version FROM graph_human_task_schema_migrations").fetchall() == [(1,)]
    connection.close()


def test_human_task_claim_resolve_owner_and_expiry_guards():
    now = [datetime(2026, 11, 3, tzinfo=timezone.utc)]
    service = HumanTaskService(clock=lambda: now[0])
    org, run_id, first_actor, other_actor = (str(uuid4()) for _ in range(4))
    task = service.interrupt(org_id=org, run_id=run_id, task_type="human_review",
                             input_refs={"report": "private://qa/report/1"},
                             expires_at=_stamp(now[0] + timedelta(seconds=30)),
                             idempotency_key="review:run-1")
    claimed = service.claim(org_id=org, task_id=task.id, actor_id=first_actor)
    assert claimed.status == "claimed"
    with pytest.raises(GraphError):
        service.claim(org_id=org, task_id=task.id, actor_id=other_actor)
    with pytest.raises(GraphError):
        service.resolve(org_id=org, task_id=task.id, actor_id=other_actor,
                        result_refs={"decision": "policy://review/approved"})
    resolved = service.resolve(org_id=org, task_id=task.id, actor_id=first_actor,
                               result_refs={"evidence": "evidence://source/1"})
    assert resolved.status == "resolved"
    with pytest.raises(GraphError):
        service.resolve(org_id=org, task_id=task.id, actor_id=first_actor,
                        result_refs={"evidence": "evidence://source/2"})

    expiring = service.interrupt(org_id=org, run_id=run_id, task_type="evidence_required",
                                 input_refs={"report": "private://qa/report/2"},
                                 expires_at=_stamp(now[0] + timedelta(seconds=5)),
                                 idempotency_key="evidence:run-1")
    now[0] += timedelta(seconds=6)
    with pytest.raises(GraphError) as error:
        service.claim(org_id=org, task_id=expiring.id, actor_id=first_actor)
    assert error.value.code == "HUMAN_TASK_EXPIRED"


def test_quality_router_requires_an_explicit_boolean_or_missing_value():
    assert route_quality({"qa_passed": True}) == "approved"
    assert route_quality({"qa_passed": False}) == "human_review"
    assert route_quality({"qa_passed": None}) == "needs_evidence"
    with pytest.raises(GraphError) as error:
        route_quality({"qa_passed": "yes"})
    assert error.value.code == "QUALITY_RESULT_INVALID"


def test_task_references_reject_sensitive_fields():
    service = HumanTaskService()
    with pytest.raises(GraphError) as error:
        service.interrupt(org_id=str(uuid4()), run_id=str(uuid4()), task_type="human_review",
                          input_refs={"prompt": "private://prompt/1"})
    assert error.value.code == "SENSITIVE_STATE_REJECTED"
