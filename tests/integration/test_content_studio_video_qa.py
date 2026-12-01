from __future__ import annotations

import json
import shutil
import struct
import wave
import zlib
from pathlib import Path

import pytest

from modules.content_studio.video import assemble_image_video


def _png_chunk(kind: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)


def _tiny_png(path: Path) -> None:
    width = height = 2
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    rows = b"\x00\x27\x79\xb5\x27\x79\xb5" * height
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", header) + _png_chunk(b"IDAT", zlib.compress(rows)) + _png_chunk(b"IEND", b""))


def _tiny_wav(path: Path, duration: float = 1.0) -> None:
    frames = int(16000 * duration)
    with wave.open(str(path), "wb") as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(16000)
        stream.writeframes(b"\x00\x00" * frames)


def test_image_sequence_export_probes_silent_and_audio_mp4_with_provenance(tmp_path):
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        pytest.skip("FFmpeg/ffprobe are required for local MP4 technical QA")
    image = tmp_path / "scene.png"
    _tiny_png(image)

    silent_sidecar = tmp_path / "silent.json"
    silent = assemble_image_video([image], tmp_path / "silent.mp4", orientation="vertical", duration_seconds=2,
                                  ffmpeg=ffmpeg, ffprobe=ffprobe, provenance_path=silent_sidecar)
    assert silent["technical_qa"]["status"] == "passed"
    assert silent["technical_qa"]["observed"]["width"] == 1080
    assert silent["technical_qa"]["observed"]["height"] == 1920
    assert silent["technical_qa"]["observed"]["frame_rate"] == 30
    assert silent["technical_qa"]["observed"]["audio_stream_count"] == 0
    assert silent["output_size_bytes"] == Path(silent["output_path"]).stat().st_size
    assert silent["output_sha256"] == silent["technical_qa"]["artifact"]["sha256"]
    assert silent["technical_qa"] == json.loads(silent_sidecar.read_text(encoding="utf-8"))["technical_qa"]

    voice = tmp_path / "voice.wav"
    _tiny_wav(voice)
    voiced = assemble_image_video([image], tmp_path / "voiced.mp4", orientation="landscape", duration_seconds=2,
                                  audio_path=voice, ffmpeg=ffmpeg, ffprobe=ffprobe)
    assert voiced["technical_qa"]["status"] == "passed"
    assert voiced["technical_qa"]["observed"]["width"] == 1280
    assert voiced["technical_qa"]["observed"]["height"] == 720
    assert voiced["technical_qa"]["observed"]["audio_stream_count"] == 1
    assert voiced["technical_qa"]["observed"]["audio_codecs"] == ["aac"]
