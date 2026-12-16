"""Validation for imported draft covers (JPEG/PNG/WebP data URIs).

An operator can import a real raster file, declaring whether it came from the
Codex built-in ImageGen or is an owned non-AI asset.  The server validates the
data URI, magic bytes, size, and rejects flat single-colour images before
storing it on the draft; publishing then uses that exact asset.  When no
raster cover was imported, the draft port renders a topic illustration (see
``cover.py``).
"""

from __future__ import annotations

import base64
import binascii
from hashlib import sha256
import io
import re
from typing import Any

from .errors import HotspotError


MAX_COVER_BYTES = 5_000_000
_COVER_URI = re.compile(r"^data:image/(jpeg|png|webp);base64,([A-Za-z0-9+/=]+)$")
_SIGNATURES = {
    "jpeg": b"\xff\xd8\xff",
    "png": b"\x89PNG\r\n\x1a\n",
    "webp": b"RIFF",
}
COVER_SOURCES = frozenset({"codex_builtin_imagegen", "operator_import", "auto_illustration"})
COVER_PLATFORMS = frozenset({"小红书", "抖音"})
MIN_COVER_DISTINCT_COLOURS = 12
_SAMPLE_SIZE = 48


def _is_flat_image(content: bytes) -> bool:
    """True when the decoded image is a single flat colour (a solid block).

    Samples a small grid rather than every pixel.  A JPEG's noise may produce
    a few near-identical colours, so colours within a small tolerance count as
    the same.  An image that fails to decode is treated as flat so it is
    rejected rather than stored.
    """
    try:
        from PIL import Image

        with Image.open(io.BytesIO(content)) as image:
            rgb = image.convert("RGB")
            rgb.thumbnail((_SAMPLE_SIZE, _SAMPLE_SIZE))
            pixels = list(rgb.getdata())
    except Exception:
        return True
    if not pixels:
        return True
    buckets: set[tuple[int, int, int]] = set()
    for red, green, blue in pixels:
        buckets.add((red // 8, green // 8, blue // 8))
    return len(buckets) < MIN_COVER_DISTINCT_COLOURS


def validate_cover_data_uri(value: object) -> dict[str, Any]:
    """Validate a raster cover data URI and return its metadata.

    Raises ``HotspotError("INVALID_MEDIA", ...)`` for anything that is not a
    base64 JPEG/PNG/WebP of a sane size, or for a flat single-colour image.
    """
    if not isinstance(value, str):
        raise HotspotError("INVALID_MEDIA", "配图必须是 data:image/...;base64 数据")
    match = _COVER_URI.fullmatch(value.strip())
    if not match:
        raise HotspotError(
            "INVALID_MEDIA",
            "配图必须是 JPEG、PNG 或 WebP 的 base64 data URI",
        )
    kind = match.group(1)
    try:
        content = base64.b64decode(match.group(2), validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HotspotError("INVALID_MEDIA", "配图不是有效的 base64 图片") from exc
    if not content or len(content) > MAX_COVER_BYTES:
        raise HotspotError("INVALID_MEDIA", "配图大小必须在 0 到 5 MB 之间")
    if len(content) <= len(_SIGNATURES[kind]) or not content.startswith(_SIGNATURES[kind]):
        raise HotspotError("INVALID_MEDIA", "配图内容与声明的图片格式不一致")
    if kind == "webp" and content[8:12] != b"WEBP":
        raise HotspotError("INVALID_MEDIA", "WebP 配图无效")
    if _is_flat_image(content):
        raise HotspotError(
            "INVALID_MEDIA",
            "配图不能是纯色图片，请导入带内容或主题相关的图片",
        )
    mime_type = f"image/{kind}"
    return {
        "kind": "cover",
        "mime_type": mime_type,
        "data_uri": value.strip(),
        "size_bytes": len(content),
        "sha256": sha256(content).hexdigest(),
    }


def _current_cover_version() -> str:
    from .cover import COVER_STYLE_VERSION
    return COVER_STYLE_VERSION


def cover_from_draft(draft: dict[str, Any], platform: str) -> dict[str, Any] | None:
    """Return the publishable raster cover for a platform, or None.

    Placeholder SVGs and flat single-colour images are ignored: they are not
    publishable media.
    """
    for asset in draft.get("media_assets") or []:
        if not isinstance(asset, dict):
            continue
        if asset.get("platform") != platform or asset.get("kind") != "cover":
            continue
        if asset.get("source") == "placeholder_svg":
            continue
        if (asset.get("source") == "auto_illustration"
                and asset.get("cover_version") != _current_cover_version()):
            # An illustration rendered by an older cover layout is replaced,
            # not published.
            continue
        data_uri = str(asset.get("data_uri") or "")
        if not _COVER_URI.fullmatch(data_uri):
            continue
        try:
            validate_cover_data_uri(data_uri)
        except HotspotError:
            continue
        return asset
    return None


def usable_media_assets(assets: object) -> list[dict[str, Any]]:
    """Return draft media assets with unusable covers removed.

    Keeps every non-cover asset; a cover must be a valid non-flat raster data
    URI.  Placeholder SVGs and flat single-colour images are dropped so the
    desk never presents them as an imported cover.
    """
    result: list[dict[str, Any]] = []
    if not isinstance(assets, list):
        return result
    for asset in assets:
        if not isinstance(asset, dict):
            continue
        if asset.get("kind") != "cover":
            result.append(asset)
            continue
        if asset.get("source") == "placeholder_svg":
            continue
        if (asset.get("source") == "auto_illustration"
                and asset.get("cover_version") != _current_cover_version()):
            continue
        data_uri = str(asset.get("data_uri") or "")
        try:
            validate_cover_data_uri(data_uri)
        except HotspotError:
            continue
        result.append(asset)
    return result
