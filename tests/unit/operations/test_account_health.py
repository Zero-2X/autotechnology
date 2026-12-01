from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
import subprocess
import sys
from pathlib import Path

import pytest

from modules.operations import OperationsPolicyStore, OperationsPolicyError
from modules.operations.account_health import health_report, ensure_browser_action, observe_browser_health, OperationBlocked


def test_concurrent_account_observations_keep_global_stop_and_all_accounts(tmp_path):
    path=tmp_path/'policy.json'
    api=OperationsPolicyStore(path);api.replace(api.get())
    stale=api.get()
    api.update_stop(paused=True,reason='人工排查')
    def observe(index):
        OperationsPolicyStore(path).observe_health(f'account-{index}','restricted',reason='平台风险提示')
    with ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(observe,range(12)))
    saved=api.get()
    assert saved['emergency_stop'] and len(saved['accounts'])==12
    assert all(not row['enabled'] for row in saved['accounts'].values())
    with pytest.raises(OperationsPolicyError) as error:api.replace(stale)
    assert error.value.code=='POLICY_CONFLICT'
    assert saved['revision']==14 and len(saved['safety_events'])==14


def test_risk_pause_is_sticky_and_resume_does_not_enable_replies(tmp_path):
    store=OperationsPolicyStore(tmp_path/'policy.json')
    store.replace({**store.get(),'allow_browser_reply':True,'reply_controls':{'accounts':{'acct':{'enabled':True,'content_ids':['post']}}}})
    risk=store.observe_health('acct','restricted',reason='平台风险提示')
    assert not store.guard(action='publish',account_key='acct',development_direct_publish=True)['allowed']
    assert not store.guard(action='scan',account_key='acct')['allowed']
    store.observe_health('acct','healthy',reason='已登录')
    assert store.get()['accounts']['acct']['health']['status']=='restricted'
    forged=deepcopy(store.get());forged['accounts']['acct']['health']['status']='unknown'
    with pytest.raises(OperationsPolicyError):store.replace(forged)
    restored=store.resume_account('acct',reason='已经核对平台页面并处理原因',actor_id='operator',expected_revision=risk['revision'])
    assert restored['accounts']['acct']['enabled']
    assert restored['accounts']['acct']['health']['status']=='unknown'
    assert restored['reply_controls']['accounts']['acct']['enabled'] is False
    assert restored['safety_events'][-1]['actor_id']=='operator'


def test_atomic_write_failure_keeps_pause_and_does_not_reset_file(tmp_path,monkeypatch):
    path=tmp_path/'policy.json';store=OperationsPolicyStore(path)
    store.update_stop(paused=True,reason='保持停止')
    original=path.read_bytes()
    def fail(*a):raise OSError('synthetic disk error')
    monkeypatch.setattr('infra.foundation.local_json.os.replace',fail)
    with pytest.raises(OperationsPolicyError):store.observe_health('acct','restricted',reason='风险提示')
    assert path.read_bytes()==original
    assert store.get()['emergency_stop'] is True


@pytest.mark.parametrize('status',['login_required','verification_required','unknown'])
def test_explicit_recovery_disables_previously_enabled_replies_for_every_health_state(tmp_path,status):
    store=OperationsPolicyStore(tmp_path/'policy.json')
    store.replace({**store.get(),'allow_browser_reply':True,'reply_controls':{'accounts':{'acct':{'enabled':True,'content_ids':['post']}}}})
    observed=store.observe_health('acct',status,reason='合成页面观察')
    assert observed['reply_controls']['accounts']['acct']['enabled']
    restored=store.resume_account('acct',reason='已核对账号页面并准备重新设置回复',expected_revision=observed['revision'])
    assert restored['accounts']['acct']['enabled'] and restored['accounts']['acct']['health']['status']=='unknown'
    assert not restored['reply_controls']['accounts']['acct']['enabled']
    assert not store.guard(action='reply',account_key='acct',content_id='post')['allowed']


def test_missing_or_corrupt_policy_never_reconstructs_from_browser_observation(tmp_path):
    root=tmp_path
    revision=ensure_browser_action(root,'acct','prepare_publish')['revision']
    path=root/'.local/operations-policy.json'
    path.unlink()
    observe_browser_health(root,'acct','healthy','页面已登录')
    assert not path.exists()
    with pytest.raises(OperationBlocked):ensure_browser_action(root,'acct','publish',development_direct=True,minimum_revision=revision)
    path.write_text('{',encoding='utf-8')
    with pytest.raises(OperationBlocked):ensure_browser_action(root,'acct','scan')
    assert path.read_text()=='{'
    path.write_text('{}',encoding='utf-8')
    with pytest.raises(OperationsPolicyError):OperationsPolicyStore(path).get()
    with pytest.raises(OperationsPolicyError):OperationsPolicyStore(path).observe_health('acct','healthy',reason='不应重建')
    assert path.read_text()=='{}'


def test_new_publish_checkpoint_requires_original_saved_content(tmp_path):
    revision=ensure_browser_action(tmp_path,'acct','prepare_publish')['revision']
    with pytest.raises(OperationBlocked):
        ensure_browser_action(tmp_path,'acct','publish',content_id='missing',minimum_revision=revision,development_direct=True)


