import asyncio
import base64
from pathlib import Path
import importlib.util
import json

import pytest

from adapters.platform_browser.operator import BrowserLaunchError, launch_platform_session, read_browser_launch_status, read_platform_session_status, session_dir
from adapters.platform_browser.profiles import profile_for


def _runner_module():
    script = Path(__file__).resolve().parents[3] / "scripts" / "open-platform-session.py"
    spec = importlib.util.spec_from_file_location("platform_browser_runner", script)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_browser_profiles_cover_requested_platforms():
    for platform in ("抖音", "YouTube", "TikTok", "X", "LinkedIn"):
        profile = profile_for(platform)
        assert profile.publish_url.startswith("https://")
        assert profile.submit_buttons
    assert profile_for("YouTube").entry_steps
    assert profile_for("LinkedIn").entry_steps
    assert profile_for("X").media_entry_steps
    assert profile_for("LinkedIn").media_entry_steps
    assert profile_for("X").thread_add_buttons
    assert "/creator-micro/content/upload" in profile_for("抖音").home_url
    assert "/tiktokstudio/upload" in profile_for("TikTok").home_url


def test_video_profiles_prefer_typed_video_inputs():
    for platform in ("抖音", "YouTube", "TikTok"):
        assert profile_for(platform).file_inputs[0] == "input[accept*='video']"


def test_unicode_platform_profile_uses_managed_session_directory(tmp_path, monkeypatch):
    class Process:
        pid = 4321

    monkeypatch.setattr("adapters.platform_browser.operator.subprocess.Popen", lambda *args, **kwargs: Process())
    result = launch_platform_session("抖音", "acct-douyin", target="home", root=Path(tmp_path))
    assert result["delivery_mode"] == "browser_automation"
    assert session_dir("抖音", "acct-douyin", Path(tmp_path)).parts[-2:] == ("抖音", "acct-douyin")


def test_browser_launch_writes_redacted_job_and_status(tmp_path, monkeypatch):
    calls = []

    class Process:
        pid = 1234

    def fake_popen(command, **kwargs):
        calls.append((command, kwargs))
        return Process()

    monkeypatch.setattr("adapters.platform_browser.operator.subprocess.Popen", fake_popen)
    result = launch_platform_session("X", "acct-x", target="publish", content={"title": "", "body": "A practical note", "thread": ["A practical note", "A second post"], "hashtags": ["#AI"]}, root=Path(tmp_path))
    assert result["delivery_mode"] == "browser_automation"
    assert calls
    status = read_browser_launch_status("X", result["job_id"], Path(tmp_path))
    assert status["status"] == "browser_starting"
    job = Path(tmp_path) / ".local" / "platform-browser-jobs" / "X" / result["job_id"] / "job.json"
    payload = job.read_text(encoding="utf-8")
    assert "token" not in payload.lower()
    assert "A practical note" in payload
    assert "A second post" in payload


def test_browser_launch_skips_svg_placeholder_media(tmp_path, monkeypatch):
    class Process:
        pid = 4322

    monkeypatch.setattr(
        "adapters.platform_browser.operator.subprocess.Popen",
        lambda *args, **kwargs: Process(),
    )
    result = launch_platform_session(
        "X",
        "acct-x",
        target="publish",
        content={
            "body": "A text-only engineering note",
            "media_assets": [{
                "platform": "X",
                "data_uri": "data:image/svg+xml;charset=utf-8,%3Csvg%3Eplaceholder%3C/svg%3E",
            }],
        },
        root=Path(tmp_path),
    )
    job = Path(tmp_path) / ".local" / "platform-browser-jobs" / "X" / result["job_id"] / "job.json"
    payload = json.loads(job.read_text(encoding="utf-8"))
    assert payload["image_paths"] == []


