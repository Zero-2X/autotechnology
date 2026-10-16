import json
import time
from fastapi.testclient import TestClient
import apps.api.main as api
from modules.content_studio.jobs import GenerationJobs


def test_jobs_bind_account_ids_and_only_acknowledge_saved_matching_drafts(tmp_path,monkeypatch):
    path=tmp_path/'state.json';state={'accounts':[{'id':'a','platform':'X','name':'同名'},{'id':'b','platform':'X','name':'同名'}],'contents':[]}
    path.write_text(json.dumps({'state':state}),encoding='utf-8');monkeypatch.setattr(api,'CONSOLE_STATE_PATH',path)
    app=api.create_app();app.state.content_generation_jobs=GenerationJobs(tmp_path/'jobs.sqlite3',lambda cmd:{'variants':[{'platform':p} for p in cmd['platforms']]})
    client=TestClient(app);payload={'command':{'topic':'Jev','platforms':['X'],'private_unknown_field':'not stored'},'account_id':'a'}
    job=client.post('/internal/content/studio/jobs',json=payload).json()['data']
    assert client.post('/internal/content/studio/jobs',json=payload).json()['data']['id']==job['id']
    other=client.post('/internal/content/studio/jobs',json={**payload,'account_id':'b'}).json()['data']
    assert other['id']!=job['id']
    assert client.post('/internal/content/studio/jobs',json={**payload,'account_id':'同名'}).status_code==400
    deadline=time.monotonic()+5
    while time.monotonic()<deadline:
        record=client.get('/internal/content/studio/jobs/'+job['id']).json()['data']
        if record['status']=='completed':break
        time.sleep(.02)
    assert record['status']=='completed' and 'private_unknown_field' not in record['command']
    route='/internal/content/studio/jobs/'+job['id']+':imported'
    assert client.post(route,json={'content_id':'c'}).status_code==409
    state['contents']=[{'id':'c','accountId':'b','generation':{'job_id':job['id']}}]
    path.write_text(json.dumps({'state':state}),encoding='utf-8')
    assert client.post(route,json={'content_id':'c'}).status_code==409
    state['contents'][0].update(accountId='a',matrixAccountId='a');path.write_text(json.dumps({'state':state}),encoding='utf-8')
    assert client.post(route,json={'content_id':'c'}).status_code==409
    del state['contents'][0]['matrixAccountId'];path.write_text(json.dumps({'state':state}),encoding='utf-8')
    assert client.post(route,json={'content_id':'c'}).status_code==200
