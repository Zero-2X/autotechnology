"""Integrity checks for the local Codex ImageGen asset manifest."""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path, PurePosixPath
from typing import Any


SUPPORTED_MIME_TYPES = {"image/png", "image/jpeg", "image/webp"}
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


class ImageManifestError(ValueError):
    """The manifest or one of its registered files failed integrity checks."""


def inspect_raster(data: bytes) -> dict[str, Any]:
    """Return the detected MIME and pixel dimensions for PNG, JPEG, or WebP."""
    if data.startswith(PNG_SIGNATURE):
        if len(data) < 24 or data[12:16] != b"IHDR":
            raise ImageManifestError("PNG IHDR header is missing or truncated")
        width, height = struct.unpack(">II", data[16:24])
        mime_type = "image/png"
    elif data.startswith(b"\xff\xd8\xff"):
        width, height = _jpeg_dimensions(data)
        mime_type = "image/jpeg"
    elif len(data) >= 20 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        width, height = _webp_dimensions(data)
        mime_type = "image/webp"
    else:
        raise ImageManifestError("file signature is not PNG, JPEG, or WebP")
    if width <= 0 or height <= 0:
        raise ImageManifestError("image dimensions must be positive")
    return {"mime_type": mime_type, "width": width, "height": height}


def _jpeg_dimensions(data: bytes) -> tuple[int, int]:
    offset = 2
    start_of_frame = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
    while offset + 4 <= len(data):
        if data[offset] != 0xFF:
            offset += 1
            continue
        while offset < len(data) and data[offset] == 0xFF:
            offset += 1
        if offset >= len(data):
            break
        marker = data[offset]
        offset += 1
        if marker in {0xD8, 0xD9, 0x01} or 0xD0 <= marker <= 0xD7:
            continue
        if offset + 2 > len(data):
            break
        segment_length = int.from_bytes(data[offset : offset + 2], "big")
        if segment_length < 2 or offset + segment_length > len(data):
            break
        if marker in start_of_frame:
            if segment_length < 7:
                break
            height = int.from_bytes(data[offset + 3 : offset + 5], "big")
            width = int.from_bytes(data[offset + 5 : offset + 7], "big")
            return width, height
        if marker == 0xDA:
            break
        offset += segment_length
    raise ImageManifestError("JPEG frame dimensions are missing or truncated")


def _webp_dimensions(data: bytes) -> tuple[int, int]:
    chunk = data[12:16]
    if chunk == b"VP8X" and len(data) >= 30:
        width = 1 + int.from_bytes(data[24:27], "little")
        height = 1 + int.from_bytes(data[27:30], "little")
        return width, height
    if chunk == b"VP8 " and len(data) >= 30:
        if data[23:26] != b"\x9d\x01\x2a":
            raise ImageManifestError("WebP VP8 frame marker is invalid")
        width = int.from_bytes(data[26:28], "little") & 0x3FFF
        height = int.from_bytes(data[28:30], "little") & 0x3FFF
        return width, height
    if chunk == b"VP8L" and len(data) >= 25 and data[20] == 0x2F:
        b1, b2, b3, b4 = data[21:25]
        width = 1 + b1 + ((b2 & 0x3F) << 8)
        height = 1 + ((b2 & 0xC0) >> 6) + (b3 << 2) + ((b4 & 0x0F) << 10)
        return width, height
    raise ImageManifestError("unsupported or truncated WebP frame")


def _load_manifest(manifest_path: Path) -> tuple[dict[str, Any], Path]:
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ImageManifestError(f"cannot read manifest: {exc}") from exc
    if not isinstance(payload, dict) or payload.get("version") != 1 or not isinstance(payload.get("assets"), list):
        raise ImageManifestError("manifest must be an object with version 1 and an assets array")
    return payload, manifest_path.parent.resolve()


