"""Persistent, tenant-scoped human handoff tasks for graph runs."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
import sqlite3
from threading import RLock
from typing import Any, Mapping, Protocol
from uuid import UUID, uuid4

from .errors import GraphError, GraphInterrupt
from .routers import route_quality

_REFERENCE_PREFIXES = (
    "private://", "ref://", "artifact://", "evidence://", "policy://", "human://",
    "task://", "object://", "error://", "resume://",
)
_SENSITIVE_KEYS = {"token", "secret", "password", "body", "prompt", "raw_content", "raw_output", "pii", "binary"}


def _stamp(value: datetime | None = None) -> str:
    value = value or datetime.now(timezone.utc)
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("clock must be timezone-aware")
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _uid(value: Any, field: str) -> str:
    try:
        return str(value if isinstance(value, UUID) else UUID(str(value)))
    except (TypeError, ValueError, AttributeError) as exc:
        raise GraphError("TENANT_CONTEXT_INVALID", f"{field} must be a UUID") from exc


def _text(value: Any, field: str, *, limit: int = 200) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise GraphError("HUMAN_TASK_INPUT_INVALID", f"{field} must be non-empty bounded text")
    return value.strip()


def _refs(refs: Mapping[str, str], *, field: str) -> dict[str, str]:
    if not isinstance(refs, Mapping):
        raise GraphError("REFERENCE_MAP_INVALID", f"{field} must be a reference map")
    if len(refs) > 500:
        raise GraphError("REFERENCE_MAP_INVALID", f"{field} contains too many references")
    validated: dict[str, str] = {}
    for key, value in refs.items():
        if not isinstance(key, str) or not key.strip() or len(key) > 128:
            raise GraphError("REFERENCE_MAP_INVALID", f"{field} keys must be bounded text")
        if key.lower() in _SENSITIVE_KEYS:
            raise GraphError("SENSITIVE_STATE_REJECTED", f"{field} contains a sensitive field")
        if not isinstance(value, str) or not value.startswith(_REFERENCE_PREFIXES) or len(value) > 2048:
            raise GraphError("REFERENCE_MAP_INVALID", f"{field}.{key} must be an opaque reference")
        validated[key] = value
    if len(json.dumps(validated, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) > 64 * 1024:
        raise GraphError("REFERENCE_MAP_INVALID", f"{field} exceeds the bounded task size")
    return validated


def _expires_at(value: str | None) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise GraphError("HUMAN_TASK_INPUT_INVALID", "expires_at must be an ISO timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise GraphError("HUMAN_TASK_INPUT_INVALID", "expires_at must be an ISO timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise GraphError("HUMAN_TASK_INPUT_INVALID", "expires_at must include a timezone")
    return _stamp(parsed)


def _digest(value: Mapping[str, Any]) -> str:
    encoded = json.dumps(dict(value), ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(encoded.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class HumanTask:
    id: str
    org_id: str
    run_id: str
    task_type: str
    status: str
    input_refs: dict[str, str]
    assigned_to: str | None = None
    result_refs: dict[str, str] | None = None
    expires_at: str | None = None
    idempotency_key: str = ""
    request_hash: str = ""
    created_at: str = ""
    updated_at: str = ""

    def as_contract(self) -> dict[str, Any]:
        return {"id": self.id, "org_id": self.org_id, "run_id": self.run_id,
                "task_type": self.task_type, "status": self.status,
                "input_refs": deepcopy(self.input_refs), "assigned_to": self.assigned_to,
                "result_refs": deepcopy(self.result_refs), "expires_at": self.expires_at,
                "idempotency_key": self.idempotency_key, "request_hash": self.request_hash,
                "created_at": self.created_at, "updated_at": self.updated_at}

    @classmethod
    def from_contract(cls, value: Mapping[str, Any]) -> "HumanTask":
        return cls(id=str(value["id"]), org_id=str(value["org_id"]), run_id=str(value["run_id"]),
                   task_type=str(value["task_type"]), status=str(value["status"]),
                   input_refs=dict(value.get("input_refs") or {}), assigned_to=value.get("assigned_to"),
                   result_refs=dict(value["result_refs"]) if value.get("result_refs") is not None else None,
                   expires_at=value.get("expires_at"), idempotency_key=str(value["idempotency_key"]),
                   request_hash=str(value["request_hash"]), created_at=str(value["created_at"]),
                   updated_at=str(value["updated_at"]))


class HumanTaskStore(Protocol):
    backend: str

    def create(self, task: Mapping[str, Any]) -> tuple[dict[str, Any], bool]: ...
    def get(self, *, org_id: str, task_id: str) -> dict[str, Any] | None: ...
    def transition(self, *, org_id: str, task_id: str, expected_status: str,
                   now: str, task: Mapping[str, Any]) -> bool: ...


class InMemoryHumanTaskStore:
    backend = "memory"

    def __init__(self) -> None:
        self.tasks: dict[tuple[str, str], dict[str, Any]] = {}
        self.commands: dict[tuple[str, str], str] = {}
        self._lock = RLock()

    def create(self, task: Mapping[str, Any]) -> tuple[dict[str, Any], bool]:
        identity = (str(task["org_id"]), str(task["id"]))
        command = (str(task["org_id"]), str(task["idempotency_key"]))
        with self._lock:
            prior_id = self.commands.get(command)
            if prior_id is not None:
                return deepcopy(self.tasks[(command[0], prior_id)]), False
            if identity in self.tasks:
                raise GraphError("HUMAN_TASK_CONFLICT", "task identity already exists")
            self.tasks[identity] = deepcopy(dict(task))
            self.commands[command] = identity[1]
            return deepcopy(self.tasks[identity]), True

    def get(self, *, org_id: str, task_id: str) -> dict[str, Any] | None:
        with self._lock:
            task = self.tasks.get((str(org_id), str(task_id)))
            return deepcopy(task) if task is not None else None

    def transition(self, *, org_id: str, task_id: str, expected_status: str,
                   now: str, task: Mapping[str, Any]) -> bool:
        identity = (str(org_id), str(task_id))
        with self._lock:
            current = self.tasks.get(identity)
            if (current is None or current["status"] != expected_status
                    or (current.get("expires_at") is not None and current["expires_at"] <= now)):
                return False
            self.tasks[identity] = deepcopy(dict(task))
            return True


class _DBHumanTaskStore:
    backend = "db"

    def __init__(self, connection: Any, *, postgres: bool, initialize: bool = True) -> None:
        if connection is None:
            raise TypeError("database connection is required")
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
            self._close(cursor)
            raise

    def _close(self, cursor: Any) -> None:
        if self.postgres:
            close = getattr(cursor, "close", None)
            if callable(close):
                close()

    def _finish(self, cursor: Any) -> None:
        try:
            self.connection.commit()
        except Exception:
            self.connection.rollback()
            self._close(cursor)
            raise
        self._close(cursor)

    def _value(self, row: Any, key: str, index: int) -> Any:
        return row[key] if isinstance(row, Mapping) else row[index]

    def _initialize(self) -> None:
        if self.postgres:
            statements = (
                "CREATE TABLE IF NOT EXISTS graph_human_tasks (org_id UUID NOT NULL, task_id UUID NOT NULL, run_id UUID NOT NULL, idempotency_key TEXT NOT NULL, request_hash TEXT NOT NULL, status TEXT NOT NULL, expires_at TIMESTAMPTZ, record_json JSONB NOT NULL, PRIMARY KEY(org_id,task_id), UNIQUE(org_id,idempotency_key))",
                "CREATE INDEX IF NOT EXISTS graph_human_tasks_run_idx ON graph_human_tasks(org_id,run_id,status)",
            )
            migration = "CREATE TABLE IF NOT EXISTS graph_human_task_schema_migrations (version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        else:
            statements = (
                "CREATE TABLE IF NOT EXISTS graph_human_tasks (org_id TEXT NOT NULL, task_id TEXT NOT NULL, run_id TEXT NOT NULL, idempotency_key TEXT NOT NULL, request_hash TEXT NOT NULL, status TEXT NOT NULL, expires_at TEXT, record_json TEXT NOT NULL, PRIMARY KEY(org_id,task_id), UNIQUE(org_id,idempotency_key))",
                "CREATE INDEX IF NOT EXISTS graph_human_tasks_run_idx ON graph_human_tasks(org_id,run_id,status)",
            )
            migration = "CREATE TABLE IF NOT EXISTS graph_human_task_schema_migrations (version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        cursor = self._execute(migration)
        self._close(cursor)
        cursor = self._execute("SELECT version FROM graph_human_task_schema_migrations ORDER BY version DESC LIMIT 1")
        row = cursor.fetchone()
        self._close(cursor)
        version = 0 if row is None else int(self._value(row, "version", 0))
        if version > 1:
            self.connection.rollback()
            raise GraphError("HUMAN_TASK_SCHEMA_UNSUPPORTED", f"unsupported human task schema version: {version}")
        if version < 1:
            for statement in statements:
                cursor = self._execute(statement)
                self._close(cursor)
            cursor = self._execute(
                f"INSERT INTO graph_human_task_schema_migrations(version,name) VALUES({self._ph},{self._ph}) ON CONFLICT(version) DO NOTHING",
                (1, "graph-human-task-v1"),
            )
            self._close(cursor)
        try:
            self.connection.commit()
        except Exception:
            self.connection.rollback()
            raise

    def _dump(self, task: Mapping[str, Any]) -> str:
        return json.dumps(dict(task), ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)

    @staticmethod
    def _load(value: Any) -> dict[str, Any]:
        if isinstance(value, str):
            value = json.loads(value)
        return deepcopy(dict(value))

    def _timestamp(self, value: str | None) -> Any:
        if value is None or not self.postgres:
            return value
        return datetime.fromisoformat(value.replace("Z", "+00:00"))

    def create(self, task: Mapping[str, Any]) -> tuple[dict[str, Any], bool]:
        sql = f"INSERT INTO graph_human_tasks(org_id,task_id,run_id,idempotency_key,request_hash,status,expires_at,record_json) VALUES({self._ph},{self._ph},{self._ph},{self._ph},{self._ph},{self._ph},{self._ph},{self._json_ph}) ON CONFLICT(org_id,idempotency_key) DO NOTHING"
        params = (task["org_id"], task["id"], task["run_id"], task["idempotency_key"],
                  task["request_hash"], task["status"], self._timestamp(task.get("expires_at")), self._dump(task))
        cursor = self._execute(sql, params)
        created = cursor.rowcount == 1
        self._finish(cursor)
        if created:
            return deepcopy(dict(task)), True
        cursor = self._execute(
            f"SELECT record_json FROM graph_human_tasks WHERE org_id={self._ph} AND idempotency_key={self._ph}",
            (task["org_id"], task["idempotency_key"]),
        )
        row = cursor.fetchone()
        self._finish(cursor)
        if row is None:
            raise GraphError("HUMAN_TASK_CONFLICT", "task identity conflicts with another task")
        return self._load(self._value(row, "record_json", 0)), False

    def get(self, *, org_id: str, task_id: str) -> dict[str, Any] | None:
        cursor = self._execute(
            f"SELECT record_json FROM graph_human_tasks WHERE org_id={self._ph} AND task_id={self._ph}",
            (org_id, task_id),
        )
        row = cursor.fetchone()
        self._finish(cursor)
        return None if row is None else self._load(self._value(row, "record_json", 0))

    def transition(self, *, org_id: str, task_id: str, expected_status: str,
                   now: str, task: Mapping[str, Any]) -> bool:
        sql = f"UPDATE graph_human_tasks SET status={self._ph}, expires_at={self._ph}, record_json={self._json_ph} WHERE org_id={self._ph} AND task_id={self._ph} AND status={self._ph} AND (expires_at IS NULL OR expires_at>{self._ph})"
        cursor = self._execute(sql, (task["status"], self._timestamp(task.get("expires_at")), self._dump(task),
                                     org_id, task_id, expected_status, self._timestamp(now)))
        changed = cursor.rowcount == 1
        self._finish(cursor)
        return changed


class SQLiteHumanTaskStore(_DBHumanTaskStore):
    """SQLite store for development, restart tests and single-node installs."""

    def __init__(self, connection: sqlite3.Connection, *, initialize: bool = True) -> None:
        super().__init__(connection, postgres=False, initialize=initialize)


class PostgresHumanTaskStore(_DBHumanTaskStore):
    """PostgreSQL DB-API store for production human handoff tasks."""

    def __init__(self, connection: Any, *, initialize: bool = True) -> None:
        super().__init__(connection, postgres=True, initialize=initialize)


class HumanTaskService:
    def __init__(self, *, store: HumanTaskStore | None = None, clock: Any | None = None) -> None:
        self.store = store or InMemoryHumanTaskStore()
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self.audit: list[dict[str, Any]] = []

    def interrupt(self, *, org_id: str, run_id: str, task_type: str,
                  input_refs: Mapping[str, str], expires_at: str | None = None,
                  idempotency_key: str | None = None) -> HumanTask:
        tenant, identity = _uid(org_id, "org_id"), _uid(run_id, "run_id")
        kind = _text(task_type, "task_type", limit=100)
        refs = _refs(input_refs, field="input_refs")
        expiry = _expires_at(expires_at)
        command_key = _text(idempotency_key or str(uuid4()), "idempotency_key")
        request_hash = _digest({"org_id": tenant, "run_id": identity, "task_type": kind,
                                "input_refs": refs, "expires_at": expiry})
        now = _stamp(self._clock())
        task = HumanTask(str(uuid4()), tenant, identity, kind, "waiting", refs,
                         expires_at=expiry, idempotency_key=command_key,
                         request_hash=request_hash, created_at=now, updated_at=now)
        contract, created = self.store.create(task.as_contract())
        if contract["request_hash"] != request_hash:
            raise GraphError("IDEMPOTENCY_KEY_REUSED", "human task command differs from prior request")
        result = self._validated_task(contract)
        if self._is_expired(result):
            raise GraphError("HUMAN_TASK_EXPIRED", "human task has expired")
        if created:
            self.audit.append({"event_type": "human_task.created", "task_id": result.id,
                               "org_id": result.org_id, "run_id": result.run_id})
        return result

    def get(self, *, org_id: str, task_id: str) -> HumanTask:
        task = self.store.get(org_id=_uid(org_id, "org_id"), task_id=_uid(task_id, "task_id"))
        if task is None:
            raise GraphError("HUMAN_TASK_NOT_FOUND", "human task is not available in organization")
        return self._validated_task(task)

    @staticmethod
    def _validated_task(contract: Mapping[str, Any]) -> HumanTask:
        try:
            task = HumanTask.from_contract(contract)
            if task.status not in {"waiting", "claimed", "resolved"}:
                raise ValueError("invalid task status")
            _refs(task.input_refs, field="input_refs")
            if task.result_refs is not None:
                _refs(task.result_refs, field="result_refs")
            if task.assigned_to is not None:
                _uid(task.assigned_to, "assigned_to")
            if task.expires_at is not None:
                _expires_at(task.expires_at)
            return task
        except (KeyError, TypeError, ValueError) as exc:
            raise GraphError("HUMAN_TASK_RECORD_INVALID", "stored human task failed validation") from exc

    def claim(self, *, org_id: str, task_id: str, actor_id: str) -> HumanTask:
        task = self.get(org_id=org_id, task_id=task_id)
        actor = _uid(actor_id, "actor_id")
        if task.status != "waiting":
            raise GraphError("HUMAN_TASK_STATE_INVALID", "task is not waiting")
        self._ensure_not_expired(task)
        updated = HumanTask(**(task.__dict__ | {"status": "claimed", "assigned_to": actor,
                                                "updated_at": _stamp(self._clock())}))
        if not self.store.transition(org_id=task.org_id, task_id=task.id, expected_status="waiting",
                                     now=_stamp(self._clock()), task=updated.as_contract()):
            raise GraphError("HUMAN_TASK_CONFLICT", "task was claimed or expired by another worker")
        self.audit.append({"event_type": "human_task.claimed", "task_id": task.id, "actor_id": actor})
        return updated

    def resolve(self, *, org_id: str, task_id: str, actor_id: str,
                result_refs: Mapping[str, str]) -> HumanTask:
        task = self.get(org_id=org_id, task_id=task_id)
        actor = _uid(actor_id, "actor_id")
        if task.status not in {"claimed", "waiting"} or task.assigned_to not in {None, actor}:
            raise GraphError("HUMAN_TASK_STATE_INVALID", "task cannot be resolved by actor")
        self._ensure_not_expired(task)
        refs = _refs(result_refs, field="result_refs")
        updated = HumanTask(**(task.__dict__ | {"status": "resolved", "assigned_to": task.assigned_to or actor,
                                                "result_refs": refs, "updated_at": _stamp(self._clock())}))
        if not self.store.transition(org_id=task.org_id, task_id=task.id, expected_status=task.status,
                                     now=_stamp(self._clock()), task=updated.as_contract()):
            raise GraphError("HUMAN_TASK_CONFLICT", "task changed or expired before resolution")
        self.audit.append({"event_type": "human_task.resolved", "task_id": task.id, "actor_id": actor})
        return updated

    def quality_handoff(self, *, org_id: str, run_id: str, qa_passed: bool | None,
                        input_refs: Mapping[str, str], idempotency_key: str,
                        expires_at: str | None = None) -> dict[str, str]:
        route = route_quality({"qa_passed": qa_passed})
        if route == "approved":
            return {}
        if not input_refs:
            raise GraphError("QUALITY_CONTEXT_MISSING", "quality handoff requires at least one report or artifact reference")
        task_type = "evidence_required" if route == "needs_evidence" else "human_review"
        task = self.interrupt(org_id=org_id, run_id=run_id, task_type=task_type,
                              input_refs=input_refs, expires_at=expires_at,
                              idempotency_key=idempotency_key)
        if task.status == "resolved":
            return dict(task.result_refs or {})
        label = "additional evidence" if task_type == "evidence_required" else "human review"
        raise GraphInterrupt(f"human://task/{task.id}", f"{label} required")

    def resume_run(self, *, runner: Any, org_id: str, actor_id: str, task_id: str,
                   idempotency_key: str, trace_id: str, context: Mapping[str, Any] | None = None) -> dict[str, Any]:
        task = self.get(org_id=org_id, task_id=task_id)
        actor = _uid(actor_id, "actor_id")
        if task.status != "resolved" or task.result_refs is None:
            raise GraphError("HUMAN_TASK_UNRESOLVED", "resolve the human task before resuming the graph")
        if task.assigned_to != actor:
            raise GraphError("FORBIDDEN", "only the assigned actor may resume this task")
        resume_context = dict(context or {})
        resume_context["human_task_id"] = task.id
        return runner.resume(org_id=task.org_id, actor_id=actor, run_id=task.run_id,
                             idempotency_key=idempotency_key, trace_id=trace_id,
                             decision=task.result_refs, context=resume_context)

    def authorize_resume(self, *, org_id: str, run_id: str, actor_id: str,
                         task_id: str, decision: Mapping[str, Any]) -> bool:
        try:
            task = self.get(org_id=org_id, task_id=task_id)
        except GraphError as exc:
            if exc.code == "HUMAN_TASK_NOT_FOUND":
                return False
            raise
        return (task.run_id == str(run_id) and task.status == "resolved"
                and task.assigned_to == str(actor_id) and task.result_refs == dict(decision))

    def _ensure_not_expired(self, task: HumanTask) -> None:
        if self._is_expired(task):
            raise GraphError("HUMAN_TASK_EXPIRED", "human task has expired")

    def _is_expired(self, task: HumanTask) -> bool:
        if task.expires_at is None:
            return False
        expires = datetime.fromisoformat(task.expires_at.replace("Z", "+00:00"))
        now = datetime.fromisoformat(_stamp(self._clock()).replace("Z", "+00:00"))
        return expires <= now


def require_human(*, interrupt_ref: str, message: str = "human approval required") -> None:
    raise GraphInterrupt(interrupt_ref, message)


__all__ = [
    "HumanTask", "HumanTaskService", "HumanTaskStore", "InMemoryHumanTaskStore",
    "PostgresHumanTaskStore", "SQLiteHumanTaskStore", "require_human",
]
