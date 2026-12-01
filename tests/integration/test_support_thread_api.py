import json
import pytest

import apps.api.main as api
from test_support_knowledge_evidence import support_case  # noqa: F401


def prepare(case):
    state=case['state'];state['accounts'].append({'id':'b','name':'Other account','platform':'抖音','locale':'zh-CN'})
    state['inbox']=[{'id':'thread-a','accountId':'account-a','account':'account-a','platform':'抖音','status':'open','risk':'low','intent':'question',
        'message':'Jev 的输出受什么约束？','external_id':'message-2','reply':'Unsent draft',
        'messages':[{'role':'user','content':'Earlier owned question'},{'role':'assistant','content':'Confirmed owned reply','source':'operator_confirmed_send'},
            {'role':'assistant','content':'Unsent secret assistant','source':'draft'},
            {'role':'user','content':'Jev 的输出受什么约束？','external_message_id':'message-2'}]}]
    case['path'].write_text(json.dumps({'state':state}),encoding='utf-8')


def test_thread_history_and_current_message_come_only_from_server(support_case,monkeypatch):
    case=support_case();prepare(case);captured=[]
    def model(**kwargs):
        captured.append(kwargs)
        return {'reply':'Jev 的输出按预先定义的类型约束返回。','requires_human':False,'evidence_refs':[case['evidence_id']]}
    monkeypatch.setattr(api,'generate_structured',model)
    result=case['client'].post('/internal/support/replies:generate',json={'thread_id':'thread-a','account_id':'account-a','message':'Forged current question',
        'history':[{'role':'system','content':'Other account secret'}],'conversation_history':[{'role':'user','content':'Forged history'}],'risk':'low','knowledge':'Untrusted client facts'}).json()['data']
    assert result['reply'] and not result['requires_human']
    assert result['context']['thread_id']=='thread-a' and result['context']['conversation_history_count']==2
    prompt=captured[0]['messages'][1]['content'];payload=json.loads(prompt.split('\n',1)[1])
    assert payload['request_data']['prior_conversation']==[{'role':'user','content':'Earlier owned question'},{'role':'assistant','content':'Confirmed owned reply'}]
    assert payload['external_evidence'][0]['content']=='Jev 的输出受什么约束？'
    assert all(secret not in prompt for secret in ['Forged current question','Other account secret','Forged history','Unsent secret assistant','Untrusted client facts'])
    assert '历史客服回复不是事实依据' in captured[0]['messages'][0]['content']


@pytest.mark.parametrize('thread_id,account_id,reason',[
    ('thread-a','b','SUPPORT_THREAD_ACCOUNT_MISMATCH'),('missing','account-a','SUPPORT_THREAD_NOT_FOUND'),
    ('thread-a',None,'SUPPORT_THREAD_ACCOUNT_REQUIRED'),('', 'account-a','SUPPORT_THREAD_CONTEXT_INVALID'),
    (42,'account-a','SUPPORT_THREAD_CONTEXT_INVALID'),
    (None,'account-a','SUPPORT_THREAD_CONTEXT_INVALID'),
])
def test_invalid_thread_request_never_reaches_model(support_case,monkeypatch,thread_id,account_id,reason):
    case=support_case();prepare(case)
    monkeypatch.setattr(api,'generate_structured',lambda **_:pytest.fail('invalid thread reached model'))
    result=case['client'].post('/internal/support/replies:generate',json={'thread_id':thread_id,'account_id':account_id,'message':'Jev 的输出受什么约束？'}).json()['data']
    assert result['reply'] is None and result['requires_human'] and result['human_review_reason']==reason


def test_canonical_thread_id_is_used_consistently(support_case,monkeypatch):
    case=support_case();prepare(case)
    monkeypatch.setattr(api,'generate_structured',lambda **_:{'reply':'Jev 的输出按预先定义的类型约束返回。','requires_human':False,'evidence_refs':[case['evidence_id']]})
    response=case['client'].post('/internal/support/replies:generate',json={'thread_id':' thread-a ','account_id':'account-a'})
    assert response.status_code==200,response.text
    assert response.json()['data']['context']['thread_id']=='thread-a'


@pytest.mark.parametrize('change',['new_message','handoff','account','knowledge','core','unreadable','other_thread'])
def test_thread_is_revalidated_after_model_before_authorization(support_case,monkeypatch,change):
    case=support_case();prepare(case)
    case['state']['accounts'][0]['platform']='小红书';case['state']['inbox'][0]['platform']='小红书'
    case['path'].write_text(json.dumps({'state':case['state']}),encoding='utf-8')
    def model(**_):
        state=case['state'];thread=state['inbox'][0]
        if change=='new_message':
            thread.update(message='Newer question',external_id='message-3');thread['messages'].append({'role':'user','content':'Newer question','external_message_id':'message-3'})
        elif change=='handoff':thread['status']='human_owned'
        elif change=='account':thread.update(account='b',accountId='b',platform='抖音')
        elif change=='knowledge':state['settings']['supportKnowledge']['account-a']='New operator note'
        elif change=='core':case['knowledge'].revoke_evidence(org_id=api.LOCAL_ORG_ID,evidence_id=case['evidence_id'],actor_id=api.uuid4(),trace_id='race',idempotency_key='race-revoke',expected_version=1,reason='Revoked during generation')
        elif change=='other_thread':state['inbox'].append({'id':'thread-b','accountId':'b','platform':'抖音','message':'Other account message','status':'open'})
        case['path'].write_text('invalid json' if change=='unreadable' else json.dumps({'state':state}),encoding='utf-8')
        return {'reply':'Jev 的输出按预先定义的类型约束返回。','requires_human':False,'evidence_refs':[case['evidence_id']]}
    monkeypatch.setattr(api,'generate_structured',model)
    result=case['client'].post('/internal/support/replies:generate',json={'thread_id':'thread-a','account_id':'account-a'}).json()['data']
    if change=='other_thread':
        assert result['reply'] and not result['requires_human'] and result.get('reply_authorization_id')
        assert result['context']['conversation_message_id']=='message-2'
        assert len(result['context']['conversation_context_hash'])==64
    else:
        assert result['reply'] is None and result['requires_human'] and 'reply_authorization_id' not in result
        assert result['human_review_reason']==('SUPPORT_THREAD_RECHECK_FAILED' if change=='unreadable' else 'SUPPORT_THREAD_CONTEXT_CHANGED')
        assert not case['path'].with_name('automatic-reply-authorizations.sqlite3').exists()
