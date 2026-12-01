import pytest
from adapters.platform_browser.reservations import BrowserPublishReservations
from modules.operations.browser_recovery import BrowserRecovery
from modules.operations.content_queue import ContentQueue


@pytest.mark.parametrize('failure',[OSError('missing'),ValueError('wrong identity')])
def test_unreadable_previous_job_remains_blocked_without_launch(tmp_path,failure):
    store=BrowserPublishReservations(tmp_path/'claims.db');key=('c','X','a')
    store.reserve(key);store.attach_job(key,'job')
    def unavailable(*a):raise failure
    records=BrowserRecovery(store,unavailable,unavailable).refresh()
    assert records[0]['status']=='submitted_unknown'
    assert records[0]['retryable'] is False
    assert not store.reserve(key)[0]


def test_queue_unknown_result_continues_to_same_job_and_preserves_manual_confirmation(tmp_path):
    queue=ContentQueue(tmp_path/'queue.db')
    content={'id':'c','status':'review','variants':[{'platform':'X','body':'fixture'}]}
    jid=queue.add(content,'X');queue.claim(jid,'a')
    queue.apply_browser_result(jid,{'job_id':'job','status':'submitted_unknown'})
    assert queue.rows()[0]['status']=='outcome_unknown'
    queue.apply_browser_result(jid,{'job_id':'job','status':'publish_submitted'})
    assert queue.rows()[0]['status']=='submitted'
    queue.apply_browser_result(jid,{'job_id':'job','status':'verified','external_id':'post','verification_source':'operator_confirmation','confirmation':{'actor_id':'operator'}})
    queue.apply_browser_result(jid,{'job_id':'job','status':'failed'})
    row=queue.rows()[0]
    assert row['status']=='verified' and row['result']['external_id']=='post'
    delivery=queue.overlay({'contents':[content]})['contents'][0]['deliveries']['X']
    assert delivery['jobId']=='job' and delivery['externalId']=='post'
    with pytest.raises(ValueError): queue.add(content,'X')
    with pytest.raises(ValueError): queue.apply_browser_result(jid,{'job_id':'foreign','status':'publish_submitted'})


def test_recovery_rejects_foreign_account_and_never_exposes_raw_urls(tmp_path):
    store=BrowserPublishReservations(tmp_path/'claims.db');key=('c','X','a')
    store.reserve(key);store.attach_job(key,'job')
    reader=lambda *a:{'status':'publish_submitted','account_key':'foreign','url':'https://fixture.invalid/?token=private'}
    row=BrowserRecovery(store,reader,reader).refresh()[0]
    assert row['status']=='submitted_unknown'
    assert 'private' not in str(row)


def test_partial_status_without_original_identity_is_not_a_success_receipt(tmp_path):
    store=BrowserPublishReservations(tmp_path/'claims.db');key=('c','X','a')
    store.reserve(key);store.attach_job(key,'job')
    reader=lambda *a:{'status':'publish_submitted'}
    assert BrowserRecovery(store,reader,reader).refresh()[0]['status']=='submitted_unknown'
