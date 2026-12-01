import json
from pathlib import Path

from fastapi.testclient import TestClient
import jsonschema
import pytest

from adapters.platform_browser.reservations import BrowserPublishReservations
from modules.iam.infrastructure.console_auth import ConsoleAuthStore
from modules.operations.content_queue import ContentQueue
from modules.operations import OperationsPolicyStore
from apps.api.main import create_app


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv('WORKFLOW_MODE','development')
    monkeypatch.setenv('WORKFLOW_DEV_DIRECT_PUBLISH','1')
    monkeypatch.delenv('WORKFLOW_AUTH_REQUIRED',raising=False)
    monkeypatch.setattr('apps.api.main.PROJECT_ROOT',tmp_path)
    monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH',tmp_path/'state.json')
    policy=OperationsPolicyStore(tmp_path/'policy.json')
    app=create_app(operations_policy_store=policy)
    store=BrowserPublishReservations(tmp_path/'browser-publish-reservations.sqlite3')
    return app,store,policy,tmp_path


def test_response_failure_after_handoff_reuses_same_job_and_never_respawns(setup,monkeypatch):
    app,store,_,root=setup
    client=TestClient(app,raise_server_exceptions=False)
    client.put('/internal/console/state',json={'state':{'accounts':[{'id':'acct','platform':'X'}], 'contents':[{'id':'content','accountId':'acct','status':'review','body':'fixture'}]}})
    spawned=[]
    def launch(*args,**kwargs):
        kwargs['on_prepared']('job-existing')
        spawned.append(True)
        raise OSError('synthetic disk failure after spawn')
    monkeypatch.setattr('apps.api.main.launch_platform_session',launch)
    monkeypatch.setattr('apps.api.main.read_browser_launch_status',lambda *a,**kw:{'job_id':'job-existing','account_key':'acct','status':'browser_starting'})
    command={'target':'publish','content_id':'content','account':{'id':'acct'},'auto_publish':True}
    assert client.post('/internal/platforms/X/browser:open',json=command).status_code>=400
    assert store.get(('content','X','acct'))['job_id']=='job-existing'
    # A new application instance must recover the persisted job after handoff.
    restarted=TestClient(create_app(operations_policy_store=OperationsPolicyStore(root/'policy.json')))
    retry=restarted.post('/internal/platforms/X/browser:open',json=command)
    assert retry.status_code==200,retry.text
    assert retry.json()['data']['replayed'] is True
    assert retry.json()['data']['job_id']=='job-existing' and len(spawned)==1


def test_paused_scheduler_still_queries_late_success_on_original_job(setup,monkeypatch):
    app,claims,policy,root=setup
    content={'id':'content','status':'review','variants':[{'platform':'X','body':'fixture'}]}
    queue=ContentQueue(root/'content-publish-queue.sqlite3')
    jid=queue.add(content,'X');queue.claim(jid,'acct')
    queue.apply_browser_result(jid,{'job_id':'job','status':'submitted_unknown'})
    claims.reserve(('content','X','acct'));claims.attach_job(('content','X','acct'),'job')
    claims.record_status('job',{'status':'submitted_unknown'})
    policy.update_stop(paused=True,reason='synthetic pause')
    monkeypatch.setattr('apps.api.main.read_browser_launch_status',lambda *a,**kw:{'job_id':'job','account_key':'acct','status':'publish_submitted'})
    def forbidden(*args,**kw):raise AssertionError('recovery must not launch a new browser')
    monkeypatch.setattr('apps.api.main.launch_platform_session',forbidden)
    response=TestClient(app).post('/internal/content/queue:tick')
    assert response.status_code==200,response.text
    assert queue.rows()[0]['status']=='submitted'
    assert queue.rows()[0]['result']['job_id']=='job'


def test_confirmation_requires_publish_role_and_persists_provenance(setup,monkeypatch):
    _,store,policy,root=setup
    monkeypatch.setenv('WORKFLOW_MODE','production')
    auth=ConsoleAuthStore(root/'auth.sqlite3')
    password='synthetic recovery password'
    auth.create_user('owner',password,['owner'])
    for role in ('operator','editor','viewer'):auth.create_user(role,password,[role])
    app=create_app(operations_policy_store=policy,console_auth_store=auth)
    def client(role):
        value=TestClient(app)
        session=value.post('/internal/auth/login',json={'username':role,'password':password}).json()['data']
        value.headers['X-CSRF-Token']=session['csrf_token']
        return value,session['user']['id']
    editor,_=client('editor');viewer,_=client('viewer');operator,actor=client('operator')
    key=('content','X','acct');store.reserve(key);store.attach_job(key,'job')
    monkeypatch.setattr('apps.api.main.read_browser_launch_status',lambda *a,**kw: {'job_id':'job','status':'submitted_unknown','account_key':'acct'})
    command={'external_id':'post-123','note':'已在该账号作品页核实正文和作品 ID'}
    assert editor.post('/internal/operations/browser-recovery/job:confirm',json=command).status_code==403
    assert viewer.post('/internal/operations/browser-recovery/job:confirm',json=command).status_code==403
    assert operator.post('/internal/operations/browser-recovery/job:confirm',json={**command,'external_id':'https://invalid/private'}).status_code==400
    saved=operator.post('/internal/operations/browser-recovery/job:confirm',json=command)
    assert saved.status_code==200,saved.text
    assert saved.json()['data']['confirmation']['actor_id']==actor
    store.record_status('job',{'status':'failed'})
    report=operator.get('/internal/operations/browser-recovery').json()['data']
    schema=json.loads((Path(__file__).resolve().parents[2]/'packages/contracts/jsonschema/browser-recovery.schema.json').read_text())
    jsonschema.validate(report,schema)
    assert report['records'][0]['status']=='verified'
    assert report['records'][0]['verification_source']=='operator_confirmation'
    assert store.reserve(key)[0] is False
