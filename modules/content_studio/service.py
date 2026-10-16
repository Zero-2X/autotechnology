"""Platform-aware content generation primitives for the local operations console.

The service deliberately keeps source acquisition outside this module.  A URL or
excerpt supplied by an operator is recorded as provenance input, then transformed
into original platform variants.  It never silently fetches or republishes a
third-party page.
"""
from __future__ import annotations

from hashlib import sha256
import re
import textwrap
from typing import Any, Mapping
from urllib.parse import urlparse
from uuid import uuid4
from .creative import creative_brief, VISUAL_STYLES, validate_plan
from .editorial import attach_editorial_quality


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

_AI_CLICHES = (
    "在当今快速发展的",
    "作为一名",
    "首先",
    "其次",
    "最后",
    "值得注意的是",
    "总之",
    "总而言之",
    "综上所述",
    "本文将带你",
    "赋能",
    "闭环",
    "unlock the power",
    "in today's rapidly evolving",
    "in conclusion",
    "it is worth noting",
    "game changer",
    "seamlessly",
    "一文看懂",
    "深度解析",
    "颠覆性",
    "革命性突破",
    "保姆级教程",
    "你是否曾经",
    "不容错过",
)

_VIDEO_PLATFORMS = frozenset({"抖音", "YouTube", "TikTok"})
_CHINESE_PLATFORMS = frozenset({"小红书", "抖音"})
_ENGLISH_PLATFORMS = frozenset({"YouTube", "TikTok", "X", "LinkedIn"})
_TERM_CORRECTIONS = {
    # Common OCR/model near-homophone slips seen in Chinese technical copy.
    # Keep this list deliberately small so the editor does not silently
    # rewrite legitimate domain wording.
    "铬路": "链路",
}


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


def _video_available_for_platform(video_asset: Mapping[str, str] | None, platform: str) -> bool:
    if not isinstance(video_asset, Mapping) or not video_asset:
        return False
    # TikTok's Direct Post accepts PULL_FROM_URL.  The current YouTube and
    # Douyin adapters intentionally read a server-local file.
    return bool(video_asset.get("video_url") or video_asset.get("video_path")) if platform == "TikTok" else bool(video_asset.get("video_path"))


def _polish_text(value: object) -> str:
    """Remove a few recognizable lead-in fillers while preserving the edit.

    This is intentionally a small deterministic pass.  It does not invent
    claims or paraphrase the source; it only removes a template opener when it
    appears at the start of a paragraph and keeps the remaining text for the
    human editor to review.
    """
    text = str(value or "").replace("\r\n", "\n").strip()
    text = re.sub(
        r"(?im)^\s*(?:首先|其次|最后|总之|总而言之|综上所述|值得注意的是|in conclusion|it is worth noting(?: that)?|to sum up)\s*[，,:：]?\s*",
        "",
        text,
    )
    for source, replacement in _TERM_CORRECTIONS.items():
        text = text.replace(source, replacement)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _thread_from_body(body: str) -> list[str]:
    """Keep an X thread tied to the final edited body, including long paragraphs."""
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n+", body) if part.strip()]
    return [
        segment
        for paragraph in paragraphs
        for segment in textwrap.wrap(paragraph.replace("\n", " "), width=280, break_long_words=True, break_on_hyphens=False)
    ]


def _source_signals(source_text: str | None) -> list[str]:
    """Extract short, non-sentence cues so local fallback copy stays source-aware.

    The fallback must not paste a source paragraph.  A few distinctive terms
    and numbers are enough to remind an editor which evidence to verify while
    keeping the generated copy original.
    """
    if not source_text:
        return []
    normalized = re.sub(r"\s+", " ", source_text).strip()
    tokens = re.findall(r"\d+(?:\.\d+)?[A-Za-z%]*|[A-Za-z][A-Za-z0-9_+.#-]{2,}|[\u4e00-\u9fff]{2,8}", normalized)
    stop = {
        "the", "and", "for", "with", "that", "this", "from", "into", "was", "were", "have", "has", "using", "based",
        "on", "of", "to", "in", "by", "set", "document", "evaluation", "有一个", "以及", "可以", "我们", "他们",
        "进行", "通过", "如果", "需要", "以及", "这个", "资料", "内容",
    }
    result: list[str] = []
    for token in tokens:
        key = token.lower()
        if key in stop or token in result:
            continue
        result.append(token[:32])
        if len(result) >= 6:
            break
    return result


