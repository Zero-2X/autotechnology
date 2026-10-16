"""Export a deterministic, code-native Canvas animation to a silent MP4.

The HTML must expose renderFrame(seconds) and MOTION_VIDEO metadata. This is
motion graphics rendering, not an image or generative video model service.
"""
from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess

from playwright.sync_api import sync_playwright


def render(source: Path, output: Path, ffmpeg: str, plan_path: Path | None = None) -> dict:
    source = source.resolve()
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as engine:
        browser = engine.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
            page.goto(source.as_uri() + "?export=1")
            page.evaluate("document.fonts.ready")
            if plan_path:
                page.evaluate('plan => window.configureVideo(plan)', json.loads(plan_path.read_text(encoding='utf-8')))
            meta = page.evaluate("window.MOTION_VIDEO")
            width, height, fps = [int(meta[k]) for k in ("width", "height", "fps")]
            duration = float(meta["duration_seconds"])
            if width not in (720, 1080, 1280, 1920) or not 1 <= height <= 1920 or not 12 <= fps <= 60 or not 2 <= duration <= 300:
                raise ValueError("Invalid motion video settings")
            command = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", str(fps), "-i", "pipe:0", "-an", "-c:v", "libx264", "-threads", "2", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output)]
            process = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                for start in range(0, round(duration * fps), 12):
                    times = [n / fps for n in range(start, min(start + 12, round(duration * fps)))]
                    frames = page.evaluate("times => times.map(t => { renderFrame(t); return document.querySelector('canvas').toDataURL('image/jpeg', .96).split(',')[1] })", times)
                    for frame in frames:
                        process.stdin.write(base64.b64decode(frame))
                    if start % (fps * 2) == 0:
                        print(f"Rendered {start / fps:.0f}/{duration:g} seconds", flush=True)
                process.stdin.close()
                error = process.stderr.read().decode("utf-8", errors="replace")
                if process.wait(timeout=120):
                    raise RuntimeError(error[-2000:])
            except BaseException:
                process.kill()
                process.wait()
                raise
        finally:
            browser.close()
    record = {
        **meta, "source": "code_native_canvas_motion_graphics", "production_method": "animated_motion_graphics",
        "source_path": str(source), "source_sha256": sha256(source.read_bytes()).hexdigest(),
        "output_path": str(output), "output_sha256": sha256(output.read_bytes()).hexdigest(),
        "audio_present": False, "mime_type": "video/mp4", "orientation": "vertical" if height > width else "landscape",
        "created_at": datetime.now(timezone.utc).isoformat(), "generative_video_model": None,
        "preview_url": "/internal/content/studio/videos/" + output.name,
    }
    if plan_path:
        record['plan_path'] = str(plan_path.resolve())
        record['plan_sha256'] = sha256(plan_path.read_bytes()).hexdigest()
    output.with_suffix(".json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--ffmpeg", default=os.getenv("FFMPEG_EXECUTABLE") or shutil.which("ffmpeg"))
    parser.add_argument('--plan', type=Path)
    args = parser.parse_args()
    executable = args.ffmpeg
    if not executable:
        candidates = list((Path(__file__).resolve().parents[1] / ".local/tool-dependencies/imageio_ffmpeg/binaries").glob("ffmpeg*.exe"))
        executable = str(candidates[0]) if candidates else None
    if not executable:
        parser.error("FFmpeg is required")
    print(json.dumps(render(args.source, args.output, executable, args.plan), ensure_ascii=False))
