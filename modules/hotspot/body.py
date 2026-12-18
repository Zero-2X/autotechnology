"""Published-body cleanup for hotspot drafts.

The published article is just the model-written body.  Source footers,
hashtag-only lines, and any old appended 专家观点 / 编辑部圆桌 appendix are
removed here so both stored old drafts and freshly generated drafts publish
clean text (topics are added as platform topic chips, not as body text).
"""

from __future__ import annotations

import re

_SOURCE_LINE = re.compile(
    r"^\s*(?:来源|原文|参考|参考链接|信源|资料|出处|Source|Sources|URL|Link)\s*[:：]",
    re.IGNORECASE,
)
_BARE_URL = re.compile(r"^\s*https?://\S+\s*$", re.IGNORECASE)
_SECTION_HEADINGS = re.compile(r"^\s*#{1,3}\s*(?:专家观点|编辑部圆桌)")
_APPENDIX_LINE_PREFIXES = ("-", "原文", "分歧", "共识")


def _is_hashtag_line(line: str) -> bool:
    tokens = line.split()
    return bool(tokens) and all(token.startswith("#") for token in tokens)


def strip_source_footer(body: str) -> str:
    """Drop source attribution lines, bare URLs, and hashtag-only lines."""
    kept = []
    for line in str(body or "").replace("\r\n", "\n").split("\n"):
        if _SOURCE_LINE.match(line) or _BARE_URL.match(line) or _is_hashtag_line(line):
            continue
        kept.append(line)
    cleaned = "\n".join(kept)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def strip_appendix_sections(body: str) -> str:
    """Drop any appended 专家观点 / 编辑部圆桌 appendix from a stored body."""
    kept: list[str] = []
    skipping = False
    for line in str(body or "").replace("\r\n", "\n").split("\n"):
        if _SECTION_HEADINGS.match(line):
            skipping = True
            continue
        if skipping:
            stripped = line.strip()
            if stripped and not line.lstrip().startswith(_APPENDIX_LINE_PREFIXES):
                skipping = False
            else:
                continue
        kept.append(line)
    return "\n".join(kept)


def clean_published_body(body: str) -> str:
    """The body that goes into the published copy: just the article."""
    return strip_source_footer(strip_appendix_sections(body))
