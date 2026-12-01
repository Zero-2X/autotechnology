from __future__ import annotations

from datetime import datetime, timezone

import pytest

from modules.operations import OperationsPolicyError, OperationsPolicyStore


NOW = datetime(2026, 9, 24, 10, 0, tzinfo=timezone.utc)


def test_policy_defaults_are_conservative_and_persist(tmp_path):
    store = OperationsPolicyStore(tmp_path / "operations-policy.json")
    policy = store.get()
    assert policy["emergency_stop"] is False
    assert policy["default_limits"] == {"daily_publish": 3, "weekly_publish": 15}
    saved = store.replace({**policy, "default_limits": {"daily_publish": 2, "weekly_publish": 8}})
    assert saved["updated_at"]
    reloaded = OperationsPolicyStore(tmp_path / "operations-policy.json")
    assert reloaded.get()["default_limits"] == {"daily_publish": 2, "weekly_publish": 8}


def test_guard_resolves_console_account_name_and_blocks_limit(tmp_path):
    store = OperationsPolicyStore(tmp_path / "operations-policy.json")
    store.replace({
        "default_limits": {"daily_publish": 1, "weekly_publish": 4},
        "accounts": {"acct-1": {"enabled": True, "limits": {"daily_publish": 1, "weekly_publish": 4}}},
    })
    state = {
        "accounts": [{"id": "acct-1", "name": "试点账号"}],
        "contents": [{"status": "published", "account": "试点账号", "publishedAt": "2026-09-24T08:00:00Z"}],
    }
    result = store.guard(action="prepare_publish", account_key="acct-1", state=state, now=NOW)
    assert result["allowed"] is False
    assert result["counts"]["today"] == 1
    assert "今日发布上限" in result["reasons"][0]


def test_emergency_stop_blocks_reply_and_invalid_policy_is_rejected(tmp_path):
    store = OperationsPolicyStore(tmp_path / "operations-policy.json")
    store.update_stop(paused=True, reason="人工排查")
    result = store.guard(action="reply", account_key="acct-1", now=NOW)
    assert result["allowed"] is False
    assert result["emergency_stop"] is True
    with pytest.raises(OperationsPolicyError):
        store.replace({"default_limits": {"daily_publish": 5, "weekly_publish": 2}})


def test_browser_side_effects_are_disabled_even_when_stop_is_off(tmp_path):
    store = OperationsPolicyStore(tmp_path / "operations-policy.json")
    assert store.guard(action="publish", account_key="acct-1", now=NOW)["allowed"] is False
    assert store.guard(action="reply", account_key="acct-1", now=NOW)["allowed"] is False
    assert store.guard(action="prepare_publish", account_key="acct-1", now=NOW)["allowed"] is True


def test_low_risk_reply_guard_requires_explicit_policy_switch(tmp_path):
    store = OperationsPolicyStore(tmp_path / "operations-policy.json")
    disabled = store.guard(action="reply", account_key="acct-1", now=NOW)
    assert disabled["allowed"] is False
    assert "网页自动回复未启用" in disabled["reasons"]
    store.replace({**store.get(), "allow_browser_reply": True})
    assert store.guard(action="reply", account_key="acct-1", now=NOW)["allowed"] is False
    store.replace({**store.get(), "reply_controls": {"accounts": {"acct-1": {"enabled": True}}}})
    enabled = store.guard(action="reply", account_key="acct-1", now=NOW)
    assert enabled["allowed"] is True


def test_development_direct_publish_skips_browser_toggle_but_keeps_stop(tmp_path):
    store = OperationsPolicyStore(tmp_path / "operations-policy.json")
    result = store.guard(action="publish", account_key="acct-1", now=NOW, development_direct_publish=True)
    assert result["allowed"] is True
    store.update_stop(paused=True, reason="演练")
    stopped = store.guard(action="publish", account_key="acct-1", now=NOW, development_direct_publish=True)
    assert stopped["allowed"] is False
    assert "演练" in stopped["reasons"]


def test_api_publish_is_separate_from_browser_submit_toggle(tmp_path):
    store = OperationsPolicyStore(tmp_path / "operations-policy.json")
    result = store.guard(action="publish_api", account_key="acct-1", now=NOW)
    assert result["allowed"] is True
    store.update_stop(paused=True, reason="人工排查")
    result = store.guard(action="publish_api", account_key="acct-1", now=NOW)
    assert result["allowed"] is False
    assert "人工排查" in result["reasons"]