def _asset_file(asset: dict[str, Any], root: Path) -> tuple[Path, bytes]:
    asset_id = str(asset.get("asset_id") or "<missing-id>")
    relative = asset.get("file")
    if not isinstance(relative, str) or not relative or "\\" in relative:
        raise ImageManifestError(f"{asset_id}: file must be a forward-slash relative path")
    posix = PurePosixPath(relative)
    if posix.is_absolute() or any(part in {"", ".", ".."} or ":" in part for part in posix.parts):
        raise ImageManifestError(f"{asset_id}: file path is not a safe relative path")
    candidate = root.joinpath(*posix.parts).resolve()
    if root not in candidate.parents or not candidate.is_file():
        raise ImageManifestError(f"{asset_id}: file is missing or resolves outside the asset directory")
    try:
        data = candidate.read_bytes()
    except OSError as exc:
        raise ImageManifestError(f"{asset_id}: cannot read file: {exc}") from exc
    if not data:
        raise ImageManifestError(f"{asset_id}: file is empty")
    return candidate, data


def _validate_asset_shape(asset: Any, seen: set[str]) -> dict[str, Any]:
    if not isinstance(asset, dict):
        raise ImageManifestError("every manifest asset must be an object")
    asset_id = asset.get("asset_id")
    if not isinstance(asset_id, str) or not asset_id.strip():
        raise ImageManifestError("asset_id must be a non-empty string")
    if asset_id in seen:
        raise ImageManifestError(f"{asset_id}: duplicate asset_id")
    seen.add(asset_id)
    if asset.get("source") != "codex_builtin_imagegen":
        raise ImageManifestError(f"{asset_id}: source must be codex_builtin_imagegen")
    if not isinstance(asset.get("model_confirmed"), bool):
        raise ImageManifestError(f"{asset_id}: model_confirmed must be an explicit boolean")
    if not isinstance(asset.get("image_prompt"), str) or not asset["image_prompt"].strip():
        raise ImageManifestError(f"{asset_id}: image_prompt must be a non-empty string")
    return asset


def update_manifest_metadata(manifest_path: Path) -> int:
    """Populate hash/dimension/MIME values from each file's actual bytes."""
    payload, root = _load_manifest(manifest_path)
    seen: set[str] = set()
    for raw_asset in payload["assets"]:
        asset = _validate_asset_shape(raw_asset, seen)
        _, data = _asset_file(asset, root)
        asset.update(inspect_raster(data))
        asset["sha256"] = hashlib.sha256(data).hexdigest()
    manifest_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return len(payload["assets"])


def load_verified_manifest(manifest_path: Path) -> dict[str, Any]:
    """Load only if every listed file matches its checked-in metadata."""
    payload, root = _load_manifest(manifest_path)
    seen: set[str] = set()
    for raw_asset in payload["assets"]:
        asset = _validate_asset_shape(raw_asset, seen)
        _, data = _asset_file(asset, root)
        actual = inspect_raster(data)
        actual["sha256"] = hashlib.sha256(data).hexdigest()
        for field in ("sha256", "mime_type", "width", "height"):
            expected = asset.get(field)
            if expected != actual[field]:
                raise ImageManifestError(f"{asset['asset_id']}: {field} mismatch (expected {expected!r}, actual {actual[field]!r})")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate the local Codex ImageGen asset manifest.")
    parser.add_argument("--manifest", type=Path, default=Path("apps/web-console/src/assets/imagegen-manifest.json"))
    parser.add_argument("--write-metadata", action="store_true", help="write actual file SHA-256, MIME, width, and height into the manifest")
    args = parser.parse_args()
    try:
        count = update_manifest_metadata(args.manifest) if args.write_metadata else len(load_verified_manifest(args.manifest)["assets"])
    except ImageManifestError as exc:
        print(f"image_manifest_error: {exc}")
        return 1
    action = "updated" if args.write_metadata else "verified"
    print(f"image_manifest_{action}={count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
