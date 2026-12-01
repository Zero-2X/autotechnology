"""Full-page navigation against synthetic services; every request is intercepted."""
import asyncio
from contextlib import asynccontextmanager
from copy import deepcopy
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from playwright.async_api import async_playwright

from modules.operations.policy import default_policy
from modules.operations.account_health import health_report

ROOT=Path(__file__).resolve().parents[2]
WEB=ROOT/'apps/web-console/src'


@asynccontextmanager
async def console(runtime,fragment='',state_route=None,wait_loaded=True,init_script=None,service_route=None,allowed_mutations=()):
    browser=await runtime.chromium.launch(headless=True)
    page=await browser.new_page(viewport={'width':1440,'height':1000},reduced_motion='reduce')
    if init_script:await page.add_init_script(init_script)
    errors=[]
    page.on('pageerror',lambda error:errors.append(str(error)))
    policy=default_policy();policy['automation_controls']={'continuous_publish_enabled':False,'review_mode':'manual'}
    pilot={'id':'fixture-pilot','name':'合成试点排期','status':'planned','owner':'合成运营','backup':'合成审核','start_at':'2026-11-02T00:00:00Z','end_at':'2026-11-09T00:00:00Z','account_keys':['fixture-account'],'items':[],'publish_limits':{'daily_publish':1,'weekly_publish':5},'review_log':[],'stop_conditions':['合成异常']}
    state={'tasks':[{'id':'TASK-fixture','title':'合成审核任务','type':'审核','owner':'合成运营','priority':'high','status':'todo','due':'待处理'}],
        'accounts':[{'id':'fixture-account','platform':'X','name':'Synthetic Engineering','handle':'@fixture','owner':'合成运营','locale':'en-US','topics':'AI 工程','status':'pending','posts':'0','health':'未观察'}],
        'contents':[{'id':'content-'+status,'title':title,'status':status,'account':'Synthetic Engineering','accountId':'fixture-account','body':'合成技术内容，供导航验收。','updated':'合成预览','variants':[{'platform':'X','title':title,'body':'Synthetic navigation content.'}]} for status,title in [('draft','工程草稿'),('review','待审核的解释'),('ready','已审核的内容'),('submitted','等待回执的内容'),('published','已发布记录')]],
        'inbox':[], 'settings':{'apiBase':'http://fixture.test','runMode':'manual_export','toggles':{}}}
    state['contents'][2]['approval']={'facts_checked':True,'style_checked':True,'rights_checked':True,'media_checked':True,'platforms':['X'],'reviewedAt':'2026-11-02T00:00:00Z','reviewer_id':'synthetic-reviewer'}
    html=(WEB/'index.html').read_text(encoding='utf-8')
    html=re.sub(r'const XHS_ACCOUNT=\{[^;]+;', 'const XHS_ACCOUNT='+json.dumps({'id':'fixture-xhs','platform':'小红书','name':'合成技术账号','handle':'@fixture-xhs','owner':'合成运营','locale':'zh-CN','topics':'AI 工程','posts':'0'},ensure_ascii=False)+';',html,count=1)
    calls=[]
    async def route(request):
        url=urlsplit(request.request.url);path=url.path
        if url.hostname=='fixture.test' and path=='/':
            await request.fulfill(body=html,content_type='text/html');return
        if url.hostname=='fixture.test' and path.startswith('/assets/'):
            asset=WEB/path.lstrip('/')
            if asset.is_file():await request.fulfill(path=str(asset));return
        calls.append((request.request.method,path,url.hostname))
        if service_route and await service_route(request):return
        if path=='/internal/auth/session':data={'authentication_required':False,'authenticated':False}
        elif path=='/internal/console/state':
            if state_route and await state_route(request,state):return
            if request.request.method=='PUT':
                saved=request.request.post_data_json['state']
                state.clear();state.update(deepcopy(saved))
            data={'state':deepcopy(state),'revision':'fixture-revision'}
        elif path=='/internal/operations/policy':data=policy
        elif path=='/internal/operations/account-health':data=health_report(policy,state)
        elif path=='/internal/operations/browser-recovery':data={'records':[]}
        elif path=='/internal/content/queue':data={'items':[],'controls':policy['automation_controls']}
        elif path=='/internal/terminology/glossaries':data=[]
        elif path=='/internal/support/douyin/automation':data={'controls':{'accounts':{},'daily_reply':10,'poll_interval_seconds':1800,'reply_windows':[]},'comments':[],'jobs':[],'browser_reply_enabled':False,'scheduler_enabled':False}
        elif path=='/internal/content/studio/editorial':data={'columns':[{'id':'fixture-column','name':'Engineering','status':'active','description':'Synthetic column','series_count':0}],'series':[]}
        elif path=='/internal/operations/pilot-runs':data=[pilot]
        elif path=='/internal/operations/pilot-runs/fixture-pilot':data=pilot
        else:data={}
        await request.fulfill(json={'data':data,'status':'ok'})
    await page.route('**/*',route)
    try:
        await page.goto('http://fixture.test/'+fragment)
        await page.wait_for_function("window.__workspaceNavigation && document.querySelector('.workspace-context-nav') && Array.from(document.styleSheets).some(s=>s.href?.endsWith('product-finish.css'))")
        if wait_loaded:await page.wait_for_function('serverStateLoaded')
        yield page,calls
        assert not errors,errors
        assert all(host in {'fixture.test','127.0.0.1','localhost'} for _,_,host in calls)
        assert all(method in {'GET','HEAD'} or path in {'/internal/operations/guard','/internal/console/state',*allowed_mutations} for method,path,_ in calls),calls
    finally:await browser.close()


