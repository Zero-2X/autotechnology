"""Launch operator-owned Xiaohongshu browser sessions from the local API."""
from __future__ import annotations

from datetime import datetime, timezone
import base64
import binascii
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any, Callable
from uuid import uuid4

try:
    import psutil
except ImportError:  # pragma: no cover - optional on minimal installs
    psutil = None

from adapters.xiaohongshu.session import session_dir
from adapters.platform_browser.identity import matches_profile_process
from adapters.platform_browser.state import recover_job, runtime_identity
from adapters.platform_browser.visibility import visibility_request
from modules.platforms.routing import profile_for, resolve_delivery_route
from modules.operations.runtime import development_direct_publish_enabled, workflow_mode
from modules.operations.account_health import ensure_browser_action
from packages.local_state.media_coordination import update_media_reference_json


TARGETS = {"home", "inbox", "publish"}
_IMAGE_DATA_URI = re.compile(r"^data:image/(jpeg|png|webp);base64,([A-Za-z0-9+/=]+)$")


def _write_imported_cover(data_uri: str, queue_dir: Path) -> Path:
    """Materialize an approved imported image without generating a replacement."""
    match = _IMAGE_DATA_URI.fullmatch(data_uri)
    if not match:
        raise ValueError("小红书发布需要已导入的 JPEG、PNG 或 WebP 配图")
    try:
        content = base64.b64decode(match.group(2), validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("导入的配图不是有效的 base64 图片") from exc
    signatures = {"jpeg": b"\xff\xd8\xff", "png": b"\x89PNG\r\n\x1a\n", "webp": b"RIFF"}
    if not content.startswith(signatures[match.group(1)]) or not 0 < len(content) <= 5_000_000:
        raise ValueError("导入的配图格式或大小无效")
    if match.group(1) == "webp" and content[8:12] != b"WEBP":
        raise ValueError("导入的 WebP 配图无效")
    queue_dir.mkdir(parents=True, exist_ok=True)
    extension = "jpg" if match.group(1) == "jpeg" else match.group(1)
    output = queue_dir / f"cover.{extension}"
    output.write_bytes(content)
    return output


def command_queue_path(account_key: str, root: Path | None = None) -> Path:
    project_root = root or Path(__file__).resolve().parents[2]
    directory = session_dir(account_key, project_root / '.local' / 'browser-accounts')
    return project_root / ".local" / "xhs-commands" / f"{directory.name}.jsonl"


def enqueue_command(account_key: str, command: dict[str, Any], root: Path | None = None) -> None:
    if command.get('account_key', account_key) != account_key:
        raise ValueError('BROWSER_IDENTITY_MISMATCH')
    path = command_queue_path(account_key, root)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({**command, 'account_key': account_key}, ensure_ascii=False) + "\n")


def _existing_profile_pid(profile: Path) -> int | None:
    """Find an already running Playwright browser using this profile."""
    if psutil is None:
        return None
    try:
        for process in psutil.process_iter(["pid", "name"]):
            try:
                name = str(process.info.get("name", "")).lower()
                if "chrome" not in name:
                    continue
                cmdline = process.cmdline()
            except (OSError, psutil.Error):
                continue
            if matches_profile_process(cmdline, profile):
                return int(process.info["pid"])
    except (OSError, psutil.Error):
        return None
    return None


def _session_runner_is_current(pid: int, script_path: Path) -> bool:
    """Avoid queuing browser work to a session worker that loaded older code."""
    if psutil is None:
        return False
    try:
        marker = str(script_path.resolve()).lower().replace("/", "\\")
        modified_at = script_path.stat().st_mtime
        process = psutil.Process(pid)
        for candidate in [process, *process.parents()]:
            try:
                command = " ".join(candidate.cmdline()).lower().replace("/", "\\")
                if marker in command:
                    return candidate.create_time() > modified_at
            except (OSError, psutil.Error):
                continue
    except (OSError, psutil.Error):
        pass
    return False


def launch_status_path(job_id: str, root: Path | None = None) -> Path:
    if not job_id or any(ch in job_id for ch in '\\/:*?"<>|'):
        raise ValueError("invalid launch job id")
    project_root = root or Path(__file__).resolve().parents[2]
    return project_root / ".local" / "xhs-launches" / f"{job_id}.json"


def read_launch_status(job_id: str, root: Path | None = None) -> dict[str, Any]:
    path = launch_status_path(job_id, root)
    if not path.exists():
        raise FileNotFoundError("launch job not found")
    return recover_job(json.loads(path.read_text(encoding="utf-8")))


