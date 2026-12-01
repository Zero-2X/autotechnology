"""Render small synthetic plans to verify motion cache reuse and recovery."""
import importlib.util
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
import json
from pathlib import Path
from hashlib import sha256
import shutil
import subprocess
from threading import Event

import pytest
from packages.local_state.media_coordination import media_reference_guard


ROOT = Path(__file__).resolve().parents[2]


def test_managed_cache_commits_after_reference_lock_and_rebuilds_damaged_metadata(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location('managed_motion_cache', ROOT / 'scripts/render-motion-video.py')
    renderer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(renderer)
    local = tmp_path / '.local'
    cache = local / 'generated-media/.motion-cache'
    cache.mkdir(parents=True)
    row = {'cache_key': 'a' * 64, 'scene_id': 'scene-01', 'start_frame': 0, 'end_frame': 2, 'frame_count': 2}
    video, metadata = renderer._cache_files(cache, row)
    video.write_bytes(b'old fixture')
    metadata.write_text('{damaged', encoding='utf-8')
    staged = Event()

    def write_frames(_, __, target, **options):
        target.write_bytes(b'new fixture')
        staged.set()

    monkeypatch.setattr(renderer, '_write_frames', write_frames)
    with ThreadPoolExecutor(max_workers=1) as pool:
        with media_reference_guard(local):
            render = pool.submit(renderer._render_segment, None, 'fixture', cache, row, fps=30, width=1080, height=1920)
            assert staged.wait(5)
            with pytest.raises(FutureTimeout):
                render.result(timeout=.3)
            assert video.read_bytes() == b'old fixture'
            assert metadata.read_text(encoding='utf-8') == '{damaged'
        render.result(timeout=10)
    assert video.read_bytes() == b'new fixture'
    assert json.loads(metadata.read_text(encoding='utf-8'))['sha256'] == sha256(b'new fixture').hexdigest()


def test_motion_cache_reuses_unmodified_scenes_and_rebuilds_corrupt_segment(tmp_path):
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        pytest.skip("FFmpeg/ffprobe are required for the motion cache integration test")
    spec = importlib.util.spec_from_file_location("motion_video_renderer_cache_test", ROOT / "scripts/render-motion-video.py")
    assert spec and spec.loader
    renderer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(renderer)
    source = ROOT / "apps/web-console/src/assets/motion-continuous-storyboard.html"
    cache_dir = tmp_path / "cache"

    def plan(caption):
        return {
            "title": "Cache boundary sample", "orientation": "vertical", "duration_seconds": 6, "primary_locale": "en-US",
            "secondary_locale": "zh-CN", "parent_version_id": None,
            "scenes": [
                {"scene_id": "scene-01", "heading": "Choose one", "caption": "A fixed first scene.",
                 "heading_secondary": "选择一项", "caption_secondary": "固定的第一镜。", "layout": "statement",
                 "shot_type": "hook", "items": [], "duration_seconds": 2},
                {"scene_id": "scene-02", "heading": "Check one boundary", "caption": caption,
                 "heading_secondary": "检查一个边界", "caption_secondary": "固定的第二镜翻译。", "layout": "statement",
                 "shot_type": "explain", "items": [], "duration_seconds": 2},
                {"scene_id": "scene-03", "heading": "What would you verify?", "caption": "Keep the next step reproducible.",
                 "heading_secondary": "下一步验证什么？", "caption_secondary": "固定的第三镜。", "layout": "statement",
                 "shot_type": "close", "items": [], "duration_seconds": 2},
            ],
        }

    def export(label, data, selected_cache=cache_dir):
        plan_path = tmp_path / f"{label}.plan.json"
        plan_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return renderer.render(source, tmp_path / f"{label}.mp4", ffmpeg, plan_path, selected_cache)

    first = export("first", plan("Change one condition at a time."))
    assert first["render_mode"] == "full"
    assert first["rendered_scene_ids"] == ["scene-01", "scene-02", "scene-03"]
    assert first["reused_scene_ids"] == []
    assert first["version_id"] == "first"

    changed = plan("Change one input at a time.")
    changed["parent_version_id"] = first["version_id"]
    second = export("second", changed)
    assert second["render_mode"] == "partial"
    assert second["rendered_scene_ids"] == ["scene-02", "scene-03"]
    assert second["reused_scene_ids"] == ["scene-01"]
    assert second["parent_version_id"] == first["version_id"]
    assert first["scene_cache_keys"]["scene-01"] == second["scene_cache_keys"]["scene-01"]
    assert first["scene_cache_keys"]["scene-02"] != second["scene_cache_keys"]["scene-02"]
    assert first["scene_cache_keys"]["scene-03"] != second["scene_cache_keys"]["scene-03"]
    changed_title = dict(changed, title="A new title changes every frame")
    title_rows = renderer._scene_cache_rows(changed_title, source_hash=renderer.sha256(source.read_bytes()).hexdigest(),
        width=1080, height=1920, fps=30, duration=6)
    assert all(title_rows[index]["cache_key"] != second["scene_cache_keys"][f"scene-{index+1:02d}"] for index in range(3))
    wide_rows = renderer._scene_cache_rows(dict(changed, orientation="landscape"), source_hash=renderer.sha256(source.read_bytes()).hexdigest(),
        width=1920, height=1080, fps=30, duration=6)
    assert all(wide_rows[index]["cache_key"] != second["scene_cache_keys"][f"scene-{index+1:02d}"] for index in range(3))

    corrupt_path = cache_dir / f"{second['scene_cache_keys']['scene-01']}.mp4"
    corrupt_path.write_bytes(b"damaged-cache-entry")
    third = export("third", changed)
    assert third["rendered_scene_ids"] == ["scene-01"]
    assert third["reused_scene_ids"] == ["scene-02", "scene-03"]
    assert third["output_sha256"] == sha256((tmp_path / "third.mp4").read_bytes()).hexdigest()

    blocked_cache = tmp_path / "not-a-cache-directory"
    blocked_cache.write_text("cache storage unavailable", encoding="utf-8")
    fallback = export("fallback", changed, blocked_cache)
    assert fallback["render_mode"] == "full_fallback"
    assert fallback["cache_fallback"] == "cache_unavailable"
    assert fallback["rendered_scene_ids"] == ["scene-01", "scene-02", "scene-03"]
    assert fallback["reused_scene_ids"] == []

    probe = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height,r_frame_rate",
        "-of", "json", str(tmp_path / "third.mp4")], check=True, capture_output=True, text=True, timeout=30)
    media = json.loads(probe.stdout)
    assert [row["codec_type"] for row in media["streams"]] == ["video"]
    assert (media["streams"][0]["width"], media["streams"][0]["height"], media["streams"][0]["r_frame_rate"]) == (1080, 1920, "30/1")
    assert abs(float(media["format"]["duration"]) - 6) < 0.1
    assert third["bilingual_subtitles"] is True and third["scene_ids"] == ["scene-01", "scene-02", "scene-03"]
    with pytest.raises(FileExistsError, match="refusing to overwrite"):
        renderer.render(source, tmp_path / "third.mp4", ffmpeg, tmp_path / "third.plan.json", cache_dir)
