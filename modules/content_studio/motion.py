"""Validate and render trusted code-native motion templates with plain text data."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
from threading import Lock
from uuid import uuid4
from packages.local_state.media_coordination import write_generated_media_json
from .shot_library import SHOT_LIBRARY_VERSION, normalize_shot_type, validate_shot_sequence

_render_lock = Lock()


def _text(value, name, limit, *, empty=False):
    if not isinstance(value, str) or len(value) > limit or (not empty and not value.strip()):
        raise ValueError(f'{name} must be text of 1-{limit} characters')
    return value.strip()


def validate_motion_scene(scene, index=0):
    if not isinstance(scene, dict): raise ValueError('invalid motion scene')
    scene_id = scene.get('scene_id') or f'scene-{index + 1:02d}'
    if not isinstance(scene_id, str) or not re.fullmatch(r'[A-Za-z0-9._:-]{1,128}', scene_id):
        raise ValueError('scene_id must be 1-128 safe identifier characters')
    layout = scene.get('layout') or 'statement'
    if layout not in {'statement', 'process', 'comparison', 'checklist'}: raise ValueError('invalid motion layout')
    items = scene.get('items') or []
    if not isinstance(items, list) or len(items) > 3: raise ValueError('motion items must be an array of up to three labels')
    items = [_text(s, 'motion label', 24) for s in items]
    if layout == 'comparison' and len(items) != 2: raise ValueError('comparison requires two labels')
    if layout in {'process', 'checklist'} and len(items) < 2: raise ValueError('this motion layout requires two or three labels')
    seconds = scene.get('duration_seconds')
    if type(seconds) not in (int, float) or not math.isfinite(seconds) or not 2 <= seconds <= 15:
        raise ValueError('scene duration must be 2-15 seconds')
    shot_type = normalize_shot_type(shot_type=scene.get('shot_type'), layout=layout, items=items)
    heading_secondary = scene.get('heading_secondary')
    caption_secondary = scene.get('caption_secondary')
    if (heading_secondary in (None, "")) != (caption_secondary in (None, "")):
        raise ValueError('secondary headline and subtitle must be provided together')
    result = {'scene_id':scene_id, 'heading':_text(scene.get('heading'), 'heading', 60), 'caption':_text(scene.get('caption',''), 'caption', 80, empty=True),
            'layout':layout, 'shot_type':shot_type, 'items':items, 'duration_seconds':seconds}
    if heading_secondary not in (None, ""):
        result['heading_secondary'] = _text(heading_secondary, 'secondary headline', 60)
        result['caption_secondary'] = _text(caption_secondary, 'secondary subtitle', 80)
    return result


def validate_motion_plan(payload):
    if not isinstance(payload, dict): raise ValueError('invalid motion plan')
    scenes = payload.get('scenes')
    if not isinstance(scenes,list) or not 3 <= len(scenes) <= 30: raise ValueError('provide three to thirty motion scenes')
    normalized_scenes = []
    for index, scene in enumerate(scenes):
        if not isinstance(scene, dict): raise ValueError('invalid motion scene')
        value = dict(scene)
        value['shot_type'] = value.get('shot_type') or _inferred_type(value, index, len(scenes))
        normalized_scenes.append(validate_motion_scene(value, index))
    if len({scene['scene_id'] for scene in normalized_scenes}) != len(normalized_scenes):
        raise ValueError('scene_id values must be unique within a video plan')
    validate_shot_sequence([scene['shot_type'] for scene in normalized_scenes])
    scenes = normalized_scenes
    if sum(s['duration_seconds'] for s in scenes)>300: raise ValueError('motion video must be at most 300 seconds')
    orientation=payload.get('orientation','vertical')
    if not isinstance(orientation, str) or orientation not in {'vertical','landscape'}: raise ValueError('invalid orientation')
    primary_locale = payload.get('primary_locale') or 'zh-CN'
    secondary_locale = payload.get('secondary_locale')
    if not isinstance(primary_locale, str) or primary_locale not in {'zh-CN', 'en-US'}: raise ValueError('invalid primary subtitle locale')
    if secondary_locale is not None and (not isinstance(secondary_locale, str) or secondary_locale not in {'zh-CN', 'en-US'} or secondary_locale == primary_locale):
        raise ValueError('secondary subtitle locale must be the other supported language')
    has_secondary = secondary_locale is not None
    if any(('heading_secondary' in scene and 'caption_secondary' in scene) != has_secondary for scene in scenes):
        raise ValueError('secondary subtitle text must be present in every scene or none')
    if has_secondary and any(len(scene['caption']) > 60 or len(scene['caption_secondary']) > 60 for scene in scenes):
        raise ValueError('bilingual subtitles must be at most 60 characters per language')
    parent_version_id = payload.get('parent_version_id')
    if parent_version_id is not None and (not isinstance(parent_version_id, str) or not re.fullmatch(r'[A-Za-z0-9._:-]{1,128}', parent_version_id)):
        raise ValueError('parent_version_id must be a safe version identifier')
    return {'title':_text(payload.get('title'),'title',100), 'scenes':scenes, 'orientation':orientation,
            'primary_locale':primary_locale, 'secondary_locale':secondary_locale,
            'parent_version_id':parent_version_id,
            'bilingual_subtitles':has_secondary,
            'duration_seconds':sum(s['duration_seconds'] for s in scenes), 'audio_present':False,
            'shot_library_version':SHOT_LIBRARY_VERSION}


def _inferred_type(scene, index, count):
    from .shot_library import infer_shot_type
    return infer_shot_type(layout=scene.get('layout') or 'statement', index=index, count=count)


def assemble_motion_video(payload, root):
    plan=validate_motion_plan(payload)
    root=Path(root).resolve()
    if not _render_lock.acquire(blocking=False): raise ValueError('已有动态视频正在导出，请稍后重试')
    try:
        directory=root/'.local/generated-media';directory.mkdir(parents=True,exist_ok=True)
        output=directory/f"studio-{uuid4().hex[:12]}-{plan['orientation']}.mp4"
        plan_path=output.with_suffix('.plan.json')
        write_generated_media_json(plan_path, plan)
        process=subprocess.run([sys.executable,str(root/'scripts/render-motion-video.py'),
            str(root/'apps/web-console/src/assets/motion-continuous-storyboard.html'),str(output),'--plan',str(plan_path),
            '--cache-dir',str(directory/'.motion-cache')],
            cwd=root,capture_output=True,timeout=1800,encoding='utf-8',errors='replace',
            env={**os.environ,'PYTHONIOENCODING':'utf-8'})
        if process.returncode: raise ValueError('动态视频导出失败：'+process.stderr[-500:])
        record = json.loads(output.with_suffix('.json').read_text(encoding='utf-8'))
        from .video_qa import inspect_video_file
        record['output_size_bytes'] = output.stat().st_size
        record['technical_qa'] = inspect_video_file(
            output,
            {
                'width': record.get('width'), 'height': record.get('height'),
                'frame_rate': record.get('fps'), 'duration_seconds': record.get('duration_seconds'),
                'audio_present': record.get('audio_present') is True,
                'sha256': record.get('output_sha256'),
            },
        )
        write_generated_media_json(output.with_suffix('.json'), record)
        return record
    except subprocess.TimeoutExpired as exc:
        raise ValueError('动态视频导出超时，请缩短镜头或稍后重试') from exc
    finally:
        _render_lock.release()
