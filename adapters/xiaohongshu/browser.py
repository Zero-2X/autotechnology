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


# Xiaohongshu rejects titles longer than 20 characters.
TITLE_MAX_LENGTH = 20


def fit_title(title: str, limit: int = TITLE_MAX_LENGTH) -> str:
    """Trim a title to the platform limit without leaving trailing spaces."""
    value = str(title or "").strip()
    return value[:limit].strip() if len(value) > limit else value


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
        effective_title = fit_title(note.title)
        # The platform input enforces 20 characters; typing via fill may be
        # silently truncated by the field, so use JS set + input event for the
        # exact string and verify it afterwards.
        await title.fill(effective_title)
        try:
            if hasattr(title, "evaluate"):
                await title.evaluate(
                    "el => { el.value = el.value.slice(0, 20); el.dispatchEvent(new Event('input', {bubbles: true})); }"
                )
        except Exception:
            pass
        # ProseMirror turns each newline into a new paragraph, so blank lines in
        # the markdown body would render as a big gap; collapse to single lines.
        clean_body = re.sub(r"\n{2,}", "\n", note.body)
        await body.fill(clean_body)
        chosen_topics: list[str] = []
        if note.normalized_hashtags():
            chosen_topics = await self._insert_topics(
                page, note.normalized_hashtags(), body, base_text=clean_body)
        actual_title = await title.input_value()
        actual_body = (await body.inner_text()).strip()
        normalize = lambda value: re.sub(r'\s+', ' ', value.replace('\r\n', '\n').replace('\xa0', ' ')).strip()
        expected_text = normalize(re.sub(r"\n{2,}", "\n", note.body))
        actual_text = normalize(actual_body)
        # The creator editor may append topic suggestions as hashtag tokens
        # after the text. They are platform UI metadata, so accept them only
        # when the operator-supplied body remains an exact prefix and every
        # extra token is a hashtag.
        body_matches = actual_text == expected_text or (
            actual_text.startswith(expected_text)
            and all(token.startswith('#') for token in actual_text[len(expected_text):].strip().split())
        )
        if actual_title != effective_title or not body_matches:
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

    _TOPIC_SCAN_JS = r"""
    () => {
      const out = [];
      const containers = Array.from(document.querySelectorAll(
        '.mention-suggest-mount-dom, [class*="mention-suggest"], [class*="topic-suggest"], [class*="topic-list"], [class*="suggest"]'
      ));
      const roots = containers.length ? containers : [];
      for (const root of roots) {
        for (const el of root.querySelectorAll('*')) {
          if (el.children.length) continue;
          const text = (el.innerText || el.textContent || '').trim();
          if (text.startsWith('#') && text.length >= 2 && text.length <= 80) out.push(text);
        }
      }
      return Array.from(new Set(out)).slice(0, 30);
    }
    """

    async def _topic_candidates(self, page: Any) -> list[tuple[str, str]]:
        """Read the topic picker's own suggestions: [(label, text), ...]."""
        if hasattr(page, 'evaluate'):
            try:
                texts = await page.evaluate(self._TOPIC_SCAN_JS)
            except Exception:
                texts = None
            if texts:
                return [(str(text), str(text)) for text in texts]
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

    async def _topic_search_input(self, page: Any):
        """Visible search input inside the opened topic picker, if any."""
        containers = await self._first_visible(page, (
            '.mention-suggest-mount-dom',
            '[class*="mention-suggest"]',
            '[class*="topic-suggest"]',
            '[class*="topic-list"]',
            '[class*="suggest"]',
        ))
        candidates = (
            'input[placeholder*="话题"]', 'input[placeholder*="搜索"]',
            'input[placeholder*="topic"]', 'input[type="search"]',
        )
        if containers is not None:
            for selector in candidates:
                try:
                    field = containers.locator(selector)
                    count = await field.count()
                except Exception:
                    continue
                visible = await field.is_visible() if hasattr(field, 'is_visible') else True
                if count and visible:
                    return field if count == 1 else getattr(field, 'first', field)
        for selector in candidates:
            field = page.locator(selector)
            try:
                visible = await field.is_visible() if hasattr(field, 'is_visible') else True
                if await field.count() and visible:
                    return field if await field.count() == 1 else getattr(field, 'first', field)
            except Exception:
                continue
        return None

    async def _focus_editor_end(self, page: Any, body: Any) -> None:
        """Put the caret at the real end of the body (JS range, not a click)."""
        if hasattr(body, 'evaluate'):
            try:
                await body.evaluate(
                    "el => { el.focus(); const r = document.createRange(); "
                    "r.selectNodeContents(el); r.collapse(false); "
                    "const s = window.getSelection(); s.removeAllRanges(); s.addRange(r); }"
                )
                await asyncio.sleep(0.15)
                return
            except Exception:
                pass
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

    async def _restore_body(self, body: Any, text: str) -> None:
        """Re-fill the editor with the saved article text after a failed seed."""
        try:
            await body.fill(text)
        except Exception:
            pass

    async def _click_topic_suggestion(self, page: Any, match: str) -> None:
        """Click one suggestion by its visible text."""
        name = self._topic_name(match)
        for selector in (
            f'.recommend-topic-wrapper .tag-group:not(.tag-group-measure) .tag:text-is("{match}")',
            f'.recommend-topic-wrapper .tag:text-is("{match}")',
            f'.mention-suggest-mount-dom >> text="{match}"',
            f'[class*="mention-suggest"] >> text="{match}"',
            f'text="{match}"',
            f'text="#{name}"',
        ):
            target = await self._first_visible(page, (selector,))
            if target is not None:
                await target.click()
                return
        if hasattr(page, 'get_by_text'):
            try:
                target = page.get_by_text(name, exact=True).first
                await target.click()
                return
            except Exception:
                pass
        raise BrowserPreparationError('TOPIC_SUGGESTION_NOT_CLICKABLE')

    _PAGE_TOPIC_CHIPS_JS = r"""
    () => {
      const out = [];
      const seen = new Set();
      const nodes = document.querySelectorAll('.recommend-topic-wrapper .tag, [class*="recommend-topic"] [class*="tag"]');
      for (const el of nodes) {
        if (el.closest('.tag-group-measure')) continue;
        if (el.closest('input, textarea, [contenteditable="true"], [contenteditable=""]')) continue;
        const rect = el.getBoundingClientRect();
        if (rect.width <= 0 || rect.height <= 0) continue;
        const text = (el.innerText || el.textContent || '').trim();
        if (!text.startsWith('#') || text.length < 2 || text.length > 30) continue;
        if (text.includes('\n')) continue;
        if (!seen.has(text)) { seen.add(text); out.push(text); }
      }
      return out.slice(0, 40);
    }
    """

    async def _page_topic_chips(self, page: Any) -> list[str]:
        """Visible platform-provided topic chips on the creator page."""
        if not hasattr(page, 'evaluate'):
            return []
        try:
            texts = await page.evaluate(self._PAGE_TOPIC_CHIPS_JS)
        except Exception:
            return []
        return [str(text) for text in (texts or []) if str(text).startswith('#')]

    @staticmethod
    def _match_topics(seeds: tuple[str, ...], labels: list[str]) -> list[str]:
        """Pick labels matching seeds: exact first, then substring."""
        matched: list[str] = []
        for seed in seeds:
            low = str(seed or '').strip().lstrip('#').strip()[:30].lower()
            if not low:
                continue
            for label in labels:
                name = XiaohongshuDraftPreparer._topic_name(label).lower()
                if name and name == low and label not in matched:
                    matched.append(label)
            for label in labels:
                name = XiaohongshuDraftPreparer._topic_name(label).lower()
                if name and (low in name or name in low) and label not in matched:
                    matched.append(label)
        return matched

    async def _insert_topics(self, page: Any, seeds: tuple[str, ...], body: Any = None,
                             base_text: str = "") -> list[str]:
        """Pick real topics from Xiaohongshu's own suggestion list.

        Only suggestions the platform returns are selected, so tags are
        existing popular topics rather than invented words.  Page-provided
        topic chips are clicked first; the topic picker is the fallback.
        """
        chosen: list[str] = []
        typed_in_body = False
        chips: list[str] = []
        for _ in range(10):
            chips = await self._page_topic_chips(page)
            if chips:
                break
            await asyncio.sleep(0.5)
        if chips:
            if body is not None:
                await self._focus_editor_end(page, body)
            matches = self._match_topics(seeds, chips)
            if not matches:
                # The row is truncated behind 「更多」; expand it and re-read.
                more = await self._first_visible(page, (
                    '.recommend-topic-wrapper .tag:has-text("更多")',
                    '.recommend-topic-wrapper >> text=更多',
                ))
                if more is not None:
                    try:
                        await more.click()
                        await asyncio.sleep(0.5)
                        chips = await self._page_topic_chips(page)
                        matches = self._match_topics(seeds, chips)
                    except Exception:
                        pass
            for label in matches[:3]:
                try:
                    await self._click_topic_suggestion(page, label)
                    await asyncio.sleep(0.6)
                    chosen.append(self._topic_name(label))
                except Exception:
                    continue
            if chosen:
                return chosen
        for raw_seed in seeds:
            # Xiaohongshu rejects topic input over 30 characters; never type a
            # longer seed (a picker insert would surface "话题最多只可输入30个字符").
            seed = str(raw_seed or '').strip().lstrip('#').strip()[:30]
            if not seed:
                continue
            button = await self._first_visible(page, (
                'button.contentBtn.topic-btn',
                'button.topic-btn',
                '[class*="topic-btn"]',
                'button:has-text("话题")',
            ), attempts=3)
            if button is None:
                raise BrowserPreparationError('TOPIC_CONTROL_AMBIGUOUS')
            await button.click()
            await asyncio.sleep(0.5)
            # The picker may list hot topics immediately or open a search input
            # first.  Prefer that input so typing never touches the article body.
            field = await self._topic_search_input(page)
            if field is not None:
                try:
                    await field.fill(seed)
                except Exception:
                    try:
                        await field.click()
                        await page.keyboard.insert_text(seed)
                    except Exception:
                        field = None
            if field is None:
                # Xiaohongshu's picker is a typeahead inside the editor: the
                # 话题 button inserts "#" at the caret and typed text drives
                # the suggestion popup.  Put the caret at the real end first
                # (JS range, because click() lands mid-text in ProseMirror).
                if body is not None:
                    await self._focus_editor_end(page, body)
                await page.keyboard.insert_text(seed)
                typed_in_body = True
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
                if typed_in_body and body is not None:
                    # Restore the exact article text so a missed seed never
                    # leaves "#seed" inside the body.
                    if base_text:
                        await self._restore_body(body, base_text)
                    else:
                        await self._remove_typed_text(page, len(seed) + 1)
                    await asyncio.sleep(0.2)
                continue
            await self._click_topic_suggestion(page, match)
            await asyncio.sleep(0.7)
            chosen.append(self._topic_name(match))
            if field is not None:
                try:
                    await page.keyboard.press('Escape')
                except Exception:
                    pass
                await asyncio.sleep(0.2)
        if not chosen and hasattr(page, 'content'):
            try:
                root = Path(__file__).resolve().parents[2] / '.local'
                root.mkdir(parents=True, exist_ok=True)
                (root / 'xhs-topic-debug.html').write_text(
                    await page.content(), encoding='utf-8')
            except Exception:
                pass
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
