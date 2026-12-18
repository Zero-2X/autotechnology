from modules.hotspot.video import motion_plan_for_variant
from modules.content_studio.motion import validate_motion_plan


def test_motion_plan_for_variant_is_valid_and_starts_with_hook():
    body = (
        "OpenAI 推出面向 macOS 的 Skydive：一个可以通过语音或文字操控桌面应用的实时电脑操作 Agent。\n\n"
        "它与普通“看一张屏幕截图再操作”的体验不同。Skydive 会持续接收整个桌面的视频流，即使操作正在执行，模型也能继续看到屏幕变化。\n\n"
        "这套交互可以概括为：持续看、直接做、边做边改、随时接管。"
    )
    plan = motion_plan_for_variant("OpenAI Skydive 来了：AI 开始实时操作你的 Mac", body)
    validated = validate_motion_plan(plan)
    assert validated["orientation"] == "vertical"
    assert 3 <= len(validated["scenes"]) <= 6
    assert validated["scenes"][0]["shot_type"] == "hook"
    assert validated["scenes"][-1]["shot_type"] == "close"
    assert all(2 <= s["duration_seconds"] <= 15 for s in validated["scenes"])
    assert validated["duration_seconds"] <= 120


def test_motion_plan_for_short_body_still_has_three_scenes():
    plan = motion_plan_for_variant("短标题", "只有一句话。")
    validated = validate_motion_plan(plan)
    assert len(validated["scenes"]) == 3


def test_motion_plan_never_exceeds_heading_limits():
    plan = motion_plan_for_variant("标题" * 80, "正文" * 400)
    validated = validate_motion_plan(plan)
    for scene in validated["scenes"]:
        assert len(scene["heading"]) <= 60
        assert len(scene["caption"]) <= 80
