"""Topic search seeds for Xiaohongshu publishing.

The desk does not invent final hashtags.  It derives short search seeds from
the hotspot's own title (product/model names) plus category and popular anchor
terms; the browser adapter then picks real topics from Xiaohongshu's own
suggestion list for those seeds, so every tag is an existing popular topic.
"""

from __future__ import annotations

import re

_LATIN = re.compile(r"[A-Za-z][A-Za-z0-9._-]{2,}")
_CATEGORY_SEEDS = {
    "new_model": ("AI大模型", "人工智能"),
    "agent_capability": ("AI Agent", "人工智能"),
    "landing": ("AI落地", "人工智能"),
    "other": ("人工智能",),
}
MAX_SEEDS = 5


def topic_seeds(title: str, category: str = "other") -> tuple[str, ...]:
    seeds: list[str] = []
    for match in _LATIN.finditer(str(title or "")):
        value = match.group(0).strip(".-_")
        if len(value) >= 3 and value.lower() not in {"the", "and", "for"} and value not in seeds:
            seeds.append(value)
        if len(seeds) >= 2:
            break
    for seed in (*_CATEGORY_SEEDS.get(category, _CATEGORY_SEEDS["other"]), "AI"):
        if seed not in seeds:
            seeds.append(seed)
    return tuple(seeds[:MAX_SEEDS])
