"""Assemble imported raster assets into a publishable test video.

This module never generates artwork.  It only turns assets that were already
created with Codex ImageGen (or supplied as owned raster files) into an MP4
slideshow so video-platform browser adapters have a real local file to upload.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import textwrap
from typing import Any, Iterable


class VideoAssemblyError(ValueError):
    """Stable error raised when a local video cannot be assembled."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


_IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".webp"})
_ORIENTATIONS = {
    "landscape": (1280, 720),
    "vertical": (1080, 1920),
}


def _safe_number(value: object, name: str, *, minimum: float, maximum: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise VideoAssemblyError("INVALID_VIDEO_SETTING", f"{name} must be numeric") from exc
    if not minimum <= number <= maximum:
        raise VideoAssemblyError("INVALID_VIDEO_SETTING", f"{name} must be between {minimum:g} and {maximum:g}")
    return number


def _validated_images(images: Iterable[str | Path]) -> list[Path]:
    paths = [Path(value).expanduser() for value in images if str(value).strip()]
    if not paths or len(paths) > 8:
        raise VideoAssemblyError("INVALID_VIDEO_INPUT", "provide between 1 and 8 raster images")
    for path in paths:
        if not path.is_file() or path.suffix.lower() not in _IMAGE_SUFFIXES:
            raise VideoAssemblyError("INVALID_VIDEO_INPUT", f"image is missing or unsupported: {path}")
        try:
            if path.stat().st_size <= 0 or path.stat().st_size > 20_000_000:
                raise VideoAssemblyError("INVALID_VIDEO_INPUT", f"image size is invalid: {path}")
        except OSError as exc:
            raise VideoAssemblyError("INVALID_VIDEO_INPUT", f"image cannot be read: {path}") from exc
    return paths


def _filter_graph(count: int, width: int, height: int, seconds_per_image, caption_files=None) -> str:
    streams = []
    for index in range(count):
        seconds = seconds_per_image[index] if isinstance(seconds_per_image, list) else seconds_per_image
        caption = ''
        if caption_files:
            font = Path('C:/Windows/Fonts/msyh.ttc')
            font_option = "fontfile='C\\:/Windows/Fonts/msyh.ttc':" if font.is_file() else ''
            caption = (f",drawbox=x=0:y=ih-260:w=iw:h=260:color=black@0.72:t=fill,"
                f"drawtext={font_option}textfile='{caption_files[index]}':expansion=none:"
                f"fontsize={48 if width == 1080 else 34}:fontcolor=white:line_spacing=14:"
                "x=(w-text_w)/2:y=h-240+(200-text_h)/2")
        streams.append(
            f"[{index}:v]scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=0xf7f6f2,setsar=1,format=yuv420p,"
            f"trim=duration={seconds:.6f},setpts=PTS-STARTPTS{caption}[v{index}]"
        )
    joined = "".join(f"[v{index}]" for index in range(count))
    streams.append(f"{joined}concat=n={count}:v=1:a=0,format=yuv420p[v]")
    return ";".join(streams)


def assemble_image_video(
    images: Iterable[str | Path],
    output: str | Path,
    *,
    orientation: str = "landscape",
    duration_seconds: float = 12,
    fps: int = 30,
    ffmpeg: str | None = None,
    provenance_path: str | Path | None = None,
    captions: list[str] | None = None,
    scene_durations: list[float] | None = None,
    audio_path: str | Path | None = None,
) -> dict[str, Any]:
    """Create a silent H.264 MP4 from imported raster images.

    The returned record is safe to persist alongside a draft.  It includes
    input hashes so an operator can tell exactly which ImageGen assets made up
    the video used in a browser publish job.
    """
    paths = _validated_images(images)
    if orientation not in _ORIENTATIONS:
        raise VideoAssemblyError("INVALID_VIDEO_SETTING", "orientation must be landscape or vertical")
    duration = _safe_number(duration_seconds, "duration_seconds", minimum=2, maximum=120)
    if scene_durations is not None:
        if not isinstance(scene_durations, list) or len(scene_durations) != len(paths):
            raise VideoAssemblyError('INVALID_SCENE_DURATIONS', 'provide one duration per image')
        scene_durations = [_safe_number(value, 'scene duration', minimum=2, maximum=30) for value in scene_durations]
        duration = _safe_number(sum(scene_durations), 'total duration', minimum=2, maximum=120)
    audio_info = None
    if audio_path:
        from .audio import audio_metadata
        audio_path = Path(audio_path)
        audio_info = audio_metadata(audio_path)
        if audio_info['duration_seconds'] > duration + 0.1:
            raise VideoAssemblyError('NARRATION_LONGER_THAN_VIDEO', '旁白长于视频，请先增加镜头时长，避免截断说话')
    try:
        frame_rate = int(fps)
    except (TypeError, ValueError) as exc:
        raise VideoAssemblyError("INVALID_VIDEO_SETTING", "fps must be an integer") from exc
    if not 12 <= frame_rate <= 60:
        raise VideoAssemblyError("INVALID_VIDEO_SETTING", "fps must be between 12 and 60")
    executable = ffmpeg or os.getenv('FFMPEG_EXECUTABLE') or shutil.which("ffmpeg")
    if not executable:
        raise VideoAssemblyError("FFMPEG_UNAVAILABLE", "ffmpeg is required to assemble a local test video")
    target = Path(output).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    caption_files = []
    if captions is not None and not isinstance(captions, list):
        raise VideoAssemblyError('INVALID_VIDEO_CAPTIONS', 'captions must be an array')
    if captions:
        if len(captions) != len(paths) or any(not isinstance(text, str) or not text.strip() or len(text) > 100 for text in captions):
            raise VideoAssemblyError('INVALID_VIDEO_CAPTIONS', 'provide one caption of 1-100 characters per image')
        for index, text in enumerate(captions):
            caption_file = target.parent / f'{target.stem}-caption-{index}.txt'
            caption_file.write_text('\n'.join(textwrap.wrap(text.strip(), width=22 if any(ord(c)>127 for c in text) else 44)), encoding='utf-8')
            caption_files.append(caption_file.name)
    width, height = _ORIENTATIONS[orientation]
    seconds_per_image = scene_durations or duration / len(paths)
    command: list[str] = [str(executable), "-hide_banner", "-loglevel", "error", "-nostdin", "-y", '-filter_complex_threads', '2']
    for path in paths:
        command.extend(["-loop", "1", '-threads', '1', "-i", str(path.resolve())])
    if audio_path: command.extend(['-i', str(audio_path.resolve())])
    command.extend([
        "-filter_complex", _filter_graph(len(paths), width, height, seconds_per_image, caption_files),
        "-map", "[v]", "-r", str(frame_rate), "-t", f"{duration:.6f}",
        *(['-map', f'{len(paths)}:a:0', '-af', 'apad', '-c:a', 'aac', '-b:a', '160k'] if audio_path else ['-an']),
        "-c:v", "libx264", '-threads', '2', '-preset', 'veryfast', '-crf', '20', '-tune', 'stillimage', "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(target.resolve()),
    ])
    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=180, check=False, cwd=target.parent)
    except (OSError, subprocess.SubprocessError) as exc:
        raise VideoAssemblyError("VIDEO_ASSEMBLY_FAILED", str(exc)) from exc
    if completed.returncode != 0 or not target.is_file() or target.stat().st_size <= 0:
        detail = (completed.stderr or completed.stdout or "ffmpeg did not create a video").strip()[-1000:]
        raise VideoAssemblyError("VIDEO_ASSEMBLY_FAILED", detail)
    record: dict[str, Any] = {
        "source": "codex_builtin_imagegen_assembly",
        "image_paths": [str(path.resolve()) for path in paths],
        "image_sha256": [sha256(path.read_bytes()).hexdigest() for path in paths],
        "output_path": str(target.resolve()),
        "orientation": orientation,
        "width": width,
        "height": height,
        "duration_seconds": duration,
        "fps": frame_rate,
        "mime_type": "video/mp4",
        'production_method': 'captioned_image_sequence' if captions else 'silent_image_sequence',
        'captions': captions or [],
        'audio_present': bool(audio_path),
        'audio': {'sha256': sha256(audio_path.read_bytes()).hexdigest(), 'source': 'operator_audio_import', **audio_info} if audio_path else None,
        'scene_durations': scene_durations or [duration / len(paths)] * len(paths),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    if provenance_path:
        provenance = Path(provenance_path).expanduser()
        provenance.parent.mkdir(parents=True, exist_ok=True)
        provenance.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        record["provenance_path"] = str(provenance.resolve())
    return record


__all__ = ["VideoAssemblyError", "assemble_image_video"]
