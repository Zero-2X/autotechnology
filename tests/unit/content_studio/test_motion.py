import pytest
from modules.content_studio.motion import validate_motion_plan, validate_motion_scene
from modules.content_studio.creative import creative_brief, creative_instruction, plan_fields
from modules.content_studio.service import build_content_studio
from modules.content_studio.editorial import editorial_issues


def scene(**kwargs):
    return {'heading':'材料齐了吗？','caption':'先核对参与人。','layout':'process','items':['收单','核对','决定'],'duration_seconds':15,**kwargs}


def test_silent_motion_plan_has_bounded_labels_and_time():
    result=validate_motion_plan({'title':'Jev','scenes':[scene(),scene(),scene()]})
    assert result['duration_seconds']==45 and result['audio_present'] is False
    for bad in [scene(items=['一项']),scene(layout='comparison',items=['a','b','c']),scene(duration_seconds=float('nan')),scene(duration_seconds=True),scene(heading='字'*81)]:
        with pytest.raises(ValueError):validate_motion_scene(bad)


def test_api_defaults_and_quality_checks_share_the_effective_video_brief():
    brief=creative_brief({})
    assert (brief['video_style'],brief['narration_mode'],brief['video_duration'])==('motion_graphics','none',45)
    row={'voiceover':'','on_screen':'看一个例子','visual_prompt':'一个主体延续运动','duration_seconds':5,'motion_layout':'statement','motion_items':[]}
    result=build_content_studio({'topic':'Jev','platforms':['抖音']},model_result={'canonical':{'title':'Jev','body':'一个例子'},'variants':[{'platform':'抖音','title':'Jev','body':'一个例子','storyboard':[row,row,row]}]})
    codes={i['code'] for i in result['quality']['editorial_issues']}
    assert {'video_duration_mismatch','repetitive_motion_layout'}<=codes


def test_silent_generation_preserves_subtitles_without_pending_scene_images():
    command={'topic':'Jev','platforms':['抖音'],'video_style':'motion_graphics','narration_mode':'none','video_duration':45}
    row={'on_screen':'材料齐了吗？','subtitle':'先核对参与人。','voiceover':'','visual_prompt':'单据流向复核','motion_layout':'process','motion_items':['收单','核对','决定'],'duration_seconds':15}
    result=build_content_studio(command,model_result={'canonical':{'title':'Jev','body':'一个报销场景。'},'variants':[{'platform':'抖音','title':'Jev','body':'报销示例。','storyboard':[row,row,row]}]})
    assert result['variants'][0]['storyboard'][0]['voiceover']==''
    assert result['variants'][0]['storyboard'][0]['subtitle']=='先核对参与人。'
    assert all('scene_index' not in r for r in result['image_requests'])
    brief=creative_brief(command)
    assert '45秒' in creative_instruction(brief)
    assert 'motion_items' in plan_fields(brief)['storyboard']['items']['required']


def test_editorial_checks_cover_silent_captions_and_requested_duration():
    data={'variants':[{'platform':'抖音','title':'Jev','body':'报销示例。','storyboard':[{'on_screen':'准确率99%','subtitle':'官方没有提供实测数据。','voiceover':'','duration_seconds':5}]*3}]}
    codes={i['code'] for i in editorial_issues(data,{'source_text':'返回预设选项','video_duration':45})}
    assert {'performance_number_without_source','source_absence_claim','video_duration_mismatch'} <= codes
