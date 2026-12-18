"""Douyin image-note (图文) composer preparation.

The video uploader path in `open-platform-session.py` handles video posts.  This
module handles the text+image mode on Douyin's creator centre:

    https://creator.douyin.com/creator-micro/content/post/image?enter_from=home_draft

It fills the title (max 30 characters), the description editor, and picks real
topics from the platform's suggestion list.  It never clicks the final publish
button; the operator finishes on the official page.
"""

from __future__ import annotations

import asyncio
from typing import Any, Sequence

from adapters.xiaohongshu.browser import BrowserPreparationError
from adapters.douyin.topics import add_douyin_topics

DOUYIN_IMAGE_NOTE_URL = (
    "https://creator.douyin.com/creator-micro/content/post/image?enter_from=home_draft"
)
TITLE_MAX_LENGTH = 30

_TITLE_SELECTORS = (
    "input[placeholder*='添加作品标题']",
    "input[placeholder*='作品标题']",
    "input.semi-input",
)
_EDITOR_SELECTORS = (
    "div.zone-container.editor-kit-container.editor.editor-comp-publish[contenteditable='true']",
    "div.editor-comp-publish[contenteditable='true']",
    "div[contenteditable='true']",
)
_UPLOAD_TRIGGERS = (
    "button:has-text('上传图文')",
    "text=上传图文",
    "text=点击上传",
)
_FILE_INPUTS = (
    "input[accept*='image']",
    "input[type='file']",
    ".upload-input",
)


def fit_douyin_title(title: str, limit: int = TITLE_MAX_LENGTH) -> str:
    value = str(title or "").strip()
    return value[:limit].strip() if len(value) > limit else value


async def _first_visible(page: Any, selectors: Sequence[str]):
    for selector in selectors:
        try:
            locator = page.locator(selector).first
            if await locator.count() and await locator.is_visible():
                return locator
        except Exception:
            continue
    return None


async def _upload_images(page: Any, images: Sequence[str]) -> bool:
    for selector in _FILE_INPUTS:
        try:
            locator = page.locator(selector).first
            if await locator.count():
                await locator.set_input_files(list(images), timeout=15_000)
                return True
        except Exception:
            continue
    for selector in _UPLOAD_TRIGGERS:
        try:
            locator = page.locator(selector).first
            if not await locator.count() or not await locator.is_visible():
                continue
            async with page.expect_file_chooser(timeout=8_000) as chooser_info:
                await locator.click()
            chooser = await chooser_info.value
            await chooser.set_files(list(images))
            return True
        except Exception:
            continue
    return False


async def _wait_for_editor(page: Any, seconds: float = 60.0) -> bool:
    deadline = asyncio.get_running_loop().time() + seconds
    while asyncio.get_running_loop().time() < deadline:
        title = await _first_visible(page, _TITLE_SELECTORS)
        editor = await _first_visible(page, _EDITOR_SELECTORS)
        if title is not None and editor is not None:
            return True
        await asyncio.sleep(1.0)
    return False


async def prepare_douyin_image_note(
    page: Any,
    *,
    title: str,
    body: str,
    images: Sequence[str],
    topics: Sequence[str] = (),
    title_max_length: int = TITLE_MAX_LENGTH,
) -> dict[str, Any]:
    """Fill the Douyin image-note composer and stop before publish."""
    if not images:
        raise BrowserPreparationError("DOUYIN_IMAGE_REQUIRED", "抖音图文发布需要本地配图")
    if "creator.douyin.com" not in str(page.url):
        await page.goto(DOUYIN_IMAGE_NOTE_URL, wait_until="domcontentloaded", timeout=45_000)
        await page.wait_for_timeout(1_200)
    if not await _upload_images(page, images):
        raise BrowserPreparationError("DOUYIN_IMAGE_UPLOAD_CONTROL", "未找到抖音图片上传控件")
    if not await _wait_for_editor(page):
        raise BrowserPreparationError("DOUYIN_IMAGE_EDITOR", "未进入抖音图文编辑页")
    title_locator = await _first_visible(page, _TITLE_SELECTORS)
    editor_locator = await _first_visible(page, _EDITOR_SELECTORS)
    if title_locator is None or editor_locator is None:
        raise BrowserPreparationError("DOUYIN_IMAGE_EDITOR", "未找到抖音标题或描述输入框")
    effective_title = fit_douyin_title(title, title_max_length)
    try:
        await title_locator.fill(effective_title)
    except Exception:
        await title_locator.click()
        await page.keyboard.type(effective_title)
    try:
        await editor_locator.click()
        await page.keyboard.press("Control+A")
        await page.keyboard.press("Backspace")
        await page.keyboard.type(body)
        await page.keyboard.press("Enter")
    except Exception:
        try:
            await editor_locator.fill(body)
        except Exception:
            pass
    chosen = await add_douyin_topics(page, topics) if topics else []
    return {
        "status": "draft_prepared",
        "title": effective_title,
        "topics": chosen,
        "published": False,
    }
