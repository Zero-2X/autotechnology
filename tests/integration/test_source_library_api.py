import json
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator,FormatChecker
from referencing import Registry,Resource
import pytest

from apps.api.main import create_app
from modules.iam.infrastructure.console_auth import ConsoleAuthStore
from modules.operations import OperationsPolicyStore


def material(**changes):
    return {'title':'合成来源','author':'Synthetic Author','language':'en-US','topics':['AI'],
        'source_url':'https://example.org/source','excerpt':'Synthetic engineering source with 12 ms latency.',
        'method':'manual','collection_basis':'owned','collection_note':'合成自有材料，供隔离测试。',
        'terms_excerpt':'Synthetic permission applies to declared text use.',**changes}


def validate(entry,definition=None):
    folder=Path(__file__).resolve().parents[2]/'packages/contracts/jsonschema'
    registry=Registry()
    for name in ('content-source-library','source','source-snapshot','rights-record','rights-record-version'):
        path=folder/(name+'.schema.json');schema=json.loads(path.read_text(encoding='utf-8'))
        registry=registry.with_resource(schema['$id'],Resource.from_contents(schema))
    schema=json.loads((folder/'content-source-library.schema.json').read_text(encoding='utf-8'))
    if definition:schema={'$ref':schema['$id']+'#/$defs/'+definition}
    Draft202012Validator(schema,registry=registry,format_checker=FormatChecker()).validate(entry)


@pytest.fixture
def setup(tmp_path,monkeypatch):
    monkeypatch.setenv('WORKFLOW_MODE','production')
    monkeypatch.setattr('apps.api.main.PROJECT_ROOT',tmp_path)
    path=tmp_path/'.local/workflow-state.json';path.parent.mkdir()
    monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH',path)
    policy=OperationsPolicyStore(tmp_path/'.local/policy.json');policy.update_stop(paused=True)
    auth=ConsoleAuthStore(tmp_path/'.local/auth.sqlite3');password='synthetic source password'
    users={role:auth.create_user(role,password,[role]) for role in ('owner','editor','reviewer','viewer')}
    app=create_app(operations_policy_store=policy,console_auth_store=auth)
    clients=[]
    def client(role):
        value=TestClient(app);clients.append(value)
        data=value.post('/internal/auth/login',json={'username':role,'password':password}).json()['data']
        value.headers.update({'X-CSRF-Token':data['csrf_token'],'Idempotency-Key':str(uuid4()),'X-Actor-Id':str(uuid4()),'X-Org-Id':str(uuid4())})
        return value
    yield app,client,users,tmp_path
    for value in clients:value.close()
    if app.state.content_source_library is not None:app.state.content_source_library.close()


def post(client,path,payload):
    return client.post(path,json=payload,headers={'Idempotency-Key':str(uuid4())})


def test_editor_capture_reviewer_state_and_rights_are_server_bound(setup):
    app,client,users,_=setup;editor=client('editor');reviewer=client('reviewer')
    response=post(editor,'/internal/content/sources',material());assert response.status_code==200,response.text
    entry=response.json()['data'];validate(entry);snapshot=entry['snapshot']['id'];prefix='/internal/content/sources/snapshots/'+snapshot
    assert entry['material']['captured_by']==users['editor']['id']
    assert entry['source']['org_id']=='00000000-0000-4000-8000-000000000001'
    assert post(editor,prefix+':mark_usable',{'expected_revision':0,'reason':'不应直接放行'}).status_code==403
    queued=post(editor,prefix+':quarantine',{'expected_revision':0,'reason':'送入来源核对'});assert queued.status_code==200,queued.text
    ready=post(reviewer,prefix+':mark_usable',{'expected_revision':1,'reason':'已核对材料及采集依据'});assert ready.status_code==200,ready.text
    assert post(reviewer,prefix+':block',{'expected_revision':1,'reason':'陈旧版本不能覆盖'}).status_code==409
    declared=post(editor,prefix+'/rights',{'rights_holder':'Synthetic Author','license_ref':'https://example.org/license',
        'permitted_regions':['GLOBAL'],'permitted_locales':['en-US'],'permitted_media':['text'],'permitted_use':'derivative'})
    assert declared.status_code==200,declared.text
    version=declared.json()['data']['rights_versions'][-1];target=prefix+'/rights/'+version['id']+':verify'
    assert post(editor,target,{'expected_version':1,'reason':'编辑不能自己核验'}).status_code==403
    verified=post(reviewer,target,{'expected_version':1,'reason':'已核对许可记录及范围'})
    assert verified.status_code==200,verified.text
    saved=verified.json()['data'];validate(saved)
    assert saved['effective_rights']['verified_by']==users['reviewer']['id']
    assert post(reviewer,target,{'expected_version':1,'reason':'伪造字段','actor_id':str(uuid4())}).status_code==400
    listed=editor.get('/internal/content/sources').json()['data'];validate(listed,'list')
    assert listed['total']==1
    assert editor.get('/internal/content/sources/'+entry['source']['id']+'/snapshots').json()['data']['items'][0]['snapshot']['id']==snapshot


