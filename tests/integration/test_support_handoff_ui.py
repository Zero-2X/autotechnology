"""Real console plus the real transition validator, with all services intercepted."""
import asyncio
from contextlib import asynccontextmanager
from copy import deepcopy
from urllib.parse import urlsplit

import pytest
from playwright.async_api import async_playwright

from modules.support.handoff import normalize_support_transition,SupportStateError
from tests.unit.support.test_handoff import state
from test_workspace_navigation_ui import ROOT,console
from test_support_thread_ui import import_message


class Service:
    def __init__(self,status='sent_unverified'):
        self.initial=state(status);self.initial['accounts'][0].update(name='Synthetic account',handle='@synthetic',locale='zh-CN',status='manual_export')
        self.initial['inbox'][0].update(name='Synthetic visitor',humanReviewReason='knowledge_required',humanReviewAt='2026-11-03T09:00:00Z')
        self.initialized=False;self.remote=None;self.revision='fixture-revision';self.writes=[];self.gate=None;self.entered=asyncio.Event();self.fail=False;self.generations=0;self.session_reads=0;self.session_message='Synthetic session observation'

    async def state_route(self,route,saved):
        if not self.initialized:
            saved.clear();saved.update(deepcopy({'tasks':[],'contents':[],**self.initial,'settings':{'apiBase':'http://fixture.test','runMode':'manual_export','toggles':{},'inboxAccountId':'all'}}));self.initialized=True
        if route.request.method=='PUT':
            payload=route.request.post_data_json
            if self.gate:self.entered.set();await self.gate.wait()
            if self.fail:await route.fulfill(status=503,json={'detail':{'message':'Synthetic save outage'}});return True
            if payload['expected_revision']!=self.revision:await route.fulfill(status=409,json={'detail':{'code':'CONSOLE_STATE_CONFLICT'}});return True
            try:normalized=normalize_support_transition(saved,payload['state'],actor_id='fixture-operator')
            except SupportStateError as exc:
                await route.fulfill(status=400,json={'detail':{'code':exc.code,'message':str(exc)}});return True
            self.writes.append((deepcopy(saved),deepcopy(normalized)));saved.clear();saved.update(normalized);self.revision+='-next'
        self.remote=deepcopy(saved)
        await route.fulfill(json={'data':{'state':deepcopy(saved),'revision':self.revision}});return True

    async def route(self,route):
        if urlsplit(route.request.url).path=='/internal/platforms/X/browser:session':
            self.session_reads+=1;await route.fulfill(json={'data':{'status':'pending','message':self.session_message}});return True
        if not route.request.url.endswith('/internal/support/replies:generate'):return False
        self.generations+=1;command=route.request.post_data_json
        await route.fulfill(json={'data':{'reply':None,'requires_human':True,'human_review_reason':'knowledge_required','source':'knowledge_required',
            'context':{'account_id':command['account_id'],'thread_id':command['thread_id']}}});return True


@asynccontextmanager
async def workbench(runtime,service,init_script=None):
    async with console(runtime,'#/inbox/manual',state_route=service.state_route,service_route=service.route,init_script=init_script,allowed_mutations=('/internal/support/replies:generate',)) as (page,calls):
        await page.wait_for_function("document.querySelector('[data-thread-id=\"t\"]')")
        await page.evaluate("async()=>{clearTimeout(window.__syncTimer);await syncQueue;if(workspaceStateMeta.pending)await syncState()}")
        service.writes.clear();yield page,calls


async def confirmed(page):await page.wait_for_function("supportTransitionRequests.size===0 && !workspaceStateMeta.pending")


