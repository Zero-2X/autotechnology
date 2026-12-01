import pytest

from modules.content_studio.creative import creative_brief, creative_instruction, plan_fields, validate_plan
from modules.content_studio.shot_library import (
    SHOT_LIBRARY,
    SHOT_LIBRARY_VERSION,
    infer_shot_type,
    normalize_shot_type,
    shot_catalog,
    validate_shot_sequence,
)


def test_versioned_catalog_is_detached_and_contains_seven_bounded_roles():
    catalog = shot_catalog()
    assert catalog["version"] == SHOT_LIBRARY_VERSION == "technical-explainer-shots-v1"
    assert set(catalog["shots"]) == {"hook", "explain", "process", "compare", "evidence", "boundary", "close"}
    catalog["shots"]["hook"]["label"] = "mutated"
    assert SHOT_LIBRARY["hook"]["label"] == "具体问题"


def test_legacy_inference_is_deterministic_and_sequence_roles_are_bounded():
    assert infer_shot_type(layout="statement", index=0, count=3) == "hook"
    assert infer_shot_type(layout="statement", index=1, count=3) == "explain"
    assert infer_shot_type(layout="statement", index=2, count=3) == "close"
    assert infer_shot_type(layout="process", index=0, count=3) == "process"
    validate_shot_sequence(["hook", "process", "evidence", "close"])
    for invalid in (["explain", "hook"], ["hook", "close", "explain"], ["close", "close"]):
        with pytest.raises(ValueError):
            validate_shot_sequence(list(invalid))


def test_roles_require_matching_layouts_and_label_counts():
    assert normalize_shot_type(shot_type="boundary", layout="comparison", items=["可确认", "待确认"]) == "boundary"
    for shot_type, layout, items in (
        ("process", "comparison", ["一步", "二步"]),
        ("compare", "comparison", ["只有一项"]),
        ("hook", "statement", ["多余标签"]),
    ):
        with pytest.raises(ValueError):
            normalize_shot_type(shot_type=shot_type, layout=layout, items=items)


def test_generation_contract_guides_roles_and_legacy_storyboards_are_upgraded():
    brief = creative_brief({})
    instruction = creative_instruction(brief)
    assert "hook只放在首段" in instruction and "close只放在末段" in instruction
    fields = plan_fields(brief)["storyboard"]["items"]
    assert fields["properties"]["shot_type"]["enum"] == list(SHOT_LIBRARY)
    assert "shot_type" not in fields["required"]

    rows = [
        {"on_screen": "有什么问题？", "subtitle": "先描述现象。", "voiceover": "", "visual_prompt": "问题", "duration_seconds": 5, "motion_layout": "statement", "motion_items": []},
        {"on_screen": "解释判断", "subtitle": "核对条件。", "voiceover": "", "visual_prompt": "解释", "duration_seconds": 5, "motion_layout": "statement", "motion_items": []},
        {"on_screen": "下一步", "subtitle": "亲自验证。", "voiceover": "", "visual_prompt": "收束", "duration_seconds": 5, "motion_layout": "statement", "motion_items": []},
    ]
    checked = validate_plan({"storyboard": rows}, brief)["storyboard"]
    assert [row["shot_type"] for row in checked] == ["hook", "explain", "close"]
