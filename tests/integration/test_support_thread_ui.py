"""Account/thread isolation in the real console, with intercepted synthetic services."""
import asyncio
from contextlib import asynccontextmanager
from copy import deepcopy

import pytest
from playwright.async_api import async_playwright

from test_workspace_navigation_ui import ROOT, console


GENERATE='/internal/support/replies:generate'


def account(key,platform='X',name='Same display name'):
    return {'id':key,'platform':platform,'name':name,'locale':'en-US','status':'manual_export','handle':'@synthetic-'+key}


def thread(key='thread-a',owner='a',**changes):
    row={'id':key,'account':owner,'accountId':owner,'platform':'X','name':'Same visitor','channel':'私信','risk':'low','intent':'question',
         'status':'open','message':'Latest owned question','external_id':'message-2','external_thread_id':'conversation-1','reply':'',
         'messages':[{'role':'user','content':'Earlier owned question','external_message_id':'message-1','source':'manual_import'},
                     {'role':'user','content':'Latest owned question','external_message_id':'message-2','source':'manual_import'}]}
    row.update(changes);return row


@asynccontextmanager
async def inbox(runtime,rows=None,accounts=None,hold=False,fail_save=False,response_context=None,browser_job_status=None):
    initial=True;events=[];entered=asyncio.Event();release=asyncio.Event()
    if not hold:release.set()
    async def state_route(route,saved):
        nonlocal initial
        if initial:
            saved['accounts']=deepcopy(accounts if accounts is not None else [account('a'),account('b')])
            saved['inbox']=deepcopy(rows if rows is not None else [thread(),thread('thread-b','b')])
            saved['settings']['inboxAccountId']=''
            initial=False
        if route.request.method=='PUT':
            events.append(('save',deepcopy(route.request.post_data_json['state'])))
            if fail_save:await route.fulfill(status=503,json={'detail':'synthetic save failure'});return True
        return False
    async def service(route):
        if browser_job_status and route.request.url.endswith('/browser:open'):
            await route.fulfill(json={'data':{'job_id':'synthetic-reply-job'}});return True
        if browser_job_status and route.request.url.endswith('/internal/xhs/launches/synthetic-reply-job'):
            entered.set();await release.wait()
            await route.fulfill(json={'data':{'status':browser_job_status}});return True
        if route.request.url.endswith(GENERATE):
            payload=route.request.post_data_json;events.append(('generate',payload));entered.set();await release.wait()
            context=response_context or {'account_id':payload['account_id'],'thread_id':payload['thread_id']}
            await route.fulfill(json={'data':{'reply':'Synthetic generated reply','requires_human':False,'context':context}});return True
        return False
    async with console(runtime,'#/inbox/manual',state_route=state_route,service_route=service,allowed_mutations=(GENERATE,'/internal/xhs/accounts/fixture-xhs/browser:open')) as (page,calls):
        await page.wait_for_function("document.querySelector('#inboxAccount') && typeof refreshInboxReplyGenerationButton==='function'")
        yield page,events,entered,release,calls
        release.set()


async def import_message(page,owner='a',message='Imported question',external='',conversation='',channel='私信'):
    await page.locator('#simulateMessage').click()
    await page.locator('#importAccount').select_option(owner)
    await page.locator('#importName').fill('Same visitor')
    await page.locator('#importChannel').select_option(channel)
    await page.locator('#importMessage').fill(message)
    await page.locator('#importExternalId').fill(external)
    await page.locator('#importExternalThreadId').fill(conversation)
    await page.locator('#confirmModal').click()


def test_manual_import_is_scoped_by_account_platform_channel_and_stable_thread_id():
    async def exercise():
        async with async_playwright() as runtime:
            async with inbox(runtime,rows=[]) as (page,events,*_):
                # Frozen time must not give unrelated manual rows the same internal ID.
                await page.evaluate('Date.now=()=>123456789')
                await import_message(page,message='First independent')
                await import_message(page,message='Second independent')
                await import_message(page,message='First in stable conversation',external='shared',conversation='stable')
                await import_message(page,message='Next in stable conversation',external='next',conversation='stable')
                await import_message(page,owner='b',message='Other account same ID',external='shared',conversation='stable')
                await import_message(page,message='Other channel same conversation',external='comment',conversation='stable',channel='评论')
                rows=await page.evaluate('state.inbox')
                assert len(rows)==5 and len({row['id'] for row in rows})==5
                joined=next(row for row in rows if row['accountId']=='a' and row.get('external_thread_id')=='stable' and row['channel']=='私信')
                assert [event['content'] for event in joined['messages']]==['First in stable conversation','Next in stable conversation']
                assert joined['external_id']=='next' and joined['risk']=='unknown'
                await import_message(page,external='shared',message='Duplicate old message')
                assert await page.evaluate('currentThread')==joined['id']
                assert len(await page.evaluate('state.inbox'))==5
                await page.locator('#inboxAccount').select_option('b')
                assert await page.locator('#threadList [data-thread-id]').count()==1
                assert 'Other account same ID' in await page.locator('#threadList').inner_text()
                await page.locator('#simulateMessage').click()
                await page.locator('#importMessage').fill('Needs stable message ID')
                await page.locator('#importExternalThreadId').fill('stable')
                await page.locator('#confirmModal').click()
                assert await page.locator('#modalBackdrop').evaluate("e=>e.classList.contains('open')")
                assert len(await page.evaluate('state.inbox'))==5
    asyncio.run(exercise())


