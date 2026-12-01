import asyncio
from pathlib import Path
import runpy
from urllib.parse import urlsplit,parse_qs
from uuid import uuid4

from playwright.async_api import async_playwright

from apps.workspace_services import create_source_library as ContentSourceLibrary
from modules.content_studio.source_collection import SourceCollectionService

ROOT=Path(__file__).resolve().parents[2]


def test_source_registration_retry_review_rights_and_actual_studio_command(tmp_path):
    helper=runpy.run_path(str(ROOT/'tests/integration/test_workspace_navigation_ui.py'))
    library=ContentSourceLibrary(tmp_path/'sources.sqlite3',fetcher=lambda url:(_ for _ in ()).throw(AssertionError('real fetch forbidden')))
    actors={role:str(uuid4()) for role in ('editor','reviewer','viewer')};role={'value':'editor'}
    trace=[];job_commands=[];uncertain={'once':True}
    screenshots=ROOT/'.local/quality-pilot/browser-c01';screenshots.mkdir(parents=True,exist_ok=True)
    async def exercise():
        async with async_playwright() as runtime:
            async with helper['console'](runtime) as (page,other_calls):
                async def bridge(route):
                    request=route.request;url=urlsplit(request.url);query=parse_qs(url.query)
                    parts=url.path.removeprefix('/internal/content/sources').strip('/').split('/') if url.path!='/internal/content/sources' else []
                    trace.append((request.method,url.path,request.headers.get('idempotency-key')))
                    actor=actors[role['value']];command=request.post_data_json if request.method=='POST' else {}
                    key=request.headers.get('idempotency-key')
                    try:
                        if request.method=='GET':
                            if not parts:data=library.list(limit=int(query.get('limit',['100'])[0]),offset=int(query.get('offset',['0'])[0]),q=query.get('q',[''])[0],language=query.get('language',[''])[0],status=query.get('status',[''])[0])
                            elif parts[0]=='snapshots':data=library.get(parts[1])
                            else:data={'items':library.snapshots(parts[0])}
                        elif not parts:
                            data=library.capture(command,actor_id=actor,idempotency_key=key)
                            if uncertain['once']:
                                uncertain['once']=False
                                await route.fulfill(status=503,json={'detail':{'message':'合成响应丢失，保留表单重试'}});return
                        elif len(parts)==2 and parts[1]=='snapshots':data=library.capture(command,source_id=parts[0],actor_id=actor,idempotency_key=key)
                        elif len(parts)==2:
                            snapshot,action=parts[1].split(':')
                            data=library.transition(snapshot,action=action,expected_revision=command['expected_revision'],reason=command['reason'],actor_id=actor,idempotency_key=key)
                        elif len(parts)==3:data=library.declare_rights(parts[1],command,actor_id=actor,idempotency_key=key)
                        else:
                            version,action=parts[3].split(':')
                            data=library.change_rights(parts[1],version,action=action,reason=command['reason'],expected_version=command['expected_version'],actor_id=actor,idempotency_key=key)
                        await route.fulfill(json={'data':data})
                    except ValueError as error:await route.fulfill(status=400,json={'detail':{'message':str(error),'code':getattr(error,'code','TEST_ERROR')}})
                async def jobs(route):
                    if route.request.method=='POST':
                        job_commands.append(route.request.post_data_json['command'])
                        await route.fulfill(status=400,json={'detail':{'message':'合成生成请求已记录，未调用模型'}})
                    else:await route.fulfill(json={'data':{'jobs':[]}})
                await page.route('**/internal/content/sources**',bridge)
                await page.route('**/internal/content/studio/jobs',jobs)
                async def set_role(value):
                    role['value']=value
                    await page.evaluate("role=>window.__consoleCan=p=>p==='resource:read'||(role==='editor'&&p==='resource:write')||(role==='reviewer'&&p==='approval:review')",value)
                await set_role('editor')
                await page.locator('.workspace-primary-nav [data-view=content]').click()
                await page.locator('#view-content .workspace-context-nav [data-workspace-route=sources]').click()
                await page.wait_for_function("!document.querySelector('#sourceLibraryNew').disabled")
                await page.locator('#sourceLibraryNew').click();form=page.locator('[data-source-capture]')
                title='RAG latency <img src=x onerror=bad()>'
                await form.locator('[name=title]').fill(title);await form.locator('[name=author]').fill('Synthetic Author')
                await form.locator('[name=language]').fill('en-US');await form.locator('[name=topics]').fill('AI, RAG')
                await form.locator('[name=source_url]').fill('https://example.org/source')
                await form.locator('[name=collection_basis]').select_option('owned')
                await form.locator('[name=collection_note]').fill('合成自有资料，仅用于隔离测试。')
                await form.locator('[name=excerpt]').fill('The RAG prototype reports 12 ms under the documented synthetic workload.')
                await form.locator('[name=terms_excerpt]').fill('Synthetic permission for derivative text in the declared scope.')
                await form.locator('[data-source-save]').click()
                await page.wait_for_function("document.querySelector('#sourceLibraryStatus').textContent.includes('合成响应丢失')")
                assert await form.locator('[name=title]').input_value()==title
                await form.locator('[data-source-save]').click()
                await page.locator('[data-source-state]').wait_for()
                posts=[key for method,path,key in trace if method=='POST' and path=='/internal/content/sources']
                assert len(posts)==2 and posts[0]==posts[1] and library.list()['total']==1
                assert not await page.locator('#view-sources img[src=x]').count()
                state_form=page.locator('[data-source-state]');await state_form.locator('[name=reason]').fill('已登记，送入材料核对')
                await state_form.locator('button').click();await page.wait_for_function("!document.querySelector('[data-source-state]')")
                await set_role('reviewer');await page.locator('#sourceLibraryList [data-source-open]').first.click()
                state_form=page.locator('[data-source-state]');await state_form.locator('[name=action]').select_option('mark_usable')
                await state_form.locator('[name=reason]').fill('已核对摘录及采集说明')
                await state_form.locator('button').click()
                await page.wait_for_function("document.querySelector('.source-detail-head p').textContent==='材料可用'")
                await set_role('editor');await page.locator('#sourceLibraryList [data-source-open]').first.click()
                await page.get_by_text('登记新的用途依据',exact=True).click()
                rights=page.locator('[data-source-rights]');await rights.locator('[name=license_ref]').fill('https://example.org/license')
                await rights.locator('[name=permitted_use]').select_option('derivative')
                await rights.locator('button').click()
                await page.wait_for_function("document.querySelector('.source-note').textContent.includes('用途依据待核验')")
                await set_role('reviewer');await page.locator('#sourceLibraryList [data-source-open]').first.click()
                check=page.locator('[data-source-rights-action]');await check.locator('[name=reason]').fill('合成核对许可与条款范围')
                await check.locator('button').click()
                await page.wait_for_function("document.querySelector('.source-note').textContent.includes('有已核验用途记录')")
                entry=library.list()['items'][0];snapshot=entry['snapshot']['id']
                assert entry['effective_rights']['verified_by']==actors['reviewer']
                await set_role('viewer');await page.locator('#sourceLibraryRefresh').click()
                await page.wait_for_function("document.querySelector('#sourceLibraryNew').disabled")
                await page.locator('#sourceLibraryList [data-source-open]').first.click()
                assert await page.locator('[data-source-use]').is_disabled()
                assert not await page.locator('[data-source-state]').count() and not await page.locator('[data-source-rights]').count()
                await set_role('editor');await page.locator('#sourceLibraryRefresh').click()
                await page.wait_for_function("!document.querySelector('#sourceLibraryNew').disabled")
                await page.locator('#sourceLibraryList [data-source-open]').first.click()
                await page.screenshot(path=str(screenshots/'library-desktop.png'),full_page=True)
                await page.set_viewport_size({'width':390,'height':844})
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await page.screenshot(path=str(screenshots/'library-mobile.png'),full_page=True)
                await page.locator('[data-source-use]').click()
                await page.wait_for_function("document.querySelector('#studioLibrarySnapshot')?.value===document.querySelector('#modalBody').dataset.librarySnapshotId && Boolean(document.querySelector('#studioLibrarySnapshot')?.value)")
                assert await page.locator('#studioSourceText').evaluate('e=>e.readOnly')
                assert await page.locator('#studioSourceText').input_value()==entry['material']['excerpt']
                await page.locator('#studioLibrarySnapshot').select_option('')
                assert not await page.locator('#studioSourceText').evaluate('e=>e.readOnly')
                await page.locator('#studioLibrarySnapshot').select_option(snapshot)
                await page.wait_for_function("document.querySelector('#studioSourceText').readOnly")
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await page.screenshot(path=str(screenshots/'picker-mobile.png'))
                await page.locator('#confirmModal').click()
                await page.wait_for_function("document.querySelector('#toast').textContent.includes('合成生成请求已记录')")
                assert job_commands[-1]['library_snapshot_id']==snapshot
                assert job_commands[-1]['source_text']==entry['material']['excerpt']
                assert job_commands[-1]['source_use']=='derivative'
    try:asyncio.run(exercise())
    finally:library.close()


