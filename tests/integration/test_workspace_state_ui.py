"""Failure injection for workspace JSON persistence; all HTTP stays synthetic."""
import asyncio
from copy import deepcopy
import json
from pathlib import Path
import subprocess

from playwright.async_api import async_playwright
from test_workspace_navigation_ui import console


class Backend:
    def __init__(self):
        self.get_mode='ok';self.put_mode='ok';self.revision='r1';self.gets=0;self.puts=[]
        self.load_gate=None;self.put_gate=None;self.put_started=asyncio.Event()

    async def route(self,request,state):
        if request.request.method=='GET':
            self.gets+=1
            if self.load_gate:await self.load_gate.wait()
            if getattr(self,'accepted',None):
                state.clear();state.update(deepcopy(self.accepted))
            if self.get_mode=='fail':await request.fulfill(status=503,json={'detail':{'message':'synthetic outage'}})
            elif self.get_mode=='invalid_json':await request.fulfill(body='<html>fixture-private-service-body</html>',content_type='text/html')
            elif self.get_mode=='invalid':await request.fulfill(json={'data':{'state':{'accounts':'invalid'},'revision':self.revision}})
            elif self.get_mode=='empty':await request.fulfill(json={'data':{'state':None,'revision':None}})
            elif self.get_mode=='missing_state':await request.fulfill(json={'data':{}})
            elif self.get_mode=='missing_revision':await request.fulfill(json={'data':{'state':deepcopy(state)}})
            else:await request.fulfill(json={'data':{'state':deepcopy(state),'revision':self.revision}})
        else:
            data=request.request.post_data_json;self.puts.append(deepcopy(data));self.put_started.set()
            if self.put_gate:await self.put_gate.wait()
            if self.put_mode=='conflict':await request.fulfill(status=409,json={'detail':{'message':'synthetic conflict'}})
            elif self.put_mode=='fail':await request.fulfill(status=503,json={'detail':{'message':'synthetic outage'}})
            elif self.put_mode=='invalid_json':await request.fulfill(body='<html>fixture-private-service-body</html>',content_type='text/html')
            elif self.put_mode=='missing_state':await request.fulfill(json={'data':{'revision':'incomplete'}})
            elif self.put_mode=='missing_revision':await request.fulfill(json={'data':{'state':deepcopy(state)}})
            else:
                state.clear();state.update(deepcopy(data['state']))
                await request.fulfill(json={'data':{'state':deepcopy(state),'revision':self.revision}})
        return True


def test_invalid_browser_caches_cannot_crash_initialization():
    async def exercise():
        setup="localStorage.setItem('ai-content-workflow-ops-v1',JSON.stringify({tasks:'invalid',accounts:[null]}));sessionStorage.setItem('ai-content-workflow-ops-v1.pending',JSON.stringify({pending:true,state:{contents:'invalid'}}))"
        async with async_playwright() as runtime:
            async with console(runtime,'#/content',init_script=setup) as (page,calls):
                assert await page.locator('#contentGrid .content-card:visible').count()==5
                assert not await page.evaluate('stateSyncConflict')
                assert await page.evaluate("Array.isArray(state.tasks)&&Array.isArray(state.accounts)&&Array.isArray(state.contents)")
    asyncio.run(exercise())


def test_loading_hides_unverified_rows_and_deduplicates_read_requests():
    async def exercise():
        backend=Backend();backend.load_gate=asyncio.Event()
        async with async_playwright() as runtime:
            async with console(runtime,'#/content',state_route=backend.route,wait_loaded=False) as (page,calls):
                await page.wait_for_function("window.__workspaceStateView && workspaceStateMeta.phase==='loading'")
                assert await page.locator('#view-content .workspace-view-state').is_visible()
                assert not await page.locator('#contentGrid').is_visible()
                await page.evaluate('window.loadingRequests=Promise.all([hydrateServerState(),hydrateServerState()]);void 0')
                await page.wait_for_timeout(100);assert backend.gets==1
                backend.load_gate.set()
                await page.wait_for_function('serverStateLoaded')
                assert await page.evaluate('loadingRequests')==[True,True]
                assert await page.locator('#contentGrid .content-card:visible').count()==5
    asyncio.run(exercise())


