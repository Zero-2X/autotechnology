"""Real console writes and retained one-time claims; no real browser launch."""
from copy import deepcopy
import json
import sqlite3

import pytest

import apps.api.main as api
from modules.operations import OperationsPolicyStore
from modules.support.automatic_reply_store import AutomaticReplyStore
from test_support_knowledge_evidence import support_case  # noqa: F401
from tests.unit.support.test_handoff import state,resolution,append


def prepared(support_case,monkeypatch,status='sent_unverified'):
    case=support_case();initial=state(status);initial['accounts']=[{**case['state']['accounts'][0],'id':'a','platform':'小红书'}]
    initial['settings']={**case['state']['settings'],'supportKnowledgeCore':{'a':case['binding']},'supportKnowledge':{'a':'Operator hand note'}}
    row=initial['inbox'][0];row['message']='Jev 的输出受什么约束？';row['messages'][0]['content']=row['message']
    case['path'].write_text(json.dumps({'state':initial,'revision':'initial'}),encoding='utf-8');case['client'].app.state.operations_policy=OperationsPolicyStore(case['path'].with_name('isolated-policy.json'))
    store=AutomaticReplyStore(case['path'].with_name('automatic-reply-authorizations.sqlite3'))
    auth=store.issue(account_id='a',thread_id='t',message_id='m1',reply=row['reply'],context={'account_id':'a','knowledge_core_id':case['binding']['core_id'],'knowledge_core_version_id':case['binding']['version_id']},evidence=[{'id':case['evidence_id']}])
    assert store.claim(auth,account_id='a',thread_id='t',message_id='m1',reply=row['reply'],daily_limit=5,interval_seconds=120,timezone_name='Asia/Shanghai')[0]
    assert store.attach_job(auth,'job-1') and store.begin_send(auth,'job-1')
    row['replyAuthorizationId']=auth;case['path'].write_text(json.dumps({'state':initial,'revision':'initial'}),encoding='utf-8')
    case.update(state=initial,store=store,auth=auth)
    monkeypatch.setattr(api,'launch_operator_session',lambda *_,**__:pytest.fail('handoff must never launch a browser'))
    return case


def get(case):return case['client'].get('/internal/console/state').json()['data']


def put(case,state,revision):return case['client'].put('/internal/console/state',json={'state':state,'expected_revision':revision})


def claims(case):
    with sqlite3.connect(case['store'].path) as db:return db.execute('SELECT authorization_id,status,job_id FROM reply_attempts').fetchall()


@pytest.mark.parametrize('result',['sent','not_sent'])
def test_verification_persists_actor_once_and_keeps_claim_unretryable(support_case,monkeypatch,result):
    case=prepared(support_case,monkeypatch);original_claim=claims(case);snapshot=get(case);proposed=deepcopy(snapshot['state']);resolution(proposed['inbox'][0],result)
    proposed['inbox'][0]['sendVerification']['recorded_by']='forged-actor'
    response=put(case,proposed,snapshot['revision']);assert response.status_code==200,response.text
    record=get(case);row=record['state']['inbox'][0]
    assert row['sendVerification']['recorded_by']=='local-development' and row['sendVerification']['verified_at']!='1900-01-01T00:00:00Z'
    assert row['status']==('verified' if result=='sent' else 'human_owned')
    assert len(row['messages'])==(2 if result=='sent' else 1) and claims(case)==original_claim
    assert not case['store'].release_pre_click(case['auth'],job_id='job-1')
    assert put(case,proposed,snapshot['revision']).status_code==409
    assert put(case,proposed,record['revision']).status_code==200
    assert len(get(case)['state']['inbox'][0]['messages'])==(2 if result=='sent' else 1)
    assert claims(case)==original_claim


@pytest.mark.parametrize('change',['edit_reply','drop','clone','reopen','bad_note','unknown_result','wrong_message','rewrite_history'])
def test_snapshot_cannot_bypass_handoff_or_invent_verification(support_case,monkeypatch,change):
    case=prepared(support_case,monkeypatch);snapshot=get(case);proposed=deepcopy(snapshot['state']);row=proposed['inbox'][0]
    if change=='edit_reply':row['reply']='Changed after dispatch'
    elif change=='drop':proposed['inbox']=[]
    elif change=='clone':proposed['inbox'].append({**deepcopy(row),'id':'clone','status':'open'})
    elif change=='reopen':row['status']='open'
    elif change=='rewrite_history':row['messages'][0]['content']='Rewritten original question'
    else:
        resolution(row)
        if change=='bad_note':row['sendVerification']['note']='tiny'
        elif change=='unknown_result':row['sendVerification']['result']='unknown'
        elif change=='wrong_message':row['sendVerification']['message_id']='other'
    original=case['path'].read_bytes();original_claim=claims(case)
    response=put(case,proposed,snapshot['revision']);assert response.status_code==400,response.text
    assert response.json()['detail']['code']=='SUPPORT_STATE_TRANSITION_INVALID'
    assert case['path'].read_bytes()==original and claims(case)==original_claim


