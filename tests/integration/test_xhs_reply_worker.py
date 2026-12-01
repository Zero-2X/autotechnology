"""A real worker gate with temporary state/facts/claims and fake platform controls."""
import asyncio
import importlib.util
import json
from pathlib import Path
import shutil
import sqlite3
from uuid import uuid4

import pytest

from modules.operations import OperationsPolicyStore,LOCAL_ORG_ID
from modules.knowledge import KnowledgeService
from modules.support.automatic_reply_store import AutomaticReplyStore
from test_xhs_inbox_operator import Page
from test_xhs_reply_authorization import ready
from test_support_knowledge_evidence import support_case  # noqa: F401


ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('s04_xhs_worker',ROOT/'scripts/open-xhs-session.py')
worker=importlib.util.module_from_spec(spec);spec.loader.exec_module(worker)


def setup_worker(case,tmp_path):
    root=tmp_path/'isolated-worker';directory=root/'.local';directory.mkdir(parents=True)
    state_path=directory/'workflow-state.json';state_path.write_text(json.dumps({'state':case['state']}),encoding='utf-8')
    with sqlite3.connect(directory/'source-library.sqlite3') as destination:case['source']._connection.backup(destination)
    shutil.copyfile(case['path'].with_name('automatic-reply-authorizations.sqlite3'),directory/'automatic-reply-authorizations.sqlite3')
    policy=OperationsPolicyStore(directory/'operations-policy.json');config=case['policy'].get();config.pop('revision',None);policy.replace(config)
    job={**case['command']['content'],'account_key':'account-a','job_id':'worker-job','operations_policy_revision':policy.get()['revision']}
    path=directory/'xhs-jobs/worker-job/job.json';path.parent.mkdir(parents=True);path.write_text(json.dumps(job),encoding='utf-8')
    store=AutomaticReplyStore(directory/'automatic-reply-authorizations.sqlite3')
    assert store.claim(case['authorization'],account_id='account-a',thread_id='thread-a',message_id='msg-1',reply=job['reply'],daily_limit=5,interval_seconds=120,timezone_name='Asia/Shanghai')[0]
    assert store.attach_job(case['authorization'],'worker-job')
    return root,path,store,policy


def attempted(root):
    with sqlite3.connect(root/'.local/automatic-reply-authorizations.sqlite3') as db:
        row=db.execute('SELECT status,job_id FROM reply_attempts').fetchone()
    return row


@pytest.mark.parametrize('change',['none','message','reply','risk','handoff','knowledge','evidence','expired','policy','health','environment','risk_notice','state_missing','other_thread'])
def test_last_gate_rechecks_persisted_context_after_async_page_preparation(support_case,monkeypatch,tmp_path,change):
    case=ready(support_case,monkeypatch);root,path,store,policy=setup_worker(case,tmp_path);page=Page();diagnostics=[]
    async def current_url(_):return page.url
    async def no_sleep(_):return None
    async def notice(_):
        # This is the last asynchronous page diagnostic. Change durable data here,
        # after the API has issued/claimed the authorization and the input is filled.
        state=case['state'];thread=state['inbox'][0]
        if change=='message':thread['message']='Newer question';thread['messages'][-1]['content']='Newer question'
        elif change=='reply':thread['reply']='Operator edited reply'
        elif change=='risk':thread['risk']='high'
        elif change=='handoff':thread['status']='human_owned'
        elif change=='knowledge':state['settings']['supportKnowledge']['account-a']='New facts'
        elif change=='evidence':
            with sqlite3.connect(root/'.local/source-library.sqlite3') as db:
                KnowledgeService(connection=db).revoke_evidence(org_id=LOCAL_ORG_ID,evidence_id=case['evidence_id'],actor_id=uuid4(),
                    trace_id='queued-revoke',idempotency_key='queued-revoke',expected_version=1,reason='Withdrawn during page diagnostics')
        elif change=='expired':
            with sqlite3.connect(store.path) as db:db.execute("UPDATE reply_authorizations SET expires_at='2000-01-01T00:00:00+00:00'")
        elif change=='policy':policy.update_stop(paused=True,reason='Synthetic pause while preparing')
        elif change=='health':policy.observe_health('account-a','restricted',reason='Synthetic platform restriction')
        elif change=='environment':monkeypatch.delenv('XHS_ALLOW_EXPERIMENTAL_REPLY')
        elif change=='other_thread':state['inbox'].append({'id':'other','accountId':'other','message':'Unrelated question'})
        target=root/'.local/workflow-state.json'
        if change=='state_missing':target.unlink()
        else:target.write_text(json.dumps({'state':state}),encoding='utf-8')
        diagnostics.append('completed');return change=='risk_notice'
    monkeypatch.setattr(worker,'session_url',current_url);monkeypatch.setattr(worker,'platform_risk_notice',notice)
    monkeypatch.setattr('adapters.xiaohongshu.inbox.asyncio.sleep',no_sleep)
    status=asyncio.run(worker.handle_inbox(page,root,'account-a',str(path),'worker-job',current_page=True))
    expected=change in {'none','other_thread'}
    assert diagnostics==['completed'],change
    assert page.send_button.clicked is expected,(change,status)
    assert status==('reply_submitted' if expected else 'inbox_needs_operator')
    assert attempted(root)==(('outcome_unknown','worker-job') if expected else None)
    result=json.loads(path.with_name('result.json').read_text(encoding='utf-8'))
    if expected:assert result['requires_requery'] and result['sent'] is False


@pytest.mark.parametrize('error',[ValueError('Synthetic post-click value error'),RuntimeError('Synthetic click transport timeout')])
def test_exception_after_click_boundary_never_releases_or_retries(support_case,monkeypatch,tmp_path,error):
    case=ready(support_case,monkeypatch);root,path,store,_=setup_worker(case,tmp_path);page=Page()
    async def current_url(_):return page.url
    async def notice(_):return False
    async def bad_click():page.send_button.clicked=True;raise error
    page.send_button.click=bad_click
    monkeypatch.setattr(worker,'session_url',current_url);monkeypatch.setattr(worker,'platform_risk_notice',notice)
    status=asyncio.run(worker.handle_inbox(page,root,'account-a',str(path),'worker-job',current_page=True))
    assert page.send_button.clicked and status=='reply_submitted'
    assert attempted(root)==('outcome_unknown','worker-job')
    assert not store.release_pre_click(case['authorization'],job_id='worker-job')
    result=json.loads(path.with_name('result.json').read_text(encoding='utf-8'));assert result['outcome_unknown'] and result['requires_requery']
    # A replay reaches the gate but never invokes the uncertain click a second time.
    page.send_button.clicked=False
    asyncio.run(worker.handle_inbox(page,root,'account-a',str(path),'worker-job',current_page=True))
    assert not page.send_button.clicked and attempted(root)==('outcome_unknown','worker-job')
