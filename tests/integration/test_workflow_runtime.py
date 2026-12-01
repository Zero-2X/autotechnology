import argparse
import asyncio
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient
import pytest

from apps.api.main import create_app
from adapters.platform_browser.operator import BrowserLaunchError, launch_platform_session, _write_status, read_browser_launch_status
from modules.operations import OperationsPolicyStore
from modules.operations.runtime import runtime_settings
from modules.iam.infrastructure.console_auth import ConsoleAuthStore


def load_runner(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parents[2] / 'scripts' / name)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def production(monkeypatch, tmp_path):
    monkeypatch.setattr('apps.api.main.PROJECT_ROOT', tmp_path)
    monkeypatch.setenv('WORKFLOW_MODE', 'production')
    monkeypatch.setenv('WORKFLOW_DEV_DIRECT_PUBLISH', '1')
    monkeypatch.setenv('COMMENT_AUTOMATION_ENABLED', '0')
    monkeypatch.setenv('PUBLISH_RECONCILIATION_ENABLED', '0')


def test_production_api_requires_approval_despite_inherited_dev_flag(tmp_path, monkeypatch, production):
    monkeypatch.setattr('apps.api.main.PROJECT_ROOT', tmp_path)
    monkeypatch.setattr('apps.api.main.CONSOLE_STATE_PATH', tmp_path / 'state.json')
    monkeypatch.setenv('OPENAI_API_KEY', 'synthetic-secret')
    def forbidden(*a, **kw):
        raise AssertionError('unapproved content must not launch a browser')
    monkeypatch.setattr('apps.api.main.launch_platform_session', forbidden)
    auth = ConsoleAuthStore(tmp_path / 'auth.sqlite3')
    auth.create_user('owner', 'synthetic runtime password', ['owner'])
    client = TestClient(create_app(operations_policy_store=OperationsPolicyStore(tmp_path / 'policy.json'), console_auth_store=auth))
    login = client.post('/internal/auth/login', json={'username': 'owner', 'password': 'synthetic runtime password'})
    client.headers['X-CSRF-Token'] = login.json()['data']['csrf_token']
    assert client.get('/internal/operations/runtime').json()['data'] == runtime_settings(tmp_path)
    assert 'synthetic-secret' not in client.get('/internal/operations/runtime').text
    assert client.get('/internal/operations/policy').json()['data']['development_direct_publish'] is False
    client.put('/internal/console/state', json={'state': {'accounts': [{'id': 'acct', 'platform': 'X'}], 'contents': [{'id': 'content', 'status': 'review', 'accountId': 'acct', 'body': 'fixture'}]}})
    response = client.post('/internal/platforms/X/browser:open', json={'target': 'publish', 'content_id': 'content', 'account': {'id': 'acct'}, 'auto_publish': True})
    assert response.status_code == 400
    assert response.json()['detail']['code'] == 'PUBLISH_CONTENT_APPROVAL_REQUIRED'
    with pytest.raises(BrowserLaunchError, match='开发'):
        launch_platform_session('X', 'acct', target='publish', content={'body': 'fixture'}, auto_publish=True, root=tmp_path)
    assert not (tmp_path / '.local/platform-browser-jobs').exists()


@pytest.mark.parametrize('comments,reconciliation', [(False, False), (True, False), (False, True), (True, True)])
def test_lifespan_uses_explicit_scheduler_configuration(tmp_path, monkeypatch, production, comments, reconciliation):
    monkeypatch.setenv('COMMENT_AUTOMATION_ENABLED', str(int(comments)))
    monkeypatch.setenv('PUBLISH_RECONCILIATION_ENABLED', str(int(reconciliation)))
    app = create_app(operations_policy_store=OperationsPolicyStore(tmp_path / 'policy.json'))
    async def exercise():
        # Inspect tasks before their first sleep. Never run a scheduler cycle.
        before = asyncio.all_tasks()
        async with app.router.lifespan_context(app):
            created = asyncio.all_tasks() - before
            names = {task.get_coro().__name__ for task in created}
            assert names == {'queue_loop'} | ({'comment_loop'} if comments else set()) | ({'reconcile_loop'} if reconciliation else set())
        assert all(task.done() for task in created)
    asyncio.run(exercise())


