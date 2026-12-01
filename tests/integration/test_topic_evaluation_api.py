from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, FormatChecker

from apps.api.main import create_app
from modules.iam.infrastructure.console_auth import ConsoleAuthStore
from modules.operations import OperationsPolicyStore
from modules.topic import TopicOpportunityService, TopicSignalImportService


SCORES={'demand':80,'relevance':90,'evidence_availability':70,'differentiation':60,
        'timeliness':50,'cost':20,'risk':10}


def material(title):
    return {'title':title,'author':'Synthetic Author','language':'en-US','topics':['systems'],
        'source_url':'https://fixture.test/'+title.replace(' ','-'),'excerpt':'Synthetic source excerpt stays in C01.',
        'terms_excerpt':'Synthetic permission scope for isolated testing.','method':'manual',
        'collection_basis':'owned','collection_note':'Synthetic source fixture.'}


@pytest.fixture
def setup(tmp_path,monkeypatch):
    monkeypatch.setenv('WORKFLOW_MODE','production')
    monkeypatch.setattr('apps.api.main.PROJECT_ROOT',tmp_path)
    state_path=tmp_path/'.local/workflow-state.json';state_path.parent.mkdir()
    monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH',state_path)
    policy=OperationsPolicyStore(tmp_path/'.local/policy.json');policy.update_stop(paused=True)
    auth=ConsoleAuthStore(tmp_path/'.local/auth.sqlite3');password='synthetic evaluation password'
    for role in ('owner','editor','reviewer','viewer'):auth.create_user(role,password,[role])
    app=create_app(operations_policy_store=policy,console_auth_store=auth)
    clients=[]
    def client(role):
        value=TestClient(app);clients.append(value)
        session=value.post('/internal/auth/login',json={'username':role,'password':password}).json()['data']
        value.headers.update({'X-CSRF-Token':session['csrf_token'],'Idempotency-Key':str(uuid4()),
            'X-Actor-Id':str(uuid4()),'X-Org-Id':str(uuid4())})
        return value
    yield app,client,tmp_path
    for value in clients:value.close()
    if app.state.content_source_library is not None:app.state.content_source_library.close()


def post(client,path,payload,*,key=None,extra=None):
    return client.post(path,json=payload,headers={'Idempotency-Key':key or str(uuid4()),**(extra or {})})


def add_verified_candidate(editor,reviewer,title,topic):
    captured=post(editor,'/internal/content/sources',material(title)).json()['data']
    snapshot=captured['snapshot']['id'];base=f'/internal/content/sources/snapshots/{snapshot}'
    assert post(editor,base+':quarantine',{'expected_revision':0,'reason':'Synthetic review'}).status_code==200
    assert post(reviewer,base+':mark_usable',{'expected_revision':1,'reason':'Synthetic review complete'}).status_code==200
    rights=post(editor,base+'/rights',{'rights_holder':'Synthetic Author','license_ref':'https://fixture.test/license',
        'permitted_regions':['GLOBAL'],'permitted_locales':['en-US','zh-CN'],'permitted_media':['text'],
        'permitted_use':'derivative'})
    assert rights.status_code==200,rights.text
    version=rights.json()['data']['rights_versions'][-1]
    verified=post(reviewer,f"{base}/rights/{version['id']}:verify",{'expected_version':1,'reason':'Synthetic reviewer verification'})
    assert verified.status_code==200,verified.text
    family=post(editor,'/internal/topic-pool/families',{'canonical_topic':topic}).json()['data']
    candidate=post(editor,f"/internal/topic-pool/families/{family['id']}/candidates",{
        'snapshot_id':snapshot,'source_region':'US','target_locale':'zh-CN',
        'editorial_angle':'Reframe the engineering evidence for Chinese technical readers.'}).json()['data']
    return snapshot,version['id'],family,candidate


def score(editor,family,candidate,*,key):
    result=post(editor,'/internal/topic-opportunities:score-family',{
        'family_id':family['id'],'candidate_ids':[candidate['id']],
        'scores':SCORES,'expires_at':'2099-01-01T00:00:00Z'},key=key)
    assert result.status_code==200,result.text
    return result.json()['data']


