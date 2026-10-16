from modules.content_studio.editorial import editorial_issues
from modules.content_studio.service import build_content_studio, check_saved_content_quality


def draft(body):
    return {'variants':[{'platform':'小红书','title':'Jev','body':body}]}


def test_source_absence_and_personal_tests_are_not_inferred_from_an_excerpt():
    command={'source_text':'Jev 返回预定义选项。作者说：我们实测了速度。','rights_basis':'quotation'}
    issues=editorial_issues(draft('官方介绍没有实测数据。我实测了它，准确率99%。'),command)
    assert {i['code'] for i in issues}=={'source_absence_claim','unverified_experience','performance_number_without_source'}
    assert not editorial_issues(draft('本账号未做独立实测。输出规整，不保证正确。'),command)


def test_hypothetical_metrics_are_distinct_from_claims_and_units_must_match():
    command={'source_text':'样本数90，观察到延迟20毫秒。'}
    assert editorial_issues(draft('准确率90%。'),command)[0]['code']=='performance_number_without_source'
    assert not editorial_issues(draft('假设准确率90%，仍要查看错误样本。延迟20ms。'),command)


def test_saved_excerpt_and_current_text_recheck_can_clear_old_findings():
    command={'topic':'Jev','platforms':['小红书'],'source_url':'https://example.com/jev','source_text':'Jev 输出类型受约束。','rights_basis':'quotation'}
    output=build_content_studio(command,model_result={'canonical':{'title':'Jev','body':'一个分类输入与实验边界。'*20},'variants':draft('官方没有提供实测数据。')['variants']})
    assert output['source']['excerpt']==command['source_text']
    assert output['quality']['editorial_score']<=64
    assert output['quality']['score_band']=='blocked'
    saved={'title':'Jev','body':'输出按预设选项返回。面对模糊工单，检查实际输入和失败样本，明确人工复核边界。'*8,
        'variants':draft('格式能被程序接住，判断还要检查。')['variants'],'sourceRecord':output['source'],'generation':{'source':'model'}}
    result=check_saved_content_quality(saved)
    assert result['editorial_issues']==[] and 'editorial_issues_pending' not in result['risk_flags']
