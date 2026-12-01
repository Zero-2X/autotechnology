from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
from threading import Event

from fastapi.testclient import TestClient
import pytest

from apps.api.main import create_app
from adapters.platform_browser.reservations import BrowserPublishReservations
from modules.operations.policy import OperationsPolicyStore
from modules.operations.browser_scheduler import BrowserScheduler
from modules.operations.content_queue import ContentQueue


@pytest.fixture
def workspace(tmp_path,monkeypatch):
    monkeypatch.setenv('WORKFLOW_MODE','development');monkeypatch.setenv('WORKFLOW_AUTH_REQUIRED','0')
    monkeypatch.setenv('WORKFLOW_DEV_DIRECT_PUBLISH','1')
    monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH',tmp_path/'state.json')
    monkeypatch.setattr('apps.api.main.PROJECT_ROOT',tmp_path)
    policy=OperationsPolicyStore(tmp_path/'policy.json')
    policy.replace({'allow_browser_submit':True,'default_limits':{'daily_publish':20,'weekly_publish':100},
        'automation_controls':{'continuous_publish_enabled':True,'min_publish_interval_seconds':0}})
    approval={'reviewedAt':'now','platforms':['X','LinkedIn'],**{k:True for k in ('facts_checked','style_checked','rights_checked','media_checked')}}
    state={'accounts':[{'id':a,'platform':p,'status':'connected','name':a} for a,p in [('a','X'),('b','X'),('c','LinkedIn')]],
        'contents':[{'id':f'c{i}','title':f'Fixture {i}','status':'ready','accountId':a,'approval':approval,
            'variants':[{'platform':p,'title':f'Fixture {i}','body':f'Synthetic content {i}'}]} for i,(a,p) in enumerate([('a','X'),('a','X'),('b','X'),('c','LinkedIn')])],
        'tasks':[],'inbox':[],'settings':{}}
    (tmp_path/'state.json').write_text(json.dumps({'state':state,'revision':'fixture'}),encoding='utf-8')
    results,calls={},[]
    def status(platform,job_id,*args,**kwargs):
        if job_id not in results:raise FileNotFoundError(job_id)
        return deepcopy(results[job_id])
    def launch(platform,account,**kwargs):
        job='job-'+str(len(calls)+1);calls.append((platform,account,kwargs['content']['content_id']))
        kwargs['on_prepared'](job)
        results[job]={'job_id':job,'platform':platform,'account_key':account,'status':'browser_starting'}
        return deepcopy(results[job])
    monkeypatch.setattr('apps.api.main.launch_platform_session',launch)
    monkeypatch.setattr('apps.api.main.read_browser_launch_status',status)
    monkeypatch.setattr('apps.api.main.read_platform_session_status',lambda *a,**k:{'status':'connected'})
    monkeypatch.setattr('apps.api.main.prepare_publish_package',lambda *a,**k:{})
    client=TestClient(create_app(operations_policy_store=policy))
    return client,policy,results,calls,tmp_path


def submit(client,content='c0',account='a',platform='X'):
    return client.post(f'/internal/platforms/{platform}/browser:open',json={'target':'publish','auto_publish':True,'content_id':content,'account':{'id':account}})


def test_manual_launch_and_queue_share_account_capacity(workspace):
    client,policy,results,calls,root=workspace
    assert submit(client).status_code==200
    assert client.post('/internal/content/queue',json={'content_id':'c1','platform':'X','account_id':'a'}).status_code==200
    client.post('/internal/content/queue:tick')
    rows=client.get('/internal/content/queue').json()['data']['items']
    assert rows[0]['status']=='queued' and '占用' in rows[0]['reason']
    assert calls==[('X','a','c0')]
    results['job-1'].update(status='submitted_unknown',browser_context_closed=True)
    client.post('/internal/content/queue:tick')
    assert calls==[('X','a','c0'),('X','a','c1')]
    reservations=BrowserPublishReservations(root/'browser-publish-reservations.sqlite3')
    assert reservations.get(('c0','X','a'))['job_id']=='job-1'


def test_queue_claim_coordination_failure_releases_unstarted_capacity(workspace,monkeypatch):
    client,_,_,calls,root=workspace
    assert client.post('/internal/content/queue',json={'content_id':'c0','platform':'X','account_id':'a'}).status_code==200
    seen=[]
    def unavailable(*args,**kwargs):
        seen.append(True)
        raise TimeoutError('synthetic coordination timeout')
    monkeypatch.setattr(ContentQueue,'claim',unavailable)
    response=client.post('/internal/content/queue:tick')
    assert response.status_code==409 and response.json()['detail']['code']=='MEDIA_COORDINATION_BUSY'
    assert seen
    assert calls==[]
    queue=ContentQueue(root/'content-publish-queue.sqlite3')
    assert queue.rows()[0]['status']=='queued'
    scheduler=BrowserScheduler(root/'browser-resource-scheduler.sqlite3')
    with scheduler.connect() as db:
        rows=db.execute('SELECT state,release_reason FROM browser_resources').fetchall()
    assert len(rows)==1 and rows[0]['state']=='released' and rows[0]['release_reason']=='launch_not_started'


