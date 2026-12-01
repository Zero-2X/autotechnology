"""Console authorization/sending transitions; every network request is intercepted."""
import asyncio
from contextlib import asynccontextmanager
from copy import deepcopy
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.async_api import async_playwright

from modules.operations import default_policy
from test_workspace_navigation_ui import ROOT,console


BROWSER='/internal/xhs/accounts/fixture-xhs/browser:open'


class Services:
    def __init__(self):
        self.policy={**default_policy(),'revision':1,'allow_browser_reply':True,
            'reply_controls':{'accounts':{'fixture-xhs':{'enabled':True},'dy':{'enabled':True,'content_ids':['verified-video']}},
                'daily_reply':5,'min_reply_interval_seconds':120,'poll_interval_seconds':1800,'reply_windows':[]}}
        self.first=True;self.events=[];self.save_gate=None;self.guard_gate=None;self.entered=asyncio.Event();self.policy_puts=[];self.launch_failure='';self.job_mode='';self.job_reads=0

    async def state_route(self,route,state):
        if self.first:
            state['accounts']=[{'id':'fixture-xhs','platform':'小红书','name':'Synthetic XHS','status':'connected','handle':'@synthetic','locale':'zh-CN'}]
            state['contents']=[];state['inbox']=[{'id':'thread-a','account':'fixture-xhs','accountId':'fixture-xhs','platform':'小红书','name':'Synthetic visitor',
                'status':'open','risk':'low','intent':'question','message':'Owned original question','external_id':'msg-1','reply':'Authorized draft',
                'replyAuthorizationId':'synthetic-authorization','messages':[{'role':'user','content':'Owned original question','external_message_id':'msg-1'}]}]
            state['settings'].update(inboxAccountId='all',operationsPolicy=deepcopy(self.policy));self.first=False
        if route.request.method=='PUT':
            self.events.append(('save',route.request.post_data_json))
            if self.save_gate:self.entered.set();await self.save_gate.wait()
        return False

    async def route(self,route):
        path=urlsplit(route.request.url).path
        if path=='/internal/operations/policy':
            if route.request.method=='PUT':
                self.policy=deepcopy(route.request.post_data_json);self.policy['revision']+=1;self.policy_puts.append(deepcopy(self.policy))
            data=deepcopy(self.policy)
        elif path=='/internal/operations/guard':
            command=route.request.post_data_json
            if command.get('action')=='reply' and self.guard_gate:self.entered.set();await self.guard_gate.wait()
            data={'allowed':True,'reasons':[],'revision':self.policy['revision']}
        elif path==BROWSER:
            self.events.append(('launch',route.request.post_data_json))
            if self.launch_failure=='network':await route.abort('failed');return True
            if self.launch_failure in {'error','server'}:
                await route.fulfill(status=400 if self.launch_failure=='error' else 500,json={'detail':{'code':'XHS_REPLY_OUTCOME_UNKNOWN' if self.launch_failure=='error' else 'INTERNAL_ERROR','message':'Synthetic launch uncertainty','details':{'requires_requery':True,'job_id':'synthetic-job'} if self.launch_failure=='error' else {}}});return True
            data={'job_id':'synthetic-job','status':'browser_starting'} if not self.launch_failure else {'status':'reply_submitted','outcome_unknown':True,'requires_requery':True}
        elif path=='/internal/xhs/launches/synthetic-job':
            self.job_reads+=1
            if self.job_mode=='missing':await route.fulfill(status=404,json={'detail':'Synthetic lost launch record'});return True
            if self.job_mode=='starting' and self.job_reads==1:data={'status':'browser_running'}
            elif self.job_mode=='closed':data={'status':'browser_closed'}
            elif self.job_mode=='preclick_block':data={'status':'inbox_needs_operator','error':'Authorization expired before click'}
            else:data={'status':'reply_submitted','requires_requery':True,'sent':False,'outcome_unknown':self.job_mode=='click_error'}
        else:return False
        await route.fulfill(json={'data':data});return True


