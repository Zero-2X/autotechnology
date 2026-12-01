from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from modules.operations.browser_scheduler import BrowserScheduler, BrowserSchedulingError, clean_scheduling, worker_identity
from modules.operations.policy import OperationsPolicyStore, OperationsPolicyError
from modules.operations.content_queue import ContentQueue


def claim(service,account='a',platform='X',worker='local',config=None):
    return service.acquire(platform=platform,account_id=account,worker=worker,request_key='fixture',config=config)


@pytest.mark.parametrize('value',[True,0,21,1.5,'2',-1])
def test_invalid_capacity_is_rejected_without_saving(tmp_path,value):
    policy=OperationsPolicyStore(tmp_path/'policy.json')
    first=policy.replace({'browser_scheduling':{'total_active':3}})
    with pytest.raises(OperationsPolicyError):
        policy.replace({**first,'browser_scheduling':{'total_active':value}})
    assert policy.get()['browser_scheduling']['total_active']==3


@pytest.mark.parametrize('value',[[],{'unknown':1},{'platforms':[]},{'platforms':{' X':2}},{'workers':{'host':False}}])
def test_invalid_scheduling_shape(value):
    with pytest.raises(ValueError):clean_scheduling(value)


@pytest.mark.parametrize('value',['','has space','../escape','x'*65])
def test_worker_identity_is_explicit(value):
    with pytest.raises(ValueError):worker_identity(value)


def test_four_connections_cannot_exceed_capacity(tmp_path):
    path=tmp_path/'resources.db'
    services=[BrowserScheduler(path) for _ in range(4)]
    barrier=Barrier(4)
    def acquire(index):
        barrier.wait(timeout=10)
        try:return claim(services[index],str(index))
        except BrowserSchedulingError as error:assert error.code=='GLOBAL_CAPACITY'
    with ThreadPoolExecutor(4) as pool:
        assert len([x for x in pool.map(acquire,range(4)) if x])==2
    assert len(BrowserScheduler(path).snapshot(None,'local')['active'])==2


def test_legacy_unknown_worker_counts_against_current_worker_capacity(tmp_path):
    service=BrowserScheduler(tmp_path/'resources.db')
    service.observe(platform='X',account_id='legacy-account',job_id='legacy-job')
    assert not service.available('LinkedIn','new-account','node-b',{'total_active':5,'worker_active':1})['allowed']
    assert service.snapshot(None,'node-b')['counts']['worker']==1


def test_four_processes_compete_for_shared_browser_capacity(tmp_path):
    import json
    import os
    from pathlib import Path
    import subprocess
    import sys
    import sqlite3
    path=tmp_path/'resources.db';BrowserScheduler(path)
    with sqlite3.connect(path) as conn:conn.execute('CREATE TABLE fixture_barrier(worker TEXT PRIMARY KEY)')
    source="""
import json,sqlite3,sys,time
from modules.operations.browser_scheduler import BrowserScheduler,BrowserSchedulingError
path,index=sys.argv[1:];service=BrowserScheduler(path)
with sqlite3.connect(path,timeout=15) as conn:conn.execute('INSERT INTO fixture_barrier VALUES(?)',(index,))
deadline=time.monotonic()+20
while True:
 with sqlite3.connect(path,timeout=15) as conn:count=conn.execute('SELECT count(*) FROM fixture_barrier').fetchone()[0]
 if count==4:break
 if time.monotonic()>deadline:raise TimeoutError('fixture barrier')
 time.sleep(.02)
try:
 identity=service.acquire(platform='X',account_id='account-'+index,worker='local',request_key='process-'+index,config=None)
 service.bind(identity,'job-'+index);service.finish_handoff(identity)
 print(json.dumps({'claimed':True}))
except BrowserSchedulingError as exc:print(json.dumps({'claimed':False,'code':exc.code}))
"""
    processes=[]
    try:
        for index in range(4):
            processes.append(subprocess.Popen([sys.executable,'-c',source,str(path),str(index)],cwd=Path(__file__).resolve().parents[3],
                stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0))
        results=[]
        for process in processes:
            stdout,stderr=process.communicate(timeout=35);assert process.returncode==0,stderr
            results.append(json.loads(stdout))
        assert sum(r['claimed'] for r in results)==2
        assert {r['code'] for r in results if not r['claimed']}=={'GLOBAL_CAPACITY'}
    finally:
        for process in processes:
            if process.poll() is None:process.kill()
            process.communicate(timeout=10)
    assert len(BrowserScheduler(path).snapshot(None,'local')['active'])==2


