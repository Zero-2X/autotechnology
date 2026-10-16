"""Start persistent creator-workbench sessions and expose safe job status."""
from __future__ import annotations

import base64
import binascii
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any, Mapping
from uuid import uuid4

from .profiles import profile_for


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
    return _root(root) / ".local" / "browser-accounts" / "platforms" / _safe_part(platform) / _safe_part(account_key)


def _job_dir(platform: str, job_id: str, root: Path | None = None) -> Path:
    return _root(root) / ".local" / "platform-browser-jobs" / _safe_part(platform) / _safe_part(job_id)


def _status_path(platform: str, job_id: str, root: Path | None = None) -> Path:
    return _job_dir(platform, job_id, root) / "status.json"


def _write_status(platform: str, job_id: str, payload: Mapping[str, Any], root: Path | None = None) -> dict[str, Any]:
    path = _status_path(platform, job_id, root)
    path.parent.mkdir(parents=True, exist_ok=True)
    current = dict(payload)
    current.setdefault("platform", platform)
    current.setdefault("job_id", job_id)
    current.setdefault("updated_at", datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"))
    path.write_text(json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8")
    return current


def read_browser_launch_status(platform: str, job_id: str, root: Path | None = None) -> dict[str, Any]:
    path = _status_path(platform, job_id, root)
    if not path.exists():
        raise FileNotFoundError("browser launch job not found")
    return json.loads(path.read_text(encoding="utf-8"))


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
    return {"platform": platform, "account_key": account_key, **payload}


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


def _safe_video_path(value: object, *, platform: str) -> str | None:
    raw = str(value or "").strip()
    if not raw:
        return None
    if platform not in {"抖音", "YouTube", "TikTok"}:
        return None
    if raw.startswith(("http://", "https://")):
        raise BrowserLaunchError(
            "BROWSER_VIDEO_LOCAL_REQUIRED",
            "浏览器会话发布需要服务端本地视频文件；HTTPS 视频链接仅用于支持 URL 拉取的官方接口",
        )
    path = Path(raw).expanduser()
    if not path.is_file():
        raise BrowserLaunchError("BROWSER_VIDEO_NOT_FOUND", f"找不到服务端视频文件: {raw}")
    if path.stat().st_size <= 0 or path.stat().st_size > 4 * 1024 * 1024 * 1024:
        raise BrowserLaunchError("BROWSER_VIDEO_INVALID", "视频文件大小无效")
    return str(path.resolve())


def launch_platform_session(
    platform: str,
    account_key: str,
    *,
    target: str = "home",
    content: Mapping[str, Any] | None = None,
    auto_publish: bool = False,
    root: Path | None = None,
) -> dict[str, Any]:
    """Launch an isolated headed browser and queue one optional publish job."""
    profile = profile_for(platform)
    if target not in {"home", "publish"}:
        raise BrowserLaunchError("INVALID_BROWSER_TARGET", "target 必须是 home 或 publish")
    if not account_key or any(ch in account_key for ch in '\\/:*?"<>|'):
        raise BrowserLaunchError("INVALID_BROWSER_ACCOUNT", "平台账号标识无效")
    if auto_publish and target != "publish":
        raise BrowserLaunchError("INVALID_BROWSER_TARGET", "auto_publish 只能用于 publish")
    if auto_publish and os.environ.get("WORKFLOW_DEV_DIRECT_PUBLISH", "").strip().lower() not in {"1", "true", "yes"}:
        raise BrowserLaunchError("BROWSER_DIRECT_PUBLISH_DISABLED", "开发直发未启用；请在平台页面完成最后确认")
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
        "title": "",
        "body": "",
        "thread": [],
        "hashtags": [],
        "image_paths": [],
        "video_path": None,
    }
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
                job["image_paths"].append(_materialize_image(uri, job_directory / "media"))
        video = data.get("video") if isinstance(data.get("video"), Mapping) else data
        video_path = video.get("video_path") if isinstance(video, Mapping) else None
        video_url = video.get("video_url") if isinstance(video, Mapping) else None
        job["video_path"] = _safe_video_path(video_path or video_url, platform=platform)
        if profile.supports_video and not job["video_path"]:
            raise BrowserLaunchError("BROWSER_VIDEO_REQUIRED", f"{platform} 浏览器发布需要服务端本地视频文件")
        if platform == 'YouTube':
            from .youtube import youtube_options
            try:
                job['youtube_options'] = youtube_options(data)
            except ValueError as exc:
                raise BrowserLaunchError('YOUTUBE_PUBLISH_OPTIONS_REQUIRED', str(exc)) from exc
    job_path = job_directory / "job.json"
    job_path.write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_status(platform, job_id, {
        "status": "browser_starting",
        "account_key": account_key,
        "target": target,
        **({'youtube_options': job['youtube_options']} if 'youtube_options' in job else {}),
        "auto_publish_requested": bool(auto_publish),
        "auto_publish_allowed": bool(auto_publish and os.environ.get("WORKFLOW_DEV_DIRECT_PUBLISH", "").strip().lower() in {"1", "true", "yes"}),
        "url": profile.publish_url if target == "publish" else profile.home_url,
    }, project_root)
    script = project_root / "scripts" / "open-platform-session.py"
    command = [sys.executable, str(script), "--platform", platform, "--account-key", account_key, "--target", target, "--job", str(job_path.resolve()), "--job-id", job_id]
    if auto_publish:
        command.append("--auto-publish")
    creation_flags = 0
    if os.name == "nt":
        creation_flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
    try:
        process = subprocess.Popen(command, cwd=project_root, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=creation_flags)
    except (OSError, subprocess.SubprocessError) as exc:
        _write_status(platform, job_id, {"status": "failed", "error": str(exc)}, project_root)
        raise BrowserLaunchError("BROWSER_LAUNCH_FAILED", str(exc)) from exc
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