def test_public_collection_subscription_review_run_and_mobile_detail(tmp_path):
    helper=runpy.run_path(str(ROOT/'tests/integration/test_workspace_navigation_ui.py'))
    body=b'<rss version="2.0"><channel><item><title>Synthetic UI source</title><guid>ui-1</guid><link>https://article.example/ui</link><description>Offline UI source excerpt stays pending for review.</description></item></channel></rss>'
    library=ContentSourceLibrary(tmp_path/'collection-ui.sqlite3',fetcher=lambda url:(_ for _ in ()).throw(AssertionError('unexpected preview fetch')))
    service=SourceCollectionService(library,fetcher=lambda *args:{'status':200,'headers':{'ETag':'"ui-v1"'},'body':body,'content_type':'application/rss+xml'})
    actor=str(uuid4());reviewer=str(uuid4());calls=[];screenshots=ROOT/'.local/quality-pilot/browser-c02';screenshots.mkdir(parents=True,exist_ok=True)

    async def exercise():
        async with async_playwright() as runtime:
            async with helper['console'](runtime,'#/sources') as (page,other_calls):
                async def bridge(route):
                    request=route.request;path=urlsplit(request.url).path;method=request.method
                    if not path.startswith('/internal/content/source-collections/') and not path.startswith('/internal/content/sources'):
                        await route.fallback();return
                    calls.append((method,path))
                    try:
                        parts=path.strip('/').split('/');payload=request.post_data_json if method in {'POST','PUT'} else {};key=request.headers.get('idempotency-key')
                        if path=='/internal/content/source-collections/subscriptions' and method=='GET':data=service.list_subscriptions()
                        elif path=='/internal/content/source-collections/subscriptions' and method=='POST':data=service.create_subscription(payload,actor_id=actor,idempotency_key=key)
                        elif path.startswith('/internal/content/source-collections/subscriptions/') and method=='PUT':
                            data=service.update_subscription(parts[4],{name:value for name,value in payload.items() if name!='expected_revision'},actor_id=actor,
                                idempotency_key=key,expected_revision=payload.get('expected_revision'))
                        elif path.startswith('/internal/content/source-collections/subscriptions/') and method=='GET' and path.endswith('/runs'):
                            data={'items':service.list_runs(parts[4],limit=30)}
                        elif path.startswith('/internal/content/source-collections/subscriptions/') and method=='GET':data=service.get_public_subscription(parts[4])
                        elif path.startswith('/internal/content/source-collections/subscriptions/') and method=='POST':
                            sid,action=parts[4].split(':',1)
                            if action=='run':data=service.run_subscription(sid,actor_id=actor,idempotency_key=key,force=True)
                            else:data=service.transition(sid,action=action,expected_revision=payload['expected_revision'],reason=payload['reason'],actor_id=reviewer,idempotency_key=key)
                        elif path.startswith('/internal/content/source-collections/runs/') and method=='GET':data=service.get_run(parts[4])
                        elif path=='/internal/content/sources' and method=='GET':
                            query=parse_qs(urlsplit(request.url).query);data=library.list(limit=int(query.get('limit',['100'])[0]),offset=int(query.get('offset',['0'])[0]),
                                q=query.get('q',[''])[0],language=query.get('language',[''])[0],status=query.get('status',[''])[0])
                        elif path.startswith('/internal/content/sources/snapshots/') and method=='GET':data=library.get(parts[-1])
                        else:raise AssertionError(f'unhandled synthetic API route: {method} {path}')
                        await route.fulfill(json={'data':data,'status':'ok'})
                    except Exception as error:
                        await route.fulfill(status=409,json={'detail':{'code':getattr(error,'code','SYNTHETIC_UI_ERROR'),'message':str(error)}})
                await page.route('**/internal/content/**',bridge)
                await page.evaluate("window.__workspaceNavigation.go('overview',{focus:false});window.__workspaceNavigation.go('sources',{focus:false})")
                await page.locator('#sourceCollectionPanel').wait_for()
                await page.locator('[data-subscription-new]').click()
                form=page.locator('[data-subscription-form]')
                await form.locator('[name=url]').fill('https://feeds.example.org/ui.xml')
                await form.locator('[name=collection_basis]').select_option('public_reference')
                await form.locator('[name=collection_note]').fill('Synthetic public reference; no reuse rights are inferred.')
                await form.locator('[type=submit]').click()
                await page.get_by_text('待审核 · revision 1').wait_for()
                assert service.list_subscriptions()['items'][0]['status']=='draft'
                await page.locator('[data-review-reason]').fill('合成 UI 审核说明')
                await page.locator('[data-subscription-action=enable]').click()
                await page.get_by_text('已启用 · revision 2').wait_for()
                await page.locator('[data-subscription-action=run]').click()
                await page.get_by_role('button',name='打开固定快照').wait_for()
                assert '新增 1' in await page.locator('.collection-run-detail').inner_text()
                assert 'effective_rights' not in await page.locator('#sourceLibraryStatus').inner_text()
                assert all('/rights' not in path for _,path in calls)
                assert service.list_subscriptions()['items'][0]['latest_run']['status']=='completed'
                await page.set_viewport_size({'width':1440,'height':1000})
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await page.screenshot(path=str(screenshots/'source-collection-desktop.png'),full_page=True)
                await page.set_viewport_size({'width':390,'height':844})
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await page.screenshot(path=str(screenshots/'source-collection-mobile.png'),full_page=True)
                await page.get_by_role('button',name='打开固定快照').click()
                await page.get_by_role('heading',name='Synthetic UI source').wait_for()
                assert '待核对' in await page.locator('#sourceLibraryDetail').inner_text()
                assert calls and all(path.startswith('/internal/content/source-collections/') or path.startswith('/internal/content/sources') for _,path in calls)
                assert all(host in {'fixture.test','127.0.0.1','localhost'} for _,_,host in other_calls)
    try:asyncio.run(exercise())
    finally:library.close()


