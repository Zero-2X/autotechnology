from modules.support.local_reply_generator import generate_local_reply, classify_comment


def test_low_risk_question_gets_reviewable_reply():
    result = generate_local_reply('怎么开始？', intent='question', risk='low', knowledge='问：怎么开始？\n答：先选择一个主题和一个目标账号。')
    assert result['requires_human'] is True
    assert result['human_review_reason']=='knowledge_evidence_required'
    assert '主题' in result['reply']


def test_unknown_question_does_not_get_an_unrelated_answer():
    result = generate_local_reply('你们的产品多少钱？', risk='low')
    assert result['requires_human'] is True
    assert result['reply'] is None


def test_complaint_cannot_bypass_handoff_with_low_risk_label():
    result = generate_local_reply('给我退款，否则投诉', risk='low')
    assert result['requires_human'] is True
    assert result['reply'] is None


def test_high_risk_is_escalated_without_reply():
    result = generate_local_reply('这是版权申诉', intent='copyright', risk='high')
    assert result == {'reply': None, 'requires_human': True, 'source': 'local-policy'}


def test_requesting_advice_is_not_mistaken_for_giving_feedback():
    assert classify_comment('想接 Jev，有什么建议？') == 'question'
    assert classify_comment('建议下次讲一个具体例子') == 'feedback'
    assert '记下' not in generate_local_reply('建议下次讲一个具体例子', intent='feedback')['reply']


def test_short_praise_does_not_trigger_a_product_brochure():
    for message in ('牛逼','NB！','666','厉害！'):
        assert classify_comment(message)=='encouragement'
        result=generate_local_reply(message,intent='encouragement',knowledge='Jev 用于分类、评分和路由。')
        assert result['reply']=='哈哈，谢谢～' and not result['requires_human']
    assert classify_comment('牛逼，那准确率是多少？')=='question'
