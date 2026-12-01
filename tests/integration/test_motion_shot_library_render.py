"""Render a synthetic technical explainer and verify its exported media metadata."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess

import pytest
from modules.content_studio.video_qa import inspect_video_file


ROOT = Path(__file__).resolve().parents[2]


def test_synthetic_45_second_shot_library_video_is_vertical_and_silent(tmp_path):
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        pytest.skip("FFmpeg/ffprobe are required for the motion render smoke test")
    spec = importlib.util.spec_from_file_location("motion_video_renderer", ROOT / "scripts/render-motion-video.py")
    assert spec and spec.loader
    renderer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(renderer)

    shot_types = ["hook", "explain", "process", "compare", "evidence", "close"]
    layouts = ["statement", "statement", "process", "comparison", "checklist", "statement"]
    labels = [[], [], ["收集", "核对", "验证"], ["方案 A", "方案 B"], ["来源", "环境", "复现"], []]
    durations = [6, 7, 10, 8, 9, 5]
    scenes = [{"heading": f"镜头 {index + 1}", "caption": "依据当前内容逐步检查。", "heading_secondary": f"Shot {index + 1}",
        "caption_secondary": "Check one step at a time.", "shot_type": role,
        "layout": layout, "items": items, "duration_seconds": seconds}
        for index, (role, layout, items, seconds) in enumerate(zip(shot_types, layouts, labels, durations, strict=True))]
    plan = {"title": "V01 技术解释镜头合成验证", "orientation": "vertical", "duration_seconds": 45,
        "primary_locale": "zh-CN", "secondary_locale": "en-US", "scenes": scenes}
    plan_path = tmp_path / "synthetic-plan.json"
    video_path = tmp_path / "synthetic-video.mp4"
    plan_path.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")

    record = renderer.render(ROOT / "apps/web-console/src/assets/motion-continuous-storyboard.html", video_path, ffmpeg, plan_path)
    probe = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height,r_frame_rate",
        "-of", "json", str(video_path)], check=True, capture_output=True, text=True, timeout=30)
    media = json.loads(probe.stdout)
    streams = media["streams"]
    assert [stream["codec_type"] for stream in streams] == ["video"]
    assert (streams[0]["width"], streams[0]["height"], streams[0]["r_frame_rate"]) == (1080, 1920, "30/1")
    assert abs(float(media["format"]["duration"]) - 45) < 0.1
    assert record["duration_seconds"] == 45 and record["audio_present"] is False
    assert record["shot_types"] == shot_types
    assert record["shot_library_version"] == "technical-explainer-shots-v1"
    assert record["primary_locale"] == "zh-CN" and record["secondary_locale"] == "en-US"
    assert record["bilingual_subtitles"] is True
    assert record["render_mode"] == "full"
    assert record["rendered_scene_count"] == len(shot_types) and record["reused_scene_count"] == 0
    assert record["scene_ids"] == [f"scene-{index + 1:02d}" for index in range(len(shot_types))]
    assert record["version_id"] == video_path.stem and record["parent_version_id"] is None
    assert record["template_version"] == "continuous-subject-v4"
    technical_qa = inspect_video_file(video_path, {
        "width": record["width"], "height": record["height"], "frame_rate": record["fps"],
        "duration_seconds": record["duration_seconds"], "audio_present": record["audio_present"],
        "sha256": record["output_sha256"],
    }, ffprobe=ffprobe, ffmpeg=ffmpeg)
    assert technical_qa["status"] == "passed"
    assert technical_qa["observed"]["video_codec"] == "h264"
    assert technical_qa["observed"]["pixel_format"] == "yuv420p"
    assert technical_qa["observed"]["audio_stream_count"] == 0
