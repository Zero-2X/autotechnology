"""Draft composition for the hotspot desk.

The model writes the article body from the verified hotspot, verified expert
quotes, and the AI panel's consensus.  Two sections are then appended
deterministically so the exported draft always keeps real, traceable expert
quotes separate from the AI roundtable judgment:

    专家观点（逐字引用，附原文链接）
    编辑部圆桌（AI 生成，非真实专家）

The model never writes those sections, so a quote cannot be paraphrased or a
link dropped by generation.
"""

from __future__ import annotations

import json
from typing import Any, Mapping, Sequence

EXPERT_SECTION_HEADING = "专家观点（逐字引用，附原文链接）"
PANEL_SECTION_HEADING = "编辑部圆桌（AI 生成，非真实专家）"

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


def expert_section(evidence: Sequence[Mapping[str, Any]]) -> str:
    """Verbatim verified quotes with attribution and the original URL."""
    lines = [f"## {EXPERT_SECTION_HEADING}", ""]
    for row in evidence:
        if not row.get("quote_verified"):
            continue
        who = str(row.get("speaker") or "").strip()
        role = str(row.get("speaker_role") or "").strip()
        org = str(row.get("speaker_org") or "").strip()
        suffix = "，".join(part for part in (role, org) if part)
        speaker = f"{who}（{suffix}）" if suffix else who
        lines.append(f"- {speaker}：{str(row.get('claim_quote') or '').strip()}")
        lines.append(f"  原文：{str(row.get('source_url') or '').strip()}")
    lines.append("")
    return "\n".join(lines)


def panel_section(panel: Mapping[str, Any]) -> str:
    """The AI roundtable's consensus and dissent, explicitly marked as AI."""
    lines = [f"## {PANEL_SECTION_HEADING}", ""]
    lines.append(f"共识：{str(panel.get('consensus') or '').strip()}")
    for item in panel.get("dissent") or []:
        note = str(item.get("note") or "").strip()
        if note:
            lines.append(f"分歧（{item.get('seat_id')}）：{note}")
    lines.append("")
    return "\n".join(lines)


def compose_sections(body: str, *, evidence: Sequence[Mapping[str, Any]],
                     panel: Mapping[str, Any]) -> str:
    """Append the two deterministic sections to a model-written body."""
    base = str(body or "").rstrip()
    return "\n\n".join(part for part in (
        base, expert_section(evidence).rstrip(), panel_section(panel).rstrip(),
    ) if part)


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
            "one variant per requested platform. Do not write a separate quotes or "
            "roundtable section; the server appends those from verified data."
        )},
        {"role": "user", "content": json.dumps(subject, ensure_ascii=False)},
    ]


def generate_draft(*, hotspot: Mapping[str, Any], panel: Mapping[str, Any],
                   evidence: Sequence[Mapping[str, Any]],
                   platforms: Sequence[str], model,
                   attempts: int = 3) -> Mapping[str, Any]:
    """Ask the model for canonical + per-platform copy, then append sections.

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
            "body": compose_sections(str(canonical["body"]), evidence=evidence, panel=panel),
        }
        composed_variants = [
            {
                "platform": platform,
                "title": str(by_platform[platform]["title"]).strip(),
                "body": compose_sections(str(by_platform[platform]["body"]),
                                         evidence=evidence, panel=panel),
            }
            for platform in wanted
        ]
        return {"canonical": composed_canonical, "variants": composed_variants}
    return {}
