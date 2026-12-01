"""Silent editorial cuts from imported, operator-owned screen recordings."""
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
from uuid import uuid4
from packages.local_state.media_coordination import write_generated_media_json


def probe(path):
    executable = shutil.which('ffprobe')
    if not executable:
        raise ValueError('实录制作需要安装 ffprobe 与 ffmpeg')
    result = subprocess.run([executable, '-v', 'error', '-protocol_whitelist', 'file,pipe', '-f', 'mov', '-show_streams', '-show_format', '-of', 'json', str(path)],
        capture_output=True, timeout=30, encoding='utf-8')
    if result.returncode:
        raise ValueError('无法读取 MP4/MOV 实录，请导出标准视频文件')
    data = json.loads(result.stdout)
    stream = next((s for s in data['streams'] if s['codec_type'] == 'video'), None)
    if not stream:
        raise ValueError('素材没有视频轨道')
    duration = float(data['format']['duration'])
    if not math.isfinite(duration) or not 2 <= duration <= 3600:
        raise ValueError('素材时长须为 2 秒至 60 分钟')
    return {'duration_seconds': duration, 'width': stream['width'], 'height': stream['height'],
            'audio_present': any(s['codec_type'] == 'audio' for s in data['streams'])}


def register_recording(path):
    meta = probe(path)
    record = {**meta, 'recording_id': path.stem, 'source': 'operator_recording_import',
              'sha256': sha256(path.read_bytes()).hexdigest(), 'origin_verified': False}
    write_generated_media_json(path.with_suffix('.json'), record)
    return record


def validate_cut(payload, directory):
    identifier = payload.get('recording_id', '')
    if not isinstance(identifier, str) or not re.fullmatch(r'recording-[a-f0-9]{16}', identifier):
        raise ValueError('请先导入实录')
    source = Path(directory) / (identifier + '.mp4')
    metadata = json.loads(source.with_suffix('.json').read_text(encoding='utf-8'))
    scenes = payload.get('scenes')
    if not isinstance(scenes, list) or not 1 <= len(scenes) <= 60:
        raise ValueError('需要 1–60 段实录剪辑')
    checked = []
    for scene in scenes:
        if not isinstance(scene, dict): raise ValueError('无效镜头')
        numbers = {}
        for key, fallback in [('start', 0), ('end', 0), ('focus_x', .5), ('focus_y', .5), ('zoom', 1)]:
            value = scene.get(key, fallback)
            if type(value) not in (float, int) or not math.isfinite(value): raise ValueError('无效镜头数值')
            numbers[key] = value
        if not 0 <= numbers['start'] < numbers['end'] <= metadata['duration_seconds'] + .01:
            raise ValueError('剪辑范围超出实录时长')
        if not 2 <= numbers['end'] - numbers['start'] <= 20:
            raise ValueError('每段字幕对应 2–20 秒实录，长段请拆分字幕')
        if not 0 <= numbers['focus_x'] <= 1 or not 0 <= numbers['focus_y'] <= 1 or not 1 <= numbers['zoom'] <= 2:
            raise ValueError('焦点须为 0–1，放大倍数须为 1–2')
        text = scene.get('caption', '')
        chapter = scene.get('chapter', '')
        if not isinstance(text, str) or not 1 <= len(text.strip()) <= 80 or not isinstance(chapter, str) or len(chapter) > 30:
            raise ValueError('字幕须为 1–80 字，章节标题最多 30 字')
        checked.append({**numbers, 'caption': text.strip(), 'chapter': chapter.strip()})
    duration = sum(s['end'] - s['start'] for s in checked)
    if duration > 300: raise ValueError('成片最多 5 分钟')
    orientation = payload.get('orientation', 'landscape')
    if orientation not in {'landscape', 'vertical'}: raise ValueError('无效画幅')
    return source, metadata, checked, orientation, duration


