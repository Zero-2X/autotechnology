"""Export deterministic code-native Canvas motion graphics to silent MP4.

The HTML must expose renderFrame(seconds) and MOTION_VIDEO metadata. This is
motion graphics rendering, not an image or generative video model service.
Per-scene cache entries are content-addressed and verified before reuse.
"""
from __future__ import annotations

import argparse
import base64
from contextlib import ExitStack, nullcontext
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from packages.local_state.media_coordination import (
    generated_media_local_dir, media_reference_guard, media_write_activity, write_generated_media_json,
)


CACHE_VERSION = "motion-scene-cache-v2"


def _json_hash(value: object) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256(payload.encode("utf-8")).hexdigest()


def _scene_cache_rows(plan: dict, *, source_hash: str, width: int, height: int, fps: int, duration: float):
    scenes = plan.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        return []
    total_frames = round(duration * fps)
    offset = 0.0
    rows = []
    for index, scene in enumerate(scenes):
        if not isinstance(scene, dict):
            raise ValueError("motion plan contains an invalid scene")
        start_frame = round(offset * fps)
        offset += float(scene["duration_seconds"])
        end_frame = round(offset * fps)
        scene_id = scene.get("scene_id") or f"scene-{index + 1:02d}"
        cache_input = {
            "cache_version": CACHE_VERSION,
            "source_sha256": source_hash,
            "width": width,
            "height": height,
            "fps": fps,
            "total_duration_seconds": duration,
            "total_frames": total_frames,
            "orientation": plan.get("orientation"),
            "title": plan.get("title"),
            "primary_locale": plan.get("primary_locale"),
            "secondary_locale": plan.get("secondary_locale"),
            "shot_library_version": plan.get("shot_library_version"),
            "scene_index": index,
            "frame_start": start_frame,
            "frame_end": end_frame,
            "previous_scene": scenes[index - 1] if index else None,
            "scene": scene,
        }
        rows.append({
            "scene_id": scene_id,
            "start_frame": start_frame,
            "end_frame": end_frame,
            "frame_count": max(0, end_frame - start_frame),
            "cache_key": _json_hash(cache_input),
        })
    if rows:
        rows[-1]["end_frame"] = total_frames
        rows[-1]["frame_count"] = max(0, total_frames - rows[-1]["start_frame"])
    return rows


def _cache_files(cache_dir: Path, row: dict):
    video = cache_dir / f"{row['cache_key']}.mp4"
    metadata = cache_dir / f"{row['cache_key']}.json"
    return video, metadata


def _valid_cache(cache_dir: Path, row: dict, *, width: int, height: int, fps: int) -> bool:
    video, metadata = _cache_files(cache_dir, row)
    try:
        record = json.loads(metadata.read_text(encoding="utf-8"))
        return (
            video.is_file()
            and video.stat().st_size > 0
            and record.get("cache_version") == CACHE_VERSION
            and record.get("cache_key") == row["cache_key"]
            and record.get("scene_id") == row["scene_id"]
            and record.get("sha256") == sha256(video.read_bytes()).hexdigest()
            and record.get("width") == width
            and record.get("height") == height
            and record.get("fps") == fps
            and record.get("frame_count") == row["frame_count"]
        )
    except (OSError, json.JSONDecodeError, TypeError):
        return False


def _write_frames(page, ffmpeg: str, target: Path, *, times: list[int], fps: int, width: int, height: int):
    command = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-f", "image2pipe", "-vcodec", "mjpeg",
        "-framerate", str(fps), "-i", "pipe:0", "-an", "-vf", "scale=in_range=pc:out_range=tv,format=yuv420p",
        "-c:v", "libx264", "-threads", "2",
        "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", "-s", f"{width}x{height}",
        "-movflags", "+faststart", str(target),
    ]
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for offset in range(0, len(times), 12):
            batch = times[offset:offset + 12]
            frame_data = page.evaluate(
                "times => times.map(t => { renderFrame(t); return document.querySelector('canvas').toDataURL('image/jpeg', .96).split(',')[1] })",
                [value / fps for value in batch],
            )
            for encoded in frame_data:
                process.stdin.write(base64.b64decode(encoded))
        process.stdin.close()
        error = process.stderr.read().decode("utf-8", errors="replace")
        if process.wait(timeout=300):
            raise RuntimeError(error[-2000:])
    except BaseException:
        process.kill()
        process.wait()
        raise
    if not target.is_file() or target.stat().st_size <= 0:
        raise RuntimeError("FFmpeg did not create a video segment")