def test_load_failure_invalid_response_and_explicit_retry_preserve_cache():
    async def exercise():
        backend=Backend();backend.get_mode='fail'
        async with async_playwright() as runtime:
            async with console(runtime,'#/content',state_route=backend.route,wait_loaded=False) as (page,calls):
                await page.wait_for_function("workspaceStateMeta.phase==='load_error'")
                before=await page.evaluate('workspaceFingerprint(state)')
                assert not await page.locator('#contentGrid').is_visible()
                backend.get_mode='invalid'
                await page.locator('#workspaceStateBanner [data-state-retry]').click()
                await page.wait_for_function("workspaceStateMeta.phase==='load_error'")
                assert await page.evaluate('workspaceFingerprint(state)')==before
                backend.get_mode='ok'
                await page.locator('#workspaceStateBanner [data-state-retry]').click()
                await page.wait_for_function('serverStateLoaded')
                assert await page.locator('#contentGrid .content-card:visible').count()==5
                assert not await page.locator('#view-content .workspace-view-state').is_visible()
    asyncio.run(exercise())


def test_incomplete_state_envelopes_never_acknowledge_or_bootstrap_data():
    async def exercise():
        backend=Backend();backend.get_mode='missing_state'
        async with async_playwright() as runtime:
            async with console(runtime,'#/content',state_route=backend.route,wait_loaded=False) as (page,calls):
                await page.wait_for_function("workspaceStateMeta.phase==='load_error'")
                assert not backend.puts and not await page.evaluate('serverStateLoaded')
                backend.get_mode='missing_revision'
                assert not await page.evaluate('hydrateServerState()')
                assert not backend.puts and not await page.evaluate('serverStateLoaded')
                backend.get_mode='ok';assert await page.evaluate('hydrateServerState()')
                for mode in ['missing_state','missing_revision']:
                    backend.put_mode=mode
                    assert not await page.evaluate("(async()=>{state.contents[0].title='Keep incomplete-response edit';save();clearTimeout(window.__syncTimer);return await syncState()})()")
                    assert await page.evaluate('workspaceStateMeta.pending')
                    assert '保存响应无效' in await page.locator('#workspaceStateBanner').inner_text()
                    assert await page.evaluate("sessionStorage.getItem(KEY+'.pending')!==null")
    asyncio.run(exercise())


def test_changes_during_initial_read_require_review_instead_of_overwrite():
    async def exercise():
        backend=Backend();backend.load_gate=asyncio.Event()
        async with async_playwright() as runtime:
            async with console(runtime,'#/content',state_route=backend.route,wait_loaded=False) as (page,calls):
                await page.wait_for_function('window.__workspaceStateView')
                await page.evaluate("state.contents.unshift({id:'local-during-load',title:'Keep local work',body:'Local text',status:'draft'})")
                backend.load_gate.set()
                await page.wait_for_function('stateSyncConflict')
                assert not await page.evaluate('serverStateLoaded')
                assert await page.evaluate("state.contents.some(c=>c.id==='local-during-load')")
                assert not backend.puts
                assert await page.locator('#workspaceStateBanner [data-state-compare]').is_visible()
    asyncio.run(exercise())


