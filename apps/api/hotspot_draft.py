"""Draft composition for the hotspot desk.

The model writes the article body from the verified hotspot, verified expert
quotes, and the AI panel's consensus.  The published body is just the model's
article: verified quotes stay in the draft's evidence list and the AI panel
stays in its own field, so they are shown in the desk but never printed in the
published copy.  A trailing source footer is stripped from the body as well.
"""

from __future__ import annotations

import json
from typing import Any, Mapping, Sequence

from modules.hotspot.body import clean_published_body, strip_source_footer

SUPPORTED_PLATFORMS = ("小红书", "抖音", "YouTube", "TikTok", "X", "LinkedIn")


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


_PLATFORM_TITLE_LIMITS = {"小红书": 20, "抖音": 30}


def _platform_title(platform: str, title: str) -> str:
    limit = _PLATFORM_TITLE_LIMITS.get(platform)
    return title[:limit].strip() if limit and len(title) > limit else title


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
        from modules.hotspot.topics import topic_seeds
        seeds = list(topic_seeds(hotspot.get("title") or "",
                                 hotspot.get("category") or "other"))
        composed_variants = [
            {
                "platform": platform,
                "title": _platform_title(platform, str(by_platform[platform]["title"]).strip()),
                "body": clean_published_body(str(by_platform[platform]["body"])),
                "hashtags": seeds,
            }
            for platform in wanted
        ]
        return {"canonical": composed_canonical, "variants": composed_variants}
    return {}


__all__ = ["clean_published_body", "generate_draft", "strip_source_footer"]
