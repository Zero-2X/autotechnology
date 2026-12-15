from apps.api.hotspot_draft import (
    EXPERT_SECTION_HEADING,
    PANEL_SECTION_HEADING,
    compose_sections,
    expert_section,
    generate_draft,
    panel_section,
)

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


def test_expert_section_keeps_verbatim_quote_and_url():
    section = expert_section(EVIDENCE)
    assert EXPERT_SECTION_HEADING in section
    assert "We are releasing Skydive today." in section
    assert "https://openai.com/index/meet-skydive/" in section
    assert "Sam Altman" in section
    assert "Ghost" not in section


def test_panel_section_is_disclosed_as_ai():
    section = panel_section(PANEL)
    assert PANEL_SECTION_HEADING in section
    assert "AI 生成" in section and "非真实专家" in section
    assert "谨慎通过" in section
    assert "contrarian" in section


def test_compose_sections_appends_both_blocks_after_model_body():
    body = compose_sections("这是模型写的主稿。", evidence=EVIDENCE, panel=PANEL)
    assert body.startswith("这是模型写的主稿。")
    assert body.index(EXPERT_SECTION_HEADING) < body.index(PANEL_SECTION_HEADING)
    assert "We are releasing Skydive today." in body
    assert "谨慎通过" in body


def test_generate_draft_composes_sections_into_every_variant():
    calls = []

    def model(*, messages, schema, purpose):
        calls.append(purpose)
        return {
            "canonical": {"title": "OpenAI Skydive 落地", "body": "主稿正文，讲清楚事实与影响。"},
            "variants": [
                {"platform": "小红书", "title": "小红书标题", "body": "小红书正文，讲清楚事实与影响。"},
                {"platform": "抖音", "title": "抖音标题", "body": "抖音口播正文，讲清楚事实与影响。"},
            ],
        }

    result = generate_draft(hotspot=HOTSPOT, panel=PANEL, evidence=EVIDENCE,
                            platforms=["小红书", "抖音"], model=model)
    assert calls == ["hotspot_draft"]
    assert result["canonical"]["body"].startswith("主稿正文")
    assert EXPERT_SECTION_HEADING in result["canonical"]["body"]
    assert PANEL_SECTION_HEADING in result["canonical"]["body"]
    assert [item["platform"] for item in result["variants"]] == ["小红书", "抖音"]
    for variant in result["variants"]:
        assert "We are releasing Skydive today." in variant["body"]
        assert "AI 生成" in variant["body"]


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