def test_failed_save_retry_and_offline_recovery_keep_unsaved_editor_fields():
    async def exercise():
        backend=Backend()
        track_intervals="(()=>{const original=window.setInterval;window.__testBackgroundIntervals=[];window.setInterval=(callback,delay,...args)=>{const id=original(callback,delay,...args);window.__testBackgroundIntervals.push(id);return id}})()"
        async with async_playwright() as runtime:
            async with console(runtime,'#/content',state_route=backend.route,init_script=track_intervals) as (page,calls):
                await page.wait_for_load_state('networkidle')
                await page.locator('[data-content-editor-open="content-draft"]').click()
                await page.locator('[data-edit-field="body"]').fill('Unsaved current editor text.')
                backend.put_mode='fail'
                assert not await page.evaluate("(async()=>{state.tasks[0].title='Pending local task';save();clearTimeout(window.__syncTimer);return await syncState()})()")
                assert await page.locator('#contentEditorPage').is_visible()
                assert await page.locator('[data-edit-field="body"]').input_value()=='Unsaved current editor text.'
                assert await page.evaluate('workspaceStateMeta.pending')
                backend.put_mode='ok'
                await page.locator('#workspaceStateBanner [data-state-retry]').click()
                await page.wait_for_function("workspaceStateMeta.phase==='saved'")
                assert await page.locator('[data-edit-field="body"]').input_value()=='Unsaved current editor text.'
                assert '未保存修改' in await page.locator('#workspaceStateBanner').inner_text()
                # Attribute writes to export, rather than an independent periodic
                # session observation that can start during the download wait.
                await page.evaluate('__testBackgroundIntervals.forEach(clearInterval)')
                await page.wait_for_load_state('networkidle')
                await page.evaluate('(async()=>{clearTimeout(window.__syncTimer);await syncQueue;if(workspaceStateMeta.pending)await syncState()})()')
                await page.evaluate("state.accounts[0].password='fixture-private-password';state.contents[0].reference='https://example.test/?access_token=fixture-private-token';state.settings.apiKey='fixture-private-api';state.settings.apiBase='http://127.0.0.1:65534'")
                before=len(backend.puts)
                async with page.expect_download() as event:
                    await page.locator('#workspaceStateBanner [data-state-export]').click()
                download=await event.value;data=json.loads(Path(await download.path()).read_text(encoding='utf-8'))
                assert data['kind']=='workflow-local-recovery' and 'state' not in data
                assert any(field['value']=='Unsaved current editor text.' for field in data['editor']['fields'])
                text=json.dumps(data)
                assert all(secret not in text for secret in ['fixture-private-password','fixture-private-token','fixture-private-api','65534'])
                assert len(backend.puts)==before
    asyncio.run(exercise())


def test_conflict_stops_already_queued_put_and_editor_save_keeps_form():
    async def exercise():
        backend=Backend()
        async with async_playwright() as runtime:
            async with console(runtime,'#/content',state_route=backend.route) as (page,calls):
                await page.wait_for_load_state('networkidle');backend.puts.clear();backend.put_mode='conflict';backend.put_gate=asyncio.Event()
                await page.evaluate("state.contents[0].title='Keep local title';save();clearTimeout(window.__syncTimer);window.saves=Promise.all([syncState(),syncState()]);void 0")
                await backend.put_started.wait();backend.put_gate.set()
                assert await page.evaluate('saves')==[False,False]
                assert len(backend.puts)==1 and await page.evaluate('stateSyncConflict')
                assert await page.evaluate('state.contents[0].title')=='Keep local title'
                await page.locator('[data-content-editor-open="content-draft"]').click()
                await page.locator('[data-edit-field="body"]').fill('Keep conflict form input')
                await page.locator('[data-editor-save]').click()
                assert await page.locator('[data-edit-field="body"]').input_value()=='Keep conflict form input'
                assert await page.locator('#contentEditorPage').is_visible()
                assert len(backend.puts)==1
    asyncio.run(exercise())


def test_reload_preserves_pending_tab_snapshot_even_when_shared_cache_changes():
    async def exercise():
        backend=Backend()
        async with async_playwright() as runtime:
            async with console(runtime,'#/content',state_route=backend.route) as (page,calls):
                await page.wait_for_load_state('networkidle');backend.put_mode='fail'
                assert not await page.evaluate("(async()=>{state.contents[0].title='Pending in this tab';save();clearTimeout(window.__syncTimer);return await syncState()})()")
                assert await page.evaluate("JSON.parse(sessionStorage.getItem(KEY+'.pending')).state.contents[0].title")=='Pending in this tab'
                await page.evaluate("(()=>{const other=structuredClone(state);other.contents[0].title='Other window cache';localStorage.setItem(KEY,JSON.stringify(other))})()")
                count=len(backend.puts)
                page.once('dialog',lambda dialog:dialog.accept())
                await page.reload();await page.wait_for_function('stateSyncConflict')
                assert not await page.evaluate('serverStateLoaded')
                assert await page.evaluate('state.contents[0].title')=='Pending in this tab'
                assert await page.evaluate('workspaceStateMeta.pending')
                assert len(backend.puts)==count
                assert await page.locator('#workspaceStateBanner [data-state-export]').is_visible()
    asyncio.run(exercise())


