"""Durable GraphRunner metadata stores; checkpoint payloads remain in Checkpointer."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime
import json
import sqlite3
from threading import RLock
from typing import Any, Mapping, Protocol

from .state import StateViolation


class GraphPersistence(Protocol):
    backend: str

    def create_run(self, run: Mapping[str, Any], *, initial_attempt: Mapping[str, Any] | None = None) -> tuple[dict[str, Any] | None, bool]: ...
    def get_run(self, *, org_id: str, run_id: str) -> dict[str, Any] | None: ...
    def find_run_by_idempotency(self, *, org_id: str, idempotency_key: str) -> dict[str, Any] | None: ...
    def update_run(self, run: Mapping[str, Any]) -> None: ...
    def append_attempt(self, org_id: str, attempt: Mapping[str, Any]) -> None: ...
    def update_attempt(self, org_id: str, attempt: Mapping[str, Any]) -> None: ...
    def list_attempts(self, *, org_id: str, run_id: str) -> tuple[dict[str, Any], ...]: ...
    def append_node(self, org_id: str, node: Mapping[str, Any]) -> None: ...
    def list_nodes(self, *, org_id: str, run_id: str) -> tuple[dict[str, Any], ...]: ...
    def begin_resume(self, *, org_id: str, key: str, run_id: str, request_hash: str) -> tuple[dict[str, Any], bool]: ...
    def complete_resume(self, *, org_id: str, key: str, request_hash: str, result: Mapping[str, Any]) -> None: ...
    def get_resume(self, *, org_id: str, key: str) -> dict[str, Any] | None: ...
    def claim_lease(self, *, org_id: str, run_id: str, worker_id: str, now: str, expires_at: str) -> bool: ...
    def get_lease(self, *, org_id: str, run_id: str) -> dict[str, str] | None: ...
    def renew_lease(self, *, org_id: str, run_id: str, worker_id: str, now: str, expires_at: str) -> bool: ...
    def release_lease(self, *, org_id: str, run_id: str, worker_id: str) -> bool: ...


def _copy(value: Mapping[str, Any]) -> dict[str, Any]:
    return deepcopy(dict(value))


class InMemoryGraphPersistence:
    backend = "memory"

    def __init__(self) -> None:
        self.runs: dict[tuple[str, str], dict[str, Any]] = {}
        self.run_commands: dict[tuple[str, str], str] = {}
        self.attempts: dict[tuple[str, str, int], dict[str, Any]] = {}
        self.nodes: dict[tuple[str, str], list[dict[str, Any]]] = {}
        self.resumes: dict[tuple[str, str], dict[str, Any]] = {}
        self.leases: dict[tuple[str, str], dict[str, str]] = {}
        self._lock = RLock()

    def create_run(self, run: Mapping[str, Any], *, initial_attempt: Mapping[str, Any] | None = None) -> tuple[dict[str, Any] | None, bool]:
        org, run_id = str(run["org_id"]), str(run["id"])
        key = (org, str(run["idempotency_key"]))
        identity = (org, run_id)
        with self._lock:
            prior_id = self.run_commands.get(key)
            if prior_id is not None:
                return _copy(self.runs[(org, prior_id)]), False
            if identity in self.runs:
                raise StateViolation("GraphRun identity already exists")
            self.runs[identity] = _copy(run)
            self.run_commands[key] = run_id
            if initial_attempt is not None:
                attempt_key = (org, run_id, int(initial_attempt["attempt_no"]))
                self.attempts[attempt_key] = _copy(initial_attempt)
            return None, True

    def get_run(self, *, org_id: str, run_id: str) -> dict[str, Any] | None:
        with self._lock:
            value = self.runs.get((str(org_id), str(run_id)))
            return _copy(value) if value is not None else None

    def find_run_by_idempotency(self, *, org_id: str, idempotency_key: str) -> dict[str, Any] | None:
        with self._lock:
            run_id = self.run_commands.get((str(org_id), str(idempotency_key)))
            value = self.runs.get((str(org_id), run_id)) if run_id is not None else None
            return _copy(value) if value is not None else None

    def update_run(self, run: Mapping[str, Any]) -> None:
        identity = (str(run["org_id"]), str(run["id"]))
        with self._lock:
            if identity not in self.runs:
                raise StateViolation("GraphRun does not exist")
            self.runs[identity] = _copy(run)

    def append_attempt(self, org_id: str, attempt: Mapping[str, Any]) -> None:
        key = (str(org_id), str(attempt["run_id"]), int(attempt["attempt_no"]))
        with self._lock:
            if key in self.attempts:
                raise StateViolation("GraphAttempt already exists")
            self.attempts[key] = _copy(attempt)

    def update_attempt(self, org_id: str, attempt: Mapping[str, Any]) -> None:
        key = (str(org_id), str(attempt["run_id"]), int(attempt["attempt_no"]))
        with self._lock:
            if key not in self.attempts:
                raise StateViolation("GraphAttempt does not exist")
            self.attempts[key] = _copy(attempt)

    def list_attempts(self, *, org_id: str, run_id: str) -> tuple[dict[str, Any], ...]:
        with self._lock:
            return tuple(_copy(value) for key, value in sorted(self.attempts.items()) if key[:2] == (str(org_id), str(run_id)))

    def append_node(self, org_id: str, node: Mapping[str, Any]) -> None:
        identity = (str(org_id), str(node["run_id"]))
        with self._lock:
            rows = self.nodes.setdefault(identity, [])
            if any(value["id"] == node["id"] for value in rows):
                raise StateViolation("NodeExecution already exists")
            rows.append(_copy(node))

    def list_nodes(self, *, org_id: str, run_id: str) -> tuple[dict[str, Any], ...]:
        with self._lock:
            return tuple(_copy(value) for value in self.nodes.get((str(org_id), str(run_id)), ()))

    def begin_resume(self, *, org_id: str, key: str, run_id: str, request_hash: str) -> tuple[dict[str, Any], bool]:
        identity = (str(org_id), key)
        with self._lock:
            value = self.resumes.get(identity)
            if value is not None:
                return _copy(value), False
            value = {"org_id": str(org_id), "idempotency_key": key, "run_id": str(run_id),
                     "request_hash": request_hash, "status": "running", "result": None}
            self.resumes[identity] = value
            return _copy(value), True

    def complete_resume(self, *, org_id: str, key: str, request_hash: str, result: Mapping[str, Any]) -> None:
        identity = (str(org_id), key)
        with self._lock:
            value = self.resumes.get(identity)
            if value is None or value["request_hash"] != request_hash:
                raise StateViolation("resume command is missing or changed")
            value["status"], value["result"] = "completed", _copy(result)

    def get_resume(self, *, org_id: str, key: str) -> dict[str, Any] | None:
        with self._lock:
            value = self.resumes.get((str(org_id), key))
            return _copy(value) if value is not None else None

    def claim_lease(self, *, org_id: str, run_id: str, worker_id: str, now: str, expires_at: str) -> bool:
        identity = (str(org_id), str(run_id))
        with self._lock:
            prior = self.leases.get(identity)
            if prior and prior["expires_at"] > now and prior["worker_id"] != worker_id:
                return False
            self.leases[identity] = {"worker_id": worker_id, "expires_at": expires_at}
            return True

    def get_lease(self, *, org_id: str, run_id: str) -> dict[str, str] | None:
        with self._lock:
            value = self.leases.get((str(org_id), str(run_id)))
            return dict(value) if value is not None else None

    def renew_lease(self, *, org_id: str, run_id: str, worker_id: str, now: str, expires_at: str) -> bool:
        identity = (str(org_id), str(run_id))
        with self._lock:
            value = self.leases.get(identity)
            if value is None or value["worker_id"] != worker_id or value["expires_at"] <= now:
                return False
            value["expires_at"] = expires_at
            return True

    def release_lease(self, *, org_id: str, run_id: str, worker_id: str) -> bool:
        identity = (str(org_id), str(run_id))
        with self._lock:
            value = self.leases.get(identity)
            if value is None or value["worker_id"] != worker_id:
                return False
            del self.leases[identity]
            return True


class _DBGraphPersistence:
    backend = "db"

    def __init__(self, connection: Any, *, postgres: bool, initialize: bool = True) -> None:
        if connection is None:
            raise TypeError("a database connection is required")
        if postgres and not callable(getattr(connection, "cursor", None)):
            raise TypeError("a DB-API PostgreSQL connection is required")
        if not postgres and not callable(getattr(connection, "execute", None)):
            raise TypeError("a SQLite connection is required")
        self.connection, self.postgres = connection, postgres
        self.backend = "postgres" if postgres else "sqlite"
        self._ph = "%s" if postgres else "?"
        self._json_ph = "%s::jsonb" if postgres else "?"
        if initialize:
            self._initialize()

    def _execute(self, sql: str, params: tuple[Any, ...] = ()) -> Any:
        cursor = None
        try:
            if self.postgres:
                cursor = self.connection.cursor()
                cursor.execute(sql, params)
                return cursor
            return self.connection.execute(sql, params)
        except Exception:
            self.connection.rollback()
            if self.postgres and cursor is not None:
                close = getattr(cursor, "close", None)
                if callable(close):
                    close()
            raise

    @staticmethod
    def _value(row: Any, key: str, index: int) -> Any:
        return row[key] if isinstance(row, Mapping) else row[index]

    def _finish(self, cursor: Any, *, commit: bool) -> None:
        if commit:
            try:
                self.connection.commit()
            except Exception:
                self.connection.rollback()
                if self.postgres:
                    close = getattr(cursor, "close", None)
                    if callable(close):
                        close()
                raise
        if self.postgres:
            close = getattr(cursor, "close", None)
            if callable(close):
                close()

    def _rollback(self, cursor: Any) -> None:
        self.connection.rollback()
        if self.postgres:
            close = getattr(cursor, "close", None)
            if callable(close):
                close()

    def _initialize(self) -> None:
        if self.postgres:
            migration_table = "CREATE TABLE IF NOT EXISTS graph_runner_schema_migrations (version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP)"
            statements = (
                "CREATE TABLE IF NOT EXISTS graph_runner_runs (org_id UUID NOT NULL, run_id UUID NOT NULL, idempotency_key TEXT NOT NULL, input_hash TEXT NOT NULL, record_json JSONB NOT NULL, PRIMARY KEY(org_id,run_id), UNIQUE(org_id,idempotency_key))",
                "CREATE TABLE IF NOT EXISTS graph_runner_attempts (org_id UUID NOT NULL, run_id UUID NOT NULL, attempt_no INTEGER NOT NULL, record_json JSONB NOT NULL, PRIMARY KEY(org_id,run_id,attempt_no))",
                "CREATE TABLE IF NOT EXISTS graph_runner_nodes (org_id UUID NOT NULL, run_id UUID NOT NULL, execution_id UUID NOT NULL, sequence INTEGER NOT NULL, record_json JSONB NOT NULL, PRIMARY KEY(org_id,run_id,execution_id))",
                "CREATE TABLE IF NOT EXISTS graph_runner_resumes (org_id UUID NOT NULL, idempotency_key TEXT NOT NULL, run_id UUID NOT NULL, request_hash TEXT NOT NULL, status TEXT NOT NULL, result_json JSONB, PRIMARY KEY(org_id,idempotency_key))",
                "CREATE TABLE IF NOT EXISTS graph_runner_leases (org_id UUID NOT NULL, run_id UUID NOT NULL, worker_id TEXT NOT NULL, expires_at TIMESTAMPTZ NOT NULL, PRIMARY KEY(org_id,run_id))",
            )
        else:
            migration_table = "CREATE TABLE IF NOT EXISTS graph_runner_schema_migrations (version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
            statements = (
                "CREATE TABLE IF NOT EXISTS graph_runner_runs (org_id TEXT NOT NULL, run_id TEXT NOT NULL, idempotency_key TEXT NOT NULL, input_hash TEXT NOT NULL, record_json TEXT NOT NULL, PRIMARY KEY(org_id,run_id), UNIQUE(org_id,idempotency_key))",
                "CREATE TABLE IF NOT EXISTS graph_runner_attempts (org_id TEXT NOT NULL, run_id TEXT NOT NULL, attempt_no INTEGER NOT NULL, record_json TEXT NOT NULL, PRIMARY KEY(org_id,run_id,attempt_no))",
                "CREATE TABLE IF NOT EXISTS graph_runner_nodes (org_id TEXT NOT NULL, run_id TEXT NOT NULL, execution_id TEXT NOT NULL, sequence INTEGER NOT NULL, record_json TEXT NOT NULL, PRIMARY KEY(org_id,run_id,execution_id))",
                "CREATE TABLE IF NOT EXISTS graph_runner_resumes (org_id TEXT NOT NULL, idempotency_key TEXT NOT NULL, run_id TEXT NOT NULL, request_hash TEXT NOT NULL, status TEXT NOT NULL, result_json TEXT, PRIMARY KEY(org_id,idempotency_key))",
                "CREATE TABLE IF NOT EXISTS graph_runner_leases (org_id TEXT NOT NULL, run_id TEXT NOT NULL, worker_id TEXT NOT NULL, expires_at TEXT NOT NULL, PRIMARY KEY(org_id,run_id))",
            )
        cursor = self._execute(migration_table)
        self._finish(cursor, commit=False)
        cursor = self._execute("SELECT version FROM graph_runner_schema_migrations ORDER BY version DESC LIMIT 1")
        row = cursor.fetchone()
        self._finish(cursor, commit=False)
        version = 0 if row is None else int(self._value(row, "version", 0))
        if version > 1:
            raise StateViolation(f"unsupported graph persistence schema version: {version}")
        if version < 1:
            for statement in statements:
                cursor = self._execute(statement)
                self._finish(cursor, commit=False)
            cursor = self._execute(
                f"INSERT INTO graph_runner_schema_migrations(version,name) VALUES({self._ph},{self._ph}) ON CONFLICT(version) DO NOTHING",
                (1, "graph-runner-persistence-v1"),
            )
            self._finish(cursor, commit=False)
        self.connection.commit()

    def _load(self, value: Any) -> dict[str, Any]:
        if isinstance(value, str):
            value = json.loads(value)
        return deepcopy(dict(value))

    def _dump(self, value: Mapping[str, Any]) -> str:
        return json.dumps(dict(value), ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)

    def _timestamp(self, value: str) -> Any:
        if not self.postgres:
            return value
        return datetime.fromisoformat(value.replace("Z", "+00:00"))

    def create_run(self, run: Mapping[str, Any], *, initial_attempt: Mapping[str, Any] | None = None) -> tuple[dict[str, Any] | None, bool]:
        sql = f"INSERT INTO graph_runner_runs(org_id,run_id,idempotency_key,input_hash,record_json) VALUES({self._ph},{self._ph},{self._ph},{self._ph},{self._json_ph}) ON CONFLICT(org_id,idempotency_key) DO NOTHING"
        cursor = self._execute(sql, (run["org_id"], run["id"], run["idempotency_key"], run["input_hash"], self._dump(run)))
        inserted = cursor.rowcount == 1
        try:
            if inserted and initial_attempt is not None:
                attempt_sql = f"INSERT INTO graph_runner_attempts(org_id,run_id,attempt_no,record_json) VALUES({self._ph},{self._ph},{self._ph},{self._json_ph})"
                attempt_cursor = self._execute(attempt_sql, (run["org_id"], initial_attempt["run_id"], initial_attempt["attempt_no"], self._dump(initial_attempt)))
                self._finish(attempt_cursor, commit=False)
            self._finish(cursor, commit=True)
        except Exception:
            if self.postgres:
                close = getattr(cursor, "close", None)
                if callable(close):
                    close()
            raise
        if inserted:
            return None, True
        existing = self.find_run_by_idempotency(org_id=str(run["org_id"]), idempotency_key=str(run["idempotency_key"]))
        if existing is None:
            raise StateViolation("GraphRun identity conflicts with another run")
        return existing, False

    def _get_run(self, sql: str, params: tuple[Any, ...]) -> dict[str, Any] | None:
        cursor = self._execute(sql, params)
        row = cursor.fetchone()
        self._finish(cursor, commit=True)
        return None if row is None else self._load(self._value(row, "record_json", 0))

    def get_run(self, *, org_id: str, run_id: str) -> dict[str, Any] | None:
        return self._get_run(f"SELECT record_json FROM graph_runner_runs WHERE org_id={self._ph} AND run_id={self._ph}", (str(org_id), str(run_id)))

    def find_run_by_idempotency(self, *, org_id: str, idempotency_key: str) -> dict[str, Any] | None:
        return self._get_run(f"SELECT record_json FROM graph_runner_runs WHERE org_id={self._ph} AND idempotency_key={self._ph}", (str(org_id), idempotency_key))

    def update_run(self, run: Mapping[str, Any]) -> None:
        sql = f"UPDATE graph_runner_runs SET record_json={self._json_ph}, input_hash={self._ph} WHERE org_id={self._ph} AND run_id={self._ph}"
        cursor = self._execute(sql, (self._dump(run), run["input_hash"], run["org_id"], run["id"]))
        updated = cursor.rowcount == 1
        self._finish(cursor, commit=True)
        if not updated:
            raise StateViolation("GraphRun does not exist")

    def append_attempt(self, org_id: str, attempt: Mapping[str, Any]) -> None:
        sql = f"INSERT INTO graph_runner_attempts(org_id,run_id,attempt_no,record_json) VALUES({self._ph},{self._ph},{self._ph},{self._json_ph})"
        cursor = self._execute(sql, (org_id, attempt["run_id"], attempt["attempt_no"], self._dump(attempt)))
        self._finish(cursor, commit=True)

    def update_attempt(self, org_id: str, attempt: Mapping[str, Any]) -> None:
        sql = f"UPDATE graph_runner_attempts SET record_json={self._json_ph} WHERE org_id={self._ph} AND run_id={self._ph} AND attempt_no={self._ph}"
        cursor = self._execute(sql, (self._dump(attempt), org_id, attempt["run_id"], attempt["attempt_no"]))
        updated = cursor.rowcount == 1
        self._finish(cursor, commit=True)
        if not updated:
            raise StateViolation("GraphAttempt does not exist")

    def list_attempts(self, *, org_id: str, run_id: str) -> tuple[dict[str, Any], ...]:
        sql = f"SELECT record_json FROM graph_runner_attempts WHERE org_id={self._ph} AND run_id={self._ph} ORDER BY attempt_no"
        cursor = self._execute(sql, (str(org_id), str(run_id)))
        rows = cursor.fetchall()
        result = tuple(self._load(self._value(row, "record_json", 0)) for row in rows)
        self._finish(cursor, commit=True)
        return result

    def append_node(self, org_id: str, node: Mapping[str, Any]) -> None:
        sql = f"INSERT INTO graph_runner_nodes(org_id,run_id,execution_id,sequence,record_json) VALUES({self._ph},{self._ph},{self._ph},{self._ph},{self._json_ph})"
        cursor = self._execute(sql, (org_id, node["run_id"], node["id"], node["sequence"], self._dump(node)))
        self._finish(cursor, commit=True)

    def list_nodes(self, *, org_id: str, run_id: str) -> tuple[dict[str, Any], ...]:
        sql = f"SELECT record_json FROM graph_runner_nodes WHERE org_id={self._ph} AND run_id={self._ph} ORDER BY sequence,execution_id"
        cursor = self._execute(sql, (str(org_id), str(run_id)))
        rows = cursor.fetchall()
        result = tuple(self._load(self._value(row, "record_json", 0)) for row in rows)
        self._finish(cursor, commit=True)
        return result

    def begin_resume(self, *, org_id: str, key: str, run_id: str, request_hash: str) -> tuple[dict[str, Any], bool]:
        sql = f"INSERT INTO graph_runner_resumes(org_id,idempotency_key,run_id,request_hash,status,result_json) VALUES({self._ph},{self._ph},{self._ph},{self._ph},'running',NULL) ON CONFLICT(org_id,idempotency_key) DO NOTHING"
        cursor = self._execute(sql, (org_id, key, run_id, request_hash))
        inserted = cursor.rowcount == 1
        self._finish(cursor, commit=True)
        if inserted:
            return ({"org_id": org_id, "idempotency_key": key, "run_id": run_id,
                     "request_hash": request_hash, "status": "running", "result": None}, True)
        sql = f"SELECT run_id,request_hash,status,result_json FROM graph_runner_resumes WHERE org_id={self._ph} AND idempotency_key={self._ph}"
        cursor = self._execute(sql, (org_id, key))
        row = cursor.fetchone()
        self._finish(cursor, commit=True)
        if row is None:
            raise StateViolation("resume command disappeared")
        result = self._value(row, "result_json", 3)
        if result is not None:
            result = self._load(result)
        return ({"org_id": org_id, "idempotency_key": key, "run_id": str(self._value(row, "run_id", 0)),
                 "request_hash": str(self._value(row, "request_hash", 1)),
                 "status": str(self._value(row, "status", 2)), "result": result}, False)

    def complete_resume(self, *, org_id: str, key: str, request_hash: str, result: Mapping[str, Any]) -> None:
        sql = f"UPDATE graph_runner_resumes SET status='completed',result_json={self._json_ph} WHERE org_id={self._ph} AND idempotency_key={self._ph} AND request_hash={self._ph} AND status='running'"
        cursor = self._execute(sql, (self._dump(result), org_id, key, request_hash))
        updated = cursor.rowcount == 1
        self._finish(cursor, commit=True)
        if not updated:
            raise StateViolation("resume command is missing, changed, or already completed")

    def get_resume(self, *, org_id: str, key: str) -> dict[str, Any] | None:
        sql = f"SELECT run_id,request_hash,status,result_json FROM graph_runner_resumes WHERE org_id={self._ph} AND idempotency_key={self._ph}"
        cursor = self._execute(sql, (org_id, key))
        row = cursor.fetchone()
        self._finish(cursor, commit=True)
        if row is None:
            return None
        result = self._value(row, "result_json", 3)
        if result is not None:
            result = self._load(result)
        return {"org_id": org_id, "idempotency_key": key, "run_id": str(self._value(row, "run_id", 0)),
                "request_hash": str(self._value(row, "request_hash", 1)),
                "status": str(self._value(row, "status", 2)), "result": result}

    def claim_lease(self, *, org_id: str, run_id: str, worker_id: str, now: str, expires_at: str) -> bool:
        sql = f"INSERT INTO graph_runner_leases(org_id,run_id,worker_id,expires_at) VALUES({self._ph},{self._ph},{self._ph},{self._ph}) ON CONFLICT(org_id,run_id) DO UPDATE SET worker_id=excluded.worker_id,expires_at=excluded.expires_at WHERE graph_runner_leases.expires_at <= {self._ph} OR graph_runner_leases.worker_id={self._ph}"
        cursor = self._execute(sql, (org_id, run_id, worker_id, self._timestamp(expires_at), self._timestamp(now), worker_id))
        claimed = cursor.rowcount == 1
        self._finish(cursor, commit=True)
        return claimed

    def get_lease(self, *, org_id: str, run_id: str) -> dict[str, str] | None:
        sql = f"SELECT worker_id,expires_at FROM graph_runner_leases WHERE org_id={self._ph} AND run_id={self._ph}"
        cursor = self._execute(sql, (org_id, run_id))
        row = cursor.fetchone()
        self._finish(cursor, commit=True)
        if row is None:
            return None
        expires = self._value(row, "expires_at", 1)
        return {"worker_id": str(self._value(row, "worker_id", 0)),
                "expires_at": expires.isoformat(timespec="microseconds").replace("+00:00", "Z") if hasattr(expires, "isoformat") else str(expires)}

    def renew_lease(self, *, org_id: str, run_id: str, worker_id: str, now: str, expires_at: str) -> bool:
        sql = f"UPDATE graph_runner_leases SET expires_at={self._ph} WHERE org_id={self._ph} AND run_id={self._ph} AND worker_id={self._ph} AND expires_at>{self._ph}"
        cursor = self._execute(sql, (self._timestamp(expires_at), org_id, run_id, worker_id, self._timestamp(now)))
        renewed = cursor.rowcount == 1
        self._finish(cursor, commit=True)
        return renewed

    def release_lease(self, *, org_id: str, run_id: str, worker_id: str) -> bool:
        sql = f"DELETE FROM graph_runner_leases WHERE org_id={self._ph} AND run_id={self._ph} AND worker_id={self._ph}"
        cursor = self._execute(sql, (org_id, run_id, worker_id))
        released = cursor.rowcount == 1
        self._finish(cursor, commit=True)
        return released


class SQLiteGraphPersistence(_DBGraphPersistence):
    """SQLite persistence for local development and restart tests."""

    def __init__(self, connection: sqlite3.Connection, *, initialize: bool = True) -> None:
        super().__init__(connection, postgres=False, initialize=initialize)


class PostgresGraphPersistence(_DBGraphPersistence):
    """PostgreSQL persistence for production GraphRunner metadata."""

    def __init__(self, connection: Any, *, initialize: bool = True) -> None:
        super().__init__(connection, postgres=True, initialize=initialize)


__all__ = ["GraphPersistence", "InMemoryGraphPersistence", "PostgresGraphPersistence", "SQLiteGraphPersistence"]