def test_queue_claim_error_after_commit_does_not_requeue_or_launch(workspace,monkeypatch):
    client,_,_,calls,root=workspace
    assert client.post('/internal/content/queue',json={'content_id':'c0','platform':'X','account_id':'a'}).status_code==200
    original=ContentQueue.claim
    def committed_then_error(self,*args,**kwargs):
        assert original(self,*args,**kwargs)
        raise TimeoutError('synthetic post-commit uncertainty')
    monkeypatch.setattr(ContentQueue,'claim',committed_then_error)
    response=client.post('/internal/content/queue:tick')
    assert response.status_code==409 and calls==[]
    assert ContentQueue(root/'content-publish-queue.sqlite3').rows()[0]['status']=='dispatching'
    with BrowserScheduler(root/'browser-resource-scheduler.sqlite3').connect() as db:
        row=db.execute('SELECT state,release_reason FROM browser_resources').fetchone()
    assert row['state']=='released' and row['release_reason']=='launch_not_started'


def test_queue_platform_round_robin_does_not_starve_other_platform(workspace):
    client,policy,results,calls,root=workspace
    policy.replace({**policy.get(),'browser_scheduling':{'total_active':1}})
    for content,platform,account in [('c0','X','a'),('c2','X','b'),('c3','LinkedIn','c')]:
        assert client.post('/internal/content/queue',json={'content_id':content,'platform':platform,'account_id':account}).status_code==200
    client.post('/internal/content/queue:tick');assert calls==[('X','a','c0')]
    results['job-1'].update(status='submitted_unknown',browser_context_closed=True)
    client.post('/internal/content/queue:tick');assert calls[-1]==('LinkedIn','c','c3')
    results['job-2'].update(status='submitted_unknown',browser_context_closed=True)
    client.post('/internal/content/queue:tick');assert calls[-1]==('X','b','c2')


def test_unknown_result_holds_capacity_and_manual_release_keeps_claim(workspace):
    client,policy,results,calls,root=workspace
    assert submit(client).status_code==200
    results.clear()
    data=client.get('/internal/operations/browser-scheduling').json()['data']
    row=data['active'][0]
    assert len(data['active'])==1
    wrong={'job_id':'other','window_closed':True,'reason':'Verified original window closed'}
    path=f"/internal/operations/browser-scheduling/{row['id']}:release"
    assert client.post(path,json=wrong).status_code==409
    assert client.post(path,json={**wrong,'job_id':'job-1','window_closed':False}).status_code==409
    released=client.post(path,json={**wrong,'job_id':'job-1','actor_id':'forged'})
    assert released.status_code==200 and released.json()['data']['active']==[]
    assert released.json()['data']['events'][0]['actor_id']=='00000000-0000-4000-8000-000000000002'
    assert client.get('/internal/operations/browser-scheduling').json()['data']['active']==[]
    assert submit(client).status_code==409
    assert len(calls)==1


def test_known_running_worker_cannot_be_manually_released(workspace,monkeypatch):
    from adapters.platform_browser.state import runtime_identity
    client,policy,results,calls,root=workspace
    assert submit(client).status_code==200
    results['job-1'].update(runtime_identity())
    row=client.get('/internal/operations/browser-scheduling').json()['data']['active'][0]
    response=client.post(f"/internal/operations/browser-scheduling/{row['id']}:release",json={'job_id':'job-1','window_closed':True,'reason':'Claiming original window is closed'})
    assert response.status_code==409
    assert len(client.get('/internal/operations/browser-scheduling').json()['data']['active'])==1


def test_launch_failure_before_spawn_returns_capacity(workspace,monkeypatch):
    client,policy,results,calls,root=workspace
    def failed(*a,**kwargs):raise OSError('Synthetic launch failure')
    monkeypatch.setattr('apps.api.main.launch_platform_session',failed)
    assert submit(client).status_code==400
    assert client.get('/internal/operations/browser-scheduling').json()['data']['active']==[]


def test_launch_exception_after_handoff_keeps_unknown_capacity(workspace,monkeypatch):
    client,policy,results,calls,root=workspace
    def failed(platform,account,**kwargs):
        kwargs['on_prepared']('job-unknown')
        raise OSError('Synthetic post-handoff exception')
    monkeypatch.setattr('apps.api.main.launch_platform_session',failed)
    assert submit(client).status_code==400
    row=client.get('/internal/operations/browser-scheduling').json()['data']['active'][0]
    assert row['job_id']=='job-unknown' and row['handoff_complete']==1


def test_legacy_unbound_reservation_is_visible_and_blocks_new_account_work(workspace):
    client,policy,results,calls,root=workspace
    reservations=BrowserPublishReservations(root/'browser-publish-reservations.sqlite3')
    reservations.reserve(('old-content','X','a'))
    with reservations._connect() as db:db.execute("UPDATE browser_publish_reservations SET protocol_version=1,owner_json=NULL")
    data=client.get('/internal/operations/browser-scheduling').json()['data']
    row=data['active'][0]
    assert row['legacy_unbound'] and row['job_id'] is None
    assert submit(client).status_code==409 and not calls
    response=client.post(f"/internal/operations/browser-scheduling/{row['id']}:release",json={'job_id':None,'window_closed':True,'reason':'Old unidentified window verified closed'})
    assert response.status_code==200
    assert reservations.get(('old-content','X','a'))['protocol_version']==1
    assert not reservations.reserve(('old-content','X','a'))[0]


