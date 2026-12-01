"""Append-only source-to-content correction and withdrawal impact tracking."""
from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
from typing import Any, Callable, Mapping
from urllib.parse import parse_qsl, urlparse
from uuid import uuid4

from packages.contracts.browser_state import POST_SUBMIT


_ISSUE_TYPES = {"correction", "withdrawal"}
_TERMINAL_OUTCOMES = {
    "draft_updated", "draft_cancelled", "correction_verified",
    "withdrawal_verified", "retained_with_reason",
}
_OUTCOMES = _TERMINAL_OUTCOMES | {"not_found", "pending_review"}
_ITEM_ID = re.compile(r"^(?:draft|delivery):[0-9a-f]{24}$")
_SENSITIVE_URL_KEY = re.compile(r"token|auth|session|secret|signature|signed|credential|password|^code$|^key$", re.I)
_URL = re.compile(r"https?://[^\s<>\"']+", re.I)


class ImpactTrackingError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _hash(value: Any) -> str:
    return sha256(_json(value).encode("utf-8")).hexdigest()


def _text(value: object, field: str, maximum: int, *, minimum: int = 1) -> str:
    if not isinstance(value, str):
        raise ImpactTrackingError("IMPACT_INPUT_INVALID", f"{field} must be text")
    result = value.strip()
    if not minimum <= len(result) <= maximum:
        raise ImpactTrackingError("IMPACT_INPUT_INVALID", f"{field} length is invalid")
    return result


def _contains_sensitive_url(value: str) -> bool:
    for match in _URL.finditer(value):
        try:
            parsed = urlparse(match.group())
        except ValueError:
            return True
        if parsed.username or parsed.password or any(
            _SENSITIVE_URL_KEY.search(name)
            for name, _ in parse_qsl(parsed.query, keep_blank_values=True) + parse_qsl(parsed.fragment, keep_blank_values=True)
        ):
            return True
    return False


def _note(value: object, field: str, maximum: int = 2000) -> str:
    result = _text(value, field, maximum, minimum=5)
    if _contains_sensitive_url(result):
        raise ImpactTrackingError("IMPACT_INPUT_INVALID", f"{field} cannot contain credential or signed URLs")
    return result


def _display_text(value: object, *, fallback: str, maximum: int = 300) -> str:
    text = value.strip() if isinstance(value, str) else ""
    if not text:
        return fallback
    return _URL.sub(lambda match: "[认证链接已省略]" if _contains_sensitive_url(match.group()) else match.group(), text)[:maximum]


def _idempotency(value: object) -> str:
    return _text(value, "Idempotency-Key", 200, minimum=8)


def _reference_id(kind: str, value: str) -> str:
    return f"{kind}:{sha256(value.encode('utf-8')).hexdigest()[:24]}"


def _direct_source_ids(record: Mapping[str, Any]) -> set[str]:
    values: set[str] = set()
    source = record.get("sourceRecord")
    if isinstance(source, Mapping):
        library = source.get("library")
        if isinstance(library, Mapping) and isinstance(library.get("snapshot_id"), str):
            values.add(library["snapshot_id"])
    return values


def _brief_id(record: Mapping[str, Any]) -> str | None:
    generation = record.get("generation")
    value = generation.get("topic_brief_id") if isinstance(generation, Mapping) else None
    return value if isinstance(value, str) and value else None


def _safe_delivery_result(result: object) -> dict[str, Any]:
    if not isinstance(result, Mapping):
        return {}
    safe: dict[str, Any] = {}
    for key in ("status", "job_id", "external_id", "verification_source", "requires_requery"):
        value = result.get(key)
        if isinstance(value, (str, bool, int)):
            if isinstance(value, str) and _contains_sensitive_url(value):
                continue
            safe[key] = value
    confirmation = result.get("confirmation")
    if isinstance(confirmation, Mapping):
        safe["confirmation"] = {
            key: confirmation[key] for key in ("actor_id", "confirmed_at")
            if isinstance(confirmation.get(key), str)
        }
    verification = result.get("verification")
    if isinstance(verification, Mapping):
        safe["verification"] = {
            key: verification[key] for key in ("status", "checked_at", "error_code")
            if isinstance(verification.get(key), str)
        }
    return safe


