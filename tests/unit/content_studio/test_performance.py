from modules.content_studio.performance import LocalPerformanceStore, performance_targets
from hashlib import sha256
from datetime import datetime, timedelta, timezone
import pytest


def target(account='a',post='p'):
    return {'content_id':'content-'+account,'account_id':account,'account_name':account,'platform':'抖音','post_id':post,'title':'Jev','audience':'普通读者','form':'场景故事'}


def test_metrics_keep_unknown_distinct_from_zero_and_do_not_merge_accounts(tmp_path):
    store=LocalPerformanceStore(tmp_path/'metrics.sqlite3');stamp='2026-10-15T01:00:00+08:00'
    first=store.record(target(),{'views':0},stamp)
    assert 'completion_pct' not in first['metrics'] and first['metrics']['views']==0
    assert store.record(target(),{'views':0},stamp)['id']==first['id']
    store.record(target('b','p2'),{'views':326,'completion_pct':9.54},stamp)
    assert len(store.observations())==2
    with pytest.raises(ValueError):store.record(target(),{'views':100},stamp)
    for metrics in ({'views':True},{'views':-1},{'likes':1.5},{'completion_pct':101},{'views':float('nan')},{}):
        with pytest.raises(ValueError):store.record(target(),metrics,stamp)


def test_targets_require_verified_post_and_matching_platform_account():
    state={'accounts':[{'id':'a','platform':'抖音'}],'contents':[{'id':'c','deliveries':{'抖音':{'status':'submitted','accountId':'a','externalId':'p'}}}]}
    assert performance_targets(state)==[]
    state['contents'][0]['deliveries']['抖音']['status']='verified'
    assert performance_targets(state)[0]['post_id']=='p'
    state['accounts'][0]['platform']='YouTube'
    assert performance_targets(state)==[]


def test_targets_reject_duplicate_jobs_and_posts_claimed_by_multiple_drafts():
    state = {'accounts': [{'id': 'a', 'platform': 'X'}], 'contents': [{'id': 'first'}, {'id': 'second'}]}

    def receipt(content, job, post):
        return {'content_id': content, 'platform': 'X', 'account_id': 'a', 'state': 'verified', 'job_id': job,
                'result': {'status': 'verified', 'requires_requery': False, 'job_id': job, 'external_id': post,
                           'verification_source': 'operator_confirmation',
                           'confirmation': {'confirmed_at': '2026-11-10T00:00:00Z'}}}

    first = receipt('first', 'one', 'post-1')
    assert [row['content_id'] for row in performance_targets(state, browser_receipts=[first])] == ['first']
    assert performance_targets(state, browser_receipts=[first, receipt('second', 'one', 'post-2')]) == []
    assert performance_targets(state, browser_receipts=[first, receipt('second', 'two', 'post-1')]) == []


def test_csv_batch_binds_each_observation_and_rolls_back_conflicting_append(tmp_path):
    store = LocalPerformanceStore(tmp_path / 'metrics.sqlite3')
    targets = [target('a'), target('b')]
    headers = 'content_id,platform,account_id,post_id,observed_at,views,completion_pct\n'
    options = {'actor_id': 'operator', 'evidence_note': 'Synthetic export fixture'}
    first = '\ufeff' + headers + 'content-a,抖音,a,p,2026-10-15T01:00:00+08:00,0,\ncontent-b,抖音,b,p,2026-10-15T01:00:00+08:00,326,9.54\n'
    result = store.import_csv(first, targets, **options)
    assert result == {'inserted': 2, 'replayed': 0, 'sha256': sha256(first.encode()).hexdigest()}
    assert store.import_csv(first, targets, **options)['replayed'] == 2
    saved = {row['account_id']: row for row in store.observations()}
    assert saved['a']['metrics'] == {'views': 0}
    assert saved['b']['metrics'] == {'views': 326, 'completion_pct': 9.54}
    assert saved['a']['observed_at'] == '2026-10-14T17:00:00+00:00'
    assert saved['b']['source'] == 'operator_csv_import'
    assert saved['b']['import_evidence'] == {'sha256': result['sha256'], 'actor_id': 'operator', 'line': 3}

    second = headers + 'content-a,抖音,a,p,2026-10-16T01:00:00+08:00,7,\ncontent-b,抖音,b,p,2026-10-14T17:00:00Z,999,\n'
    with pytest.raises(ValueError, match='第 3 行'):
        store.import_csv(second, targets, **options)
    assert {row['account_id']: row for row in store.observations()} == saved


@pytest.mark.parametrize('row', [
    'content-a,抖音,other,p,2026-10-15T01:00:00+08:00,1',
    'content-a,抖音,a,p,2026-10-15T01:00:00,1',
    'content-a,抖音,a,p,2026-10-15T01:00:00+08:00,1.5',
    'content-a,抖音,a,p,2026-10-15T01:00:00+08:00,',
    'content-a,抖音,a,p,2026-10-15T01:00:00+08:00,1,extra',
])
def test_csv_invalid_rows_are_rejected_before_writing(tmp_path, row):
    store = LocalPerformanceStore(tmp_path / 'metrics.sqlite3')
    csv_text = 'content_id,platform,account_id,post_id,observed_at,views\n' + row + '\n'
    with pytest.raises(ValueError, match='第 2 行'):
        store.import_csv(csv_text, [target()], actor_id='operator', evidence_note='Synthetic fixture')
    assert not store.path.exists()


def test_account_observation_history_is_not_limited_to_recent_panel(tmp_path):
    path = tmp_path / 'metrics.sqlite3'
    store = LocalPerformanceStore(path)
    item = target()
    start = datetime(2026, 11, 10, tzinfo=timezone.utc)
    end = start + timedelta(days=1)
    header = 'content_id,platform,account_id,post_id,observed_at,views\n'
    lines = [f'content-a,抖音,a,p,{(start + timedelta(minutes=i)).isoformat()},{i}\n' for i in range(500)]
    store.import_csv(header + ''.join(lines), [item], actor_id='operator', evidence_note='Fixture history')
    store.record(item, {'views': 0}, start.isoformat())
    before = path.read_bytes()
    assert len(list(store.account_observations('抖音', 'a', start.isoformat(), end.isoformat()))) == 501
    assert list(store.account_observations('抖音', 'other', start.isoformat(), end.isoformat())) == []
    assert path.read_bytes() == before


@pytest.mark.parametrize('second_row', ['other,12', '000123456789012345678,12', 'Total,12'])
def test_mapped_csv_requires_one_verified_post_per_row_in_selected_account(tmp_path, second_row):
    store = LocalPerformanceStore(tmp_path / 'metrics.sqlite3')
    post = '000123456789012345678'
    csv_text = f'Video ID,Video views\n{post},0\n{second_row}\n'
    config = {'account_id': 'a', 'platform': '抖音', 'observed_at': '2026-11-10T09:00:00+08:00',
              'columns': {'post_id': 'Video ID', 'views': 'Video views'}, 'report_window': {'kind': 'lifetime'}}
    with pytest.raises(ValueError, match='第 3 行'):
        store.import_csv(csv_text, [target('a', post), target('b', 'other')], actor_id='operator',
                         evidence_note='Synthetic creator export', export=config)
    assert not store.path.exists()
