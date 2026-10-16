import time
import threading
from modules.content_studio.jobs import GenerationJobs


def wait(store,jid,status):
    deadline=time.monotonic()+5
    while time.monotonic()<deadline:
        job=store.get(jid)
        if job['status']==status:return job
        time.sleep(.02)
    raise AssertionError(store.get(jid))


def test_partial_batches_survive_failure_and_process_recovery(tmp_path):
    calls=[];fail=True
    def generate(command):
        calls.append(command['platforms'])
        if command['platforms']==['X'] and fail:raise RuntimeError('private upstream error')
        return {'variants':[{'platform':p,'body':'A concrete claim.'} for p in command['platforms']],'generation':{'request_id':str(len(calls))}}
    store=GenerationJobs(tmp_path/'jobs.sqlite3',generate)
    command={'topic':'Jev','platforms':['抖音','YouTube','X']}
    job=store.create(command,'a','内容');failed=wait(store,job['id'],'failed')
    assert len(failed['results'])==1 and 'private' not in str(failed['error'])
    assert store.create(command,'a','内容')['id']==job['id']
    with store.connect() as db:db.execute("UPDATE jobs SET status='running' WHERE id=?",(job['id'],))
    store.recover();assert store.get(job['id'])['status']=='interrupted'
    fail=False;store.resume(job['id']);completed=wait(store,job['id'],'completed')
    assert calls==[['抖音','YouTube'],['X'],['X']]
    assert completed['results'][0]['generation']['request_id']=='1'
    store.imported(job['id'],'c');assert store.get(job['id'])['imported_content_id']=='c'
    assert all(j['id']!=job['id'] for j in store.recent())
    assert store.create(command,'a','内容')['id']!=job['id']


def test_another_instance_cannot_recover_or_repeat_a_live_worker(tmp_path):
    entered=threading.Event();release=threading.Event();calls=[]
    def generate(command):
        calls.append(command);entered.set();release.wait(5)
        return {'variants':[{'platform':'X'}]}
    path=tmp_path/'jobs.sqlite3';first=GenerationJobs(path,generate)
    job=first.create({'topic':'Jev','platforms':['X']},'a','内容');assert entered.wait(3)
    second=GenerationJobs(path,generate);second.recover();second.resume(job['id'])
    assert second.get(job['id'])['status']=='running' and len(calls)==1
    release.set();wait(first,job['id'],'completed')