def supported_platforms() -> list[dict[str, Any]]:
    """Return the small, JSON-safe platform selector used by the console."""

    return [
        {"platform": name, "locale": spec["locale"], "format": spec["format"], "image_size": list(spec["image"])}
        for name, spec in PLATFORM_SPECS.items()
    ]


def _text(value: object, name: str, limit: int) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise ContentStudioError("INVALID_STUDIO_COMMAND", f"{name} must be nonempty and <= {limit} characters")
    return re.sub(r"\s+", " ", value.strip())


def _optional_text(value: object, name: str, limit: int) -> str | None:
    if value is None or value == "":
        return None
    return _text(value, name, limit)


def _url(value: object) -> str | None:
    text = _optional_text(value, "source_url", 4096)
    if text is None:
        return None
    parsed = urlparse(text)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ContentStudioError("INVALID_SOURCE_URL", "source_url must be an http(s) URL")
    return text


def _platforms(value: object) -> list[str]:
    if value is None:
        return ["小红书", "YouTube", "X"]
    if isinstance(value, str):
        values = [item.strip() for item in value.split(",") if item.strip()]
    elif isinstance(value, (list, tuple, set)):
        values = [str(item).strip() for item in value if str(item).strip()]
    else:
        raise ContentStudioError("INVALID_STUDIO_PLATFORMS", "platforms must be an array")
    if not values or len(values) > 8:
        raise ContentStudioError("INVALID_STUDIO_PLATFORMS", "choose between 1 and 8 platforms")
    unknown = [item for item in values if item not in PLATFORM_SPECS]
    if unknown:
        raise ContentStudioError("UNSUPPORTED_STUDIO_PLATFORM", f"unsupported platform: {unknown[0]}")
    return list(dict.fromkeys(values))


def _hashtags(topic: str, platforms: list[str]) -> list[str]:
    words = [word for word in re.split(r"[^\w\u4e00-\u9fff]+", topic) if word]
    tags = [f"#{word[:16]}" for word in words[:3]]
    tags.extend({"AI 工程": "#AI工程", "RAG": "#RAG", "工程实践": "#工程实践"}.get(word, "") for word in words)
    tags.extend("#" + name.replace("YouTube", "YouTube").replace("小红书", "小红书") for name in platforms[:2])
    result: list[str] = []
    for tag in tags:
        if tag and tag not in result:
            result.append(tag)
    return result[:8]


def _source_record(payload: Mapping[str, Any]) -> dict[str, Any]:
    source_url = _url(payload.get("source_url"))
    source_text = _optional_text(payload.get("source_text"), "source_text", 16000)
    rights_basis = _optional_text(payload.get("rights_basis"), "rights_basis", 80)
    if source_url and not source_text:
        raise ContentStudioError("SOURCE_EXCERPT_REQUIRED", "填写来源链接后，请先读取公开摘要或粘贴来源摘录")
    if source_url is None and source_text is None:
        return {
            "kind": "original_brief",
            "rights_status": "not_applicable",
            "rights_basis": "operator_brief",
            "source_url": None,
            "content_hash": None,
            "attribution": None,
            "signals": [],
        }
    digest_input = source_text or source_url or ""
    rights_status = "verified_basis" if rights_basis else "review_required"
    return {
        "kind": "operator_supplied_source",
        "rights_status": rights_status,
        "rights_basis": rights_basis or "待人工确认：自有、已授权、公共领域或合理引用范围",
        "source_url": source_url,
        "content_hash": sha256(digest_input.encode("utf-8")).hexdigest(),
        "attribution": source_url or "人工粘贴摘录",
        "excerpt_provided": bool(source_text),
        "signals": _source_signals(source_text),
        'excerpt': source_text,
    }


