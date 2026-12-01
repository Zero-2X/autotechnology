"""Tenant-scoped editorial columns and localized draft series."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import re
import sqlite3
from threading import RLock
from typing import Any, Mapping
from uuid import UUID, uuid4


# Existing drafts may embed their Chinese platform name in the identifier.
_DRAFT_ID = re.compile(r"^[A-Za-z0-9:_\u4e00-\u9fff-]{1,128}$")
_LOCALES = frozenset({"zh-CN", "en-US"})
_COLUMN_STATUSES = frozenset({"active", "archived"})
_SERIES_STATUSES = frozenset({"planned", "active", "paused", "completed", "archived"})


class EditorialSeriesError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _hash(value: Any) -> str:
    return hashlib.sha256(_json(value).encode("utf-8")).hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _uuid(value: object, name: str) -> str:
    try:
        return str(UUID(str(value)))
    except (TypeError, ValueError) as exc:
        raise EditorialSeriesError("EDITORIAL_INPUT_INVALID", f"{name} must be a UUID") from exc


def _text(value: object, name: str, limit: int, *, required: bool = True) -> str:
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise EditorialSeriesError("EDITORIAL_INPUT_INVALID", f"{name} must be text")
    result = value.strip()
    if (required and not result) or len(result) > limit:
        raise EditorialSeriesError("EDITORIAL_INPUT_INVALID", f"{name} is empty or too long")
    return result


def _initialize(connection: sqlite3.Connection) -> None:
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS studio_editorial_columns ("
        "org_id TEXT NOT NULL, id TEXT NOT NULL, name TEXT NOT NULL, name_key TEXT NOT NULL, description TEXT NOT NULL, "
        "status TEXT NOT NULL, revision INTEGER NOT NULL, created_by TEXT NOT NULL, created_at TEXT NOT NULL, "
        "updated_by TEXT NOT NULL, updated_at TEXT NOT NULL, PRIMARY KEY(org_id,id), UNIQUE(org_id,name_key), "
        "CHECK(status IN ('active','archived')), CHECK(revision>0))"
    )
    connection.execute(
        "CREATE TABLE IF NOT EXISTS studio_editorial_series ("
        "org_id TEXT NOT NULL, id TEXT NOT NULL, column_id TEXT NOT NULL, title TEXT NOT NULL, title_key TEXT NOT NULL, "
        "description TEXT NOT NULL, audience TEXT NOT NULL, planned_episodes INTEGER NOT NULL, target_locales TEXT NOT NULL, "
        "status TEXT NOT NULL, revision INTEGER NOT NULL, created_by TEXT NOT NULL, created_at TEXT NOT NULL, "
        "updated_by TEXT NOT NULL, updated_at TEXT NOT NULL, PRIMARY KEY(org_id,id), UNIQUE(org_id,column_id,title_key), "
        "FOREIGN KEY(org_id,column_id) REFERENCES studio_editorial_columns(org_id,id), "
        "CHECK(status IN ('planned','active','paused','completed','archived')), "
        "CHECK(planned_episodes BETWEEN 1 AND 100), CHECK(revision>0))"
    )
    connection.execute(
        "CREATE TABLE IF NOT EXISTS studio_editorial_episode_slots ("
        "org_id TEXT NOT NULL, series_id TEXT NOT NULL, episode_no INTEGER NOT NULL, locale TEXT NOT NULL, "
        "draft_id TEXT NOT NULL, draft_title TEXT NOT NULL, status TEXT NOT NULL, revision INTEGER NOT NULL, "
        "updated_by TEXT NOT NULL, updated_at TEXT NOT NULL, PRIMARY KEY(org_id,series_id,episode_no,locale), "
        "FOREIGN KEY(org_id,series_id) REFERENCES studio_editorial_series(org_id,id), "
        "CHECK(episode_no BETWEEN 1 AND 100), CHECK(locale IN ('zh-CN','en-US')), "
        "CHECK(status IN ('assigned','removed')), CHECK(revision>0))"
    )
    connection.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS ux_studio_editorial_active_draft_locale "
        "ON studio_editorial_episode_slots(org_id,draft_id,locale) WHERE status='assigned'"
    )
    connection.execute(
        "CREATE TABLE IF NOT EXISTS studio_editorial_episode_events ("
        "id TEXT PRIMARY KEY, org_id TEXT NOT NULL, series_id TEXT NOT NULL, episode_no INTEGER NOT NULL, locale TEXT NOT NULL, "
        "draft_id TEXT NOT NULL, draft_title TEXT NOT NULL, action TEXT NOT NULL, revision INTEGER NOT NULL, "
        "actor_id TEXT NOT NULL, trace_id TEXT NOT NULL, idempotency_key TEXT NOT NULL, occurred_at TEXT NOT NULL)"
    )
    connection.execute(
        "CREATE TABLE IF NOT EXISTS studio_editorial_commands ("
        "org_id TEXT NOT NULL, idempotency_key TEXT NOT NULL, actor_id TEXT NOT NULL, trace_id TEXT NOT NULL, "
        "request_hash TEXT NOT NULL, result_json TEXT NOT NULL, created_at TEXT NOT NULL, "
        "PRIMARY KEY(org_id,idempotency_key), CHECK(length(request_hash)=64))"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS ix_studio_editorial_series_column "
        "ON studio_editorial_series(org_id,column_id,status,title)"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS ix_studio_editorial_episode_events_lookup "
        "ON studio_editorial_episode_events(org_id,series_id,episode_no,locale,revision)"
    )
    for table in ("studio_editorial_episode_events", "studio_editorial_commands"):
        for action in ("UPDATE", "DELETE"):
            connection.execute(
                f"CREATE TRIGGER IF NOT EXISTS {table}_no_{action.lower()} "
                f"BEFORE {action} ON {table} BEGIN "
                f"SELECT RAISE(ABORT, '{table} is append-only'); END"
            )
    connection.commit()


class EditorialSeriesService:
    """Manage reusable content columns and ID-only localized draft links."""

    def __init__(self, *, connection: sqlite3.Connection, transaction_lock: RLock | None = None) -> None:
        self.connection = connection
        self.connection.row_factory = sqlite3.Row
        self._lock = transaction_lock or RLock()
        _initialize(connection)

    @staticmethod
    def _locales(value: object) -> list[str]:
        if not isinstance(value, list) or not value or len(value) > 2 or any(item not in _LOCALES for item in value):
            raise EditorialSeriesError("EDITORIAL_INPUT_INVALID", "target_locales must contain zh-CN and/or en-US")
        if len(set(value)) != len(value):
            raise EditorialSeriesError("EDITORIAL_INPUT_INVALID", "target_locales cannot contain duplicates")
        return [locale for locale in ("zh-CN", "en-US") if locale in value]

    @staticmethod
    def _revision(value: object) -> int:
        if type(value) is not int or not 0 <= value <= 100_000:
            raise EditorialSeriesError("EDITORIAL_INPUT_INVALID", "expected_revision must be a non-negative integer")
        return value

    @staticmethod
    def _episode(value: object) -> int:
        if type(value) is not int or not 1 <= value <= 100:
            raise EditorialSeriesError("EDITORIAL_INPUT_INVALID", "episode_no must be between 1 and 100")
        return value

    @staticmethod
    def _count(value: object) -> int:
        if type(value) is not int or not 1 <= value <= 100:
            raise EditorialSeriesError("EDITORIAL_INPUT_INVALID", "planned_episodes must be between 1 and 100")
        return value

    @staticmethod
    def _tenant_actor(org_id: object, actor_id: object, trace_id: object) -> tuple[str, str, str]:
        tenant = _uuid(org_id, "org_id")
        actor = _uuid(actor_id, "actor_id")
        trace = _text(trace_id, "trace_id", 256)
        return tenant, actor, trace

    @staticmethod
    def _key(value: object) -> str:
        return _text(value, "idempotency_key", 200)

    @staticmethod
    def _name_key(value: str) -> str:
        return " ".join(value.casefold().split())

    def _command(self, *, org: str, actor: str, trace: str, key: str, payload: Mapping[str, Any], operation):
        digest = _hash({"actor_id": actor, **payload})
        with self._lock:
            self.connection.execute("BEGIN IMMEDIATE")
            try:
                prior = self.connection.execute(
                    "SELECT actor_id,request_hash,result_json FROM studio_editorial_commands WHERE org_id=? AND idempotency_key=?",
                    (org, key),
                ).fetchone()
                if prior:
                    if prior["actor_id"] != actor or prior["request_hash"] != digest:
                        raise EditorialSeriesError("IDEMPOTENCY_KEY_REUSED", "idempotency key was used for a different editorial command")
                    result = json.loads(prior["result_json"])
                    self.connection.commit()
                    return result
                result = operation()
                self.connection.execute(
                    "INSERT INTO studio_editorial_commands VALUES(?,?,?,?,?,?,?)",
                    (org, key, actor, trace, digest, _json(result), _now()),
                )
                self.connection.commit()
                return result
            except sqlite3.IntegrityError as exc:
                self.connection.rollback()
                message = str(exc)
                code = "EDITORIAL_NAME_EXISTS" if "name_key" in message or "title_key" in message else "EDITORIAL_CONFLICT"
                raise EditorialSeriesError(code, "名称或稿件关联已被占用") from exc
            except Exception:
                self.connection.rollback()
                raise

    def _column(self, org: str, column_id: str):
        return self.connection.execute(
            "SELECT * FROM studio_editorial_columns WHERE org_id=? AND id=?", (org, column_id),
        ).fetchone()

    def _series(self, org: str, series_id: str):
        return self.connection.execute(
            "SELECT s.*,c.status AS column_status FROM studio_editorial_series s "
            "JOIN studio_editorial_columns c ON c.org_id=s.org_id AND c.id=s.column_id "
            "WHERE s.org_id=? AND s.id=?", (org, series_id),
        ).fetchone()

    @staticmethod
    def _column_projection(row: sqlite3.Row) -> dict[str, Any]:
        return {"id": row["id"], "name": row["name"], "description": row["description"],
                "status": row["status"], "revision": row["revision"], "created_at": row["created_at"],
                "updated_at": row["updated_at"]}

    def _series_projection(self, row: sqlite3.Row) -> dict[str, Any]:
        episodes = self.connection.execute(
            "SELECT episode_no,locale,draft_id,draft_title,revision,updated_at FROM studio_editorial_episode_slots "
            "WHERE org_id=? AND series_id=? AND status='assigned' ORDER BY episode_no,locale",
            (row["org_id"], row["id"]),
        ).fetchall()
        target_locales = json.loads(row["target_locales"])
        planned_slots = row["planned_episodes"] * len(target_locales)
        assignments = [dict(item) for item in episodes]
        return {
            "id": row["id"], "org_id": row["org_id"], "column_id": row["column_id"],
            "title": row["title"], "description": row["description"], "audience": row["audience"],
            "planned_episodes": row["planned_episodes"], "target_locales": target_locales,
            "status": row["status"], "revision": row["revision"], "column_status": row["column_status"],
            "episodes": assignments, "filled_slots": len(assignments), "planned_slots": planned_slots,
            "coverage_percent": round(100 * len(assignments) / planned_slots) if planned_slots else 0,
            "created_at": row["created_at"], "updated_at": row["updated_at"],
        }

    def list_catalog(self, *, org_id: object) -> dict[str, Any]:
        tenant = _uuid(org_id, "org_id")
        with self._lock:
            columns = self.connection.execute(
                "SELECT * FROM studio_editorial_columns WHERE org_id=? ORDER BY status,name_key,id", (tenant,),
            ).fetchall()
            series = self.connection.execute(
                "SELECT s.*,c.status AS column_status FROM studio_editorial_series s "
                "JOIN studio_editorial_columns c ON c.org_id=s.org_id AND c.id=s.column_id "
                "WHERE s.org_id=? ORDER BY c.name_key,s.title_key,s.id", (tenant,),
            ).fetchall()
            return {"columns": [self._column_projection(row) for row in columns],
                    "series": [self._series_projection(row) for row in series]}

    def create_column(self, command: Mapping[str, Any], *, org_id: object, actor_id: object, trace_id: object,
                      idempotency_key: object) -> dict[str, Any]:
        if not isinstance(command, Mapping) or set(command) != {"name", "description"}:
            raise EditorialSeriesError("EDITORIAL_INPUT_INVALID", "column create fields must be name and description")
        org, actor, trace = self._tenant_actor(org_id, actor_id, trace_id)
        key = self._key(idempotency_key)
        name = _text(command["name"], "name", 80)
        description = _text(command["description"], "description", 600, required=False)
        identity, now = str(uuid4()), _now()

        def write():
            self.connection.execute(
                "INSERT INTO studio_editorial_columns VALUES(?,?,?,?,?,'active',1,?,?,?,?)",
                (org, identity, name, self._name_key(name), description, actor, now, actor, now),
            )
            return self._column_projection(self._column(org, identity))

        return self._command(org=org, actor=actor, trace=trace, key=key,
                             payload={"operation": "column.create", "name": name, "description": description}, operation=write)

    def update_column(self, column_id: object, command: Mapping[str, Any], *, org_id: object, actor_id: object,
                      trace_id: object, idempotency_key: object) -> dict[str, Any]:
        allowed = {"name", "description", "status", "expected_revision"}
        if not isinstance(command, Mapping) or set(command) != allowed:
            raise EditorialSeriesError("EDITORIAL_INPUT_INVALID", "column update requires name, description, status and expected_revision")
        org, actor, trace = self._tenant_actor(org_id, actor_id, trace_id)
        identity, key = _uuid(column_id, "column_id"), self._key(idempotency_key)
        name = _text(command["name"], "name", 80)
        description = _text(command["description"], "description", 600, required=False)
        status, expected = command["status"], self._revision(command["expected_revision"])
        if status not in _COLUMN_STATUSES:
            raise EditorialSeriesError("EDITORIAL_INPUT_INVALID", "column status is unsupported")

        def write():
            row = self._column(org, identity)
            if row is None:
                raise EditorialSeriesError("EDITORIAL_NOT_FOUND", "column was not found")
            if row["revision"] != expected:
                raise EditorialSeriesError("EDITORIAL_VERSION_CONFLICT", "column revision changed; reload before saving")
            now = _now()
            self.connection.execute(
                "UPDATE studio_editorial_columns SET name=?,name_key=?,description=?,status=?,revision=revision+1,updated_by=?,updated_at=? "
                "WHERE org_id=? AND id=? AND revision=?",
                (name, self._name_key(name), description, status, actor, now, org, identity, expected),
            )
            return self._column_projection(self._column(org, identity))

        return self._command(org=org, actor=actor, trace=trace, key=key,
                             payload={"operation": "column.update", "column_id": identity, "name": name,
                                      "description": description, "status": status, "expected_revision": expected}, operation=write)

    def create_series(self, command: Mapping[str, Any], *, org_id: object, actor_id: object, trace_id: object,
                      idempotency_key: object) -> dict[str, Any]:
        expected_fields = {"column_id", "title", "description", "audience", "planned_episodes", "target_locales"}
        if not isinstance(command, Mapping) or set(command) != expected_fields:
            raise EditorialSeriesError("EDITORIAL_INPUT_INVALID", "series create fields are incomplete or contain unknown values")
        org, actor, trace = self._tenant_actor(org_id, actor_id, trace_id)
        key, column_id = self._key(idempotency_key), _uuid(command["column_id"], "column_id")
        title = _text(command["title"], "title", 120)
        description = _text(command["description"], "description", 1000, required=False)
        audience = _text(command["audience"], "audience", 240, required=False)
        count, locales = self._count(command["planned_episodes"]), self._locales(command["target_locales"])
        identity, now = str(uuid4()), _now()

        def write():
            column = self._column(org, column_id)
            if column is None:
                raise EditorialSeriesError("EDITORIAL_NOT_FOUND", "column was not found")
            if column["status"] != "active":
                raise EditorialSeriesError("EDITORIAL_COLUMN_ARCHIVED", "archived columns cannot accept new series")
            self.connection.execute(
                "INSERT INTO studio_editorial_series VALUES(?,?,?,?,?,?,?,?,?,'planned',1,?,?,?,?)",
                (org, identity, column_id, title, self._name_key(title), description, audience, count,
                 _json(locales), actor, now, actor, now),
            )
            return self._series_projection(self._series(org, identity))

        return self._command(org=org, actor=actor, trace=trace, key=key,
                             payload={"operation": "series.create", **dict(command), "planned_episodes": count,
                                      "target_locales": locales}, operation=write)

    def update_series(self, series_id: object, command: Mapping[str, Any], *, org_id: object, actor_id: object,
                      trace_id: object, idempotency_key: object) -> dict[str, Any]:
        expected_fields = {"title", "description", "audience", "planned_episodes", "target_locales", "status", "expected_revision"}
        if not isinstance(command, Mapping) or set(command) != expected_fields:
            raise EditorialSeriesError("EDITORIAL_INPUT_INVALID", "series update requires all editable fields and expected_revision")
        org, actor, trace = self._tenant_actor(org_id, actor_id, trace_id)
        identity, key = _uuid(series_id, "series_id"), self._key(idempotency_key)
        title = _text(command["title"], "title", 120)
        description = _text(command["description"], "description", 1000, required=False)
        audience = _text(command["audience"], "audience", 240, required=False)
        count, locales = self._count(command["planned_episodes"]), self._locales(command["target_locales"])
        status, expected = command["status"], self._revision(command["expected_revision"])
        if status not in _SERIES_STATUSES:
            raise EditorialSeriesError("EDITORIAL_INPUT_INVALID", "series status is unsupported")

        def write():
            row = self._series(org, identity)
            if row is None:
                raise EditorialSeriesError("EDITORIAL_NOT_FOUND", "series was not found")
            if row["column_status"] != "active":
                raise EditorialSeriesError("EDITORIAL_COLUMN_ARCHIVED", "archived columns are read-only")
            if row["revision"] != expected:
                raise EditorialSeriesError("EDITORIAL_VERSION_CONFLICT", "series revision changed; reload before saving")
            if count < row["planned_episodes"]:
                occupied = self.connection.execute(
                    "SELECT 1 FROM studio_editorial_episode_slots WHERE org_id=? AND series_id=? AND status='assigned' AND episode_no>? LIMIT 1",
                    (org, identity, count),
                ).fetchone()
                if occupied:
                    raise EditorialSeriesError("EDITORIAL_EPISODE_IN_USE", "planned_episodes cannot exclude an assigned episode")
            current = self.connection.execute(
                "SELECT DISTINCT locale FROM studio_editorial_episode_slots WHERE org_id=? AND series_id=? AND status='assigned'",
                (org, identity),
            ).fetchall()
            if any(item["locale"] not in locales for item in current):
                raise EditorialSeriesError("EDITORIAL_LOCALE_IN_USE", "target_locales cannot remove a locale with assigned drafts")
            now = _now()
            self.connection.execute(
                "UPDATE studio_editorial_series SET title=?,title_key=?,description=?,audience=?,planned_episodes=?,target_locales=?,"
                "status=?,revision=revision+1,updated_by=?,updated_at=? WHERE org_id=? AND id=? AND revision=?",
                (title, self._name_key(title), description, audience, count, _json(locales), status,
                 actor, now, org, identity, expected),
            )
            return self._series_projection(self._series(org, identity))

        return self._command(org=org, actor=actor, trace=trace, key=key,
                             payload={"operation": "series.update", "series_id": identity, "title": title,
                                      "description": description, "audience": audience, "planned_episodes": count,
                                      "target_locales": locales, "status": status, "expected_revision": expected}, operation=write)

    def assign_episode(self, series_id: object, command: Mapping[str, Any], *, org_id: object, actor_id: object,
                       trace_id: object, idempotency_key: object) -> dict[str, Any]:
        expected_fields = {"episode_no", "locale", "draft_id", "draft_title", "expected_revision"}
        if not isinstance(command, Mapping) or set(command) != expected_fields:
            raise EditorialSeriesError("EDITORIAL_INPUT_INVALID", "episode assignment fields are incomplete or contain unknown values")
        org, actor, trace = self._tenant_actor(org_id, actor_id, trace_id)
        identity, key = _uuid(series_id, "series_id"), self._key(idempotency_key)
        episode_no = self._episode(command["episode_no"])
        locale = command["locale"]
        if locale not in _LOCALES:
            raise EditorialSeriesError("EDITORIAL_INPUT_INVALID", "locale must be zh-CN or en-US")
        draft_id, draft_title = command["draft_id"], _text(command["draft_title"], "draft_title", 300)
        if not isinstance(draft_id, str) or not _DRAFT_ID.fullmatch(draft_id):
            raise EditorialSeriesError("EDITORIAL_INPUT_INVALID", "draft_id is not a stable local draft identifier")
        expected = self._revision(command["expected_revision"])

        def write():
            series = self._series(org, identity)
            if series is None:
                raise EditorialSeriesError("EDITORIAL_NOT_FOUND", "series was not found")
            if series["column_status"] != "active":
                raise EditorialSeriesError("EDITORIAL_COLUMN_ARCHIVED", "archived columns are read-only")
            if series["status"] not in {"planned", "active"}:
                raise EditorialSeriesError("EDITORIAL_SERIES_READ_ONLY", "paused, completed or archived series cannot accept draft links")
            if episode_no > series["planned_episodes"]:
                raise EditorialSeriesError("EDITORIAL_EPISODE_OUT_OF_RANGE", "episode_no exceeds planned_episodes")
            if locale not in json.loads(series["target_locales"]):
                raise EditorialSeriesError("EDITORIAL_LOCALE_NOT_PLANNED", "locale is not in this series target_locales")
            current = self.connection.execute(
                "SELECT * FROM studio_editorial_episode_slots WHERE org_id=? AND series_id=? AND episode_no=? AND locale=?",
                (org, identity, episode_no, locale),
            ).fetchone()
            actual = current["revision"] if current and current["status"] == "assigned" else 0
            if actual != expected:
                raise EditorialSeriesError("EDITORIAL_VERSION_CONFLICT", "episode slot changed; reload before saving")
            collision = self.connection.execute(
                "SELECT series_id,episode_no FROM studio_editorial_episode_slots WHERE org_id=? AND draft_id=? AND locale=? AND status='assigned'",
                (org, draft_id, locale),
            ).fetchone()
            if collision and (collision["series_id"] != identity or collision["episode_no"] != episode_no):
                raise EditorialSeriesError("EDITORIAL_DRAFT_ALREADY_ASSIGNED", "this draft and locale already belong to another episode slot")
            next_revision = actual + 1
            now = _now()
            if current:
                self.connection.execute(
                    "UPDATE studio_editorial_episode_slots SET draft_id=?,draft_title=?,status='assigned',revision=?,updated_by=?,updated_at=? "
                    "WHERE org_id=? AND series_id=? AND episode_no=? AND locale=?",
                    (draft_id, draft_title, next_revision, actor, now, org, identity, episode_no, locale),
                )
                action = "replaced" if actual else "assigned"
            else:
                self.connection.execute(
                    "INSERT INTO studio_editorial_episode_slots VALUES(?,?,?,?,? ,?,'assigned',1,?,?)",
                    (org, identity, episode_no, locale, draft_id, draft_title, actor, now),
                )
                action = "assigned"
            self.connection.execute(
                "INSERT INTO studio_editorial_episode_events VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (str(uuid4()), org, identity, episode_no, locale, draft_id, draft_title, action,
                 next_revision, actor, trace, key, now),
            )
            return {"series_id": identity, "episode_no": episode_no, "locale": locale, "draft_id": draft_id,
                    "draft_title": draft_title, "status": "assigned", "revision": next_revision, "updated_at": now}

        return self._command(org=org, actor=actor, trace=trace, key=key,
                             payload={"operation": "episode.assign", "series_id": identity, **dict(command)}, operation=write)

    def remove_episode(self, series_id: object, episode_no: object, locale: object, command: Mapping[str, Any], *,
                       org_id: object, actor_id: object, trace_id: object, idempotency_key: object) -> dict[str, Any]:
        if not isinstance(command, Mapping) or set(command) != {"expected_revision"}:
            raise EditorialSeriesError("EDITORIAL_INPUT_INVALID", "episode removal requires expected_revision")
        org, actor, trace = self._tenant_actor(org_id, actor_id, trace_id)
        identity, key = _uuid(series_id, "series_id"), self._key(idempotency_key)
        number, expected = self._episode(episode_no), self._revision(command["expected_revision"])
        if locale not in _LOCALES:
            raise EditorialSeriesError("EDITORIAL_INPUT_INVALID", "locale must be zh-CN or en-US")

        def write():
            series = self._series(org, identity)
            if series is None:
                raise EditorialSeriesError("EDITORIAL_NOT_FOUND", "series was not found")
            if series["column_status"] != "active":
                raise EditorialSeriesError("EDITORIAL_COLUMN_ARCHIVED", "archived columns are read-only")
            current = self.connection.execute(
                "SELECT * FROM studio_editorial_episode_slots WHERE org_id=? AND series_id=? AND episode_no=? AND locale=?",
                (org, identity, number, locale),
            ).fetchone()
            if current is None or current["status"] != "assigned":
                raise EditorialSeriesError("EDITORIAL_NOT_FOUND", "episode assignment was not found")
            if current["revision"] != expected:
                raise EditorialSeriesError("EDITORIAL_VERSION_CONFLICT", "episode slot changed; reload before removing")
            now, revision = _now(), expected + 1
            self.connection.execute(
                "UPDATE studio_editorial_episode_slots SET status='removed',revision=?,updated_by=?,updated_at=? "
                "WHERE org_id=? AND series_id=? AND episode_no=? AND locale=?",
                (revision, actor, now, org, identity, number, locale),
            )
            self.connection.execute(
                "INSERT INTO studio_editorial_episode_events VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (str(uuid4()), org, identity, number, locale, current["draft_id"], current["draft_title"], "removed",
                 revision, actor, trace, key, now),
            )
            return {"series_id": identity, "episode_no": number, "locale": locale, "draft_id": current["draft_id"],
                    "draft_title": current["draft_title"], "status": "removed", "revision": revision, "updated_at": now}

        return self._command(org=org, actor=actor, trace=trace, key=key,
                             payload={"operation": "episode.remove", "series_id": identity, "episode_no": number,
                                      "locale": locale, "expected_revision": expected}, operation=write)


__all__ = ["EditorialSeriesError", "EditorialSeriesService"]