def test_browser_launch_keeps_each_same_format_image(tmp_path, monkeypatch):
    monkeypatch.setattr('adapters.platform_browser.operator.subprocess.Popen', lambda *args, **kwargs: type('Process', (), {'pid': 4321})())
    encoded = [
        'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jrZkAAAAASUVORK5CYII=',
        'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=',
    ]
    result = launch_platform_session('X', 'acct-x', target='publish', root=tmp_path,
                                     content={'body': 'Synthetic draft', 'media_assets': [
                                         {'data_uri': 'data:image/png;base64,' + value} for value in encoded]})
    job = tmp_path / '.local/platform-browser-jobs/X' / result['job_id'] / 'job.json'
    paths = json.loads(job.read_text(encoding='utf-8'))['image_paths']
    assert len(set(paths)) == 2
    assert [Path(path).read_bytes() for path in paths] == [base64.b64decode(value) for value in encoded]


def test_browser_direct_publish_requires_development_flag(tmp_path, monkeypatch):
    monkeypatch.delenv("WORKFLOW_DEV_DIRECT_PUBLISH", raising=False)
    with pytest.raises(BrowserLaunchError) as error:
        launch_platform_session("LinkedIn", "acct-li", target="publish", auto_publish=True,
                                content={"body": "A post"}, root=Path(tmp_path))
    assert error.value.code == "BROWSER_DIRECT_PUBLISH_DISABLED"


def test_browser_direct_publish_forwards_auto_flag(tmp_path, monkeypatch):
    monkeypatch.setenv("WORKFLOW_DEV_DIRECT_PUBLISH", "1")
    calls = []

    class Process:
        pid = 5678

    monkeypatch.setattr(
        "adapters.platform_browser.operator.subprocess.Popen",
        lambda command, **kwargs: (calls.append(command) or Process()),
    )
    launch_platform_session(
        "X", "acct-x", target="publish", auto_publish=True,
        content={"body": "A direct test"}, root=Path(tmp_path),
    )
    assert calls and "--auto-publish" in calls[0]


def test_video_profiles_do_not_reuse_file_input_for_images():
    runner = _runner_module()
    assert runner._image_paths_for_job(profile_for("YouTube"), ["clip.mp4", "cover.png"]) == []
    assert runner._image_paths_for_job(profile_for("X"), ["one.png", "two.png", "three.png", "four.png", "five.png"]) == [
        "one.png", "two.png", "three.png", "four.png"
    ]
    parts = runner._append_x_hashtags(["x" * 279], ["#AI"])
    assert all(len(part) <= 280 for part in parts)
    assert parts[-1].endswith("#AI")


def test_login_wall_detection_covers_google_and_x_redirects():
    runner = _runner_module()
    assert runner._looks_like_login_page(
        "https://accounts.google.com/v3/signin/identifier?service=youtube", ""
    )
    assert runner._looks_like_login_page(
        "https://x.com/i/jf/onboarding/web?mode=login", ""
    )
    assert runner._looks_like_login_page("https://www.linkedin.com/login/", "")
    assert runner._looks_like_login_page("https://www.tiktok.com/", "")
    assert runner._looks_like_login_page("https://creator.douyin.com/", "")
    # Douyin can render its login form on the uploader URL instead of
    # redirecting to /login; the visible form labels must still block auth.
    assert runner._looks_like_login_page(
        "https://creator.douyin.com/creator-micro/content/upload",
        "扫码登录 验证码登录 密码登录 登录即代表同意",
    )
    assert not runner._looks_like_login_page("https://x.com/home", "Home timeline")


def test_image_upload_retries_after_opening_media_entry(monkeypatch):
    runner = _runner_module()
    calls = {"upload": 0, "click": 0}

    class FakePage:
        async def wait_for_timeout(self, milliseconds):
            return None

    async def fake_upload(page, selectors, paths):
        calls["upload"] += 1
        return calls["upload"] == 2

    async def fake_click(page, selectors):
        calls["click"] += 1
        return True

    monkeypatch.setattr(runner, "_upload_many", fake_upload)
    monkeypatch.setattr(runner, "_click_first", fake_click)
    result = asyncio.run(runner._upload_with_media_entry(FakePage(), profile_for("LinkedIn"), ["cover.jpg"]))
    assert result is True
    assert calls == {"upload": 2, "click": 1}


