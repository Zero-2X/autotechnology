"""Bounded YouTube Studio wizard preparation; final save stays with the runner."""
from __future__ import annotations
import asyncio
import re
import time
from urllib.parse import urlsplit
from collections.abc import Mapping


class YouTubePreparationError(RuntimeError):
    pass


def youtube_options(content):
    options = content.get('youtube_options') if isinstance(content, Mapping) else None
    if not isinstance(options, Mapping) or set(options) != {'visibility', 'made_for_kids'}:
        raise ValueError('YouTube 发布选项必须只包含可见范围和是否面向儿童')
    visibility = options.get('visibility')
    if not isinstance(visibility, str) or visibility not in {'PRIVATE', 'UNLISTED', 'PUBLIC'} or type(options.get('made_for_kids')) is not bool:
        raise ValueError('YouTube 发布前请选择可见范围和是否面向儿童')
    return {'visibility': visibility, 'made_for_kids': options['made_for_kids']}


async def _unique_visible(scope, selectors):
    for selector in selectors:
        candidates = scope.locator(selector)
        visible = [candidates.nth(i) for i in range(await candidates.count()) if await candidates.nth(i).is_visible()]
        if len(visible) > 1:
            raise YouTubePreparationError('YOUTUBE_CONTROL_NOT_UNIQUE')
        if len(visible) == 1:
            return visible[0]
    return None


async def _enabled(control):
    return await control.is_enabled() and await control.get_attribute('disabled') is None and await control.get_attribute('aria-disabled') != 'true'


async def _selected(control):
    aria = await control.get_attribute('aria-checked')
    if aria is not None:
        return aria == 'true'
    return await control.get_attribute('checked') in {'', 'true'}


async def verify_youtube_visibility(page, content):
    """Read the final composer state and return its unique submit control.

    This does not click, change privacy, or claim post-publication visibility.
    """
    options = youtube_options(content)
    parsed = urlsplit(page.url)
    if parsed.scheme != 'https' or parsed.hostname != 'studio.youtube.com':
        raise YouTubePreparationError('YOUTUBE_STUDIO_REQUIRED')
    dialog = page.locator('ytcp-uploads-dialog')
    if await dialog.count() != 1 or not await dialog.is_visible():
        raise YouTubePreparationError('YOUTUBE_UPLOAD_DIALOG_NOT_UNIQUE')
    text = (await dialog.inner_text()).lower()
    if any(marker in text for marker in ('copyright claim', 'copyright strike', '版权申诉', '版权警告', 'copyright-protected content found')):
        raise YouTubePreparationError('YOUTUBE_COPYRIGHT_ISSUE_REQUIRES_OPERATOR')
    selected = []
    for name in ('PRIVATE', 'UNLISTED', 'PUBLIC'):
        controls = dialog.locator(f'tp-yt-paper-radio-button[name="{name}"]')
        visible = [controls.nth(i) for i in range(await controls.count()) if await controls.nth(i).is_visible()]
        if len(visible) > 1:
            raise YouTubePreparationError('YOUTUBE_VISIBILITY_CONTROL_NOT_UNIQUE')
        if visible and await _selected(visible[0]):
            selected.append(name)
    if selected != [options['visibility']]:
        raise YouTubePreparationError('YOUTUBE_VISIBILITY_READBACK_MISMATCH')
    controls = dialog.locator('ytcp-button#done-button,ytcp-button#publish-button,button#done-button,button#publish-button')
    buttons = [controls.nth(i) for i in range(await controls.count()) if await controls.nth(i).is_visible()]
    if len(buttons) != 1:
        raise YouTubePreparationError('YOUTUBE_FINAL_BUTTON_NOT_UNIQUE')
    button = buttons[0]
    if (await button.inner_text()).strip().lower() not in {'save', 'publish', '保存', '发布'}:
        raise YouTubePreparationError('YOUTUBE_UNEXPECTED_FINAL_ACTION')
    if not await _enabled(button):
        raise YouTubePreparationError('YOUTUBE_PROCESSING_NOT_READY')
    return button, {'requested': options['visibility'], 'observed': selected[0], 'verified': True, 'scope': 'composer_only'}