def _render_segment(page, ffmpeg: str, cache_dir: Path, row: dict, *, fps: int, width: int, height: int):
    video, metadata = _cache_files(cache_dir, row)
    temp_video = cache_dir / f"{row['cache_key']}.{uuid.uuid4().hex}.partial.mp4"
    temp_metadata = metadata.with_name(metadata.name + f".{uuid.uuid4().hex}.partial")
    try:
        _write_frames(
            page, ffmpeg, temp_video,
            times=list(range(row["start_frame"], row["end_frame"])),
            fps=fps, width=width, height=height,
        )
        digest = sha256(temp_video.read_bytes()).hexdigest()
        record = {
            "cache_version": CACHE_VERSION,
            "cache_key": row["cache_key"],
            "scene_id": row["scene_id"],
            "sha256": digest,
            "width": width,
            "height": height,
            "fps": fps,
            "frame_count": row["frame_count"],
        }
        temp_metadata.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
        local_dir = generated_media_local_dir(metadata)
        with media_reference_guard(local_dir) if local_dir else nullcontext():
            os.replace(temp_video, video)
            os.replace(temp_metadata, metadata)
    finally:
        temp_video.unlink(missing_ok=True)
        temp_metadata.unlink(missing_ok=True)


def _concat_segments(ffmpeg: str, segments: list[Path], target: Path):
    concat_list = target.with_name(f"{target.stem}.{uuid.uuid4().hex}.concat.txt")
    def quote(path: Path) -> str:
        return str(path.resolve()).replace("\\", "/").replace("'", "'\\''")
    concat_list.write_text("".join(f"file '{quote(path)}'\n" for path in segments), encoding="utf-8")
    try:
        process = subprocess.run(
            [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i",
             str(concat_list), "-c:v", "copy", "-an", "-movflags", "+faststart", str(target)],
            capture_output=True, text=True, timeout=300, check=False,
        )
        if process.returncode or not target.is_file() or target.stat().st_size <= 0:
            raise RuntimeError((process.stderr or process.stdout or "FFmpeg concat failed")[-2000:])
    finally:
        concat_list.unlink(missing_ok=True)


def _render_full(page, ffmpeg: str, target: Path, *, duration: float, fps: int, width: int, height: int):
    frame_count = round(duration * fps)
    _write_frames(page, ffmpeg, target, times=list(range(frame_count)), fps=fps, width=width, height=height)


