"""Prepare an image note in an operator-owned, isolated browser context.

Selectors are informed by the supplied xhs_auto repository and need live
validation. No guessed fallback clicks, cookie rewriting, or publish success
inferred from clicking a button. Submission is reported as pending requery.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any
from modules.operations.account_health import OperationBlocked
from urllib.parse import urlsplit
import json
import asyncio
import re


class BrowserPreparationError(RuntimeError):
    pass


class PublishSubmissionUnknown(BrowserPreparationError):
    """The publish click may have reached Xiaohongshu; never retry blindly."""


@dataclass(frozen=True)
class ImageNote:
    account_key: str
    title: str
    body: str
    images: tuple[Path, ...]
    hashtags: tuple[str, ...] = ()

    def validate(self) -> None:
        if not self.account_key.strip() or not self.title.strip() or not self.body.strip():
            raise ValueError('Account, title and body are required')
        if not self.images:
            raise ValueError('An image note requires local images')
        for path in self.images:
            if not path.is_file() or path.suffix.lower() not in {'.png', '.jpg', '.jpeg', '.webp'}:
                raise ValueError('Each image must be an existing supported local image')

    def normalized_hashtags(self) -> tuple[str, ...]:
        result: list[str] = []
        for item in self.hashtags:
            value = str(item).strip().lstrip('#').strip()
            if value and value not in result:
                result.append(value)
        return tuple(result)

    def fingerprint(self) -> str:
        self.validate()
        value = {'account': self.account_key, 'title': self.title, 'body': self.body,
                 'images': [sha256(p.read_bytes()).hexdigest() for p in self.images],
                 'hashtags': list(self.normalized_hashtags())}
        return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


class XiaohongshuDraftPreparer:
    """Caller supplies the page for its account; no platform permissions invented."""
    async def prepare(self, *, page: Any, note: ImageNote, bound_account_key: str) -> dict:
        note.validate()
        if bound_account_key != note.account_key:
            raise BrowserPreparationError('ACCOUNT_BINDING_MISMATCH')
        url = urlsplit(page.url)
        if url.hostname != 'creator.xiaohongshu.com' or url.scheme != 'https':
            raise BrowserPreparationError('OPEN_CREATOR_PUBLISH_PAGE')
        if 'login' in url.path:
            raise BrowserPreparationError('LOGIN_REQUIRED')
        if 'publish' not in url.path:
            raise BrowserPreparationError('OPEN_CREATOR_PUBLISH_PAGE')
        # The operator opens the image-note editor. Never guess which tab to click.
        upload = None
        for selector in ('input[type="file"]', '.upload-input'):
            candidates = page.locator(selector)
            count = await candidates.count()
            for index in range(count):
                candidate = candidates if count == 1 else candidates.nth(index)
                try:
                    if selector == 'input[type="file"]' and count == 1:
                        upload = candidate
                        break
                    if not hasattr(candidate, 'is_visible') or await candidate.is_visible():
                        upload = candidate
                        break
                except Exception:
                    continue
            if upload is not None:
                break
        if upload is None:
            raise BrowserPreparationError('IMAGE_UPLOAD_CONTROL_AMBIGUOUS')
        fingerprint = note.fingerprint()
        await upload.set_input_files([str(p.resolve()) for p in note.images])
        # The creator center renders title/body controls asynchronously after image decoding.
        await asyncio.sleep(3)
        title = None
        body = None
        body_selector = ''
        for _ in range(8):
            for selector in (
                'input[placeholder*="标题"]',
                'input[placeholder="填写标题会有更多赞哦～"]',
                'input.d-text', 'input.title',
                '[data-placeholder="标题"]', '.note-editor-wrapper input', '.edit-wrapper input',
            ):
                candidate = page.locator(selector)
                visible = await candidate.is_visible() if hasattr(candidate, 'is_visible') else True
                if await candidate.count() == 1 and visible:
                    title = candidate
                    break
            for selector in ('.ql-editor', '[data-placeholder="添加正文"]', '#post-textarea',
                             'div[contenteditable="true"]', '[role="textbox"]', '.post-content'):
                candidate = page.locator(selector)
                visible = await candidate.is_visible() if hasattr(candidate, 'is_visible') else True
                if await candidate.count() == 1 and visible:
                    body = candidate
                    body_selector = selector
                    break
            if title is not None and body is not None:
                break
            await asyncio.sleep(1)
        if title is None or body is None:
            raise BrowserPreparationError('EDITOR_CONTROL_AMBIGUOUS')
        # Creator Center can restore an autosaved body after a previous run;
        # clear the rich editor before filling so a retry cannot append text.
        try:
            if hasattr(title, 'click') and hasattr(title, 'press'):
                await title.click()
                await title.press('Control+A')
                await title.press('Backspace')
            if hasattr(body, 'click') and hasattr(body, 'press'):
                await body.click()
                await body.press('Control+A')
                await body.press('Backspace')
        except Exception:
            pass
        await title.fill(note.title)
        await body.fill(note.body)
        chosen_topics: list[str] = []
        if note.normalized_hashtags():
            chosen_topics = await self._insert_topics(page, note.normalized_hashtags(), body)
        actual_title = await title.input_value()
        actual_body = (await body.inner_text()).strip()
        normalize = lambda value: re.sub(r'\s+', ' ', value.replace('\r\n', '\n').replace('\xa0', ' ')).strip()
        expected_text = normalize(note.body)
        actual_text = normalize(actual_body)
        # The creator editor may append topic suggestions as hashtag tokens
        # after the text. They are platform UI metadata, so accept them only
        # when the operator-supplied body remains an exact prefix and every
        # extra token is a hashtag.
        body_matches = actual_text == expected_text or (
            actual_text.startswith(expected_text)
            and all(token.startswith('#') for token in actual_text[len(expected_text):].strip().split())
        )
        if actual_title != note.title or not body_matches:
            raise BrowserPreparationError(
                f'EDITOR_READBACK_MISMATCH: selector={body_selector!r}; title={actual_title[:120]!r}; body_prefix={actual_body[:240]!r}'
            )
        return {'status': 'awaiting_operator_review', 'account_key': note.account_key,
                'content_hash': fingerprint, 'platform_post_id': None,
                'published': False, 'images_require_visual_check': True,
                'account_identity_requires_visual_check': True,
                'topics': chosen_topics}

    async def _first_visible(self, page: Any, selectors: tuple[str, ...], *, attempts: int = 1):
        for _ in range(attempts):
            for selector in selectors:
                candidates = page.locator(selector)
                try:
                    count = await candidates.count()
                except Exception:
                    continue
                for index in range(count):
                    candidate = candidates if count == 1 else candidates.nth(index)
                    try:
                        visible = await candidate.is_visible() if hasattr(candidate, 'is_visible') else True
                    except Exception:
                        continue
                    if visible:
                        return candidate
            if attempts > 1:
                await asyncio.sleep(1)
        return None

    async def _topic_candidates(self, page: Any) -> list[tuple[str, str]]:
        """Read the topic picker's own suggestions: [(label, text), ...]."""
        root = await self._first_visible(page, (
            '.mention-suggest-mount-dom',
            '[class*="mention-suggest"]',
            '[class*="topic-suggest"]',
        ))
        if root is None:
            return []
        result: list[tuple[str, str]] = []
        for selector in ('[class*="tag-"]', 'li', '[role="option"]'):
            items = root.locator(selector)
            try:
                count = await items.count()
            except Exception:
                continue
            for index in range(count):
                item = items if count == 1 else items.nth(index)
                try:
                    text = str(await item.inner_text()).strip()
                except Exception:
                    continue
                if text and text not in [row[0] for row in result]:
                    result.append((text, text))
            if result:
                break
        return result

    @staticmethod
    def _topic_name(label: str) -> str:
        """First line of a suggestion, without the leading '#' or heat text."""
        text = str(label or "").strip()
        first = text.split("\n")[0].strip()
        return first.lstrip("#").strip()

    async def _focus_editor_end(self, page: Any, body: Any) -> None:
        """Put the caret at the end of the body before inserting a topic."""
        try:
            await body.click()
            await page.keyboard.press("Control+End")
            await asyncio.sleep(0.2)
        except Exception:
            pass

    async def _remove_typed_text(self, page: Any, count: int) -> None:
        try:
            for _ in range(max(0, count)):
                await page.keyboard.press("Backspace")
        except Exception:
            pass

    async def _insert_topics(self, page: Any, seeds: tuple[str, ...], body: Any = None) -> list[str]:
        """Pick real topics from Xiaohongshu's own suggestion list.

        Only suggestions the platform returns are selected, so tags are
        existing popular topics rather than invented words.  A seed with no
        matching suggestion has its typed text removed and is skipped.
        """
        chosen: list[str] = []
        for seed in seeds:
            if body is not None:
                await self._focus_editor_end(page, body)
            button = await self._first_visible(page, (
                'button.contentBtn.topic-btn',
                'button.topic-btn',
                '[class*="topic-btn"]',
                'button:has-text("话题")',
            ), attempts=3)
            if button is None:
                raise BrowserPreparationError('TOPIC_CONTROL_AMBIGUOUS')
            await button.click()
            await asyncio.sleep(0.4)
            await page.keyboard.insert_text(seed)
            match = None
            for _ in range(15):
                candidates = await self._topic_candidates(page)
                for label, _text in candidates:
                    name = self._topic_name(label)
                    if name == seed or (name and name.lower() == seed.lower()):
                        match = label
                        break
                if match is None:
                    for label, _text in candidates:
                        name = self._topic_name(label)
                        if name and (seed.lower() in name.lower() or name.lower() in seed.lower()):
                            match = label
                            break
                if match is not None:
                    break
                await asyncio.sleep(0.4)
            if match is None:
                try:
                    await page.keyboard.press('Escape')
                except Exception:
                    pass
                await asyncio.sleep(0.2)
                # Remove the typed seed (and the "#" the button may have
                # inserted) so the body text is never left corrupted.
                await self._remove_typed_text(page, len(seed) + 1)
                await asyncio.sleep(0.2)
                continue
            root = await self._first_visible(page, (
                '.mention-suggest-mount-dom',
                '[class*="mention-suggest"]',
                '[class*="topic-suggest"]',
            ))
            target = None
            if root is not None:
                for selector in ('[class*="tag-"]', 'li', '[role="option"]'):
                    items = root.locator(selector)
                    try:
                        count = await items.count()
                    except Exception:
                        continue
                    for index in range(count):
                        item = items if count == 1 else items.nth(index)
                        try:
                            if str(await item.inner_text()).strip() == match:
                                target = item
                                break
                        except Exception:
                            continue
                    if target is not None:
                        break
            if target is not None:
                await target.click()
            else:
                suggestion = page.locator(f'text="{match}"').first
                await suggestion.click()
            await asyncio.sleep(0.7)
            chosen.append(self._topic_name(match))
        return chosen

    async def _click_shadow_publish_button(self, *, page: Any, before_click=None) -> bool:
        """Click a visible publish button exposed only through a shadow root."""
        try:
            client = await page.context.new_cdp_session(page)
            try:
                document = await client.send("DOM.getDocument", {"depth": -1, "pierce": True})
                root = document.get("root", {}) if isinstance(document, dict) else {}
                stack = [root]
                matches = []
                while stack:
                    node = stack.pop()
                    if not isinstance(node, dict):
                        continue
                    attrs = node.get("attributes") if isinstance(node.get("attributes"), list) else []
                    attr_map = {str(attrs[index]): str(attrs[index + 1]) for index in range(0, len(attrs) - 1, 2)}
                    node_name = str(node.get("nodeName", "")).upper()
                    class_name = attr_map.get("class", "")
                    if node_name == "BUTTON" and ("bg-red" in class_name or "publish" in class_name.lower()):
                        matches.append(node)
                    for key in ("children", "shadowRoots", "contentDocument"):
                        value = node.get(key)
                        if isinstance(value, list):
                            stack.extend(value)
                        elif isinstance(value, dict):
                            stack.append(value)
                for node in matches:
                    node_id = node.get("nodeId")
                    if not isinstance(node_id, int):
                        continue
                    try:
                        resolved = await client.send('DOM.resolveNode', {'nodeId': node_id})
                        object_id = (resolved.get('object') or {}).get('objectId')
                        if not object_id:
                            continue
                        label = await client.send('Runtime.callFunctionOn', {
                            'objectId': object_id,
                            'functionDeclaration': "function(){return {text:(this.innerText||this.textContent||'').trim(),disabled:!!this.disabled}}",
                            'returnByValue': True,
                        })
                        value = (label.get('result') or {}).get('value') or {}
                        if value.get('text') != '发布' or value.get('disabled'):
                            continue
                        box = await client.send("DOM.getBoxModel", {"nodeId": node_id})
                        quad = (box.get("model") or {}).get("content") if isinstance(box, dict) else None
                        if not isinstance(quad, list) or len(quad) < 8:
                            continue
                        xs, ys = quad[0::2], quad[1::2]
                        if max(xs) <= min(xs) or max(ys) <= min(ys):
                            continue
                        if before_click:
                            before_click()
                        try:
                            await page.mouse.click((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
                        except Exception as exc:
                            raise PublishSubmissionUnknown("PUBLISH_CLICK_OUTCOME_UNKNOWN") from exc
                        return True
                    except (PublishSubmissionUnknown, OperationBlocked):
                        raise
                    except Exception:
                        continue
            finally:
                await client.detach()
        except (PublishSubmissionUnknown, OperationBlocked):
            raise
        except Exception:
            return False
        return False

    async def submit_publish(self, *, page: Any, before_click=None) -> dict[str, Any]:
        """Click the explicit platform publish button and leave result for recheck."""
        url = urlsplit(page.url)
        if url.hostname != 'creator.xiaohongshu.com' or url.scheme != 'https' or 'publish' not in url.path:
            raise BrowserPreparationError('OPEN_CREATOR_PUBLISH_PAGE')
        selectors = (
            'button:text-is("发布")',
            '.submit-button',
            '.publish-btn',
            '[class*="submit"] button',
        )
        clicked = False
        diagnostics = []
        for _ in range(15):
            candidates = []
            if hasattr(page, 'get_by_role'):
                candidates.append(page.get_by_role('button', name='发布', exact=True))
            candidates.extend(page.locator(selector) for selector in selectors)
            for candidate in candidates:
                count = await candidate.count()
                for index in range(count):
                    current = candidate if count == 1 else candidate.nth(index)
                    visible = await current.is_visible() if hasattr(current, 'is_visible') else True
                    enabled = await current.is_enabled() if hasattr(current, 'is_enabled') else True
                    text = (await current.inner_text()).strip() if hasattr(current, 'inner_text') else ''
                    diagnostics.append((count, index, visible, enabled, text[:80]))
                    if not visible or not enabled or text != '发布':
                        continue
                    if before_click:
                        before_click()
                    try:
                        await current.click()
                    except Exception as exc:
                        raise PublishSubmissionUnknown("PUBLISH_CLICK_OUTCOME_UNKNOWN") from exc
                    clicked = True
                    break
                if clicked:
                    break
            if clicked:
                break
            await asyncio.sleep(1)
        if not clicked:
            clicked = await self._click_shadow_publish_button(page=page,before_click=before_click)
        if not clicked:
            raise BrowserPreparationError(f'PUBLISH_BUTTON_AMBIGUOUS: {diagnostics[:20]!r}')
        try:
            await asyncio.sleep(2)
        except Exception as exc:
            raise PublishSubmissionUnknown("PUBLISH_CLICK_OUTCOME_UNKNOWN") from exc
        try:
            visible_text = await page.locator('body').inner_text()
        except Exception:
            visible_text = ''
        accepted = '/publish/success' in page.url or '发布成功' in visible_text
        if not accepted and hasattr(page, 'wait_for_timeout'):
            for _ in range(15):
                await page.wait_for_timeout(2000)
                visible_text = await page.locator('body').inner_text()
                accepted = '/publish/success' in page.url or '发布成功' in visible_text
                if accepted:
                    break
        return {'status': 'publish_submitted' if accepted else 'submitted_unknown', 'platform_post_id': None,
                'published': False, 'requires_requery': True, 'success_signal': accepted}