def test_editor_scores_candidates_reviewer_shortlists_and_current_rights_are_rechecked(setup):
    app,client,root=setup;editor=client('editor');reviewer=client('reviewer');viewer=client('viewer')
    snapshot,_,family,candidate=add_verified_candidate(editor,reviewer,'Synthetic cache topic','Cache reliability')
    first=score(editor,family,candidate,key='first-evaluation')
    replay=score(editor,family,candidate,key='first-evaluation')
    assert replay==first
    opportunity=first['opportunity'];stored_signal=app.state.topic_signal_service.get(
        org_id=app.state.content_source_library.org_id,signal_id=opportunity['signal_ids'][0])
    assert stored_signal['source_ref']==f"c03:{family['id']}:{candidate['id']}:r1"
    assert stored_signal['summary']==candidate['editorial_angle'] and stored_signal['region']=='US'
    assert 'excerpt' not in stored_signal and 'source_url' not in stored_signal
    listed=viewer.get('/internal/topic-opportunities?status=proposed').json()['data']
    assert listed['total']==1 and listed['items'][0]['score_snapshot']['content_hash']==first['snapshot']['content_hash']
    assert viewer.get('/internal/topic-opportunities/scoring-config').json()['data']['scoring_version']=='topic-score-v1'
    assert post(viewer,'/internal/topic-opportunities:score-family',{},key='viewer-score').status_code==403
    denied=post(editor,f"/internal/topic-opportunities/{opportunity['id']}:shortlist",
        {'expected_version':0,'decision_reason':'Not a reviewer.'},key='editor-shortlist',extra={'X-Actor-Type':'user'})
    assert denied.status_code==403
    accepted=post(reviewer,f"/internal/topic-opportunities/{opportunity['id']}:shortlist",
        {'expected_version':0,'decision_reason':'Reviewed source and current license evidence.'},
        key='reviewer-shortlist',extra={'X-Actor-Type':'user'})
    assert accepted.status_code==200,accepted.text
    assert accepted.json()['data']['opportunity']['status']=='shortlisted'

    second_snapshot,rights_version,second_family,second_candidate=add_verified_candidate(
        editor,reviewer,'Synthetic kernel topic','Kernel reliability')
    second=score(editor,second_family,second_candidate,key='second-evaluation')
    revoked=post(reviewer,f"/internal/content/sources/snapshots/{second_snapshot}/rights/{rights_version}:revoke",
        {'expected_version':1,'reason':'Synthetic rights revoked after evaluation.'})
    assert revoked.status_code==200,revoked.text
    blocked=post(reviewer,f"/internal/topic-opportunities/{second['opportunity']['id']}:shortlist",
        {'expected_version':0,'decision_reason':'The C01 right was revoked.'},
        key='revoked-rights-shortlist',extra={'X-Actor-Type':'user'})
    assert blocked.status_code==409 and blocked.json()['detail']['code']=='TOPIC_SOURCE_RIGHTS_CHANGED'

    database=root/'.local/topic-intelligence.sqlite3'
    app.state.topic_opportunity_service.close();app.state.topic_signal_service.close()
    restored_signals=TopicSignalImportService(database);restored=TopicOpportunityService(restored_signals,database)
    try:
        assert restored.get(org_id=app.state.content_source_library.org_id,
            opportunity_id=opportunity['id'])['status']=='shortlisted'
        assert restored.recompute_snapshot(org_id=app.state.content_source_library.org_id,
            snapshot_id=first['snapshot']['id'])==first['snapshot']
        assert len(restored.scored_events(org_id=app.state.content_source_library.org_id))==2
        schema=Path(__file__).resolve().parents[2]/'packages/contracts/jsonschema/topic-evaluation.schema.json'
        request_schema=__import__('json').loads(schema.read_text(encoding='utf-8'))
        Draft202012Validator(request_schema,format_checker=FormatChecker()).validate({
            'family_id':family['id'],'candidate_ids':[candidate['id']], 'scores':SCORES,
            'expires_at':'2099-01-01T00:00:00Z'})
    finally:
        restored.close();restored_signals.close()