@asynccontextmanager
async def page_case(runtime,service,route='#/inbox/manual'):
    async with console(runtime,route,state_route=service.state_route,service_route=service.route,allowed_mutations=(BROWSER,'/internal/operations/policy')) as (page,calls):
        await page.wait_for_function("Boolean(state.settings.operationsPolicy?.reply_controls?.accounts?.['fixture-xhs'] && typeof window.syncXhsReplySendButton==='function')")
        await page.evaluate("async()=>{clearTimeout(window.__syncTimer);await syncQueue;if(workspaceStateMeta.pending)await syncState()}")
        service.events.clear();yield page,calls


def test_account_opt_in_preserves_existing_douyin_scope_and_limits():
    async def exercise():
        async with async_playwright() as runtime:
            service=Services();service.policy['allow_browser_reply']=False;service.policy['reply_controls']['accounts']['fixture-xhs']['enabled']=False
            async with page_case(runtime,service,'#/settings/operations') as (page,_):
                assert not await page.locator('#policyBrowserReply').is_checked()
                assert not await page.locator('[data-reply-account="fixture-xhs"]').is_checked()
                await page.locator('#policyBrowserReply').check();await page.locator('[data-reply-account="fixture-xhs"]').check()
                await page.locator('#policyDailyReply').fill('3');await page.locator('#policyReplyInterval').fill('600')
                await page.locator('#policyReplyWindows').fill('09:00-21:00')
                async with page.expect_response('**/internal/operations/policy'):
                    await page.locator('#saveOperationsPolicy').click()
                await page.wait_for_function("state.settings.operationsPolicy?.reply_controls?.daily_reply===3")
                saved=service.policy_puts[-1];controls=saved['reply_controls']
                assert saved['allow_browser_reply'] and controls['accounts']['fixture-xhs']['enabled']
                assert controls['accounts']['dy']=={'enabled':True,'content_ids':['verified-video']}
                assert controls['min_reply_interval_seconds']==600 and controls['reply_windows']==['09:00-21:00']
    asyncio.run(exercise())


@pytest.mark.parametrize('blocked',['global','account','health','no_authorization','high_risk'])
def test_blocked_automatic_send_keeps_manual_copy_available(blocked):
    async def exercise():
        async with async_playwright() as runtime:
            service=Services()
            if blocked=='global':service.policy['allow_browser_reply']=False
            elif blocked=='account':service.policy['reply_controls']['accounts']['fixture-xhs']['enabled']=False
            elif blocked=='health':service.policy['accounts']={'fixture-xhs':{'health':{'status':'restricted'}}}
            async with page_case(runtime,service) as (page,_):
                if blocked=='no_authorization':await page.evaluate("state.inbox[0].replyAuthorizationId='';renderInbox()")
                elif blocked=='high_risk':await page.evaluate("state.inbox[0].risk='high';state.inbox[0].status='escalated';renderInbox()")
                assert await page.locator('#sendReplyBrowserBtn').is_disabled()
                await page.evaluate("Object.defineProperty(navigator,'clipboard',{value:{writeText:async text=>window.__copied=text},configurable:true})")
                await page.locator('#copyReplyBtn').click()
                assert await page.evaluate('window.__copied')=='Authorized draft'
                assert not any(event[0]=='launch' for event in service.events)
    asyncio.run(exercise())


