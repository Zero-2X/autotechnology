from apps.api.hotspot_draft import clean_published_body, generate_draft, strip_source_footer

HOTSPOT = {"title": "OpenAI 发布 Skydive", "summary": "桌面操作 Agent", "category": "agent_capability",
           "sources": [{"url": "https://openai.com/index/meet-skydive/", "fetch_ok": True}]}
EVIDENCE = [
    {"speaker": "Sam Altman", "speaker_role": "CEO", "speaker_org": "OpenAI",
     "claim_quote": "We are releasing Skydive today.", "source_url": "https://openai.com/index/meet-skydive/",
     "quote_verified": True},
    {"speaker": "Ghost", "claim_quote": "Never appeared on a page.", "source_url": "https://example.test/x",
     "quote_verified": False},
]
PANEL = {"consensus": "谨慎通过：核心事实有官方证据支持。", "decider_verdict": "warn",
         "dissent": [{"seat_id": "contrarian", "note": "标题中效率数据未被引文验证"}]}

BODY = ("OpenAI 发布面向 macOS 的 Skydive，可通过语音或文字操控桌面应用。\n\n"
        "它与普通截图操作不同：模型持续接收全桌面画面。\n\n"
        "来源：OpenAI《Meet Skydive》\n"
        "https://openai.com/index/meet-skydive/\n\n"
        "#OpenAI #Skydive")


def test_strip_source_footer_drops_source_lines_and_bare_urls():
    cleaned = strip_source_footer(BODY)
    assert "来源：" not in cleaned
    assert "https://" not in cleaned
    assert "OpenAI 发布面向 macOS 的 Skydive" in cleaned
    # Hashtag-only lines are removed from the body: topics are added as
    # platform topic chips, never as plain body text.
    assert "#OpenAI #Skydive" not in cleaned
    assert "#OpenAI" not in cleaned


def test_clean_published_body_is_just_the_article():
    cleaned = clean_published_body(BODY)
    for marker in ("专家观点", "编辑部圆桌", "AI 生成", "非真实专家", "原文：", "来源：", "https://"):
        assert marker not in cleaned
    assert "OpenAI 发布面向 macOS 的 Skydive" in cleaned


def test_generate_draft_produces_article_only_bodies():
    def model(*, messages, schema, purpose):
        return {
            "canonical": {"title": "OpenAI Skydive 落地", "body": BODY},
            "variants": [
                {"platform": "小红书", "title": "小红书标题", "body": BODY},
                {"platform": "抖音", "title": "抖音标题", "body": BODY},
            ],
        }

    result = generate_draft(hotspot=HOTSPOT, panel=PANEL, evidence=EVIDENCE,
                            platforms=["小红书", "抖音"], model=model)
    assert result["canonical"]["body"].startswith("OpenAI 发布面向 macOS 的 Skydive")
    for body in [result["canonical"]["body"]] + [v["body"] for v in result["variants"]]:
        for marker in ("专家观点", "编辑部圆桌", "AI 生成", "非真实专家", "来源：", "原文：", "https://"):
            assert marker not in body
    assert [item["platform"] for item in result["variants"]] == ["小红书", "抖音"]


def test_generate_draft_retries_when_a_platform_is_missing():
    calls = []

    def model(*, messages, schema, purpose):
        calls.append(purpose)
        if len(calls) == 1:
            return {
                "canonical": {"title": "t", "body": "b"},
                "variants": [{"platform": "小红书", "title": "t", "body": "b"}],
            }
        return {
            "canonical": {"title": "t", "body": "b"},
            "variants": [
                {"platform": "小红书", "title": "t", "body": "b"},
                {"platform": "抖音", "title": "t2", "body": "b2"},
            ],
        }

    result = generate_draft(hotspot=HOTSPOT, panel=PANEL, evidence=EVIDENCE,
                            platforms=["小红书", "抖音"], model=model)
    assert len(calls) == 2
    assert [item["platform"] for item in result["variants"]] == ["小红书", "抖音"]


def test_generate_draft_returns_empty_when_model_never_produces_a_usable_result():
    def model(*, messages, schema, purpose):
        return {"canonical": {"title": "", "body": ""}, "variants": []}

    result = generate_draft(hotspot=HOTSPOT, panel=PANEL, evidence=EVIDENCE,
                            platforms=["小红书"], model=model)
    assert result == {}


def test_platform_titles_are_capped_to_platform_limits():
    long_title = "OpenAI Skydive 来了：AI 开始实时操作你的 Mac"
    assert len(long_title) > 20

    def model(*, messages, schema, purpose):
        return {
            "canonical": {"title": long_title, "body": "正文。"},
            "variants": [
                {"platform": "小红书", "title": long_title, "body": "小红书正文。"},
                {"platform": "抖音", "title": long_title, "body": "抖音正文。"},
            ],
        }

    result = generate_draft(hotspot=HOTSPOT, panel=PANEL, evidence=EVIDENCE,
                            platforms=["小红书", "抖音"], model=model)
    xhs = next(v for v in result["variants"] if v["platform"] == "小红书")
    douyin = next(v for v in result["variants"] if v["platform"] == "抖音")
    assert len(xhs["title"]) <= 20
    assert xhs["title"] == long_title[:20]
    assert len(douyin["title"]) <= 30
