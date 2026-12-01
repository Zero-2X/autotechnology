"""Real state/Core/SQLite gates; browser launch is always replaced by a recorder."""
from concurrent.futures import ThreadPoolExecutor
import json
import sqlite3
from uuid import uuid4

import pytest

import apps.api.main as api
from modules.operations import OperationsPolicyStore
from modules.support.automatic_reply_store import AutomaticReplyStore
from test_support_knowledge_evidence import support_case  # noqa: F401


PATH='/internal/xhs/accounts/account-a/browser:open'


def save(case):case['path'].write_text(json.dumps({'state':case['state']}),encoding='utf-8')


def ready(support_case,monkeypatch):
    monkeypatch.setenv('XHS_ALLOW_EXPERIMENTAL_REPLY','true')
    case=support_case();state=case['state'];state['accounts'][0]['platform']='小红书'
    state['inbox']=[{'id':'thread-a','accountId':'account-a','account':'account-a','platform':'小红书','risk':'low','intent':'question','status':'open',
        'message':'Jev 的输出受什么约束？','external_id':'msg-1','reply':'','messages':[{'role':'user','content':'Jev 的输出受什么约束？','external_message_id':'msg-1'}]}]
    save(case)
    monkeypatch.setattr(api,'generate_structured',lambda **_:{'reply':'Jev 的输出按预先定义的类型约束返回。','requires_human':False,'evidence_refs':[case['evidence_id']]})
    generated=case['client'].post('/internal/support/replies:generate',json={'thread_id':'thread-a','account_id':'account-a'}).json()['data']
    assert generated.get('reply_authorization_id'),generated
    thread=state['inbox'][0];thread.update(reply=generated['reply'],replyAuthorizationId=generated['reply_authorization_id']);save(case)
    policy=OperationsPolicyStore(case['path'].with_name('synthetic-policy.json'));case['client'].app.state.operations_policy=policy
    policy.replace({**policy.get(),'allow_browser_reply':True,'reply_controls':{'accounts':{'account-a':{'enabled':True}},'daily_reply':5,'min_reply_interval_seconds':120}})
    case.update(policy=policy,launches=[],authorization=generated['reply_authorization_id'],thread=thread)
    def launch(account_key,**kwargs):
        case['launches'].append((account_key,kwargs))
        if kwargs.get('on_prepared'):kwargs['on_prepared']('synthetic-job')
        return {'job_id':'synthetic-job','status':'command_queued'}
    monkeypatch.setattr(api,'launch_operator_session',launch)
    case['command']={'target':'inbox','content':{'thread_id':'thread-a','account_id':'account-a','message_id':'msg-1','message':thread['message'],
        'reply':thread['reply'],'reply_authorization_id':case['authorization'],'risk':'low','send':True}}
    return case


def attempt(case):
    with sqlite3.connect(case['path'].with_name('automatic-reply-authorizations.sqlite3')) as db:
        db.row_factory=sqlite3.Row;row=db.execute('SELECT * FROM reply_attempts WHERE authorization_id=?',(case['authorization'],)).fetchone()
    return dict(row) if row else None


def test_changed_history_with_same_message_and_reply_cannot_reuse_authorization(support_case,monkeypatch):
    case=ready(support_case,monkeypatch)
    case['thread']['messages'].insert(0,{'role':'user','content':'Different earlier context'});save(case)
    response=case['client'].post(PATH,json=case['command'])
    assert response.status_code==409,response.text
    assert response.json()['detail']['code']=='XHS_REPLY_CONTEXT_CHANGED'
    assert not case['launches'] and attempt(case) is None


@pytest.mark.parametrize('change',[
    'global_off','account_off','emergency','disabled','login_required','verification_required','restricted','paused',
    'account','message_id','message','reply','authorization','risk','closed','duplicate','platform','knowledge','evidence','expired','environment'])
