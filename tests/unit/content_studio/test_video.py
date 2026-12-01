import json
from pathlib import Path

import pytest

from modules.content_studio.video import VideoAssemblyError, assemble_image_video


def test_video_assembly_validates_inputs(tmp_path):
    with pytest.raises(VideoAssemblyError) as error:
        assemble_image_video([], tmp_path / "out.mp4")
    assert error.value.code == "INVALID_VIDEO_INPUT"

    image = tmp_path / "cover.svg"
    image.write_text("<svg />", encoding="utf-8")
    with pytest.raises(VideoAssemblyError) as error:
        assemble_image_video([image], tmp_path / "out.mp4")
    assert error.value.code == "INVALID_VIDEO_INPUT"


def test_video_assembly_records_imported_asset_provenance(tmp_path, monkeypatch):
    image_one = tmp_path / "one.png"
    image_two = tmp_path / "two.png"
    image_one.write_bytes(b"png-one")
    image_two.write_bytes(b"png-two")
    commands = []

    def fake_run(command, **kwargs):
        commands.append(command)
        Path(command[-1]).write_bytes(b"fake-mp4")
        return type("Completed", (), {"returncode": 0, "stderr": "", "stdout": ""})()

    monkeypatch.setattr("modules.content_studio.video.shutil.which", lambda _: "ffmpeg.exe")
    monkeypatch.setattr("modules.content_studio.video.subprocess.run", fake_run)
    provenance = tmp_path / "video.json"
    record = assemble_image_video(
        [image_one, image_two],
        tmp_path / "out.mp4",
        orientation="vertical",
        duration_seconds=8,
        provenance_path=provenance,
    )
    assert record["orientation"] == "vertical"
    assert record["width"] == 1080 and record["height"] == 1920
    assert record["mime_type"] == "video/mp4"
    assert len(record["image_sha256"]) == 2
    assert commands and "-filter_complex" in commands[0]
    saved = json.loads(provenance.read_text(encoding="utf-8"))
    assert saved["output_path"].endswith("out.mp4")


def test_caption_text_is_not_interpolated_into_ffmpeg_filter(tmp_path, monkeypatch):
    image = tmp_path / 'one.png'; image.write_bytes(b'fixture')
    calls = []
    def run(command, **kwargs):
        calls.append(command)
        Path(command[-1]).write_bytes(b'fixture-video')
        return type('Completed', (), {'returncode': 0, 'stderr': '', 'stdout': ''})()
    monkeypatch.setattr('modules.content_studio.video.subprocess.run', run)
    text = "百分之%{pts}不是证据：'字符也要保留"
    record = assemble_image_video([image], tmp_path / 'captioned.mp4', ffmpeg='fixture', captions=[text])
    graph = calls[0][calls[0].index('-filter_complex')+1]
    assert text not in graph and 'expansion=none' in graph
    assert (tmp_path / 'captioned-caption-0.txt').read_text(encoding='utf-8').replace('\n', '') == text
    assert record['production_method'] == 'captioned_image_sequence' and record['audio_present'] is False


def test_bilingual_caption_tracks_preserve_text_locale_and_aspect(tmp_path, monkeypatch):
    image = tmp_path / "one.png"
    image.write_bytes(b"fixture")
    commands = []

    def run(command, **kwargs):
        commands.append(command)
        Path(command[-1]).write_bytes(b"fixture-video")
        return type("Completed", (), {"returncode": 0, "stderr": "", "stdout": ""})()

    monkeypatch.setattr("modules.content_studio.video.subprocess.run", run)
    record = assemble_image_video([image], tmp_path / "bilingual.mp4", ffmpeg="fixture", orientation="landscape",
        captions=["Check one input."], secondary_captions=["先检查一个输入。"], primary_locale="en-US",
        secondary_locale="zh-CN", scene_ids=["input-01"], parent_version_id="studio-aabbccddeeff-vertical")
    text = (tmp_path / "bilingual-caption-0.txt").read_text(encoding="utf-8")
    assert text == "Check one input.\n先检查一个输入。"
    assert record["bilingual_subtitles"] is True
    assert record["template_version"] == "captioned-image-sequence-v1"
    assert record["version_id"] == "bilingual" and record["parent_version_id"] == "studio-aabbccddeeff-vertical"
    assert record["scene_ids"] == ["input-01"]
    assert (record["primary_locale"], record["secondary_locale"]) == ("en-US", "zh-CN")
    assert (record["width"], record["height"], record["orientation"]) == (1280, 720, "landscape")
    assert commands and "expansion=none" in commands[0][commands[0].index("-filter_complex") + 1]
    with pytest.raises(VideoAssemblyError, match="refusing to overwrite"):
        assemble_image_video([image], tmp_path / "bilingual.mp4", ffmpeg="fixture")

    with pytest.raises(VideoAssemblyError, match="secondary locale"):
        assemble_image_video([image], tmp_path / "mismatched.mp4", ffmpeg="fixture", captions=["Caption"],
            secondary_captions=["字幕"], primary_locale="zh-CN", secondary_locale="zh-CN")
