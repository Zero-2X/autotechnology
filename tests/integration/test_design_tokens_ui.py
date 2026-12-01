"""Full console visual smoke with synthetic routes; no real service or platform."""
import asyncio
from copy import deepcopy
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from playwright.async_api import async_playwright

from modules.operations.policy import default_policy
from modules.operations.account_health import health_report


def test_shared_foundations_in_full_console_desktop_mobile_and_keyboard():
    root=Path(__file__).resolve().parents[2];web=root/'apps/web-console/src'
    screenshots=root/'.local/quality-pilot/browser-u01';screenshots.mkdir(parents=True,exist_ok=True)
    fixture={'tasks':[], 'accounts':[{'id':'fixture-account','platform':'X','name':'Synthetic Engineering','handle':'@fixture','owner':'合成运营','locale':'en-US','topics':'工程实践','status':'pending','posts':'0','health':'未观察'}],
        'contents':[{'id':'fixture-content','title':'让技术内容的每个结论都有依据','account':'Synthetic Engineering','accountId':'fixture-account','status':'review','updated':'合成预览','body':'从来源、事实核对到跨语言表达，先整理证据，再生成适合受众的解释。','variants':[{'platform':'X','title':'Explain with evidence','body':'Start with evidence. Keep the engineering limits visible.'}]}],
        'inbox':[], 'settings':{'apiBase':'http://fixture.test','runMode':'manual_export','toggles':{}}}
    policy=default_policy()
    html=(web/'index.html').read_text(encoding='utf-8')
    html=re.sub(r'const XHS_ACCOUNT=\{[^;]+;', 'const XHS_ACCOUNT='+json.dumps({'id':'fixture-xhs','platform':'小红书','name':'合成技术账号','handle':'@fixture-xhs','owner':'合成运营','locale':'zh-CN','topics':'AI 工程','posts':'0'},ensure_ascii=False)+';',html,count=1)
    async def exercise():
        async with async_playwright() as runtime:
            browser=await runtime.chromium.launch(headless=True)
            page=await browser.new_page(viewport={'width':1440,'height':1000},device_scale_factor=1)
            external=[];mutations=[]
            async def route(request):
                url=urlsplit(request.request.url);path=url.path
                if url.hostname=='fixture.test' and path=='/':
                    await request.fulfill(body=html,content_type='text/html');return
                if url.hostname=='fixture.test' and path.startswith('/assets/'):
                    asset=web/path.lstrip('/')
                    if asset.is_file():await request.fulfill(path=str(asset));return
                if path=='/internal/auth/session':data={'authentication_required':False,'authenticated':False}
                elif path=='/internal/console/state':data={'state':deepcopy(fixture),'revision':'fixture-revision'}
                elif path=='/internal/operations/policy':data={**policy,'development_direct_publish':False}
                elif path=='/internal/operations/account-health':data=health_report(policy,fixture)
                elif path=='/internal/operations/browser-recovery':data={'records':[]}
                else:data={}
                if request.request.method not in {'GET','HEAD'}:mutations.append(path)
                if url.hostname not in {'fixture.test','127.0.0.1','localhost'}:external.append(request.request.url)
                await request.fulfill(json={'data':data,'status':'ok'})
            await page.route('**/*',route)
            await page.goto('http://fixture.test/')
            await page.wait_for_function("Array.from(document.styleSheets).some(s=>s.href?.endsWith('product-finish.css'))")
            await page.locator('.work-feature').wait_for()
            await page.screenshot(path=str(screenshots/'overview-desktop.png'),full_page=True)
            await page.keyboard.press('Tab')
            primary=page.locator('.work-feature .primary-btn').first
            await primary.focus()
            assert await primary.evaluate("e=>getComputedStyle(e).outlineWidth")=='2px'
            assert await primary.evaluate("e=>getComputedStyle(e).height")=='44px'
            assert await primary.evaluate("e=>getComputedStyle(e).borderRadius")=='10px'
            assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            await page.locator('.nav-btn[data-view=accounts]').click()
            await page.locator('.account-health-row').wait_for()
            health=page.locator('.account-health-row button').first
            assert await health.evaluate('e=>parseFloat(getComputedStyle(e).height)')>=44
            assert await health.evaluate('e=>parseFloat(getComputedStyle(e).fontSize)')>=13
            await page.screenshot(path=str(screenshots/'accounts-desktop.png'),full_page=True)
            await page.evaluate("document.documentElement.style.setProperty('--color-action','#35564b')")
            assert await page.locator('.console-auth-card [type=submit]').evaluate('e=>getComputedStyle(e).backgroundColor')=='rgb(53, 86, 75)'
            assert await primary.evaluate('e=>getComputedStyle(e).backgroundColor')=='rgb(53, 86, 75)'
            await page.evaluate("document.documentElement.style.removeProperty('--color-action')")
            await page.emulate_media(reduced_motion='reduce')
            assert await health.evaluate('e=>getComputedStyle(e).transitionDuration')=='0s'
            await page.set_viewport_size({'width':390,'height':844})
            assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            await page.screenshot(path=str(screenshots/'accounts-mobile.png'),full_page=True)
            await page.locator('.nav-btn[data-view=overview]').click()
            assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            await page.screenshot(path=str(screenshots/'overview-mobile.png'),full_page=True)
            await page.evaluate("document.querySelector('.console-auth-overlay').hidden=false")
            assert await page.locator('.console-auth-card input').first.evaluate('e=>getComputedStyle(e).height')=='44px'
            assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            await page.screenshot(path=str(screenshots/'login-mobile.png'))
            # Existing hydration may save its synthetic projection and POST a
            # read-only guard. No browser/publish/reply action may be requested.
            assert not external and set(mutations)<={'/internal/operations/guard','/internal/console/state'}
            await browser.close()
    asyncio.run(exercise())