def test_ambiguous_import_keys_never_pick_first_thread():
    async def exercise():
        async with async_playwright() as runtime:
            async with inbox(runtime,rows=[thread(),thread('ambiguous')]) as (page,*_):
                await import_message(page,external='message-2',conversation='conversation-1')
                assert '多个会话' in await page.locator('#toast').inner_text()
                assert len(await page.evaluate('state.inbox'))==2
                await page.locator('#importExternalId').fill('new-message')
                await page.locator('#confirmModal').click()
                assert '多个本地会话' in await page.locator('#toast').inner_text()
                assert [len(row['messages']) for row in await page.evaluate('state.inbox')]==[2,2]
    asyncio.run(exercise())


def test_legacy_migration_never_rebinds_conflicting_or_ambiguous_accounts():
    async def exercise():
        rows=[thread('alias',account_id='b'),thread('platform',platform='YouTube'),thread('named',accountId='',account='Same display name'),
              thread('legacy',accountId='',account='Unique display'),thread('explicit-name',accountId='Unique display',account=''),
              thread('demo',owner='demo')]
        async with async_playwright() as runtime:
            async with inbox(runtime,rows=rows,accounts=[account('a'),account('b'),account('c',name='Unique display'),{**account('demo'),'status':'demo'}]) as (page,*_):
                for key in ['alias','platform','named','explicit-name','demo']:
                    await page.locator(f'[data-thread-id="{key}"]').click()
                    assert await page.locator('#draftReplyBtn').is_disabled(),key
                assert await page.evaluate("state.inbox.find(row=>row.id==='platform').platform")=='YouTube'
                await page.locator('[data-thread-id="legacy"]').click()
                assert await page.locator('#draftReplyBtn').is_enabled()
                assert await page.evaluate("state.inbox.find(row=>row.id==='legacy').accountId")=='c'
                await page.evaluate("state.accounts.push({...state.accounts.find(row=>row.id==='a')});currentThread='alias';renderInbox()")
                assert await page.evaluate("resolveInboxAccountId({...state.inbox[0],account_id:'a'})")==''
    asyncio.run(exercise())


def test_import_synchronizes_before_generation_and_updates_acknowledged_state_object():
    async def exercise():
        async with async_playwright() as runtime:
            async with inbox(runtime,rows=[]) as (page,events,*_):
                await import_message(page,external='fresh',conversation='fresh-conversation')
                await page.locator('#draftReplyBtn').click()
                await page.wait_for_function("state.inbox[0].reply==='Synthetic generated reply'")
                generation=next(i for i,event in enumerate(events) if event[0]=='generate')
                assert any(event[0]=='save' and event[1]['inbox'] and event[1]['inbox'][0]['external_id']=='fresh' for event in events[:generation])
                assert events[generation][1]=={'thread_id':await page.evaluate('currentThread'),'account_id':'a'}
                assert await page.locator('#replyText').input_value()=='Synthetic generated reply'
                assert len(await page.evaluate('state.inbox[0].messages'))==1
    asyncio.run(exercise())


