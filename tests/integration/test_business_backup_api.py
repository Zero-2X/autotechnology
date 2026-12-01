from copy import deepcopy
import json

from fastapi.testclient import TestClient
import pytest

from apps.api.main import create_app
from modules.iam.infrastructure.console_auth import ConsoleAuthStore
from modules.operations import OperationsPolicyStore
from modules.operations.business_backup import export_business


def draft_state():
    return {'tasks':[], 'accounts':[], 'contents':[{'id':'new','body':'合成技术稿','status':'ready','approval':{'reviewer_id':'forged'}}], 'inbox':[], 'settings':{}}


@pytest.fixture
def setup(tmp_path,monkeypatch):
    monkeypatch.setenv('WORKFLOW_MODE','production')
    monkeypatch.setattr('apps.api.main.PROJECT_ROOT',tmp_path)
    path=tmp_path/'.local/workflow-state.json';path.parent.mkdir()
    monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH',path)
    existing=draft_state();existing['contents']=[{'id':'published','body':'已存在','status':'published','platformPostId':'verified-post'}]
    path.write_text(json.dumps({'state':existing,'revision':'initial'}),encoding='utf-8')
    policy=OperationsPolicyStore(tmp_path/'.local/operations-policy.json');policy.update_stop(paused=True)
    auth=ConsoleAuthStore(tmp_path/'.local/console-auth.sqlite3')
    password='synthetic backup password'
    for role in ('owner','editor','viewer'):auth.create_user(role,password,[role])
    app=create_app(operations_policy_store=policy,console_auth_store=auth)
    def client(role):
        value=TestClient(app)
        data=value.post('/internal/auth/login',json={'username':role,'password':password}).json()['data']
        value.headers['X-CSRF-Token']=data['csrf_token']
        return value
    return path,client,TestClient(app)


def test_owner_import_merges_after_server_validation_and_preserves_published_fact(setup):
    path,client,_=setup;owner=client('owner')
    response=owner.post('/internal/console/backups:import',json={'backup':export_business(draft_state()),'expected_revision':'initial'})
    assert response.status_code==200,response.text
    result=response.json()['data'];rows=result['state']['contents']
    assert rows[0]['platformPostId']=='verified-post'
    assert rows[1]['status']=='review' and 'approval' not in rows[1]
    assert result['revision']!='initial' and json.loads(path.read_text(encoding='utf-8'))==result


def test_failed_imports_leave_server_bytes_unchanged(setup):
    path,client,_=setup;owner=client('owner');before=path.read_bytes()
    good=export_business(draft_state());bad=deepcopy(good);bad['state']['contents'][0]['body']='tampered'
    for backup,revision,status in ((bad,'initial',400),(good,'stale',409),({'format_version':9,'state':draft_state()},'initial',400)):
        response=owner.post('/internal/console/backups:import',json={'backup':backup,'expected_revision':revision})
        assert response.status_code==status,response.text
        assert path.read_bytes()==before
    history=draft_state();history['contents'][0].update(status='published',platformPostId='previous-post')
    response=owner.post('/internal/console/backups:import',json={'backup':export_business(history),'expected_revision':'initial'})
    assert response.status_code==400 and response.json()['detail']['code']=='BACKUP_OFFLINE_REQUIRED'
    assert path.read_bytes()==before


def test_import_requires_owner_auth_and_csrf_but_readers_can_export_sanitized_data(setup):
    path,client,anonymous=setup;before=path.read_bytes();payload={'backup':draft_state(),'expected_revision':'initial'}
    assert anonymous.post('/internal/console/backups:import',json=payload).status_code==401
    for role in ('editor','viewer'):
        actor=client(role)
        assert actor.post('/internal/console/backups:import',json=payload).status_code==403
        state=draft_state();state['contents'][0]['api_key']='synthetic-sensitive'
        response=actor.post('/internal/console/backups:export',json={'state':state})
        assert response.status_code==200 and 'synthetic-sensitive' not in response.text
    owner=client('owner');owner.headers.pop('X-CSRF-Token')
    assert owner.post('/internal/console/backups:import',json=payload).status_code==403
    assert path.read_bytes()==before
