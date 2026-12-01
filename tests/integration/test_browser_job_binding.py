import argparse
import asyncio
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
from threading import Event

import pytest

from adapters.platform_browser.operator import validate_browser_job, BrowserLaunchError, read_browser_launch_status, launch_platform_session, claim_session_dir
from adapters.platform_browser.operator import _write_status
from adapters.xiaohongshu.operator import launch_operator_session
from modules.media.workspace_references import WorkspaceMediaReferences
from packages.local_state.media_coordination import media_reference_guard


def runner(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parents[2]/'scripts'/name)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize('field,value',[('account_key','other'),('platform','TikTok'),('job_id','other-job'),('target','home')])
def test_mismatched_job_rejected(field,value):
    expected = dict(platform='抖音',account_key='acct-1',job_id='job-1',target='publish')
    with pytest.raises(BrowserLaunchError):
        validate_browser_job({**expected,field:value},**expected)


def test_runner_rejects_account_before_any_browser_launch(tmp_path,monkeypatch):
    module = runner('open-platform-session.py')
    monkeypatch.setattr(module,'_project_root',lambda:tmp_path)
    def forbidden():
        raise AssertionError('must not launch a browser')
    monkeypatch.setattr(module,'async_playwright',forbidden)
    job = tmp_path/'job.json'
    job.write_text(json.dumps(dict(platform='抖音',account_key='other',job_id='job-1',target='publish')))
    args = argparse.Namespace(platform='抖音',account_key='acct-1',job_id='job-1',target='publish',job=str(job),auto_publish=True)
    assert asyncio.run(module._run(args)) == 2
    assert read_browser_launch_status('抖音','job-1',tmp_path)['error'] == 'BROWSER_IDENTITY_MISMATCH'
    assert not (tmp_path/'.local/browser-accounts').exists()


def test_xhs_queued_foreign_job_stops_before_navigation(tmp_path):
    module = runner('open-xhs-session.py')
    job = tmp_path/'job.json'
    job.write_text(json.dumps({'account_key':'other','job_id':'job-1'}))
    with pytest.raises(ValueError,match='目标账号'):
        asyncio.run(module.handle_command(None,tmp_path,'acct-1',{'target':'publish','job_id':'job-1','job_path':str(job)}))
    assert not (tmp_path/'.local').exists()


def test_receipt_cannot_replace_the_job_account(tmp_path):
    directory = tmp_path/'.local/platform-browser-jobs/X/job-1'
    directory.mkdir(parents=True)
    (directory/'job.json').write_text(json.dumps({'job_id':'job-1','platform':'X','account_key':'acct-1','target':'publish'}))
    (directory/'status.json').write_text(json.dumps({'job_id':'job-1','platform':'X','account_key':'acct-2','status':'publish_submitted'}))
    with pytest.raises(BrowserLaunchError,match='原任务账号'):
        read_browser_launch_status('X','job-1',tmp_path)


def test_two_accounts_keep_their_own_publish_jobs_and_profiles(tmp_path, monkeypatch):
    calls = []
    def spawn(command, **kwargs):
        calls.append(command)
        return type('Process', (), {'pid':123})()
    monkeypatch.setattr('adapters.platform_browser.operator.subprocess.Popen',spawn)
    jobs = [launch_platform_session('X', account, target='publish', content={'title':account,'body':f'content for {account}'},root=tmp_path)
            for account in ('acct-1','acct-10')]
    assert jobs[0]['job_id'] != jobs[1]['job_id']
    assert claim_session_dir('X','acct-1',tmp_path) != claim_session_dir('X','acct-10',tmp_path)
    for account, command, result in zip(('acct-1','acct-10'),calls,jobs):
        assert command[command.index('--account-key')+1] == account
        job = json.loads(Path(command[command.index('--job')+1]).read_text(encoding='utf-8'))
        assert job['account_key'] == account
        assert job['body'] == f'content for {account}'
        assert read_browser_launch_status('X',result['job_id'],tmp_path)['account_key'] == account
        assert read_browser_launch_status('X',result['job_id'],tmp_path)['visibility_check'] == {
            'requested':'PLATFORM_DEFAULT','observed':None,'verified':False,'scope':'composer_only'}