def test_browser_video_urls_are_rejected_for_every_video_profile(tmp_path):
    for platform in ("抖音", "YouTube", "TikTok"):
        with pytest.raises(BrowserLaunchError) as error:
            launch_platform_session(
                platform,
                "acct-video",
                target="publish",
                content={"body": "A video test", "video_url": "https://cdn.example.test/clip.mp4",
                         **({'youtube_options': {'visibility': 'PRIVATE', 'made_for_kids': False}} if platform == 'YouTube' else {})},
                root=tmp_path,
            )
        assert error.value.code == "BROWSER_VIDEO_LOCAL_REQUIRED"


def test_youtube_publish_options_are_persisted_with_the_video(tmp_path, monkeypatch):
    class Process:pid=555
    monkeypatch.setattr('adapters.platform_browser.operator.subprocess.Popen',lambda *a,**kw:Process())
    video=tmp_path/'clip.mp4';video.write_bytes(b'fixture')
    content={'body':'A technical video','title':'Jev','video_path':str(video)}
    with pytest.raises(BrowserLaunchError) as exc:
        launch_platform_session('YouTube','channel-a',target='publish',content=content,root=tmp_path)
    assert exc.value.code=='YOUTUBE_PUBLISH_OPTIONS_REQUIRED'
    result=launch_platform_session('YouTube','channel-a',target='publish',root=tmp_path,
        content={**content,'youtube_options':{'visibility':'PRIVATE','made_for_kids':False}})
    job=json.loads((tmp_path/'.local/platform-browser-jobs/YouTube'/result['job_id']/'job.json').read_text(encoding='utf-8'))
    assert job['youtube_options']=={'visibility':'PRIVATE','made_for_kids':False}


def test_session_metadata_can_record_closed_browser(tmp_path):
    runner = _runner_module()
    runner._write_session(
        "LinkedIn",
        "acct-li",
        url="https://www.linkedin.com/feed/",
        status="login_required",
        root=Path(tmp_path),
        browser_running=False,
    )
    session = Path(tmp_path) / ".local" / "browser-accounts" / "platforms" / "LinkedIn" / "acct-li" / "session.json"
    assert session.exists()
    data = json.loads(session.read_text(encoding="utf-8"))
    assert data["status"] == "login_required"
    assert data["browser_running"] is False


def test_session_status_normalizes_public_creator_roots(tmp_path):
    session = session_dir("TikTok", "acct-tiktok", Path(tmp_path)) / "session.json"
    session.parent.mkdir(parents=True)
    session.write_text(json.dumps({
        "platform": "TikTok",
        "account_key": "acct-tiktok",
        "status": "connected",
        "url": "https://www.tiktok.com/",
    }), encoding="utf-8")
    result = read_platform_session_status("TikTok", "acct-tiktok", Path(tmp_path))
    assert result["status"] == "login_required"


def test_connected_session_requires_positive_authentication_evidence(tmp_path):
    session = session_dir("抖音", "acct-douyin", Path(tmp_path)) / "session.json"
    session.parent.mkdir(parents=True)
    session.write_text(json.dumps({
        "platform": "抖音",
        "account_key": "acct-douyin",
        "status": "connected",
        "url": "https://creator.douyin.com/creator-micro/content/upload",
    }), encoding="utf-8")
    result = read_platform_session_status("抖音", "acct-douyin", Path(tmp_path))
    assert result["status"] == "login_required"


def test_creator_upload_probe_requires_workspace_marker():
    runner = _runner_module()
    assert runner._authenticated_workspace_evidence(
        profile_for("抖音"), "https://creator.douyin.com/creator-micro/content/upload", "上传视频"
    ) == "上传视频"
    assert runner._authenticated_workspace_evidence(
        profile_for("抖音"), "https://creator.douyin.com/creator-micro/content/upload", "欢迎访问"
    ) is None
    assert runner._authenticated_workspace_evidence(
        profile_for("TikTok"), "https://www.tiktok.com/tiktokstudio/upload?lang=en", "Upload video"
    ) == "upload video"


