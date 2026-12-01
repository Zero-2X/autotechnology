"""Account-pinned support knowledge UI; all services and facts are synthetic."""
import asyncio
from copy import deepcopy
from pathlib import Path
from urllib.parse import urlsplit
import pytest

from playwright.async_api import async_playwright
from test_workspace_navigation_ui import console

OLD={'core_id':'core-fixture','version_id':'version-2','content_hash':'2'*64,'version_no':2,'label':'Pinned output facts','claim_count':1,'evidence_count':1}
NEW={**OLD,'version_id':'version-4','content_hash':'4'*64,'version_no':4}
BUILT={'core_id':'built-fixture','version_id':'built-version','content_hash':'b'*64,'version_no':2,'label':'New verified facts','claim_count':1,'evidence_count':1,'status':'verified'}
MUTATIONS={'/internal/support/knowledge-cores:build','/internal/support/replies:generate'}


class Service:
    def __init__(self):
        self.cores=[deepcopy(OLD)];self.core_mode='ok';self.build_mode='ok';self.preview_mode='ok';self.state=None;self.requests=[];self.puts=[];self.initialized=False;self.preview_gate=None;self.build_gate=None
        self.claims=[{'id':'claim-a','statement':'输出按预先定义的类型约束返回。','applicable_locales':['zh-CN'],'evidence':[{'id':'evidence-a','source_snapshot_id':'snapshot-a','locator':'paragraph:1'}]},
            {'id':'claim-b','statement':'独立的其他事实。','evidence':[{'id':'evidence-b','source_snapshot_id':'snapshot-b'}]}]

    async def state_route(self,route,state):
        if not self.initialized:
            state['accounts']=[{'id':'a','name':'Synthetic A','platform':'抖音','locale':'zh-CN','status':'connected'},
                {'id':'b','name':'Synthetic B','platform':'X','locale':'en-US','status':'connected'}]
            state['settings'].update(supportKnowledgeCore={'a':deepcopy(OLD)},supportKnowledge={'a':'A operator note','b':'B operator note'},supportTone={'a':'concise','b':'friendly'})
            self.initialized=True
        if route.request.method=='PUT':
            saved=deepcopy(route.request.post_data_json['state']);self.puts.append(saved);state.clear();state.update(saved)
        self.state=state
        await route.fulfill(json={'data':{'state':deepcopy(state),'revision':'fixture-revision'}});return True

    async def route(self,route):
        path=urlsplit(route.request.url).path
        if not path.startswith('/internal/support/knowledge-') and path!='/internal/support/replies:generate':return False
        method=route.request.method;command=route.request.post_data_json if method=='POST' else None
        self.requests.append((method,path,command))
        if path=='/internal/support/knowledge-cores':
            if self.core_mode=='fail':
                await route.fulfill(status=503,json={'detail':{'message':'Synthetic outage'}});return True
            data=deepcopy(self.cores)
        elif path=='/internal/support/knowledge-claims':data=deepcopy(self.claims)
        elif path=='/internal/support/knowledge-cores:build':
            if self.build_gate:await self.build_gate.wait()
            if self.build_mode=='fail':
                await route.fulfill(status=409,json={'detail':{'code':'KNOWLEDGE_EVIDENCE_INSUFFICIENT','message':'证据已过期','details':{'core_id':'failed-draft','requires_review':True}}});return True
            self.cores.append(deepcopy(BUILT));data=deepcopy(BUILT)
        else:
            if self.preview_gate:await self.preview_gate.wait()
            binding=self.state['settings']['supportKnowledgeCore'].get(command['account_id'])
            data={'reply':'输出按预先定义的类型约束返回。','requires_human':False,'source':'model','knowledge_provenance':'verified_knowledge_core',
                'context':{'account_id':command['account_id'],'knowledge_core_id':binding['core_id'],'knowledge_core_version_id':binding['version_id'],'knowledge_core_content_hash':binding['content_hash']},
                'evidence_citations':[{'id':'evidence-a','claim_id':'claim-a','source_snapshot_id':'snapshot-a','locator':'paragraph:1','quote':'输出按预先定义的类型约束返回。'}]}
            if self.preview_mode=='wrong_version':data['context']['knowledge_core_version_id']='another-version'
            elif self.preview_mode=='missing_refs':data['evidence_citations']=[]
            elif self.preview_mode=='wrong_account':data['context']['account_id']='another-account'
        await route.fulfill(json={'data':data});return True


async def ready(page):
    await page.wait_for_load_state('networkidle')
    await page.wait_for_function("Array.from(document.querySelector('#supportKnowledgeAccount').options).some(o=>o.value==='a')")
    await page.locator('#supportKnowledgeAccount').select_option('a')