def test_takeover_validation_risk_lock_and_manual_send_are_distinct_from_automatic_verification():
    async def exercise():
        async with async_playwright() as runtime:
            service=Service('escalated');service.initial['inbox'][0]['risk']='high'
            async with workbench(runtime,service) as (page,_):
                assert await page.locator('#draftReplyBtn').is_disabled() and await page.locator('#replyRiskSelect').is_disabled()
                await page.locator('[data-support-takeover]').click();assert await page.evaluate('state.inbox[0].status')=='escalated'
                await page.locator('[data-support-owner]').fill('Operator');await page.locator('[data-support-note]').fill('tiny')
                await page.locator('[data-support-takeover]').click();assert await page.evaluate('state.inbox[0].status')=='escalated' and service.remote['inbox'][0].get('humanHandoff') is None
                await page.locator('[data-support-note]').fill('Reviewed and accepting the complaint')
                await page.locator('[data-support-takeover]').click();await confirmed(page)
                row=service.remote['inbox'][0];assert row['status']=='human_owned' and row['humanHandoff']['recorded_by']=='fixture-operator' and row['humanHandoff']['reason']=='knowledge_required'
                assert await page.locator('#draftReplyBtn').is_disabled() and await page.locator('#sendReplyBrowserBtn').is_disabled()
                await page.evaluate("document.querySelector('#replyRiskSelect').value='low';document.querySelector('#replyRiskSelect').dispatchEvent(new Event('change',{bubbles:true}))")
                assert await page.evaluate('state.inbox[0].risk')=='high'
                await page.locator('#replyText').fill('Actual manual answer');await page.locator('#saveReplyBtn').click()
                page.once('dialog',lambda dialog:dialog.dismiss());await page.locator('#markReplySentBtn').click()
                assert len(await page.evaluate('state.inbox[0].messages'))==1
                page.once('dialog',lambda dialog:dialog.accept());await page.locator('#markReplySentBtn').click();await confirmed(page)
                row=service.remote['inbox'][0];assert row['status']=='done' and row['manualSendConfirmation']['recorded_by']=='fixture-operator'
                assert row.get('sendVerification') is None and row['messages'][-1]['content']=='Actual manual answer'
                assert await page.locator('#replyText').evaluate('e=>e.readOnly') and await page.locator('#saveReplyBtn').is_disabled()
    asyncio.run(exercise())


@pytest.mark.parametrize('status',['sent_unverified','reply_submitted'])
@pytest.mark.parametrize('result',['sent','not_sent'])
def test_pending_verification_requires_fields_keeps_original_text_and_saves_once(status,result):
    async def exercise():
        async with async_playwright() as runtime:
            service=Service(status)
            async with workbench(runtime,service) as (page,_):
                assert await page.locator('#replyText').evaluate('e=>e.readOnly') and await page.locator('#saveReplyBtn').is_disabled()
                assert await page.locator('#markReplySentBtn').is_disabled() and await page.locator('#draftReplyBtn').is_disabled()
                assert '发送结果不明' in await page.locator('#conversationBody').inner_text()
                await page.evaluate("Object.defineProperty(navigator,'clipboard',{value:{writeText:async text=>window.__copied=text},configurable:true})")
                await page.locator('#copyReplyBtn').click();assert await page.evaluate('window.__copied')=='Dispatched reply' and service.remote['inbox'][0]['status']==status
                button=page.locator(f'[data-support-send-resolution="{result}"]')
                await button.click();assert await page.evaluate('state.inbox[0].status')==status
                await page.locator('[data-support-owner]').fill('Verifier');await page.locator('[data-support-note]').fill('tiny');await button.click();assert await page.evaluate('state.inbox[0].status')==status
                await page.locator('[data-support-cancel]').click();assert await page.evaluate('state.inbox[0].status')==status
                await page.locator('[data-support-note]').fill('Checked the official platform page')
                await page.evaluate("window.__oldResolution=document.querySelector('[data-support-send-resolution=\""+result+"\"]')")
                await button.click();await page.evaluate("__oldResolution.dispatchEvent(new MouseEvent('click',{bubbles:true}))");await confirmed(page)
                row=service.remote['inbox'][0];assert row['sendVerification']['recorded_by']=='fixture-operator' and row['sendVerification']['reply']=='Dispatched reply'
                assert row['status']==('verified' if result=='sent' else 'human_owned') and len(row['messages'])==(2 if result=='sent' else 1)
                changed=[(old,new) for old,new in service.writes if old['inbox'][0]['status'] in {'sent_unverified','reply_submitted'} and new['inbox'][0]['status'] not in {'sent_unverified','reply_submitted'}]
                assert len(changed)==1
                await import_message(page,external='m2',conversation='conversation',message='New followup',channel='私信')
                await page.wait_for_function("!workspaceStateMeta.pending")
                row=service.remote['inbox'][0];assert row['status']==('open' if result=='sent' else 'human_owned')
                assert row['resolutionHistory'][0]['send_job_id']=='job-1' and row['resolutionHistory'][0]['send_outcome_unknown'] is True
                assert 'sendVerification' not in row and 'sendOutcomeUnknown' not in row and not row['replyAuthorizationId']
    asyncio.run(exercise())


