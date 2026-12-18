"""Run one operator-owned creator-workbench browser job.

This runner is intentionally conservative: it fills only visible fields that
match a platform profile, never reads cookies or tokens, and reports
``draft_prepared`` when a selector changed or a final click cannot be proven.
Direct clicking is enabled only for the local development flag.
"""
from __future__ import annotations

import argparse
import asyncio
from contextlib import AsyncExitStack
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import sys
from tempfile import TemporaryDirectory
import time
import textwrap
from typing import Any, Iterable, Mapping


# When this file is launched by ``python scripts/open-platform-session.py``
# Python puts only ``scripts`` on ``sys.path``.  The runner imports the
# workspace adapters below, so add the project root before those imports.
_PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

try:
    from playwright.async_api import BrowserContext, Page, TimeoutError as PlaywrightTimeoutError, async_playwright
except ImportError:  # pragma: no cover - browser extras are optional in API-only deployments
    BrowserContext = Any  # type: ignore[misc,assignment]
    Page = Any  # type: ignore[misc,assignment]
    PlaywrightTimeoutError = TimeoutError
    async_playwright = None  # type: ignore[assignment]

from adapters.platform_browser.operator import (
    BrowserLaunchError, _write_status, read_browser_launch_status,
    claim_session_dir, validate_browser_job,
)
from adapters.platform_browser.profiles import PlatformBrowserProfile, profile_for
from adapters.platform_browser.state import update_json, merge_session, runtime_identity, POST_SUBMIT
from packages.local_state.media_coordination import update_media_reference_json
from modules.operations import OperationsPolicyStore
from modules.operations.account_health import OperationBlocked, ensure_browser_action, observe_browser_health, platform_risk_notice
from modules.operations.runtime import development_direct_publish_enabled
from adapters.platform_browser.youtube import prepare_youtube_visibility, verify_youtube_visibility, YouTubePreparationError
from adapters.platform_browser.visibility import visibility_request


def _project_root() -> Path:
    return _PROJECT_ROOT


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _installed_chromium() -> str | None:
    try:
        import playwright  # type: ignore

        roots = [Path(playwright.__file__).resolve().parents[4] / "ms-playwright", Path.home() / "AppData" / "Local" / "ms-playwright"]
    except (ImportError, OSError):
        roots = [Path.home() / "AppData" / "Local" / "ms-playwright"]
    for root in roots:
        if not root.exists():
            continue
        candidates = sorted(root.glob("chromium-*/chrome-win*/chrome.exe"), reverse=True)
        if candidates:
            return str(candidates[0])
    return None


def _write_session(
    platform: str,
    account_key: str,
    *,
    url: str,
    status: str,
    root: Path,
    browser_running: bool = True,
    last_publish_job_id: str | None = None,
    last_publish_status: str | None = None,
    auth_evidence: str | None = None,
) -> None:
    directory = claim_session_dir(platform, account_key, root)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "session.json"
    payload: dict[str, Any] = {
        "platform": platform,
        "account_key": account_key,
        "status": status,
        "url": url,
        "connected_at": _now(),
        "browser_running": bool(browser_running),
        **runtime_identity(),
    }
    if last_publish_job_id is not None:
        payload["last_publish_job_id"] = str(last_publish_job_id)
    if last_publish_status is not None:
        payload["last_publish_status"] = str(last_publish_status)
        payload["last_publish_at"] = payload["connected_at"]
    if auth_evidence is not None:
        payload["auth_evidence"] = str(auth_evidence)
    elif status == 'login_required':
        payload['auth_evidence'] = ''
    update_json(path, lambda previous: merge_session(previous, payload))


async def _visible_locator(page: Page, selectors: Iterable[str]):
    for selector in selectors:
        try:
            locator = page.locator(selector).first
            if await locator.count() and await locator.is_visible():
                return locator
        except Exception:
            continue
    return None


async def _fill_first(page: Page, selectors: Iterable[str], value: str, *, label: str, required: bool = False) -> bool:
    if not value:
        return False
    locator = await _visible_locator(page, selectors)
    if locator is None:
        if required:
            raise RuntimeError(f"未找到可填写的{label}字段；平台页面可能已更新，请在官方页面手动完成")
        return False
    try:
        await locator.fill(value, timeout=8_000)
    except Exception:
        await locator.click()
        await locator.press("Control+A")
        await locator.type(value, delay=2)
    return True


async def _fill_indexed(page: Page, selectors: Iterable[str], value: str, index: int, *, label: str) -> bool:
    """Fill the indexed composer in a multi-post editor."""
    if not value:
        return False
    for selector in selectors:
        try:
            locators = page.locator(selector)
            count = await locators.count()
            if count <= index:
                continue
            locator = locators.nth(index)
            if not await locator.is_visible():
                continue
            try:
                await locator.fill(value, timeout=8_000)
            except Exception:
                await locator.click()
                await locator.press("Control+A")
                await locator.type(value, delay=2)
            return True
        except Exception:
            continue
    raise RuntimeError(f"未找到 X Thread 的第 {index + 1} 条正文框；请在官方页面手动完成")


