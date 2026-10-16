"""Reply only inside a uniquely bound incoming comment, through visible UI."""
from __future__ import annotations
import asyncio
import re
from urllib.parse import urlsplit


class CommentBindingError(RuntimeError):
    pass


def public_comments(document):
    """Extract public fields from responses the official page itself requested."""
    found = []
    def walk(value):
        if isinstance(value, dict):
            if value.get('cid') and isinstance(value.get('text'), str):
                user = value.get('user') or {}
                found.append({'id': str(value['cid']), 'text': value['text'],
                    'video_id': str(value.get('aweme_id') or ''), 'author': str(user.get('nickname') or ''),
                    'reply_count': int(value.get('reply_comment_total') or 0),
                    'parent_id': str(value.get('reply_id') or value.get('reply_to_reply_id') or '0')})
            for child in value.values(): walk(child)
        elif isinstance(value, list):
            for child in value: walk(child)
    walk(document)
    return found


class DouyinCommentOperator:
    def __init__(self, video_id):
        if not re.fullmatch(r'\d{10,25}', str(video_id)):
            raise ValueError('invalid public video ID')
        self.video_id = str(video_id)
        self.observed = {}
        self.tasks = set()

    def attach(self, page):
        def receive(response):
            task = asyncio.create_task(self.capture(response))
            self.tasks.add(task)
            task.add_done_callback(self.tasks.discard)
        page.on('response', receive)

    async def capture(self, response):
        parts = urlsplit(response.url)
        if parts.scheme != 'https' or parts.hostname != 'creator.douyin.com' or 'comment' not in parts.path.lower():
            return
        try:
            for comment in public_comments(await response.json()):
                if comment['video_id'] == self.video_id:
                    self.observed[comment['id']] = comment
        except (ValueError, TypeError, AttributeError):
            pass
        except Exception:
            # Navigation may cancel an observation; it never confirms a send.
            pass

    def validate_page(self, page):
        parts = urlsplit(page.url)
        if parts.scheme != 'https' or parts.hostname != 'creator.douyin.com' or parts.path != f'/creator-micro/work-management/work-detail/{self.video_id}':
            raise CommentBindingError('VIDEO_PAGE_MISMATCH')

    async def roots(self, page):
        self.validate_page(page)
        await page.get_by_role('tab', name='评论管理', exact=True).wait_for(state='visible', timeout=45000)
        for _ in range(15):
            if self.observed or '没有更多评论' in await page.locator('body').inner_text(): break
            await asyncio.sleep(1)
        if self.tasks: await asyncio.gather(*tuple(self.tasks), return_exceptions=True)
        return [row for row in self.observed.values() if row['parent_id'] in {'0', ''} and row['text'].strip()]

    async def bind_row(self, page, comment):
        self.validate_page(page)
        if self.observed.get(comment['id']) != comment:
            raise CommentBindingError('COMMENT_NOT_OBSERVED')
        # DOM has no cid attribute. A unique author + exact text (including
        # emoji alt) binds an observed cid; ambiguous duplicates are refused.
        same = [c for c in self.observed.values() if c['author'] == comment['author'] and c['text'] == comment['text'] and c['parent_id'] in {'0', ''}]
        if len(same) != 1:
            raise CommentBindingError('COMMENT_ID_AMBIGUOUS')
        rows = page.locator('[class*="comment-item-"]')
        matches = []
        for i in range(await rows.count()):
            row = rows.nth(i)
            author = row.locator(':scope > [class*="comment-main-"] > [class*="username-"]')
            text = row.locator(':scope > [class*="comment-main-"] > [class^="text-"]')
            if await author.count() != 1 or await text.count() != 1: continue
            message = await text.evaluate("e=>{const c=e.cloneNode(true);c.querySelectorAll('img[alt]').forEach(i=>i.replaceWith(document.createTextNode(i.alt)));return c.textContent}")
            if (await author.inner_text()).strip() == comment['author'] and message.strip() == comment['text'].strip():
                matches.append(row)
        if len(matches) != 1:
            raise CommentBindingError('COMMENT_ROW_NOT_UNIQUE')
        return matches[0]

    async def prepare_reply(self, page, comment, text):
        if not text.strip() or len(text) > 300: raise ValueError('reply must be 1-300 characters')
        row = await self.bind_row(page, comment)
        button = row.get_by_role('button', name='回复', exact=True)
        if await button.count() != 1: raise CommentBindingError('REPLY_BUTTON_NOT_UNIQUE')
        await button.click()
        editor = row.locator('[contenteditable="true"][data-placeholder^="回复 "]')
        await editor.wait_for(state='visible', timeout=10000)
        if await editor.count() != 1 or await editor.get_attribute('data-placeholder') != f"回复 {comment['author']}：":
            raise CommentBindingError('REPLY_RECIPIENT_MISMATCH')
        await editor.fill(text)
        if (await editor.inner_text()).strip() != text.strip():
            raise CommentBindingError('REPLY_READBACK_MISMATCH')
        composer = editor.locator('xpath=../..')
        send = composer.get_by_role('button', name='发送', exact=True)
        if await send.count() != 1 or not await send.is_enabled():
            raise CommentBindingError('REPLY_SEND_NOT_UNIQUE')
        return send

    async def verify_reply(self, page, comment, text):
        """Refresh independently; never treat a click or an editor as delivery."""
        await asyncio.sleep(3)
        self.observed.clear()
        await page.reload(wait_until='domcontentloaded')
        await self.roots(page)
        root = self.observed.get(comment['id'])
        if root is None: return None
        row = await self.bind_row(page, root)
        # The official workbench may initially collapse the reply list.
        expand = row.get_by_text(re.compile(r'展开.*回复|查看.*回复'))
        if await expand.count() == 1 and await expand.is_visible():
            await expand.click()
        for _ in range(12):
            replies = [c for c in self.observed.values() if c['text'] == text and c['parent_id'] == comment['id']]
            if replies and text in await row.inner_text():
                return replies[0]
            await asyncio.sleep(1)
        # A send response alone remains ambiguous without refreshed UI proof.
        return None
