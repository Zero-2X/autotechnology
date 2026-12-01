from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from apps.api.main import create_app
from modules.content_studio.source_collection import SourceCollectionService
from modules.iam.infrastructure.console_auth import ConsoleAuthStore
from modules.operations import OperationsPolicyStore


def command(url='https://feeds.example.org/engineering.xml'):
    return {'url':url,'type':'rss_atom','language':'en-US','collection_basis':'public_reference',
        'collection_note':'Synthetic public reference statement; no reuse rights are inferred.','interval_seconds':3600}


@pytest.fixture
def setup(tmp_path,monkeypatch):
    monkeypatch.setenv('WORKFLOW_MODE','production')
    monkeypatch.setattr('apps.api.main.PROJECT_ROOT',tmp_path)
    state_path=tmp_path/'.local/workflow-state.json';state_path.parent.mkdir()
    monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH',state_path)
    policy=OperationsPolicyStore(tmp_path/'.local/policy.json');policy.update_stop(paused=True)
    auth=ConsoleAuthStore(tmp_path/'.local/auth.sqlite3');password='synthetic collection password'
    users={role:auth.create_user(role,password,[role]) for role in ('owner','editor','reviewer','operator','viewer')}
    app=create_app(operations_policy_store=policy,console_auth_store=auth);clients=[]
    def client(role):
        value=TestClient(app);clients.append(value)
        login=value.post('/internal/auth/login',json={'username':role,'password':password}).json()['data']
        value.headers.update({'X-CSRF-Token':login['csrf_token'],'Idempotency-Key':str(uuid4())})
        return value
    yield app,client,users,tmp_path
    for value in clients:value.close()
    if app.state.content_source_library is not None:app.state.content_source_library.close()


def post(client,path,payload,key=None):
    return client.post(path,json=payload,headers={'Idempotency-Key':key or str(uuid4())})


def test_source_collection_routes_bind_roles_actor_and_fake_transport_only(setup,monkeypatch):
    app,client,users,root=setup
    body=b'<rss version="2.0"><channel><item><title>Synthetic API source</title><guid>api-1</guid><link>https://article.example.org/post</link><description>Offline synthetic API source excerpt for review.</description></item></channel></rss>'
    transport=[]
    def fake_fetch(url,kind,etag=None,last_modified=None):
        transport.append((url,kind,etag,last_modified))
        return {'status':200,'headers':{'ETag':'"api-v1"'},'body':body,'content_type':'application/rss+xml'}
    monkeypatch.setattr(SourceCollectionService,'_fetch',staticmethod(fake_fetch))
    viewer=client('viewer');editor=client('editor');reviewer=client('reviewer');operator=client('operator')
    base='/internal/content/source-collections/subscriptions'
    assert post(viewer,base,command()).status_code==403
    assert not (root/'.local/source-library.sqlite3').exists()

    created=post(editor,base,command(),key='collection-create-01')
    assert created.status_code==200,created.text
    sub=created.json()['data'];assert sub['status']=='draft' and sub['created_by']==users['editor']['id']
    assert 'etag' not in sub and 'last_modified' not in sub and 'failure_count' not in sub
    assert post(editor,base+f"/{sub['subscription_id']}:enable",{'expected_revision':1,'reason':'超范围审批'}).status_code==403
    assert post(viewer,base+f"/{sub['subscription_id']}:enable",{'expected_revision':1,'reason':'查看者审批'}).status_code==403

    enabled=post(reviewer,base+f"/{sub['subscription_id']}:enable",{'expected_revision':1,'reason':'合成审核确认来源范围'})
    assert enabled.status_code==200,enabled.text
    assert enabled.json()['data']['status']=='enabled'
    assert post(reviewer,base+f"/{sub['subscription_id']}:run",{}).status_code==403
    assert post(editor,base+f"/{sub['subscription_id']}:run",{}).status_code==403

    ran=post(operator,base+f"/{sub['subscription_id']}:run",{},key='collection-run-01')
    assert ran.status_code==200,ran.text
    run=ran.json()['data'];assert run['status']=='completed' and run['new']==1
    assert transport==[(sub['url'],'rss_atom',None,None)]
    replay=post(operator,base+f"/{sub['subscription_id']}:run",{},key='collection-run-01')
    assert replay.status_code==200 and replay.json()['data']==run and len(transport)==1

    runs=viewer.get(base+f"/{sub['subscription_id']}/runs");assert runs.status_code==200
    assert runs.json()['data']['items'][0]['run_id']==run['run_id']
    detail=viewer.get('/internal/content/source-collections/runs/'+run['run_id'])
    assert detail.status_code==200 and detail.json()['data']['decisions'][0]['status']=='new'
    listing=viewer.get(base).json()['data'];assert listing['items'][0]['latest_run']['run_id']==run['run_id']
    assert viewer.get(base+f"/{sub['subscription_id']}").json()['data']['status']=='enabled'


def test_editor_can_edit_only_after_pause_and_client_cannot_override_actor_or_org(setup):
    app,client,users,_=setup;editor=client('editor');reviewer=client('reviewer')
    base='/internal/content/source-collections/subscriptions'
    created=post(editor,base,command(),key='create-subscription-02').json()['data']
    edited=editor.put(base+f"/{created['subscription_id']}",json={**command('https://feeds.example.org/new.xml'),'expected_revision':1},headers={'Idempotency-Key':'edit-02'})
    assert edited.status_code==200 and edited.json()['data']['revision']==2
    assert post(editor,base+f"/{created['subscription_id']}:enable",{'expected_revision':2,'reason':'editor cannot enable'}).status_code==403
    assert post(editor,base,{'org_id':str(uuid4()),'actor_id':str(uuid4()),**command('https://another.example/feed.xml')}).status_code==400
    assert app.state.content_source_library.connection.execute('SELECT COUNT(*) FROM studio_source_subscriptions').fetchone()[0]==1