@pytest.mark.parametrize('availability',['new','empty','failed'])
def test_saved_core_pin_is_not_upgraded_or_cleared_by_saving_other_fields(availability):
    async def exercise():
        service=Service();service.cores=[deepcopy(NEW)] if availability=='new' else [];service.core_mode='fail' if availability=='failed' else 'ok'
        async with async_playwright() as runtime:
            async with console(runtime,'#/settings/knowledge',state_route=service.state_route,service_route=service.route,allowed_mutations=MUTATIONS) as (page,calls):
                await ready(page)
                await page.locator('#supportKnowledgeText').fill('Updated operator note')
                await page.locator('#saveEditorialKnowledge').click()
                await page.wait_for_function('!workspaceStateMeta.pending')
                saved=await page.evaluate("state.settings.supportKnowledgeCore.a")
                assert saved['version_id']==OLD['version_id'] and saved['content_hash']==OLD['content_hash']
                assert '原绑定保留' in await page.locator('#supportKnowledgeCoreStatus').inner_text()
                service.cores=[deepcopy(NEW)];service.core_mode='ok'
                await page.locator('#refreshSupportCores').click()
                await page.wait_for_function("Array.from(document.querySelector('#supportKnowledgeCore').options).some(o=>o.textContent.startsWith('v4'))")
                await page.locator('#supportKnowledgeCore').select_option(label='v4 · Pinned output facts · 1 条事实 / 1 条证据')
                await page.locator('#saveEditorialKnowledge').click()
                await page.wait_for_function('!workspaceStateMeta.pending')
                assert await page.evaluate('state.settings.supportKnowledgeCore.a.version_id')==NEW['version_id']
                if availability=='new':
                    await page.evaluate("state.settings.supportKnowledgeHistory={a:[{knowledge:'Legacy history note',tone:'friendly',saved_at:'2026-11-03T00:00:00Z'}]};loadSettings()")
                    await page.locator('#restoreSupportKnowledge').click()
                    assert await page.locator('#supportKnowledgeText').input_value()=='Legacy history note'
                    await page.locator('#saveEditorialKnowledge').click()
                    await page.wait_for_function('!workspaceStateMeta.pending')
                    assert await page.evaluate('state.settings.supportKnowledgeCore.a.version_id')==NEW['version_id']
    asyncio.run(exercise())


def test_build_filter_select_explicit_binding_and_versioned_preview():
    async def exercise():
        service=Service()
        async with async_playwright() as runtime:
            async with console(runtime,'#/settings/knowledge',state_route=service.state_route,service_route=service.route,allowed_mutations=MUTATIONS) as (page,calls):
                await ready(page)
                await page.locator('#supportClaimSearch').fill('类型约束')
                assert await page.locator('[data-claim-id]').count()==1
                await page.locator('[data-claim-id="claim-a"]').check()
                await page.locator('#buildSupportCore').click()
                await page.wait_for_function("document.querySelector('#supportCoreBuildStatus').textContent.includes('绑定尚未保存')")
                assert await page.evaluate('state.settings.supportKnowledgeCore.a.version_id')==OLD['version_id']
                assert not service.puts or service.puts[-1]['settings']['supportKnowledgeCore']['a']['version_id']==OLD['version_id']
                assert next(command for method,path,command in service.requests if path.endswith(':build'))=={'claim_ids':['claim-a']}
                await page.locator('#saveEditorialKnowledge').click()
                await page.wait_for_function("state.settings.supportKnowledgeCore.a.version_id==='built-version' && !workspaceStateMeta.pending")
                await page.locator('#supportPreviewMessage').fill('输出受什么约束？')
                await page.locator('#supportPreviewButton').click()
                await page.wait_for_function("document.querySelector('#supportPreviewResult').textContent.includes('evidence-a')")
                text=await page.locator('#supportPreviewResult').inner_text()
                for value in ['evidence-a','claim-a','snapshot-a','paragraph:1','built-version']:assert value in text
                await page.locator('#supportKnowledgeText').fill('Unsaved changed note')
                assert '未保存' in await page.locator('#supportPreviewResult').inner_text()
                assert await page.evaluate("(()=>{const e=new Event('beforeunload',{cancelable:true});window.dispatchEvent(e);return e.defaultPrevented})()")
                count=sum(path=='/internal/support/replies:generate' for _,path,_ in service.requests)
                await page.locator('#supportPreviewButton').click()
                assert sum(path=='/internal/support/replies:generate' for _,path,_ in service.requests)==count
                await page.locator('#supportKnowledgeAccount').select_option('b')
                assert await page.locator('#supportKnowledgeText').input_value()=='B operator note'
                assert 'evidence-a' not in await page.locator('#supportPreviewResult').inner_text()
                await page.locator('#supportKnowledgeAccount').select_option('a')
                assert await page.locator('#supportKnowledgeText').input_value()=='Unsaved changed note'
                output=Path('.local/quality-pilot/browser-s02');output.mkdir(parents=True,exist_ok=True)
                await page.locator('#toast.show').wait_for(state='hidden')
                await page.locator('#editorialSupportControls').screenshot(path=str(output/'knowledge-desktop.png'))
                await page.set_viewport_size({'width':390,'height':844})
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                checkbox=page.locator('[data-claim-id="claim-a"]')
                assert await checkbox.evaluate('e=>e.getBoundingClientRect().width')==16
                assert await checkbox.locator('..').evaluate('e=>e.getBoundingClientRect().height')>=44
                await page.locator('#toast.show').wait_for(state='hidden')
                await page.locator('#editorialSupportControls').screenshot(path=str(output/'knowledge-mobile.png'))
                await page.locator('#supportPreviewResult').screenshot(path=str(output/'preview-mobile.png'))
    asyncio.run(exercise())


