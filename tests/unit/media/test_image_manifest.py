import hashlib
import json
import struct

import pytest

from modules.media.image_manifest import ImageManifestError, inspect_raster, load_verified_manifest


def _png(width=5, height=3):
    return b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x0dIHDR" + struct.pack(">II", width, height)


def _jpeg(width=5, height=3):
    frame = b"\x08" + struct.pack(">HH", height, width) + b"\x03" + b"\x01\x11\x00" * 3
    return b"\xff\xd8\xff\xc0" + struct.pack(">H", len(frame) + 2) + frame


def _webp(width=5, height=3):
    payload = b"\x00" * 4 + (width - 1).to_bytes(3, "little") + (height - 1).to_bytes(3, "little")
    return b"RIFF" + (4 + 8 + 10).to_bytes(4, "little") + b"WEBPVP8X" + (10).to_bytes(4, "little") + payload


@pytest.mark.parametrize(
    ("data", "mime_type"),
    [(_png(), "image/png"), (_jpeg(), "image/jpeg"), (_webp(), "image/webp")],
)
def test_inspect_raster_reads_format_and_dimensions(data, mime_type):
    assert inspect_raster(data) == {"mime_type": mime_type, "width": 5, "height": 3}


def test_inspect_raster_rejects_unknown_or_truncated_image():
    with pytest.raises(ImageManifestError, match="signature"):
        inspect_raster(b"not an image")
    with pytest.raises(ImageManifestError, match="IHDR"):
        inspect_raster(b"\x89PNG\r\n\x1a\n")


def test_load_verified_manifest_checks_file_hash_format_and_dimensions(tmp_path):
    data = _png()
    image = tmp_path / "cover.png"
    image.write_bytes(data)
    manifest = tmp_path / "imagegen-manifest.json"
    asset = {
        "asset_id": "cover-1",
        "file": "cover.png",
        "source": "codex_builtin_imagegen",
        "model_confirmed": False,
        "image_prompt": "Synthetic manifest fixture",
        "mime_type": "image/png",
        "width": 5,
        "height": 3,
        "sha256": hashlib.sha256(data).hexdigest(),
    }
    manifest.write_text(json.dumps({"version": 1, "assets": [asset]}), encoding="utf-8")

    assert load_verified_manifest(manifest)["assets"][0]["asset_id"] == "cover-1"

    image.write_bytes(_png(width=6))
    with pytest.raises(ImageManifestError, match="sha256 mismatch"):
        load_verified_manifest(manifest)


@pytest.mark.parametrize("unsafe_path", ["../cover.png", "folder/../../cover.png", "C:/outside.png", "folder\\cover.png"])
def test_load_verified_manifest_rejects_unsafe_paths(tmp_path, unsafe_path):
    manifest = tmp_path / "imagegen-manifest.json"
    asset = {
        "asset_id": "cover-1",
        "file": unsafe_path,
        "source": "codex_builtin_imagegen",
        "model_confirmed": False,
        "image_prompt": "Synthetic manifest fixture",
    }
    manifest.write_text(json.dumps({"version": 1, "assets": [asset]}), encoding="utf-8")

    with pytest.raises(ImageManifestError, match="safe relative path|forward-slash relative path"):
        load_verified_manifest(manifest)


def test_load_verified_manifest_rejects_duplicate_ids(tmp_path):
    data = _png()
    (tmp_path / "cover.png").write_bytes(data)
    asset = {
        "asset_id": "cover-1",
        "file": "cover.png",
        "source": "codex_builtin_imagegen",
        "model_confirmed": False,
        "image_prompt": "Synthetic manifest fixture",
        "mime_type": "image/png",
        "width": 5,
        "height": 3,
        "sha256": hashlib.sha256(data).hexdigest(),
    }
    manifest = tmp_path / "imagegen-manifest.json"
    manifest.write_text(json.dumps({"version": 1, "assets": [asset, asset]}), encoding="utf-8")

    with pytest.raises(ImageManifestError, match="duplicate asset_id"):
        load_verified_manifest(manifest)
