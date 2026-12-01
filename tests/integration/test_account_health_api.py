import json
from pathlib import Path

from fastapi.testclient import TestClient
import jsonschema
import pytest

from apps.api.main import create_app
from modules.operations import OperationsPolicyStore
from modules.iam.infrastructure.console_auth import ConsoleAuthStore


@pytest.fixture
def setup(tmp_path,monkeypatch):
    monkeypatch.setenv('WORKFLOW_MODE','production')
    monkeypatch.setattr('apps.api.main.PROJECT_ROOT',tmp_path)
    monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH',tmp_path/'state.json')
    (tmp_path/'state.json').write_text(json.dumps({'state':{'accounts':[{'id':'acct','name':'fixture','platform':'X'}]}}))
    policy=OperationsPolicyStore(tmp_path/'policy.json')
    policy.replace(policy.get())
    auth=ConsoleAuthStore(tmp_path/'auth.sqlite3')
    password='synthetic safety password'
    auth.create_user('owner',password,['owner'])
    auth.create_user('operator',password,['operator'])
    auth.create_user('editor',password,['editor'])
    app=create_app(operations_policy_store=policy,console_auth_store=auth)
    def client(role):
        value=TestClient(app)
        result=value.post('/internal/auth/login',json={'username':role,'password':password}).json()['data']
        value.headers['X-CSRF-Token']=result['csrf_token']
        return value
    return policy,client


def test_account_pause_resume_preserves_stop_and_reply_settings(setup):
    policy,client=setup
    operator=client('operator')
    snapshot=operator.get('/internal/operations/account-health').json()['data']
    schema=json.loads((Path(__file__).resolve().parents[2]/'packages/contracts/jsonschema/operations-safety.schema.json').read_text())
    jsonschema.validate(snapshot,schema)
    pause=operator.post('/internal/operations/accounts/acct/pause',json={'reason':'人工核对账号状态','expected_revision':snapshot['revision']})
    assert pause.status_code==200,pause.text
    assert pause.json()['data']['records'][0]['actions_blocked']
    policy.update_stop(paused=True,reason='并发停止')
    stale=operator.post('/internal/operations/accounts/acct/resume',json={'reason':'已经处理账号页面问题','expected_revision':pause.json()['data']['revision']})
    assert stale.status_code==409
    current=operator.get('/internal/operations/account-health').json()['data']
    resumed=operator.post('/internal/operations/accounts/acct/resume',json={'reason':'已经处理账号页面问题','expected_revision':current['revision']})
    assert resumed.status_code==200
    record=resumed.json()['data']['records'][0]
    assert record['health']['status']=='unknown' and record['enabled'] and not record['reply_enabled']
    assert resumed.json()['data']['emergency_stop']
    jsonschema.validate(resumed.json()['data'],schema)


def test_operator_can_stop_globally_but_owner_must_resume(setup):
    _,client=setup
    operator=client('operator');owner=client('owner');editor=client('editor')
    assert editor.post('/internal/operations/emergency-stop',json={'paused':True,'reason':'停止'}).status_code==403
    stop=operator.post('/internal/operations/emergency-stop',json={'paused':True,'reason':'紧急停止所有新动作'})
    assert stop.status_code==200
    revision=stop.json()['data']['revision']
    assert operator.post('/internal/operations/emergency-stop',json={'paused':False,'reason':'恢复','expected_revision':revision}).status_code==403
    assert owner.post('/internal/operations/emergency-stop',json={'paused':False,'reason':'恢复'}).status_code==409
    response=owner.post('/internal/operations/emergency-stop',json={'paused':False,'reason':'管理员恢复','expected_revision':revision})
    assert response.status_code==200 and not response.json()['data']['emergency_stop']


def test_stale_full_policy_put_cannot_clear_a_new_stop(setup):
    policy,client=setup
    owner=client('owner')
    stale=owner.get('/internal/operations/policy').json()['data']
    policy.update_stop(paused=True,reason='更新后的停止')
    response=owner.put('/internal/operations/policy',json=stale)
    assert response.status_code==409 and policy.get()['emergency_stop']
    assert owner.get('/internal/operations/account-health').json()['data']['events'][-1]['action']=='stop.activate'


def test_login_recovery_explicitly_disables_previously_configured_replies(setup):
    policy,client=setup
    policy.replace({**policy.get(),'allow_browser_reply':True,'reply_controls':{'accounts':{'acct':{'enabled':True,'content_ids':['post']}}}})
    observed=policy.observe_health('acct','login_required',reason='合成登录失效')
    assert observed['reply_controls']['accounts']['acct']['enabled']
    response=client('operator').post('/internal/operations/accounts/acct/resume',json={
        'reason':'已核对登录页面，回复将重新单独配置','expected_revision':observed['revision']})
    assert response.status_code==200,response.text
    assert not response.json()['data']['records'][0]['reply_enabled']
    assert not policy.guard(action='reply',account_key='acct',content_id='post')['allowed']
