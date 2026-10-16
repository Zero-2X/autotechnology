"""Offline Studio fixture, not evidence of a live YouTube channel upload."""
import asyncio
import importlib.util
from pathlib import Path
import pytest
from adapters.platform_browser.youtube import prepare_youtube_visibility, YouTubePreparationError, youtube_options

ROOT=Path(__file__).resolve().parents[2]
CONTENT={'title':'Jev decision models','body':'A source-grounded explanation.', 'hashtags':['#Jev'],
         'youtube_options':{'visibility':'UNLISTED','made_for_kids':False}}


def test_missing_youtube_choices_cannot_default_to_a_public_upload():
    for content in ({}, {'youtube_options':{'visibility':'PUBLIC'}}, {'youtube_options':{'visibility':'PUBLIC','made_for_kids':'false'}}):
        with pytest.raises(ValueError):youtube_options(content)
    assert youtube_options(CONTENT)['visibility']=='UNLISTED'


def test_wizard_binds_audience_and_visibility_without_final_submission():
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
                await page.route('https://studio.youtube.com/**',lambda route:route.fulfill(body=html,content_type='text/html'))
                await page.goto('https://studio.youtube.com/channel/test')
                result=await prepare_youtube_visibility(page,CONTENT,timeout=10)
                assert result=={'visibility':'UNLISTED','made_for_kids':False,'wizard_steps':2}
                assert await page.evaluate('window.sent') is None
                assert await page.locator('[name="UNLISTED"]').get_attribute('aria-checked')=='true'
                await page.reload()
                await page.locator('#checks').evaluate("e=>e.textContent='Copyright claim'")
                with pytest.raises(YouTubePreparationError,match='COPYRIGHT_ISSUE'):
                    await prepare_youtube_visibility(page,CONTENT,timeout=10)
                assert await page.evaluate('window.sent') is None
                await page.reload()
                await page.locator('#title-textarea #textbox').fill('Different video')
                with pytest.raises(YouTubePreparationError,match='TITLE_READBACK_MISMATCH'):
                    await prepare_youtube_visibility(page,CONTENT,timeout=10)
                assert await page.evaluate('window.steps')==0
            finally:await browser.close()
    asyncio.run(check())
