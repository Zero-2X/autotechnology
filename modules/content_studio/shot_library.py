"""Versioned, bounded shot roles for subtitle-led technical explainers."""
from __future__ import annotations

from copy import deepcopy
from typing import Any


SHOT_LIBRARY_VERSION = "technical-explainer-shots-v1"

SHOT_LIBRARY: dict[str, dict[str, Any]] = {
    "hook": {
        "label": "具体问题",
        "layout": "statement",
        "layouts": ["statement"],
        "min_items": 0,
        "max_items": 0,
        "duration_suggestion_seconds": [3, 6],
        "description": "用一个具体疑问、异常现象或结果开场。",
        "motion_intent": "主体平滑进入并轻推近，先落在问题字幕上。",
    },
    "explain": {
        "label": "解释一个判断",
        "layout": "statement",
        "layouts": ["statement"],
        "min_items": 0,
        "max_items": 0,
        "duration_suggestion_seconds": [5, 10],
        "description": "解释一个核心事实或判断，保留必要条件。",
        "motion_intent": "主体轻微漂移，字幕保持稳定可读。",
    },
    "process": {
        "label": "过程流转",
        "layout": "process",
        "layouts": ["process"],
        "min_items": 2,
        "max_items": 3,
        "duration_suggestion_seconds": [6, 12],
        "description": "按真实先后顺序展示两到三个步骤。",
        "motion_intent": "连续主体沿路径移动，当前步骤逐个点亮。",
    },
    "compare": {
        "label": "选择对比",
        "layout": "comparison",
        "layouts": ["comparison"],
        "min_items": 2,
        "max_items": 2,
        "duration_suggestion_seconds": [6, 12],
        "description": "比较同一层面的两种做法及其代价，不制造胜负。",
        "motion_intent": "左右分屏有节奏地展开，主体停在比较焦点。",
    },
    "evidence": {
        "label": "核验证据",
        "layout": "checklist",
        "layouts": ["checklist"],
        "min_items": 2,
        "max_items": 3,
        "duration_suggestion_seconds": [6, 12],
        "description": "展示核验事实所需的输入、证据或检查动作。",
        "motion_intent": "检查项逐条显现，主体扫过当前核验位置。",
    },
    "boundary": {
        "label": "限制与边界",
        "layout": "comparison",
        "layouts": ["comparison"],
        "min_items": 2,
        "max_items": 2,
        "duration_suggestion_seconds": [5, 10],
        "description": "并列展示可确认与尚不能确认的范围。",
        "motion_intent": "主体在两侧之间移动，停在尚待确认的一侧。",
    },
    "close": {
        "label": "收束",
        "layout": "statement",
        "layouts": ["statement"],
        "min_items": 0,
        "max_items": 0,
        "duration_suggestion_seconds": [3, 7],
        "description": "用一个可执行的判断或验证问题收尾。",
        "motion_intent": "主体缓慢回到中心并收小，留出结尾字幕阅读时间。",
    },
}

_LAYOUT_DEFAULTS = {
    "statement": "explain",
    "process": "process",
    "comparison": "compare",
    "checklist": "evidence",
}


def shot_catalog() -> dict[str, Any]:
    """Return a detached catalog safe for API and editor use."""
    return {"version": SHOT_LIBRARY_VERSION, "shots": deepcopy(SHOT_LIBRARY)}


def infer_shot_type(*, layout: str, index: int = 0, count: int = 1) -> str:
    if layout == "statement" and index == 0:
        return "hook"
    if layout == "statement" and count > 1 and index == count - 1:
        return "close"
    return _LAYOUT_DEFAULTS.get(layout, "explain")


def normalize_shot_type(*, shot_type: object, layout: str, items: list[str]) -> str:
    value = shot_type if shot_type not in (None, "") else _LAYOUT_DEFAULTS.get(layout, "")
    if not isinstance(value, str) or value not in SHOT_LIBRARY:
        raise ValueError("invalid technical shot type")
    definition = SHOT_LIBRARY[value]
    if layout not in definition["layouts"]:
        raise ValueError("technical shot type does not match the selected layout")
    if not definition["min_items"] <= len(items) <= definition["max_items"]:
        raise ValueError("technical shot type has an invalid label count")
    return value


def validate_shot_sequence(shot_types: list[str]) -> None:
    """Keep optional opening/closing roles in their narrative positions."""
    if not isinstance(shot_types, list) or any(value not in SHOT_LIBRARY for value in shot_types):
        raise ValueError("invalid technical shot sequence")
    if shot_types.count("hook") > 1 or shot_types.count("close") > 1:
        raise ValueError("a technical storyboard can contain at most one opening and one closing shot")
    if "hook" in shot_types and shot_types[0] != "hook":
        raise ValueError("the hook shot must be first")
    if "close" in shot_types and shot_types[-1] != "close":
        raise ValueError("the close shot must be last")


def shot_guidance() -> str:
    return "；".join(
        f"{key}（{item['label']}，{item['description']}，建议 {item['duration_suggestion_seconds'][0]}–{item['duration_suggestion_seconds'][1]} 秒）"
        for key, item in SHOT_LIBRARY.items()
    )
