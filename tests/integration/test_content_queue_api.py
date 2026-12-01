import json
from fastapi.testclient import TestClient
from apps.api.main import create_app
from modules.operations.policy import OperationsPolicyStore


def test_queue_distributes_once_and_obeys_pause_and_daily_limits(tmp_path,monkeypatch):
    monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH',tmp_path/'state.json')
    monkeypatch.setattr('apps.api.main.read_platform_session_status',lambda *a,**k:{'status':'connected'})
    monkeypatch.setattr('apps.api.main.read_browser_launch_status',lambda *a,**k:{'status':'publish_submitted'})
    calls=[]
    def launch(platform,account,**kwargs):calls.append(account);return {'job_id':'job-'+str(len(calls)),'status':'browser_starting'}
    monkeypatch.setattr('apps.api.main.launch_platform_session',launch)
    policy=OperationsPolicyStore(tmp_path/'policy.json')
    policy.replace({'allow_browser_submit':True,'default_limits':{'daily_publish':1,'weekly_publish':5},'automation_controls':{'continuous_publish_enabled':True}})
    client=TestClient(create_app(operations_policy_store=policy))
    approval={'reviewedAt':'now','platforms':['X'],**{k:True for k in ['facts_checked','style_checked','rights_checked','media_checked']}}
    contents=[{'id':f'c{i}','title':f'Note {i}','body':f'Body {i}','status':'ready','accountId':'a','approval':approval,'variants':[{'platform':'X','title':f'Note {i}','body':f'A different observation {i}'}]} for i in range(3)]
    assert client.put('/internal/console/state',json={'state':{'accounts':[{'id':a,'name':a,'status':'connected','platform':'X'} for a in ['a','b']],'contents':contents}}).status_code==200
    for c in contents:assert client.post('/internal/content/queue',json={'content_id':c['id'],'platform':'X'}).status_code==200
    client.post('/internal/content/queue:tick')
    policy.update_stop(paused=True);client.post('/internal/content/queue:tick');assert calls==['a']
    policy.update_stop(paused=False)
    client.post('/internal/content/queue:tick');client.post('/internal/content/queue:tick')
    assert calls==['a','b']
    rows=client.get('/internal/content/queue').json()['data']['items']
    assert [r['status'] for r in rows]==['outcome_unknown','outcome_unknown','queued']
    assert '上限' in rows[-1]['reason']
    assert client.post('/internal/content/queue',json={'content_id':'c0','platform':'X','account_id':'b'}).status_code==400


def test_recording_job_rejects_missing_import_and_invalid_plan(tmp_path,monkeypatch):
    monkeypatch.setattr('apps.api.main.PROJECT_ROOT',tmp_path)
    monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH',tmp_path/'state.json')
    client=TestClient(create_app(operations_policy_store=OperationsPolicyStore(tmp_path/'policy.json')))
    assert client.post('/internal/content/studio/recording-renders',json={'recording_id':'../../outside','scenes':[]}).status_code==400
    assert client.post('/internal/content/studio/recordings',content=b'not a movie').status_code==400


def test_completed_backlog_is_saved_once_without_browser(tmp_path,monkeypatch):
    import time
    from modules.content_studio.jobs import GenerationJobs
    from modules.content_studio.service import build_content_studio
    monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH',tmp_path/'state.json')
    app=create_app(operations_policy_store=OperationsPolicyStore(tmp_path/'policy.json'))
    app.state.content_generation_jobs=GenerationJobs(tmp_path/'content-generation.sqlite3',build_content_studio)
    client=TestClient(app)
    client.put('/internal/console/state',json={'state':{'accounts':[{'id':'a','name':'A','platform':'X'}],'contents':[]}})
    response=client.post('/internal/content/production-backlog',json={'account_id':'a','topics':['RAG 检索实验'],
        'command':{'source_text':'观察输入、错误输出和失败条件；对照实验尚未完成。','rights_basis':'own'}})
    assert response.status_code==200
    for _ in range(50):
        client.get('/internal/content/studio/jobs')
        state=client.get('/internal/console/state').json()['data']['state']
        if state['contents']:break
        time.sleep(.05)
    assert len(state['contents'])==1 and state['contents'][0]['status']=='review'
    client.get('/internal/content/studio/jobs')
    assert len(client.get('/internal/console/state').json()['data']['state']['contents'])==1
