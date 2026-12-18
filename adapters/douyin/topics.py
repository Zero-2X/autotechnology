"""Select real Douyin topics through the 「#添加话题」 suggestion popup.

Follows the reference xhs_auto flow (`_set_douyin_post_topics`): for each
search seed, click 「#添加话题」, type the seed, wait for the suggestion list
(`.mention-suggest-mount-dom`), click the exact matching suggestion so the
platform creates a real topic node, and return the chosen topics as ``#name``.
A seed without an exact suggestion is skipped — topics are never invented.
"""

from __future__ import annotations

import asyncio
from typing import Any, Sequence


async def _exact_suggestion(page: Any, root: Any, topic: str):
    """Return the visible exact-match suggestion locator, or None."""
    for _ in range(20):
        try:
            if await root.count():
                candidate = root.get_by_text(topic, exact=True).first
                if await candidate.count():
                    visible = await candidate.is_visible() if hasattr(candidate, 'is_visible') else True
                    if visible:
                        return candidate
        except Exception:
            pass
        await asyncio.sleep(0.3)
    return None


async def add_douyin_topics(page: Any, seeds: Sequence[str]) -> list[str]:
    """Pick real topics from Douyin's own suggestion list for each seed."""
    chosen: list[str] = []
    seen: set[str] = set()
    for raw in seeds:
        topic = str(raw or "").strip().lstrip("#").strip()[:30]
        if not topic or topic.lower() in seen:
            continue
        try:
            trigger = page.get_by_text("#添加话题", exact=True).first
            if not await trigger.count():
                continue
            await trigger.click()
            await asyncio.sleep(0.3)
            await page.keyboard.insert_text(topic)
            suggestion_root = page.locator(".mention-suggest-mount-dom").last
            candidate = await _exact_suggestion(page, suggestion_root, topic)
            if candidate is None:
                # No exact suggestion: undo the typed seed, keep the body
                # untouched, and skip this topic.
                await page.keyboard.press("Escape")
                await asyncio.sleep(0.2)
                try:
                    await page.keyboard.press("Control+z")
                except Exception:
                    pass
                await asyncio.sleep(0.2)
                continue
            await candidate.click()
            await asyncio.sleep(0.35)
            chosen.append(f"#{topic}")
            seen.add(topic.lower())
        except Exception:
            continue
    return chosen