@pytest.mark.parametrize('platform', ['X', '小红书'])
def test_browser_handoff_waits_for_media_scan_and_preserves_image_reference(tmp_path, monkeypatch, platform):
    uri = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jrZkAAAAASUVORK5CYII='
    digest = sha256(uri.encode()).hexdigest()
    local = tmp_path / '.local'
    scanner = WorkspaceMediaReferences(tmp_path)
    started = Event()
    spawned = Event()

    def spawn(*args, **kwargs):
        spawned.set()
        return type('Process', (), {'pid': 123})()

    monkeypatch.setattr('adapters.platform_browser.operator.subprocess.Popen', spawn)
    monkeypatch.setattr('adapters.xiaohongshu.operator._existing_profile_pid', lambda _: None)
    content = {'title': 'Fixture', 'body': 'Temporary job'}
    def launch():
        started.set()
        if platform == '小红书':
            return launch_operator_session('acct', target='publish', content={**content, 'cover_data_uri': uri}, root=tmp_path)
        return launch_platform_session('X', 'acct', target='publish', content={**content, 'media_assets': [{'data_uri': uri}]}, root=tmp_path)

    with ThreadPoolExecutor(max_workers=1) as pool:
        with media_reference_guard(local):
            before = scanner.collect()
            future = pool.submit(launch)
            assert started.wait(5)
            with pytest.raises(FutureTimeout):
                future.result(timeout=.3)
            assert not spawned.is_set()
            assert scanner.collect() == before
        result = future.result(timeout=10)

    assert spawned.is_set() and result['job_id']
    assert digest in scanner.collect().hashes


@pytest.mark.parametrize('status', ['submitting_publish', 'submitted_unknown', 'verification_required', 'publish_submitted', 'draft_prepared'])
def test_restart_does_not_replay_existing_submission(tmp_path, monkeypatch, status):
    module = runner('open-platform-session.py')
    monkeypatch.setattr(module, '_project_root', lambda: tmp_path)
    def forbidden():
        raise AssertionError('must not reopen or replay the old job')
    monkeypatch.setattr(module, 'async_playwright', forbidden)
    _write_status('X', 'job-1', {'status': status}, tmp_path)
    args = argparse.Namespace(platform='X', account_key='acct-1', job_id='job-1', target='publish', job=None, auto_publish=True)
    assert asyncio.run(module._run(args)) == 2
    assert read_browser_launch_status('X', 'job-1', tmp_path)['status'] == status


@pytest.mark.parametrize('status', ['submitting_publish', 'submitted_unknown', 'verification_required', 'publish_submitted', 'draft_prepared'])
def test_xhs_queue_cannot_replay_existing_submission(tmp_path, status):
    module = runner('open-xhs-session.py')
    module.update_job(tmp_path, 'job-1', status=status)
    assert asyncio.run(module.handle_command(None, tmp_path, 'acct-1', {'job_id': 'job-1', 'target': 'publish'})) == status
    assert module._job_status(tmp_path, 'job-1') == status


def test_xhs_corrupt_status_cannot_be_reset_by_restart(tmp_path, monkeypatch):
    module = runner('open-xhs-session.py')
    monkeypatch.setattr(module, '__file__', str(tmp_path / 'scripts/open-xhs-session.py'))
    path = tmp_path / '.local/xhs-launches/job-1.json'
    path.parent.mkdir(parents=True)
    path.write_text('{', encoding='utf-8')
    with pytest.raises(json.JSONDecodeError):
        asyncio.run(module.run_with_status('acct-1', 'publish', None, 'job-1', True))
    assert path.read_text(encoding='utf-8') == '{'


