from concurrent.futures import ThreadPoolExecutor

from adapters.platform_browser.reservations import BrowserPublishReservations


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


def test_operator_action_failure_is_retryable(tmp_path):
    store = BrowserPublishReservations(tmp_path / "browser-publish-reservations.sqlite3")
    key = ("CNT-1", "YouTube", "acct-youtube")
    store.reserve(key)
    store.attach_job(key, "yt-job-1")
    store.record_status("yt-job-1", {"status": "operator_action_required", "error": "login"})
    claimed, current = store.reserve(key)
    assert claimed is True
    assert current["state"] == "dispatching"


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
