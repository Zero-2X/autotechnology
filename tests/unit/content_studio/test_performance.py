from modules.content_studio.performance import LocalPerformanceStore, performance_targets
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