def test_submission_marker_is_durable_before_click_and_survives_runner_crash(tmp_path, monkeypatch):
    monkeypatch.setenv('WORKFLOW_MODE', 'development')
    monkeypatch.setenv('WORKFLOW_DEV_DIRECT_PUBLISH', '1')
    from types import SimpleNamespace
    from unittest.mock import AsyncMock
    module = runner('open-platform-session.py')
    monkeypatch.setattr(module, '_project_root', lambda: tmp_path)
    monkeypatch.setattr(module, '_installed_chromium', lambda: None)
    monkeypatch.setattr(module, '_wait_for_login', AsyncMock(return_value='synthetic workspace'))
    monkeypatch.setattr(module, '_click_first', AsyncMock(return_value=True))
    monkeypatch.setattr(module, '_fill_first', AsyncMock(return_value=True))
    monkeypatch.setattr(module, '_write_page_diagnostics', AsyncMock(return_value={}))
    page = SimpleNamespace(url='https://x.com/compose/post', goto=AsyncMock(), wait_for_timeout=AsyncMock())
    context = SimpleNamespace(pages=[page], close=AsyncMock())
    runtime = SimpleNamespace(chromium=SimpleNamespace(launch_persistent_context=AsyncMock(return_value=context)))
    class FakeRuntime:
        async def __aenter__(self): return runtime
        async def __aexit__(self, *args): return False
    monkeypatch.setattr(module, 'async_playwright', FakeRuntime)
    monkeypatch.setattr(module, 'OperationsPolicyStore', lambda _: SimpleNamespace(guard=lambda **_: {'allowed': True}))
    async def crash(*args, **kwargs):
        if kwargs.get('before_click'):
            kwargs['before_click']()
        assert read_browser_launch_status('X', 'job-1', tmp_path)['status'] == 'submitting_publish'
        raise RuntimeError('connection lost during click')
    monkeypatch.setattr(module, '_submit_first', crash)
    job = tmp_path / 'job.json'
    job.write_text(json.dumps({'platform': 'X', 'account_key': 'acct-1', 'job_id': 'job-1', 'target': 'publish', 'body': 'synthetic test'}))
    _write_status('X', 'job-1', {'status': 'browser_starting', 'auto_publish_allowed': True}, tmp_path)
    args = argparse.Namespace(platform='X', account_key='acct-1', job_id='job-1', target='publish', job=str(job), auto_publish=True)
    assert asyncio.run(module._run(args)) == 1
    result = read_browser_launch_status('X', 'job-1', tmp_path)
    assert result['status'] == 'submitted_unknown'
    assert result['requires_requery'] is True