def test_invalid_authority_never_reaches_browser(support_case,monkeypatch,change):
    case=ready(support_case,monkeypatch);policy=case['policy'];state=case['state'];content=case['command']['content'];thread=case['thread']
    if change=='global_off':policy.replace({**policy.get(),'allow_browser_reply':False})
    elif change=='environment':monkeypatch.delenv('XHS_ALLOW_EXPERIMENTAL_REPLY')
    elif change=='account_off':policy.replace({**policy.get(),'reply_controls':{'accounts':{}}})
    elif change=='emergency':policy.update_stop(paused=True,reason='Synthetic stop')
    elif change=='disabled':policy.replace({**policy.get(),'accounts':{'account-a':{'enabled':False}}})
    elif change in {'login_required','verification_required','restricted','paused'}:policy.observe_health('account-a',change,reason='Synthetic blocked state')
    elif change in {'account','message_id','message','reply','authorization'}:
        field={'account':'account_id','authorization':'reply_authorization_id'}.get(change,change);content[field]='forged'
    elif change=='risk':thread['risk']='high'
    elif change=='closed':thread['status']='sent_unverified'
    elif change=='duplicate':state['accounts'].append(dict(state['accounts'][0]))
    elif change=='platform':thread['platform']='X'
    elif change=='knowledge':state['settings']['supportKnowledge']['account-a']='Different knowledge'
    elif change=='evidence':case['knowledge'].revoke_evidence(org_id=api.LOCAL_ORG_ID,evidence_id=case['evidence_id'],actor_id=uuid4(),trace_id='xhs-revoke',idempotency_key='xhs-revoke',expected_version=1,reason='Withdrawn')
    elif change=='expired':
        with sqlite3.connect(case['path'].with_name('automatic-reply-authorizations.sqlite3')) as db:db.execute("UPDATE reply_authorizations SET expires_at='2000-01-01T00:00:00+00:00'")
    save(case);response=case['client'].post(PATH,json=case['command'])
    assert response.status_code==409,(change,response.text)
    assert not case['launches'] and attempt(case) is None


def test_canonical_identity_and_server_risk_are_used_and_replay_launches_once(support_case,monkeypatch):
    case=ready(support_case,monkeypatch);case['command']['content'].update(thread_id=' thread-a ',risk='high')
    response=case['client'].post(PATH,json=case['command'])
    assert response.status_code==200,response.text
    assert len(case['launches'])==1 and case['launches'][0][1]['content']['risk']=='low'
    assert case['launches'][0][1]['content']['thread_id']=='thread-a'
    assert attempt(case)['job_id']=='synthetic-job'
    assert case['client'].post(PATH,json=case['command']).status_code==409
    assert len(case['launches'])==1


def test_concurrent_requests_launch_at_most_one_browser_job(support_case,monkeypatch):
    case=ready(support_case,monkeypatch)
    with ThreadPoolExecutor(max_workers=2) as pool:
        codes=list(pool.map(lambda _:case['client'].post(PATH,json=case['command']).status_code,range(2)))
    assert sorted(codes)==[200,409] and len(case['launches'])==1


def test_draft_generation_still_works_when_authorization_store_is_unavailable(support_case,monkeypatch):
    case=ready(support_case,monkeypatch)
    def failed(*_,**__):raise sqlite3.OperationalError('Synthetic authorization store outage')
    monkeypatch.setattr(api.AutomaticReplyStore,'issue',failed)
    response=case['client'].post('/internal/support/replies:generate',json={'thread_id':'thread-a','account_id':'account-a'})
    assert response.status_code==200,response.text
    result=response.json()['data'];assert result['reply'] and not result['requires_human'] and 'reply_authorization_id' not in result


@pytest.mark.parametrize('stage',['before_handoff','not_started','unknown_after_handoff','missing_job'])
def test_launch_failure_releases_only_proven_unstarted_attempt(support_case,monkeypatch,stage):
    case=ready(support_case,monkeypatch)
    def launch(*_,**kwargs):
        if stage!='before_handoff':kwargs['on_prepared']('synthetic-job')
        if stage=='missing_job':return {'status':'unknown'}
        raise OSError('Synthetic launch uncertainty')
    monkeypatch.setattr(api,'launch_operator_session',launch)
    monkeypatch.setattr(api,'read_launch_status',lambda job:{'job_id':job,**({'launch_not_started':True} if stage=='not_started' else {})})
    response=case['client'].post(PATH,json=case['command'])
    assert response.status_code==(200 if stage=='missing_job' else 400)
    if stage in {'before_handoff','not_started'}:
        assert attempt(case) is None
        assert AutomaticReplyStore(case['path'].with_name('automatic-reply-authorizations.sqlite3')).get_authorization(case['authorization'])['status']=='issued'
    else:
        assert attempt(case)['status']=='outcome_unknown' and attempt(case)['job_id']=='synthetic-job'
        payload=response.json()['detail']['details'] if stage!='missing_job' else response.json()['data']
        assert payload.get('requires_requery') and payload.get('job_id')=='synthetic-job',response.text
