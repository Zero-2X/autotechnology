from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
import sqlite3
import threading
import pytest

from adapters.platform_browser.reservations import BrowserPublishReservations
from packages.local_state.media_coordination import media_reference_guard


@pytest.mark.parametrize('operation',['reserve','attach','status','failure','confirm'])
def test_reservation_mutations_wait_for_media_reference_guard(tmp_path,operation):
    store=BrowserPublishReservations(tmp_path/'browser-publish-reservations.sqlite3')
    key=('content','X','account');attempt=store.reserve(key)[1]['attempt_id']
    if operation in {'status','confirm'}:store.attach_job(key,'job',attempt)
    actions={
        'reserve':lambda:store.reserve(('other','X','account')),
        'attach':lambda:store.attach_job(key,'job',attempt),
        'status':lambda:store.record_status('job',{'status':'submitted_unknown','requires_requery':True}),
        'failure':lambda:store.record_launch_failure(key,'fixture',attempt),
        'confirm':lambda:store.confirm_published('job',external_id='post-1',note='verified fixture',actor_id='fixture'),
    }
    def rows():
        with sqlite3.connect(store.path) as db:
            return db.execute('SELECT * FROM browser_publish_reservations ORDER BY content_id').fetchall()
    before=rows();started=threading.Event()
    def write():
        started.set();return actions[operation]()
    with ThreadPoolExecutor(max_workers=1) as pool:
        with media_reference_guard(tmp_path):
            future=pool.submit(write)
            assert started.wait(5)
            with pytest.raises(FutureTimeout):future.result(timeout=.3)
            assert rows()==before
        future.result(timeout=10)
    assert rows()!=before


def test_only_one_browser_publish_claim_survives_concurrent_requests(tmp_path):
    store = BrowserPublishReservations(tmp_path / "browser-publish-reservations.sqlite3")
    key = ("CNT-1", "X", "acct-x")
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: store.reserve(key)[0], range(4)))
    assert results.count(True) == 1
    assert store.get(key)["state"] == "dispatching"


def test_submitted_unknown_result_cannot_be_claimed_again(tmp_path):
    store = BrowserPublishReservations(tmp_path / "browser-publish-reservations.sqlite3")
    key = ("CNT-1", "LinkedIn", "acct-li")
    claimed, current = store.reserve(key)
    assert claimed is True
    store.attach_job(key, "li-job-1")
    store.record_status("li-job-1", {"status": "submitted_unknown", "requires_requery": True})
    assert store.get(key)["state"] == "submitted_unknown"
    claimed, current = store.reserve(key)
    assert claimed is False
    assert current["state"] == "submitted_unknown"


def test_operator_action_failure_needs_stopped_process_evidence(tmp_path, monkeypatch):
    store = BrowserPublishReservations(tmp_path / "browser-publish-reservations.sqlite3")
    key = ("CNT-1", "YouTube", "acct-youtube")
    store.reserve(key)
    store.attach_job(key, "yt-job-1")
    store.record_status("yt-job-1", {"status": "operator_action_required", "error": "login"})
    assert store.reserve(key)[0] is False
    monkeypatch.setattr('adapters.platform_browser.reservations.process_state', lambda record: 'stopped')
    claimed, current = store.reserve(key)
    assert claimed is True
    assert current["state"] == "dispatching"


def test_v2_orphan_reclaim_is_fenced_and_legacy_is_not_guessed(tmp_path, monkeypatch):
    import sqlite3
    store = BrowserPublishReservations(tmp_path/'claims.db')
    key = ('content','X','account')
    first = store.reserve(key)[1]
    assert not store.reserve(key)[0]

    monkeypatch.setattr('adapters.platform_browser.reservations.process_state', lambda record: 'stopped')
    claimed, second = store.reserve(key)
    assert claimed and first['attempt_id'] != second['attempt_id']
    with pytest.raises(ValueError):
        store.attach_job(key,'old-job',first['attempt_id'])
    store.record_launch_failure(key,'old error',first['attempt_id'])
    assert store.get(key)['state']=='dispatching'
    with sqlite3.connect(store.path) as db:
        db.execute('UPDATE browser_publish_reservations SET protocol_version=1')
    assert not store.reserve(key)[0]


def test_real_legacy_schema_migrates_without_losing_unknown_receipt(tmp_path):
    import json
    import sqlite3
    path=tmp_path/'legacy.db'
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE browser_publish_reservations(content_id TEXT,platform TEXT,account_id TEXT,state TEXT,job_id TEXT,result_json TEXT,PRIMARY KEY(content_id,platform,account_id))')
        db.execute('INSERT INTO browser_publish_reservations VALUES(?,?,?,?,?,?)',('c','X','a','submitted_unknown','original',json.dumps({'status':'submitted_unknown','requires_requery':True})))
    store=BrowserPublishReservations(path)
    legacy_bytes = path.read_bytes()
    assert store.list_records(read_only=True)[0]['job_id'] == 'original'
    assert path.read_bytes() == legacy_bytes
    old=store.get(('c','X','a'))
    assert old['protocol_version']==1 and old['job_id']=='original'
    assert old['result']['requires_requery'] is True
    assert store.reserve(('c','X','a'))[0] is False
    assert store.reserve(('new','X','a'))[1]['protocol_version']==2