@pytest.mark.parametrize('change',['new_message','handoff','account','manual_edit','knowledge'])
def test_late_generation_never_overwrites_changed_thread_or_editor(change):
    async def exercise():
        async with async_playwright() as runtime:
            async with inbox(runtime,hold=True) as (page,events,entered,release,_):
                await page.locator('[data-thread-id="thread-a"]').click()
                await page.locator('#draftReplyBtn').click();await asyncio.wait_for(entered.wait(),5)
                assert await page.locator('#draftReplyBtn').is_disabled()
                await page.locator('#draftReplyBtn').dispatch_event('click')
                if change=='new_message':await page.evaluate("state.inbox[0].message='Newer question';state.inbox[0].external_id='message-3';state.inbox[0].messages.push({role:'user',content:'Newer question'});save();renderInbox()")
                elif change=='handoff':await page.evaluate("state.inbox[0].status='human_owned';save();renderInbox()")
                elif change=='account':await page.evaluate("state.inbox[0].accountId='b';state.inbox[0].account='b';save();renderInbox()")
                elif change=='manual_edit':await page.locator('#replyText').fill('Operator editing during generation')
                else:await page.evaluate("state.settings.supportKnowledge={a:'New account knowledge'};save()")
                release.set();await page.wait_for_function("!inboxReplyRequests.has('thread-a')")
                assert await page.evaluate("state.inbox.find(row=>row.id==='thread-a').reply")==''
                assert sum(event[0]=='generate' for event in events)==1
                if change=='manual_edit':assert await page.locator('#replyText').input_value()=='Operator editing during generation'
                if change=='handoff':assert await page.evaluate('state.inbox[0].status')=='human_owned'
    asyncio.run(exercise())


def test_background_generation_preserves_other_accounts_unsaved_editor():
    async def exercise():
        async with async_playwright() as runtime:
            async with inbox(runtime,hold=True) as (page,_,entered,release,_):
                await page.locator('[data-thread-id="thread-a"]').click()
                await page.locator('#draftReplyBtn').click();await asyncio.wait_for(entered.wait(),5)
                await page.locator('[data-thread-id="thread-b"]').click()
                await page.locator('#replyText').fill('Other account unsaved draft')
                release.set();await page.wait_for_function("!inboxReplyRequests.has('thread-a')")
                assert await page.locator('#replyText').input_value()=='Other account unsaved draft'
                assert await page.evaluate('currentThread')=='thread-b'
                assert await page.evaluate("state.inbox.find(row=>row.id==='thread-a').reply")=='Synthetic generated reply'
                assert await page.evaluate("state.inbox.find(row=>row.id==='thread-b').reply")==''
    asyncio.run(exercise())


def test_background_generation_preserves_other_threads_takeover_form():
    async def exercise():
        async with async_playwright() as runtime:
            async with inbox(runtime,rows=[thread(),thread('thread-b','b',status='escalated')],hold=True) as (page,_,entered,release,_):
                await page.locator('[data-thread-id="thread-a"]').click()
                await page.locator('#draftReplyBtn').click();await asyncio.wait_for(entered.wait(),5)
                await page.locator('[data-thread-id="thread-b"]').click()
                await page.locator('[data-support-owner]').fill('Synthetic operator')
                await page.locator('[data-support-note]').fill('Unsaved investigation note')
                release.set();await page.wait_for_function("!inboxReplyRequests.has('thread-a')")
                assert await page.locator('[data-support-owner]').input_value()=='Synthetic operator'
                assert await page.locator('[data-support-note]').input_value()=='Unsaved investigation note'
                assert await page.evaluate("state.inbox.find(row=>row.id==='thread-a').reply")=='Synthetic generated reply'
    asyncio.run(exercise())


@pytest.mark.parametrize('failure',['save','wrong_account','wrong_thread'])
def test_failed_sync_or_wrong_response_context_cannot_change_thread(failure):
    async def exercise():
        context={'account_id':'b' if failure=='wrong_account' else 'a','thread_id':'other' if failure=='wrong_thread' else 'thread-a'}
        async with async_playwright() as runtime:
            async with inbox(runtime,fail_save=failure=='save',response_context=context) as (page,events,*_):
                await page.locator('[data-thread-id="thread-a"]').click()
                if failure=='save':await page.evaluate("state.inbox[0].time='pending';save()")
                await page.locator('#draftReplyBtn').click()
                await page.wait_for_function("!inboxReplyRequests.has('thread-a')")
                assert await page.evaluate('state.inbox[0].reply')==''
                assert await page.evaluate('state.inbox[0].status')=='open'
                assert sum(event[0]=='generate' for event in events)==(0 if failure=='save' else 1)
    asyncio.run(exercise())


