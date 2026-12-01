"""Deterministic technical QA for local MP4 files produced by the content studio."""

from __future__ import annotations

from datetime import datetime, timezone
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
from typing import Any, Mapping


RULE_VERSION = "video-technical-qa/v1"
_PROBE_TIMEOUT_SECONDS = 30


def resolve_ffprobe(*, ffprobe: str | None = None, ffmpeg: str | None = None) -> str | None:
    """Resolve ffprobe from an explicit setting, beside ffmpeg, or PATH."""
    configured = ffprobe or os.getenv("FFPROBE_EXECUTABLE")
    if configured:
        return str(configured)
    if ffmpeg:
        sibling = Path(ffmpeg).expanduser()
        candidate_names = ["ffprobe.exe", "ffprobe"] if sibling.suffix.lower() == ".exe" else ["ffprobe", "ffprobe.exe"]
        for name in candidate_names:
            candidate = sibling.with_name(name)
            if candidate.is_file():
                return str(candidate)
    return shutil.which("ffprobe")


def _rate(value: Any) -> float | None:
    if not isinstance(value, str):
        return None
    try:
        result = float(Fraction(value))
    except (ValueError, ZeroDivisionError, OverflowError):
        return None
    return result if result > 0 else None


def _number(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if result >= 0 else None


def _integer(value: Any) -> int | None:
    number = _number(value)
    return int(number) if number is not None and number.is_integer() else None


def _sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _base_report(expected: Mapping[str, Any], *, checked_at: datetime | None = None) -> dict[str, Any]:
    stamp = checked_at or datetime.now(timezone.utc)
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return {
        "schema_version": RULE_VERSION,
        "rule_version": RULE_VERSION,
        "status": "needs_review",
        "checked_at": stamp.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "probe": {"tool": "ffprobe", "version": None},
        "artifact": {"size_bytes": None, "sha256": None},
        "expected": {
            "container_format": "mp4",
            "width": expected.get("width"),
            "height": expected.get("height"),
            "frame_rate": expected.get("frame_rate", expected.get("fps")),
            "duration_seconds": expected.get("duration_seconds"),
            "video_codec": expected.get("video_codec", "h264"),
            "pixel_format": expected.get("pixel_format", "yuv420p"),
            "audio_present": expected.get("audio_present"),
            "sha256": expected.get("sha256"),
        },
        "observed": {
            "container_format": None, "duration_seconds": None, "width": None, "height": None,
            "frame_rate": None, "video_codec": None, "pixel_format": None,
            "audio_stream_count": None, "audio_codecs": [],
        },
        "checks": {},
        "findings": [],
    }


def _finding(report: dict[str, Any], *, code: str, message: str, check: str, severity: str = "error",
             observed: Any = None, expected: Any = None) -> None:
    report["findings"].append({
        "code": code,
        "severity": severity,
        "check": check,
        "message": message,
        "observed": observed,
        "expected": expected,
    })


def _finalize(report: dict[str, Any]) -> dict[str, Any]:
    statuses = set(report["checks"].values())
    if "failed" in statuses or any(row["severity"] == "error" for row in report["findings"]):
        report["status"] = "failed"
    elif "needs_review" in statuses or report["findings"]:
        report["status"] = "needs_review"
    else:
        report["status"] = "passed"
    return report


def inspect_video_file(
    path: str | Path,
    expected: Mapping[str, Any],
    *,
    ffprobe: str | None = None,
    ffmpeg: str | None = None,
    timeout_seconds: int = _PROBE_TIMEOUT_SECONDS,
    checked_at: datetime | None = None,
) -> dict[str, Any]:
    """Inspect an MP4 and compare its actual stream facts with the export plan.

    Probe and parse uncertainty is reported as ``needs_review``. A known file or
    profile mismatch is ``failed``. The report intentionally excludes raw
    ffprobe output and stderr.
    """
    target = Path(path).expanduser()
    report = _base_report(expected, checked_at=checked_at)
    try:
        if not target.is_file():
            report["checks"]["file"] = "failed"
            _finding(report, code="MEDIA_FILE_MISSING", check="file", message="成片文件不存在", observed=False, expected=True)
            return _finalize(report)
        stat = target.stat()
        report["artifact"]["size_bytes"] = stat.st_size
        if stat.st_size <= 0:
            report["checks"]["file"] = "failed"
            _finding(report, code="MEDIA_FILE_EMPTY", check="file", message="成片文件为空", observed=stat.st_size, expected="> 0")
            return _finalize(report)
        actual_hash = _sha256(target)
        report["artifact"]["sha256"] = actual_hash
        report["checks"]["file"] = "passed"
    except OSError:
        report["checks"]["file"] = "failed"
        _finding(report, code="MEDIA_FILE_UNREADABLE", check="file", message="成片文件无法读取", observed=None, expected="readable file")
        return _finalize(report)

    expected_hash = expected.get("sha256")
    if expected_hash is not None:
        hash_ok = isinstance(expected_hash, str) and actual_hash.lower() == expected_hash.lower()
        report["checks"]["hash"] = "passed" if hash_ok else "failed"
        if not hash_ok:
            _finding(report, code="VIDEO_OUTPUT_HASH_MISMATCH", check="hash", message="成片 SHA-256 与导出记录不一致", observed=actual_hash, expected=expected_hash)
    else:
        report["checks"]["hash"] = "passed"

    executable = resolve_ffprobe(ffprobe=ffprobe, ffmpeg=ffmpeg)
    if not executable:
        report["checks"].update({key: "needs_review" for key in ("probe", "container", "video_stream", "video_profile", "duration", "audio")})
        _finding(report, code="MEDIA_PROBE_UNAVAILABLE", check="probe", severity="warning", message="未找到 ffprobe，媒体属性需要人工复核", observed=None, expected="ffprobe available")
        return _finalize(report)

    command = [
        executable, "-v", "error", "-show_program_version", "-show_entries",
        "format=format_name,duration,size:stream=codec_type,codec_name,width,height,pix_fmt,avg_frame_rate,r_frame_rate,duration,sample_rate,channels",
        "-of", "json", str(target.resolve()),
    ]
    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=timeout_seconds, check=False)
    except subprocess.TimeoutExpired:
        report["checks"].update({key: "needs_review" for key in ("probe", "container", "video_stream", "video_profile", "duration", "audio")})
        _finding(report, code="MEDIA_PROBE_TIMEOUT", check="probe", severity="warning", message="ffprobe 检查超时，媒体属性需要人工复核", expected=f"timeout <= {timeout_seconds}s")
        return _finalize(report)
    except OSError:
        report["checks"].update({key: "needs_review" for key in ("probe", "container", "video_stream", "video_profile", "duration", "audio")})
        _finding(report, code="MEDIA_PROBE_UNAVAILABLE", check="probe", severity="warning", message="ffprobe 无法启动，媒体属性需要人工复核", expected="ffprobe executable")
        return _finalize(report)

    if completed.returncode != 0:
        report["checks"].update({key: "failed" for key in ("probe", "container", "video_stream", "video_profile", "duration", "audio")})
        _finding(report, code="MEDIA_PARSE_FAILED", check="probe", message="ffprobe 无法解析该媒体文件", observed="nonzero_exit", expected="valid MP4")
        return _finalize(report)
    try:
        data = json.loads(completed.stdout)
    except (TypeError, json.JSONDecodeError):
        report["checks"].update({key: "needs_review" for key in ("probe", "container", "video_stream", "video_profile", "duration", "audio")})
        _finding(report, code="MEDIA_PROBE_INVALID_JSON", check="probe", severity="warning", message="ffprobe 返回的数据无法解析", expected="JSON media facts")
        return _finalize(report)

    program_version = data.get("program_version")
    if isinstance(program_version, Mapping):
        report["probe"]["version"] = program_version.get("version")
    format_data = data.get("format") if isinstance(data.get("format"), Mapping) else {}
    streams = data.get("streams") if isinstance(data.get("streams"), list) else []
    video_streams = [row for row in streams if isinstance(row, Mapping) and row.get("codec_type") == "video"]
    audio_streams = [row for row in streams if isinstance(row, Mapping) and row.get("codec_type") == "audio"]
    format_name = format_data.get("format_name")
    format_names = [item.strip().lower() for item in format_name.split(",")] if isinstance(format_name, str) else []
    video = video_streams[0] if len(video_streams) == 1 else {}
    duration = _number(format_data.get("duration"))
    if duration is None and video:
        duration = _number(video.get("duration"))
    rate = None
    if video:
        rate = _rate(video.get("avg_frame_rate")) or _rate(video.get("r_frame_rate"))
    width, height = _integer(video.get("width")), _integer(video.get("height"))
    observed = report["observed"]
    observed.update({
        "container_format": format_name,
        "duration_seconds": duration,
        "width": width,
        "height": height,
        "frame_rate": rate,
        "video_codec": video.get("codec_name") if video else None,
        "pixel_format": video.get("pix_fmt") if video else None,
        "audio_stream_count": len(audio_streams),
        "audio_codecs": [str(row.get("codec_name")) for row in audio_streams if row.get("codec_name")],
    })

    container_ok = "mp4" in format_names
    report["checks"]["container"] = "passed" if container_ok else "failed"
    if not container_ok:
        _finding(report, code="VIDEO_CONTAINER_MISMATCH", check="container", message="成片容器不是可识别的 MP4", observed=format_name, expected="mp4")

    video_stream_ok = len(video_streams) == 1
    report["checks"]["video_stream"] = "passed" if video_stream_ok else "failed"
    if not video_stream_ok:
        _finding(report, code="VIDEO_STREAM_COUNT_MISMATCH", check="video_stream", message="成片必须恰好包含一个视频流", observed=len(video_streams), expected=1)

    expected_rate = _number(expected.get("frame_rate", expected.get("fps")))
    profile_fields_present = video_stream_ok and width is not None and height is not None and rate is not None and expected_rate is not None
    if not profile_fields_present:
        report["checks"]["video_profile"] = "failed"
        _finding(report, code="VIDEO_PROFILE_FACTS_MISSING", check="video_profile", message="无法取得完整的视频编码或画幅信息", observed={"width": width, "height": height, "frame_rate": rate}, expected="width, height, frame_rate, codec and pixel format")
    else:
        profile_ok = (
            width == expected.get("width")
            and height == expected.get("height")
            and abs(rate - expected_rate) <= 0.01
            and str(video.get("codec_name", "")).lower() == str(expected.get("video_codec", "h264")).lower()
            and str(video.get("pix_fmt", "")).lower() == str(expected.get("pixel_format", "yuv420p")).lower()
        )
        report["checks"]["video_profile"] = "passed" if profile_ok else "failed"
        if not profile_ok:
            _finding(report, code="VIDEO_PROFILE_MISMATCH", check="video_profile", message="成片编码、色彩格式、画幅或帧率与导出配置不一致", observed={"width": width, "height": height, "frame_rate": rate, "video_codec": video.get("codec_name"), "pixel_format": video.get("pix_fmt")}, expected=report["expected"])

    expected_duration = _number(expected.get("duration_seconds"))
    duration_ok = duration is not None and expected_duration is not None and abs(duration - expected_duration) <= 0.25
    report["checks"]["duration"] = "passed" if duration_ok else "failed"
    if not duration_ok:
        _finding(report, code="VIDEO_DURATION_MISMATCH", check="duration", message="成片时长与导出配置不一致", observed=duration, expected=expected_duration)

    expected_audio_present = expected.get("audio_present")
    if not isinstance(expected_audio_present, bool):
        report["checks"]["audio"] = "failed"
        _finding(report, code="VIDEO_AUDIO_EXPECTATION_MISSING", check="audio", message="导出记录未明确声明音轨预期", observed=expected_audio_present, expected="boolean")
    else:
        expected_audio_count = 1 if expected_audio_present else 0
        audio_codec = str(expected.get("audio_codec", "aac")).lower()
        audio_facts_ok = (not expected_audio_present) or (
            len(audio_streams) == 1
            and bool(audio_streams[0].get("codec_name"))
            and (_integer(audio_streams[0].get("sample_rate")) or 0) > 0
            and (_integer(audio_streams[0].get("channels")) or 0) > 0
        )
        audio_codec_ok = (not expected_audio_present) or (
            len(audio_streams) == 1 and str(audio_streams[0].get("codec_name", "")).lower() == audio_codec
        )
        audio_ok = len(audio_streams) == expected_audio_count and audio_facts_ok and audio_codec_ok
        report["checks"]["audio"] = "passed" if audio_ok else "failed"
        if not audio_ok:
            code = "VIDEO_AUDIO_STREAM_MISMATCH" if len(audio_streams) != expected_audio_count else "VIDEO_AUDIO_STREAM_INVALID" if not audio_facts_ok else "VIDEO_AUDIO_CODEC_MISMATCH"
            observed_audio = {"count": len(audio_streams), "codecs": observed["audio_codecs"], "sample_rates": [row.get("sample_rate") for row in audio_streams], "channels": [row.get("channels") for row in audio_streams]}
            expected_audio = {"count": expected_audio_count, "codec": audio_codec if expected_audio_present else None, "readable": bool(expected_audio_present)}
            _finding(report, code=code, check="audio", message="实际音轨数量、编码或可读性与导出记录不一致", observed=observed_audio, expected=expected_audio)

    format_size = _integer(format_data.get("size"))
    if format_size is not None and format_size != report["artifact"]["size_bytes"]:
        report["checks"]["container"] = "failed"
        _finding(report, code="VIDEO_SIZE_MISMATCH", check="container", message="ffprobe 文件大小与本机文件大小不一致", observed=format_size, expected=report["artifact"]["size_bytes"])
    report["checks"]["probe"] = "passed"
    return _finalize(report)


__all__ = ["RULE_VERSION", "inspect_video_file", "resolve_ffprobe"]