def launch_operator_session(
    account_key: str,
    *,
    target: str,
    content: dict[str, Any] | None = None,
    auto_publish: bool = False,
    scan_current: bool = False,
    root: Path | None = None,
    on_prepared: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Start a headed browser without returning credentials or waiting for it."""
    project_root = root or Path(__file__).resolve().parents[2]
    local_dir = project_root / '.local'
    if target not in TARGETS:
        raise ValueError("target must be home, inbox, or publish")
    if not isinstance(auto_publish, bool):
        raise ValueError("auto_publish must be a boolean")
    if not isinstance(scan_current, bool):
        raise ValueError("scan_current must be a boolean")
    if auto_publish and target != "publish":
        raise ValueError("auto_publish is only valid for publish target")
    if scan_current and target != "inbox":
        raise ValueError("scan_current is only valid for inbox target")
    if target == "publish" and not content:
        raise ValueError("publish preview requires title and body")
    visibility = visibility_request('小红书', content) if target == 'publish' else None
    profile = session_dir(account_key, project_root / ".local" / "browser-accounts")
    operations_revision=ensure_browser_action(project_root,account_key,'prepare_publish' if target=='publish' else 'scan',content_id=str((content or {}).get('content_id') or ''))['revision'] if target in {'publish','inbox'} else 0

    existing_pid = _existing_profile_pid(profile)
    if scan_current and existing_pid is None:
        raise ValueError("请先打开小红书账号窗口，并在窗口中手动进入消息页后再扫描。")
    script_path = project_root / "scripts" / "open-xhs-session.py"
    if existing_pid and target in {"publish", "inbox"} and not _session_runner_is_current(existing_pid, script_path):
        raise ValueError("该账号窗口仍运行旧版小红书流程。请先保存未完成内容、关闭该窗口后再点“打开账号”更新会话；本次操作尚未执行。")

    job_id = f"xhs-{uuid4().hex[:12]}"
    job_path: Path | None = None
    if target in {"publish", "inbox"} and content:
        payload = content or {}
        queue_dir = project_root / ".local" / "xhs-jobs" / job_id
        if target == "publish":
            title = str(payload.get("title", "")).strip()
            body = str(payload.get("body", "")).strip()
            hashtags = tuple(str(item).strip() for item in payload.get("hashtags", []) if str(item).strip())
            if not title or not body:
                raise ValueError("publish preview requires title and body")
            cover_uri = str(payload.get("cover_data_uri", ""))
            cover_path = _write_imported_cover(cover_uri, queue_dir)
            payload = {"job_id": job_id, "account_key": account_key, "title": title,
                       "body": body, "hashtags": list(hashtags), "cover_path": str(cover_path.resolve()),
                       "cover_data_uri_sha256": sha256(cover_uri.encode('utf-8')).hexdigest(),
                       "content_id": str(payload.get('content_id') or ''), 'visibility_check': visibility}
        else:
            message_id = str(payload.get("message_id", "")).strip()
            reply = str(payload.get("reply", "")).strip()
            if bool(message_id) != bool(reply):
                raise ValueError("inbox reply requires message_id and reply together")
            risk = str(payload.get("risk", "unknown")).strip()
            send_requested = payload.get("send", False)
            scan_current_requested = payload.get("scan_current", False)
            if not isinstance(send_requested, bool):
                raise ValueError("inbox reply send flag must be a boolean")
            if not isinstance(scan_current_requested, bool):
                raise ValueError("inbox scan_current flag must be a boolean")
            if send_requested and risk != "low":
                raise ValueError("only low-risk inbox replies may be sent through the browser")
            payload = {"job_id": job_id, "account_key": account_key, "message_id": message_id,
                       "reply": reply, "risk": risk, "send": send_requested,
                       "scan_current": scan_current_requested,
                       "account_id": str(payload.get('account_id') or ''),
                       "message": str(payload.get('message') or ''),
                       "thread_id": str(payload.get('thread_id') or ''),
                       "reply_authorization_id": str(payload.get('reply_authorization_id') or '')}
            queue_dir.mkdir(parents=True, exist_ok=True)
        payload['runtime_mode'] = workflow_mode()
        payload['operations_policy_revision']=operations_revision
        job_path = queue_dir / "job.json"
        update_media_reference_json(local_dir, job_path, lambda _: payload)

    command = [sys.executable, str(project_root / "scripts" / "open-xhs-session.py"),
               "--account-key", account_key, "--target", target, "--job-id", job_id]
    if auto_publish:
        command.append("--auto-publish")
    if job_path is not None:
        command.extend(["--job", str(job_path.resolve())])
    creation_flags = 0
    if os.name == "nt":
        creation_flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
    process = None
    command_queued = existing_pid is not None
    result = {
        "job_id": job_id,
        "account_key": account_key,
        "target": target,
        "status": "command_queued" if command_queued else "browser_starting",
        "pid": existing_pid,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "publishes_automatically": bool(auto_publish),
        "auto_publish_requested": bool(auto_publish),
        "auto_publish_allowed": bool(auto_publish),
        "reused_existing": bool(existing_pid),
    }
    if visibility is not None:
        result['visibility_check'] = visibility
    if existing_pid is not None:
        result.update(runtime_identity(existing_pid))
    if target in {"publish", "inbox"}:
        route = resolve_delivery_route(
            profile=profile_for("小红书"), action=target,
            browser_session_ready=True, prefer_api=False,
        )
        result["delivery_mode"] = "browser_automation" if auto_publish and target == "publish" else route.mode
        if auto_publish and target == "publish":
            result["delivery_reason"] = (
                "development direct draft queued for browser submit"
                if development_direct_publish_enabled()
                else "approved draft queued for browser submit"
            )
        else:
            result["delivery_reason"] = route.reason
    status_path = launch_status_path(job_id, project_root)
    update_media_reference_json(local_dir, status_path, lambda previous: {**previous, **result})
    if on_prepared is not None:
        on_prepared(job_id)
    if existing_pid is None:
        try:
            process = subprocess.Popen(
                command,
                cwd=project_root,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=creation_flags,
            )
        except (OSError, subprocess.SubprocessError):
            update_media_reference_json(local_dir, status_path, lambda previous: {**previous, 'status': 'failed', 'launch_not_started': True})
            raise
        result["pid"] = process.pid
        update_media_reference_json(local_dir, status_path, lambda previous: {**previous, 'pid': process.pid, **runtime_identity(process.pid)})
    else:
        enqueue_command(account_key, {
            "job_id": job_id, "target": target,
            "job_path": str(job_path.resolve()) if job_path is not None else None,
            "auto_publish": bool(auto_publish),
            "scan_current": bool(scan_current),
        }, project_root)
    return result
