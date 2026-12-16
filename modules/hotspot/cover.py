"""Topic-aware editorial cover generation for hotspot drafts.

The desk never asks an image API.  When a draft has no operator-imported
raster cover, the server renders a deterministic illustration from the
hotspot's own title and category (theme colours, abstract shapes, wrapped
title), so a published note never ships with a blank or solid-colour image.
"""

from __future__ import annotations

from hashlib import sha256
import io
import base64
from pathlib import Path
import re
from typing import Any

from .errors import HotspotError


COVER_WIDTH = 900
COVER_HEIGHT = 1200
# Bump when the cover artwork changes so stored auto covers are regenerated.
COVER_STYLE_VERSION = "cover-v2"
_FONT_CANDIDATES = (
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/System/Library/Fonts/PingFang.ttc",
)

_PALETTES = {
    "new_model": ((17, 32, 51), (37, 99, 235), (103, 232, 249), (244, 177, 131)),
    "agent_capability": ((24, 24, 44), (124, 58, 237), (244, 114, 182), (253, 224, 71)),
    "landing": ((14, 38, 34), (13, 148, 136), (110, 231, 183), (251, 146, 60)),
    "other": ((28, 29, 33), (37, 99, 235), (147, 197, 253), (251, 191, 36)),
}


def _font(size: int):
    from PIL import ImageFont

    for candidate in _FONT_CANDIDATES:
        path = Path(candidate)
        if path.is_file():
            try:
                return ImageFont.truetype(str(path), size)
            except OSError:
                continue
    return ImageFont.load_default()


def _wrap(text: str, width: int) -> list[str]:
    """Wrap mixed Chinese/Latin text into lines no longer than ``width``."""
    lines: list[str] = []
    for paragraph in str(text or "").splitlines():
        tokens = re.findall(r"[A-Za-z0-9_\-\.]+|\s+|.", paragraph)
        current = ""
        for token in tokens:
            if len((current + token).strip()) <= width:
                current += token
                continue
            if current.strip():
                lines.append(current.strip())
            current = token.strip()
        if current.strip():
            lines.append(current.strip())
    return lines[:5]


def generate_topic_cover(title: str, category: str = "other", *,
                         platform: str = "小红书",
                         width: int = COVER_WIDTH, height: int = COVER_HEIGHT) -> dict[str, Any]:
    """Render a deterministic, topic-related PNG cover and return an asset dict.

    The visual uses the hotspot title and category: theme colours selected by
    category, a seeded abstract composition, and the wrapped title.  Same
    title+category+platform -> same PNG.
    """
    from PIL import Image, ImageDraw

    clean_title = re.sub(r"\s+", " ", str(title or "")).strip() or "AI 热点"
    theme = _PALETTES.get(category, _PALETTES["other"])
    background, accent, highlight, warm = theme
    seed = int(sha256(f"{clean_title}|{category}|{platform}".encode("utf-8")).hexdigest()[:8], 16)

    image = Image.new("RGB", (width, height), background)
    draw = ImageDraw.Draw(image)

    # Vertical gradient so the background is never a flat solid colour.
    for y in range(height):
        ratio = y / max(1, height - 1)
        colour = tuple(
            int(background[i] + (accent[i] - background[i]) * (0.15 + 0.35 * ratio))
            for i in range(3)
        )
        draw.line((0, y, width, y), fill=colour)

    # Abstract composition seeded by the title: never a single flat block.
    def circle(cx: int, cy: int, radius: int, fill: tuple[int, int, int], alpha: int = 255) -> None:
        overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        ImageDraw.Draw(overlay).ellipse((cx - radius, cy - radius, cx + radius, cy + radius),
                                        fill=(*fill, alpha))
        image.paste(Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB"), (0, 0))

    positions = (
        ((width * 0.82, height * 0.14), width * 0.20, highlight, 190),
        ((width * 0.16, height * 0.80), width * 0.28, accent, 160),
        ((width * 0.72, height * 0.72), width * 0.13, warm, 170),
        ((width * 0.30, height * 0.28), width * 0.09, highlight, 130),
    )
    for index, ((cx, cy), radius, colour, alpha) in enumerate(positions):
        jitter = ((seed >> (index * 4)) & 0xF) - 8
        circle(int(cx) + jitter * 4, int(cy) + jitter * 3, int(radius), colour, alpha)

    for index in range(4):
        offset = (seed >> (index * 5)) & 0xFF
        draw.line((0, height * (0.30 + index * 0.13) + offset % 40,
                   width, height * (0.30 + index * 0.13) - offset % 30),
                  fill=tuple(int(c * 0.55 + accent[i] * 0.45) for i, c in enumerate(highlight)), width=2)

    # Wrapped title; size shrinks for long titles.  The cover is intentionally
    # title-only: no category badge or footer microcopy.
    title_font_size = 92 if len(clean_title) <= 18 else 78 if len(clean_title) <= 28 else 64
    title_font = _font(title_font_size)
    lines = _wrap(clean_title, max(6, int(width * 0.82 / (title_font_size * 0.62))))
    line_height = int(title_font_size * 1.28)
    block_height = max(0, len(lines) - 1) * line_height + title_font_size
    y = int((height - block_height) / 2)
    for line in lines:
        draw.text((78, y), line, font=title_font, fill=(255, 255, 255))
        y += line_height

    # A single decorative underline; no additional text.
    draw.rounded_rectangle((78, y + 24, 78 + 180, y + 36), radius=6, fill=warm)

    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    content = buffer.getvalue()
    if not content:
        raise HotspotError("COVER_GENERATION_FAILED", "主题配图生成失败")
    encoded = base64.b64encode(content).decode("ascii")
    return {
        "kind": "cover",
        "platform": platform,
        "source": "auto_illustration",
        "cover_version": COVER_STYLE_VERSION,
        "mime_type": "image/png",
        "data_uri": f"data:image/png;base64,{encoded}",
        "alt": clean_title[:120],
        "width": width,
        "height": height,
        "size_bytes": len(content),
        "sha256": sha256(content).hexdigest(),
        "ai_generated": False,
        "model_confirmed": False,
    }