def test_unauthenticated_read_viewer_write_and_missing_csrf_do_not_create_library(setup):
    app,client,_,root=setup
    anonymous=TestClient(app)
    try:assert anonymous.get('/internal/content/sources').status_code==401
    finally:anonymous.close()
    viewer=client('viewer')
    assert post(viewer,'/internal/content/sources',material()).status_code==403
    editor=client('editor');editor.headers.pop('X-CSRF-Token')
    assert post(editor,'/internal/content/sources',material()).status_code==403
    assert app.state.content_source_library is None and not (root/'.local/source-library.sqlite3').exists()


def test_retry_conflict_invalid_capture_and_new_snapshot_preserve_original(setup):
    app,client,_,_=setup;editor=client('editor');key=str(uuid4())
    first=editor.post('/internal/content/sources',json=material(),headers={'Idempotency-Key':key})
    second=editor.post('/internal/content/sources',json=material(),headers={'Idempotency-Key':key})
    assert first.status_code==second.status_code==200 and first.json()['data']==second.json()['data']
    assert editor.post('/internal/content/sources',json=material(title='changed'),headers={'Idempotency-Key':key}).status_code==409
    for data in (material(org_id=str(uuid4())),material(source_url='https://user:secret@example.org'),material(method='public_preview',excerpt='',collection_basis='unknown')):
        assert post(editor,'/internal/content/sources',data).status_code==400
    source=first.json()['data']['source']['id'];snapshot=first.json()['data']['snapshot']['id']
    new=post(editor,'/internal/content/sources/'+source+'/snapshots',material(excerpt='Changed immutable excerpt.'))
    assert new.status_code==200 and new.json()['data']['snapshot']['id']!=snapshot
    assert editor.get('/internal/content/sources/snapshots/'+snapshot).json()['data']['material']['excerpt']==material()['excerpt']
    assert app.state.content_source_library.list()['total']==1


def test_generation_binds_server_material_and_never_falls_back_after_block(setup,monkeypatch):
    app,client,_,_=setup;editor=client('editor');reviewer=client('reviewer');calls=[]
    def no_model(**kwargs):calls.append(kwargs);raise ValueError('synthetic unconfigured model')
    monkeypatch.setattr('apps.api.main.generate_structured',no_model)
    monkeypatch.setattr('apps.api.main.model_config',lambda:{'configured':False})
    entry=post(editor,'/internal/content/sources',material()).json()['data'];snapshot=entry['snapshot']['id']
    prefix='/internal/content/sources/snapshots/'+snapshot
    assert post(editor,prefix+':quarantine',{'expected_revision':0,'reason':'送入来源核对'}).status_code==200
    assert post(reviewer,prefix+':mark_usable',{'expected_revision':1,'reason':'已核对材料及采集依据'}).status_code==200
    command={'topic':'RAG 工程实践','language':'en-US','platforms':['X'],'library_snapshot_id':snapshot,
        'source_text':'FORGED EXCERPT','source_url':'https://forged.invalid','rights_basis':'own'}
    response=editor.post('/internal/content/studio:generate',json=command)
    assert response.status_code==200,response.text
    result=response.json()['data'];source=result['source']
    assert source['excerpt']==material()['excerpt'] and source['source_url']==material()['source_url']
    assert source['library']['snapshot_id']==snapshot and source['rights_status']=='review_required'
    assert 'source_rights_review' in result['quality']['risk_flags']
    count=len(calls)
    assert post(reviewer,prefix+':block',{'expected_revision':2,'reason':'合成材料已停止使用'}).status_code==200
    blocked=editor.post('/internal/content/studio:generate',json=command)
    assert blocked.status_code==400 and blocked.json()['detail']['code']=='SOURCE_LIBRARY_NOT_USABLE'
    assert len(calls)==count