def test_preview_refuses_unconfirmed_version_evidence_or_account():
    async def exercise():
        service=Service()
        async with async_playwright() as runtime:
            async with console(runtime,'#/settings/knowledge',state_route=service.state_route,service_route=service.route,allowed_mutations=MUTATIONS) as (page,calls):
                await ready(page)
                for mode in ['wrong_version','missing_refs','wrong_account']:
                    service.preview_mode=mode
                    await page.locator('#supportPreviewMessage').fill('Output constraint question '+mode)
                    await page.locator('#supportPreviewButton').click()
                    await page.wait_for_function("document.querySelector('#supportPreviewResult').textContent.includes('未确认')")
                    assert '输出按预先定义的类型约束返回' not in await page.locator('#supportPreviewResult').inner_text()
    asyncio.run(exercise())


def test_failed_build_preserves_saved_binding_and_never_offers_failed_draft():
    async def exercise():
        service=Service();service.build_mode='fail'
        async with async_playwright() as runtime:
            async with console(runtime,'#/settings/knowledge',state_route=service.state_route,service_route=service.route,allowed_mutations=MUTATIONS) as (page,calls):
                await ready(page)
                await page.locator('[data-claim-id="claim-a"]').check()
                await page.locator('#buildSupportCore').click()
                await page.wait_for_function("document.querySelector('#supportCoreBuildStatus').textContent.includes('failed-draft')")
                assert await page.evaluate('state.settings.supportKnowledgeCore.a.version_id')==OLD['version_id']
                assert not await page.locator('#supportKnowledgeCore option[value="failed-draft"]').count()
                assert await page.locator('#buildSupportCore').is_enabled()
    asyncio.run(exercise())


def test_late_build_never_binds_another_account_and_late_preview_respects_edits():
    async def exercise():
        service=Service();service.build_gate=asyncio.Event()
        async with async_playwright() as runtime:
            async with console(runtime,'#/settings/knowledge',state_route=service.state_route,service_route=service.route,allowed_mutations=MUTATIONS) as (page,calls):
                await ready(page)
                await page.locator('[data-claim-id="claim-a"]').check()
                await page.locator('#buildSupportCore').click()
                assert await page.locator('#supportKnowledgeAccount').is_disabled()
                await page.evaluate("window.originalAccounts=structuredClone(state.accounts);state.accounts=state.accounts.filter(a=>a.id!=='a');loadSettings()")
                service.build_gate.set()
                await page.wait_for_function("document.querySelector('#supportCoreBuildStatus').textContent.includes('原目标账号已不存在')")
                assert not await page.evaluate('Boolean(state.settings.supportKnowledgeCore.b)')
                await page.evaluate('state.accounts=window.originalAccounts;loadSettings()')
                await page.locator('#supportKnowledgeAccount').select_option('a')
                service.preview_gate=asyncio.Event()
                await page.locator('#supportPreviewMessage').fill('输出受什么约束？')
                await page.locator('#supportPreviewButton').click()
                await page.locator('#supportKnowledgeText').fill('Changed during the request')
                await page.locator('#supportKnowledgeAccount').select_option('b')
                service.preview_gate.set()
                await page.wait_for_function('!document.querySelector("#supportPreviewButton").disabled')
                assert 'evidence-a' not in await page.locator('#supportPreviewResult').inner_text()
                await page.locator('#supportKnowledgeAccount').select_option('a')
                assert '未保存' in await page.locator('#supportPreviewResult').inner_text()
                assert await page.locator('#supportKnowledgeText').input_value()=='Changed during the request'
    asyncio.run(exercise())
