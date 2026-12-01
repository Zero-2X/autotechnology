import json
import os
from concurrent.futures import ThreadPoolExecutor

import pytest

from adapters.platform_browser import state
from adapters.platform_browser.operator import _write_status, read_browser_launch_status
from adapters.xiaohongshu.session import write_session_status, read_session_status


def test_concurrent_updates_keep_both_receipt_and_refresh_fields(tmp_path):
    path = tmp_path / 'session.json'
    state.update_json(path, lambda _: {'count': 0, 'last_publish_status': 'submitted_unknown'})
    def refresh(index):
        state.update_json(path, lambda old: {**old, 'count': old['count'] + 1, f'refresh_{index}': True})
        assert isinstance(json.loads(path.read_text(encoding='utf-8')), dict)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(refresh, range(32)))
    result = json.loads(path.read_text(encoding='utf-8'))
    assert result['count'] == 32
    assert result['last_publish_status'] == 'submitted_unknown'
    assert all(result[f'refresh_{index}'] for index in range(32))


def test_replace_failure_preserves_original_and_cleans_temporary(tmp_path, monkeypatch):
    path = tmp_path / 'session.json'
    path.write_text('{"status":"submitted_unknown"}', encoding='utf-8')
    original = path.read_bytes()
    def fail(*args):
        raise OSError('simulated disk failure')
    monkeypatch.setattr(state.os, 'replace', fail)
    with pytest.raises(OSError, match='disk failure'):
        state.update_json(path, lambda _: {'status': 'connected'})
    assert path.read_bytes() == original
    assert not list(tmp_path.glob('*.tmp'))


@pytest.mark.parametrize('broken', ['{', '[]'])
def test_damaged_metadata_is_not_overwritten(tmp_path, broken):
    path = tmp_path / 'session.json'
    path.write_text(broken, encoding='utf-8')
    with pytest.raises(ValueError):
        state.update_json(path, lambda _: {'status': 'connected'})
    assert path.read_text(encoding='utf-8') == broken


def test_pid_reuse_is_detected_and_unknown_identity_stays_unknown():
    identity = state.runtime_identity(os.getpid())
    assert state.process_state(identity) == 'running'
    assert state.process_state({**identity, 'runner_created_at': identity['runner_created_at'] - 60}) == 'stopped'
    assert state.process_state({'pid': os.getpid()}) == 'unknown'


def test_process_permission_failure_is_not_treated_as_stopped(monkeypatch):
    def denied(pid):
        raise state.psutil.AccessDenied(pid)
    monkeypatch.setattr(state.psutil, 'Process', denied)
    record = {'runner_pid': 123, 'runner_created_at': 1, 'status': 'submitting_publish'}
    assert state.process_state(record) == 'unknown'
    assert state.recover_job(record) == record


@pytest.mark.parametrize('before,after', [
    ('browser_starting', 'failed'), ('preparing', 'failed'),
    ('submitting_publish', 'submitted_unknown'), ('verification_required', 'submitted_unknown'),
    ('draft_prepared', 'submitted_unknown'), ('publish_submitted', 'publish_submitted'),
])
def test_dead_process_has_conservative_recovery(before, after, monkeypatch):
    monkeypatch.setattr(state, 'process_state', lambda _: 'stopped')
    result = state.recover_job({'status': before})
    assert result['status'] == after
    if after == 'submitted_unknown':
        assert result['requires_requery'] is True
        assert result['recovery_action'] == 'check_previous_submission'


@pytest.mark.parametrize('before', ['submitting_publish', 'verification_required', 'submitted_unknown', 'publish_submitted'])
@pytest.mark.parametrize('after', ['login_required', 'failed', 'browser_starting'])
def test_receipt_survives_stale_failure_or_restart(tmp_path, before, after):
    _write_status('X', 'job-1', {'status': before, 'account_key': 'acct-1'}, tmp_path)
    _write_status('X', 'job-1', {'status': after, 'requires_requery': False}, tmp_path)
    result = read_browser_launch_status('X', 'job-1', tmp_path)
    assert result['status'] == ('publish_submitted' if before == 'publish_submitted' else 'submitted_unknown')
    assert result['requires_requery'] is True
    assert result['account_key'] == 'acct-1'


def test_explicit_no_click_can_return_to_manual_draft_but_not_clear_unknown():
    changes = {'status': 'draft_prepared', 'submission_not_attempted': True, 'requires_requery': False}
    assert state.merge_job({'status': 'submitting_publish'}, changes)['status'] == 'draft_prepared'
    assert state.merge_job({'status': 'submitted_unknown'}, changes)['status'] == 'submitted_unknown'
    assert state.merge_job({'status': 'draft_prepared'}, {'status': 'failed'})['status'] == 'submitted_unknown'


def test_relogin_and_closed_browser_preserve_receipt(tmp_path, monkeypatch):
    write_session_status('account-1', url='https://creator.xiaohongshu.com/publish', root=tmp_path,
                         last_publish_job_id='job-1', last_publish_status='submitted_unknown')
    write_session_status('account-1', url='https://creator.xiaohongshu.com/login', root=tmp_path)
    assert read_session_status('account-1', tmp_path)['status'] == 'login_required'
    write_session_status('account-1', url='https://creator.xiaohongshu.com/', root=tmp_path)
    monkeypatch.setattr(state, 'process_state', lambda _: 'stopped')
    result = read_session_status('account-1', tmp_path)
    assert result['last_publish_job_id'] == 'job-1'
    assert result['last_publish_status'] == 'submitted_unknown'
    assert result['browser_running'] is False
    assert result['recovery_action'] == 'check_previous_submission'
    assert '重新登录不会重新发布' in result['message']


def test_new_login_failure_cannot_erase_previous_publish():
    previous = {'last_publish_status': 'submitted_unknown', 'last_publish_job_id': 'publish-1'}
    result = state.merge_session(previous, {'status': 'login_required', 'last_publish_status': 'failed', 'last_publish_job_id': 'login-2'})
    assert result['status'] == 'login_required'
    assert result['last_publish_status'] == 'submitted_unknown'
    assert result['last_publish_job_id'] == 'publish-1'
