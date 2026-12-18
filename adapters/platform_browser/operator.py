"""Start persistent creator-workbench sessions and expose safe job status."""
from __future__ import annotations

import base64
import binascii
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any, Mapping, Callable
from uuid import uuid4

from .profiles import profile_for
from .identity import BrowserIdentityError, account_directory, check_directory, validate_key
from .state import merge_job, recover_job, runtime_identity, session_runtime
from .visibility import visibility_request
from modules.operations.runtime import development_direct_publish_enabled, workflow_mode
from modules.operations.account_health import ensure_browser_action
from packages.contracts.browser_media import BACKUP_IMAGE_HASHES
from packages.local_state.media_coordination import update_media_reference_json


_IMAGE_DATA_URI = re.compile(r"^data:image/(jpeg|png|webp);base64,([A-Za-z0-9+/=]+)$")
# Platform names may be Chinese (for example 抖音).  Keep Unicode letters
# usable as directory names while still removing Windows path separators,
# device characters, controls, and other characters that could escape the
# managed profile root.
_PLATFORM_RE = re.compile(r'[\\/:*?"<>|\x00-\x1f]+')


class BrowserLaunchError(ValueError):
    """A user-correctable browser-session or payload error."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _safe_part(value: str) -> str:
    cleaned = _PLATFORM_RE.sub("-", str(value).strip()).strip("-")
    if not cleaned or cleaned in {".", ".."}:
        raise BrowserLaunchError("INVALID_BROWSER_ACCOUNT", "浏览器账号标识无效")
    return cleaned[:80]


def _root(root: Path | None = None) -> Path:
    return root or Path(__file__).resolve().parents[2]


def session_dir(platform: str, account_key: str, root: Path | None = None) -> Path:
    profile_for(platform)
    try:
        base = _root(root) / ".local" / "browser-accounts" / "platforms" / _safe_part(platform)
        validate_key(account_key)
        directory = account_directory(base, platform, account_key, legacy_name=_safe_part(account_key))
        check_directory(directory, platform, account_key)
        return directory
    except BrowserIdentityError as exc:
        raise BrowserLaunchError(exc.code, str(exc)) from exc


def claim_session_dir(platform: str, account_key: str, root: Path | None = None) -> Path:
    directory = session_dir(platform, account_key, root)
    try:
        check_directory(directory, platform, account_key, claim=True)
    except BrowserIdentityError as exc:
        raise BrowserLaunchError(exc.code, str(exc)) from exc
    return directory


def validate_browser_job(job: Mapping[str, Any], *, platform: str, account_key: str, job_id: str, target: str) -> None:
    expected = {'platform': platform, 'account_key': account_key, 'job_id': job_id, 'target': target}
    if not isinstance(job, Mapping) or any(job.get(key) != value for key, value in expected.items()):
        raise BrowserLaunchError('BROWSER_IDENTITY_MISMATCH', '浏览器任务与目标账号或操作不一致')
    if BACKUP_IMAGE_HASHES in job:
        raise BrowserLaunchError('BROWSER_RECOVERED_JOB_REVIEW_REQUIRED', '恢复的回执仅供核对，请先确认原投递结果')
    if 'video_integrity' in job:
        integrity, path = job['video_integrity'], job.get('video_path')
        if (not isinstance(integrity, dict) or set(integrity) != {'sha256', 'size_bytes'}
                or not isinstance(integrity['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', integrity['sha256'])
                or type(integrity['size_bytes']) is not int or not 0 < integrity['size_bytes'] <= 4 * 1024 ** 3
                or not isinstance(path, str) or not Path(path).is_absolute() or Path(path).suffix.lower() != '.mp4'
                or ':' in Path(path).name):
            raise BrowserLaunchError('BROWSER_VIDEO_INTEGRITY_FAILED', '浏览器任务的视频校验记录无效')


def _job_dir(platform: str, job_id: str, root: Path | None = None) -> Path:
    try:
        validate_key(job_id)
        if len(job_id) > 80:
            raise BrowserIdentityError('INVALID_BROWSER_ACCOUNT', '任务编号过长')
    except BrowserIdentityError as exc:
        raise BrowserLaunchError(exc.code, str(exc)) from exc
    return _root(root) / ".local" / "platform-browser-jobs" / _safe_part(platform) / _safe_part(job_id)


def _status_path(platform: str, job_id: str, root: Path | None = None) -> Path:
    return _job_dir(platform, job_id, root) / "status.json"


def _write_status(platform: str, job_id: str, payload: Mapping[str, Any], root: Path | None = None) -> dict[str, Any]:
    path = _status_path(platform, job_id, root)
    current = dict(payload)
    if current.get('platform', platform) != platform or current.get('job_id', job_id) != job_id:
        raise BrowserLaunchError('BROWSER_IDENTITY_MISMATCH', '浏览器任务状态身份不一致')
    current.setdefault("platform", platform)
    current.setdefault("job_id", job_id)
    current.setdefault("updated_at", datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"))
    def merge(previous: dict) -> dict:
        for field in ('platform', 'job_id', 'account_key'):
            if field in previous and field in current and previous[field] != current[field]:
                raise BrowserLaunchError('BROWSER_IDENTITY_MISMATCH', '浏览器任务状态身份不一致')
        return merge_job(previous, current)
    return update_media_reference_json(_root(root) / '.local', path, merge)


def read_browser_launch_status(platform: str, job_id: str, root: Path | None = None) -> dict[str, Any]:
    path = _status_path(platform, job_id, root)
    if not path.exists():
        raise FileNotFoundError("browser launch job not found")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or payload.get('platform', platform) != platform or payload.get('job_id', job_id) != job_id:
        raise BrowserLaunchError('BROWSER_IDENTITY_MISMATCH', '浏览器任务状态身份不一致')
    job_path = path.with_name('job.json')
    if job_path.exists():
        job = json.loads(job_path.read_text(encoding='utf-8'))
        if not isinstance(job, dict) or job.get('platform') != platform or job.get('job_id') != job_id:
            raise BrowserLaunchError('BROWSER_IDENTITY_MISMATCH', '浏览器任务文件身份不一致')
        if any(field in payload and payload[field] != job.get(field) for field in ('account_key', 'target')):
            raise BrowserLaunchError('BROWSER_IDENTITY_MISMATCH', '浏览器回执与原任务账号不一致')
    return recover_job(payload)


def _session_status_path(platform: str, account_key: str, root: Path | None = None) -> Path:
    return session_dir(platform, account_key, root) / "session.json"


def _public_logged_out_root(platform: str, url: object) -> bool:
    """Recognize creator workbenches that silently fall back to public roots."""
    normalized = str(url or "").strip().lower().split("?", 1)[0].rstrip("/")
    roots = {"TikTok": "https://www.tiktok.com", "抖音": "https://creator.douyin.com"}
    return roots.get(platform) == normalized


def read_platform_session_status(platform: str, account_key: str, root: Path | None = None) -> dict[str, Any]:
    path = _session_status_path(platform, account_key, root)
    if not path.exists():
        return {"platform": platform, "account_key": account_key, "status": "pending", "browser_running": False}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"platform": platform, "account_key": account_key, "status": "pending", "browser_running": False}
    # A previous runner may have persisted ``connected`` before the positive
    # workspace probe was added, or while the public shell redirected. Do not
    # offer an unauthenticated profile for direct publishing until the current
    # runner has recorded explicit authentication evidence.
    if payload.get("status") == "connected" and (
        _public_logged_out_root(platform, payload.get("url"))
        or not str(payload.get("auth_evidence") or "").strip()
    ):
        payload = {**payload, "status": "login_required"}
    return session_runtime({**payload, "platform": platform, "account_key": account_key})


def _materialize_image(data_uri: str, directory: Path) -> str:
    match = _IMAGE_DATA_URI.fullmatch(str(data_uri or ""))
    if not match:
        raise BrowserLaunchError("INVALID_BROWSER_MEDIA", "浏览器发布需要已导入的 JPEG、PNG 或 WebP 配图")
    try:
        content = base64.b64decode(match.group(2), validate=True)
    except (binascii.Error, ValueError) as exc:
        raise BrowserLaunchError("INVALID_BROWSER_MEDIA", "导入的配图不是有效的 base64 图片") from exc
    signatures = {"jpeg": b"\xff\xd8\xff", "png": b"\x89PNG\r\n\x1a\n", "webp": b"RIFF"}
    if not 0 < len(content) <= 8_000_000 or not content.startswith(signatures[match.group(1)]):
        raise BrowserLaunchError("INVALID_BROWSER_MEDIA", "导入的配图格式或大小无效")
    if match.group(1) == "webp" and content[8:12] != b"WEBP":
        raise BrowserLaunchError("INVALID_BROWSER_MEDIA", "导入的 WebP 配图无效")
    directory.mkdir(parents=True, exist_ok=True)
    extension = "jpg" if match.group(1) == "jpeg" else match.group(1)
    output = directory / f"cover.{extension}"
    output.write_bytes(content)
    return str(output.resolve())


def _prepare_video(value, *, platform, video, resolve_registered_video):
    raw = str(value or "").strip()
    if not raw:
        return None, None
    if platform not in {"抖音", "YouTube", "TikTok"}:
        return None, None
    if raw.startswith(("http://", "https://")):
        raise BrowserLaunchError(
            "BROWSER_VIDEO_LOCAL_REQUIRED",
            "浏览器会话发布需要服务端本地视频文件；HTTPS 视频链接仅用于支持 URL 拉取的官方接口",
        )
    try:
        verified = resolve_registered_video(raw, video) if resolve_registered_video else None
    except ValueError as exc:
        raise BrowserLaunchError('BROWSER_VIDEO_INTEGRITY_FAILED', str(exc)) from exc
    if verified is not None:
        path, digest, size = verified
        return str(path), {'sha256': digest, 'size_bytes': size}
    path = Path(raw).expanduser()
    if not path.is_file():
        raise BrowserLaunchError("BROWSER_VIDEO_NOT_FOUND", f"找不到服务端视频文件: {raw}")
    if path.stat().st_size <= 0 or path.stat().st_size > 4 * 1024 * 1024 * 1024:
        raise BrowserLaunchError("BROWSER_VIDEO_INVALID", "视频文件大小无效")
    return str(path.resolve()), None


def launch_platform_session(
    platform: str,
    account_key: str,
    *,
    target: str = "home",
    content: Mapping[str, Any] | None = None,
    auto_publish: bool = False,
    root: Path | None = None,
    on_prepared: Callable[[str], None] | None = None,
    resolve_registered_video: Callable[[str, Mapping], tuple[Path, str, int] | None] | None = None,
) -> dict[str, Any]:
    """Launch an isolated headed browser and queue one optional publish job."""
    profile = profile_for(platform)
    if target not in {"home", "publish"}:
        raise BrowserLaunchError("INVALID_BROWSER_TARGET", "target 必须是 home 或 publish")
    session_dir(platform, account_key, root)
    if auto_publish and target != "publish":
        raise BrowserLaunchError("INVALID_BROWSER_TARGET", "auto_publish 只能用于 publish")
    if auto_publish and not development_direct_publish_enabled():
        raise BrowserLaunchError("BROWSER_DIRECT_PUBLISH_DISABLED", "开发直发未启用；请在平台页面完成最后确认")
    visibility = None
    if target == 'publish':
        try:
            visibility = visibility_request(platform, content)
        except ValueError as exc:
            code = 'YOUTUBE_PUBLISH_OPTIONS_REQUIRED' if platform == 'YouTube' else 'BROWSER_VISIBILITY_UNSUPPORTED'
            raise BrowserLaunchError(code, str(exc)) from exc
    project_root = _root(root)
    job_id = f"{_safe_part(platform).lower()}-{uuid4().hex[:12]}"
    job_directory = _job_dir(platform, job_id, project_root)
    job_directory.mkdir(parents=True, exist_ok=True)
    job: dict[str, Any] = {
        "job_id": job_id,
        "platform": platform,
        "account_key": account_key,
        "target": target,
        "auto_publish": bool(auto_publish),
        "runtime_mode": workflow_mode(),
        "title": "",
        "body": "",
        "thread": [],
        "hashtags": [],
        "image_paths": [],
        "video_path": None,
        "content_mode": "video",
    }
    if target=='publish':
        job['operations_policy_revision']=ensure_browser_action(project_root,account_key,'prepare_publish',content_id=str((content or {}).get('content_id') or ''))['revision']
    if visibility is not None:
        job['visibility_check'] = visibility
    if target == "publish":
        data = dict(content or {})
        job['content_id'] = str(data.get('content_id') or '')
        title = str(data.get("title", "")).strip()
        body = str(data.get("body", "")).strip()
        if not body:
            raise BrowserLaunchError("INVALID_BROWSER_CONTENT", "浏览器发布需要非空正文")
        job["title"] = title
        job["body"] = body
        thread = data.get("thread") if isinstance(data.get("thread"), list) else []
        job["thread"] = [str(item).strip() for item in thread if str(item).strip()][:25]
        job["hashtags"] = [str(item).strip() for item in data.get("hashtags", []) if str(item).strip()]
        assets = data.get("media_assets") if isinstance(data.get("media_assets"), list) else []
        image_uri_hashes = []
        for index, asset in enumerate(assets[:4]):
            if not isinstance(asset, Mapping):
                continue
            if asset.get("platform") not in {None, platform}:
                continue
            uri = str(asset.get("data_uri", ""))
            # The content studio intentionally returns an SVG placeholder
            # until the operator imports a Codex ImageGen or owned raster.
            # It is not a publishable media asset.  Ignore it here so a
            # text-only X/LinkedIn post can still use the browser route, while
            # retaining strict validation for real raster data URIs.
            if _IMAGE_DATA_URI.fullmatch(uri):
                job["image_paths"].append(_materialize_image(uri, job_directory / "media" / str(index + 1)))
                image_uri_hashes.append(sha256(uri.encode('utf-8')).hexdigest())
        if image_uri_hashes:
            job['image_data_uri_sha256'] = image_uri_hashes
        video = data.get("video") if isinstance(data.get("video"), Mapping) else data
        video_path = video.get("video_path") if isinstance(video, Mapping) else None
        video_url = video.get("video_url") if isinstance(video, Mapping) else None
        if not video_path and not video_url:
            # Callers may keep the path only at the top level while sending a
            # video metadata object (e.g. hotspot publish payloads).
            video_path = data.get("video_path")
            video_url = data.get("video_url")
        job['video_path'], integrity = _prepare_video(video_path or video_url, platform=platform, video=video,
                                                     resolve_registered_video=resolve_registered_video)
        if integrity is not None:
            job['video_integrity'] = integrity
        # 抖音 defaults to video publishing.  Its image-note (图文) composer is
        # still available, but only when the caller explicitly asks for it via
        # content_mode="image_note".
        explicit_mode = str(data.get("content_mode") or "").strip().lower()
        if explicit_mode == "image_note":
            if platform != "抖音":
                raise BrowserLaunchError(
                    "BROWSER_IMAGE_NOTE_UNSUPPORTED",
                    f"{platform} 浏览器发布暂不支持纯图文模式",
                )
            job["content_mode"] = "image_note"
            job["title"] = str(job.get("title") or "")[:30].strip()
        elif profile.supports_video and not job["video_path"]:
            raise BrowserLaunchError("BROWSER_VIDEO_REQUIRED", f"{platform} 浏览器发布需要服务端本地视频文件")
        if platform == 'YouTube':
            from .youtube import youtube_options
            try:
                job['youtube_options'] = youtube_options(data)
            except ValueError as exc:
                raise BrowserLaunchError('YOUTUBE_PUBLISH_OPTIONS_REQUIRED', str(exc)) from exc
    job_path = job_directory / "job.json"
    update_media_reference_json(project_root / '.local', job_path, lambda _: job)
    _write_status(platform, job_id, {
        "status": "browser_starting",
        "account_key": account_key,
        "target": target,
        **({'youtube_options': job['youtube_options']} if 'youtube_options' in job else {}),
        **({'visibility_check': visibility} if visibility is not None else {}),
        "auto_publish_requested": bool(auto_publish),
        "auto_publish_allowed": bool(auto_publish and development_direct_publish_enabled()),
        "url": profile.publish_url if target == "publish" else profile.home_url,
    }, project_root)
    script = project_root / "scripts" / "open-platform-session.py"
    command = [sys.executable, str(script), "--platform", platform, "--account-key", account_key, "--target", target, "--job", str(job_path.resolve()), "--job-id", job_id]
    if auto_publish:
        command.append("--auto-publish")
    creation_flags = 0
    if os.name == "nt":
        creation_flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
    if on_prepared is not None:
        on_prepared(job_id)
    try:
        process = subprocess.Popen(command, cwd=project_root, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=creation_flags)
    except (OSError, subprocess.SubprocessError) as exc:
        _write_status(platform, job_id, {"status": "failed", "error": str(exc), "launch_not_started": True}, project_root)
        raise BrowserLaunchError("BROWSER_LAUNCH_FAILED", str(exc)) from exc
    _write_status(platform, job_id, runtime_identity(process.pid), project_root)
    return {
        "job_id": job_id,
        "platform": platform,
        "account_key": account_key,
        "target": target,
        "pid": process.pid,
        "status": "browser_starting",
        "delivery_mode": "browser_automation",
        "auto_publish_requested": bool(auto_publish),
        "auto_publish_allowed": bool(auto_publish),
    }


__all__ = [
    "BrowserLaunchError",
    "launch_platform_session",
    "read_browser_launch_status",
    "read_platform_session_status",
    "session_dir",
]