def test_reload_acknowledges_pending_snapshot_only_when_remote_matches():
    async def exercise():
        backend=Backend();backend.put_mode='invalid_json'
        async with async_playwright() as runtime:
            async with console(runtime,'#/content',state_route=backend.route) as (page,calls):
                await page.wait_for_load_state('networkidle')
                # Model a committed PUT whose response could not be read by the browser.
                assert not await page.evaluate("(async()=>{state.contents[0].title='Committed but unconfirmed';save();clearTimeout(window.__syncTimer);return await syncState()})()")
                backend.get_mode='ok';backend.put_mode='ok';backend.accepted=deepcopy(backend.puts[-1]['state'])
                page.once('dialog',lambda dialog:dialog.accept())
                await page.reload();await page.wait_for_function('serverStateLoaded || stateSyncConflict')
                await page.wait_for_load_state('networkidle')
                await page.wait_for_function('!workspaceStateMeta.pending')
                assert await page.evaluate('serverStateLoaded')
                assert not await page.evaluate('workspaceStateMeta.pending || stateSyncConflict')
                assert await page.evaluate('state.contents[0].title')=='Committed but unconfirmed'
                assert await page.evaluate("sessionStorage.getItem(KEY+'.pending')") is None,await page.evaluate('workspaceStateMeta')
    asyncio.run(exercise())


def test_empty_remote_never_bootstraps_over_pending_recovery():
    async def exercise():
        backend=Backend()
        async with async_playwright() as runtime:
            async with console(runtime,'#/content',state_route=backend.route) as (page,calls):
                await page.wait_for_load_state('networkidle');backend.put_mode='fail'
                await page.evaluate("(async()=>{state.contents[0].title='Keep after backend reset';save();clearTimeout(window.__syncTimer);await syncState()})()")
                backend.get_mode='empty';count=len(backend.puts)
                page.once('dialog',lambda dialog:dialog.accept())
                await page.reload();await page.wait_for_function('stateSyncConflict')
                await page.locator('#workspaceStateBanner [data-state-compare]').click()
                await page.wait_for_function("document.querySelector('[data-review-message]').textContent.includes('没有可核对的数据')")
                assert await page.locator('[data-review-apply]').is_disabled()
                assert await page.evaluate('state.contents[0].title')=='Keep after backend reset'
                assert len(backend.puts)==count
    asyncio.run(exercise())


def test_conflict_review_cancel_stale_local_and_remote_then_explicit_apply():
    async def exercise():
        backend=Backend()
        async with async_playwright() as runtime:
            async with console(runtime,'#/content',state_route=backend.route) as (page,calls):
                await page.wait_for_load_state('networkidle');before_puts=len(backend.puts)
                await page.locator('[data-content-editor-open="content-draft"]').click()
                await page.locator('[data-edit-field="body"]').fill('Keep until explicit discard')
                await page.evaluate("state.contents[0].title='Local title';stateSyncConflict=true;setWorkspaceState({phase:'conflict',pending:true})")
                async def compare():
                    await page.locator('#workspaceStateBanner [data-state-compare]').click()
                    await page.wait_for_function("document.querySelector('[data-review-apply]')?.disabled===false")
                await compare()
                await page.locator('[data-review-editor]>summary').click()
                assert 'Keep until explicit discard' in await page.locator('[data-review-editor]').inner_text()
                await page.locator('[data-review-close]').click()
                assert await page.locator('[data-edit-field="body"]').input_value()=='Keep until explicit discard'
                await compare();await page.evaluate("state.tasks[0].title='Later local change'")
                await page.locator('[data-review-apply]').click()
                assert '本地内容已变化' in await page.locator('[data-review-message]').inner_text()
                await page.locator('[data-review-refresh]').click()
                await page.wait_for_function("document.querySelector('[data-review-apply]').disabled===false")
                backend.revision='r2';page.once('dialog',lambda dialog:dialog.accept())
                await page.locator('[data-review-apply]').click()
                await page.wait_for_function("document.querySelector('[data-review-message]').textContent.includes('版本已变化')")
                assert await page.evaluate('stateSyncConflict') and await page.evaluate('state.contents[0].title')=='Local title'
                await page.locator('[data-review-refresh]').click()
                await page.wait_for_function("document.querySelector('[data-review-apply]').disabled===false")
                page.once('dialog',lambda dialog:dialog.dismiss());await page.locator('[data-review-apply]').click()
                assert await page.evaluate('window.__contentEditorPage.dirty')
                page.once('dialog',lambda dialog:dialog.accept());await page.locator('[data-review-apply]').click()
                await page.wait_for_function('!stateSyncConflict && !window.__contentEditorPage.active')
                assert await page.evaluate('serverStateRevision')=='r2'
                assert await page.evaluate('state.contents[0].title')!='Local title'
                assert len(backend.puts)==before_puts
    asyncio.run(exercise())