def test_tools_context_routes_history_and_legacy_shortcuts():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime,'#/content/review') as (page,calls):
                assert await page.locator('#view-content').evaluate("e=>e.classList.contains('active')")
                assert await page.locator('#contentFilter').input_value()=='review'
                assert await page.locator('#contentGrid .content-card[data-content-id]').count()==1
                assert await page.title()=='待审核 · AK Studio'
                await page.locator('#contentSearch').fill('解释')
                await page.locator('#contentFilter').select_option('draft')
                await page.wait_for_function("location.hash==='#/content/draft'")
                await page.go_back()
                await page.wait_for_function("location.hash==='#/content/review' && document.querySelector('#contentFilter').value==='review'")
                assert await page.locator('#contentSearch').input_value()=='解释'
                await page.go_forward()
                await page.wait_for_function("location.hash==='#/content/draft' && document.querySelector('#contentFilter').value==='draft'")
                await page.locator('#workspaceSidebarTools').click()
                await page.get_by_role('button',name='运营任务',exact=True).click()
                await page.wait_for_function("location.hash==='#/tasks' && !document.querySelector('#workspaceNavigationDialog').open")
                assert await page.locator('#taskTable').inner_text() and '合成审核任务' in await page.locator('#taskTable').inner_text()
                assert await page.locator('#workspaceSidebarTools').evaluate("e=>e.classList.contains('active')")
                assert await page.locator('#crumbLabel').inner_text()=='运营任务'
                await page.locator('#workspaceSidebarTools').click()
                async with page.expect_response('**/internal/operations/pilot-runs'):
                    await page.get_by_role('button',name='试点与排期',exact=True).click()
                await page.wait_for_function("location.hash==='#/pilot'")
                assert await page.locator('#view-pilot').evaluate("e=>e.classList.contains('active')")
                assert '合成试点排期' in await page.locator('#pilotRunList').inner_text()
                await page.locator('#workspaceSidebarTools').click()
                await page.locator('#workspaceNavigationDialog [data-workspace-route="publishing/recovery"]').click()
                await page.locator('.browser-recovery h2').wait_for()
                assert await page.locator('.nav-btn[data-view=publishing]').get_attribute('aria-current')=='page'
                await page.locator('#workspaceSidebarTools').click()
                await page.locator('#workspaceNavigationDialog [data-workspace-route="accounts/health"]').click()
                assert await page.locator('.account-health').is_visible()
                assert '官方 API' not in await page.locator('#accountGrid').inner_text()
                await page.locator('#workspaceSidebarTools').click()
                await page.locator('#workspaceNavigationDialog [data-workspace-route="settings/operations"]').click()
                assert await page.locator('#operationsPolicyCard').is_visible()
                assert await page.locator('#operationsPolicyCard').evaluate("e=>{for(let p=e.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS'&&!p.open)return false;return true}")
                await page.locator('#view-settings .workspace-context-nav [data-workspace-route="settings/backup"]').click()
                assert await page.locator('#workflowBackupCard').is_visible()
                await page.reload()
                await page.wait_for_function("window.__workspaceNavigation?.current==='settings/backup'")
                assert await page.locator('#workflowBackupCard').is_visible()
                await page.evaluate("showView('inbox')")
                await page.locator('#view-inbox [data-work-knowledge]').click()
                await page.wait_for_function("location.hash==='#/settings/knowledge'")
                assert await page.locator('#editorialSupportControls').is_visible()
    asyncio.run(exercise())