def test_all_browser_profiles_require_a_positive_creator_workspace_marker():
    runner = _runner_module()
    pages = {
        "YouTube": ("https://studio.youtube.com/", "Channel dashboard", "Google account landing page"),
        "X": ("https://x.com/home", "Home Explore Notifications", "Join X today"),
        "LinkedIn": ("https://www.linkedin.com/feed/", "Start a post My Network", "Welcome to LinkedIn"),
    }
    for platform, (url, positive, negative) in pages.items():
        assert runner._authenticated_workspace_evidence(profile_for(platform), url, positive)
        assert runner._authenticated_workspace_evidence(profile_for(platform), url, negative) is None


def test_session_metadata_preserves_last_publish_evidence(tmp_path):
    runner = _runner_module()
    runner._write_session(
        "X",
        "acct-x",
        url="https://x.com/home",
        status="connected",
        root=Path(tmp_path),
        browser_running=False,
        last_publish_job_id="x-job-1",
        last_publish_status="publish_submitted",
    )
    runner._write_session(
        "X",
        "acct-x",
        url="https://x.com/home",
        status="connected",
        root=Path(tmp_path),
        browser_running=False,
    )
    session = Path(tmp_path) / ".local" / "browser-accounts" / "platforms" / "X" / "acct-x" / "session.json"
    data = json.loads(session.read_text(encoding="utf-8"))
    assert data["last_publish_job_id"] == "x-job-1"
    assert data["last_publish_status"] == "publish_submitted"


def test_douyin_video_is_the_default_and_images_alone_do_not_switch_mode(tmp_path, monkeypatch):
    class Process:
        pid = 4329
    monkeypatch.setattr(
        "adapters.platform_browser.operator.subprocess.Popen",
        lambda *args, **kwargs: Process(),
    )
    encoded = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jrZkAAAAASUVORK5CYII='
    with pytest.raises(BrowserLaunchError) as error:
        launch_platform_session(
            "抖音", "acct-douyin", target="publish",
            content={
                "title": "标题",
                "body": "正文",
                "media_assets": [{"platform": "抖音", "data_uri": "data:image/png;base64," + encoded}],
            },
            root=Path(tmp_path),
        )
    assert error.value.code == "BROWSER_VIDEO_REQUIRED"
    clip = Path(tmp_path) / "clip.mp4"
    clip.write_bytes(b"fixture-video-bytes")
    result = launch_platform_session(
        "抖音", "acct-douyin", target="publish",
        content={"title": "标题" * 20, "body": "视频描述正文", "video_path": str(clip)},
        root=Path(tmp_path),
    )
    job = json.loads(
        (Path(tmp_path) / ".local/platform-browser-jobs/抖音" / result["job_id"] / "job.json")
        .read_text(encoding="utf-8")
    )
    assert job["content_mode"] == "video"
    assert job["video_path"] == str(clip.resolve())
    assert job["image_paths"] == []


def test_douyin_image_note_mode_is_explicit_only(tmp_path, monkeypatch):
    class Process:
        pid = 4330
    monkeypatch.setattr(
        "adapters.platform_browser.operator.subprocess.Popen",
        lambda *args, **kwargs: Process(),
    )
    encoded = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jrZkAAAAASUVORK5CYII='
    result = launch_platform_session(
        "抖音", "acct-douyin", target="publish",
        content={
            "title": "一个超过三十个字符的标题" * 3,
            "body": "图文描述正文",
            "content_mode": "image_note",
            "media_assets": [{"platform": "抖音", "data_uri": "data:image/png;base64," + encoded}],
        },
        root=Path(tmp_path),
    )
    job = json.loads(
        (Path(tmp_path) / ".local/platform-browser-jobs/抖音" / result["job_id"] / "job.json")
        .read_text(encoding="utf-8")
    )
    assert job["content_mode"] == "image_note"
    assert job["image_paths"]
    assert len(job["title"]) <= 30


