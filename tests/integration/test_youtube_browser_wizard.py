"""Offline Studio fixture, not evidence of a live YouTube channel upload."""
import asyncio
import importlib.util
from pathlib import Path
import pytest
from adapters.platform_browser.youtube import prepare_youtube_visibility, verify_youtube_visibility, YouTubePreparationError, youtube_options

ROOT=Path(__file__).resolve().parents[2]
CONTENT={'title':'Jev decision models','body':'A source-grounded explanation.', 'hashtags':['#Jev'],
         'youtube_options':{'visibility':'UNLISTED','made_for_kids':False}}


def test_missing_youtube_choices_cannot_default_to_a_public_upload():
    for content in ({}, {'youtube_options':{'visibility':'PUBLIC'}}, {'youtube_options':{'visibility':'PUBLIC','made_for_kids':'false'}}):
        with pytest.raises(ValueError):youtube_options(content)
    assert youtube_options(CONTENT)['visibility']=='UNLISTED'


@pytest.mark.parametrize("visibility,kids", [("PRIVATE",True),("UNLISTED",False),("PUBLIC",False)])
def test_wizard_binds_audience_and_visibility_without_final_submission(visibility,kids):
    content={**CONTENT,"youtube_options":{"visibility":visibility,"made_for_kids":kids}}
    spec=importlib.util.spec_from_file_location('youtube_fixture_runner',ROOT/'scripts/open-platform-session.py')
    runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)
    executable=runner._installed_chromium()
    if not executable:pytest.skip('Playwright Chromium not installed')
    async def check():
        from playwright.async_api import async_playwright
        async with async_playwright() as runtime:
            browser=await runtime.chromium.launch(headless=True,executable_path=executable)
            try:
                page=await browser.new_page()
                html='''<meta charset="utf-8"><button onclick="window.sent='outer'">Publish</button>
                <ytcp-uploads-dialog><div id="details"><div id="title-textarea"><div id="textbox" contenteditable="true">Jev decision models</div></div>
                <div id="description-textarea"><div id="textbox" contenteditable="true" style="white-space:pre-wrap">A source-grounded explanation.

#Jev</div></div><tp-yt-paper-radio-button role="radio" name="VIDEO_MADE_FOR_KIDS_NOT_MFK" aria-checked="false" onclick="this.setAttribute('aria-checked','true')">No, it's not made for kids</tp-yt-paper-radio-button></div>
                <div id="checks" hidden>No issues found</div><div id="visibility" hidden><tp-yt-paper-radio-button role="radio" name="UNLISTED" aria-checked="false" onclick="this.setAttribute('aria-checked','true')">Unlisted</tp-yt-paper-radio-button>
                <button id="done-button" onclick="window.sent='save'">Save</button></div><button id="next-button" onclick="advance()">Next</button></ytcp-uploads-dialog>
                <script>window.steps=0;function advance(){window.steps++;if(window.steps===1){document.querySelector('#details').hidden=true;document.querySelector('#checks').hidden=false}if(window.steps===2){document.querySelector('#checks').hidden=true;document.querySelector('#visibility').hidden=false;document.querySelector('#next-button').hidden=true}}</script>'''
                html=html.replace('name="UNLISTED"',f'name="{visibility}"')
                if kids: html=html.replace('VIDEO_MADE_FOR_KIDS_NOT_MFK','VIDEO_MADE_FOR_KIDS_MFK')
                await page.route('https://studio.youtube.com/**',lambda route:route.fulfill(body=html,content_type='text/html'))
                await page.goto('https://studio.youtube.com/channel/test')
                result=await prepare_youtube_visibility(page,content,timeout=10)
                assert result=={'visibility':visibility,'made_for_kids':kids,'wizard_steps':2}
                assert await page.evaluate('window.sent') is None
                assert await page.locator(f'[name="{visibility}"]').get_attribute('aria-checked')=='true'
                await page.reload()
                await page.locator('#checks').evaluate("e=>e.textContent='Copyright claim'")
                with pytest.raises(YouTubePreparationError,match='COPYRIGHT_ISSUE'):
                    await prepare_youtube_visibility(page,content,timeout=10)
                assert await page.evaluate('window.sent') is None
                await page.reload()
                await page.locator('#title-textarea #textbox').fill('Different video')
                with pytest.raises(YouTubePreparationError,match='TITLE_READBACK_MISMATCH'):
                    await prepare_youtube_visibility(page,content,timeout=10)
                assert await page.evaluate('window.steps')==0
            finally:await browser.close()
    asyncio.run(check())


def test_final_readback_rejects_changed_ambiguous_and_stale_checked_choices():
    async def check():
        from playwright.async_api import async_playwright
        async with async_playwright() as runtime:
            browser=await runtime.chromium.launch(headless=True)
            try:
                page=await browser.new_page()
                html='''<ytcp-uploads-dialog>
                <tp-yt-paper-radio-button name="PRIVATE" aria-checked="true" checked>Private</tp-yt-paper-radio-button>
                <tp-yt-paper-radio-button name="UNLISTED" aria-checked="false">Unlisted</tp-yt-paper-radio-button>
                <tp-yt-paper-radio-button name="PUBLIC" aria-checked="false">Public</tp-yt-paper-radio-button>
                <button id="done-button" onclick="window.sent=true">Save</button></ytcp-uploads-dialog>'''
                await page.route('https://studio.youtube.com/**',lambda route:route.fulfill(body=html,content_type='text/html'))
                await page.goto('https://studio.youtube.com/channel/fixture')
                for name in ('PRIVATE','UNLISTED','PUBLIC'):
                    await page.locator('tp-yt-paper-radio-button').evaluate_all('(nodes,name)=>nodes.forEach(n=>n.setAttribute("aria-checked",String(n.getAttribute("name")===name)))',name)
                    content={**CONTENT,'youtube_options':{'visibility':name,'made_for_kids':False}}
                    _,result=await verify_youtube_visibility(page,content)
                    assert result=={'requested':name,'observed':name,'verified':True,'scope':'composer_only'}
                    assert await page.evaluate('window.sent') is None
                private={**CONTENT,'youtube_options':{'visibility':'PRIVATE','made_for_kids':False}}
                # PRIVATE still has a stale checked attribute, but explicit ARIA false wins.
                with pytest.raises(YouTubePreparationError,match='READBACK_MISMATCH'):
                    await verify_youtube_visibility(page,private)
                await page.locator('[name="PRIVATE"]').evaluate('e=>e.setAttribute("aria-checked","true")')
                with pytest.raises(YouTubePreparationError,match='READBACK_MISMATCH'):
                    await verify_youtube_visibility(page,private)
                await page.reload()
                await page.locator('[name="PRIVATE"]').evaluate('e=>e.after(e.cloneNode(true))')
                with pytest.raises(YouTubePreparationError,match='CONTROL_NOT_UNIQUE'):
                    await verify_youtube_visibility(page,private)
                await page.reload()
                await page.locator('#done-button').evaluate('e=>e.after(e.cloneNode(true))')
                with pytest.raises(YouTubePreparationError,match='BUTTON_NOT_UNIQUE'):
                    await verify_youtube_visibility(page,private)
                await page.reload()
                await page.locator('#done-button').evaluate('e=>e.disabled=true')
                with pytest.raises(YouTubePreparationError,match='PROCESSING_NOT_READY'):
                    await verify_youtube_visibility(page,private)
                assert await page.evaluate('window.sent') is None
            finally: await browser.close()
    asyncio.run(check())
