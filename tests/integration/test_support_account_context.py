import json
from fastapi.testclient import TestClient
import pytest
import apps.api.main as api
from modules.support.context import resolve_support_context,support_context_matches


def state():
    return {'accounts':[{'id':'a','platform':'抖音','name':'同名账号'},{'id':'b','platform':'抖音','name':'同名账号'}],
        'settings':{'supportKnowledge':{'a':'问：怎么开始？\n答：先挑一小类已经处理过的工单试跑。','b':'问：怎么开始？\n答：先确定你要解释的一个问题。'},'supportTone':{'a':'friendly','b':'professional'}}}


def test_exact_saved_faq_bypasses_model_and_ignores_cross_account_overrides(tmp_path,monkeypatch):
    path=tmp_path/'state.json';path.write_text(json.dumps({'state':state()}),encoding='utf-8')
    monkeypatch.setattr(api,'CONSOLE_STATE_PATH',path)
    monkeypatch.setattr(api,'generate_structured',lambda **kwargs:pytest.fail('exact FAQ called an external model'))
    client=TestClient(api.create_app())
    result=client.post('/internal/support/replies:generate',json={'account_id':'a','message':'怎么开始?','knowledge':state()['settings']['supportKnowledge']['b'],'tone':'professional'}).json()['data']
    assert result['reply']=='先挑一小类已经处理过的工单试跑。'
    assert result['source']=='operator-faq' and result['requires_human'] is True
    assert result['context']['account_id']=='a' and result['context']['tone']=='friendly'
    other=client.post('/internal/support/replies:generate',json={'account_id':'b','message':'怎么开始？'}).json()['data']
    assert other['reply']=='先确定你要解释的一个问题。'
    assert client.post('/internal/support/replies:generate',json={'account_id':'missing','message':'怎么开始？'}).status_code==400


def test_unsafe_or_conflicting_faq_is_not_rephrased_or_sent(monkeypatch):
    monkeypatch.setattr(api,'generate_structured',lambda **kwargs:pytest.fail('unsafe FAQ called a model'))
    client=TestClient(api.create_app())
    for knowledge,code in [('问：准吗？\n答：保证每次判断绝对正确。','unsupported_promise'),
                           ('问：准吗？\n答：需要测试。\n问：准吗？\n答：不需要测试。','conflicting_faq_answers')]:
        result=client.post('/internal/support/replies:generate',json={'message':'准吗？','knowledge':knowledge}).json()['data']
        assert result['reply'] is None and result['requires_human'] is True and code in result['quality_issues']


def test_knowledge_and_tone_change_invalidate_a_prepared_product_reply():
    saved=state();context=resolve_support_context(saved,'a');result={'context':{k:context[k] for k in ('account_id','knowledge_hash','tone')}}
    assert not support_context_matches({'source':'model'},saved,'a')
    assert support_context_matches({'source':'local-template'},saved,'a')
    assert support_context_matches(result,saved,'a')
    assert not support_context_matches(result,saved,'b')
    saved['settings']['supportTone']['a']='professional'
    assert not support_context_matches(result,saved,'a')
    saved['settings']['supportTone']['a']='friendly';saved['settings']['supportKnowledge']['a']+='新事实'
    assert not support_context_matches(result,saved,'a')