def test_explicit_review_requires_new_message_and_records_reason_before_reopening():
    async def exercise():
        async with async_playwright() as runtime:
            service=Service('human_owned');service.initial['inbox'][0].update(risk='high',humanHandoff={'owner':'Operator','note':'Original complaint handling','reason':'complaint'})
            async with workbench(runtime,service) as (page,_):
                await page.locator('#simulateMessage').click();await page.locator('#importAccount').select_option('a')
                await page.locator('#importChannel').select_option('私信');await page.locator('#importMessage').fill('New reviewed followup')
                await page.locator('#importExternalId').fill('m2');await page.locator('#importExternalThreadId').fill('conversation')
                await page.locator('#importReopenReviewed').evaluate("e=>e.closest('details').open=true")
                await page.locator('#importReopenReviewed').check();await page.locator('#confirmModal').click()
                assert await page.evaluate('state.inbox[0].external_id')=='m1'
                await page.locator('#importReviewOwner').fill('Reviewer');await page.locator('#importReviewNote').fill('New message reviewed, original issue remains in history')
                await page.locator('#confirmModal').click();await page.wait_for_function("!workspaceStateMeta.pending")
                row=service.remote['inbox'][0];assert row['status']=='open' and row['risk']=='unknown' and not row['replyAuthorizationId']
                assert 'humanHandoff' not in row and row['resolutionHistory'][0]['reopen_review']['recorded_by']=='fixture-operator'
                assert await page.locator('#draftReplyBtn').is_enabled() and await page.locator('#sendReplyBrowserBtn').is_disabled()
                screenshots=ROOT/'.local/quality-pilot/browser-s05-ui';screenshots.mkdir(parents=True,exist_ok=True)
                await page.locator('#conversationBody details').first.evaluate('e=>e.open=true')
                await page.screenshot(path=str(screenshots/'reviewed-round-desktop.png'),full_page=True)
                await page.set_viewport_size({'width':390,'height':844});assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await page.screenshot(path=str(screenshots/'reviewed-round-mobile.png'),full_page=True)
    asyncio.run(exercise())


def test_stale_form_and_background_ack_do_not_apply_to_another_accounts_editor():
    async def exercise():
        async with async_playwright() as runtime:
            service=Service('escalated');other=deepcopy(service.initial['inbox'][0]);other.update(id='t-b',account='b',accountId='b',platform='X',external_id='b-msg');other['messages'][0]['external_message_id']='b-msg'
            service.initial['accounts'].append({'id':'b','platform':'X','name':'Other account','status':'manual_export'});service.initial['inbox'].append(other)
            async with workbench(runtime,service) as (page,_):
                await page.locator('[data-support-owner]').fill('Operator A');await page.locator('[data-support-note]').fill('Accepting account A')
                await page.evaluate("currentThread='t-b'");await page.locator('[data-support-takeover]').click()
                assert all(row['status']=='escalated' for row in service.remote['inbox'])
                await page.evaluate("currentThread='t';renderInbox()")
                await page.locator('[data-support-owner]').fill('Operator A');await page.locator('[data-support-note]').fill('Accepting account A')
                service.gate=asyncio.Event();await page.locator('[data-support-takeover]').click();await asyncio.wait_for(service.entered.wait(),5)
                await page.locator('[data-thread-id="t-b"]').click();await page.locator('[data-support-owner]').fill('Unsaved operator B');await page.locator('[data-support-note]').fill('Unsaved account B handling')
                service.gate.set();await confirmed(page)
                assert await page.locator('[data-support-owner]').input_value()=='Unsaved operator B'
                assert await page.locator('[data-support-note]').input_value()=='Unsaved account B handling'
                assert '人工处理中' in await page.locator('[data-thread-id="t"]').inner_text()
                assert service.remote['inbox'][0]['status']=='human_owned' and service.remote['inbox'][1]['status']=='escalated'
    asyncio.run(exercise())


def test_save_failure_keeps_recovery_state_without_claiming_server_confirmation():
    async def exercise():
        async with async_playwright() as runtime:
            service=Service('escalated')
            async with workbench(runtime,service) as (page,_):
                await page.locator('[data-support-owner]').fill('Operator');await page.locator('[data-support-note]').fill('Will handle after sync')
                service.fail=True;await page.locator('[data-support-takeover]').click();await page.wait_for_function('supportTransitionRequests.size===0')
                assert service.remote['inbox'][0]['status']=='escalated'
                assert await page.evaluate("workspaceStateMeta.pending && workspaceStateMeta.phase==='save_error'")
                assert '尚未确认保存' in await page.locator('#toast').inner_text()
    asyncio.run(exercise())


