import base64

import pytest

from modules.hotspot.errors import HotspotError
from modules.hotspot.media import cover_from_draft, validate_cover_data_uri

PNG = ("data:image/png;base64,"
       "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")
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