def test_account_platform_and_worker_limits_are_independent(tmp_path):
    service=BrowserScheduler(tmp_path/'resources.db')
    config={'total_active':5,'platform_active':3,'worker_active':3,'platforms':{'X':1},'workers':{'node-a':1}}
    claim(service,worker='node-a',config=config)
    with pytest.raises(BrowserSchedulingError) as error:claim(service,worker='node-b',config=config)
    assert error.value.code=='ACCOUNT_BUSY'
    with pytest.raises(BrowserSchedulingError) as error:claim(service,account='b',worker='node-b',config=config)
    assert error.value.code=='PLATFORM_CAPACITY'
    with pytest.raises(BrowserSchedulingError) as error:claim(service,platform='LinkedIn',worker='node-a',config=config)
    assert error.value.code=='WORKER_CAPACITY'
    claim(service,platform='LinkedIn',worker='node-b',config=config)


def test_expired_unbound_preparation_fences_late_handoff(tmp_path):
    clock=[0]
    service=BrowserScheduler(tmp_path/'resources.db',clock=lambda:clock[0])
    old=claim(service)
    clock[0]=91
    new=claim(service)
    with pytest.raises(BrowserSchedulingError):service.bind(old,'old-job')
    service.bind(new,'new-job')
    assert service.snapshot(None,'local')['active'][0]['job_id']=='new-job'


def test_bound_unknown_never_expires_or_releases_on_probe_error(tmp_path):
    clock=[0]
    service=BrowserScheduler(tmp_path/'resources.db',clock=lambda:clock[0])
    identity=claim(service);service.bind(identity,'job')
    clock[0]=100000
    service.refresh(lambda row:{'job_id':'job','status':'submitted_unknown','runtime_state':'stopped'})
    assert not service.available('X','a','local',None)['allowed']
    def missing(row):raise FileNotFoundError()
    service.refresh(missing)
    assert len(service.snapshot(None,'local')['active'])==1
    service.refresh(lambda row:{'job_id':'wrong','browser_context_closed':True})
    assert len(service.snapshot(None,'local')['active'])==1
    service.refresh(lambda row:{'job_id':'job','status':'submitted_unknown','browser_context_closed':True})
    assert not service.snapshot(None,'local')['active']


@pytest.mark.parametrize('marker',['launch_not_started','browser_context_closed','resource_task_finished'])
def test_only_positive_worker_completion_releases(tmp_path,marker):
    service=BrowserScheduler(tmp_path/'resources.db')
    identity=claim(service);service.bind(identity,'job')
    service.refresh(lambda row:{'job_id':'job',marker:'true'})
    assert len(service.snapshot(None,'local')['active'])==1
    service.refresh(lambda row:{'job_id':'job',marker:True})
    assert not service.snapshot(None,'local')['active']


def test_manual_release_is_audited_bound_and_not_readopted(tmp_path):
    service=BrowserScheduler(tmp_path/'resources.db')
    service.observe(platform='X',account_id='a',job_id='legacy')
    row=service.snapshot(None,'local')['active'][0]
    with pytest.raises(ValueError):service.release_confirmed(row['id'],job_id='other',window_closed=True,reason='Window verified closed',actor_id='operator')
    with pytest.raises(ValueError):service.release_confirmed(row['id'],job_id='legacy',window_closed=False,reason='Window verified closed',actor_id='operator')
    for _ in range(2):service.release_confirmed(row['id'],job_id='legacy',window_closed=True,reason='Window verified closed',actor_id='operator')
    service.observe(platform='X',account_id='a',job_id='legacy')
    data=service.snapshot(None,'local')
    assert not data['active'] and len(data['events'])==1
    assert data['events'][0]['actor_id']=='operator'


def test_unbound_legacy_reservation_holds_capacity_without_invented_job_id(tmp_path):
    service=BrowserScheduler(tmp_path/'resources.db')
    for _ in range(2):service.observe(platform='X',account_id='a',job_id=None,request_key='legacy-unbound:content')
    row=service.snapshot(None,'local')['active'][0]
    assert row['job_id'] is None and row['legacy_unbound'] is True
    assert len(service.snapshot(None,'local')['active'])==1
    service.release_confirmed(row['id'],job_id=None,window_closed=True,reason='Legacy original window verified closed',actor_id='operator')
    service.observe(platform='X',account_id='a',job_id=None,request_key='legacy-unbound:content')
    assert not service.snapshot(None,'local')['active']


def test_legacy_scan_during_new_preparation_does_not_double_count(tmp_path):
    service=BrowserScheduler(tmp_path/'resources.db');identity=claim(service)
    service.observe(platform='X',account_id='a',job_id=None,request_key='legacy-unbound:content')
    assert len(service.snapshot(None,'local')['active'])==1
    service.bind(identity,'real-job');service.finish_handoff(identity)
    service.observe(platform='X',account_id='a',job_id='real-job')
    assert len(service.snapshot(None,'local')['active'])==1