def _run(command, directory):
    result = subprocess.run(command, cwd=directory, capture_output=True, timeout=900)
    if result.returncode: raise ValueError('实录渲染失败：' + result.stderr.decode('utf-8', errors='replace')[-800:])


def assemble_recording(payload, directory):
    directory = Path(directory).resolve()
    source, metadata, scenes, orientation, duration = validate_cut(payload, directory)
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg: raise ValueError('实录制作需要安装 ffmpeg')
    identifier = uuid4().hex[:12]
    work = directory / ('cut-' + identifier); work.mkdir()
    width, height = (1920, 1080) if orientation == 'landscape' else (1080, 1920)
    box_w, box_h = width - 96, height - (380 if orientation=='vertical' else 300)
    caption_y = height - (240 if orientation=='vertical' else 160)
    font = "fontfile='C\\:/Windows/Fonts/msyh.ttc':" if Path('C:/Windows/Fonts/msyh.ttc').exists() else ''
    for index, scene in enumerate(scenes):
        # Fixed editorial matte keeps full UI legible; focus crops are deliberate,
        # not invented camera footage or automatic evidence of testing.
        caption = scene['caption']
        line_length = 40 if orientation == 'landscape' else 22
        (work / f'caption-{index}.txt').write_text('\n'.join(caption[i:i+line_length] for i in range(0,len(caption),line_length)), encoding='utf-8')
        (work / f'chapter-{index}.txt').write_text(scene['chapter'], encoding='utf-8')
        zoom = scene['zoom']; seconds = scene['end'] - scene['start']
        filters = (f"crop=trunc(iw/{zoom}/2)*2:trunc(ih/{zoom}/2)*2:(iw-ow)*{scene['focus_x']}:(ih-oh)*{scene['focus_y']},"
            f"scale={box_w}:{box_h}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
            f"pad={width}:{height}:(ow-iw)/2:110+( {box_h}-ih)/2:color=0x101821,setsar=1,"
            f"drawbox=x=48:y=63:w=44:h=5:color=0x70ded0:t=fill,"
            f"drawtext={font}textfile=chapter-{index}.txt:expansion=none:fontsize=28:fontcolor=0x70ded0:x=110:y=46,"
            f"drawtext={font}textfile=caption-{index}.txt:expansion=none:fontsize=38:fontcolor=0xf2f4f6:line_spacing=12:x=(w-text_w)/2:y={caption_y},"
            f"fps=30,format=yuv420p")
        _run([ffmpeg,'-hide_banner','-loglevel','error','-nostdin','-y','-ss',str(scene['start']),
              '-protocol_whitelist','file,pipe','-f','mov','-i',str(source),'-t',str(seconds),'-an',
              '-vf',filters,'-c:v','libx264','-threads','2','-preset','fast','-crf','18',f'{index}.mp4'], work)
    (work/'concat.txt').write_text(''.join(f"file '{i}.mp4'\n" for i in range(len(scenes))), encoding='utf-8')
    output = directory / f'studio-{identifier}-{orientation}.mp4'
    _run([ffmpeg,'-hide_banner','-loglevel','error','-nostdin','-y','-f','concat','-safe','1','-i','concat.txt',
          '-an','-c','copy','-movflags','+faststart',str(output)], work)
    actual = probe(output)
    if actual['audio_present'] or abs(actual['duration_seconds']-duration) > .5:
        raise ValueError('成片音轨或时长验证失败')
    record = {**actual, 'source':'operator_recording_edit', 'production_method':'screen_recording_analysis',
        'source_sha256':metadata['sha256'], 'output_sha256':sha256(output.read_bytes()).hexdigest(),
        'recording_id':metadata['recording_id'], 'scenes':scenes, 'orientation':orientation,
        'output_path':str(output), 'mime_type':'video/mp4', 'generative_video_model':None,
        'created_at':datetime.now(timezone.utc).isoformat(), 'preview_url':'/internal/content/studio/videos/'+output.name}
    write_generated_media_json(output.with_suffix('.json'), record)
    return record