def test_permission_change_during_save_does_not_acknowledge_later_local_edit():
    async def exercise():
        backend=Backend()
        async with async_playwright() as runtime:
            async with console(runtime,'#/tasks',state_route=backend.route) as (page,calls):
                await page.wait_for_load_state('networkidle');backend.puts.clear();backend.put_gate=asyncio.Event()
                await page.evaluate("state.tasks[0].title='First edit';save();clearTimeout(window.__syncTimer);window.saves=Promise.all([syncState(),syncState()]);void 0")
                await backend.put_started.wait()
                await page.evaluate("state.tasks[0].title='Later local edit';window.__consoleCan=()=>false")
                backend.put_gate.set();assert await page.evaluate('saves')==[True,False]
                assert len(backend.puts)==1
                assert await page.evaluate('state.tasks[0].title')=='Later local edit'
                assert await page.evaluate("workspaceStateMeta.phase==='save_error' && workspaceStateMeta.pending")
    asyncio.run(exercise())


def test_empty_collections_and_filter_reset_actions_are_distinct():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime,'#/tasks') as (page,calls):
                await page.wait_for_load_state('networkidle')
                await page.locator('#taskSearch').fill('No such fixture task')
                assert '没有符合条件的任务' in await page.locator('#taskTable').inner_text()
                await page.locator('[data-state-task-clear]').click()
                assert '合成审核任务' in await page.locator('#taskTable').inner_text()
                await page.evaluate('state.tasks=[];renderTasks()')
                assert '还没有运营任务' in await page.locator('#taskTable').inner_text()
                await page.evaluate("__workspaceNavigation.go('accounts')")
                await page.locator('#matrixAccountSearch').fill('No such account')
                await page.locator('[data-state-account-clear]').click()
                assert await page.locator('[data-account-table-row]').count()>0
                await page.evaluate('state.accounts=[];renderAccounts()')
                assert '还没有登记账号' in await page.locator('#accountTableViewport').inner_text()
                await page.evaluate("__workspaceNavigation.go('inbox/manual')")
                assert '暂无会话' in await page.locator('#threadList').inner_text()
    asyncio.run(exercise())


def test_workspace_request_timeout_aborts_the_body_read():
    root=Path(__file__).resolve().parents[2]
    html=(root/'apps/web-console/src/index.html').read_text(encoding='utf-8')
    line=next(line for line in html.splitlines() if 'async function workspaceRequest(' in line)
    code=r"""
const vm=require('node:vm'),assert=require('node:assert/strict');let aborted=false;
const sandbox={AbortController,setTimeout:fn=>{setImmediate(fn);return 1},clearTimeout(){},fetch:async(_url,{signal})=>({ok:true,status:200,json:()=>new Promise((_resolve,reject)=>signal.addEventListener('abort',()=>{aborted=true;reject(new DOMException('timeout','AbortError'))}))})};
vm.createContext(sandbox);vm.runInContext(SOURCE,sandbox);
(async()=>{await assert.rejects(sandbox.workspaceRequest('http://synthetic/state'),error=>error.name==='AbortError');assert(aborted)})().catch(error=>{console.error(error);process.exitCode=1});
""".replace('SOURCE',json.dumps(line))
    result=subprocess.run(['node','-e',code],capture_output=True,text=True,encoding='utf-8')
    assert result.returncode==0,result.stdout+result.stderr