@pytest.mark.parametrize('status',['escalated','human_owned'])
def test_server_generation_gate_stays_closed_and_plain_risk_change_cannot_reopen(support_case,monkeypatch,status):
    case=prepared(support_case,monkeypatch,status);snapshot=get(case);proposed=deepcopy(snapshot['state']);proposed['inbox'][0].update(status='open',risk='low')
    assert put(case,proposed,snapshot['revision']).status_code==400
    monkeypatch.setattr(api,'generate_structured',lambda **_:pytest.fail('closed handoff reached the model'))
    result=case['client'].post('/internal/support/replies:generate',json={'thread_id':'t','account_id':'a'}).json()['data']
    assert result['requires_human'] and result['reply'] is None and result['human_review_reason']=='SUPPORT_THREAD_HANDOFF_REQUIRED'


def test_takeover_review_then_new_message_reopens_only_new_round_and_retains_old_claim(support_case,monkeypatch):
    case=prepared(support_case,monkeypatch,'escalated');snapshot=get(case);proposed=deepcopy(snapshot['state'])
    proposed['inbox'][0].update(status='human_owned',humanHandoff={'owner':'Operator','note':'Checked original complaint','accepted_at':'1900-01-01T00:00:00Z'})
    response=put(case,proposed,snapshot['revision']);assert response.status_code==200,response.text
    snapshot=get(case);row=snapshot['state']['inbox'][0];assert row['humanHandoff']['recorded_by']=='local-development'
    proposed=deepcopy(snapshot['state']);append(proposed['inbox'][0],message='Jev 的输出受什么约束？',external_id='m2');proposed['inbox'][0]['status']='open'
    assert put(case,proposed,snapshot['revision']).status_code==400
    proposed['inbox'][0]['resolutionHistory']=[{'reopen_review':{'owner':'Reviewer','note':'New message reviewed for new round'}}]
    response=put(case,proposed,snapshot['revision']);assert response.status_code==200,response.text
    saved=get(case)['state']['inbox'][0]
    assert saved['external_id']=='m2' and saved['replyAuthorizationId']=='' and 'humanHandoff' not in saved and 'sendJobId' not in saved
    assert saved['resolutionHistory'][0]['send_job_id']=='job-1' and saved['resolutionHistory'][0]['reopen_review']['recorded_by']=='local-development'
    monkeypatch.setattr(api,'generate_structured',lambda **_:{'reply':'Jev 的输出按预先定义的类型约束返回。','requires_human':False,'evidence_refs':[case['evidence_id']]})
    result=case['client'].post('/internal/support/replies:generate',json={'thread_id':'t','account_id':'a'}).json()['data']
    assert result['reply'] and result.get('reply_authorization_id') and result['reply_authorization_id']!=case['auth']
    assert claims(case)==[(case['auth'],'outcome_unknown','job-1')]


def test_not_sent_then_manual_confirmation_keeps_claim_and_original_attempt_record(support_case,monkeypatch):
    case=prepared(support_case,monkeypatch);snapshot=get(case);proposed=deepcopy(snapshot['state']);resolution(proposed['inbox'][0],'not_sent')
    response=put(case,proposed,snapshot['revision']);assert response.status_code==200,response.text
    snapshot=get(case);proposed=deepcopy(snapshot['state']);row=proposed['inbox'][0];row.update(reply='Actual separate manual reply',status='done')
    row['messages'].append({'role':'assistant','content':row['reply'],'source':'operator_confirmed_send'})
    response=put(case,proposed,snapshot['revision']);assert response.status_code==200,response.text
    saved=get(case)['state']['inbox'][0]
    assert saved['sendVerification']['result']=='not_sent' and saved['sendVerification']['reply']=='Dispatched reply'
    assert saved['manualSendConfirmation']['reply']=='Actual separate manual reply' and saved['manualSendConfirmation']['recorded_by']=='local-development'
    assert claims(case)==[(case['auth'],'outcome_unknown','job-1')]
