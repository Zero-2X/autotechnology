from __future__ import annotations

import json
from datetime import datetime
from uuid import uuid4

import pytest

from orchestration import GraphError, HumanTaskService, PostgresHumanTaskStore


class _Cursor:
    def __init__(self, connection):
        self.connection = connection
        self.rows = []
        self.rowcount = -1

    def execute(self, sql, params=()):
        sql = " ".join(sql.split()).lower()
        self.rows = []
        self.rowcount = -1
        if sql.startswith("create table") or sql.startswith("create index"):
            return
        if sql.startswith("select version from graph_human_task_schema_migrations"):
            self.rows = [(max(self.connection.migrations),)] if self.connection.migrations else []
            return
        if sql.startswith("insert into graph_human_task_schema_migrations"):
            version, _name = params
            self.connection.migrations.add(version)
            self.rowcount = 1
            return
        if sql.startswith("insert into graph_human_tasks"):
            org, task_id, run_id, key, request_hash, status, expires, record = params
            if (org, key) in self.connection.commands:
                return
            self.connection.tasks[(org, task_id)] = {
                "idempotency_key": key, "request_hash": request_hash,
                "status": status, "expires_at": expires, "record_json": json.loads(record),
            }
            self.connection.commands[(org, key)] = task_id
            self.rowcount = 1
            return
        if sql.startswith("select record_json from graph_human_tasks"):
            org, identity = params
            if "and idempotency_key=" in sql:
                task_id = self.connection.commands.get((org, identity))
            else:
                task_id = identity
            row = self.connection.tasks.get((org, task_id)) if task_id else None
            self.rows = [(row["record_json"],)] if row else []
            return
        if sql.startswith("update graph_human_tasks"):
            status, expires, record, org, task_id, expected, now = params
            row = self.connection.tasks.get((org, task_id))
            if row and row["status"] == expected and (row["expires_at"] is None or row["expires_at"] > now):
                row["status"], row["expires_at"], row["record_json"] = status, expires, json.loads(record)
                self.rowcount = 1
            else:
                self.rowcount = 0
            return
        raise AssertionError(f"unexpected SQL: {sql}")

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def close(self):
        pass


class _Connection:
    def __init__(self):
        self.tasks = {}
        self.commands = {}
        self.migrations = set()
        self.commits = 0
        self.rollbacks = 0

    def cursor(self):
        return _Cursor(self)

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1


def test_postgres_human_task_adapter_migration_idempotency_and_transitions():
    connection = _Connection()
    service = HumanTaskService(store=PostgresHumanTaskStore(connection))
    org, run_id, actor = (str(uuid4()) for _ in range(3))
    task = service.interrupt(org_id=org, run_id=run_id, task_type="evidence_required",
                             input_refs={"report": "private://qa/report/1"},
                             idempotency_key="evidence-1")
    duplicate = service.interrupt(org_id=org, run_id=run_id, task_type="evidence_required",
                                  input_refs={"report": "private://qa/report/1"},
                                  idempotency_key="evidence-1")
    assert duplicate.id == task.id
    assert connection.migrations == {1}
    assert service.claim(org_id=org, task_id=task.id, actor_id=actor).status == "claimed"
    assert service.resolve(org_id=org, task_id=task.id, actor_id=actor,
                           result_refs={"evidence": "evidence://source/1"}).status == "resolved"
    assert connection.commits >= 5

    with pytest.raises(GraphError) as error:
        service.interrupt(org_id=org, run_id=run_id, task_type="evidence_required",
                          input_refs={"report": "private://qa/report/2"},
                          idempotency_key="evidence-1")
    assert error.value.code == "IDEMPOTENCY_KEY_REUSED"
