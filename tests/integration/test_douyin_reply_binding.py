"""Offline browser fixture: only the bound reply composer can receive text."""
import asyncio
import importlib.util
from pathlib import Path
import pytest
from adapters.douyin.inbox import CommentBindingError, DouyinCommentOperator

ROOT=Path(__file__).resolve().parents[2]


def test_reply_editor_cannot_fall_back_to_top_level_comment():
    spec=importlib.util.spec_from_file_location('runner_test',ROOT/'scripts/open-platform-session.py')
    runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)
    executable=runner._installed_chromium()
    if not executable: pytest.skip('installed Playwright Chromium required')
    async def check():
        from playwright.async_api import async_playwright
        async with async_playwright() as runtime:
            browser=await runtime.chromium.launch(headless=True,executable_path=executable)
            try:
                page=await browser.new_page()
                html='''<meta charset="utf-8"><div contenteditable="true" id="top" data-placeholder="有爱评论，说点好听的~"></div><button id="top-send">发送</button>
                <div class="comment-item-fixture"><div class="comment-main-fixture"><div class="username-fixture">访客</div><div class="text-fixture"><img alt="[一起加油]"></div>
                <button onclick="document.querySelector('#composer').hidden=false">回复</button><div id="composer" hidden><div><div contenteditable="true" data-placeholder="回复 访客："></div></div><button onclick="window.sent='reply'">发送</button></div></div></div>'''
                await page.route('https://creator.douyin.com/**',lambda route:route.fulfill(body=html,content_type='text/html'))
                await page.goto('https://creator.douyin.com/creator-micro/work-management/work-detail/7696312218916310308')
                comment={'id':'123','text':'[一起加油]','author':'访客','video_id':'7696312218916310308','parent_id':'0','reply_count':0}
                operator=DouyinCommentOperator(comment['video_id']);operator.observed[comment['id']]=comment
                send=await operator.prepare_reply(page,comment,'一起加油～')
                assert await page.locator('#top').inner_text()==''
                assert await page.evaluate('window.sent') is None
                await send.click()
                assert await page.evaluate('window.sent')=='reply'
                operator.observed['456']={**comment,'id':'456'}
                with pytest.raises(CommentBindingError,match='COMMENT_ID_AMBIGUOUS'):
                    await operator.prepare_reply(page,comment,'不能发')
            finally: await browser.close()
    asyncio.run(check())