@pytest.mark.parametrize('worker_mode,job_mode', [('production', 'development'), ('development', 'production')])
def test_stale_job_permission_cannot_authorize_generic_production_submit(tmp_path, monkeypatch, worker_mode, job_mode):
    monkeypatch.setenv('WORKFLOW_MODE', worker_mode)
    monkeypatch.setenv('WORKFLOW_DEV_DIRECT_PUBLISH', '1')
    module = load_runner('open-platform-session.py')
    monkeypatch.setattr(module, '_project_root', lambda: tmp_path)
    monkeypatch.setattr(module, '_installed_chromium', lambda: None)
    for name in ('_click_first', '_fill_first', '_write_page_diagnostics', '_keep_open'):
        monkeypatch.setattr(module, name, AsyncMock(return_value=True))
    monkeypatch.setattr(module, '_wait_for_login', AsyncMock(return_value='fixture'))
    submit = AsyncMock(side_effect=AssertionError('production must not use dev direct'))
    monkeypatch.setattr(module, '_submit_first', submit)
    page = SimpleNamespace(url='https://x.com/compose/post', goto=AsyncMock(), wait_for_timeout=AsyncMock())
    context = SimpleNamespace(pages=[page], close=AsyncMock())
    class FakeBrowser:
        async def __aenter__(self): return SimpleNamespace(chromium=SimpleNamespace(launch_persistent_context=AsyncMock(return_value=context)))
        async def __aexit__(self, *args): return False
    monkeypatch.setattr(module, 'async_playwright', FakeBrowser)
    job = tmp_path / 'job.json'
    job.write_text(json.dumps({'platform': 'X', 'account_key': 'acct', 'job_id': 'job', 'target': 'publish', 'body': 'fixture', 'runtime_mode': job_mode}))
    _write_status('X', 'job', {'status': 'browser_starting', 'auto_publish_allowed': True}, tmp_path)
    args = argparse.Namespace(platform='X', account_key='acct', job_id='job', target='publish', job=str(job), auto_publish=True)
    assert asyncio.run(module._run(args)) == 0
    assert read_browser_launch_status('X', 'job', tmp_path)['status'] == 'draft_prepared'
    submit.assert_not_called()


@pytest.mark.parametrize('worker_mode', ['development', 'production'])
@pytest.mark.parametrize('approved,policy_allows', [(False, True), (True, False), (True, True)])
def test_xhs_production_rechecks_approval_and_preserves_authorized_submit(tmp_path, monkeypatch, worker_mode, approved, policy_allows):
    monkeypatch.setenv('WORKFLOW_MODE', worker_mode)
    monkeypatch.setenv('WORKFLOW_DEV_DIRECT_PUBLISH', '1')
    module = load_runner('open-xhs-session.py')
    monkeypatch.setattr(module, 'select_image_note', AsyncMock())
    page = SimpleNamespace(url='https://creator.xiaohongshu.com/publish/publish', screenshot=AsyncMock(), locator=lambda _: SimpleNamespace(inner_text=AsyncMock(return_value='synthetic')))
    monkeypatch.setattr(module, 'session_url', AsyncMock(return_value=page.url))
    submit = AsyncMock(return_value={'status': 'publish_submitted', 'requires_requery': True})
    monkeypatch.setattr(module, 'XiaohongshuDraftPreparer', lambda: SimpleNamespace(prepare=AsyncMock(return_value={'status': 'draft_prepared'}), submit_publish=submit))
    state_path = tmp_path / '.local/workflow-state.json'
    state_path.parent.mkdir()
    approval = {'reviewedAt': '2026-11-02', 'facts_checked': True, 'style_checked': True, 'rights_checked': True, 'media_checked': True, 'platforms': ['小红书']}
    state_path.write_text(json.dumps({'state': {'contents': [{'id': 'content', 'status': 'ready', 'approval': approval if approved else {}}]}}))
    store = OperationsPolicyStore(tmp_path / '.local/operations-policy.json')
    policy = store.get()
    policy['allow_browser_submit'] = policy_allows
    store.replace(policy)
    job = tmp_path / 'job.json'
    job.write_text(json.dumps({'job_id': 'job', 'account_key': 'acct', 'content_id': 'content', 'runtime_mode': 'production', 'title': 'fixture', 'body': 'fixture', 'hashtags': [], 'cover_path': str(tmp_path / 'synthetic.png')}))
    result = asyncio.run(module.prepare_publish(page, tmp_path, 'acct', str(job), 'job', True))
    if approved and policy_allows:
        assert result == 'publish_submitted'
        submit.assert_awaited_once()
    else:
        assert result != 'publish_submitted'
        submit.assert_not_called()