@pytest.mark.parametrize('saved',[[],{'state':None},{'state':{'contents':None}},{'state':{'accounts':{}}}])
def test_malformed_workflow_snapshot_blocks_before_browser_action(tmp_path,saved):
    path=tmp_path/'.local/workflow-state.json';path.parent.mkdir()
    path.write_text(json.dumps(saved),encoding='utf-8')
    with pytest.raises(OperationBlocked):ensure_browser_action(tmp_path,'acct','scan')


def test_final_guard_includes_durable_delivery_missing_from_console_snapshot(tmp_path):
    from modules.operations.content_queue import ContentQueue
    policy=OperationsPolicyStore(tmp_path/'.local/operations-policy.json')
    revision=policy.replace({**policy.get(),'default_limits':{'daily_publish':1,'weekly_publish':1}})['revision']
    content={'id':'current','status':'ready','variants':[{'platform':'X'}]}
    state={'accounts':[{'id':'acct','platform':'X'}],'contents':[content]}
    (tmp_path/'.local/workflow-state.json').write_text(json.dumps({'state':state}),encoding='utf-8')
    queue=ContentQueue(tmp_path/'.local/content-publish-queue.sqlite3')
    own=queue.add(content,'X','acct');assert queue.claim(own,'acct')
    assert ensure_browser_action(tmp_path,'acct','publish',content_id='current',minimum_revision=revision,development_direct=True)['allowed']
    previous=queue.add({'id':'previous','status':'ready','variants':[{'platform':'X'}]},'X','acct')
    assert queue.claim(previous,'acct');queue.update(previous,'submitted')
    with pytest.raises(OperationBlocked,match='今日发布上限'):
        ensure_browser_action(tmp_path,'acct','publish',content_id='current',minimum_revision=revision,development_direct=True)


def test_account_platform_restriction_applies_even_when_content_has_same_id(tmp_path):
    store=OperationsPolicyStore(tmp_path/'policy.json')
    store.replace({**store.get(),'manual_only_platforms':['X']})
    assert not store.guard(action='publish',account_key='same',content_id='same',
        state={'accounts':[{'id':'same','platform':'X'}]},development_direct_publish=True)['allowed']


def test_own_dispatch_claim_does_not_count_as_an_already_published_post(tmp_path):
    store=OperationsPolicyStore(tmp_path/'policy.json')
    store.replace({**store.get(),'default_limits':{'daily_publish':1,'weekly_publish':1}})
    state={'accounts':[{'id':'acct','platform':'X'}],'contents':[{'id':'current','status':'ready','deliveries':{'X':{'accountId':'acct','status':'dispatching'}}}]}
    assert store.guard(action='publish',account_key='acct',content_id='current',state=state,development_direct_publish=True)['allowed']
    state['contents'].append({'id':'prior','status':'published','accountId':'acct'})
    assert not store.guard(action='publish',account_key='acct',content_id='current',state=state,development_direct_publish=True)['allowed']


def test_report_has_explicit_unknown_observation_and_keeps_stop_separate(tmp_path):
    store=OperationsPolicyStore(tmp_path/'policy.json')
    policy=store.update_stop(paused=True,reason='排查')
    report=health_report(policy,{'accounts':[{'id':'acct','name':'fixture','platform':'X','status':'connected'}]})
    row=report['records'][0]
    assert row['health']['status']=='unknown' and row['health']['observed_at'] is None
    assert row['actions_blocked']


def test_pre_click_stop_can_release_only_an_unattempted_reply_claim(tmp_path):
    from modules.support.browser_reply_store import BrowserReplyStore
    store=BrowserReplyStore(tmp_path/'replies.db')
    comment={'id':'comment','video_id':'video','author':'synthetic','text':'fixture'}
    store.ingest('acct','content',comment)
    assert store.claim('acct','comment','reply',daily_limit=1,interval=120,timezone_name='UTC')[0]
    assert store.release_unattempted('acct','comment')
    assert store.comments()[0]['attempted_at'] is None
    assert store.claim('acct','comment','reply',daily_limit=1,interval=120,timezone_name='UTC')[0]
    store.update('acct','comment','outcome_unknown')
    assert not store.release_unattempted('acct','comment')


def test_separate_processes_merge_health_changes_without_releasing_stop(tmp_path):
    path=tmp_path/'policy.json'
    store=OperationsPolicyStore(path);store.update_stop(paused=True,reason='保留全局暂停')
    code="from pathlib import Path; import sys; from modules.operations import OperationsPolicyStore; OperationsPolicyStore(Path(sys.argv[1])).observe_health(sys.argv[2],'restricted',reason='synthetic platform warning')"
    def write(index):
        return subprocess.run([sys.executable,'-c',code,str(path),f'acct-{index}'],cwd=Path(__file__).resolve().parents[3],capture_output=True,text=True,encoding='utf-8',timeout=30)
    with ThreadPoolExecutor(max_workers=3) as pool:
        results=list(pool.map(write,range(3)))
    assert all(result.returncode==0 for result in results),[result.stderr for result in results]
    policy=store.get()
    assert policy['emergency_stop'] and len(policy['accounts'])==3
    assert policy['revision']==4