def test_douyin_without_images_or_video_still_requires_video(tmp_path):
    with pytest.raises(BrowserLaunchError) as error:
        launch_platform_session(
            "抖音", "acct-douyin", target="publish",
            content={"title": "T", "body": "正文"},
            root=Path(tmp_path),
        )
    assert error.value.code == "BROWSER_VIDEO_REQUIRED"


def test_douyin_image_paths_for_job_keeps_images_in_image_note_mode():
    runner = _runner_module()
    assert runner._image_paths_for_job(profile_for("抖音"), ["a.png", "b.png"], content_mode="image_note") == [
        "a.png", "b.png",
    ]
    assert runner._image_paths_for_job(profile_for("抖音"), ["a.png"], content_mode="video") == []


def test_douyin_login_form_detection_matches_reference_rules():
    runner = _runner_module()
    assert runner._douyin_login_form_present("扫码登录 验证码登录 请使用抖音扫码")
    assert runner._douyin_login_form_present("创作者登录 MCN机构登录")
    assert runner._douyin_login_form_present("请输入手机号 请输入验证码")
    assert not runner._douyin_login_form_present(
        "高清发布 首页 内容管理 互动管理 变现中心 创作中心 作品描述"
    )


def test_douyin_logged_in_requires_no_login_form_and_four_labels():
    runner = _runner_module()

    class Page:
        def __init__(self, text):
            self.text = text

        def locator(self, selector):
            return self

        async def inner_text(self, timeout=None):
            return self.text

        async def evaluate(self, script):
            return False

    logged_in = "高清发布 首页 内容管理 互动管理 内容管理 创作中心"
    assert asyncio.run(runner._douyin_logged_in(Page(logged_in)))
    assert asyncio.run(runner._douyin_logged_in(Page("高清发布 首页"))) is None
    login_shell = "高清发布 首页 内容管理 互动管理 创作中心 扫码登录 验证码登录"
    assert asyncio.run(runner._douyin_logged_in(Page(login_shell))) is None
    # Live page text captured 2026-12-18 from the logged-in upload page.
    live = "作品发布 首页 内容管理 数据中心 收入变现 创作服务 发布视频 发布图文 "            "点击上传 或直接将视频文件拖入此区域 上传视频"
    assert asyncio.run(runner._douyin_logged_in(Page(live)))


def test_persistent_launch_retries_while_profile_is_closing(monkeypatch):
    runner = _runner_module()
    calls = {'n': 0}

    class Runtime:
        class chromium:
            @staticmethod
            async def launch_persistent_context(path, **kwargs):
                calls['n'] += 1
                if calls['n'] < 3:
                    raise RuntimeError(
                        'BrowserType.launch_persistent_context: Target page, '
                        'context or browser has been closed'
                    )
                return 'context-ok'

    sleep_calls = []

    async def fake_sleep(seconds):
        sleep_calls.append(seconds)

    monkeypatch.setattr(runner.asyncio, 'sleep', fake_sleep)
    result = asyncio.run(runner._launch_persistent_context(
        Runtime(), Path(tmp_path_placeholder) if False else Path('.'), {}, attempts=4, delay=0.01,
    ))
    assert result == 'context-ok'
    assert calls['n'] == 3
    assert len(sleep_calls) == 2


def test_persistent_launch_reports_profile_busy_after_retries(monkeypatch):
    runner = _runner_module()

    class Runtime:
        class chromium:
            @staticmethod
            async def launch_persistent_context(path, **kwargs):
                raise RuntimeError('user data directory is already in use')

    async def fake_sleep(seconds):
        return None

    monkeypatch.setattr(runner.asyncio, 'sleep', fake_sleep)
    with pytest.raises(BrowserLaunchError) as error:
        asyncio.run(runner._launch_persistent_context(Runtime(), Path('.'), {}, attempts=2, delay=0.01))
    assert error.value.code == 'BROWSER_PROFILE_BUSY'
