import json

import pytest

from adapters.platform_browser.identity import BrowserIdentityError, account_directory, check_directory, matches_profile_process
from adapters.platform_browser.operator import BrowserLaunchError, session_dir, claim_session_dir, read_platform_session_status
from adapters.xiaohongshu.session import session_dir as xhs_dir, write_session_status
from adapters.xiaohongshu.operator import command_queue_path, enqueue_command


@pytest.mark.parametrize('key', ['..', '.', 'a/b', 'a\\b', 'NUL', 'con.txt', 'COM1', 'account.', ' account', 'account ', 'a\x00b'])
def test_invalid_identifiers_never_create_directories(tmp_path, key):
    with pytest.raises(ValueError):
        session_dir('抖音', key, tmp_path)
    with pytest.raises(ValueError):
        xhs_dir(key, tmp_path)
    assert not list(tmp_path.iterdir())


def test_new_long_case_unicode_and_reserved_namespace_ids_are_distinct(tmp_path):
    keys = ['a'*90+'x', 'a'*90+'y', 'Acct', 'acct', '中文账号']
    paths = [account_directory(tmp_path, '抖音', key) for key in keys]
    assert len({str(path).casefold() for path in paths}) == len(keys)
    assert account_directory(tmp_path, '抖音', paths[0].name) != paths[0]


def test_ordinary_legacy_path_and_publish_evidence_are_preserved(tmp_path):
    directory = session_dir('抖音', 'acct-douyin', tmp_path)
    assert directory.parts[-2:] == ('抖音', 'acct-douyin')
    directory.mkdir(parents=True)
    status = {'platform':'抖音','account_key':'acct-douyin','status':'connected','auth_evidence':'workspace','last_publish_job_id':'old-job'}
    path = directory / 'session.json'
    path.write_text(json.dumps(status))
    before = path.read_bytes()
    assert claim_session_dir('抖音', 'acct-douyin', tmp_path) == directory
    assert claim_session_dir('抖音', 'acct-douyin', tmp_path) == directory
    assert path.read_bytes() == before
    assert read_platform_session_status('抖音','acct-douyin',tmp_path)['last_publish_job_id'] == 'old-job'


def test_unusual_legacy_directory_requires_exact_record_to_reuse(tmp_path):
    key = 'A'*95
    old = tmp_path / key[:80]
    old.mkdir()
    (old/'session.json').write_text(json.dumps({'platform':'抖音','account_key':key}))
    assert account_directory(tmp_path,'抖音',key) == old
    assert account_directory(tmp_path,'抖音',key+'B') != old


def test_foreign_session_neither_returns_other_account_nor_gets_overwritten(tmp_path):
    path = session_dir('抖音','acct-1',tmp_path)
    path.mkdir(parents=True)
    record = path/'session.json'
    record.write_text(json.dumps({'account_key':'acct-2','platform':'抖音','status':'connected'}))
    before = record.read_bytes()
    with pytest.raises(BrowserLaunchError,match='目标账号'):
        read_platform_session_status('抖音','acct-1',tmp_path)
    with pytest.raises(BrowserLaunchError):
        claim_session_dir('抖音','acct-1',tmp_path)
    assert record.read_bytes() == before


def test_directory_owner_is_immutable_and_corruption_is_not_unbound(tmp_path):
    check_directory(tmp_path,'抖音','acct-1',claim=True)
    with pytest.raises(BrowserIdentityError):
        check_directory(tmp_path,'抖音','acct-2',claim=True)
    (tmp_path/'session-owner.json').write_text('{}')
    with pytest.raises(BrowserIdentityError):
        check_directory(tmp_path,'抖音','acct-1',claim=True)


def test_xhs_status_and_queue_follow_same_binding(tmp_path):
    key = '中文账号'
    base = tmp_path/'.local/browser-accounts'
    write_session_status(key,url='https://creator.xiaohongshu.com/',root=base)
    directory = xhs_dir(key,base)
    assert command_queue_path(key,tmp_path).stem == directory.name
    enqueue_command(key,{'target':'home'},tmp_path)
    queued = json.loads(command_queue_path(key,tmp_path).read_text(encoding='utf-8'))
    assert queued['account_key'] == key
    with pytest.raises(ValueError):
        enqueue_command(key,{'account_key':'other'},tmp_path)
    (directory/'session.json').write_text(json.dumps({'account_key':'other'}))
    with pytest.raises(ValueError):
        write_session_status(key,url='https://creator.xiaohongshu.com/',root=base)


def test_process_detection_never_confuses_prefix_accounts(tmp_path):
    directory = tmp_path/'account-1'
    assert matches_profile_process(['chrome',f'--user-data-dir={directory}'],directory)
    assert matches_profile_process(['chrome','--user-data-dir',str(directory)],directory)
    assert not matches_profile_process(['chrome',f'--user-data-dir={directory}0'],directory)
    assert not matches_profile_process(['chrome',f'--user-data-dir={directory}','--type=renderer'],directory)
    assert not matches_profile_process(['chrome',f'--user-data-dir={directory}',f'--user-data-dir={tmp_path}'],directory)


def test_case_variant_of_legacy_account_does_not_reuse_profile(tmp_path):
    old = tmp_path/'Acct'
    old.mkdir()
    (old/'session.json').write_text(json.dumps({'account_key':'Acct','platform':'抖音'}))
    assert account_directory(tmp_path,'抖音','Acct') == old
    assert str(account_directory(tmp_path,'抖音','acct')).casefold() != str(old).casefold()


def test_legacy_generic_hyphens_and_long_xhs_profile_are_preserved(tmp_path):
    old = tmp_path/'.local/browser-accounts/platforms/抖音/old'
    old.mkdir(parents=True)
    (old/'session.json').write_text(json.dumps({'platform':'抖音','account_key':'-old-'}))
    assert session_dir('抖音','-old-',tmp_path) == old
    key = 'x'*90
    xhs = tmp_path/key
    xhs.mkdir()
    (xhs/'session.json').write_text(json.dumps({'account_key':key}))
    assert xhs_dir(key,tmp_path) == xhs