async def prepare_youtube_visibility(page, content, *, timeout=180):
    """Advance Details/Elements/Checks and select an explicit visibility.

    Candidate Studio custom-element selectors are validated against visible
    labels, enabled controls and readback. Account-specific steps stop the flow.
    This routine never clicks Save/Publish and never clears a platform warning.
    """
    options = youtube_options(content)
    parsed = urlsplit(page.url)
    if parsed.scheme != 'https' or parsed.hostname != 'studio.youtube.com':
        raise YouTubePreparationError('YOUTUBE_STUDIO_REQUIRED')
    dialog = page.locator('ytcp-uploads-dialog')
    if await dialog.count() != 1:
        raise YouTubePreparationError('YOUTUBE_UPLOAD_DIALOG_NOT_UNIQUE')
    title = await _unique_visible(dialog, ('#title-textarea #textbox', '[id*="title-textarea"] #textbox'))
    description = await _unique_visible(dialog, ('#description-textarea #textbox', '[id*="description-textarea"] #textbox'))
    expected_title = str(content.get('title') or '').strip()
    if title is None or not expected_title or (await title.inner_text()).strip() != expected_title:
        raise YouTubePreparationError('YOUTUBE_TITLE_READBACK_MISMATCH')
    expected_body = str(content.get('body') or '').strip()
    hashtags = [str(tag).strip() for tag in content.get('hashtags', []) if str(tag).strip()]
    expected_body += ('\n\n' + ' '.join(hashtags)) if hashtags else ''
    if description is None or (await description.inner_text()).strip() != expected_body:
        raise YouTubePreparationError('YOUTUBE_DESCRIPTION_READBACK_MISMATCH')
    audience_name = 'VIDEO_MADE_FOR_KIDS_MFK' if options['made_for_kids'] else 'VIDEO_MADE_FOR_KIDS_NOT_MFK'
    audience = await _unique_visible(dialog, (f'tp-yt-paper-radio-button[name="{audience_name}"]',))
    if audience is None:
        label = re.compile(r'^Yes, it.s made for kids|^是.*面向儿童' if options['made_for_kids'] else r'^No, it.s not made for kids|^否.*面向儿童', re.I)
        radios = dialog.get_by_role('radio', name=label)
        if await radios.count() == 1 and await radios.is_visible(): audience = radios
    if audience is None:
        raise YouTubePreparationError('YOUTUBE_AUDIENCE_CONTROL_MISSING')
    if not await _enabled(audience):
        raise YouTubePreparationError('YOUTUBE_AUDIENCE_CONTROL_DISABLED')
    await audience.click()
    if not await _selected(audience):
        raise YouTubePreparationError('YOUTUBE_AUDIENCE_READBACK_MISMATCH')
    other_name = 'VIDEO_MADE_FOR_KIDS_NOT_MFK' if options['made_for_kids'] else 'VIDEO_MADE_FOR_KIDS_MFK'
    other = await _unique_visible(dialog, (f'tp-yt-paper-radio-button[name="{other_name}"]',))
    if other is not None and await _selected(other):
        raise YouTubePreparationError('YOUTUBE_AUDIENCE_READBACK_MISMATCH')
    deadline, advances = time.monotonic() + timeout, 0
    while time.monotonic() < deadline:
        text = (await dialog.inner_text()).lower()
        if any(marker in text for marker in ('copyright claim', 'copyright strike', '版权申诉', '版权警告', 'copyright-protected content found')):
            raise YouTubePreparationError('YOUTUBE_COPYRIGHT_ISSUE_REQUIRES_OPERATOR')
        visibility = await _unique_visible(dialog, (f'tp-yt-paper-radio-button[name="{options["visibility"]}"]',))
        if visibility is not None:
            if not await _enabled(visibility):
                raise YouTubePreparationError('YOUTUBE_VISIBILITY_CONTROL_DISABLED')
            await visibility.click()
            if not await _selected(visibility):
                raise YouTubePreparationError('YOUTUBE_VISIBILITY_READBACK_MISMATCH')
            save = await _unique_visible(dialog, ('ytcp-button#done-button', 'ytcp-button#publish-button', 'button#done-button', 'button#publish-button'))
            if save is None:
                raise YouTubePreparationError('YOUTUBE_FINAL_BUTTON_MISSING')
            label = (await save.inner_text()).strip().lower()
            if label not in {'save', 'publish', '保存', '发布'}:
                raise YouTubePreparationError('YOUTUBE_UNEXPECTED_FINAL_ACTION')
            while time.monotonic() < deadline and not await _enabled(save):
                await asyncio.sleep(1)
            if not await _enabled(save): raise YouTubePreparationError('YOUTUBE_PROCESSING_NOT_READY')
            await verify_youtube_visibility(page, content)
            return {'visibility': options['visibility'], 'made_for_kids': options['made_for_kids'], 'wizard_steps': advances}
        next_control = await _unique_visible(dialog, ('ytcp-button#next-button', 'button#next-button'))
        if next_control is None:
            raise YouTubePreparationError('YOUTUBE_NEXT_STEP_MISSING')
        if (await next_control.inner_text()).strip().lower() not in {'next', '下一步'}:
            raise YouTubePreparationError('YOUTUBE_UNEXPECTED_NEXT_ACTION')
        if not await _enabled(next_control):
            await asyncio.sleep(1); continue
        if advances >= 4:
            raise YouTubePreparationError('YOUTUBE_UNEXPECTED_EXTRA_STEP')
        await next_control.click()
        advances += 1
        await asyncio.sleep(1)
    raise YouTubePreparationError('YOUTUBE_UPLOAD_PROCESSING_TIMEOUT')