def test_bound_launch_and_live_draft_cannot_be_reclaimed_on_timeout(tmp_path, monkeypatch):
    store=BrowserPublishReservations(tmp_path/'claims.db');key=('content','X','account')
    attempt=store.reserve(key)[1]['attempt_id'];store.attach_job(key,'job',attempt)
    store.record_launch_failure(key,'PID write failed',attempt)
    assert not store.reserve(key)[0]
    store.record_status('job',{'status':'draft_prepared'})
    monkeypatch.setattr('adapters.platform_browser.reservations.process_state', lambda record:'stopped')
    assert not store.reserve(key)[0]


def test_manual_confirmation_is_durable_and_late_errors_do_not_replace_evidence(tmp_path):
    store=BrowserPublishReservations(tmp_path/'claims.db');key=('content','X','account')
    store.reserve(key);store.attach_job(key,'job');store.record_status('job',{'status':'submitted_unknown'})
    confirmed=store.confirm_published('job',external_id='post-123',note='在对应账号的作品页面核实',actor_id='operator')
    store.record_status('job',{'status':'failed','external_id':'wrong','requires_requery':True})
    reopened=BrowserPublishReservations(store.path)
    assert reopened.get(key)['result']['confirmation']==confirmed['confirmation']
    assert reopened.get(key)['result']['external_id']=='post-123'
    assert reopened.get(key)['state']=='verified' and not reopened.reserve(key)[0]
    with pytest.raises(ValueError):
        reopened.confirm_published('job',external_id='different',note='不能覆盖已有记录',actor_id='other')


def test_old_no_launch_proof_is_cleared_when_same_job_is_observed_running(tmp_path, monkeypatch):
    store=BrowserPublishReservations(tmp_path/'claims.db');key=('content','X','account')
    store.reserve(key);store.attach_job(key,'job')
    store.record_status('job',{'status':'failed','launch_not_started':True})
    assert store.can_retry(store.get(key))
    store.record_status('job',{'status':'preparing','runner_pid':123,'runner_created_at':1})
    assert 'launch_not_started' not in store.get(key)['result']
    store.record_status('job',{'status':'failed'})
    monkeypatch.setattr('adapters.platform_browser.reservations.process_state',lambda record:'running')
    assert not store.reserve(key)[0]


def test_verification_challenge_blocks_duplicates_and_can_finish(tmp_path):
    store = BrowserPublishReservations(tmp_path / 'receipts.sqlite3')
    key = ('same-content', '抖音', 'account-a')
    store.reserve(key)
    store.attach_job(key, 'job-a')
    store.record_status('job-a', {'status': 'verification_required'})
    assert store.reserve(key)[0] is False
    store.record_status('job-a', {'status': 'publish_submitted'})
    assert store.get(key)['state'] == 'publish_submitted'
    assert store.reserve(key)[0] is False


def test_recovery_keeps_same_platform_accounts_independent(tmp_path):
    store = BrowserPublishReservations(tmp_path / 'receipts.sqlite3')
    for account in ('account-a', 'account-b'):
        key = ('same-content', 'X', account)
        assert store.reserve(key)[0]
        store.attach_job(key, 'job-' + account)
    records = store.list_records()
    assert {row['account_id']: row['job_id'] for row in records} == {
        'account-a': 'job-account-a', 'account-b': 'job-account-b'}


@pytest.mark.parametrize('first', ['submitting_publish', 'submitted_unknown', 'verification_required', 'publish_submitted'])
@pytest.mark.parametrize('later', ['failed', 'login_required', 'operator_action_required'])
def test_relogin_failure_never_releases_a_submission(tmp_path, first, later):
    store = BrowserPublishReservations(tmp_path / 'receipts.sqlite3')
    key = ('content-1', 'X', 'account-1')
    store.reserve(key)
    store.attach_job(key, 'job-1')
    store.record_status('job-1', {'status': first})
    store.record_status('job-1', {'status': later, 'requires_requery': False})
    assert store.reserve(key)[0] is False
    assert store.get(key)['state'] == ('publish_submitted' if first == 'publish_submitted' else 'submitted_unknown')


def test_risk_prompt_after_click_and_late_success_stay_nonretryable(tmp_path):
    store = BrowserPublishReservations(tmp_path / 'receipts.sqlite3')
    key = ('content-1', 'X', 'account-1')
    store.reserve(key)
    store.attach_job(key, 'job-1')
    store.record_status('job-1', {'status': 'operator_action_required', 'requires_requery': True})
    assert store.get(key)['state'] == 'submitted_unknown'
    assert store.reserve(key)[0] is False
    store.record_status('job-1', {'status': 'publish_submitted'})
    assert store.get(key)['state'] == 'publish_submitted'


def test_legacy_retryable_state_with_requery_flag_is_not_reclaimed(tmp_path):
    import json
    import sqlite3
    store = BrowserPublishReservations(tmp_path / 'receipts.sqlite3')
    key = ('content-1', 'X', 'account-1')
    store.reserve(key)
    with sqlite3.connect(store.path) as connection:
        connection.execute('UPDATE browser_publish_reservations SET state=?,result_json=?',
                           ('operator_action_required', json.dumps({'requires_requery': True})))
    assert store.reserve(key)[0] is False