def _looks_like_login_page(url: str, text: str) -> bool:
    """Detect common logged-out creator-center surfaces without reading credentials."""
    normalized_url = str(url or "").lower()
    normalized_text = str(text or "").lower()
    # TikTok Studio and the Douyin creator centre can silently fall back to
    # their public home shell instead of returning a ``/login`` redirect.
    # Those roots are not authenticated creator workspaces, so keep the
    # account in the login handoff until the operator completes sign-in.
    url_without_query = normalized_url.split("?", 1)[0].rstrip("/")
    if url_without_query in {"https://www.tiktok.com", "https://creator.douyin.com"}:
        return True
    # Creator centers do not share one login URL shape.  In particular,
    # YouTube redirects to ``accounts.google.com/.../signin`` and X uses
    # ``/i/jf/onboarding/web?...mode=login``.  Treat those URL markers as
    # an authentication wall so a logged-out session is never persisted as
    # connected and sent into a publish job.
    login_url_markers = ("/login", "/signin", "signin/", "sign-in", "mode=login", "onboarding/web")
    # Some creator centres render the login form on the same URL as the
    # uploader.  A generic workspace word can therefore be present while the
    # operator is still logged out.  These labels are specific to the visible
    # sign-in form and keep the session marker honest.
    login_text_markers = (
        "sign in", "log in", "登录界面", "扫码登录", "验证码登录", "密码登录",
        "登录即代表", "请输入手机号", "请输入验证码", "快速登录", "我是创作者",
        "登录/注册", "创作者登录", "mcn机构登录", "如何扫码",
    )
    return any(marker in normalized_url for marker in login_url_markers) or any(
        marker in normalized_text for marker in login_text_markers
    )


def _douyin_login_form_present(text: str) -> bool:
    """Reference xhs_auto rule: two login labels or phone+code inputs."""
    normalized = str(text or "").lower()
    markers = ("扫码登录", "验证码登录", "密码登录", "登录/注册", "创作者登录",
               "mcn机构登录", "如何扫码")
    if sum(1 for marker in markers if marker in normalized) >= 2:
        return True
    return ("手机号" in normalized and "验证码" in normalized)


async def _douyin_login_form_on_page(page: Page) -> bool:
    """Check login form labels plus DOM inputs (xhs_auto detection)."""
    try:
        text = await page.locator("body").inner_text(timeout=1_000)
    except Exception:
        text = ""
    if _douyin_login_form_present(text):
        return True
    try:
        return bool(await page.evaluate(
            """() => !!document.querySelector('input[placeholder*="手机号"]')
                    && !!document.querySelector('input[placeholder*="验证码"]')"""
        ))
    except Exception:
        return False


async def _fill_x_thread(page: Page, profile: PlatformBrowserProfile, parts: list[str]) -> None:
    """Fill an X thread, adding composer rows through the official UI."""
    for index, part in enumerate(parts):
        if index:
            if not await _click_first(page, profile.thread_add_buttons):
                raise RuntimeError("未找到 X 的添加帖子按钮；请在官方页面手动完成 Thread")
            await page.wait_for_timeout(500)
        await _fill_indexed(page, profile.text_inputs or profile.body_inputs, part, index, label="Thread 正文")


def _append_x_hashtags(parts: list[str], hashtags: list[str]) -> list[str]:
    """Keep the final X post within the ordinary 280-character composer limit."""
    if not hashtags:
        return parts
    suffix = "\n\n" + " ".join(hashtags)
    if len(parts[-1]) + len(suffix) <= 280:
        parts[-1] = (parts[-1] + suffix).strip()
        return parts
    last = parts.pop()
    available = max(40, 280 - len(suffix))
    parts.append(last[:available].rstrip())
    remainder = last[available:].strip()
    if remainder:
        parts.append(remainder)
    parts[-1] = (parts[-1] + suffix).strip()
    return parts


async def _upload_first(page: Page, selectors: Iterable[str], path: str, *, required: bool = False) -> bool:
    if not path:
        return False
    for selector in selectors:
        try:
            locator = page.locator(selector).first
            if await locator.count():
                await locator.set_input_files(path, timeout=15_000)
                return True
        except Exception:
            continue
    if required:
        raise RuntimeError("未找到平台视频/媒体上传控件；请在官方页面手动选择文件")
    return False


