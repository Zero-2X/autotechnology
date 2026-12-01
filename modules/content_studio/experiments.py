"""Append-only, C05-grounded experiment workspaces for content drafts."""

from __future__ import annotations

import base64
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
import sqlite3
from threading import RLock
from typing import Any, Mapping, Sequence
from uuid import UUID, uuid4

from jsonschema import Draft202012Validator, FormatChecker

_ROOT = Path(__file__).resolve().parents[2]
_SCHEMA = json.loads((_ROOT / "packages/contracts/jsonschema/experiment-workspace.schema.json").read_text(encoding="utf-8"))
_VALIDATOR = Draft202012Validator(_SCHEMA, format_checker=FormatChecker())
_HASH = re.compile(r"^[a-fA-F0-9]{64}$")
_DRAFT_ID = re.compile(r"^[A-Za-z0-9:_-]{1,128}$")
_LOCK_NAMES = {"requirements.lock", "poetry.lock", "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "cargo.lock", "go.sum"}
_SHELL = re.compile(r"(?:&&|\|\||[;|><`&]|\$\(|\r|\n)")
_NETWORK = re.compile(r"(?i)(?:urllib|requests|socket|http\.client|ftplib|paramiko|fetch\s*\(|axios\.)")
_SECRET = re.compile(r"(?i)(?:-----begin [^-]*private key-----|aws_secret_access_key|(?:api[_-]?key|access[_-]?token|github_token|password|secret|token)\s*[:=])")
_ALLOWLIST = frozenset({"python", "pytest", "ruff", "mypy"})
_RUNNER_REASONS = frozenset({
    "ISOLATED_RUNNER_UNAVAILABLE", "ISOLATED_IMAGE_UNAVAILABLE", "INVALID_RESOURCE_LIMITS",
    "RESOURCE_LIMIT_EXCEEDED", "INVALID_WORKSPACE", "STRUCTURED_ARGV_REQUIRED",
    "COMMAND_NOT_ALLOWLISTED", "WORKSPACE_PATH_BLOCKED", "WORKSPACE_PATH_UNSUPPORTED",
    "CPU_BUDGET_TOO_SMALL", "ISOLATED_RUNNER_FAILED", "CONTAINER_START_FAILED",
    "RUNNER_IMAGE_MISMATCH", "RUNNER_ISOLATION_UNVERIFIED", "RUNNER_STATUS_INVALID",
    "OUTPUT_TRUNCATED", "ISOLATED_RUNNER_BLOCKED",
})
_MAX_FILES = 20
_MAX_FILE_BYTES = 256 * 1024
_MAX_TOTAL_BYTES = 1024 * 1024


class ExperimentWorkspaceError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _uuid(value: object, field: str) -> str:
    try:
        return str(UUID(str(value)))
    except (TypeError, ValueError) as exc:
        raise ExperimentWorkspaceError("EXPERIMENT_INPUT_INVALID", f"{field} must be a UUID") from exc


def _text(value: object, field: str, limit: int, *, required: bool = True) -> str:
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise ExperimentWorkspaceError("EXPERIMENT_INPUT_INVALID", f"{field} must be text")
    result = value.strip()
    if (required and not result) or len(result) > limit:
        raise ExperimentWorkspaceError("EXPERIMENT_INPUT_INVALID", f"{field} is empty or too long")
    return result


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _hash(value: Any) -> str:
    return sha256(_json(value).encode("utf-8")).hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _initialize(connection: sqlite3.Connection) -> None:
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute(
        "CREATE TABLE IF NOT EXISTS studio_experiment_workspace_versions ("
        "org_id TEXT NOT NULL, workspace_id TEXT NOT NULL, version INTEGER NOT NULL, draft_id TEXT NOT NULL, "
        "topic_brief_id TEXT NOT NULL, manifest_hash TEXT NOT NULL, input_hash TEXT NOT NULL, "
        "idempotency_key TEXT NOT NULL, request_hash TEXT NOT NULL, recorded_by TEXT NOT NULL, "
        "recorded_at TEXT NOT NULL, trace_id TEXT NOT NULL, payload TEXT NOT NULL, files_json TEXT NOT NULL, "
        "PRIMARY KEY(org_id,workspace_id,version), UNIQUE(org_id,idempotency_key), "
        "CHECK(version > 0), CHECK(length(manifest_hash)=64), CHECK(length(input_hash)=64), CHECK(length(request_hash)=64))"
    )
    connection.execute(
        "CREATE TABLE IF NOT EXISTS studio_experiment_runs ("
        "id TEXT PRIMARY KEY, org_id TEXT NOT NULL, workspace_id TEXT NOT NULL, workspace_version INTEGER NOT NULL, "
        "manifest_hash TEXT NOT NULL, idempotency_key TEXT NOT NULL, request_hash TEXT NOT NULL, "
        "recorded_by TEXT NOT NULL, recorded_at TEXT NOT NULL, trace_id TEXT NOT NULL, payload TEXT NOT NULL, "
        "UNIQUE(org_id,idempotency_key), CHECK(length(manifest_hash)=64), CHECK(length(request_hash)=64))"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS ix_studio_experiment_workspace_draft "
        "ON studio_experiment_workspace_versions(org_id,draft_id,recorded_at,workspace_id,version)"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS ix_studio_experiment_runs_workspace "
        "ON studio_experiment_runs(org_id,workspace_id,workspace_version,recorded_at)"
    )
    for table in ("studio_experiment_workspace_versions", "studio_experiment_runs"):
        for action in ("UPDATE", "DELETE"):
            trigger = f"{table}_no_{action.lower()}"
            connection.execute(
                f"CREATE TRIGGER IF NOT EXISTS {trigger} BEFORE {action} ON {table} BEGIN "
                f"SELECT RAISE(ABORT, '{table} is append-only'); END"
            )
    connection.commit()


class ExperimentWorkspaceService:
    """Persist reproducible manifests; delegate execution only to a trusted runner."""

    max_cpu_ms = 600_000
    max_memory_mb = 2_048
    max_timeout_ms = 120_000
    max_output_bytes = 256 * 1024

    def __init__(self, *, connection: sqlite3.Connection, transaction_lock: RLock | None = None, runner: Any = None) -> None:
        self.connection = connection
        self.connection.row_factory = sqlite3.Row
        self._lock = transaction_lock or RLock()
        self._runner_lock = RLock()
        self.runner = runner
        self.evidence: dict[str, dict[str, Any]] = {}
        _initialize(connection)

    @property
    def runner_configured(self) -> bool:
        return bool(self.runner is not None and getattr(self.runner, "configured", True))

    @property
    def runner_image_digest(self) -> str | None:
        value = getattr(self.runner, "image_digest", None) if self.runner is not None else None
        return value if isinstance(value, str) and _HASH.fullmatch(value) else None

    @staticmethod
    def _claim_keys(brief: Mapping[str, Any], supplied: object) -> list[str]:
        if isinstance(supplied, (str, bytes, Mapping)) or not isinstance(supplied, Sequence) or not 1 <= len(supplied) <= 25:
            raise ExperimentWorkspaceError("EXPERIMENT_INPUT_INVALID", "claim_keys must contain 1 to 25 keys")
        keys = list(dict.fromkeys(_text(item, "claim_keys[]", 128) for item in supplied))
        allowed = {str(item.get("claim_key", "")) for item in brief.get("claim_specs", []) if isinstance(item, Mapping)}
        if any(key not in allowed for key in keys):
            raise ExperimentWorkspaceError("EXPERIMENT_CLAIM_NOT_IN_BRIEF", "all claim keys must belong to the approved TopicBrief")
        return keys

    @staticmethod
    def _files(value: object) -> tuple[dict[str, bytes], list[dict[str, Any]], str]:
        if not isinstance(value, Mapping) or not 1 <= len(value) <= _MAX_FILES:
            raise ExperimentWorkspaceError("EXPERIMENT_INPUT_INVALID", f"workspace_files must contain 1 to {_MAX_FILES} text files")
        normalized: dict[str, bytes] = {}
        for raw_path, raw_content in value.items():
            if not isinstance(raw_path, str) or not raw_path.strip() or len(raw_path) > 240 or any(ord(char) < 32 for char in raw_path):
                raise ExperimentWorkspaceError("EXPERIMENT_INPUT_INVALID", "workspace file path is invalid")
            path = raw_path.replace("\\", "/")
            pure = PurePosixPath(path)
            if (pure.is_absolute() or re.match(r"^[A-Za-z]:", path) or any(part in {"", ".", ".."} for part in pure.parts)
                    or re.search(r"(?i)(?:secret|token|\.pem|\.ssh|deploy/.*/prod)", path)):
                raise ExperimentWorkspaceError("WORKSPACE_PATH_BLOCKED", "secret, token, key, production, or escaping paths are forbidden")
            clean = "/".join(pure.parts)
            if clean in normalized:
                raise ExperimentWorkspaceError("EXPERIMENT_INPUT_INVALID", "workspace file paths collide after normalization")
            if not isinstance(raw_content, str):
                raise ExperimentWorkspaceError("EXPERIMENT_INPUT_INVALID", "workspace files must be UTF-8 text")
            try:
                content = raw_content.encode("utf-8")
            except UnicodeEncodeError as exc:
                raise ExperimentWorkspaceError("EXPERIMENT_INPUT_INVALID", "workspace files must be valid UTF-8 text") from exc
            if b"\x00" in content:
                raise ExperimentWorkspaceError("EXPERIMENT_INPUT_INVALID", "workspace files cannot contain NUL bytes")
            if len(content) > _MAX_FILE_BYTES:
                raise ExperimentWorkspaceError("WORKSPACE_SIZE_EXCEEDED", "a workspace file exceeds the size limit")
            try:
                source = content.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise ExperimentWorkspaceError("EXPERIMENT_INPUT_INVALID", "workspace files must be UTF-8 text") from exc
            if _SECRET.search(source):
                raise ExperimentWorkspaceError("WORKSPACE_CONTENT_BLOCKED", "secret-like material is forbidden in workspace files")
            if _NETWORK.search(source):
                raise ExperimentWorkspaceError("WORKSPACE_CONTENT_BLOCKED", "known network modules are forbidden in workspace files")
            normalized[clean] = content
        if sum(len(content) for content in normalized.values()) > _MAX_TOTAL_BYTES:
            raise ExperimentWorkspaceError("WORKSPACE_SIZE_EXCEEDED", "workspace files exceed the total size limit")
        lock_paths = sorted(path for path in normalized if PurePosixPath(path).name.casefold() in _LOCK_NAMES)
        if not lock_paths:
            raise ExperimentWorkspaceError("DEPENDENCY_LOCK_REQUIRED", "include one supported dependency lock file")
        lock_hash = _hash({path: sha256(normalized[path]).hexdigest() for path in lock_paths})
        manifest = [{"path": path, "sha256": sha256(normalized[path]).hexdigest(), "size": len(normalized[path])}
                    for path in sorted(normalized)]
        return normalized, manifest, lock_hash

    @staticmethod
    def _commands(value: object) -> list[list[str]]:
        if isinstance(value, (str, bytes, Mapping)) or not isinstance(value, Sequence) or not 1 <= len(value) <= 8:
            raise ExperimentWorkspaceError("EXPERIMENT_INPUT_INVALID", "commands must be 1 to 8 structured argv arrays")
        commands: list[list[str]] = []
        total = 0
        for command in value:
            if isinstance(command, (str, bytes, Mapping)) or not isinstance(command, Sequence) or not 1 <= len(command) <= 32:
                raise ExperimentWorkspaceError("EXPERIMENT_INPUT_INVALID", "each command must be a nonempty argv array")
            argv = [_text(arg, "command argument", 256) for arg in command]
            executable = argv[0].casefold()
            if executable not in _ALLOWLIST or "\x00" in " ".join(argv) or _SHELL.search(" ".join(argv)):
                raise ExperimentWorkspaceError("COMMAND_BLOCKED", "command is not in the structured runner allowlist")
            total += sum(len(arg) for arg in argv)
            if total > 8_000:
                raise ExperimentWorkspaceError("EXPERIMENT_INPUT_INVALID", "command arguments exceed the size limit")
            commands.append(argv)
        return commands

    def save_version(
        self, *, org_id: UUID | str, actor_id: UUID | str, trace_id: str, idempotency_key: str,
        draft_id: str, topic_brief: Mapping[str, Any], workspace: Mapping[str, Any],
    ) -> dict[str, Any]:
        tenant, actor = _uuid(org_id, "org_id"), _uuid(actor_id, "actor_id")
        trace = _text(trace_id, "trace_id", 256); idem = _text(idempotency_key, "idempotency_key", 200)
        if not isinstance(draft_id, str) or not _DRAFT_ID.fullmatch(draft_id):
            raise ExperimentWorkspaceError("EXPERIMENT_INPUT_INVALID", "draft_id is invalid")
        if topic_brief.get("org_id") != tenant or topic_brief.get("status") != "approved":
            raise ExperimentWorkspaceError("BRIEF_NOT_APPROVED", "workspace requires a same-tenant approved TopicBrief")
        grounding_hash = topic_brief.get("grounding_content_hash")
        if not isinstance(grounding_hash, str) or not _HASH.fullmatch(grounding_hash):
            raise ExperimentWorkspaceError("GROUNDING_REQUIRED", "TopicBrief has no valid grounding hash")
        if set(workspace) - {"workspace_id", "expected_version", "hypothesis", "method_summary", "claim_keys", "seed", "image_digest", "commands", "workspace_files", "cpu_ms", "memory_mb", "timeout_ms"}:
            raise ExperimentWorkspaceError("EXPERIMENT_INPUT_INVALID", "workspace contains unsupported fields")
        requested_workspace_id = _uuid(workspace["workspace_id"], "workspace_id") if workspace.get("workspace_id") else None
        workspace_id = requested_workspace_id or str(uuid4())
        expected_version = workspace.get("expected_version")
        if expected_version is not None and (type(expected_version) is not int or expected_version < 1):
            raise ExperimentWorkspaceError("EXPERIMENT_INPUT_INVALID", "expected_version must be a positive integer")
        hypothesis = _text(workspace.get("hypothesis"), "hypothesis", 2000)
        method = _text(workspace.get("method_summary"), "method_summary", 4000)
        claim_keys = self._claim_keys(topic_brief, workspace.get("claim_keys"))
        seed = workspace.get("seed")
        if type(seed) is not int or not 0 <= seed <= 4_294_967_295:
            raise ExperimentWorkspaceError("EXPERIMENT_INPUT_INVALID", "seed must be an unsigned 32-bit integer")
        image_digest = workspace.get("image_digest")
        if not isinstance(image_digest, str) or not _HASH.fullmatch(image_digest):
            raise ExperimentWorkspaceError("EXPERIMENT_INPUT_INVALID", "image_digest must be a SHA-256 digest")
        image_digest = image_digest.lower()
        commands = self._commands(workspace.get("commands"))
        files, file_manifest, lock_hash = self._files(workspace.get("workspace_files"))
        limits = {name: workspace.get(name, default) for name, default in (("cpu_ms", 60_000), ("memory_mb", 512), ("timeout_ms", 30_000))}
        if any(type(value) is not int or value <= 0 for value in limits.values()):
            raise ExperimentWorkspaceError("INVALID_RESOURCE_LIMITS", "resource limits must be positive integers")
        if limits["cpu_ms"] > self.max_cpu_ms or limits["memory_mb"] > self.max_memory_mb or limits["timeout_ms"] > self.max_timeout_ms:
            raise ExperimentWorkspaceError("INVALID_RESOURCE_LIMITS", "resource limits exceed the service maximum")
        input_hash = _hash(file_manifest)
        manifest = {
            "draft_id": draft_id, "topic_brief_id": _uuid(topic_brief.get("id"), "topic_brief_id"),
            "grounding_content_hash": grounding_hash.lower(), "claim_keys": claim_keys,
            "hypothesis": hypothesis, "method_summary": method, "seed": seed,
            "image_digest": image_digest, "dependency_lock_hash": lock_hash, "commands": commands,
            "files": file_manifest, "limits": limits,
        }
        manifest_hash = _hash(manifest)
        now = _now()
        with self._lock:
            self.connection.execute("BEGIN IMMEDIATE")
            try:
                prior = self.connection.execute(
                    "SELECT request_hash,payload FROM studio_experiment_workspace_versions WHERE org_id=? AND idempotency_key=?",
                    (tenant, idem),
                ).fetchone()
                request_hash = _hash({"manifest": manifest, "workspace_id": requested_workspace_id,
                                      "expected_version": expected_version})
                if prior:
                    if prior["request_hash"] != request_hash:
                        raise ExperimentWorkspaceError("IDEMPOTENCY_KEY_REUSED", "idempotency key payload differs")
                    self.connection.commit()
                    return json.loads(prior["payload"])
                current = self.connection.execute(
                    "SELECT MAX(version) AS version FROM studio_experiment_workspace_versions WHERE org_id=? AND workspace_id=?",
                    (tenant, workspace_id),
                ).fetchone()["version"]
                if current is None:
                    if expected_version is not None:
                        raise ExperimentWorkspaceError("WORKSPACE_NOT_FOUND", "workspace does not exist")
                    version = 1
                else:
                    if expected_version != current:
                        raise ExperimentWorkspaceError("WORKSPACE_VERSION_CONFLICT", "workspace version changed")
                    version = current + 1
                result = {
                    "workspace_id": workspace_id, "org_id": tenant, "draft_id": draft_id,
                    "topic_brief_id": manifest["topic_brief_id"], "version": version,
                    "manifest_hash": manifest_hash, "input_hash": input_hash,
                    "grounding_content_hash": manifest["grounding_content_hash"], "claim_keys": claim_keys,
                    "hypothesis": hypothesis, "method_summary": method, "seed": seed,
                    "image_digest": image_digest, "dependency_lock_hash": lock_hash,
                    "commands": commands, "files": file_manifest, "cpu_ms": limits["cpu_ms"],
                    "memory_mb": limits["memory_mb"], "timeout_ms": limits["timeout_ms"],
                    "recorded_by": actor, "recorded_at": now, "trace_id": trace,
                }
                _VALIDATOR.validate(result)
                encoded_files = _json({path: base64.b64encode(content).decode("ascii") for path, content in sorted(files.items())})
                self.connection.execute(
                    "INSERT INTO studio_experiment_workspace_versions "
                    "(org_id,workspace_id,version,draft_id,topic_brief_id,manifest_hash,input_hash,idempotency_key,request_hash,recorded_by,recorded_at,trace_id,payload,files_json) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (tenant, workspace_id, version, draft_id, manifest["topic_brief_id"], manifest_hash,
                     input_hash, idem, request_hash, actor, now, trace, _json(result), encoded_files),
                )
                self.connection.commit()
                return deepcopy(result)
            except Exception:
                self.connection.rollback()
                raise

    def list_for_draft(self, *, org_id: UUID | str, draft_id: str, limit: int = 100) -> dict[str, Any]:
        tenant = _uuid(org_id, "org_id")
        if not isinstance(draft_id, str) or not _DRAFT_ID.fullmatch(draft_id):
            raise ExperimentWorkspaceError("EXPERIMENT_INPUT_INVALID", "draft_id is invalid")
        if type(limit) is not int or not 1 <= limit <= 200:
            raise ExperimentWorkspaceError("EXPERIMENT_INPUT_INVALID", "limit must be between 1 and 200")
        with self._lock:
            rows = self.connection.execute(
                "SELECT payload FROM studio_experiment_workspace_versions WHERE org_id=? AND draft_id=? "
                "ORDER BY recorded_at DESC,workspace_id,version DESC LIMIT ?", (tenant, draft_id, limit),
            ).fetchall()
            versions = [json.loads(row["payload"]) for row in rows]
            ids = sorted({row["workspace_id"] for row in versions})
            runs: list[dict[str, Any]] = []
            if ids:
                placeholders = ",".join("?" for _ in ids)
                run_rows = self.connection.execute(
                    f"SELECT payload FROM studio_experiment_runs WHERE org_id=? AND workspace_id IN ({placeholders}) ORDER BY recorded_at DESC LIMIT ?",
                    (tenant, *ids, limit),
                ).fetchall()
                runs = [json.loads(row["payload"]) for row in run_rows]
        return {"versions": versions, "runs": runs, "runner_configured": self.runner_configured,
                "runner_image_digest": self.runner_image_digest}

    def get_version(self, *, org_id: UUID | str, workspace_id: UUID | str, version: int) -> dict[str, Any]:
        tenant, identity = _uuid(org_id, "org_id"), _uuid(workspace_id, "workspace_id")
        if type(version) is not int or version < 1:
            raise ExperimentWorkspaceError("EXPERIMENT_INPUT_INVALID", "version must be positive")
        with self._lock:
            row = self.connection.execute(
                "SELECT payload,files_json FROM studio_experiment_workspace_versions WHERE org_id=? AND workspace_id=? AND version=?",
                (tenant, identity, version),
            ).fetchone()
        if row is None:
            raise ExperimentWorkspaceError("WORKSPACE_NOT_FOUND", "workspace version does not exist")
        files = {path: base64.b64decode(value).decode("utf-8") for path, value in json.loads(row["files_json"]).items()}
        return {"workspace": json.loads(row["payload"]), "workspace_files": files}

    def run_version(
        self, *, org_id: UUID | str, actor_id: UUID | str, trace_id: str, idempotency_key: str,
        workspace_id: UUID | str, version: int,
    ) -> dict[str, Any]:
        tenant, actor = _uuid(org_id, "org_id"), _uuid(actor_id, "actor_id")
        trace = _text(trace_id, "trace_id", 256); idem = _text(idempotency_key, "idempotency_key", 200)
        identity = _uuid(workspace_id, "workspace_id")
        with self._runner_lock:
            with self._lock:
                stored = self.connection.execute(
                    "SELECT payload,files_json FROM studio_experiment_workspace_versions WHERE org_id=? AND workspace_id=? AND version=?",
                    (tenant, identity, version),
                ).fetchone()
                if stored is None:
                    raise ExperimentWorkspaceError("WORKSPACE_NOT_FOUND", "workspace version does not exist")
                record = json.loads(stored["payload"])
                request_hash = _hash({"workspace_id": identity, "version": version, "manifest_hash": record["manifest_hash"]})
                prior = self.connection.execute(
                    "SELECT request_hash,payload FROM studio_experiment_runs WHERE org_id=? AND idempotency_key=?",
                    (tenant, idem),
                ).fetchone()
                if prior:
                    if prior["request_hash"] != request_hash:
                        raise ExperimentWorkspaceError("IDEMPOTENCY_KEY_REUSED", "idempotency key payload differs")
                    return json.loads(prior["payload"])
                decoded_files = {path: base64.b64decode(value) for path, value in json.loads(stored["files_json"]).items()}

            run_id = str(uuid4()); now = _now(); blocked_reason = None; result: Any = None; exit_code = None
            if not self.runner_configured:
                status = "blocked"; blocked_reason = "ISOLATED_RUNNER_UNAVAILABLE"
            else:
                try:
                    result = self.runner.execute(
                        workspace_files=decoded_files, commands=record["commands"], image_digest=record["image_digest"],
                        cpu_ms=record["cpu_ms"], memory_mb=record["memory_mb"], timeout_ms=record["timeout_ms"],
                    )
                    get = (lambda key, default=None: result.get(key, default)) if isinstance(result, Mapping) else (lambda key, default=None: getattr(result, key, default))
                    status = get("status", "blocked")
                    isolation_valid = (get("network") == "none" and get("secret_mounts", ()) in ((), [], None)
                                       and str(get("image_digest", "")).lower() == record["image_digest"])
                    exit_code = get("exit_code")
                    if not isolation_valid:
                        status = "blocked"; blocked_reason = "RUNNER_ISOLATION_UNVERIFIED"
                    elif status == "blocked":
                        candidate_reason = get("blocked_reason", "ISOLATED_RUNNER_BLOCKED")
                        blocked_reason = candidate_reason if candidate_reason in _RUNNER_REASONS else "ISOLATED_RUNNER_BLOCKED"
                    if status not in {"passed", "failed", "blocked", "timed_out"}:
                        status = "blocked"; blocked_reason = "RUNNER_STATUS_INVALID"
                    elif status == "passed" and (type(exit_code) is not int or exit_code != 0):
                        status = "blocked"; blocked_reason = "RUNNER_STATUS_INVALID"
                    elif status == "failed" and (type(exit_code) is not int or exit_code == 0):
                        status = "blocked"; blocked_reason = "RUNNER_STATUS_INVALID"
                    elif status == "timed_out" and exit_code != -1:
                        status = "blocked"; blocked_reason = "RUNNER_STATUS_INVALID"
                    if type(exit_code) is not int:
                        exit_code = None
                except Exception:
                    status = "blocked"; blocked_reason = "ISOLATED_RUNNER_FAILED"
            get_value = result.get if isinstance(result, Mapping) else (
                lambda key, default=None: getattr(result, key, default) if result is not None else default
            )
            stdout = get_value("stdout", b""); stderr = get_value("stderr", b"")
            if not isinstance(stdout, bytes): stdout = b""
            if not isinstance(stderr, bytes): stderr = b""
            raw_stdout_size, raw_stderr_size = len(stdout), len(stderr)
            stdout = stdout[:self.max_output_bytes]; stderr = stderr[:self.max_output_bytes]
            stdout_hash = sha256(stdout).hexdigest() if stdout else None
            stderr_hash = sha256(stderr).hexdigest() if stderr else None
            stdout_ref = f"private://experiments/{run_id}/stdout" if stdout else None
            stderr_ref = f"private://experiments/{run_id}/stderr" if stderr else None
            output_truncated = bool(
                get_value("stdout_truncated", False) or get_value("stderr_truncated", False)
                or raw_stdout_size > self.max_output_bytes or raw_stderr_size > self.max_output_bytes
            )
            if status == "blocked" and blocked_reason is None:
                blocked_reason = "ISOLATED_RUNNER_BLOCKED"
            run = {
                "id": run_id, "org_id": tenant, "workspace_id": identity,
                "workspace_version": version, "manifest_hash": record["manifest_hash"],
                "image_digest": record["image_digest"], "status": status, "network": "none",
                "secret_mounts": [], "cpu_ms": record["cpu_ms"], "memory_mb": record["memory_mb"],
                "timeout_ms": record["timeout_ms"], "stdout_ref": stdout_ref, "stderr_ref": stderr_ref,
                "stdout_hash": stdout_hash, "stderr_hash": stderr_hash,
                "stdout_size": len(stdout), "stderr_size": len(stderr), "output_truncated": output_truncated,
                "exit_code": exit_code, "blocked_reason": blocked_reason,
                "recorded_by": actor, "recorded_at": now, "trace_id": trace,
            }
            _VALIDATOR.validate(run)
            with self._lock:
                self.connection.execute("BEGIN IMMEDIATE")
                try:
                    prior = self.connection.execute(
                        "SELECT request_hash,payload FROM studio_experiment_runs WHERE org_id=? AND idempotency_key=?",
                        (tenant, idem),
                    ).fetchone()
                    if prior:
                        if prior["request_hash"] != request_hash:
                            raise ExperimentWorkspaceError("IDEMPOTENCY_KEY_REUSED", "idempotency key payload differs")
                        self.connection.commit()
                        return json.loads(prior["payload"])
                    self.connection.execute(
                        "INSERT INTO studio_experiment_runs (id,org_id,workspace_id,workspace_version,manifest_hash,idempotency_key,request_hash,recorded_by,recorded_at,trace_id,payload) "
                        "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                        (run_id, tenant, identity, version, record["manifest_hash"], idem,
                         request_hash, actor, now, trace, _json(run)),
                    )
                    self.connection.commit()
                except Exception:
                    self.connection.rollback()
                    raise
            if stdout_ref:
                self.evidence[stdout_ref] = {"sha256": stdout_hash, "size": len(stdout)}
            if stderr_ref:
                self.evidence[stderr_ref] = {"sha256": stderr_hash, "size": len(stderr)}
            return deepcopy(run)


__all__ = ["ExperimentWorkspaceError", "ExperimentWorkspaceService"]
