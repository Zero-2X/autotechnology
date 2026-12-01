"""Append-only editorial revisions for drafts in the local browser console."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from typing import Any, Iterator, Mapping
from packages.local_state.media_coordination import media_reference_guard


_LIFECYCLE_FIELDS = {
    "status", "approval", "updated", "version", "editorialRevision", "editorialHistory",
    "deliveries", "platformPostId", "publishedAt", "submittedAt", "externalId", "publishedUrl",
    "publishNote",
}
_MAX_SNAPSHOT_BYTES = 5_000_000


class DraftRevisionError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _json(value: Any) -> str:
    try:
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError, RecursionError) as exc:
        raise DraftRevisionError("DRAFT_REVISION_INVALID", "草稿修订快照必须是有限的 JSON 数据") from exc


def _hash(value: Any) -> str:
    return hashlib.sha256(_json(value).encode("utf-8")).hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _redact_assets(value: Any) -> Any:
    if isinstance(value, Mapping):
        result: dict[str, Any] = {}
        for key, item in value.items():
            if key in {"data_uri", "dataUri"} and isinstance(item, str):
                encoded = item.encode("utf-8")
                result[key] = {"sha256": hashlib.sha256(encoded).hexdigest(), "bytes": len(encoded)}
            else:
                result[key] = _redact_assets(item)
        return result
    if isinstance(value, (list, tuple)):
        return [_redact_assets(item) for item in value]
    return value


def _snapshot(row: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(row, Mapping):
        raise DraftRevisionError("DRAFT_REVISION_INVALID", "草稿必须是对象")
    return _redact_assets({key: value for key, value in row.items() if key not in _LIFECYCLE_FIELDS})


def current_revision_hash(row: Mapping[str, Any]) -> str | None:
    """Return the saved revision identity if the editorial bytes still match it."""
    reference = row.get('editorialRevision')
    if not isinstance(reference, Mapping) or reference.get('snapshotHash') != _hash(_snapshot(row)):
        return None
    revision = reference.get('revisionHash')
    return revision if isinstance(revision, str) and len(revision) == 64 else None


def _path(parent: str, child: str) -> str:
    return f"{parent}.{child}" if parent else child


def _diff(before: Any, after: Any, path: str = "") -> list[dict[str, Any]]:
    if isinstance(before, Mapping) and isinstance(after, Mapping):
        changes: list[dict[str, Any]] = []
        for key in sorted(set(before) | set(after), key=str):
            child_path = _path(path, str(key))
            if key not in before:
                changes.append({"path": child_path, "before_exists": False, "after_exists": True,
                                "before": None, "after": after[key]})
            elif key not in after:
                changes.append({"path": child_path, "before_exists": True, "after_exists": False,
                                "before": before[key], "after": None})
            else:
                changes.extend(_diff(before[key], after[key], child_path))
        return changes
    if isinstance(before, list) and isinstance(after, list) and len(before) == len(after):
        changes = []
        for index, (old_item, new_item) in enumerate(zip(before, after, strict=True)):
            changes.extend(_diff(old_item, new_item, f"{path}[{index}]"))
        return changes
    if before == after:
        return []
    return [{"path": path or "$", "before_exists": True, "after_exists": True,
             "before": before, "after": after}]


def _initialize(connection: sqlite3.Connection) -> None:
    connection.execute(
        "CREATE TABLE IF NOT EXISTS local_draft_revisions ("
        "draft_id TEXT NOT NULL, revision_no INTEGER NOT NULL, event TEXT NOT NULL, created_at TEXT NOT NULL, "
        "actor_id TEXT NOT NULL, snapshot_hash TEXT NOT NULL, previous_revision_hash TEXT, revision_hash TEXT NOT NULL, "
        "snapshot_json TEXT NOT NULL, changes_json TEXT NOT NULL, PRIMARY KEY(draft_id,revision_no), "
        "CHECK(revision_no > 0), CHECK(length(snapshot_hash)=64), CHECK(length(revision_hash)=64), "
        "CHECK(previous_revision_hash IS NULL OR length(previous_revision_hash)=64))"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS ix_local_draft_revisions_created "
        "ON local_draft_revisions(draft_id,revision_no DESC)"
    )
    for action in ("UPDATE", "DELETE"):
        connection.execute(
            f"CREATE TRIGGER IF NOT EXISTS local_draft_revisions_no_{action.lower()} "
            f"BEFORE {action} ON local_draft_revisions BEGIN "
            "SELECT RAISE(ABORT, 'local_draft_revisions is append-only'); END"
        )
    connection.commit()


class DraftRevisionStore:
    """Coordinate a draft-history transaction with the console-state file write."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        _initialize(connection)
        return connection

    @staticmethod
    def _content_map(state: Mapping[str, Any] | None) -> dict[str, Mapping[str, Any]]:
        if not isinstance(state, Mapping):
            return {}
        rows = state.get("contents", [])
        if rows is None:
            return {}
        if not isinstance(rows, list):
            raise DraftRevisionError("DRAFT_REVISION_INVALID", "contents 必须是列表")
        result: dict[str, Mapping[str, Any]] = {}
        for row in rows:
            if not isinstance(row, Mapping):
                raise DraftRevisionError("DRAFT_REVISION_INVALID", "草稿记录必须是对象")
            draft_id = row.get("id")
            if not isinstance(draft_id, str) or not draft_id or len(draft_id) > 200:
                raise DraftRevisionError("DRAFT_REVISION_INVALID", "草稿 ID 无效")
            if draft_id in result:
                raise DraftRevisionError("DRAFT_REVISION_INVALID", "contents 中存在重复草稿 ID")
            result[draft_id] = row
        return result

    @staticmethod
    def _append(connection: sqlite3.Connection, draft_id: str, snapshot: Mapping[str, Any], *,
                event: str, actor_id: str, changes: list[dict[str, Any]]) -> dict[str, Any]:
        encoded = _json(snapshot)
        if len(encoded.encode("utf-8")) > _MAX_SNAPSHOT_BYTES:
            raise DraftRevisionError("DRAFT_REVISION_TOO_LARGE", "单份草稿修订快照超过 5 MB")
        changes_json = _json(changes)
        latest = connection.execute(
            "SELECT revision_no,revision_hash FROM local_draft_revisions WHERE draft_id=? "
            "ORDER BY revision_no DESC LIMIT 1", (draft_id,),
        ).fetchone()
        revision_no = int(latest["revision_no"]) + 1 if latest else 1
        previous_hash = latest["revision_hash"] if latest else None
        snapshot_hash, created_at = _hash(snapshot), _now()
        material = {
            "draft_id": draft_id, "revision_no": revision_no, "event": event,
            "created_at": created_at, "actor_id": actor_id, "snapshot_hash": snapshot_hash,
            "previous_revision_hash": previous_hash, "snapshot": snapshot, "changes": changes,
        }
        revision_hash = _hash(material)
        connection.execute(
            "INSERT INTO local_draft_revisions (draft_id,revision_no,event,created_at,actor_id,snapshot_hash,"
            "previous_revision_hash,revision_hash,snapshot_json,changes_json) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (draft_id, revision_no, event, created_at, actor_id, snapshot_hash, previous_hash,
             revision_hash, encoded, changes_json),
        )
        return {"revisionNo": revision_no, "snapshotHash": snapshot_hash, "revisionHash": revision_hash,
                "createdAt": created_at, "actorId": actor_id}

    @contextmanager
    def transition(self, previous_state: Mapping[str, Any] | None, proposed_state: Mapping[str, Any], *,
                   actor_id: str) -> Iterator[dict[str, dict[str, Any]]]:
        """Coordinate revision writes with participating media-reference writers."""
        with media_reference_guard(self.path.parent):
            with self._transition(previous_state,proposed_state,actor_id=actor_id) as refs:
                yield refs

    @contextmanager
    def _transition(self, previous_state: Mapping[str, Any] | None, proposed_state: Mapping[str, Any], *,
                    actor_id: str) -> Iterator[dict[str, dict[str, Any]]]:
        """Stage immutable revisions and commit only after the caller writes workflow-state.json."""
        if not isinstance(actor_id, str) or not actor_id or len(actor_id) > 200:
            raise DraftRevisionError("DRAFT_REVISION_INVALID", "操作者 ID 无效")
        before = self._content_map(previous_state)
        after = self._content_map(proposed_state)
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            refs: dict[str, dict[str, Any]] = {}
            for draft_id, row in after.items():
                previous_row = before.get(draft_id)
                previous_snapshot = _snapshot(previous_row) if previous_row is not None else None
                proposed_snapshot = _snapshot(row)
                stored = connection.execute(
                    "SELECT revision_no,snapshot_hash,revision_hash,snapshot_json,created_at,actor_id "
                    "FROM local_draft_revisions WHERE draft_id=? ORDER BY revision_no DESC LIMIT 1", (draft_id,),
                ).fetchone()

                if stored is None:
                    seed = previous_snapshot if previous_snapshot is not None else proposed_snapshot
                    seed_event = "baseline" if previous_snapshot is not None else "created"
                    refs[draft_id] = self._append(connection, draft_id, seed, event=seed_event,
                        actor_id=actor_id, changes=_diff({}, seed))
                    stored = connection.execute(
                        "SELECT revision_no,snapshot_hash,revision_hash,snapshot_json,created_at,actor_id "
                        "FROM local_draft_revisions WHERE draft_id=? ORDER BY revision_no DESC LIMIT 1", (draft_id,),
                    ).fetchone()

                stored_snapshot = json.loads(stored["snapshot_json"])
                if previous_snapshot is not None and stored_snapshot != previous_snapshot:
                    refs[draft_id] = self._append(connection, draft_id, previous_snapshot, event="reconciled",
                        actor_id=actor_id, changes=_diff(stored_snapshot, previous_snapshot))
                    stored = connection.execute(
                        "SELECT revision_no,snapshot_hash,revision_hash,snapshot_json,created_at,actor_id "
                        "FROM local_draft_revisions WHERE draft_id=? ORDER BY revision_no DESC LIMIT 1", (draft_id,),
                    ).fetchone()
                    stored_snapshot = previous_snapshot

                if proposed_snapshot != stored_snapshot:
                    refs[draft_id] = self._append(connection, draft_id, proposed_snapshot, event="edited",
                        actor_id=actor_id, changes=_diff(stored_snapshot, proposed_snapshot))
                    stored = connection.execute(
                        "SELECT revision_no,snapshot_hash,revision_hash,created_at,actor_id "
                        "FROM local_draft_revisions WHERE draft_id=? ORDER BY revision_no DESC LIMIT 1", (draft_id,),
                    ).fetchone()
                if draft_id not in refs:
                    refs[draft_id] = {
                        "revisionNo": int(stored["revision_no"]), "snapshotHash": stored["snapshot_hash"],
                        "revisionHash": stored["revision_hash"], "createdAt": stored["created_at"],
                        "actorId": stored["actor_id"],
                    }
            yield refs
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def list_revisions(self, draft_id: str) -> list[dict[str, Any]]:
        with media_reference_guard(self.path.parent):
            return self._list_revisions(draft_id)

    def _list_revisions(self, draft_id: str) -> list[dict[str, Any]]:
        if not isinstance(draft_id, str) or not draft_id or len(draft_id) > 200:
            raise DraftRevisionError("DRAFT_REVISION_INVALID", "草稿 ID 无效")
        connection = self._connect()
        try:
            rows = connection.execute(
                "SELECT draft_id,revision_no,event,created_at,actor_id,snapshot_hash,previous_revision_hash,"
                "revision_hash,snapshot_json,changes_json FROM local_draft_revisions "
                "WHERE draft_id=? ORDER BY revision_no DESC", (draft_id,),
            ).fetchall()
            return [{
                "draftId": row["draft_id"], "revisionNo": row["revision_no"], "event": row["event"],
                "createdAt": row["created_at"], "actorId": row["actor_id"], "snapshotHash": row["snapshot_hash"],
                "previousRevisionHash": row["previous_revision_hash"], "revisionHash": row["revision_hash"],
                "snapshot": json.loads(row["snapshot_json"]), "changes": json.loads(row["changes_json"]),
            } for row in rows]
        finally:
            connection.close()


__all__ = ["DraftRevisionError", "DraftRevisionStore"]