def test_late_detail_response_preserves_new_capture_form_and_latest_selection(tmp_path):
    helper=runpy.run_path(str(ROOT/'tests/integration/test_workspace_navigation_ui.py'))
    library=ContentSourceLibrary(tmp_path/'sources.sqlite3');actor=str(uuid4())
    entries=[library.capture({'title':title,'language':'en-US','excerpt':'Synthetic material for delayed UI responses.',
        'collection_basis':'owned','collection_note':'合成自有摘录'},actor_id=actor,idempotency_key=title) for title in ('Source A','Source B')]
    first,second=[entry['snapshot']['id'] for entry in entries]
    async def exercise():
        requested=asyncio.Event();release=asyncio.Event();responded=asyncio.Event()
        async with async_playwright() as runtime:
            async with helper['console'](runtime) as (page,_):
                async def bridge(route):
                    path=urlsplit(route.request.url).path
                    if path.endswith('/'+first):
                        requested.set();await release.wait()
                        await route.fulfill(json={'data':library.get(first)});responded.set()
                    elif path.endswith('/'+second):await route.fulfill(json={'data':library.get(second)})
                    else:await route.fulfill(json={'data':{'items':entries,'total':2}})
                await page.route('**/internal/content/sources**',bridge)
                await page.evaluate("""() => {
                    window.__sourceJSONRead=0;const original=window.fetch;
                    window.fetch=async(...args)=>{
                        const response=await original(...args);
                        if(String(args[0]).includes('/content/sources/snapshots/')){
                            const read=response.json.bind(response);
                            response.json=async()=>{const value=await read();setTimeout(()=>window.__sourceJSONRead++,0);return value};
                        }
                        return response;
                    };
                }""")
                await page.evaluate("showView('sources')")
                await page.wait_for_function("document.querySelectorAll('#sourceLibraryList [data-source-open]').length===2")
                await page.locator(f'#sourceLibraryList [data-source-open="{first}"]').click()
                await asyncio.wait_for(requested.wait(),5)
                await page.locator('#sourceLibraryNew').click()
                await page.locator('[data-source-capture] [name=title]').fill('尚未保存的材料标题')
                release.set();await asyncio.wait_for(responded.wait(),5)
                await page.wait_for_function('window.__sourceJSONRead===1')
                await page.wait_for_function("document.querySelector('[data-source-capture] [name=title]')?.value==='尚未保存的材料标题'")
                await page.locator('[data-source-cancel]').click()
                requested.clear();release.clear();responded.clear()
                await page.locator(f'#sourceLibraryList [data-source-open="{first}"]').click()
                await asyncio.wait_for(requested.wait(),5)
                await page.locator(f'#sourceLibraryList [data-source-open="{second}"]').click()
                await page.wait_for_function("document.querySelector('.source-detail-head h2').textContent==='Source B'")
                release.set();await asyncio.wait_for(responded.wait(),5)
                await page.wait_for_function('window.__sourceJSONRead===3')
                await page.wait_for_function("document.querySelector('.source-detail-head h2').textContent==='Source B'")
                assert await page.locator(f'#sourceLibraryList [data-source-open="{second}"]').get_attribute('aria-pressed')=='true'
                assert await page.locator(f'#sourceLibraryList [data-source-open="{first}"]').get_attribute('aria-pressed')=='false'
    try:asyncio.run(exercise())
    finally:library.close()
