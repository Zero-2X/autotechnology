from datetime import datetime, timezone
from modules.operations.content_queue import ContentQueue, fingerprint, review_content
from modules.operations.policy import OperationsPolicyStore
import pytest


def draft():
    return {'id':'c1','status':'review','title':'Example','variants':[{'platform':'X','body':'A specific observation'}]}


def test_auto_assignment_obeys_limits_and_manual_choice(tmp_path):
    policy=OperationsPolicyStore(tmp_path/'policy.json')
    policy.replace({'default_limits':{'daily_publish':1,'weekly_publish':5}})
    queue=ContentQueue(tmp_path/'queue.db');content=draft()
    state={'accounts':[{'id':'a','platform':'X','status':'connected'},{'id':'b','platform':'X','status':'connected'}],
        'contents':[content,{'id':'old','status':'published','accountId':'a','publishedAt':datetime.now(timezone.utc).isoformat()}]}
    queue.add(content,'X')
    account,reasons=queue.select_account(queue.rows()[0],state,policy)
    assert account['id']=='b' and not reasons
    queue.add(content,'X','a')
    account,reasons=queue.select_account(queue.rows()[0],state,policy)
    assert account is None and reasons


def test_claim_is_durable_and_counts_without_console_write(tmp_path):
    queue=ContentQueue(tmp_path/'queue.db');content=draft();jid=queue.add(content,'X')
    assert queue.claim(jid,'a') and not queue.claim(jid,'b')
    with pytest.raises(ValueError):queue.add(content,'X','b')
    with pytest.raises(ValueError):queue.cancel(jid)
    state={'contents':[content]};merged=queue.overlay(state)
    assert merged['contents'][0]['deliveries']['X']['accountId']=='a'
    assert 'deliveries' not in content
    assert fingerprint(content)==fingerprint(merged['contents'][0])
    content['variants'][0]['body']='changed'
    assert fingerprint(content)!=queue.rows()[0]['fingerprint']


def test_exception_review_does_not_treat_no_source_as_approved():
    from modules.content_studio.service import check_saved_content_quality
    assert review_content(draft(),'X','exceptions',quality_check=check_saved_content_quality)
    content=draft();content['approval']={'reviewedAt':'today','platforms':['X'],**{k:True for k in ['facts_checked','style_checked','rights_checked','media_checked']}}
    assert review_content(content,'X','manual')==[]
    assert review_content(content,'YouTube','manual')


def test_exception_review_without_quality_port_requires_manual_review():
    assert review_content(draft(),'X','exceptions') == ['内容质量检查尚未配置，等待人工复核']