def test_invalid_routes_and_open_editor_do_not_trigger_actions_or_lose_text():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime,'#/__proto__') as (page,calls):
                await page.wait_for_function("location.hash==='#/overview'")
                assert await page.locator('.view.active').get_attribute('id')=='view-overview'
                await page.locator('#generateTop').click()
                await page.locator('#modalContentTitle').fill('尚未保存的技术选题')
                await page.evaluate("location.hash='#/accounts/health'")
                await page.wait_for_function("window.__workspaceNavigation.current==='accounts/health'")
                assert await page.locator('#modalContentTitle').input_value()=='尚未保存的技术选题'
                assert await page.locator('#modalBackdrop').evaluate("e=>e.classList.contains('open')")
                assert await page.locator('#modalContentTitle').evaluate('e=>document.activeElement===e')
                await page.locator('#closeModal').click()
                await page.evaluate("location.hash='#/%3Cimg%20src=x%20onerror=bad()%3E'")
                await page.wait_for_function("location.hash==='#/overview'")
                assert not await page.locator('img[src=x]').count()
                await page.evaluate("showView('publishing')")
                await page.wait_for_function("location.hash==='#/publishing'")
    asyncio.run(exercise())


def test_mobile_tools_keyboard_and_screenshots():
    screenshots=ROOT/'.local/quality-pilot/browser-u02';screenshots.mkdir(parents=True,exist_ok=True)
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime) as (page,calls):
                await page.locator('#workspaceSidebarTools').click()
                await page.screenshot(path=str(screenshots/'tools-desktop.png'))
                await page.keyboard.press('Escape')
                assert await page.locator('#workspaceSidebarTools').evaluate('e=>document.activeElement===e')
                await page.locator('.workspace-primary-nav [data-view=content]').click()
                await page.screenshot(path=str(screenshots/'content-desktop.png'),full_page=True)
                await page.set_viewport_size({'width':390,'height':844})
                assert await page.locator('.workspace-primary-nav .nav-btn:visible').count()==6
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await page.locator('#workspaceMobileTools').click()
                assert await page.locator('#workspaceNavigationDialog').evaluate('e=>e.open')
                assert await page.locator('#workspaceNavigationDialog [data-view=tasks] strong').is_visible()
                assert await page.locator('#workspaceNavigationDialog [data-view=pilot] strong').is_visible()
                assert await page.locator('#workspaceNavigationDialog [data-view=tasks]').evaluate('e=>e.getBoundingClientRect().height')>=60
                await page.keyboard.press('Tab')
                assert await page.evaluate("document.querySelector('#workspaceNavigationDialog').contains(document.activeElement)")
                assert await page.locator('#workspaceNavigationDialog').evaluate('e=>e.scrollWidth<=e.clientWidth')
                await page.screenshot(path=str(screenshots/'tools-mobile.png'))
                await page.keyboard.press('Escape')
                assert await page.locator('#workspaceMobileTools').evaluate('e=>document.activeElement===e')
                await page.locator('#workspaceMobileTools').click()
                await page.locator('#workspaceNavigationDialog [data-workspace-route="accounts/health"]').click()
                assert await page.locator('#workspaceMobileTools').get_attribute('aria-expanded')=='false'
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await page.screenshot(path=str(screenshots/'health-mobile.png'),full_page=True)
    asyncio.run(exercise())
