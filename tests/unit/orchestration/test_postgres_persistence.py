from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from orchestration.persistence import PostgresGraphPersistence


class _Cursor:
    def __init__(self, connection):
        self.connection = connection
        self.rows = []
        self.rowcount = -1

    def execute(self, sql, params=()):
        sql = " ".join(sql.split()).lower()
        self.rows = []
        self.rowcount = -1
        if sql.startswith("create table"):
            return
        if sql.startswith("select version from graph_runner_schema_migrations"):
            self.rows = [(max(self.connection.migrations),)] if self.connection.migrations else []
            return
        if sql.startswith("insert into graph_runner_schema_migrations"):
            version, _name = params
            self.connection.migrations.add(version)
            self.rowcount = 1
            return
        if sql.startswith("insert into graph_runner_runs"):
            org, run_id, key, input_hash, record = params
            if (org, key) in self.connection.run_commands or (org, run_id) in self.connection.runs:
                self.rowcount = 0
                return
            self.connection.runs[(org, run_id)] = {
                "idempotency_key": key, "input_hash": input_hash,
                "record_json": json.loads(record),
            }
            self.connection.run_commands[(org, key)] = run_id
            self.rowcount = 1
            return
        if sql.startswith("select record_json from graph_runner_runs"):
            org, key_or_run = params
            run_id = key_or_run if "and run_id=" in sql else self.connection.run_commands.get((org, key_or_run))
            row = self.connection.runs.get((org, run_id)) if run_id is not None else None
            self.rows = [(row["record_json"],)] if row else []
            return
        if sql.startswith("update graph_runner_runs"):
            record, input_hash, org, run_id = params
            row = self.connection.runs.get((org, run_id))
            if row:
                row["record_json"], row["input_hash"] = json.loads(record), input_hash
                self.rowcount = 1
            else:
                self.rowcount = 0
            return
        if sql.startswith("insert into graph_runner_attempts"):
            org, run_id, attempt_no, record = params
            key = (org, run_id, attempt_no)
            if key in self.connection.attempts:
                raise RuntimeError("duplicate attempt")
            self.connection.attempts[key] = json.loads(record)
            self.rowcount = 1
            return
        if sql.startswith("update graph_runner_attempts"):
            record, org, run_id, attempt_no = params
            key = (org, run_id, attempt_no)
            if key in self.connection.attempts:
                self.connection.attempts[key] = json.loads(record)
                self.rowcount = 1
            else:
                self.rowcount = 0
            return
        if sql.startswith("select record_json from graph_runner_attempts"):
            org, run_id = params
            values = [value for key, value in sorted(self.connection.attempts.items()) if key[:2] == (org, run_id)]
            self.rows = [(value,) for value in values]
            return
        if sql.startswith("insert into graph_runner_nodes"):
            org, run_id, execution_id, sequence, record = params
            key = (org, run_id, execution_id)
            if key in self.connection.nodes:
                raise RuntimeError("duplicate node execution")
            self.connection.nodes[key] = (sequence, json.loads(record))
            self.rowcount = 1
            return
        if sql.startswith("select record_json from graph_runner_nodes"):
            org, run_id = params
            values = sorted((value for key, value in self.connection.nodes.items() if key[:2] == (org, run_id)), key=lambda item: item[0])
            self.rows = [(value,) for _, value in values]
            return
        if sql.startswith("insert into graph_runner_resumes"):
            org, key, run_id, request_hash = params
            identity = (org, key)
            if identity in self.connection.resumes:
                self.rowcount = 0
                return
            self.connection.resumes[identity] = {
                "run_id": run_id, "request_hash": request_hash,
                "status": "running", "result_json": None,
            }
            self.rowcount = 1
            return
        if sql.startswith("select run_id,request_hash,status,result_json from graph_runner_resumes"):
            org, key = params
            row = self.connection.resumes.get((org, key))
            self.rows = [(row["run_id"], row["request_hash"], row["status"], row["result_json"])] if row else []
            return
        if sql.startswith("update graph_runner_resumes"):
            result, org, key, request_hash = params
            row = self.connection.resumes.get((org, key))
            if row and row["request_hash"] == request_hash and row["status"] == "running":
                row["status"], row["result_json"] = "completed", json.loads(result)
                self.rowcount = 1
            else:
                self.rowcount = 0
            return
        if sql.startswith("insert into graph_runner_leases"):
            org, run_id, worker, expires, now, same_worker = params
            key = (org, run_id)
            prior = self.connection.leases.get(key)
            if prior and prior["expires_at"] > now and prior["worker_id"] != same_worker:
                self.rowcount = 0
                return
            self.connection.leases[key] = {"worker_id": worker, "expires_at": expires}
            self.rowcount = 1
            return
        if sql.startswith("select worker_id,expires_at from graph_runner_leases"):
            org, run_id = params
            row = self.connection.leases.get((org, run_id))
            self.rows = [(row["worker_id"], row["expires_at"])] if row else []
            return
        if sql.startswith("update graph_runner_leases"):
            expires, org, run_id, worker, now = params
            row = self.connection.leases.get((org, run_id))
            if row and row["worker_id"] == worker and row["expires_at"] > now:
                row["expires_at"] = expires
                self.rowcount = 1
            else:
                self.rowcount = 0
            return
        if sql.startswith("delete from graph_runner_leases"):
            org, run_id, worker = params
            row = self.connection.leases.get((org, run_id))
            if row and row["worker_id"] == worker:
                del self.connection.leases[(org, run_id)]
                self.rowcount = 1
            else:
                self.rowcount = 0
            return
        raise AssertionError(f"unexpected SQL: {sql}")

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return list(self.rows)

    def close(self):
        pass