def test_model_handoff_reason_is_persisted_and_cannot_generate_again():
    async def exercise():
        async with async_playwright() as runtime:
            service=Service('open');service.initial['inbox'][0]['reply']='';service.initial['inbox'][0]['replyAuthorizationId']=''
            async with workbench(runtime,service) as (page,_):
                await page.locator('#draftReplyBtn').click();await page.wait_for_function("state.inbox[0].status==='escalated' && !workspaceStateMeta.pending")
                assert service.remote['inbox'][0]['humanReviewReason']=='knowledge_required'
                assert await page.locator('#draftReplyBtn').is_disabled()
                await page.locator('#draftReplyBtn').dispatch_event('click');assert service.generations==1
    asyncio.run(exercise())


def test_not_sent_then_manual_send_keeps_original_verification_and_distinct_confirmation():
    async def exercise():
        async with async_playwright() as runtime:
            service=Service()
            async with workbench(runtime,service) as (page,_):
                await page.locator('[data-support-owner]').fill('Operator');await page.locator('[data-support-note]').fill('Checked official page: no reply')
                await page.locator('[data-support-send-resolution="not_sent"]').click();await confirmed(page)
                await page.locator('#replyText').fill('A separately sent manual answer');await page.locator('#saveReplyBtn').click()
                page.once('dialog',lambda dialog:dialog.accept());await page.locator('#markReplySentBtn').click();await confirmed(page)
                row=service.remote['inbox'][0]
                assert row['status']=='done' and row['sendVerification']['result']=='not_sent' and row['sendVerification']['reply']=='Dispatched reply'
                assert row['manualSendConfirmation']['reply']=='A separately sent manual answer' and row['manualSendConfirmation']['recorded_by']=='fixture-operator'
                assert len(row['messages'])==2 and row['messages'][1]['content']=='A separately sent manual answer'
    asyncio.run(exercise())


def test_legacy_human_owner_can_be_completed_without_reopening_automation():
    async def exercise():
        async with async_playwright() as runtime:
            service=Service('human_owned')
            async with workbench(runtime,service) as (page,_):
                assert await page.locator('#markReplySentBtn').is_disabled()
                await page.locator('[data-support-owner]').fill('Recorded operator');await page.locator('[data-support-note]').fill('Completing the older handoff record')
                await page.locator('[data-support-takeover]').click();await confirmed(page)
                row=service.remote['inbox'][0];assert row['status']=='human_owned' and row['humanHandoff']['recorded_by']=='fixture-operator'
                assert await page.locator('#draftReplyBtn').is_disabled() and await page.locator('#sendReplyBrowserBtn').is_disabled()
    asyncio.run(exercise())


def test_periodic_session_observations_preserve_handoff_fields_and_stop_during_conflict():
    script="""(()=>{const original=window.setInterval;window.setInterval=(callback,delay,...args)=>{if(delay===10000&&String(callback).includes('pollBrowserSessions'))window.__testSupportSessionPoll=callback;return original(callback,delay,...args)}})()"""
    async def exercise():
        async with async_playwright() as runtime:
            service=Service('escalated');service.initial['accounts'].append({'id':'observer','platform':'X','name':'Observer account','status':'pending'})
            async with workbench(runtime,service,script) as (page,_):
                await page.locator('[data-support-owner]').fill('Unsaved handoff owner');await page.locator('[data-support-note]').fill('Unsaved manual handling note')
                service.session_message='Fresh session observation'
                await page.evaluate('__testSupportSessionPoll()')
                await page.wait_for_function("state.accounts.find(row=>row.id==='observer').health==='Fresh session observation'")
                assert await page.locator('[data-support-owner]').input_value()=='Unsaved handoff owner'
                assert await page.locator('[data-support-note]').input_value()=='Unsaved manual handling note'
                await page.wait_for_load_state('networkidle');count=service.session_reads
                await page.evaluate("stateSyncConflict=true;setWorkspaceState({phase:'conflict',pending:true})")
                service.session_message='Must not apply during comparison';await page.evaluate('__testSupportSessionPoll()');await page.wait_for_load_state('networkidle')
                assert service.session_reads==count and await page.evaluate("state.accounts.find(row=>row.id==='observer').health")=='Fresh session observation'
    asyncio.run(exercise())
