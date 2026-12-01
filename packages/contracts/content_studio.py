"""Studio platform/locale and validation-error contract. Owner: team/content-studio. No I/O."""
from typing import Any

class ContentStudioError(ValueError):
    """Stable validation error returned by the studio endpoint."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code

PLATFORM_SPECS: dict[str, dict[str, Any]] = {
    "小红书": {"locale": "zh-CN", "format": "图文笔记", "image": (900, 1200)},
    "抖音": {"locale": "zh-CN", "format": "短视频脚本", "image": (1080, 1920)},
    "YouTube": {"locale": "en-US", "format": "视频标题 + 描述", "image": (1280, 720)},
    "TikTok": {"locale": "en-US", "format": "短视频脚本", "image": (1080, 1920)},
    "X": {"locale": "en-US", "format": "短帖 / Thread", "image": (1600, 900)},
    "LinkedIn": {"locale": "en-US", "format": "专业长帖", "image": (1200, 627)},
}

_ENGLISH_PLATFORMS = frozenset({"YouTube", "TikTok", "X", "LinkedIn"})

def _variant_locale(platform: str, language: str) -> str:
    """Resolve the requested language to the locale used by one platform.

    The studio can create one Chinese draft, one English draft, or a deliberate
    bilingual split.  The split is platform based so a bilingual request does
    not accidentally send the Chinese source wording to an English feed.
    Unknown values keep the historical Chinese default used by the console.
    """
    requested = str(language or "zh-CN").strip()
    if requested == "en-US":
        return "en-US"
    if requested == "zh-CN + en-US":
        return "en-US" if platform in _ENGLISH_PLATFORMS else "zh-CN"
    return "zh-CN"

def locale_for_platform(platform: str, language: str) -> str:
    """Return the server-owned locale for one supported platform and language."""
    if platform not in PLATFORM_SPECS:
        raise ContentStudioError("UNSUPPORTED_PLATFORM", f"unsupported platform: {platform}")
    return _variant_locale(platform, language)
