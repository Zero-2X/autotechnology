"""Build a vertical motion-video plan from a hotspot draft's own copy.

The plan matches the content studio's code-native motion template contract
(``validate_motion_plan``): 3-30 scenes, each 2-15 seconds, ``statement``
layout with a hook -> explain -> close shot sequence.  Pure text transform:
no model call and no invented facts; every on-screen line comes from the
platform variant's title/body.
"""

from __future__ import annotations

import re
from typing import Any

_SENTENCE_SPLIT = re.compile(r"(?<=[。！？!?；;])|\n+")
_MARKDOWN_PREFIX = re.compile(r"^\s*(?:[#>*\-•]+|\d+[.、)])\s*")
_MAX_SCENES = 6
_MAX_HEADING = 60
_MAX_CAPTION = 80
_MAX_SCENE_TEXT = _MAX_HEADING + _MAX_CAPTION


def _clean(text: str) -> str:
    value = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = [_MARKDOWN_PREFIX.sub("", line).strip() for line in value.split("\n")]
    return "\n".join(line for line in lines if line)


def _chunks(body: str) -> list[str]:
    """Split body into scene-sized text chunks (<=140 chars each)."""
    source = _clean(body)
    sentences = [part.strip() for part in _SENTENCE_SPLIT.split(source) if part and part.strip()]
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        while len(sentence) > _MAX_SCENE_TEXT:
            if current:
                chunks.append(current)
                current = ""
            chunks.append(sentence[:_MAX_SCENE_TEXT])
            sentence = sentence[_MAX_SCENE_TEXT:]
        if not sentence:
            continue
        if len(current) + len(sentence) <= _MAX_SCENE_TEXT:
            current += sentence
        else:
            if current:
                chunks.append(current)
            current = sentence
    if current:
        chunks.append(current)
    return chunks


def _scene(heading: str, caption: str, duration: float) -> dict[str, Any]:
    return {
        "heading": heading[:_MAX_HEADING],
        "caption": caption[:_MAX_CAPTION],
        "layout": "statement",
        "items": [],
        "duration_seconds": duration,
    }


def _from_text(text: str) -> dict[str, Any]:
    value = text.strip()
    heading = value[:_MAX_HEADING].strip()
    caption = value[_MAX_HEADING:_MAX_SCENE_TEXT].strip()
    seconds = max(4, min(9, round(len(value) / 8)))
    return _scene(heading, caption, float(seconds))


def motion_plan_for_variant(title: str, body: str) -> dict[str, Any]:
    """Return a validated-shape motion plan for a draft variant."""
    headline = _clean(title).replace("\n", " ").strip()[:100] or "热点速览"
    chunks = _chunks(body) or [headline]
    scenes: list[dict[str, Any]] = [_scene(headline, "", 3.0)]
    if len(chunks) == 1:
        scenes.append(_from_text(chunks[0]))
        scenes.append(_scene("关注后续进展", "", 3.0))
    else:
        explains = chunks[:-1]
        if len(explains) > _MAX_SCENES - 2:
            head = explains[: _MAX_SCENES - 3]
            tail = "".join(explains[_MAX_SCENES - 3:])[:_MAX_SCENE_TEXT]
            explains = head + [tail]
        for chunk in explains:
            scenes.append(_from_text(chunk))
        scenes.append(_from_text(chunks[-1]))
    return {
        "title": headline,
        "scenes": scenes[:_MAX_SCENES],
        "orientation": "vertical",
        "primary_locale": "zh-CN",
        "secondary_locale": None,
    }
