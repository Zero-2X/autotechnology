"""Browser smoke for bilingual text and safe placement in both canvas aspects."""
from pathlib import Path

from playwright.sync_api import sync_playwright

from modules.content_studio.motion import validate_motion_plan


ROOT = Path(__file__).resolve().parents[2]


def test_bilingual_canvas_renders_portrait_and_landscape_frames():
    scenes = [
        {"heading": "Choose one input", "caption": "Start with a small test.", "heading_secondary": "选择一个输入",
            "caption_secondary": "从小型测试开始。", "layout": "statement", "shot_type": "hook", "items": [], "duration_seconds": 2},
        {"heading": "Check the boundary", "caption": "Change one condition at a time.", "heading_secondary": "检查适用边界",
            "caption_secondary": "每次只改一个条件。", "layout": "statement", "shot_type": "explain", "items": [], "duration_seconds": 2},
        {"heading": "What would you verify?", "caption": "Keep the next step reproducible.", "heading_secondary": "下一步验证什么？",
            "caption_secondary": "保留可复现的下一步。", "layout": "statement", "shot_type": "close", "items": [], "duration_seconds": 2},
    ]
    screenshot_dir = ROOT / ".local/quality-pilot/browser-v02"
    screenshot_dir.mkdir(parents=True, exist_ok=True)
    source = ROOT / "apps/web-console/src/assets/motion-continuous-storyboard.html"

    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
            page.goto(source.as_uri())
            wrapped_words = page.evaluate(
                "text => lines(text, 280, 32)",
                "A surprisingly long reproducible observation",
            )
            assert all(any(word in line for line in wrapped_words) for word in (
                "surprisingly", "reproducible", "observation",
            ))
            for orientation, expected in (("vertical", (1080, 1920)), ("landscape", (1920, 1080))):
                plan = validate_motion_plan({"title": "Bilingual subtitle layout", "orientation": orientation,
                    "primary_locale": "en-US", "secondary_locale": "zh-CN", "scenes": scenes})
                page.evaluate("plan => window.configureVideo(plan)", plan)
                metadata = page.evaluate("window.MOTION_VIDEO")
                assert (metadata["width"], metadata["height"]) == expected
                assert metadata["bilingual_subtitles"] is True
                assert (metadata["primary_locale"], metadata["secondary_locale"]) == ("en-US", "zh-CN")
                assert metadata["secondary_captions"] == [row["caption_secondary"] for row in scenes]
                frame = page.locator("canvas")
                bounds = frame.bounding_box()
                assert bounds and bounds["width"] > 0 and bounds["height"] > 0
                assert abs(bounds["width"] / bounds["height"] - expected[0] / expected[1]) < 0.02
                frame.screenshot(path=str(screenshot_dir / f"{orientation}-bilingual.png"))
        finally:
            browser.close()
