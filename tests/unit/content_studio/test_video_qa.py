from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from modules.content_studio.video_qa import inspect_video_file, resolve_ffprobe


def _facts(path: Path, *, width=1280, height=720, fps="30/1", duration="4.000000", codec="h264", pixel_format="yuv420p", audio=()):
    return {
        "program_version": {"version": "fixture 1.0"},
        "format": {"format_name": "mov,mp4,m4a,3gp,3g2,mj2", "duration": duration, "size": str(path.stat().st_size)},
        "streams": [
            {"codec_type": "video", "codec_name": codec, "width": width, "height": height,
             "pix_fmt": pixel_format, "avg_frame_rate": fps, "r_frame_rate": fps},
            *audio,
        ],
    }


def _expected(path: Path, **values):
    return {"width": 1280, "height": 720, "frame_rate": 30, "duration_seconds": 4,
            "audio_present": False, "sha256": sha256(path.read_bytes()).hexdigest() if path.is_file() else None, **values}


def test_video_qa_passes_realistic_probe_facts_and_records_file_hash(tmp_path, monkeypatch):
    target = tmp_path / "video.mp4"
    target.write_bytes(b"synthetic-mp4-bytes")
    facts = _facts(target)

    def run(command, **kwargs):
        assert command[0] == "ffprobe-fixture"
        assert "-show_program_version" in command
        return SimpleNamespace(returncode=0, stdout=json.dumps(facts), stderr="")

    monkeypatch.setattr("modules.content_studio.video_qa.subprocess.run", run)
    report = inspect_video_file(target, _expected(target), ffprobe="ffprobe-fixture")

    assert report["status"] == "passed"
    assert all(value == "passed" for value in report["checks"].values())
    assert report["probe"]["version"] == "fixture 1.0"
    assert report["artifact"]["size_bytes"] == len(b"synthetic-mp4-bytes")
    assert report["artifact"]["sha256"] == sha256(target.read_bytes()).hexdigest()
    assert report["observed"]["frame_rate"] == 30


@pytest.mark.parametrize(
    ("facts_update", "expected_update", "code"),
    [
        ({"format": {"format_name": "mov", "duration": "4", "size": "4"}}, {}, "VIDEO_CONTAINER_MISMATCH"),
        ({"streams": []}, {}, "VIDEO_STREAM_COUNT_MISMATCH"),
        ({"streams": [{"codec_type": "video", "codec_name": "h264", "width": 640, "height": 720, "pix_fmt": "yuv420p", "avg_frame_rate": "30/1"}]}, {}, "VIDEO_PROFILE_MISMATCH"),
        ({"format": {"format_name": "mov,mp4", "duration": "3", "size": "4"}}, {}, "VIDEO_DURATION_MISMATCH"),
        ({}, {"audio_present": True}, "VIDEO_AUDIO_STREAM_MISMATCH"),
        ({}, {"sha256": "0" * 64}, "VIDEO_OUTPUT_HASH_MISMATCH"),
    ],
)
def test_video_qa_returns_failed_for_deterministic_mismatches(tmp_path, monkeypatch, facts_update, expected_update, code):
    target = tmp_path / "video.mp4"
    target.write_bytes(b"bytes")
    facts = _facts(target)
    for key, value in facts_update.items():
        facts[key] = value
    monkeypatch.setattr("modules.content_studio.video_qa.subprocess.run", lambda *args, **kwargs: SimpleNamespace(
        returncode=0, stdout=json.dumps(facts), stderr=""))

    report = inspect_video_file(target, _expected(target, **expected_update), ffprobe="ffprobe-fixture")

    assert report["status"] == "failed"
    assert code in {row["code"] for row in report["findings"]}


def test_video_qa_needs_review_when_probe_is_missing_or_times_out(tmp_path, monkeypatch):
    target = tmp_path / "video.mp4"
    target.write_bytes(b"bytes")
    monkeypatch.delenv("FFPROBE_EXECUTABLE", raising=False)
    monkeypatch.setattr("modules.content_studio.video_qa.shutil.which", lambda name: None)
    unavailable = inspect_video_file(target, _expected(target))
    assert unavailable["status"] == "needs_review"
    assert unavailable["findings"][0]["code"] == "MEDIA_PROBE_UNAVAILABLE"

    monkeypatch.setattr("modules.content_studio.video_qa.subprocess.run", lambda *args, **kwargs: (_ for _ in ()).throw(__import__("subprocess").TimeoutExpired(args[0], kwargs["timeout"])))
    timeout = inspect_video_file(target, _expected(target), ffprobe="ffprobe-fixture")
    assert timeout["status"] == "needs_review"
    assert timeout["findings"][0]["code"] == "MEDIA_PROBE_TIMEOUT"


@pytest.mark.parametrize(
    ("returncode", "stdout", "status", "code"),
    [
        (1, "", "failed", "MEDIA_PARSE_FAILED"),
        (0, "not-json", "needs_review", "MEDIA_PROBE_INVALID_JSON"),
    ],
)
def test_video_qa_handles_invalid_probe_results_without_exposing_stderr(tmp_path, monkeypatch, returncode, stdout, status, code):
    target = tmp_path / "video.mp4"
    target.write_bytes(b"bytes")
    monkeypatch.setattr("modules.content_studio.video_qa.subprocess.run", lambda *args, **kwargs: SimpleNamespace(
        returncode=returncode, stdout=stdout, stderr="private diagnostic output"))

    report = inspect_video_file(target, _expected(target), ffprobe="ffprobe-fixture")

    assert report["status"] == status
    assert report["findings"][0]["code"] == code
    assert "private diagnostic output" not in json.dumps(report)


def test_video_qa_fails_for_missing_or_empty_files(tmp_path):
    missing = inspect_video_file(tmp_path / "missing.mp4", _expected(tmp_path / "missing.mp4"), ffprobe="ffprobe-fixture")
    assert missing["status"] == "failed" and missing["findings"][0]["code"] == "MEDIA_FILE_MISSING"
    empty_path = tmp_path / "empty.mp4"
    empty_path.write_bytes(b"")
    empty = inspect_video_file(empty_path, _expected(empty_path), ffprobe="ffprobe-fixture")
    assert empty["status"] == "failed" and empty["findings"][0]["code"] == "MEDIA_FILE_EMPTY"


def test_resolve_ffprobe_prefers_explicit_then_sibling_then_path(tmp_path, monkeypatch):
    ffmpeg = tmp_path / "ffmpeg.exe"
    sibling = tmp_path / "ffprobe.exe"
    ffmpeg.write_bytes(b"")
    sibling.write_bytes(b"")
    monkeypatch.setattr("modules.content_studio.video_qa.shutil.which", lambda name: "PATH-FFPROBE")
    assert resolve_ffprobe(ffprobe="EXPLICIT") == "EXPLICIT"
    assert resolve_ffprobe(ffmpeg=str(ffmpeg)) == str(sibling)
    sibling.unlink()
    assert resolve_ffprobe(ffmpeg=str(ffmpeg)) == "PATH-FFPROBE"