class _Connection:
    def __init__(self):
        self.runs = {}
        self.run_commands = {}
        self.attempts = {}
        self.nodes = {}
        self.resumes = {}
        self.leases = {}
        self.migrations = set()
        self.commits = 0
        self.rollbacks = 0

    def cursor(self):
        return _Cursor(self)

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1


def _run():
    return {
        "id": "2eb80e3d-4778-40d6-b682-85a76bf98d3a",
        "org_id": "3d86a255-b2c6-41d4-9c49-16dc5473df92",
        "actor_id": "e1a563c8-c260-46a2-8bd7-c31a861dc8ee",
        "workflow_key": "content", "workflow_version": 1, "status": "running",
        "input_hash": "a" * 64, "trace_id": "trace", "idempotency_key": "start-1",
        "current_node": None, "result_refs": {}, "error_ref": None,
        "human_interrupt_ref": None, "created_at": "2026-11-03T00:00:00.000000Z",
        "updated_at": "2026-11-03T00:00:00.000000Z",
    }


def test_postgres_persistence_contract_and_transaction_edges():
    connection = _Connection()
    store = PostgresGraphPersistence(connection)
    assert connection.migrations == {1}
    run = _run()
    assert store.create_run(run) == (None, True)
    prior, created = store.create_run(run)
    assert created is False and prior["id"] == run["id"]
    assert store.find_run_by_idempotency(org_id=run["org_id"], idempotency_key="start-1")["id"] == run["id"]

    attempt = {"id": "attempt-1", "run_id": run["id"], "attempt_no": 1, "status": "running",
               "started_at": run["created_at"], "finished_at": None, "error_code": None}
    store.append_attempt(run["org_id"], attempt)
    completed = {**attempt, "status": "succeeded", "finished_at": run["updated_at"]}
    store.update_attempt(run["org_id"], completed)
    assert store.list_attempts(org_id=run["org_id"], run_id=run["id"])[0]["status"] == "succeeded"

    node = {"id": "node-1", "run_id": run["id"], "node": "writer", "sequence": 1,
            "status": "succeeded", "input_hash": "b" * 64, "output_hash": "c" * 64,
            "error_code": None, "started_at": run["created_at"], "finished_at": run["updated_at"]}
    store.append_node(run["org_id"], node)
    assert store.list_nodes(org_id=run["org_id"], run_id=run["id"]) == (node,)
    with pytest.raises(RuntimeError, match="duplicate node"):
        store.append_node(run["org_id"], node)
    assert connection.rollbacks == 1

    resume, created = store.begin_resume(org_id=run["org_id"], key="resume-1", run_id=run["id"], request_hash="d" * 64)
    assert created and resume["status"] == "running"
    prior, created = store.begin_resume(org_id=run["org_id"], key="resume-1", run_id=run["id"], request_hash="d" * 64)
    assert not created and prior["status"] == "running"
    store.complete_resume(org_id=run["org_id"], key="resume-1", request_hash="d" * 64, result={"status": "succeeded"})
    assert store.get_resume(org_id=run["org_id"], key="resume-1")["result"] == {"status": "succeeded"}

    now = datetime(2026, 11, 3, tzinfo=timezone.utc)
    stamp = lambda value: value.isoformat(timespec="microseconds").replace("+00:00", "Z")
    assert store.claim_lease(org_id=run["org_id"], run_id=run["id"], worker_id="worker-a",
                             now=stamp(now), expires_at=stamp(now.replace(minute=1)))
    assert not store.claim_lease(org_id=run["org_id"], run_id=run["id"], worker_id="worker-b",
                                 now=stamp(now), expires_at=stamp(now.replace(minute=1)))
    assert store.renew_lease(org_id=run["org_id"], run_id=run["id"], worker_id="worker-a",
                             now=stamp(now), expires_at=stamp(now.replace(minute=2)))
    assert store.release_lease(org_id=run["org_id"], run_id=run["id"], worker_id="worker-a")
