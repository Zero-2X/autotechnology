import json
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import pytest
from modules.content_studio.motion import assemble_motion_video, validate_motion_plan, validate_motion_scene
from modules.content_studio.creative import creative_brief, creative_instruction, plan_fields, validate_plan
from modules.content_studio.service import build_content_studio
from modules.content_studio.editorial import editorial_issues


def scene(**kwargs):
    return {'heading':'材料齐了吗？','caption':'先核对参与人。','layout':'process','items':['收单','核对','决定'],'duration_seconds':15,**kwargs}


def test_silent_motion_plan_has_bounded_labels_and_time():
    result=validate_motion_plan({'title':'Jev','parent_version_id':'studio-0123456789ab-vertical','scenes':[scene(),scene(),scene()]})
    assert result['duration_seconds']==45 and result['audio_present'] is False
    assert result['shot_library_version']=='technical-explainer-shots-v1'
    assert [row['shot_type'] for row in result['scenes']]==['process','process','process']
    assert [row['scene_id'] for row in result['scenes']]==['scene-01','scene-02','scene-03']
    assert result['parent_version_id']=='studio-0123456789ab-vertical'
    explicit=validate_motion_plan({'title':'Jev','scenes':[scene(scene_id='topic-a-01'),scene(),scene()]})
    assert explicit['scenes'][0]['scene_id']=='topic-a-01'
    with pytest.raises(ValueError,match='scene_id'):
        validate_motion_plan({'title':'Jev','scenes':[scene(scene_id='../bad'),scene(),scene()]})
    with pytest.raises(ValueError,match='unique'):
        validate_motion_plan({'title':'Jev','scenes':[scene(scene_id='same'),scene(scene_id='same'),scene()]})
    for bad in [scene(items=['一项']),scene(layout='comparison',items=['a','b','c']),scene(duration_seconds=float('nan')),scene(duration_seconds=True),scene(heading='字'*81)]:
        with pytest.raises(ValueError):validate_motion_scene(bad)
    with pytest.raises(ValueError):
        validate_motion_plan({'title':'Jev','scenes':[scene(layout='statement',items=[],shot_type='close'),scene(),scene()]})


def test_motion_export_attaches_technical_qa_to_version_provenance(tmp_path, monkeypatch):
    output_bytes = b"synthetic-video-bytes"
    expected_seen = {}

    def render(command, **kwargs):
        output = Path(command[3])
        output.write_bytes(output_bytes)
        record = {"version_id": output.stem, "output_path": str(output), "width": 1080, "height": 1920, "fps": 30,
                  "duration_seconds": 6, "audio_present": False, "output_sha256": sha256(output_bytes).hexdigest()}
        output.with_suffix('.json').write_text(json.dumps(record), encoding='utf-8')
        return SimpleNamespace(returncode=0, stderr='', stdout='')

    def inspect(path, expected, **kwargs):
        expected_seen.update(expected)
        return {"status": "passed", "checks": {"file": "passed", "probe": "passed"}}

    monkeypatch.setattr('modules.content_studio.motion.subprocess.run', render)
    monkeypatch.setattr('modules.content_studio.video_qa.inspect_video_file', inspect)
    result = assemble_motion_video({'title': 'Synthetic', 'scenes': [scene(duration_seconds=2)] * 3}, tmp_path)

    sidecar = json.loads(Path(result['output_path']).with_suffix('.json').read_text(encoding='utf-8'))
    assert result['technical_qa']['status'] == 'passed'
    assert result['output_size_bytes'] == len(output_bytes)
    assert sidecar['technical_qa'] == result['technical_qa']
    assert expected_seen == {'width': 1080, 'height': 1920, 'frame_rate': 30, 'duration_seconds': 6,
                             'audio_present': False, 'sha256': sha256(output_bytes).hexdigest()}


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


def test_bilingual_motion_requires_paired_locales_and_every_scene_translation():
    brief=creative_brief({'video_style':'motion_graphics','bilingual_subtitles':True})
    rows=[{'on_screen':'Define one input','subtitle':'Keep the test small.','on_screen_secondary':'定义一个输入','subtitle_secondary':'把测试集做小。',
        'voiceover':'','visual_prompt':'A card enters','duration_seconds':5,'motion_layout':'statement','motion_items':[]} for _ in range(3)]
    checked=validate_plan({'locale':'en-US','storyboard':rows},brief,primary_locale='en-US')
    assert checked['subtitle_locales']=={'primary_locale':'en-US','secondary_locale':'zh-CN'}
    assert checked['storyboard'][0]['on_screen_secondary']=='定义一个输入'
    fields=plan_fields(brief)['storyboard']['items']
    assert {'on_screen_secondary','subtitle_secondary'} <= set(fields['required'])
    assert fields['properties']['subtitle_secondary']['maxLength']==60

    plan=validate_motion_plan({'title':'Bilingual test','orientation':'landscape','primary_locale':'en-US','secondary_locale':'zh-CN',
        'scenes':[{'heading':row['on_screen'],'caption':row['subtitle'],'heading_secondary':row['on_screen_secondary'],
            'caption_secondary':row['subtitle_secondary'],'layout':'statement','shot_type':['hook','explain','close'][index],
            'items':[],'duration_seconds':5} for index,row in enumerate(rows)]})
    assert plan['bilingual_subtitles'] is True and plan['primary_locale']=='en-US'
    with pytest.raises(ValueError):
        validate_motion_plan({'title':'Incomplete','primary_locale':'en-US','secondary_locale':'zh-CN',
            'scenes':[{'heading':'A','caption':'B','layout':'statement','items':[],'duration_seconds':5} for _ in range(3)]})
    with pytest.raises(ValueError):
        creative_brief({'video_style':'image_sequence','bilingual_subtitles':True})