def test_editor_save_guards_and_storage_quota_do_not_lose_input():
    async def exercise():
        async with async_playwright() as runtime:
            async with console(runtime,'#/content') as (page,calls):
                await page.wait_for_load_state('networkidle')
                await page.locator('[data-content-editor-open="content-draft"]').click()
                await page.locator('[data-edit-field="body"]').fill('Keep guarded editor text')
                original=await page.evaluate("state.contents.find(c=>c.id==='content-draft').body")
                for setup,reset in [('serverStateLoaded=false','serverStateLoaded=true'),('backupImportInProgress=true','backupImportInProgress=false'),('window.__consoleCan=()=>false','window.__consoleCan=()=>true')]:
                    await page.evaluate(setup);await page.locator('[data-editor-save]').click()
                    assert await page.locator('[data-edit-field="body"]').input_value()=='Keep guarded editor text'
                    assert await page.evaluate("state.contents.find(c=>c.id==='content-draft').body")==original
                    await page.evaluate(reset)
                await page.evaluate("window.originalStorageWrite=Storage.prototype.setItem;Storage.prototype.setItem=function(){throw new DOMException('synthetic quota','QuotaExceededError')};cacheState()")
                assert await page.evaluate('workspaceStateMeta.cacheFailed')
                assert '缓存不可用' in await page.locator('#workspaceStateBanner').inner_text()
                assert await page.locator('[data-edit-field="body"]').input_value()=='Keep guarded editor text'
                await page.evaluate('Storage.prototype.setItem=window.originalStorageWrite;cacheState()')
                assert not await page.evaluate('workspaceStateMeta.cacheFailed')
    asyncio.run(exercise())


def test_invalid_json_never_appears_as_success_or_exposes_response_body():
    async def exercise():
        backend=Backend()
        async with async_playwright() as runtime:
            async with console(runtime,'#/content',state_route=backend.route) as (page,calls):
                await page.wait_for_load_state('networkidle');backend.put_mode='invalid_json'
                result=await page.evaluate("(async()=>{state.contents[0].title='Keep malformed-response edit';save();clearTimeout(window.__syncTimer);return await syncState()})()")
                assert result is False and await page.evaluate('workspaceStateMeta.pending')
                assert '响应格式无效' in await page.locator('#workspaceStateBanner').inner_text()
                assert 'fixture-private-service-body' not in await page.locator('#workspaceStateBanner').inner_text()
                backend.get_mode='invalid_json'
                await page.evaluate("stateSyncConflict=true;setWorkspaceState({phase:'conflict',pending:true})")
                await page.locator('#workspaceStateBanner [data-state-compare]').click()
                await page.wait_for_function("document.querySelector('[data-review-message]').textContent.includes('响应格式无效')")
                assert 'fixture-private-service-body' not in await page.locator('#workspaceStateReview').inner_text()
                assert await page.locator('[data-review-apply]').is_disabled()
                assert await page.evaluate('state.contents[0].title')=='Keep malformed-response edit'
    asyncio.run(exercise())


def test_conflict_review_keyboard_and_small_viewport():
    async def exercise():
        backend=Backend()
        async with async_playwright() as runtime:
            async with console(runtime,'#/content',state_route=backend.route) as (page,calls):
                await page.wait_for_load_state('networkidle')
                await page.set_viewport_size({'width':320,'height':800})
                await page.evaluate("state.contents[0].title='Local review title';stateSyncConflict=true;setWorkspaceState({phase:'conflict',pending:true})")
                shots=Path('.local/quality-pilot/browser-u11');shots.mkdir(parents=True,exist_ok=True)
                await page.screenshot(path=str(shots/'conflict-320.png'))
                await page.locator('#workspaceStateBanner [data-state-compare]').click()
                await page.wait_for_function("document.querySelector('[data-review-apply]').disabled===false")
                dialog=page.get_by_role('dialog',name='核对后台版本',exact=True)
                assert await dialog.evaluate('e=>e.getBoundingClientRect().width<=innerWidth-20')
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await dialog.locator('details>summary').first.click()
                await page.screenshot(path=str(shots/'review-320.png'))
                await page.locator('[data-review-apply]').focus();await page.keyboard.press('Tab')
                assert await page.locator('[data-review-close]').evaluate('e=>e===document.activeElement')
                await page.keyboard.press('Escape')
                await page.wait_for_function("!document.querySelector('#workspaceStateReview').open")
                assert await page.locator('#workspaceStateBanner [data-state-compare]').evaluate('e=>e===document.activeElement')
                assert await page.evaluate('state.contents[0].title')=='Local review title'
                assert await page.evaluate("(()=>{const e=new Event('beforeunload',{cancelable:true});window.dispatchEvent(e);return e.defaultPrevented})()")
    asyncio.run(exercise())
