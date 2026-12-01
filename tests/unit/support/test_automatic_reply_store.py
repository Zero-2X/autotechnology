from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta,timezone

import pytest

from modules.support.automatic_reply_store import AutomaticReplyStore


NOW=datetime(2026,11,3,2,0,tzinfo=timezone.utc)


def issue(store,account='a',thread='t',message='m',now=NOW):
    return store.issue(account_id=account,thread_id=thread,message_id=message,reply='Owned reply',
        context={'account_id':account,'thread_id':thread,'knowledge_core_id':'core','knowledge_core_version_id':'v','conversation_context_hash':'c'*64},
        evidence=[{'id':'evidence'}],now=now)


def claim(store,auth,account='a',thread='t',message='m',now=NOW,limit=10,interval=120):
    return store.claim(auth,account_id=account,thread_id=thread,message_id=message,reply='Owned reply',daily_limit=limit,
        interval_seconds=interval,timezone_name='Asia/Shanghai',now=now)


def test_only_bound_job_can_cross_click_boundary_and_unknown_outcome_never_releases(tmp_path):
    store=AutomaticReplyStore(tmp_path/'attempts.sqlite3');auth=issue(store)
    assert claim(store,auth)[0]
    assert store.attach_job(auth,'job-1')
    assert not store.attach_job(auth,'job-2')
    assert not store.begin_send(auth,'job-2',now=NOW)
    assert store.begin_send(auth,'job-1',now=NOW)
    assert not store.begin_send(auth,'job-1',now=NOW)
    assert not store.release_pre_click(auth,job_id='job-1')
    assert not claim(store,issue(store))[0]


def test_old_worker_cannot_release_or_click_a_new_claim_after_proven_preclick_failure(tmp_path):
    store=AutomaticReplyStore(tmp_path/'attempts.sqlite3');auth=issue(store)
    assert claim(store,auth)[0] and store.attach_job(auth,'old-job')
    assert not store.release_pre_click(auth)
    assert store.release_pre_click(auth,job_id='old-job')
    assert claim(store,auth)[0] and store.attach_job(auth,'new-job')
    assert not store.release_pre_click(auth,job_id='old-job')
    assert not store.begin_send(auth,'old-job',now=NOW)
    assert store.begin_send(auth,'new-job',now=NOW)


def test_claimed_authorization_expiring_in_queue_cannot_send(tmp_path):
    store=AutomaticReplyStore(tmp_path/'attempts.sqlite3');auth=issue(store)
    assert claim(store,auth)[0] and store.attach_job(auth,'job')
    assert not store.begin_send(auth,'job',now=NOW+timedelta(minutes=15))


def test_concurrent_message_claims_have_one_winner_and_accounts_are_separate(tmp_path):
    path=tmp_path/'attempts.sqlite3';store=AutomaticReplyStore(path)
    auths=[issue(store) for _ in range(12)]
    with ThreadPoolExecutor(max_workers=6) as pool:
        results=list(pool.map(lambda auth:claim(AutomaticReplyStore(path),auth),auths))
    assert sum(result[0] for result in results)==1
    assert claim(store,issue(store,account='b'),account='b')[0]


@pytest.mark.parametrize('account,thread,message,reason',[
    ('b','t','m','authorization_mismatch'),('a','other','m','authorization_mismatch'),('a','t','other','authorization_mismatch')])
def test_authorization_cannot_be_reused_with_another_identity(tmp_path,account,thread,message,reason):
    store=AutomaticReplyStore(tmp_path/'attempts.sqlite3');auth=issue(store)
    assert claim(store,auth,account,thread,message)==(False,reason)
    assert claim(store,auth)[0]


def test_limits_cooldown_and_local_day_boundary(tmp_path):
    store=AutomaticReplyStore(tmp_path/'attempts.sqlite3')
    assert claim(store,issue(store),limit=1)[0]
    assert claim(store,issue(store,message='m2'),message='m2',limit=1)==(False,'daily_reply_limit')
    second=issue(store,message='m3')
    assert claim(store,second,message='m3',now=NOW+timedelta(seconds=119))==(False,'thread_reply_cooldown')
    assert claim(store,second,message='m3',now=NOW+timedelta(seconds=120))[0]
    # 16:00 UTC is the next local day in Shanghai, even though the UTC date is unchanged.
    later=NOW.replace(hour=16)
    assert claim(store,issue(store,message='m4',now=later),message='m4',now=later,limit=1)[0]


def test_expired_authorization_and_proven_unlaunched_claim(tmp_path):
    store=AutomaticReplyStore(tmp_path/'attempts.sqlite3');auth=issue(store)
    assert claim(store,auth,now=NOW+timedelta(minutes=15))==(False,'authorization_expired')
    auth=issue(store)
    assert claim(store,auth)[0]
    assert store.release_pre_click(auth)
    assert claim(store,auth)[0]
