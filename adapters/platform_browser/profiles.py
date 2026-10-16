"""Known creator-workbench URLs and conservative selector candidates.

Selectors are deliberately lists.  Creator centres change their DOM more
often than their user-facing labels; the runner tries visible candidates in
order and records a useful operator-facing failure when none match.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping


@dataclass(frozen=True)
class PlatformBrowserProfile:
    platform: str
    home_url: str
    publish_url: str
    text_inputs: tuple[str, ...] = ()
    title_inputs: tuple[str, ...] = ()
    body_inputs: tuple[str, ...] = ()
    file_inputs: tuple[str, ...] = ("input[type='file']",)
    entry_steps: tuple[tuple[str, ...], ...] = ()
    media_entry_steps: tuple[tuple[str, ...], ...] = ()
    thread_add_buttons: tuple[str, ...] = ()
    submit_buttons: tuple[str, ...] = ()
    success_markers: tuple[str, ...] = ()
    # A positive creator-workbench marker is stronger than a successful
    # navigation.  Public shells on several platforms render without a login
    # redirect, so the runner must see one of these labels before it can
    # persist a connected session or click Publish.
    workspace_markers: tuple[str, ...] = ()
    supports_video: bool = False
    notes: str = ""


_PROFILES: Mapping[str, PlatformBrowserProfile] = {
    "抖音": PlatformBrowserProfile(
        platform="抖音",
        # The creator home page can render a public shell while logged out.
        # Start the handoff at the authenticated upload surface so the
        # session probe sees the platform's login redirect when needed.
        home_url="https://creator.douyin.com/creator-micro/content/upload",
        publish_url="https://creator.douyin.com/creator-micro/content/upload",
        title_inputs=("input[placeholder*='标题']", "input[placeholder*='作品标题']", "input[aria-label*='标题']", "input[placeholder*='标题文案']"),
        body_inputs=("textarea[placeholder*='描述']", "textarea[placeholder*='作品描述']", "textarea[placeholder*='文案']", "[contenteditable='true']"),
        # Creator centres often mount a thumbnail/image input before the
        # actual video picker. Prefer the typed video input so a publish job
        # cannot silently attach the wrong file.
        file_inputs=("input[accept*='video']", "input[type='file']"),
        submit_buttons=("button:text-is('发布')", "button:text-is('立即发布')", "[role='button']:text-is('发布')"),
        success_markers=("发布成功", "作品发布成功", "/content/manage"),
        workspace_markers=("上传视频", "发布作品", "内容管理", "作品管理", "视频管理"),
        supports_video=True,
        notes="抖音创作者服务中心；需要在独立会话中完成登录。",
    ),
    "YouTube": PlatformBrowserProfile(
        platform="YouTube",
        home_url="https://studio.youtube.com/",
        publish_url="https://studio.youtube.com/",
        title_inputs=("ytcp-social-suggestion-input#title-textarea #textbox", "#title-textarea #textbox", "[id*='title-textarea'] #textbox", "input[aria-label*='Title']", "input[aria-label*='标题']", "input[name='title']"),
        body_inputs=("ytcp-social-suggestion-input#description-textarea #textbox", "#description-textarea #textbox", "[id*='description-textarea'] #textbox", "textarea[aria-label*='Description']", "textarea[aria-label*='描述']", "[contenteditable='true']"),
        file_inputs=("input[accept*='video']", "input[type='file']"),
        entry_steps=(
            ("button[aria-label*='Create']", "[aria-label*='Create']", "ytcp-button#create-icon", "button:has-text('Create')", "button:has-text('创建')"),
            ("button:has-text('Upload videos')", "ytcp-text-menu-item:has-text('Upload videos')", "[role='menuitem']:has-text('Upload videos')", "button:has-text('上传视频')"),
        ),
        submit_buttons=("ytcp-button#done-button", "ytcp-button#publish-button", "button#done-button", "button#publish-button"),
        success_markers=("Video published", "视频已发布", "Video saved", "视频已保存"),
        # Do not use the generic Studio "Create" label as evidence: the
        # public shell can expose it before Google authentication completes.
        workspace_markers=("channel dashboard", "upload videos", "youtube studio", "channel content", "频道内容", "上传视频"),
        supports_video=True,
        notes="YouTube Studio；上传流程会保留平台可见性设置。",
    ),
    "TikTok": PlatformBrowserProfile(
        platform="TikTok",
        # TikTok's public homepage does not reliably expose its login wall;
        # the Studio upload surface does and is also the publish destination.
        home_url="https://www.tiktok.com/tiktokstudio/upload?lang=en",
        publish_url="https://www.tiktok.com/tiktokstudio/upload?lang=en",
        title_inputs=("input[placeholder*='caption']", "input[placeholder*='Caption']", "input[placeholder*='title']", "textarea[placeholder*='caption']"),
        body_inputs=("textarea[placeholder*='caption']", "textarea[placeholder*='Describe']", "textarea[placeholder*='描述']", "[contenteditable='true']"),
        file_inputs=("input[accept*='video']", "input[type='file']"),
        submit_buttons=("button:has-text('Post')", "button:has-text('发布')", "button:has-text('Publish')"),
        success_markers=("Your video has been posted", "视频已发布", "posted successfully"),
        # Generic words such as "upload" and "content" also appear on the
        # logged-out landing shell.  Keep only creator-specific labels.
        workspace_markers=("tiktok studio", "upload video", "post video", "manage content", "content management", "发布视频", "上传视频"),
        supports_video=True,
        notes="TikTok Studio；发布前保留平台默认隐私设置。",
    ),
    "X": PlatformBrowserProfile(
        platform="X",
        home_url="https://x.com/home",
        publish_url="https://x.com/compose/post",
        text_inputs=("div[role='textbox'][data-testid='tweetTextarea_0']", "div[role='textbox'][contenteditable='true']", "textarea[placeholder*='Post']"),
        body_inputs=("div[role='textbox'][data-testid='tweetTextarea_0']", "div[role='textbox'][contenteditable='true']", "textarea[placeholder*='Post']"),
        file_inputs=("input[type='file']",),
        media_entry_steps=(
            ("button[aria-label*='Add photos or video']", "button[aria-label*='Add photo or video']", "button[data-testid='fileInput']", "button:has-text('Add photos')", "button:has-text('添加照片')"),
        ),
        thread_add_buttons=("button[data-testid='addButton']", "button[aria-label*='Add post']", "div[role='button'][aria-label*='Add post']", "button:has-text('Add post')", "button:has-text('添加帖子')"),
        submit_buttons=("button[data-testid='tweetButton']", "button[data-testid='tweetButtonInline']", "button:has-text('Post')"),
        success_markers=("Post sent", "Your post was sent", "/status/"),
        workspace_markers=("home", "explore", "notifications", "messages", "post"),
        supports_video=False,
        notes="X compose；Thread 会先填写首条正文，超长内容需按平台变体拆分。",
    ),
    "LinkedIn": PlatformBrowserProfile(
        platform="LinkedIn",
        home_url="https://www.linkedin.com/feed/",
        publish_url="https://www.linkedin.com/feed/?shareActive=true",
        text_inputs=("div[role='textbox'][contenteditable='true']", "div[contenteditable='true'][data-placeholder]", "textarea"),
        body_inputs=("div[role='textbox'][contenteditable='true']", "div[contenteditable='true'][data-placeholder]", "textarea"),
        file_inputs=("input[type='file']",),
        entry_steps=(("button:has-text('Start a post')", "button:has-text('开始发帖')", "[aria-label*='Start a post']", "div[role='button']:has-text('Start a post')", "div[role='button']:has-text('开始发帖')"),),
        media_entry_steps=(
            ("button[aria-label*='Add a photo']", "button[aria-label*='Add photo']", "button:has-text('Add a photo')", "button:has-text('添加照片')", "div[role='button'][aria-label*='photo']"),
        ),
        submit_buttons=("button:has-text('Post')", "button:has-text('发布')", "button[aria-label*='Post']"),
        success_markers=("Post successful", "帖子已发布", "/feed/update/"),
        workspace_markers=("start a post", "my network", "notifications", "messaging", "linkedin feed"),
        supports_video=False,
        notes="LinkedIn feed composer；组织账号仍需在平台侧选择发布身份。",
    ),
}


def profile_for(platform: str) -> PlatformBrowserProfile:
    try:
        return _PROFILES[platform]
    except KeyError as exc:
        raise ValueError(f"未注册的平台浏览器适配器: {platform}") from exc


def supported_platforms() -> tuple[str, ...]:
    return tuple(_PROFILES)


__all__ = ["PlatformBrowserProfile", "profile_for", "supported_platforms"]
