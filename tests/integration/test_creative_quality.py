from fastapi.testclient import TestClient
from apps.api.main import create_app
from modules.content_studio.service import build_content_studio, ContentStudioError
import pytest


def test_production_plan_keeps_scene_text_separate_from_pending_images():
    scene = {'duration_seconds': 7, 'voiceover': '格式规整，也可能选错。', 'on_screen': '格式对，判断呢？', 'visual_prompt': 'An ambiguous envelope between trays'}
    result = build_content_studio({'topic': 'Jev', 'platforms': ['抖音'], 'audience_type': 'developer', 'visual_style': 'comic', 'video_style':'image_sequence', 'narration_mode':'script'},
        model_result={'canonical': {'title': 'Jev', 'body': '一个分类输入与输出约束的例子。'},
            'variants': [{'platform': '抖音', 'title': '格式对，判断呢？', 'body': '用错误样本验证。', 'storyboard': [scene]}]})
    assert result['variants'][0]['storyboard'][0] == scene
    assert result['creative_brief']['audience_type'] == 'developer'
    assert result['image_requests'][-1]['status'] == 'pending'
    assert result['image_requests'][-1]['caption'] == scene['on_screen']
    assert result['image_requests'][-1]['request_id'].startswith('imgreq-')
    assert result['image_requests'][-1]['tool'] == 'codex_builtin_imagegen'
    assert result['image_requests'][-1]['model_confirmed'] is False
    assert len({request['request_id'] for request in result['image_requests']}) == len(result['image_requests'])
    assert result['media_assets'][0]['source'] == 'placeholder_svg'
    with pytest.raises(ContentStudioError):
        build_content_studio({'topic': 'Jev', 'visual_style': 'external-image-api'})


def test_template_reply_is_rewritten_once_before_returning_to_worker(monkeypatch):
    calls = []
    def generate(**kwargs):
        calls.append(kwargs)
        return {'reply': '亲亲，感谢您对 Jev 的关注，希望以上解答对您有帮助。' if len(calls) == 1 else '它主要让输出按预设选项来。选得准不准，还得拿具体任务测。', 'requires_human': False}
    monkeypatch.setattr('apps.api.main.generate_structured', generate)
    data = TestClient(create_app()).post('/internal/support/replies:generate', json={'message': 'Jev 是不是更准？', 'knowledge': 'Jev 输出类型受约束；正确性需要业务数据验证。'}).json()['data']
    assert len(calls) == 2 and calls[1]['purpose'] == 'support_reply_rewrite'
    assert data['editorial_rewrite'] is True and data['requires_human'] is True
    assert data['human_review_reason']=='knowledge_evidence_required'
    assert data['reply']=='它主要让输出按预设选项来。选得准不准，还得拿具体任务测。'


def test_negative_guarantee_is_answerable_but_unverified_promise_is_not(monkeypatch):
    client = TestClient(create_app())
    for reply, human in [('不能保证每次判断正确。要用业务样本验证。', False), ('保证判断绝对正确。', True)]:
        monkeypatch.setattr('apps.api.main.generate_structured', lambda **kwargs: {'reply': reply, 'requires_human': False})
        data = client.post('/internal/support/replies:generate', json={'message': '每次都正确吗？', 'knowledge': '不能保证正确。'}).json()['data']
        assert data['requires_human'] is True
        if not human: assert data['reply']==reply and data['human_review_reason']=='knowledge_evidence_required'
        if human: assert data['reply'] is None


def test_thanks_gets_a_contextual_answer_without_model(monkeypatch):
    monkeypatch.setattr('apps.api.main.generate_structured', lambda **kwargs: pytest.fail('gratitude sent to model'))
    data = TestClient(create_app()).post('/internal/support/replies:generate', json={'message': '谢谢！', 'knowledge': 'Jev 介绍'}).json()['data']
    assert data['reply'] == '不客气～'


def test_an_empty_model_cta_does_not_restore_a_template_promotion():
    result = build_content_studio({'topic': 'Jev', 'platforms': ['小红书']}, model_result={
        'canonical': {'title': 'Jev', 'body': '一个输出约束例子。'},
        'variants': [{'platform': '小红书', 'title': '格式对了，还会选错？', 'body': '先看一张单据。', 'cta': '', 'hashtags': []}]})
    assert result['variants'][0]['cta'] == ''
    assert result['variants'][0]['hashtags'] == []