class ContentImpactTracker:
    """Track explicitly linked drafts and their saved delivery receipts.

    This service only reads platform receipts. All resolutions are operator-entered
    records; no platform operation is started here.
    """

    def __init__(
        self,
        path: Path,
        *,
        source_library: Any,
        topic_brief_service: Any,
        contribution_service: Any,
        revision_store: Any,
        org_id: str,
        read_state: Callable[[], Mapping[str, Any] | None],
        read_browser_reservations: Callable[[], list[Mapping[str, Any]]],
        read_publish_receipts: Callable[[], list[Mapping[str, Any]]],
    ) -> None:
        self.path = Path(path)
        self.source_library = source_library
        self.topic_brief_service = topic_brief_service
        self.contribution_service = contribution_service
        self.revision_store = revision_store
        self.org_id = str(org_id)
        self.read_state = read_state
        self.read_browser_reservations = read_browser_reservations
        self.read_publish_receipts = read_publish_receipts

    def _connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS impact_cases (
                id TEXT PRIMARY KEY,
                source_snapshot_id TEXT NOT NULL,
                issue_type TEXT NOT NULL CHECK(issue_type IN ('correction','withdrawal')),
                reason TEXT NOT NULL,
                source_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                created_by TEXT NOT NULL,
                idempotency_key TEXT NOT NULL UNIQUE,
                request_hash TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS impact_scans (
                id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL,
                sequence INTEGER NOT NULL CHECK(sequence > 0),
                created_at TEXT NOT NULL,
                created_by TEXT NOT NULL,
                complete INTEGER NOT NULL CHECK(complete IN (0,1)),
                scan_hash TEXT NOT NULL,
                scan_json TEXT NOT NULL,
                idempotency_key TEXT NOT NULL UNIQUE,
                request_hash TEXT NOT NULL,
                UNIQUE(case_id, sequence),
                FOREIGN KEY(case_id) REFERENCES impact_cases(id)
            );
            CREATE TABLE IF NOT EXISTS impact_item_events (
                id TEXT PRIMARY KEY,
                case_id TEXT NOT NULL,
                item_id TEXT NOT NULL,
                event_type TEXT NOT NULL CHECK(event_type IN ('operator_linked','resolved')),
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                created_by TEXT NOT NULL,
                idempotency_key TEXT NOT NULL UNIQUE,
                request_hash TEXT NOT NULL,
                FOREIGN KEY(case_id) REFERENCES impact_cases(id)
            );
            CREATE INDEX IF NOT EXISTS ix_impact_scans_case ON impact_scans(case_id, sequence DESC);
            CREATE INDEX IF NOT EXISTS ix_impact_events_case ON impact_item_events(case_id, created_at, id);
        """)
        for table in ("impact_cases", "impact_scans", "impact_item_events"):
            for action in ("UPDATE", "DELETE"):
                connection.execute(
                    f"CREATE TRIGGER IF NOT EXISTS {table}_no_{action.lower()} "
                    f"BEFORE {action} ON {table} BEGIN "
                    "SELECT RAISE(ABORT, 'impact tracking records are append-only'); END"
                )
        connection.commit()
        return connection

    @staticmethod
    def _safe_source(entry: Mapping[str, Any]) -> dict[str, Any]:
        snapshot = entry.get("snapshot") if isinstance(entry.get("snapshot"), Mapping) else {}
        source = entry.get("source") if isinstance(entry.get("source"), Mapping) else {}
        material = entry.get("material") if isinstance(entry.get("material"), Mapping) else {}
        rights = entry.get("rights_record") if isinstance(entry.get("rights_record"), Mapping) else {}
        return {
            "snapshot_id": snapshot.get("id"), "source_id": snapshot.get("source_id"),
            "snapshot_hash": snapshot.get("content_hash"), "snapshot_status": snapshot.get("status"),
            "title": _display_text(material.get("title"), fallback="未命名来源"),
            "rights_status": rights.get("status"),
            "rights_version_id": rights.get("current_version_id"),
        }

    @staticmethod
    def _delivery_records(content_id: str, reservation_rows: list[Mapping[str, Any]],
                          receipt_rows: list[Mapping[str, Any]]) -> list[dict[str, Any]]:
        deliveries: dict[str, dict[str, Any]] = {}
        for row in reservation_rows:
            if row.get("content_id") != content_id:
                continue
            result = row.get("result") if isinstance(row.get("result"), Mapping) else {}
            status = str(row.get("state") or result.get("status") or "unknown")
            externally_visible = status in POST_SUBMIT or status in {"verified", "published"} or result.get("requires_requery") is True
            if status == "failed" and result.get("launch_not_started") is not True:
                externally_visible = True
            if not externally_visible:
                continue
            key = _json(["browser", content_id, row.get("platform"), row.get("account_id"), row.get("job_id"), row.get("attempt_id")])
            delivery_id = _reference_id("delivery", key)
            deliveries[delivery_id] = {
                "item_id": delivery_id, "item_type": "delivery", "receipt_source": "browser_reservation",
                "content_id": content_id, "platform": str(row.get("platform") or "unknown"),
                "account_id": str(row.get("account_id") or "unknown"), "job_id": row.get("job_id"),
                "approval_revision": None, "status": status, "result": _safe_delivery_result(result),
            }
        for row in receipt_rows:
            if row.get("content_id") != content_id or row.get("state") not in {"submitted", "verified", "outcome_unknown"}:
                continue
            result = row.get("result") if isinstance(row.get("result"), Mapping) else {}
            key = _json(["api_receipt", content_id, row.get("platform"), row.get("account_id"), row.get("approval_revision")])
            delivery_id = _reference_id("delivery", key)
            deliveries[delivery_id] = {
                "item_id": delivery_id, "item_type": "delivery", "receipt_source": "saved_api_receipt",
                "content_id": content_id, "platform": str(row.get("platform") or "unknown"),
                "account_id": str(row.get("account_id") or "unknown"), "job_id": None,
                "approval_revision": row.get("approval_revision"), "status": str(row.get("state") or "unknown"),
                "result": _safe_delivery_result(result),
            }
        return sorted(deliveries.values(), key=lambda value: value["item_id"])

    def _get_case_row(self, connection: sqlite3.Connection, case_id: str) -> sqlite3.Row:
        row = connection.execute("SELECT * FROM impact_cases WHERE id=?", (case_id,)).fetchone()
        if row is None:
            raise ImpactTrackingError("IMPACT_CASE_NOT_FOUND", "未找到该影响事件")
        return row

    def _scan_payload(self, snapshot_id: str) -> dict[str, Any]:
        state = self.read_state() or {}
        contents = state.get("contents") if isinstance(state, Mapping) else None
        if not isinstance(contents, list):
            contents = []
        warnings: list[str] = []
        brief_cache: dict[str, Mapping[str, Any] | None] = {}
        matches: dict[str, dict[str, Any]] = {}

        def touch(record: Mapping[str, Any], *, basis: str, reference: str | None = None,
                  revision_no: int | None = None) -> None:
            content_id = record.get("id")
            if not isinstance(content_id, str) or not content_id:
                return
            item = matches.setdefault(content_id, {
                "item_id": _reference_id("draft", content_id), "item_type": "draft",
                "content_id": content_id,
                "title": _display_text(record.get("title"), fallback="未命名草稿"),
                "content_status": str(record.get("status") or "unknown")[:64],
                "current_revision_no": (record.get("editorialRevision") or {}).get("revisionNo")
                    if isinstance(record.get("editorialRevision"), Mapping) else None,
                "match_basis": [], "reference_ids": [], "revision_nos": [], "deliveries": [],
            })
            if basis not in item["match_basis"]:
                item["match_basis"].append(basis)
            if reference and reference not in item["reference_ids"]:
                item["reference_ids"].append(reference)
            if revision_no is not None and revision_no not in item["revision_nos"]:
                item["revision_nos"].append(revision_no)

        for content in contents:
            if not isinstance(content, Mapping):
                continue
            content_id = content.get("id")
            if not isinstance(content_id, str) or not content_id:
                continue
            if snapshot_id in _direct_source_ids(content):
                touch(content, basis="current_source_record", reference=snapshot_id)

            brief_id = _brief_id(content)
            if brief_id:
                if brief_id not in brief_cache:
                    try:
                        brief_cache[brief_id] = self.topic_brief_service.get(
                            org_id=self.org_id, brief_id=brief_id)
                    except Exception as exc:  # A missing or unreadable brief must not imply no impact.
                        brief_cache[brief_id] = None
                        warnings.append(f"TopicBrief {brief_id} 无法核对（{getattr(exc, 'code', type(exc).__name__)}）")
                brief = brief_cache[brief_id]
                grounding = brief.get("grounding_snapshot") if isinstance(brief, Mapping) else None
                evidence = grounding.get("evidence") if isinstance(grounding, Mapping) else None
                evidence_match = any(
                    isinstance(row, Mapping) and row.get("source_snapshot_id") == snapshot_id
                    for row in evidence or []
                ) if isinstance(evidence, list) else False
                if evidence_match:
                    touch(content, basis="topic_brief_evidence", reference=brief_id)

            if self.contribution_service is not None:
                try:
                    contributions = self.contribution_service.list_for_draft(
                        org_id=self.org_id, draft_id=content_id, limit=100)
                except Exception as exc:
                    warnings.append(f"草稿 {content_id} 的贡献记录无法读取（{getattr(exc, 'code', type(exc).__name__)}）")
                    contributions = []
                for contribution in contributions:
                    source_ids = contribution.get("source_snapshot_ids") if isinstance(contribution, Mapping) else None
                    if isinstance(source_ids, list) and snapshot_id in source_ids:
                        touch(content, basis="studio_contribution", reference=str(contribution.get("id") or ""))

            try:
                revisions = self.revision_store.list_revisions(content_id)
            except Exception as exc:
                warnings.append(f"草稿 {content_id} 的修订记录无法读取（{getattr(exc, 'code', type(exc).__name__)}）")
                revisions = []
            for revision in revisions:
                snapshot = revision.get("snapshot") if isinstance(revision, Mapping) else None
                if not isinstance(snapshot, Mapping):
                    continue
                revision_no = revision.get("revisionNo")
                revision_no = revision_no if isinstance(revision_no, int) else None
                if snapshot_id in _direct_source_ids(snapshot):
                    touch(content, basis="draft_revision_source_record", reference=snapshot_id, revision_no=revision_no)
                historical_brief_id = _brief_id(snapshot)
                if historical_brief_id:
                    if historical_brief_id not in brief_cache:
                        try:
                            brief_cache[historical_brief_id] = self.topic_brief_service.get(
                                org_id=self.org_id, brief_id=historical_brief_id)
                        except Exception as exc:
                            brief_cache[historical_brief_id] = None
                            warnings.append(f"TopicBrief {historical_brief_id} 无法核对（{getattr(exc, 'code', type(exc).__name__)}）")
                    historical_brief = brief_cache[historical_brief_id]
                    grounding = historical_brief.get("grounding_snapshot") if isinstance(historical_brief, Mapping) else None
                    evidence = grounding.get("evidence") if isinstance(grounding, Mapping) else None
                    if isinstance(evidence, list) and any(
                        isinstance(row, Mapping) and row.get("source_snapshot_id") == snapshot_id for row in evidence
                    ):
                        touch(content, basis="draft_revision_topic_brief", reference=historical_brief_id,
                              revision_no=revision_no)

        reservation_rows = self.read_browser_reservations()
        receipt_rows = self.read_publish_receipts()
        for content_id, item in matches.items():
            item["deliveries"] = self._delivery_records(content_id, reservation_rows, receipt_rows)

        return {
            "items": sorted(matches.values(), key=lambda item: (item["title"].casefold(), item["content_id"])),
            "warnings": list(dict.fromkeys(warnings)), "complete": not warnings,
            "scanned_content_count": len([row for row in contents if isinstance(row, Mapping)]),
        }

    def _append_scan(self, connection: sqlite3.Connection, case: Mapping[str, Any], payload: Mapping[str, Any],
                     *, actor_id: str, idempotency_key: str, request_hash: str) -> dict[str, Any]:
        prior = connection.execute(
            "SELECT request_hash, id FROM impact_scans WHERE idempotency_key=?", (idempotency_key,)
        ).fetchone()
        if prior is not None:
            if prior["request_hash"] != request_hash:
                raise ImpactTrackingError("IDEMPOTENCY_KEY_REUSED", "Idempotency-Key 已用于不同扫描请求")
            return dict(connection.execute("SELECT * FROM impact_scans WHERE id=?", (prior["id"],)).fetchone())
        sequence = connection.execute(
            "SELECT COALESCE(MAX(sequence),0)+1 FROM impact_scans WHERE case_id=?", (case["id"],)
        ).fetchone()[0]
        scan_id = str(uuid4())
        encoded = _json(payload)
        scan_hash = sha256(encoded.encode("utf-8")).hexdigest()
        created_at = _now()
        connection.execute(
            "INSERT INTO impact_scans (id,case_id,sequence,created_at,created_by,complete,scan_hash,scan_json,idempotency_key,request_hash) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (scan_id, case["id"], sequence, created_at, actor_id, int(payload.get("complete") is True),
             scan_hash, encoded, idempotency_key, request_hash),
        )
        return {"id": scan_id, "case_id": case["id"], "sequence": sequence, "created_at": created_at,
                "created_by": actor_id, "complete": payload.get("complete") is True,
                "scan_hash": scan_hash, "scan": dict(payload)}

    def create_case(self, *, source_snapshot_id: str, issue_type: str, reason: str,
                    actor_id: str, idempotency_key: str) -> dict[str, Any]:
        snapshot_id = _text(source_snapshot_id, "source_snapshot_id", 200)
        if issue_type not in _ISSUE_TYPES:
            raise ImpactTrackingError("IMPACT_INPUT_INVALID", "issue_type must be correction or withdrawal")
        note = _note(reason, "reason")
        actor = _text(actor_id, "actor_id", 200)
        key = _idempotency(idempotency_key)
        request_hash = _hash({"source_snapshot_id": snapshot_id, "issue_type": issue_type, "reason": note})
        with closing(self._connect()) as connection:
            prior = connection.execute("SELECT request_hash,id FROM impact_cases WHERE idempotency_key=?", (key,)).fetchone()
            if prior is not None:
                if prior["request_hash"] != request_hash:
                    raise ImpactTrackingError("IDEMPOTENCY_KEY_REUSED", "Idempotency-Key 已用于不同影响事件")
                return self.get_case(prior["id"])
        try:
            source = self._safe_source(self.source_library.get(snapshot_id))
        except Exception as exc:
            raise ImpactTrackingError(getattr(exc, "code", "SOURCE_SNAPSHOT_NOT_FOUND"), str(exc)) from exc
        if source.get("snapshot_id") != snapshot_id:
            raise ImpactTrackingError("SOURCE_SNAPSHOT_NOT_FOUND", "来源快照编号不匹配")
        scan = self._scan_payload(snapshot_id)
        case_id = str(uuid4())
        scan_key = key + ":initial-scan"
        scan_request_hash = _hash({"case_id": case_id, "snapshot_id": snapshot_id, "initial": True})
        with closing(self._connect()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            prior = connection.execute("SELECT request_hash,id FROM impact_cases WHERE idempotency_key=?", (key,)).fetchone()
            if prior is not None:
                if prior["request_hash"] != request_hash:
                    raise ImpactTrackingError("IDEMPOTENCY_KEY_REUSED", "Idempotency-Key 已用于不同影响事件")
                return self.get_case(prior["id"])
            connection.execute(
                "INSERT INTO impact_cases (id,source_snapshot_id,issue_type,reason,source_json,created_at,created_by,idempotency_key,request_hash) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (case_id, snapshot_id, issue_type, note, _json(source), _now(), actor, key, request_hash),
            )
            case = self._get_case_row(connection, case_id)
            self._append_scan(connection, case, scan, actor_id=actor, idempotency_key=scan_key,
                              request_hash=scan_request_hash)
        return self.get_case(case_id)

    def scan_case(self, *, case_id: str, actor_id: str, idempotency_key: str) -> dict[str, Any]:
        key = _idempotency(idempotency_key)
        actor = _text(actor_id, "actor_id", 200)
        with closing(self._connect()) as connection:
            case = dict(self._get_case_row(connection, case_id))
            previous = connection.execute(
                "SELECT scan_json FROM impact_scans WHERE case_id=? ORDER BY sequence DESC LIMIT 1", (case_id,)
            ).fetchone()
            links = connection.execute(
                "SELECT payload_json FROM impact_item_events WHERE case_id=? AND event_type='operator_linked' ORDER BY rowid",
                (case_id,),
            ).fetchall()
        request_hash = _hash({"case_id": case_id, "scan": True})
        scan = self._scan_payload(case["source_snapshot_id"])
        current_items = {item["content_id"]: item for item in scan["items"]}
        reservation_rows, receipt_rows = self.read_browser_reservations(), self.read_publish_receipts()
        for link in links:
            link_payload = json.loads(link["payload_json"])
            linked = link_payload.get("item") if isinstance(link_payload, Mapping) else None
            if not isinstance(linked, Mapping):
                continue
            content_id = linked.get("content_id")
            if not isinstance(content_id, str):
                continue
            current = current_items.get(content_id)
            if current is None:
                current = dict(linked)
                try:
                    current_record = self._current_content(content_id)
                    current.update({
                        "title": _display_text(current_record.get("title"), fallback="未命名草稿"),
                        "content_status": str(current_record.get("status") or "unknown")[:64],
                        "record_presence": "current",
                    })
                    revision = current_record.get("editorialRevision")
                    current["current_revision_no"] = revision.get("revisionNo") if isinstance(revision, Mapping) else None
                    current["deliveries"] = self._delivery_records(content_id, reservation_rows, receipt_rows)
                except ImpactTrackingError:
                    current["record_presence"] = "not_in_current_state"
                current_items[content_id] = current
                scan["items"].append(current)
            if "operator_association" not in current["match_basis"]:
                current["match_basis"].append("operator_association")
            current["operator_association_reason"] = linked.get("operator_association_reason")

        # Keep previously discovered drafts and deliveries visible even if a later
        # console edit removes their current source reference or receipt row.
        if previous is not None:
            prior_payload = json.loads(previous["scan_json"])
            for old in prior_payload.get("items", []):
                if not isinstance(old, Mapping):
                    continue
                current = current_items.get(old.get("content_id"))
                if current is None:
                    retained = dict(old)
                    retained["record_presence"] = "not_in_current_state"
                    retained["deliveries"] = [dict(delivery, record_presence="not_in_current_receipts")
                                              for delivery in old.get("deliveries", [])]
                    scan["items"].append(retained)
                    current_items[old.get("content_id")] = retained
                    continue
                current_deliveries = {row["item_id"]: row for row in current.get("deliveries", [])}
                for old_delivery in old.get("deliveries", []):
                    if isinstance(old_delivery, Mapping) and old_delivery.get("item_id") not in current_deliveries:
                        current.setdefault("deliveries", []).append(dict(old_delivery, record_presence="not_in_current_receipts"))
                current["deliveries"].sort(key=lambda row: row["item_id"])
        scan["items"].sort(key=lambda item: (item.get("title", "").casefold(), item.get("content_id", "")))
        with closing(self._connect()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            case_row = self._get_case_row(connection, case_id)
            self._append_scan(connection, case_row, scan, actor_id=actor,
                              idempotency_key=key, request_hash=request_hash)
        return self.get_case(case_id)

    def _current_content(self, content_id: str) -> Mapping[str, Any]:
        state = self.read_state() or {}
        contents = state.get("contents") if isinstance(state, Mapping) else None
        if isinstance(contents, list):
            for row in contents:
                if isinstance(row, Mapping) and row.get("id") == content_id:
                    return row
        raise ImpactTrackingError("IMPACT_CONTENT_NOT_FOUND", "找不到该本机草稿")

    def link_content(self, *, case_id: str, content_id: str, reason: str,
                     actor_id: str, idempotency_key: str) -> dict[str, Any]:
        content_ref = _text(content_id, "content_id", 200)
        note = _note(reason, "reason")
        actor = _text(actor_id, "actor_id", 200)
        key = _idempotency(idempotency_key)
        row = self._current_content(content_ref)
        item = {
            "item_id": _reference_id("draft", content_ref), "item_type": "draft", "content_id": content_ref,
            "title": str(row.get("title") or "未命名草稿")[:300], "content_status": str(row.get("status") or "unknown")[:64],
            "current_revision_no": (row.get("editorialRevision") or {}).get("revisionNo")
                if isinstance(row.get("editorialRevision"), Mapping) else None,
            "match_basis": ["operator_association"], "reference_ids": [], "revision_nos": [],
            "operator_association_reason": note, "deliveries": [],
        }
        source_snapshot_id = None
        with closing(self._connect()) as connection:
            case = dict(self._get_case_row(connection, case_id))
        source_snapshot_id = case["source_snapshot_id"]
        scan = self._scan_payload(source_snapshot_id)
        item["deliveries"] = self._delivery_records(
            content_ref, self.read_browser_reservations(), self.read_publish_receipts())
        payload = {"item": item, "reason": note}
        request_hash = _hash({"case_id": case_id, "content_id": content_ref, "reason": note})
        with closing(self._connect()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            self._get_case_row(connection, case_id)
            prior = connection.execute("SELECT request_hash FROM impact_item_events WHERE idempotency_key=?", (key,)).fetchone()
            if prior is not None:
                if prior["request_hash"] != request_hash:
                    raise ImpactTrackingError("IDEMPOTENCY_KEY_REUSED", "Idempotency-Key 已用于不同人工关联")
                return self.get_case(case_id)
            event_id = str(uuid4())
            connection.execute(
                "INSERT INTO impact_item_events (id,case_id,item_id,event_type,payload_json,created_at,created_by,idempotency_key,request_hash) "
                "VALUES (?,?,?,'operator_linked',?,?,?,?,?)",
                (event_id, case_id, item["item_id"], _json(payload), _now(), actor, key, request_hash),
            )
        return self.get_case(case_id)

    def resolve_item(self, *, case_id: str, item_id: str, outcome: str, note: str,
                     evidence_url: str | None, actor_id: str, idempotency_key: str) -> dict[str, Any]:
        if not isinstance(item_id, str) or not _ITEM_ID.fullmatch(item_id):
            raise ImpactTrackingError("IMPACT_INPUT_INVALID", "item_id is invalid")
        if outcome not in _OUTCOMES:
            raise ImpactTrackingError("IMPACT_INPUT_INVALID", "outcome is invalid")
        message = _note(note, "note")
        actor = _text(actor_id, "actor_id", 200)
        key = _idempotency(idempotency_key)
        url = None
        if evidence_url not in (None, ""):
            url = _text(evidence_url, "evidence_url", 2000)
            try:
                parsed = urlparse(url)
            except ValueError as exc:
                raise ImpactTrackingError("IMPACT_INPUT_INVALID", "evidence_url is invalid") from exc
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ImpactTrackingError("IMPACT_INPUT_INVALID", "evidence_url must use http or https")
            if _contains_sensitive_url(url):
                raise ImpactTrackingError("IMPACT_INPUT_INVALID", "evidence_url cannot include credentials or sensitive query parameters")
        view = self.get_case(case_id)
        all_items = [item for draft in view["items"] for item in [draft, *draft.get("deliveries", [])]]
        found = next((item for item in all_items if item["item_id"] == item_id), None)
        if found is None:
            raise ImpactTrackingError("IMPACT_ITEM_NOT_FOUND", "该影响项不属于此事件")
        if found["item_type"] == "draft" and outcome in {"correction_verified", "withdrawal_verified", "not_found"}:
            raise ImpactTrackingError("IMPACT_OUTCOME_INVALID", "草稿项不能记录平台处置结果")
        if found["item_type"] == "delivery" and outcome in {"draft_updated", "draft_cancelled"}:
            raise ImpactTrackingError("IMPACT_OUTCOME_INVALID", "发布项不能记录草稿处置结果")
        if found["item_type"] == "delivery" and (
            (view["issue_type"] == "correction" and outcome == "withdrawal_verified") or
            (view["issue_type"] == "withdrawal" and outcome == "correction_verified")
        ):
            raise ImpactTrackingError("IMPACT_OUTCOME_INVALID", "平台处置结果必须与事件类型一致")
        request_hash = _hash({"case_id": case_id, "item_id": item_id, "outcome": outcome,
                              "note": message, "evidence_url": url})
        payload = {"outcome": outcome, "note": message, "evidence_url": url,
                   "verification_source": "operator_confirmation"}
        with closing(self._connect()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            self._get_case_row(connection, case_id)
            prior = connection.execute("SELECT request_hash FROM impact_item_events WHERE idempotency_key=?", (key,)).fetchone()
            if prior is not None:
                if prior["request_hash"] != request_hash:
                    raise ImpactTrackingError("IDEMPOTENCY_KEY_REUSED", "Idempotency-Key 已用于不同处置记录")
                return self.get_case(case_id)
            connection.execute(
                "INSERT INTO impact_item_events (id,case_id,item_id,event_type,payload_json,created_at,created_by,idempotency_key,request_hash) "
                "VALUES (?,?,?,'resolved',?,?,?,?,?)",
                (str(uuid4()), case_id, item_id, _json(payload), _now(), actor, key, request_hash),
            )
        return self.get_case(case_id)

    def get_case(self, case_id: str) -> dict[str, Any]:
        with closing(self._connect()) as connection:
            case = dict(self._get_case_row(connection, case_id))
            scans = connection.execute(
                "SELECT * FROM impact_scans WHERE case_id=? ORDER BY sequence", (case_id,)
            ).fetchall()
            events = connection.execute(
                "SELECT * FROM impact_item_events WHERE case_id=? ORDER BY rowid", (case_id,)
            ).fetchall()
        latest_scan = dict(scans[-1]) if scans else None
        payload = json.loads(latest_scan["scan_json"]) if latest_scan else {"items": [], "warnings": ["尚无扫描记录"], "complete": False}
        items_by_id = {item["item_id"]: item for item in payload.get("items", []) if isinstance(item, Mapping)}
        resolution_history: dict[str, list[dict[str, Any]]] = {}
        association_history: dict[str, list[dict[str, Any]]] = {}
        for event in events:
            event_payload = json.loads(event["payload_json"])
            if event["event_type"] == "operator_linked":
                item = event_payload.get("item") if isinstance(event_payload, Mapping) else None
                if isinstance(item, Mapping):
                    association_history.setdefault(event["item_id"], []).append({
                        "id": event["id"], "reason": item.get("operator_association_reason"),
                        "created_at": event["created_at"], "created_by": event["created_by"],
                    })
                    existing = items_by_id.get(event["item_id"])
                    if existing is None:
                        items_by_id[event["item_id"]] = dict(item)
                    elif "operator_association" not in existing.get("match_basis", []):
                        existing["match_basis"] = list(existing.get("match_basis", [])) + ["operator_association"]
                        existing["operator_association_reason"] = item.get("operator_association_reason")
            elif event["event_type"] == "resolved":
                resolution_history.setdefault(event["item_id"], []).append({
                    "id": event["id"], "outcome": event_payload.get("outcome"), "note": event_payload.get("note"),
                    "evidence_url": event_payload.get("evidence_url"),
                    "verification_source": event_payload.get("verification_source"),
                    "created_at": event["created_at"], "created_by": event["created_by"],
                })
        items = sorted(items_by_id.values(), key=lambda item: (item.get("title", "").casefold(), item["item_id"]))
        for item in items:
            item["association_history"] = association_history.get(item["item_id"], [])
            history = resolution_history.get(item["item_id"], [])
            item["resolution_history"] = history
            item["resolution"] = history[-1] if history else None
            for delivery in item.get("deliveries", []):
                history = resolution_history.get(delivery["item_id"], [])
                delivery["resolution_history"] = history
                delivery["resolution"] = history[-1] if history else None
        flattened = [item for draft in items for item in [draft, *draft.get("deliveries", [])]]
        complete = bool(flattened) and all(
            (item.get("resolution") or {}).get("outcome") in _TERMINAL_OUTCOMES for item in flattened
        ) and bool(latest_scan and latest_scan["complete"])
        status = "scan_incomplete" if latest_scan and not latest_scan["complete"] else "completed" if complete else "open" if flattened else "needs_mapping"
        return {
            "id": case["id"], "source_snapshot_id": case["source_snapshot_id"],
            "source": json.loads(case["source_json"]), "issue_type": case["issue_type"],
            "reason": case["reason"], "created_at": case["created_at"], "created_by": case["created_by"],
            "status": status, "latest_scan": ({
                "id": latest_scan["id"], "sequence": latest_scan["sequence"], "created_at": latest_scan["created_at"],
                "created_by": latest_scan["created_by"], "complete": bool(latest_scan["complete"]),
                "scan_hash": latest_scan["scan_hash"], "scanned_content_count": payload.get("scanned_content_count", 0),
                "warnings": payload.get("warnings", []),
            } if latest_scan else None),
            "scan_history": [{"id": row["id"], "sequence": row["sequence"], "created_at": row["created_at"],
                              "created_by": row["created_by"], "complete": bool(row["complete"]),
                              "scan_hash": row["scan_hash"], "item_count": len(json.loads(row["scan_json"]).get("items", []))}
                             for row in scans],
            "items": items,
        }

    def list_cases(self, *, limit: int = 100) -> list[dict[str, Any]]:
        if type(limit) is not int or not 1 <= limit <= 200:
            raise ImpactTrackingError("IMPACT_INPUT_INVALID", "limit must be between 1 and 200")
        with closing(self._connect()) as connection:
            ids = [row[0] for row in connection.execute(
                "SELECT id FROM impact_cases ORDER BY created_at DESC, id DESC LIMIT ?", (limit,)
            ).fetchall()]
        return [self.get_case(case_id) for case_id in ids]


__all__ = ["ContentImpactTracker", "ImpactTrackingError"]
