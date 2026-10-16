from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from modules.support.browser_reply_store import BrowserReplyStore

COMMENT = {'id': '123', 'video_id': '111', 'author': '来访者', 'text': '[一起加油]', 'reply_count': 0}
NOW = datetime(2026, 10, 14, 2, 0, tzinfo=timezone.utc)


def claim(store, account='a', cid='123', **kwargs):
    return store.claim(account, cid, '一起加油～', daily_limit=10, interval=120, timezone_name='Asia/Shanghai', now=NOW, **kwargs)


def test_concurrent_claim_and_restart_never_repeat_an_ambiguous_send(tmp_path):
    path = tmp_path / 'replies.db'
    store = BrowserReplyStore(path)
    store.ingest('a', 'post', COMMENT)
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(lambda _: claim(BrowserReplyStore(path)), range(6)))
    assert sum(result[0] for result in results) == 1
    store.update('a', '123', 'outcome_unknown')
    BrowserReplyStore(path).ingest('a', 'post', {**COMMENT, 'reply_count': 1})
    assert claim(BrowserReplyStore(path)) == (False, 'already_handled')
    assert store.comments()[0]['status'] == 'outcome_unknown'


def test_account_isolation_and_rate_limits_include_unknown_attempts(tmp_path):
    store = BrowserReplyStore(tmp_path / 'replies.db')
    for account in ('a', 'b'): store.ingest(account, 'post', COMMENT)
    assert claim(store)[0] and claim(store, 'b')[0]
    store.ingest('a', 'post', {**COMMENT, 'id': '456'})
    assert claim(store, cid='456') == (False, 'reply_interval')
    later = NOW + timedelta(minutes=3)
    assert store.claim('a', '456', '谢谢', daily_limit=1, interval=120, timezone_name='Asia/Shanghai', now=later) == (False, 'daily_reply_limit')
    assert len(store.comments()) == 3


def test_job_claim_is_account_scoped(tmp_path):
    store = BrowserReplyStore(tmp_path / 'replies.db')
    assert store.start_job('j1', 'a')
    assert not store.start_job('j2', 'a')
    assert store.start_job('j3', 'b')
    store.update_job('j1', 'completed')
    assert store.start_job('j2', 'a')