def test_configured_hours_interval_and_quality_apply_in_development_mode(tmp_path):
    store = OperationsPolicyStore(tmp_path / 'policy.json')
    store.replace({**store.get(), 'automation_controls': {'publish_windows':['10:00-13:00'],
        'min_publish_interval_seconds':21600, 'minimum_editorial_score':75, 'quality_required':True}})
    state={'accounts':[{'id':'a','platform':'抖音'}], 'contents':[{'id':'draft','status':'review','accountId':'a',
        'quality':{'editorial_score':90,'risk_flags':[]}}]}
    allowed = store.guard(action='publish', account_key='a', content_id='draft', state=state,
        now=datetime(2026,10,14,3,0,tzinfo=timezone.utc), development_direct_publish=True)
    assert allowed['allowed']
    outside = store.guard(action='publish', account_key='a', content_id='draft', state=state,
        now=datetime(2026,10,14,0,0,tzinfo=timezone.utc), development_direct_publish=True)
    assert not outside['allowed'] and any('时段' in reason for reason in outside['reasons'])
    state['contents'][0]['quality']['editorial_score']=50
    blocked = store.guard(action='publish', account_key='a', content_id='draft', state=state,
        now=datetime(2026,10,14,3,0,tzinfo=timezone.utc), development_direct_publish=True)
    assert not blocked['allowed'] and any('质量' in reason for reason in blocked['reasons'])
    state['contents'][0]['quality']['editorial_score']=90
    state['contents'].append({'id':'prior','status':'submitted','accountId':'a','deliveries':{'抖音':{
        'accountId':'a','status':'submitted','submittedAt':'2026-10-14T02:00:00Z'}}})
    blocked = store.guard(action='publish', account_key='a', content_id='draft', state=state,
        now=datetime(2026,10,14,3,0,tzinfo=timezone.utc), development_direct_publish=True)
    assert not blocked['allowed'] and any('间隔' in reason for reason in blocked['reasons'])


def test_manual_platform_rule_applies_to_new_accounts_without_removing_export(tmp_path):
    store=OperationsPolicyStore(tmp_path/'policy.json')
    store.replace({**store.get(),'manual_only_platforms':['小红书']})
    state={'accounts':[{'id':'new-account','platform':'小红书'}]}
    result=store.guard(action='publish',account_key='new-account',state=state,development_direct_publish=True)
    assert not result['allowed'] and any('人工' in reason for reason in result['reasons'])


def test_reply_controls_require_selected_account_and_watched_content(tmp_path):
    store=OperationsPolicyStore(tmp_path/'policy.json')
    store.replace({**store.get(), 'allow_browser_reply':True,
        'reply_controls':{'accounts':{'a':{'enabled':True,'content_ids':['video']}}}})
    assert store.guard(action='reply',account_key='a',content_id='video')['allowed']
    assert not store.guard(action='reply',account_key='b',content_id='video')['allowed']
    assert not store.guard(action='reply',account_key='a',content_id='other')['allowed']
    with pytest.raises(OperationsPolicyError):
        store.replace({**store.get(),'reply_controls':{'poll_interval_seconds':30}})


def test_external_worker_pause_is_seen_by_running_api_store(tmp_path):
    path=tmp_path/'policy.json'
    api_store=OperationsPolicyStore(path)
    api_store.replace({**api_store.get(),'allow_browser_reply':True})
    worker_store=OperationsPolicyStore(path)
    worker_store.update_stop(paused=True,reason='平台风险提示')
    assert not api_store.guard(action='reply',account_key='a')['allowed']


def test_reply_window_uses_policy_timezone(tmp_path):
    store=OperationsPolicyStore(tmp_path/'policy.json')
    store.replace({**store.get(),'allow_browser_reply':True,'reply_controls':{
        'accounts':{'a':{'enabled':True,'content_ids':['post']}},'reply_windows':['09:00-21:00']}})
    assert store.guard(action='reply',account_key='a',content_id='post',now=datetime(2026,10,14,2,0,tzinfo=timezone.utc))['allowed']
    assert not store.guard(action='reply',account_key='a',content_id='post',now=datetime(2026,10,14,14,0,tzinfo=timezone.utc))['allowed']