@pytest.mark.parametrize(('changed', 'media_state'), [(False, None), (True, None), (False, 'verified'), (False, 'modified')])
def test_youtube_final_recheck_controls_the_actual_submit(tmp_path, monkeypatch, changed, media_state):
    monkeypatch.setenv('WORKFLOW_MODE', 'development')
    monkeypatch.setenv('WORKFLOW_DEV_DIRECT_PUBLISH', '1')
    from types import SimpleNamespace
    from unittest.mock import AsyncMock
    module = runner('open-platform-session.py')
    monkeypatch.setattr(module, '_project_root', lambda: tmp_path)
    monkeypatch.setattr(module, '_installed_chromium', lambda: None)
    for name in ('_click_first','_fill_first','_visible_locator'):
        monkeypatch.setattr(module, name, AsyncMock(return_value=True))
    video = tmp_path / 'fixture.mp4'
    original = b'synthetic video fixture'
    video.write_bytes(original)
    staged = []

    async def upload(page, selectors, path, **kwargs):
        if media_state:
            candidate = Path(path)
            assert candidate != video
            staged.append(candidate)
            video.write_bytes(b'!' * len(original))
            assert candidate.read_bytes() == original
        return True

    upload_video = AsyncMock(side_effect=upload)
    monkeypatch.setattr(module, '_upload_first', upload_video)
    monkeypatch.setattr(module, '_wait_for_login', AsyncMock(return_value='fixture'))
    monkeypatch.setattr(module, '_write_page_diagnostics', AsyncMock(return_value={}))
    monkeypatch.setattr(module, 'prepare_youtube_visibility', AsyncMock(return_value={'visibility':'PRIVATE','made_for_kids':False,'wizard_steps':2}))
    control = SimpleNamespace(wait_for=AsyncMock(), inner_text=AsyncMock(return_value='Video published'))
    if media_state == 'modified':
        control.wait_for.side_effect = lambda **kwargs: video.write_bytes(b'!' * len(original))
    control.first = control
    page = SimpleNamespace(url='https://studio.youtube.com/channel/fixture', goto=AsyncMock(), wait_for_timeout=AsyncMock(), locator=lambda _: control)
    context = SimpleNamespace(pages=[page], close=AsyncMock())
    runtime = SimpleNamespace(chromium=SimpleNamespace(launch_persistent_context=AsyncMock(return_value=context)))
    class FakeRuntime:
        async def __aenter__(self): return runtime
        async def __aexit__(self, *args):
            assert all(path.exists() for path in staged)
            return False
    monkeypatch.setattr(module, 'async_playwright', FakeRuntime)
    monkeypatch.setattr(module, 'OperationsPolicyStore', lambda _: SimpleNamespace(guard=lambda **_: {'allowed':True}))
    generic_submit = AsyncMock(side_effect=AssertionError('YouTube must use the verified button'))
    monkeypatch.setattr(module, '_submit_first', generic_submit)
    async def click(**kwargs):
        assert read_browser_launch_status('YouTube','job-1',tmp_path)['status']=='submitting_publish'
    submit = SimpleNamespace(click=AsyncMock(side_effect=click))
    final_check = {'requested':'PRIVATE','observed':'PRIVATE','verified':True,'scope':'composer_only'}
    verify = AsyncMock(side_effect=module.YouTubePreparationError('YOUTUBE_VISIBILITY_READBACK_MISMATCH')) if changed else AsyncMock(return_value=(submit,final_check))
    monkeypatch.setattr(module,'verify_youtube_visibility',verify)
    job=tmp_path/'job.json'
    payload = {'platform':'YouTube','account_key':'acct-1','job_id':'job-1','target':'publish','title':'fixture','body':'fixture','video_path':str(video),'youtube_options':{'visibility':'PRIVATE','made_for_kids':False}}
    if media_state:
        payload['video_integrity'] = {'sha256': sha256(original).hexdigest(), 'size_bytes': len(original)}
    job.write_text(json.dumps(payload))
    _write_status('YouTube','job-1',{'status':'browser_starting','auto_publish_allowed':True},tmp_path)
    args=argparse.Namespace(platform='YouTube',account_key='acct-1',job_id='job-1',target='publish',job=str(job),auto_publish=True)
    assert asyncio.run(module._run(args)) == (1 if media_state == 'modified' else 0)
    result=read_browser_launch_status('YouTube','job-1',tmp_path)
    if media_state == 'modified':
        assert result['error'] == 'BROWSER_VIDEO_INTEGRITY_FAILED' and result['submission_not_attempted']
        assert result['browser_context_closed'] and not result['requires_requery']
        upload_video.assert_not_awaited()
        verify.assert_not_awaited()
        submit.click.assert_not_awaited()
        return
    upload_video.assert_awaited_once()
    assert all(not path.exists() for path in staged)
    verify.assert_awaited_once()
    generic_submit.assert_not_called()
    if changed:
        submit.click.assert_not_called()
        assert result['status']=='operator_action_required'
        assert result['visibility_check']['verified'] is False
    else:
        submit.click.assert_awaited_once()
        assert result['status']=='publish_submitted'
        assert result['visibility_check']==final_check