def _local_canonical(topic: str, audience: str, source: Mapping[str, Any], language: str) -> dict[str, Any]:
    source_hint = "基于你提供的资料重新组织观点" if source["kind"] != "original_brief" else "从一个可验证的工程问题出发"
    signals = [str(item) for item in source.get("signals", []) if str(item).strip()]
    evidence_hint = ""
    if signals:
        evidence_hint = "资料里出现的线索（发布前逐条回到原文核对）：" + "、".join(signals[:4]) + "。"
    if language.startswith("en"):
        title = f"{topic}: an engineering note you can use"
        body = (
            f"{source_hint}. The useful question is not whether {topic} sounds impressive, "
            "but where it changes a real workflow.\n\n"
            f"For {audience}, start with one concrete input, one observable failure mode, "
            "and a small evaluation set. Write down what changed, what did not, and the "
            "next experiment. That makes the result easier to reproduce and easier to challenge. "
            + (f"Evidence cues to verify: {', '.join(signals[:4])}." if signals else "")
        )
        angle = "specific examples, caveats, and a short next experiment"
    else:
        title = f"{topic}：给工程团队的落地笔记"
        body = (
            f"{source_hint}。先把问题说清楚：{topic}要解决的是哪一个具体环节，"
            "谁会因为它少走一步弯路？\n\n"
            f"给{audience}的做法是从一个小样本开始，记录输入、失败边界和可复现的指标。"
            "把有效的部分留下，把没有证据的判断标成待验证；下一轮只改一个变量。\n\n"
            + (evidence_hint + "\n\n" if evidence_hint else "")
            + "这样写出来的内容有现场感，也方便读者拿自己的数据复现。"
        )
        angle = "具体案例、限制条件和下一步实验"
    return {"title": title, "body": body, "editorial_angle": angle, "voice": "field_note"}


def _video_asset(command: Mapping[str, Any]) -> dict[str, str] | None:
    """Validate an optional operator-provided video reference.

    The URL form is restricted to HTTPS because it is consumed by TikTok's
    pull-from-URL flow.  A path is intentionally treated as a server-local
    path and is only opened after the operator explicitly executes a publish.
    """
    video_url = _optional_text(command.get("video_url"), "video_url", 4096)
    video_path = _optional_text(command.get("video_path"), "video_path", 1024)
    if video_url and video_path:
        raise ContentStudioError("AMBIGUOUS_VIDEO_ASSET", "provide either video_url or video_path, not both")
    if video_url:
        parsed = urlparse(video_url)
        if parsed.scheme != "https" or not parsed.netloc:
            raise ContentStudioError("INVALID_VIDEO_URL", "video_url must be an HTTPS URL")
    if video_path and "\x00" in video_path:
        raise ContentStudioError("INVALID_VIDEO_PATH", "video_path contains an invalid character")
    if not video_url and not video_path:
        return None
    mime_type = _optional_text(command.get("video_mime_type") or command.get("mime_type"), "video_mime_type", 64) or "video/mp4"
    mime_type = mime_type.lower()
    if mime_type not in {"video/mp4", "video/quicktime", "video/webm"}:
        raise ContentStudioError("UNSUPPORTED_VIDEO_MIME", "video_mime_type must be video/mp4, video/quicktime, or video/webm")
    return {"video_url": video_url, "video_path": video_path, "mime_type": mime_type}


