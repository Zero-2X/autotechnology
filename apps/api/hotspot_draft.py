"""Draft composition for the hotspot desk.

The model writes the article body from the verified hotspot, verified expert
quotes, and the AI panel's consensus.  The published body is just the model's
article: verified quotes stay in the draft's evidence list and the AI panel
stays in its own field, so they are shown in the desk but never printed in the
published copy.  A trailing source footer is stripped from the body as well.
"""

from __future__ import annotations

import json
import re
from typing import Any, Mapping, Sequence

SUPPORTED_PLATFORMS = ("小红书", "抖音", "YouTube", "TikTok", "X", "LinkedIn")

_SOURCE_LINE = re.compile(
    r"^\s*(?:来源|原文|参考|参考链接|信源|资料|出处|Source|Sources|URL|Link)\s*[:：]",
    re.IGNORECASE,
)
_BARE_URL = re.compile(r"^\s*https?://\S+\s*$", re.IGNORECASE)

_DRAFT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["canonical", "variants"],
    "properties": {
        "canonical": {
            "type": "object",
            "additionalProperties": False,
            "required": ["title", "body"],
            "properties": {
                "title": {"type": "string", "minLength": 1, "maxLength": 200},
                "body": {"type": "string", "minLength": 1, "maxLength": 6000},
            },
        },
        "variants": {
            "type": "array",
            "minItems": 1,
            "maxItems": 6,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["platform", "title", "body"],
                "properties": {
                    "platform": {"enum": list(SUPPORTED_PLATFORMS)},
                    "title": {"type": "string", "minLength": 1, "maxLength": 200},
                    "body": {"type": "string", "minLength": 1, "maxLength": 6000},
                },
            },
        },
    },
}


def strip_source_footer(body: str) -> str:
    """Drop source attribution lines and bare URLs from the published body."""
    kept = []
    for line in str(body or "").replace("\r\n", "\n").split("\n"):
        if _SOURCE_LINE.match(line) or _BARE_URL.match(line):
            continue
        kept.append(line)
    cleaned = "\n".join(kept)
    cleaned = re.sub(r"\n{3,}", "\\n", cleaned)
    return cleaned.strip()


_SECTION_HEADINGS = re.compile(
    r"^\s*#{1,3}\s*(?:专家观点|编辑部圆桌)",
)


def strip_appendix_sections(body: str) -> str:
    """Drop any appended 专家观点 / 编辑部圆桌 appendix from a stored body."""
    kept: list[str] = []
    skipping = False
    for line in str(body or "").replace("\r\n", "\n").split("\n"):
        if _SECTION_HEADINGS.match(line):
            skipping = True
            continue
        if skipping:
            stripped = line.strip()
            if stripped and not line.lstrip().startswith(("-", "原文", "分歧", "共识")):
                skipping = False
            else:
                continue
        kept.append(line)
    return "\n".join(kept)


def clean_published_body(body: str) -> str:
    """The body that goes into the published copy: just the article."""
    without_sections = strip_appendix_sections(body)
    return strip_source_footer(without_sections)


def draft_prompt(hotspot: Mapping[str, Any], panel: Mapping[str, Any],
                 evidence: Sequence[Mapping[str, Any]],
                 platforms: Sequence[str]) -> list[dict[str, str]]:
    quotes = [
        {"speaker": row.get("speaker"), "role": row.get("speaker_role"),
         "org": row.get("speaker_org"), "quote": row.get("claim_quote"),
         "source_url": row.get("source_url")}
        for row in evidence if row.get("quote_verified")
    ]
    subject = {
        "hotspot": {
            "title": hotspot.get("title"), "summary": hotspot.get("summary"),
            "category": hotspot.get("category"),
            "sources": [s.get("url") for s in hotspot.get("sources") or [] if s.get("fetch_ok")],
        },
        "verified_expert_quotes": quotes,
        "panel_consensus": panel.get("consensus"),
        "platforms": list(platforms),
    }
    return [
        {"role": "system", "content": (
            "You write an original Chinese technical article about a verified AI "
            "industry hotspot. Use only the supplied verified facts and quotes; do "
            "not invent numbers, dates, or claims. Write one canonical article and "
            "one variant per requested platform. Do not write a source list, a "
            "separate quotes section, or a roundtable section in the body."
        )},
        {"role": "user", "content": json.dumps(subject, ensure_ascii=False)},
    ]


def generate_draft(*, hotspot: Mapping[str, Any], panel: Mapping[str, Any],
                   evidence: Sequence[Mapping[str, Any]],
                   platforms: Sequence[str], model,
                   attempts: int = 3) -> Mapping[str, Any]:
    """Ask the model for canonical + per-platform copy, then clean the body.

    `model` is a callable matching `generate_structured`'s keyword shape:
    `model(messages=..., schema=..., purpose=...) -> Mapping`.
    """
    wanted = list(platforms)
    messages = draft_prompt(hotspot, panel, evidence, wanted)
    for _attempt in range(max(1, attempts)):
        raw = model(messages=messages, schema=dict(_DRAFT_SCHEMA), purpose="hotspot_draft")
        if not isinstance(raw, Mapping):
            continue
        canonical = raw.get("canonical")
        variants = raw.get("variants")
        if not isinstance(canonical, Mapping) or not isinstance(variants, list):
            continue
        if not str(canonical.get("title") or "").strip() or not str(canonical.get("body") or "").strip():
            continue
        by_platform = {}
        for item in variants:
            if not isinstance(item, Mapping):
                continue
            platform = str(item.get("platform") or "")
            if platform in wanted and platform not in by_platform:
                if str(item.get("title") or "").strip() and str(item.get("body") or "").strip():
                    by_platform[platform] = item
        if set(by_platform) != set(wanted):
            continue
        composed_canonical = {
            "title": str(canonical["title"]).strip(),
            "body": clean_published_body(str(canonical["body"])),
        }
        composed_variants = [
            {
                "platform": platform,
                "title": str(by_platform[platform]["title"]).strip(),
                "body": clean_published_body(str(by_platform[platform]["body"])),
            }
            for platform in wanted
        ]
        return {"canonical": composed_canonical, "variants": composed_variants}
    return {}
