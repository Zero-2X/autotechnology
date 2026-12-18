import base64

import pytest

from modules.hotspot.errors import HotspotError
from modules.hotspot.media import cover_from_draft, validate_cover_data_uri

def _multi_colour_png() -> str:
    from PIL import Image
    import io
    image = Image.new("RGB", (96, 120), "#f7efe3")
    for index, colour in enumerate(("#2563eb", "#112033", "#f4b183", "#67e8f9", "#e11d48", "#0f766e")):
        x = 4 + (index % 3) * 30
        y = 6 + (index // 3) * 56
        image.paste(Image.new("RGB", (24, 40), colour), (x, y))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


PNG = _multi_colour_png()
SVG = "data:image/svg+xml;charset=utf-8,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%3E%3C%2Fsvg%3E"


def test_valid_png_data_uri_is_accepted():
    record = validate_cover_data_uri(PNG)
    assert record["mime_type"] == "image/png"
    assert record["kind"] == "cover"
    assert record["data_uri"] == PNG
    assert len(record["sha256"]) == 64
    assert record["size_bytes"] > 0


@pytest.mark.parametrize("value", [
    None, 123, "", SVG,
    "data:image/jpeg;base64," + base64.b64encode(b"not-a-jpeg").decode(),
    "data:image/png;base64,@@@",
    "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n").decode(),
])
def test_invalid_covers_are_rejected(value):
    with pytest.raises(HotspotError) as info:
        validate_cover_data_uri(value)
    assert info.value.code == "INVALID_MEDIA"


def test_cover_from_draft_ignores_placeholder_svg_and_wrong_platform():
    draft = {
        "media_assets": [
            {"kind": "cover", "platform": "小红书", "source": "placeholder_svg", "data_uri": SVG},
            {"kind": "cover", "platform": "抖音", "source": "operator_import", "data_uri": PNG},
        ],
    }
    assert cover_from_draft(draft, "小红书") is None
    assert cover_from_draft(draft, "抖音")["data_uri"] == PNG
    assert cover_from_draft({"media_assets": []}, "小红书") is None


def test_solid_colour_png_is_rejected():
    from PIL import Image
    import io
    image = Image.new("RGB", (200, 260), "#112233")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    uri = "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()
    with pytest.raises(HotspotError) as info:
        validate_cover_data_uri(uri)
    assert info.value.code == "INVALID_MEDIA"
    assert "纯色" in str(info.value)


def test_topic_cover_is_a_real_multi_colour_png():
    from PIL import Image
    import io

    from modules.hotspot.cover import generate_topic_cover

    cover = generate_topic_cover("OpenAI 发布 Skydive 桌面操作 Agent", "agent_capability")
    assert cover["mime_type"] == "image/png"
    assert cover["source"] == "auto_illustration"
    assert cover["width"] == 900 and cover["height"] == 1200
    raw = base64.b64decode(cover["data_uri"].split(",", 1)[1])
    with Image.open(io.BytesIO(raw)) as image:
        rgb = image.convert("RGB").resize((64, 64))
        colours = {px for px in rgb.getdata()}
    assert len(colours) >= 12
    # It also passes the cover validator (not flat, right size/magic).
    validated = validate_cover_data_uri(cover["data_uri"])
    assert validated["mime_type"] == "image/png"


def test_topic_cover_is_deterministic_and_varies_by_title():
    from modules.hotspot.cover import generate_topic_cover

    first = generate_topic_cover("GPT-6 发布", "new_model")
    second = generate_topic_cover("GPT-6 发布", "new_model")
    other = generate_topic_cover("Claude 5 发布", "new_model")
    assert first["data_uri"] == second["data_uri"]
    assert first["sha256"] != other["sha256"]