def test_one_explicit_click_synchronizes_and_submits_once_then_waits_for_verification():
    async def exercise():
        async with async_playwright() as runtime:
            service=Services()
            async with page_case(runtime,service) as (page,_):
                await page.locator('#sendReplyBrowserBtn').click();await page.locator('#sendReplyBrowserBtn').dispatch_event('click')
                await page.wait_for_function("!inboxReplySends.has('thread-a')")
                launches=[event[1] for event in service.events if event[0]=='launch'];assert len(launches)==1
                content=launches[0]['content'];assert content['message']=='Owned original question' and content['thread_id']=='thread-a' and content['account_id']=='fixture-xhs'
                assert any(event[0]=='save' for event in service.events[:next(i for i,event in enumerate(service.events) if event[0]=='launch')])
                row=await page.evaluate('state.inbox[0]');assert row['status']=='sent_unverified' and len(row['messages'])==1
                assert await page.locator('#sendReplyBrowserBtn').is_disabled()
                screenshots=ROOT/'.local/quality-pilot/browser-s04-ui';screenshots.mkdir(parents=True,exist_ok=True)
                await page.screenshot(path=str(screenshots/'pending-verification-desktop.png'),full_page=True)
                await page.set_viewport_size({'width':390,'height':844})
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await page.screenshot(path=str(screenshots/'pending-verification-mobile.png'),full_page=True)
    asyncio.run(exercise())


@pytest.mark.parametrize('phase',['save','guard'])
@pytest.mark.parametrize('change',['editor','message'])
def test_changed_draft_or_question_during_async_gates_never_launches_browser(phase,change):
    async def exercise():
        async with async_playwright() as runtime:
            service=Services()
            async with page_case(runtime,service) as (page,_):
                gate=asyncio.Event()
                if phase=='save':service.save_gate=gate
                else:service.guard_gate=gate
                await page.locator('#sendReplyBrowserBtn').click();await asyncio.wait_for(service.entered.wait(),5)
                assert await page.locator('#sendReplyBrowserBtn').is_disabled()
                if change=='editor':await page.locator('#replyText').fill('New operator text')
                else:await page.evaluate("state.inbox[0].message='Newer question';state.inbox[0].external_id='msg-2';save()")
                gate.set();await page.wait_for_function("!inboxReplySends.has('thread-a')")
                assert not any(event[0]=='launch' for event in service.events)
                if change=='editor':assert await page.locator('#replyText').input_value()=='New operator text'
    asyncio.run(exercise())


@pytest.mark.parametrize('failure',['error','server','network','missing_job'])
def test_uncertain_launch_response_enters_manual_verification_without_assuming_clicked(failure):
    async def exercise():
        async with async_playwright() as runtime:
            service=Services();service.launch_failure=failure
            async with page_case(runtime,service) as (page,_):
                await page.locator('#sendReplyBrowserBtn').click()
                await page.wait_for_function("!inboxReplySends.has('thread-a')")
                row=await page.evaluate('state.inbox[0]')
                assert row['status']=='sent_unverified' and row['sendOutcomeUnknown'] is True and len(row['messages'])==1
                if failure=='error':assert row['sendJobId']=='synthetic-job'
                assert await page.locator('#sendReplyBrowserBtn').is_disabled()
                assert '发送结果不明' in await page.locator('#conversationBody').inner_text()
                assert sum(event[0]=='launch' for event in service.events)==1
    asyncio.run(exercise())


@pytest.mark.parametrize('job_mode',['starting','missing','closed','click_error','preclick_block'])
def test_reply_polling_does_not_treat_running_as_complete_or_lost_results_as_retryable(job_mode):
    async def exercise():
        async with async_playwright() as runtime:
            service=Services();service.job_mode=job_mode
            async with page_case(runtime,service) as (page,_):
                await page.locator('#sendReplyBrowserBtn').click()
                await page.wait_for_function("!inboxReplySends.has('thread-a')")
                row=await page.evaluate('state.inbox[0]')
                if job_mode=='preclick_block':
                    assert row['status']=='open' and len(row['messages'])==1
                    assert 'Authorization expired before click' in await page.locator('#toast').inner_text()
                    return
                assert row['status']=='sent_unverified' and row['sendOutcomeUnknown']==(job_mode!='starting')
                assert service.job_reads==(2 if job_mode=='starting' else 1)
                assert await page.locator('#sendReplyBrowserBtn').is_disabled()
                assert len(row['messages'])==1
    asyncio.run(exercise())