def render(source: Path, output: Path, ffmpeg: str, plan_path: Path | None = None, cache_dir: Path | None = None) -> dict:
    source = source.resolve()
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists() or output.with_suffix(".json").exists():
        raise FileExistsError(f"refusing to overwrite immutable video version: {output}")
    plan = json.loads(plan_path.read_text(encoding="utf-8")) if plan_path else None
    source_hash = sha256(source.read_bytes()).hexdigest()
    cache_dir = Path(cache_dir).resolve() if cache_dir else output.parent / ".motion-cache"
    cache_fallback = None
    cache_available = True
    try:
        cache_dir.mkdir(parents=True, exist_ok=True)
        write_probe = cache_dir / f".write-check-{uuid.uuid4().hex}"
        write_probe.write_bytes(b"ok")
        write_probe.unlink()
    except OSError:
        cache_available = False
        cache_fallback = "cache_unavailable"
        if "write_probe" in locals():
            try:
                write_probe.unlink(missing_ok=True)
            except OSError:
                pass
    temp_output = output.with_name(f"{output.stem}.{uuid.uuid4().hex}.partial.mp4")
    rendered_scene_ids: list[str] = []
    reused_scene_ids: list[str] = []
    meta = None
    width = height = fps = 0
    duration = 0.0
    try:
        with sync_playwright() as engine:
            browser = engine.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
                page.goto(source.as_uri() + "?export=1")
                page.evaluate("document.fonts.ready")
                if plan_path:
                    page.evaluate('plan => window.configureVideo(plan)', plan)
                meta = page.evaluate("window.MOTION_VIDEO")
                width, height, fps = [int(meta[k]) for k in ("width", "height", "fps")]
                duration = float(meta["duration_seconds"])
                if width not in (720, 1080, 1280, 1920) or not 1 <= height <= 1920 or not 12 <= fps <= 60 or not 2 <= duration <= 300:
                    raise ValueError("Invalid motion video settings")
                rows = _scene_cache_rows(plan, source_hash=source_hash, width=width, height=height, fps=fps, duration=duration) if plan else []
                if not rows or not cache_available:
                    cache_fallback = cache_fallback or "scene_plan_unavailable"
                    rendered_scene_ids = [row["scene_id"] for row in rows]
                    _render_full(page, ffmpeg, temp_output, duration=duration, fps=fps, width=width, height=height)
                else:
                    try:
                        segments = []
                        for row in rows:
                            segment, _ = _cache_files(cache_dir, row)
                            if _valid_cache(cache_dir, row, width=width, height=height, fps=fps):
                                reused_scene_ids.append(row["scene_id"])
                            else:
                                _render_segment(page, ffmpeg, cache_dir, row, fps=fps, width=width, height=height)
                                rendered_scene_ids.append(row["scene_id"])
                            segments.append(segment)
                        _concat_segments(ffmpeg, segments, temp_output)
                    except Exception as exc:
                        cache_fallback = f"segment_or_concat_failed:{type(exc).__name__}"
                        rendered_scene_ids = [row["scene_id"] for row in rows]
                        reused_scene_ids = []
                        temp_output.unlink(missing_ok=True)
                        _render_full(page, ffmpeg, temp_output, duration=duration, fps=fps, width=width, height=height)
            finally:
                browser.close()
        os.replace(temp_output, output)
    finally:
        temp_output.unlink(missing_ok=True)
    record = {
        **meta,
        "version_id": output.stem,
        "source": "code_native_canvas_motion_graphics",
        "production_method": "animated_motion_graphics",
        "source_path": str(source),
        "source_sha256": source_hash,
        "output_path": str(output),
        "output_sha256": sha256(output.read_bytes()).hexdigest(),
        "audio_present": False,
        "mime_type": "video/mp4",
        "orientation": "vertical" if height > width else "landscape",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "generative_video_model": None,
        "preview_url": "/internal/content/studio/videos/" + output.name,
        "cache_version": CACHE_VERSION,
        "rendered_scene_ids": rendered_scene_ids,
        "reused_scene_ids": reused_scene_ids,
        "rendered_scene_count": len(rendered_scene_ids),
        "reused_scene_count": len(reused_scene_ids),
        "render_mode": "full_fallback" if cache_fallback else ("partial" if reused_scene_ids else "full"),
        "cache_fallback": cache_fallback,
        "scene_cache_keys": {row["scene_id"]: row["cache_key"] for row in rows} if plan else {},
    }
    if plan_path:
        record["plan_path"] = str(plan_path.resolve())
        record["plan_sha256"] = sha256(plan_path.read_bytes()).hexdigest()
        record["parent_version_id"] = plan.get("parent_version_id")
    write_generated_media_json(output.with_suffix('.json'), record)
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--ffmpeg", default=os.getenv("FFMPEG_EXECUTABLE") or shutil.which("ffmpeg"))
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--cache-dir", type=Path)
    args = parser.parse_args()
    executable = args.ffmpeg
    if not executable:
        candidates = list((Path(__file__).resolve().parents[1] / ".local/tool-dependencies/imageio_ffmpeg/binaries").glob("ffmpeg*.exe"))
        executable = str(candidates[0]) if candidates else None
    if not executable:
        parser.error("FFmpeg is required")
    workspaces = {generated_media_local_dir(path) for path in (args.output, args.cache_dir) if path is not None}
    with ExitStack() as activities:
        for local_dir in sorted(workspaces - {None}):
            activities.enter_context(media_write_activity(local_dir))
        result = render(args.source, args.output, executable, args.plan, args.cache_dir)
    print(json.dumps(result, ensure_ascii=False))