def test_generation_job_keeps_snapshot_reference_and_uses_trusted_excerpt(setup,monkeypatch):
    from types import SimpleNamespace
    app,client,_,root=setup;editor=client('editor');reviewer=client('reviewer');saved=[]
    entry=post(editor,'/internal/content/sources',material()).json()['data'];snapshot=entry['snapshot']['id'];prefix='/internal/content/sources/snapshots/'+snapshot
    post(editor,prefix+':quarantine',{'expected_revision':0,'reason':'送入来源核对'})
    post(reviewer,prefix+':mark_usable',{'expected_revision':1,'reason':'已核对材料及采集依据'})
    (root/'.local/workflow-state.json').write_text(json.dumps({'state':{'accounts':[{'id':'acct','platform':'X'}],'contents':[]}}),encoding='utf-8')
    def create(command,account,pillar):saved.append(command);return {'id':'synthetic-job','command':command,'account_id':account}
    app.state.content_generation_jobs=SimpleNamespace(create=create)
    response=editor.post('/internal/content/studio/jobs',json={'account_id':'acct','command':{
        'topic':'RAG 工程实践','platforms':['X'],'library_snapshot_id':snapshot,'source_text':'forged','rights_basis':'own'}})
    assert response.status_code==200,response.text
    assert saved[0]['library_snapshot_id']==snapshot and saved[0]['source_text']==material()['excerpt']
    assert not saved[0]['rights_basis']


def test_generation_rechecks_source_after_model_work(setup,monkeypatch):
    app,client,users,_=setup;editor=client('editor');reviewer=client('reviewer')
    entry=post(editor,'/internal/content/sources',material()).json()['data'];snapshot=entry['snapshot']['id']
    prefix='/internal/content/sources/snapshots/'+snapshot
    post(editor,prefix+':quarantine',{'expected_revision':0,'reason':'送入核对'})
    post(reviewer,prefix+':mark_usable',{'expected_revision':1,'reason':'核对采集依据'})
    calls=[]
    def model(**kwargs):
        calls.append(kwargs)
        app.state.content_source_library.transition(snapshot,action='block',expected_revision=2,reason='合成生成期间停止使用',
            actor_id=users['reviewer']['id'],idempotency_key='block-during-model')
        raise ValueError('synthetic unavailable model')
    monkeypatch.setattr('apps.api.main.generate_structured',model)
    monkeypatch.setattr('apps.api.main.model_config',lambda:{'configured':False})
    response=editor.post('/internal/content/studio:generate',json={'topic':'RAG 工程实践','platforms':['X'],'library_snapshot_id':snapshot})
    assert len(calls)==1 and response.status_code==400
    assert response.json()['detail']['code']=='SOURCE_LIBRARY_NOT_USABLE'


def test_completed_job_read_refreshes_source_and_blocked_backlog_remains_visible(setup):
    from copy import deepcopy
    from types import SimpleNamespace
    from modules.content_studio.service import build_content_studio
    app,client,_,root=setup;editor=client('editor');reviewer=client('reviewer')
    entry=post(editor,'/internal/content/sources',material()).json()['data'];snapshot=entry['snapshot']['id']
    prefix='/internal/content/sources/snapshots/'+snapshot
    post(editor,prefix+':quarantine',{'expected_revision':0,'reason':'送入核对'})
    post(reviewer,prefix+':mark_usable',{'expected_revision':1,'reason':'核对采集依据'})
    command={'topic':'RAG 工程实践','platforms':['X'],'library_snapshot_id':snapshot,'auto_import':True}
    result=build_content_studio(command);result['source']['rights_status']='verified_basis'
    original=deepcopy(result)
    job={'id':'source-job','status':'completed','command':command,'results':[result],'account_id':'synthetic-account','pillar':'Engineering'}
    other={'id':'independent-job','status':'failed','command':{'topic':'独立选题'},'results':[]}
    imported=[]
    app.state.content_generation_jobs=SimpleNamespace(recover=lambda:None,start=lambda:None,
        get=lambda jid:deepcopy(job if jid==job['id'] else other),recent=lambda:[deepcopy(job),deepcopy(other)],
        imported=lambda *args:imported.append(args))
    refreshed=editor.get('/internal/content/studio/jobs/source-job')
    assert refreshed.status_code==200,refreshed.text
    data=refreshed.json()['data']['results'][0]
    assert data['source']['rights_status']=='review_required' and 'source_rights_review' in data['quality']['risk_flags']
    assert result==original  # Reading does not rewrite completed batch facts.
    assert post(reviewer,prefix+':block',{'expected_revision':2,'reason':'合成材料停止使用'}).status_code==200
    assert editor.get('/internal/content/studio/jobs/source-job').status_code==409
    (root/'.local/content-generation.sqlite3').touch()  # Fake jobs service; no real worker or database opened.
    listed=editor.get('/internal/content/studio/jobs');assert listed.status_code==200,listed.text
    rows=listed.json()['data']['jobs']
    assert len(rows)==2 and rows[0]['import_error']['code']=='SOURCE_LIBRARY_NOT_USABLE'
    validate(rows[0]['import_error'],'job_import_error')
    assert rows[1]['id']=='independent-job' and 'import_error' not in rows[1]
    assert not imported and result==original and not (root/'.local/workflow-state.json').exists()