def _variant(platform: str, topic: str, canonical: Mapping[str, Any], audience: str, language: str,
             video_asset: Mapping[str, str] | None = None) -> dict[str, Any]:
    spec = PLATFORM_SPECS[platform]
    locale = _variant_locale(platform, language)
    tags = _hashtags(topic, [platform])
    if locale == "en-US" and platform in _CHINESE_PLATFORMS:
        if platform == "小红书":
            title = f"3 practical checks for {topic}"[:40]
            body = (
                f"If you are working on {topic}, start with a checklist you can actually review:\n\n"
                "1. Keep the input traceable: record the source, version, and time.\n"
                "2. Reproduce the failure: keep a small set of edge cases instead of only the average score.\n"
                "3. Close the loop: log the published link and the feedback after the test.\n\n"
                "I would run one account for a week and change one variable. Which check would you run first?"
            )
            return {"platform": platform, "locale": locale, "format": spec["format"], "title": title, "body": body, "hashtags": tags + ["#Engineering"], "cta": "Share one edge case you want to reproduce."}
        body = (
            f"Hook (0-3s): the thing teams miss when testing {topic} is often the trace, not the tool.\n"
            "Shot 1 (3-12s): show the input, the failed sample, and the metric.\n"
            "Shot 2 (12-28s): record the source and version on a small evaluation set.\n"
            "Close (28-35s): run it for a week, then change one variable."
        )
        result = {"platform": platform, "locale": locale, "format": spec["format"], "title": f"3 checks before you scale {topic}", "body": body, "hashtags": tags + ["#Engineering"], "cta": "Comment with the edge case you are testing."}
        if video_asset:
            result["video"] = dict(video_asset)
        return result
    if platform == "小红书":
        title = f"{topic}：3 个能落地的检查点"[:24]
        body = (
            f"如果你正在做{topic}，先别急着堆工具。这里给一份能直接放进评审表的清单：\n\n"
            "1. 输入是否可追溯：保留来源、版本和时间。\n"
            "2. 失败是否可复现：准备一组真实边界样本，记录错误而不是只看平均分。\n"
            "3. 结果是否能回查：发布前留一个人工确认点，发布后登记链接和反馈。\n\n"
            "我会先用一个账号跑一周，只改一个变量。你最想先验证哪一项？"
        )
        return {"platform": platform, "locale": locale, "format": spec["format"], "title": title, "body": body, "hashtags": tags, "cta": "邀请读者分享一个真实边界案例"}
    if platform == "抖音":
        body = (
            f"开头 0-3 秒：你做{topic}时，最容易漏掉的不是工具，而是回查。\n"
            "镜头 1（3-12 秒）：展示输入、失败样本、指标三个卡片。\n"
            "镜头 2（12-28 秒）：用一个小样本演示如何记录来源和版本。\n"
            "结尾（28-35 秒）：先跑一周再扩账号，评论区留下你正在验证的指标。"
        )
        result = {"platform": platform, "locale": locale, "format": spec["format"], "title": f"{topic}，先查这 3 个地方", "body": body, "hashtags": tags, "cta": "评论区留下你的真实场景"}
        if video_asset:
            result["video"] = dict(video_asset)
        return result
    if platform in {"YouTube", "TikTok", "X", "LinkedIn"}:
        if locale != "en-US":
            if platform == "YouTube":
                result = {"platform": platform, "locale": locale, "format": spec["format"], "title": f"{topic}：一份可复现的工程拆解", "body": f"Description\n\n围绕{topic}做一次可复现的工程拆解：先固定一个输入，再标出失败边界，最后只改一个变量验证下一步。\n\n章节\n00:00 问题与范围\n01:20 小样本评测\n03:40 失败边界\n06:10 记录哪些字段\n08:00 下一轮实验\n\n文案使用原创表达；发布前请回查来源和自己的数据。", "hashtags": tags + ["#工程实践", "#AI工程"], "cta": "订阅后续实验记录。"}
            elif platform == "TikTok":
                result = {"platform": platform, "locale": locale, "format": spec["format"], "title": f"做{topic}时，我会先查这 3 项", "body": f"开头（0-2秒）：很多团队做{topic}时，只看顺利跑通的样本。\n镜头 1（2-8秒）：把输入和失败案例放到同一张卡片。\n镜头 2（8-18秒）：保留小评测集，记录版本和失败边界。\n镜头 3（18-28秒）：只改一个变量，再跑一遍。\n结尾（28-32秒）：你会先验证哪一个边界？", "hashtags": tags + ["#技术实践", "#工程师"], "cta": "评论区留下你遇到的边界案例。"}
            elif platform == "X":
                thread = [
                    f"做{topic}时，我发现最难的通常不是演示，而是把反馈环节留下来。",
                    "保留一组真实输入，标出失败边界，并写下产生结果的版本。",
                    "然后只改一个变量重跑。能复现的小实验，比无法回查的漂亮结论更有用。",
                ]
                return {"platform": platform, "locale": locale, "format": spec["format"], "title": thread[0][:80], "body": "\n\n".join(thread), "thread": thread, "hashtags": tags + ["#工程实践"], "cta": "回复你下一步会验证的边界。"}
            else:
                return {"platform": platform, "locale": locale, "format": spec["format"], "title": f"关于{topic}的一份工程记录", "body": f"处理{topic}时，可以先固定输入，准备小型评测集，再记录失败边界。\n\n对团队来说，记录本身就是结果：什么变了，什么保持稳定，下一轮实验准备验证什么。这样读者拿到的是可测试的步骤，而不是一个泛泛的承诺。", "hashtags": tags + ["#工程实践", "#技术领导力"], "cta": "你会先测哪一项？"}
            if platform in {"YouTube", "TikTok"} and video_asset:
                result["video"] = dict(video_asset)
            return result
        english_topic = topic if language.startswith("en") else f"{topic} for engineering teams"
        if platform == "YouTube":
            result = {"platform": platform, "locale": "en-US", "format": spec["format"], "title": f"{english_topic}: a practical engineering walkthrough", "body": f"Description\n\nA grounded walkthrough of {english_topic}. We will look at one input, one failure boundary, and one measurable next experiment.\n\nChapters\n00:00 The problem\n01:20 A small test set\n03:40 Failure modes\n06:10 What to record\n08:00 Next experiment\n\nThe examples are adapted into original commentary; verify the linked source and your own data before applying the steps.", "hashtags": tags + ["#Engineering", "#BuildInPublic"], "cta": "Subscribe if you want the next experiment and its results."}
            if video_asset:
                result["video"] = dict(video_asset)
            return result
        if platform == "TikTok":
            result = {"platform": platform, "locale": "en-US", "format": spec["format"], "title": f"The 3 checks I use for {english_topic}", "body": f"Hook (0-2s): Most teams test {english_topic} in the happy path.\nBeat 1 (2-8s): Show the input and the failure case.\nBeat 2 (8-18s): Keep a tiny evaluation set and record the version.\nBeat 3 (18-28s): Change one variable, then rerun.\nClose (28-32s): What would you test first?", "hashtags": tags + ["#TechTok", "#SoftwareEngineering"], "cta": "Tell me the edge case you keep seeing."}
            if video_asset:
                result["video"] = dict(video_asset)
            return result
        if platform == "X":
            thread = [
                f"A small lesson from working on {english_topic}: the hard part is usually the feedback loop, not the demo.",
                "Keep one real input set, label the failure boundary, and write down the version that produced the result.",
                "Then change one variable and rerun. A modest experiment with a clear record beats a polished claim you cannot reproduce.",
            ]
            return {"platform": platform, "locale": "en-US", "format": spec["format"], "title": thread[0][:80], "body": "\n\n".join(thread), "thread": thread, "hashtags": tags + ["#buildinpublic"], "cta": "Reply with the edge case you would test next."}
        return {"platform": platform, "locale": "en-US", "format": spec["format"], "title": f"A practical note on {english_topic}", "body": f"A useful way to approach {english_topic}: define the input, keep a small evaluation set, and document the failure boundary.\n\nFor a team, the value is the record: what changed, what stayed stable, and what experiment comes next. That gives readers something they can test instead of another broad promise.", "hashtags": tags + ["#Engineering", "#TechnicalLeadership"], "cta": "What would you measure first?"}
    return {"platform": platform, "locale": spec["locale"], "format": spec["format"], "title": canonical["title"], "body": canonical["body"], "hashtags": tags, "cta": "分享你的实践"}


