"""Validation for imported draft covers (JPEG/PNG/WebP data URIs).

The hotspot desk never generates images.  An operator imports a real raster
file, declaring whether it came from the Codex built-in ImageGen or is an
owned non-AI asset.  The server validates the data URI, magic bytes, and size
before storing it on the draft; publishing then uses that exact asset.
"""

from __future__ import annotations

import base64
import binascii
from hashlib import sha256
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
COVER_SOURCES = frozenset({"codex_builtin_imagegen", "operator_import"})
COVER_PLATFORMS = frozenset({"小红书", "抖音"})


def validate_cover_data_uri(value: object) -> dict[str, Any]:
    """Validate a raster cover data URI and return its metadata.

    Raises ``HotspotError("INVALID_MEDIA", ...)`` for anything that is not a
    base64 JPEG/PNG/WebP of a sane size.  The returned record is safe to store
    on a draft and to hand to the browser launcher.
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
    mime_type = f"image/{kind}"
    return {
        "kind": "cover",
        "mime_type": mime_type,
        "data_uri": value.strip(),
        "size_bytes": len(content),
        "sha256": sha256(content).hexdigest(),
    }


def cover_from_draft(draft: dict[str, Any], platform: str) -> dict[str, Any] | None:
    """Return the imported raster cover for a platform, or None.

    Placeholder SVGs are ignored: they are not publishable media.
    """
    for asset in draft.get("media_assets") or []:
        if not isinstance(asset, dict):
            continue
        if asset.get("platform") != platform or asset.get("kind") != "cover":
            continue
        if asset.get("source") == "placeholder_svg":
            continue
        data_uri = str(asset.get("data_uri") or "")
        if _COVER_URI.fullmatch(data_uri):
            return asset
    return None