def test_lowered_capacity_does_not_stop_existing_work(tmp_path):
    service=BrowserScheduler(tmp_path/'resources.db')
    first=claim(service);service.bind(first,'job-1')
    second=claim(service,'b');service.bind(second,'job-2')
    assert len(service.snapshot({'total_active':1},'local')['active'])==2
    assert not service.available('LinkedIn','c','local',{'total_active':1})['allowed']


def test_handoff_cannot_be_manually_released_before_spawn_finishes(tmp_path):
    service=BrowserScheduler(tmp_path/'resources.db')
    identity=claim(service);service.bind(identity,'job')
    command=dict(job_id='job',window_closed=True,reason='Original window verified closed',actor_id='operator')
    with pytest.raises(ValueError,match='交接'):service.release_confirmed(identity,**command)
    service.finish_handoff(identity)
    service.release_confirmed(identity,**command)
    assert not service.snapshot(None,'local')['active']


def test_dead_preparer_requires_explicit_window_confirmation_to_recover(tmp_path):
    service=BrowserScheduler(tmp_path/'resources.db')
    identity=claim(service);service.bind(identity,'job')
    service.release_confirmed(identity,job_id='job',window_closed=True,reason='Original preparer stopped and window closed',actor_id='operator',owner_stopped=True)
    assert not service.snapshot(None,'local')['active']


def test_queue_auto_assignment_skips_busy_account_but_keeps_manual_choice(tmp_path):
    service=BrowserScheduler(tmp_path/'resources.db');claim(service)
    queue=ContentQueue(tmp_path/'queue.db');policy=OperationsPolicyStore(tmp_path/'policy.json')
    state={'accounts':[{'id':x,'platform':'X','status':'connected'} for x in ('a','b')],'contents':[]}
    row={'platform':'X','requested_account':None,'content_id':'c'}
    assert queue.select_account(row,state,policy,scheduler=service)[0]['id']=='b'
    account,reasons=queue.select_account({**row,'requested_account':'a'},state,policy,scheduler=service)
    assert account is None and reasons


def test_same_timestamp_queue_rows_preserve_enqueue_order(tmp_path):
    queue=ContentQueue(tmp_path/'queue.db')
    ids=[queue.add({'id':f'c{i}','status':'ready','variants':[{'platform':'X','body':'fixture'}]},'X') for i in range(3)]
    with queue.connect() as db:db.execute("UPDATE queue SET created_at='2026-11-03T00:00:00Z'")
    assert [row['id'] for row in queue.rows()]==ids


def test_offline_restore_keeps_active_capacity_and_release_tombstones(tmp_path):
    import json
    from modules.operations.offline_backup import create_offline_backup, restore_offline_backup
    from adapters.platform_browser.reservations import BrowserPublishReservations
    source=tmp_path/'source';local=source/'.local';local.mkdir(parents=True)
    policy=OperationsPolicyStore(local/'operations-policy.json');policy.update_stop(paused=True,reason='Synthetic offline recovery')
    (local/'workflow-state.json').write_text(json.dumps({'state':{'accounts':[],'contents':[],'inbox':[],'tasks':[],'settings':{}},'revision':'fixture'}),encoding='utf-8')
    service=BrowserScheduler(local/'browser-resource-scheduler.sqlite3')
    service.observe(platform='X',account_id='a',job_id='old-job')
    old=service.snapshot(None,'local')['active'][0]
    service.release_confirmed(old['id'],job_id='old-job',window_closed=True,reason='Old original window verified closed',actor_id='operator')
    active=claim(service,'b');service.bind(active,'active-job');service.finish_handoff(active)
    reservations=BrowserPublishReservations(local/'browser-publish-reservations.sqlite3')
    reservations.reserve(('content','X','b'));reservations.attach_job(('content','X','b'),'active-job')
    reservations.record_status('active-job',{'job_id':'active-job','status':'submitted_unknown','requires_requery':True})
    create_offline_backup(source,tmp_path/'backup',offline=True)
    restored=tmp_path/'restored';restore_offline_backup(tmp_path/'backup',restored)
    recovered=BrowserScheduler(restored/'.local/browser-resource-scheduler.sqlite3')
    recovered.observe(platform='X',account_id='a',job_id='old-job')
    data=recovered.snapshot(None,'local')
    assert len(data['active'])==1 and data['active'][0]['job_id']=='active-job'
    assert len(data['events'])==1 and data['events'][0]['actor_id']=='operator'
    assert OperationsPolicyStore(restored/'.local/operations-policy.json').get()['emergency_stop'] is True
    assert not BrowserPublishReservations(restored/'.local/browser-publish-reservations.sqlite3').reserve(('content','X','b'))[0]
