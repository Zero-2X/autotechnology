"""Validate and render trusted code-native motion templates with plain text data."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import subprocess
import sys
from threading import Lock
from uuid import uuid4

_render_lock = Lock()


def _text(value, name, limit, *, empty=False):
    if not isinstance(value, str) or len(value) > limit or (not empty and not value.strip()):
        raise ValueError(f'{name} must be text of 1-{limit} characters')
    return value.strip()


def validate_motion_scene(scene):
    if not isinstance(scene, dict): raise ValueError('invalid motion scene')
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
    return {'heading':_text(scene.get('heading'), 'heading', 80), 'caption':_text(scene.get('caption',''), 'caption', 100, empty=True),
            'layout':layout, 'items':items, 'duration_seconds':seconds}


def validate_motion_plan(payload):
    if not isinstance(payload, dict): raise ValueError('invalid motion plan')
    scenes = payload.get('scenes')
    if not isinstance(scenes,list) or not 3 <= len(scenes) <= 30: raise ValueError('provide three to thirty motion scenes')
    scenes = [validate_motion_scene(s) for s in scenes]
    if sum(s['duration_seconds'] for s in scenes)>300: raise ValueError('motion video must be at most 300 seconds')
    orientation=payload.get('orientation','vertical')
    if orientation not in {'vertical','landscape'}: raise ValueError('invalid orientation')
    return {'title':_text(payload.get('title'),'title',100), 'scenes':scenes, 'orientation':orientation,
            'duration_seconds':sum(s['duration_seconds'] for s in scenes), 'audio_present':False}


def assemble_motion_video(payload, root):
    plan=validate_motion_plan(payload)
    root=Path(root).resolve()
    if not _render_lock.acquire(blocking=False): raise ValueError('已有动态视频正在导出，请稍后重试')
    try:
        directory=root/'.local/generated-media';directory.mkdir(parents=True,exist_ok=True)
        output=directory/f"studio-{uuid4().hex[:12]}-{plan['orientation']}.mp4"
        plan_path=output.with_suffix('.plan.json')
        plan_path.write_text(json.dumps(plan,ensure_ascii=False),encoding='utf-8')
        process=subprocess.run([sys.executable,str(root/'scripts/render-motion-video.py'),
            str(root/'apps/web-console/src/assets/motion-continuous-storyboard.html'),str(output),'--plan',str(plan_path)],
            cwd=root,capture_output=True,timeout=1800,encoding='utf-8',errors='replace',
            env={**os.environ,'PYTHONIOENCODING':'utf-8'})
        if process.returncode: raise ValueError('动态视频导出失败：'+process.stderr[-500:])
        return json.loads(output.with_suffix('.json').read_text(encoding='utf-8'))
    except subprocess.TimeoutExpired as exc:
        raise ValueError('动态视频导出超时，请缩短镜头或稍后重试') from exc
    finally:
        _render_lock.release()
