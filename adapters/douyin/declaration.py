"""Select Douyin's official AI-content self-declaration on the publish page.

Douyin's creator centre has a 「自主声明」 section; for AI-assisted content the
operator-facing option is 「内容由AI生成」.  Selectors follow the reference
xhs_auto automation (`_select_douyin_self_declaration_ai`).  Best-effort: a
missing control returns False and never blocks the rest of the draft.
"""

from __future__ import annotations

import asyncio
from typing import Any

_TRIGGERS = (
    "section.wrapper-MLZdnB .selectBox-buZRzi",
    "section.wrapper-MLZdnB .selectText-XSrMFZ",
    "section:has-text('自主声明') .selectBox-buZRzi",
    "section:has-text('自主声明')",
    "text=请选择自主声明",
    "text=自主声明",
)
_MODAL_MARKER = "对作品内容添加声明"
_OPTIONS = (
    "label.semi-radio:has-text('内容由AI生成')",
    ".semi-radio-addon:has-text('内容由AI生成')",
    "text=内容由AI生成",
)
_CONFIRMS = (
    "button:has-text('确定')",
    ".semi-button:has-text('确定')",
    "text=确定",
)


async def select_ai_declaration(page: Any) -> bool:
    """Open the 自主声明 picker, choose 「内容由AI生成」, confirm. Returns success."""
    try:
        already = await page.evaluate(
            """() => {
                const body = document.body ? (document.body.innerText || '') : '';
                const section = Array.from(document.querySelectorAll('section, div'))
                    .find((el) => (el.innerText || '').includes('自主声明'));
                const text = section ? (section.innerText || '') : body;
                return text.includes('内容由AI生成') && !text.includes('请选择自主声明');
            }"""
        )
        if already:
            return True
    except Exception:
        pass
    clicked = False
    for selector in _TRIGGERS:
        try:
            locator = page.locator(selector).first
            if await locator.count() and await locator.is_visible():
                await locator.click()
                clicked = True
                break
        except Exception:
            continue
    if not clicked:
        return False
    await asyncio.sleep(0.4)
    try:
        modal = page.locator(f".semi-modal-content:has-text('{_MODAL_MARKER}')").last
        if not await modal.count():
            return False
    except Exception:
        return False
    picked = False
    for selector in _OPTIONS:
        try:
            option = modal.locator(selector).first
            if await option.count() and await option.is_visible():
                await option.click()
                picked = True
                break
        except Exception:
            continue
    if not picked:
        return False
    await asyncio.sleep(0.3)
    for selector in _CONFIRMS:
        try:
            confirm = modal.locator(selector).last
            if await confirm.count() and await confirm.is_visible() and await confirm.is_enabled():
                await confirm.click()
                await asyncio.sleep(0.4)
                return True
        except Exception:
            continue
    return False