def _media_assets(
    title: str,
    platforms: list[str],
    generated_images: Mapping[str, Mapping[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Use generated PNGs when supplied, with deterministic SVG fallbacks."""

    assets: list[dict[str, Any]] = []
    generated_images = generated_images or {}
    for platform in platforms:
        width, height = PLATFORM_SPECS[platform]["image"]
        generated = generated_images.get(platform)
        if isinstance(generated, Mapping) and str(generated.get("data_uri", "")).startswith("data:image/"):
            assets.append({
                "kind": "cover",
                "platform": platform,
                "width": width,
                "height": height,
                "mime_type": str(generated.get("mime_type") or "image/png"),
                "data_uri": str(generated["data_uri"]),
                "alt": title[:120],
                "source": str(generated.get("source") or "imported_image"),
                "model": generated.get("model"),
                "generated_size": generated.get("size"),
            })
            continue
        safe_title = re.sub(r"[<>&]", "", title)[:36]
        lines = [safe_title[i:i + 16] for i in range(0, len(safe_title), 16)][:3]
        text = "".join(
            f'<text x="{round(width * 0.08)}" y="{round(height * 0.34) + index * round(height * 0.09)}" '
            f'fill="#10233f" font-size="{max(24, round(width * 0.055))}" font-weight="700">{line}</text>'
            for index, line in enumerate(lines)
        )
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
            '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#e8f1ff"/><stop offset="1" stop-color="#c9f5ef"/></linearGradient></defs>'
            f'<rect width="{width}" height="{height}" rx="32" fill="url(#g)"/><circle cx="{round(width * .86)}" cy="{round(height * .12)}" r="{round(min(width, height) * .12)}" fill="#67e8f9" opacity=".55"/>'
            f'<text x="{round(width * .08)}" y="{round(height * .14)}" fill="#2f6bff" font-size="{max(16, round(width * .025))}" font-weight="700">AI CONTENT WORKFLOW · {platform}</text>{text}'
            f'<text x="{round(width * .08)}" y="{round(height * .88)}" fill="#536171" font-size="{max(14, round(width * .022))}">原始观点 · 证据回查 · 人工确认</text></svg>'
        )
        assets.append({"kind": "cover", "platform": platform, "width": width, "height": height, "mime_type": "image/svg+xml", "data_uri": "data:image/svg+xml;charset=utf-8," + _quote_data(svg), "alt": safe_title, "source": "placeholder_svg"})
    return assets


def _quote_data(value: str) -> str:
    from urllib.parse import quote

    return quote(value, safe="")


def _quality_report(canonical: Mapping[str, Any], variants: list[Mapping[str, Any]], source: Mapping[str, Any],
                    video_asset: Mapping[str, str] | None = None, *, model_used: bool = False) -> dict[str, Any]:
    combined = " ".join([str(canonical.get("title", "")), str(canonical.get("body", ""))] + [str(item.get("body", "")) for item in variants])
    cliche_hits = [phrase for phrase in _AI_CLICHES if phrase.lower() in combined.lower()]
    flags = ["human_review_required"]
    if not model_used:
        flags.append("editorial_rewrite_required")
    if source.get("rights_status") == "review_required":
        flags.append("source_rights_review")
    if cliche_hits:
        flags.append("ai_tone_review")
    video_platforms = [str(item.get("platform")) for item in variants if str(item.get("platform")) in _VIDEO_PLATFORMS]
    missing_video = [platform for platform in video_platforms if not _video_available_for_platform(video_asset or next((v.get('video') for v in variants if v.get('platform')==platform),None), platform)]
    if missing_video:
        flags.append("video_asset_required")
    # This is an editorial signal, not an AI detector.  It makes weak drafts
    # visible before an operator opens the platform preview and rewards the
    # concrete details that make technical writing sound lived-in.
    body_length = len(str(canonical.get("body", "")).strip())
    evidence_terms = ("输入", "失败", "指标", "版本", "实验", "边界", "比如", "假设", "工单", "路由", "选项", "latency", "failure", "version", "experiment")
    concrete_signals = sum(1 for token in evidence_terms if token.lower() in combined.lower())
    concrete_signals += sum(1 for token in source.get('signals', []) if len(str(token)) >= 3 and str(token).lower() in combined.lower())
    # Keep writing quality separate from delivery readiness.  A strong English
    # draft should not look like weak copy merely because YouTube still needs a
    # local video file or the source rights record is awaiting review.
    editorial_score = 100
    if not model_used:
        editorial_score -= 8
    if cliche_hits:
        editorial_score -= min(28, len(cliche_hits) * 7)
    if body_length < 180:
        editorial_score -= 16
    elif body_length > 6500:
        editorial_score -= 8
    if concrete_signals < 2:
        editorial_score -= 14
    editorial_score = max(0, min(100, editorial_score))
    score = editorial_score
    if source.get("rights_status") == "review_required":
        score -= 14
    if missing_video:
        score -= 10
    score = max(0, min(100, score))
    checks = [
        {"key": "original_voice", "label": "现场感与原创表达", "passed": not cliche_hits},
        {"key": "concrete_evidence", "label": "输入、失败边界或实验细节", "passed": concrete_signals >= 2},
        {"key": "source_rights", "label": "来源依据", "passed": source.get("rights_status") in {"not_applicable", "verified_basis"}},
        {"key": "media_readiness", "label": "媒体素材完整", "passed": not missing_video},
    ]
    return {
        "draft_origin": "model" if model_used else "local_template",
        "ai_cliche_hits": cliche_hits,
        "risk_flags": flags,
        "human_review_required": True,
        "source_rights_ready": source.get("rights_status") in {"not_applicable", "verified_basis"},
        "source_signals": list(source.get("signals", [])),
        "video_asset_required_for": video_platforms,
        "video_asset_present": bool(video_platforms) and not missing_video,
        "video_asset_input_present": bool(video_asset) or any(v.get('video') for v in variants),
        "missing_video_asset_for": missing_video,
        "editorial_score": editorial_score,
        "editorial_score_band": "strong" if editorial_score >= 82 else "needs_edit" if editorial_score >= 65 else "blocked",
        "readiness_score": score,
        "score": score,
        "score_band": "strong" if score >= 82 else "needs_edit" if score >= 65 else "blocked",
        "concrete_signal_count": concrete_signals,
        "checks": checks,
    }


def build_content_studio(
    command: Mapping[str, Any],
    *,
    model_result: Mapping[str, Any] | None = None,
    generated_images: Mapping[str, Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Validate a studio command and return canonical content plus variants."""

    topic = _text(command.get("topic"), "topic", 160)
    audience = _optional_text(command.get("audience"), "audience", 160) or "AI 工程团队"
    language = _optional_text(command.get("language"), "language", 32) or "zh-CN"
    platforms = _platforms(command.get("platforms"))
    source = _source_record(command)
    video_asset = _video_asset(command)
    try:
        brief = creative_brief(command)
    except ValueError as exc:
        raise ContentStudioError('INVALID_CREATIVE_BRIEF', str(exc)) from exc
    canonical = _local_canonical(topic, audience, source, language)
    if model_result is not None:
        model_canonical = model_result.get("canonical")
        if not isinstance(model_canonical, Mapping):
            raise ContentStudioError("MODEL_OUTPUT_INCOMPLETE", "文字模型未返回完整主稿")
        title = _polish_text(model_canonical.get("title"))
        body = _polish_text(model_canonical.get("body"))
        if not title or not body:
            raise ContentStudioError("MODEL_OUTPUT_INCOMPLETE", "文字模型返回的主稿标题或正文为空")
        canonical = {**canonical, "title": title, "body": body, "editorial_pass": "template_lead_in_removed"}
    variants = [_variant(platform, topic, canonical, audience, language, video_asset) for platform in platforms]
    if model_result is not None:
        supplied = model_result.get("variants")
        if not isinstance(supplied, list) or len(supplied) != len(platforms) or any(not isinstance(item, Mapping) for item in supplied):
            raise ContentStudioError("MODEL_OUTPUT_INCOMPLETE", "文字模型未返回每个平台的独立文案")
        by_platform = {str(item.get("platform")): item for item in supplied}
        if set(by_platform) != set(platforms) or len(by_platform) != len(supplied):
            raise ContentStudioError("MODEL_OUTPUT_INCOMPLETE", "文字模型返回的平台文案与所选平台不一致")
        for index, item in enumerate(variants):
            override = by_platform.get(item["platform"])
            if not _polish_text(override.get("title")) or not _polish_text(override.get("body")):
                raise ContentStudioError("MODEL_OUTPUT_INCOMPLETE", f"{item['platform']} 文案缺少标题或正文")
            for field in ("title", "body", "hashtags", "cta", "thread"):
                if field in override and (override[field] or field in {'cta', 'hashtags'}):
                    variants[index][field] = (
                        _polish_text(override[field])
                        if field in {"title", "body", "cta"}
                        else override[field]
                    )
            if item["platform"] == "X" and override.get("body") and not override.get("thread"):
                variants[index]["thread"] = _thread_from_body(str(variants[index]["body"]))
            try:
                if 'visual_plan' in override or 'storyboard' in override:
                    variants[index].update(validate_plan(dict(override), brief))
            except ValueError as exc:
                raise ContentStudioError('INVALID_PRODUCTION_PLAN', str(exc)) from exc
    assets = _media_assets(str(canonical["title"]), platforms, generated_images)
    image_requests = [
        {
            "platform": platform,
            "tool": "codex_builtin_imagegen",
            "preferred_model": "gpt-image-2.5-flare",
            "model_confirmed": False,
            "orientation": "portrait" if platform in {"小红书", "抖音", "TikTok"} else "landscape",
            "prompt": (
                "Use case: stylized-concept. Asset type: original editorial cover for a technical post. "
                f"Topic: {topic}. Audience: {audience}. Platform: {platform}. "
                "Create a concrete visual metaphor with a restrained professional palette and clear crop space. "
                "No words, logos, watermarks, screenshots, UI chrome, or copied artwork."
            ),
        }
        for platform in platforms
    ]
    for request in image_requests:
        request['prompt'] += ' Visual direction: ' + VISUAL_STYLES[brief['visual_style']][1] + '.'
    for variant in variants:
        if variant['platform'] in _VIDEO_PLATFORMS:
            variant['production_mode'] = brief['video_style']
        if variant['platform'] in _VIDEO_PLATFORMS and brief['video_style'] in {'motion_graphics', 'screen_recording'}:
            continue
        for index, scene in enumerate(variant.get('visual_plan') or variant.get('storyboard') or []):
            image_requests.append({'platform': variant['platform'], 'scene_index': index, 'tool': 'codex_builtin_imagegen',
                'preferred_model': 'gpt-image-2.5-flare', 'model_confirmed': False, 'status': 'pending',
                'caption': scene.get('caption') or scene.get('on_screen'),
                'prompt': scene['visual_prompt'] + '. Style: ' + VISUAL_STYLES[brief['visual_style']][1] + '. No text, logos, copied artwork or fake product screenshots.'})
    result = {
        "project_id": f"studio-{uuid4().hex[:12]}",
        'creative_brief': brief,
        "canonical": {**canonical, "language": language, "audience": audience},
        "variants": variants,
        "media_assets": assets,
        "image_requests": image_requests,
        "source": source,
        "geo": {
            "entity": topic.split('：', 1)[0].split(':', 1)[0],
            "source_urls": [source['source_url']] if source.get('source_url') else [],
            "text_available": True,
            "citation_basis_present": bool(source.get('source_url') and source.get('excerpt_provided')),
            "public_url": None,
            "indexing_status": "not_published",
            "note": "公开网页、正文和可访问来源有助于理解与引用；不保证收录或AI引用。",
        },
        "quality": _quality_report(canonical, variants, source, video_asset, model_used=bool(model_result)),
        "asset_requirements": {
            "video_platforms": [platform for platform in platforms if platform in _VIDEO_PLATFORMS],
            "video_provided": bool(video_asset),
            "video_transport": (
                {platform: ("server_local_path_or_https_url" if platform == "TikTok" else "server_local_path")
                 for platform in platforms if platform in _VIDEO_PLATFORMS}
                if video_asset else None
            ),
        },
        "requires_approval": True,
    }
    from .discovery import discovery_report
    result['geo']['assessment'] = discovery_report(result)
    return attach_editorial_quality(result,{**command,**brief}) if model_result else result


def check_saved_content_quality(content):
    variants = [dict(v) for v in content.get('variants',[]) if isinstance(v,Mapping)]
    canonical = {'title':content.get('title') or '', 'body':content.get('body') or ''}
    source = content.get('sourceRecord') or {}
    quality = _quality_report(canonical,variants,source,model_used=bool(content.get('generation',{}).get('model_used') or content.get('generation',{}).get('source')=='model'))
    command = {**(content.get('creativeBrief') or {}), 'source_text':source.get('excerpt') or '', 'audience_type':(content.get('creativeBrief') or {}).get('audience_type','general')}
    from .discovery import discovery_report
    quality['discovery'] = discovery_report(content)
    return attach_editorial_quality({'canonical':canonical,'variants':variants,'quality':quality},command)['quality']


__all__ = ["ContentStudioError", "PLATFORM_SPECS", "build_content_studio", "supported_platforms", 'check_saved_content_quality']