def test_manual_release_during_handoff_cannot_open_second_browser(workspace,monkeypatch):
    client,policy,results,calls,root=workspace
    entered,proceed=Event(),Event()
    def launch(platform,account,**kwargs):
        kwargs['on_prepared']('job-inflight');entered.set()
        assert proceed.wait(timeout=15)
        calls.append((platform,account,'c0'))
        return {'job_id':'job-inflight','status':'browser_starting'}
    monkeypatch.setattr('apps.api.main.launch_platform_session',launch)
    with ThreadPoolExecutor(2) as pool:
        first=pool.submit(submit,client)
        try:
            assert entered.wait(timeout=10)
            row=client.get('/internal/operations/browser-scheduling').json()['data']['active'][0]
            response=client.post(f"/internal/operations/browser-scheduling/{row['id']}:release",json={'job_id':'job-inflight','window_closed':True,'reason':'Attempt to release during handoff'})
            assert response.status_code==409
            assert submit(client,'c1').status_code==409
        finally:proceed.set()
        assert first.result(timeout=10).status_code==200
    assert len(calls)==1


def test_schedule_configuration_uses_existing_policy_revision(workspace):
    client,policy,results,calls,root=workspace
    first=client.get('/internal/operations/policy').json()['data']
    payload={**first,'browser_scheduling':{'total_active':1,'platform_active':1,'worker_active':1}}
    assert client.put('/internal/operations/policy',json=payload).status_code==200
    assert client.put('/internal/operations/policy',json={**payload,'browser_scheduling':{'total_active':3}}).status_code==409
    current=policy.get()
    assert client.put('/internal/operations/policy',json={**current,'browser_scheduling':{'total_active':False}}).status_code==400
    assert policy.get()['browser_scheduling']['total_active']==1


def test_authenticated_operator_release_records_server_identity(workspace,monkeypatch):
    from modules.iam.infrastructure.console_auth import ConsoleAuthStore
    client,policy,results,calls,root=workspace
    assert submit(client).status_code==200
    row=client.get('/internal/operations/browser-scheduling').json()['data']['active'][0]
    monkeypatch.setenv('WORKFLOW_MODE','production')
    origin='http://127.0.0.1:18766';monkeypatch.setenv('WORKFLOW_WEB_ORIGIN',origin)
    auth=ConsoleAuthStore(root/'auth.sqlite3');auth.create_user('fixture-owner','Synthetic password only',['owner'])
    operator=auth.create_user('fixture-operator','Synthetic password only',['operator'])
    secure=TestClient(create_app(operations_policy_store=policy,console_auth_store=auth))
    login=secure.post('/internal/auth/login',json={'username':'fixture-operator','password':'Synthetic password only'},headers={'Origin':origin})
    secure.headers.update({'Origin':origin,'X-CSRF-Token':login.json()['data']['csrf_token']})
    response=secure.post(f"/internal/operations/browser-scheduling/{row['id']}:release",json={'job_id':'job-1','window_closed':True,'reason':'Verified original job window is closed','actor_id':'forged-owner'})
    assert response.status_code==200
    assert response.json()['data']['events'][0]['actor_id']==operator['id']
    assert BrowserPublishReservations(root/'browser-publish-reservations.sqlite3').get(('c0','X','a'))['job_id']=='job-1'


@pytest.mark.parametrize('role',['viewer','editor','reviewer'])
def test_lower_roles_cannot_release_or_change_capacity(workspace,monkeypatch,role):
    from modules.iam.infrastructure.console_auth import ConsoleAuthStore
    client,policy,results,calls,root=workspace
    assert submit(client).status_code==200
    row=client.get('/internal/operations/browser-scheduling').json()['data']['active'][0]
    monkeypatch.setenv('WORKFLOW_MODE','production')
    origin='http://127.0.0.1:18766';monkeypatch.setenv('WORKFLOW_WEB_ORIGIN',origin)
    auth=ConsoleAuthStore(root/'auth.sqlite3');auth.create_user('fixture-owner','Synthetic password only',['owner']);auth.create_user(role,'Synthetic password only',[role])
    secure=TestClient(create_app(operations_policy_store=policy,console_auth_store=auth))
    login=secure.post('/internal/auth/login',json={'username':role,'password':'Synthetic password only'},headers={'Origin':origin})
    secure.headers.update({'Origin':origin,'X-CSRF-Token':login.json()['data']['csrf_token']})
    assert secure.get('/internal/operations/browser-scheduling').status_code==200
    assert secure.post(f"/internal/operations/browser-scheduling/{row['id']}:release",json={'job_id':'job-1','window_closed':True,'reason':'Not authorized to release resources'}).status_code==403
    assert secure.put('/internal/operations/policy',json=policy.get()).status_code==403