def _stage_verified_video(path: str, integrity: Mapping[str, Any], directory: str) -> str:
    """Copy exactly the recorded bytes into a job-local temporary upload file."""
    source = Path(path)
    target = Path(directory) / source.name
    remaining = integrity['size_bytes']
    digest = sha256()
    for part in (source, *source.parents):
        if part.is_symlink() or part.is_junction():
            raise OSError('视频路径包含链接或目录联接')
    if not source.is_file():
        raise OSError('视频文件缺失或类型无效')
    with source.open('rb') as reader, target.open('xb') as writer:
        info = os.fstat(reader.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size != remaining:
            raise OSError('视频文件与已核验记录不一致')
        while remaining:
            chunk = reader.read(min(1024 * 1024, remaining))
            if not chunk:
                raise OSError('视频复制期间文件变短')
            writer.write(chunk)
            digest.update(chunk)
            remaining -= len(chunk)
        if reader.read(1) or digest.hexdigest() != integrity['sha256']:
            raise OSError('视频字节与已核验记录不一致')
    return str(target)


async def _write_page_diagnostics(page: Page, job_directory: Path, *, stage: str) -> dict[str, str]:
    """Save bounded, non-secret browser evidence for selector maintenance.

    The artifact intentionally contains only the current URL, visible text,
    and input metadata.  It never reads cookies, storage, request headers, or
    tokens.  A screenshot is useful for creator centres whose uploader is
    mounted only after an account-specific UI transition.
    """
    safe_stage = "".join(ch if ch.isalnum() or ch in {"-", "_"} else "-" for ch in str(stage or "probe"))[:48] or "probe"
    diagnostics_dir = job_directory / "diagnostics"
    prefix = diagnostics_dir / safe_stage
    payload: dict[str, Any] = {"url": page.url, "stage": safe_stage}
    try:
        payload["visible_text"] = (await page.locator("body").inner_text(timeout=2_000))[:12_000]
    except Exception:
        payload["visible_text"] = ""
    try:
        payload["inputs"] = await page.locator("input,textarea,[contenteditable='true']").evaluate_all(
            "els => els.map((e,i)=>({i,tag:e.tagName,type:e.type||'',accept:e.accept||'',placeholder:e.placeholder||'',aria:e.getAttribute('aria-label')||'',name:e.name||'',visible:!!(e.offsetWidth||e.offsetHeight||e.getClientRects().length)})).slice(0,120)"
        )
    except Exception:
        payload["inputs"] = []
    json_path = prefix.with_suffix(".json")
    local_dir = _project_root() / '.local'
    if json_path.absolute().is_relative_to(local_dir / 'platform-browser-jobs'):
        update_media_reference_json(local_dir, json_path, lambda _: payload)
    else:
        diagnostics_dir.mkdir(parents=True, exist_ok=True)
        json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    screenshot_path = prefix.with_suffix(".png")
    try:
        await page.screenshot(path=str(screenshot_path), full_page=False)
        payload["screenshot"] = str(screenshot_path.resolve())
    except Exception:
        pass
    payload["json"] = str(json_path.resolve())
    return {key: str(value) for key, value in payload.items() if key in {"json", "screenshot"}}


async def _upload_many(page: Page, selectors: Iterable[str], paths: list[str]) -> bool:
    """Set all image attachments in one input operation when supported."""
    if not paths:
        return False
    for selector in selectors:
        try:
            locator = page.locator(selector).first
            if await locator.count():
                await locator.set_input_files(paths, timeout=15_000)
                return True
        except Exception:
            # A single-file input cannot accept a list; preserve the first
            # attachment rather than repeatedly replacing the selected file.
            try:
                locator = page.locator(selector).first
                if await locator.count():
                    await locator.set_input_files(paths[0], timeout=15_000)
                    return True
            except Exception:
                continue
    return False


def _image_paths_for_job(profile: PlatformBrowserProfile, paths: Iterable[object],
                         *, content_mode: str = "video") -> list[str]:
    """Return image attachments that can safely share the platform file input.

    Video creator centres often reuse a generic ``input[type=file]`` element.
    A second ``set_input_files`` call would replace the video selected above,
    so video profiles deliberately receive no image attachments here unless the
    job explicitly requests image-note mode (抖音 图文).
    """
    if profile.supports_video and content_mode != "image_note":
        return []
    return [str(path) for path in paths if str(path).strip()][:4]


async def _click_first(page: Page, selectors: Iterable[str]) -> bool:
    for selector in selectors:
        try:
            locator = page.locator(selector).first
            if await locator.count() and await locator.is_visible() and await locator.is_enabled():
                await locator.click(timeout=8_000)
                return True
        except Exception:
            continue
    return False


async def _submit_first(page: Page, selectors: Iterable[str], *, before_click=None) -> bool:
    """Click a visible submit button; any click error has an unknown outcome."""
    for selector in selectors:
        try:
            locators = page.locator(selector)
            count = await locators.count()
        except Exception:
            continue
        for index in range(count):
            locator = locators.nth(index)
            try:
                ready = await locator.is_visible() and await locator.is_enabled()
            except Exception:
                continue
            if ready:
                if before_click:
                    before_click()
                await locator.click(timeout=8_000)
                return True
    return False


async def _upload_with_media_entry(
    page: Page,
    profile: PlatformBrowserProfile,
    paths: list[str],
) -> bool:
    """Upload images, opening a composer media panel once when necessary.

    X and LinkedIn occasionally mount their file input only after the visible
    media button is pressed.  Keep the direct input path first because it is
    less disruptive, then try each conservative profile entry step once.
    """
    if not paths:
        return False
    if await _upload_many(page, profile.file_inputs, paths):
        return True
    for entry_step in profile.media_entry_steps:
        if not await _click_first(page, entry_step):
            continue
        await page.wait_for_timeout(600)
        if await _upload_many(page, profile.file_inputs, paths):
            return True
    return False


def _authenticated_workspace_evidence(profile: PlatformBrowserProfile, url: str, text: str) -> str | None:
    """Return a small positive marker before a session is called connected.

    A creator upload URL can render a public shell while logged out.  The
    runner therefore records a positive workspace label for the two platforms
    that are known to do this instead of treating a successful navigation as
    authentication evidence.
    """
    if _looks_like_login_page(url, text):
        return None
    normalized = str(text or "").lower()
    markers = profile.workspace_markers
    if not markers:
        return "login_probe_passed"
    return next((marker for marker in markers if marker in normalized), None)


# Creator-centre labels from the live Douyin upload page (2026-12) plus the
# reference xhs_auto set.  The current top bar reads 作品发布 / 首页 / 内容管理 /
# 数据中心 / 收入变现 / 创作服务, which only hits two of the old reference
# labels; keep both sets and require >=4 matches.
_DOUYIN_STRONG_MARKERS = (
    "作品发布", "首页", "内容管理", "数据中心", "收入变现", "创作服务",
    "发布视频", "发布图文", "创作中心", "高清发布", "互动管理", "变现中心",
)


async def _douyin_logged_in(page: Page) -> str | None:
    """Reference xhs_auto rule: no login form and >=4 creator-centre labels."""
    if await _douyin_login_form_on_page(page):
        return None
    try:
        text = await page.locator("body").inner_text(timeout=1_000)
    except Exception:
        return None
    hits = [marker for marker in _DOUYIN_STRONG_MARKERS if marker in text]
    if len(hits) >= 4:
        return hits[0]
    return None


async def _wait_for_login(page: Page, profile: PlatformBrowserProfile, seconds: int = 900) -> str | None:
    """Keep the headed login handoff available long enough for OTP/CAPTCHA steps."""
    deadline = time.monotonic() + seconds
    consecutive = 0
    # Douyin's creator centre renders a public shell with workspace labels
    # before the login wall appears, so a single early marker is not proof of
    # sign-in.  Use the reference page-state rule (no login form plus creator
    # centre labels) and require it to hold across polls after the page
    # settles.
    if profile.platform == "抖音":
        await asyncio.sleep(4)
    while time.monotonic() < deadline:
        url = page.url.lower()
        if profile.platform == "抖音":
            evidence = await _douyin_logged_in(page)
            if evidence:
                consecutive += 1
                if consecutive >= 3:
                    return evidence
            else:
                consecutive = 0
            await asyncio.sleep(1)
            continue
        try:
            text = (await page.locator("body").inner_text(timeout=1_000)).lower()
        except Exception:
            text = ""
        evidence = _authenticated_workspace_evidence(profile, url, text)
        if evidence:
            return evidence
        await asyncio.sleep(1)
    return None


async def _close_publishing_context(context, args, root):
    await context.close()
    if args.target == 'publish':
        _write_status(args.platform,args.job_id,{'browser_context_closed':True},root)


_PROFILE_BUSY_MARKERS = (
    'target page, context or browser has been closed',
    'processsingleton',
    'user data directory is already in use',
    'profile appears to be in use',
)


async def _launch_persistent_context(runtime, profile_dir: Path, launch: dict[str, Any],
                                     *, attempts: int = 10, delay: float = 2.0):
    """Launch a persistent profile, backing off while another task closes it.

    A publish job started right after a login handoff can race the previous
    Chromium's profile teardown on Windows; Chrome exits with code 21 and
    Playwright reports the target closed.  Retrying after a short wait avoids
    surfacing a false failure to the operator.
    """
    last_error: Exception | None = None
    for attempt in range(max(1, attempts)):
        try:
            return await runtime.chromium.launch_persistent_context(str(profile_dir), **launch)
        except Exception as exc:
            message = str(exc).lower()
            if not any(marker in message for marker in _PROFILE_BUSY_MARKERS):
                raise
            last_error = exc
            if attempt + 1 >= attempts:
                break
            await asyncio.sleep(delay)
    assert last_error is not None
    raise BrowserLaunchError(
        'BROWSER_PROFILE_BUSY',
        '浏览器的专用会话正在被另一个任务关闭或使用，请等窗口完全关闭后重试',
    ) from last_error


async def _run(args: argparse.Namespace) -> int:
    root = _project_root()
    profile = profile_for(args.platform)
    job = json.loads(Path(args.job).read_text(encoding="utf-8")) if args.job else {}
    status_path = root / ".local" / "platform-browser-jobs" / args.platform.replace("/", "-") / args.job_id / "status.json"
    # The operator module sanitizes directory names; derive the actual path by
    # reading the pre-created status file instead of exposing a second format.
    submission_started = False
    auth_evidence: str | None = None
    current_url = profile.publish_url if args.target == "publish" else profile.home_url
    try:
        initial = read_browser_launch_status(args.platform, args.job_id, root)
    except FileNotFoundError:
        initial = {"status": "browser_starting"}

    def status(value: str, **extra: Any) -> None:
        _write_status(args.platform, args.job_id, {"status": value, **runtime_identity(), **extra, "updated_at": _now()}, root)

    if initial.get('status') in POST_SUBMIT | {'draft_prepared'} or initial.get('requires_requery'):
        return 2

    try:
        if args.job or args.target == 'publish':
            validate_browser_job(job, platform=args.platform, account_key=args.account_key, job_id=args.job_id, target=args.target)
        if initial.get('account_key', args.account_key) != args.account_key:
            raise BrowserLaunchError('BROWSER_IDENTITY_MISMATCH', '浏览器任务回执与账号不一致')
        if args.target == 'publish':
            ensure_browser_action(root,args.account_key,'prepare_publish',content_id=str(job.get('content_id') or ''),minimum_revision=job.get('operations_policy_revision',0))
            _write_status(args.platform, args.job_id, {'visibility_check': visibility_request(args.platform, job)}, root)
        profile_dir = claim_session_dir(args.platform, args.account_key, root)
    except OperationBlocked as exc:
        status('operator_action_required',error=str(exc),submission_not_attempted=True,requires_requery=False)
        return 2
    except BrowserLaunchError as exc:
        status('failed', error=exc.code, message=str(exc))
        return 2
    except ValueError as exc:
        status('failed', error='BROWSER_VISIBILITY_INVALID', message=str(exc))
        return 2

    if async_playwright is None:
        status("failed", error="未安装 Playwright 浏览器依赖")
        return 2
    executable = _installed_chromium()
    launch: dict[str, Any] = {"headless": False, "viewport": {"width": 1440, "height": 960}}
    if executable:
        launch["executable_path"] = executable
    try:
        async with AsyncExitStack() as upload_files, async_playwright() as runtime:
            context: BrowserContext = await _launch_persistent_context(runtime, profile_dir, launch)
            page = context.pages[0] if context.pages else await context.new_page()
            current_url = page.url or profile.home_url
            status("browser_running", url=current_url, profile=str(profile_dir.resolve()))
            _write_session(args.platform, args.account_key, url=current_url, status="browser_running", root=root)
            await page.goto(profile.publish_url if args.target == "publish" else profile.home_url, wait_until="domcontentloaded", timeout=45_000)
            await page.wait_for_timeout(1_200)
            # Do not report a connected account merely because the initial
            # navigation completed.  Some creator centres render their login
            # wall after the first response, so the login probe must finish
            # before the session becomes connected.
            current_url = page.url
            _write_session(args.platform, args.account_key, url=current_url, status="browser_running", root=root)
            auth_evidence = await _wait_for_login(page, profile)
            if not auth_evidence:
                observe_browser_health(root,args.account_key,'login_required','专用浏览器需要重新登录')
                current_url = page.url
                diagnostics = await _write_page_diagnostics(
                    page,
                    root / ".local" / "platform-browser-jobs" / args.platform.replace("/", "-") / args.job_id,
                    stage="login-required",
                )
                _write_session(args.platform, args.account_key, url=current_url, status="login_required", root=root)
                status("login_required", url=current_url, error="请在独立浏览器窗口完成登录后重试发布", **diagnostics)
                await asyncio.sleep(3)
                await _close_publishing_context(context,args,root)
                _write_session(args.platform, args.account_key, url=current_url, status="login_required", root=root, browser_running=False)
                return 0
            observe_browser_health(root,args.account_key,'healthy','已观察到官方工作台登录标记')
            if args.target == "home":
                # The home target is a login handoff, not a long-lived worker.
                # Keeping Chromium open would hold the persistent profile lock
                # and make the next publish job fail to start on Windows. Once
                # the operator finishes login, persist the session and close
                # this short-lived window so publishing can reuse the profile.
                current_url = page.url
                # Report connected only after the window is actually closed:
                # writing it first lets the desk start a publish job while the
                # old Chromium still holds the profile lock on Windows.
                status("closing_window", url=current_url, message="登录完成，正在关闭登录窗口；关闭后即可开始发布")
                await page.wait_for_timeout(1_500)
                await _close_publishing_context(context,args,root)
                await asyncio.sleep(1.5)
                _write_session(args.platform, args.account_key, url=current_url, status="connected", root=root, browser_running=False, auth_evidence=auth_evidence)
                status("connected", url=current_url, message="登录完成，会话已保存；窗口已关闭，可直接开始发布")
                return 0
            for entry_step in profile.entry_steps:
                if await _click_first(page, entry_step):
                    await page.wait_for_timeout(900)
            body = str(job.get("body") or "").strip()
            hashtags = [str(tag).strip() for tag in job.get("hashtags", []) if str(tag).strip()]
            # Douyin topics are chosen through its own 「#添加话题」 suggestion
            # popup so they become real topic nodes with the # marker; never
            # append them as plain text to the description.
            text = body if args.platform == "抖音" else (
                body + (("\n\n" + " ".join(hashtags)) if hashtags else "")
            )
            if args.platform == "X":
                raw_thread = [str(item).strip() for item in job.get("thread", []) if str(item).strip()]
                parts = raw_thread or [part.strip() for part in textwrap.wrap(body, width=270, break_long_words=False, break_on_hyphens=False) if part.strip()]
                if not parts:
                    parts = [text]
                parts = _append_x_hashtags(parts, hashtags)
                if len(parts) > 1:
                    await _fill_x_thread(page, profile, parts)
                else:
                    await _fill_first(page, profile.text_inputs or profile.body_inputs, parts[0], label="正文", required=True)
            elif args.platform == "抖音" and str(job.get("content_mode") or "") == "image_note":
                from adapters.douyin.image_note import prepare_douyin_image_note
                images = [str(path) for path in job.get("image_paths", []) if str(path).strip()]
                if not images:
                    diagnostics = await _write_page_diagnostics(
                        page,
                        root / ".local" / "platform-browser-jobs" / args.platform / args.job_id,
                        stage="image-note-no-images",
                    )
                    status("operator_action_required", url=page.url,
                           error="抖音图文发布需要本地配图；请在产出稿导入配图后重试", **diagnostics)
                    await _keep_open(context, max_seconds=900)
                    return 0
                result = await prepare_douyin_image_note(
                    page,
                    title=str(job.get("title") or ""),
                    body=body,
                    images=images,
                    topics=hashtags,
                )
                media_count = len(images)
                await _write_page_diagnostics(
                    page,
                    root / ".local" / "platform-browser-jobs" / args.platform / args.job_id,
                    stage="prepared",
                )
                status("draft_prepared", url=page.url, message="已填入平台页面，等待发布确认",
                       media_count=media_count, topics=result.get("topics", []),
                       content_mode="image_note")
                await _keep_open(context, max_seconds=1_800)
                return 0
            elif args.platform in {"抖音", "YouTube", "TikTok"}:
                video_path = str(job.get("video_path") or "")
                if video_path.startswith("https://"):
                    diagnostics = await _write_page_diagnostics(
                        page,
                        root / ".local" / "platform-browser-jobs" / args.platform.replace("/", "-") / args.job_id,
                        stage="https-video-requires-local-file",
                    )
                    status("operator_action_required", url=page.url, error="浏览器上传暂不直接拉取 HTTPS 视频，请下载到服务端后重试", **diagnostics)
                    await _keep_open(context, max_seconds=900)
                    return 0
                if getattr(args, 'resume', False):
                    if args.platform != '抖音':
                        raise RuntimeError('恢复发布当前仅支持抖音待验证草稿')
                    await _click_first(page, ("text=继续编辑",))
                else:
                    try:
                        await page.locator(','.join(profile.file_inputs)).first.wait_for(state='attached', timeout=45000)
                    except PlaywrightTimeoutError:
                        diagnostics = await _write_page_diagnostics(page, root / '.local/platform-browser-jobs' / args.platform / args.job_id, stage='uploader-not-ready')
                        status('operator_action_required', url=page.url, error='视频上传页面尚未加载完成，请在专用窗口查看提示', **diagnostics)
                        await _keep_open(context, max_seconds=900)
                        return 0
                    if 'video_integrity' in job:
                        try:
                            directory = upload_files.enter_context(TemporaryDirectory(prefix='akagent-upload-', ignore_cleanup_errors=True))
                            video_path = await asyncio.to_thread(_stage_verified_video, video_path, job['video_integrity'], directory)
                        except OSError as exc:
                            await _close_publishing_context(context, args, root)
                            raise BrowserLaunchError('BROWSER_VIDEO_INTEGRITY_FAILED', '上传前无法核验视频副本，请核对素材后重试') from exc
                    await _upload_first(page, profile.file_inputs, video_path, required=True)
                # Upload processing can mount the editor much later than the
                # file input event. Never submit an empty uploader/navigation.
                editor_deadline = time.monotonic() + 90
                while time.monotonic() < editor_deadline:
                    if await _visible_locator(page, profile.body_inputs):
                        break
                    await page.wait_for_timeout(1_000)
                if getattr(args, 'resume', False):
                    title_field = await _visible_locator(page, profile.title_inputs)
                    if title_field is None or await title_field.input_value() != str(job.get('title') or ''):
                        raise RuntimeError('恢复草稿与原任务标题不一致，未继续发布')
                await _fill_first(page, profile.title_inputs, str(job.get("title") or ""), label="标题", required=args.platform == "抖音")
                await _fill_first(page, profile.body_inputs, text, label="描述", required=True)
                if args.platform == "抖音":
                    # Topics go through Douyin's own suggestion popup so each
                    # one becomes a real #话题 node (not plain text).
                    try:
                        from adapters.douyin.topics import add_douyin_topics
                        await add_douyin_topics(page, hashtags)
                    except Exception:
                        pass
                    # AI-assisted hotspot content: tick the official
                    # 「内容由AI生成」 self-declaration when the page offers it.
                    try:
                        from adapters.douyin.declaration import select_ai_declaration
                        await select_ai_declaration(page)
                    except Exception:
                        pass
            else:
                await _fill_first(page, profile.text_inputs or profile.body_inputs, text, label="正文", required=True)
            image_paths = _image_paths_for_job(profile, job.get("image_paths", []),
                                               content_mode=str(job.get("content_mode") or "video"))
            if image_paths and not await _upload_with_media_entry(page, profile, image_paths):
                diagnostics = await _write_page_diagnostics(
                    page,
                    root / ".local" / "platform-browser-jobs" / args.platform.replace("/", "-") / args.job_id,
                    stage="image-input-missing",
                )
                status("operator_action_required", url=page.url, error="未找到图片上传控件；请在官方页面打开媒体入口后手动选择配图", **diagnostics)
                await _keep_open(context, max_seconds=900)
                return 0
            media_count = len(image_paths) + int(bool(job.get("video_path")))
            if args.platform == 'YouTube':
                try:
                    visibility = await prepare_youtube_visibility(page, job)
                except (YouTubePreparationError, ValueError) as exc:
                    diagnostics = await _write_page_diagnostics(page, root / '.local/platform-browser-jobs' / args.platform / args.job_id, stage='youtube-wizard-blocked')
                    status('operator_action_required', url=page.url, error=str(exc), submitted=False, **diagnostics)
                    await _keep_open(context, max_seconds=900)
                    return 0
                status('visibility_prepared', url=page.url, **visibility,
                       visibility_check={'requested': visibility['visibility'], 'observed': visibility['visibility'], 'verified': True, 'scope': 'composer_only'})
            await _write_page_diagnostics(page, root / ".local" / "platform-browser-jobs" / args.platform.replace("/", "-") / args.job_id, stage="prepared")
            status("draft_prepared", url=page.url, message="已填入平台页面，等待发布确认", media_count=media_count)
            direct = bool(args.auto_publish and initial.get("auto_publish_allowed") and development_direct_publish_enabled(job_mode=job.get('runtime_mode')))
            if not direct:
                await _keep_open(context, max_seconds=1_800)
                return 0
            # Recheck the current policy immediately before the side effect:
            # upload time or an operator pause may have changed eligibility.
            state_file = root / '.local/workflow-state.json'
            saved_state = json.loads(state_file.read_text(encoding='utf-8')).get('state', {}) if state_file.exists() else {}
            guard = OperationsPolicyStore(root / '.local/operations-policy.json').guard(action='publish',
                account_key=args.account_key, state=saved_state, content_id=str(job.get('content_id') or ''), development_direct_publish=direct)
            if not guard['allowed']:
                status('operator_action_required', error='；'.join(guard['reasons']), url=page.url, submitted=False)
                await _close_publishing_context(context,args,root)
                return 0
            youtube_submit = None
            if args.platform == 'YouTube':
                try:
                    youtube_submit, visibility_check = await verify_youtube_visibility(page, job)
                    status('visibility_prepared', visibility_check=visibility_check)
                except (YouTubePreparationError, ValueError) as exc:
                    status('operator_action_required', error='提交前可见范围检查未通过：' + str(exc), submitted=False,
                           visibility_check=visibility_request(args.platform, job))
                    await _close_publishing_context(context,args,root)
                    return 0
            submission_started = True
            status('submitting_publish', url=page.url)
            def final_publish_check():
                ensure_browser_action(root,args.account_key,'publish',content_id=str(job.get('content_id') or ''),
                    development_direct=direct,minimum_revision=job.get('operations_policy_revision',0))
            if youtube_submit is not None:
                final_publish_check()
                await youtube_submit.click(timeout=8_000)
                clicked = True
            else:
                clicked = await _submit_first(page, profile.submit_buttons,before_click=final_publish_check)
            if not clicked:
                submission_started = False
                diagnostics = await _write_page_diagnostics(
                    page,
                    root / ".local" / "platform-browser-jobs" / args.platform.replace("/", "-") / args.job_id,
                    stage="submit-button-missing",
                )
                status("draft_prepared", url=page.url, error="未找到可确认的发布按钮；请在官方页面检查字段后点击",
                       submission_not_attempted=True, requires_requery=False, **diagnostics)
                await _keep_open(context, max_seconds=900)
                return 0
            await page.wait_for_timeout(2_500)
            try:
                visible_text = (await page.locator("body").inner_text(timeout=2_000)).lower()
            except Exception:
                visible_text = ""
            if await platform_risk_notice(page):
                store=OperationsPolicyStore(root / '.local/operations-policy.json')
                store.observe_health(args.account_key,'restricted',reason='平台页面出现账号风险提示，需核实后恢复')
                diagnostics=await _write_page_diagnostics(page, root / '.local/platform-browser-jobs' / args.platform / args.job_id, stage='account-risk')
                status('operator_action_required', error='平台出现账号风险提示，已停用该账号自动操作', url=page.url, requires_requery=True, **diagnostics)
                await _close_publishing_context(context,args,root)
                return 0
            if any(marker in visible_text for marker in ('接收短信验证码', '为确保是本人操作', '安全验证', '请完成验证')):
                observe_browser_health(root,args.account_key,'verification_required','平台要求本人完成验证，请在原窗口处理')
                diagnostics = await _write_page_diagnostics(page, root / '.local/platform-browser-jobs' / args.platform / args.job_id, stage='verification-required')
                status('verification_required', url=page.url, submitted=False, published=False, requires_requery=True,
                       message='平台要求本人验证，请在此专用窗口完成；无需向后台提供验证码', **diagnostics)
                deadline=time.monotonic()+900
                while time.monotonic()<deadline and context.pages:
                    await page.wait_for_timeout(2000)
                    visible_text=(await page.locator('body').inner_text()).lower()
                    if any(marker.lower() in visible_text or marker.lower() in page.url.lower() for marker in profile.success_markers):
                        break
            success = any(marker.lower() in visible_text or marker.lower() in page.url.lower() for marker in profile.success_markers)
            outcome_status = "publish_submitted" if success else "submitted_unknown"
            current_url = page.url
            diagnostics = await _write_page_diagnostics(
                page,
                root / ".local" / "platform-browser-jobs" / args.platform.replace("/", "-") / args.job_id,
                stage="submitted",
            )
            status(outcome_status, url=current_url, submitted=True, published=False, requires_requery=True,
                   success_signal=success, **diagnostics)
            await page.wait_for_timeout(5_000)
            await _close_publishing_context(context,args,root)
            _write_session(
                args.platform,
                args.account_key,
                 url=current_url,
                status="connected",
                root=root,
                browser_running=False,
                last_publish_job_id=args.job_id,
                last_publish_status=outcome_status,
                auth_evidence=auth_evidence,
            )
            return 0
    except (PlaywrightTimeoutError, RuntimeError, OSError, ValueError) as exc:
        diagnostics: dict[str, str] = {}
        try:
            job_directory = root / ".local" / "platform-browser-jobs" / args.platform.replace("/", "-") / args.job_id
            if "page" in locals() and page:
                diagnostics = await _write_page_diagnostics(page, job_directory, stage="error")
        except Exception:
            diagnostics = {}
        final_status = "submitted_unknown" if submission_started else "failed"
        error = {'error': str(exc)}
        if isinstance(exc, BrowserLaunchError) and exc.code == 'BROWSER_VIDEO_INTEGRITY_FAILED':
            error = {'error': exc.code, 'message': str(exc), 'submission_not_attempted': True}
        elif isinstance(exc, BrowserLaunchError) and exc.code == 'BROWSER_PROFILE_BUSY':
            error = {'error': exc.code, 'message': str(exc), 'submission_not_attempted': True}
        status(final_status, requires_requery=submission_started, url=current_url, **error, **diagnostics)
        _write_session(args.platform, args.account_key, url=current_url, status="connected" if auth_evidence else "login_required",
                       root=root, browser_running=False, last_publish_job_id=args.job_id,
                       last_publish_status=final_status, auth_evidence=auth_evidence)
        return 1
    except OperationBlocked as exc:
        submission_started=False
        status('operator_action_required',error=str(exc),submission_not_attempted=True,requires_requery=False)
        return 0
    except Exception as exc:  # pragma: no cover - defensive boundary for browser versions
        diagnostics = {}
        try:
            job_directory = root / ".local" / "platform-browser-jobs" / args.platform.replace("/", "-") / args.job_id
            if "page" in locals() and page:
                diagnostics = await _write_page_diagnostics(page, job_directory, stage="runner-error")
        except Exception:
            diagnostics = {}
        final_status = "submitted_unknown" if submission_started else "failed"
        status(final_status, error=f"browser runner error: {exc}", requires_requery=submission_started,
               url=current_url, **diagnostics)
        _write_session(args.platform, args.account_key, url=current_url, status="connected" if auth_evidence else "login_required",
                       root=root, browser_running=False, last_publish_job_id=args.job_id,
                       last_publish_status=final_status, auth_evidence=auth_evidence)
        return 1


async def _keep_open(context: BrowserContext, *, max_seconds: int) -> None:
    deadline = time.monotonic() + max_seconds
    while time.monotonic() < deadline:
        if not context.pages:
            return
        await asyncio.sleep(2)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--platform", required=True)
    parser.add_argument("--account-key", required=True)
    parser.add_argument("--target", choices=("home", "publish"), default="home")
    parser.add_argument("--job", required=False)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--auto-publish", action="store_true")
    parser.add_argument("--resume", action="store_true", help="Resume the same Douyin draft after an explicit verification challenge")
    args = parser.parse_args()
    return asyncio.run(_run(args))


if __name__ == "__main__":
    raise SystemExit(main())