def test_only_confirmed_sent_reply_enters_history_and_new_message_keeps_order():
    async def exercise():
        async with async_playwright() as runtime:
            async with inbox(runtime,rows=[thread()]) as (page,*_):
                await page.locator('#replyText').fill('Operator draft')
                await page.locator('#saveReplyBtn').click()
                assert len(await page.evaluate('state.inbox[0].messages'))==2
                page.once('dialog',lambda dialog:dialog.dismiss())
                await page.locator('#markReplySentBtn').click()
                assert len(await page.evaluate('state.inbox[0].messages'))==2
                page.once('dialog',lambda dialog:dialog.accept())
                await page.locator('#markReplySentBtn').click()
                assert await page.evaluate('state.inbox[0].messages[2].source')=='operator_confirmed_send'
                assert await page.evaluate('state.inbox[0].status')=='done'
                assert '已由你确认发送' in await page.locator('#conversationBody .bubble.out small').inner_text()
                await import_message(page,external='message-3',conversation='conversation-1',message='New owned followup')
                row=await page.evaluate('state.inbox[0]')
                assert [event['role'] for event in row['messages']]==['user','user','assistant','user']
                assert row['reply']=='' and row['status']=='open' and row['resolutionHistory'][0]['status']=='done'
                assert '已由你确认发送' in await page.locator('#conversationBody .bubble.out small').inner_text()
                assert '回复草稿' not in await page.locator('#conversationBody .bubble.out small').inner_text()
                screenshots=ROOT/'.local/quality-pilot/browser-s03-ui';screenshots.mkdir(parents=True,exist_ok=True)
                await page.screenshot(path=str(screenshots/'timeline-desktop.png'),full_page=True)
                await page.set_viewport_size({'width':390,'height':844})
                assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                await page.screenshot(path=str(screenshots/'timeline-mobile.png'),full_page=True)
    asyncio.run(exercise())


def test_browser_reply_result_requires_matching_account_thread_and_current_message():
    async def exercise():
        async with async_playwright() as runtime:
            a=thread('xhs-a','fixture-xhs',platform='小红书',reply='Owned reply')
            b=thread('xhs-b','other-xhs',platform='小红书',reply='Other reply')
            async with inbox(runtime,rows=[b,a],accounts=[account('fixture-xhs','小红书'),account('other-xhs','小红书')]) as (page,*_):
                payload={'thread_id':'xhs-a','account_id':'fixture-xhs','message_id':'message-2','reply':'Owned reply'}
                assert await page.evaluate("p=>inboxThreadForBrowserReply('fixture-xhs',p)?.id",payload)=='xhs-a'
                for field,value in [('account_id','other-xhs'),('thread_id','xhs-b'),('message_id','old'),('reply','Old draft')]:
                    assert await page.evaluate("p=>inboxThreadForBrowserReply('fixture-xhs',p)",{**payload,field:value}) is None
                await page.evaluate("state.inbox.find(row=>row.id==='xhs-a').status='human_owned'")
                assert await page.evaluate("p=>inboxThreadForBrowserReply('fixture-xhs',p)",payload) is None
    asyncio.run(exercise())


@pytest.mark.parametrize('job_status',['reply_ready','reply_submitted'])
@pytest.mark.parametrize('stale',[False,True])
def test_intercepted_browser_job_result_never_updates_same_id_on_other_account(job_status,stale):
    async def exercise():
        async with async_playwright() as runtime:
            a=thread('xhs-a','fixture-xhs',platform='小红书',reply='Owned reply')
            b=thread('xhs-b','other-xhs',platform='小红书',reply='Other reply')
            async with inbox(runtime,rows=[b,a],accounts=[account('fixture-xhs','小红书'),account('other-xhs','小红书')],hold=True,browser_job_status=job_status) as (page,_,entered,release,_):
                payload={'thread_id':'xhs-a','account_id':'fixture-xhs','message_id':'message-2','reply':'Owned reply'}
                # All browser endpoints are synthetic. This checks handling of an observed result, not sending eligibility.
                task=asyncio.create_task(page.evaluate("p=>openXhsBrowser('inbox',p,'fixture-xhs',false)",payload))
                await asyncio.wait_for(entered.wait(),5)
                if stale:await page.evaluate("state.inbox.find(row=>row.id==='xhs-a').external_id='new-message'")
                release.set();await task
                rows={row['id']:row for row in await page.evaluate('state.inbox')}
                assert rows['xhs-b']['status']=='open' and rows['xhs-b']['reply']=='Other reply'
                assert rows['xhs-a']['reply']=='Owned reply'
                assert rows['xhs-a']['status']==('open' if stale else 'sent_unverified' if job_status=='reply_submitted' else 'reply_ready')
                assert all(event['role']=='user' for event in rows['xhs-a']['messages'])
    asyncio.run(exercise())
