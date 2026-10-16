import json
import pytest
from modules.content_studio.recording import validate_cut
from modules.content_studio.creative import creative_brief, creative_instruction, plan_fields


def test_recording_bounds_and_long_silent_brief(tmp_path):
    identifier='recording-'+'a'*16
    (tmp_path/(identifier+'.json')).write_text(json.dumps({'duration_seconds':180}))
    payload={'recording_id':identifier,'scenes':[{'start':0,'end':10,'caption':'观察真实输出'}]}
    assert validate_cut(payload,tmp_path)[-1]==10
    for value in [float('nan'),True,-1,200]:
        with pytest.raises(ValueError):validate_cut({**payload,'scenes':[{'start':value,'end':10,'caption':'说明'}]},tmp_path)
    with pytest.raises(ValueError):validate_cut({**payload,'recording_id':'../outside'},tmp_path)
    brief=creative_brief({'video_style':'screen_recording','video_duration':300,'narration_mode':'script','content_form':'deep_demo'})
    assert brief['narration_mode']=='none'
    assert '300秒' in creative_instruction(brief)
    assert plan_fields(brief)['storyboard']['maxItems']>=20
