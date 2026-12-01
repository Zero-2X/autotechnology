from modules.content_studio.service import ContentStudioError, build_content_studio


def test_studio_builds_multi_platform_variants_and_media():
    result = build_content_studio({
        "topic": "RAG 评测",
        "audience": "小型 AI 工程团队",
        "platforms": ["小红书", "YouTube", "X"],
    })
    assert result["project_id"].startswith("studio-")
    assert [item["platform"] for item in result["variants"]] == ["小红书", "YouTube", "X"]
    assert len(result["media_assets"]) == 3
    assert len(result["image_requests"]) == 3
    assert all(item["tool"] == "codex_builtin_imagegen" for item in result["image_requests"])
    assert all(item["request_id"].startswith("imgreq-") for item in result["image_requests"])
    assert len({item["request_id"] for item in result["image_requests"]}) == 3
    assert all(item["status"] == "pending" and item["model_confirmed"] is False for item in result["image_requests"])
    assert all(item["source"] == "placeholder_svg" for item in result["media_assets"])
    assert result["quality"]["human_review_required"] is True
    assert 0 <= result["quality"]["score"] <= 100
    assert result["quality"]["score_band"] in {"strong", "needs_edit", "blocked"}
    assert 0 <= result["quality"]["editorial_score"] <= 100
    assert result["quality"]["editorial_score_band"] in {"strong", "needs_edit", "blocked"}
    assert result["quality"]["readiness_score"] == result["quality"]["score"]
    assert len(result["quality"]["checks"]) == 4
    assert result["quality"]["draft_origin"] == "local_template"
    assert "editorial_rewrite_required" in result["quality"]["risk_flags"]
    assert result["source"]["rights_status"] == "not_applicable"


def test_source_without_rights_basis_is_marked_for_review():
    result = build_content_studio({
        "topic": "Vector database operations",
        "source_url": "https://example.com/article",
        "source_text": "A supplied excerpt.",
        "platforms": ["X"],
    })
    assert result["source"]["rights_status"] == "review_required"
    assert "source_rights_review" in result["quality"]["risk_flags"]
    assert result["source"]["content_hash"]


def test_source_url_without_excerpt_cannot_generate_claims():
    try:
        build_content_studio({"topic": "LinkedIn images", "source_url": "https://example.com/article", "platforms": ["X"]})
    except ContentStudioError as exc:
        assert exc.code == "SOURCE_EXCERPT_REQUIRED"
    else:
        raise AssertionError("a URL alone is not source evidence")


def test_studio_keeps_generated_image_asset_provenance():
    result = build_content_studio(
        {"topic": "Image-backed note", "platforms": ["X"]},
        generated_images={"X": {"data_uri": "data:image/png;base64,cG5n", "mime_type": "image/png", "model": None, "size": "1536x1024", "source": "codex_builtin_imagegen"}},
    )
    asset = result["media_assets"][0]
    assert asset["source"] == "codex_builtin_imagegen"
    assert asset["mime_type"] == "image/png"
    assert asset["model"] is None


def test_x_thread_uses_final_model_body_instead_of_local_template():
    body = ("A concrete RAG observation.\n\n" + "Failure detail with a measurable input. " * 18).strip()
    result = build_content_studio(
        {"topic": "RAG evaluation", "platforms": ["X"]},
        model_result={
            "canonical": {"title": "RAG evaluation", "body": "A short canonical note."},
            "variants": [{"platform": "X", "title": "An observed failure", "body": body, "hashtags": [], "cta": "Inspect the trace."}],
        },
    )
    variant = result["variants"][0]
    assert variant["body"] == body
    assert variant["thread"][0] == "A concrete RAG observation."
    assert all(len(segment) <= 280 for segment in variant["thread"])
    assert "A small lesson" not in " ".join(variant["thread"])


def test_model_output_requires_complete_platform_variants():
    command = {"topic": "RAG evaluation", "platforms": ["X", "LinkedIn"]}
    incomplete = {
        "canonical": {"title": "Field notes", "body": "An observed failure."},
        "variants": [{"platform": "X", "title": "X note", "body": "One concrete failure.", "hashtags": [], "cta": "Compare."}],
    }
    try:
        build_content_studio(command, model_result=incomplete)
    except ContentStudioError as exc:
        assert exc.code == "MODEL_OUTPUT_INCOMPLETE"
    else:
        raise AssertionError("missing model variant must not become a local template")


def test_unknown_platform_and_bad_url_are_rejected():
    try:
        build_content_studio({"topic": "A", "platforms": ["MySpace"]})
    except ContentStudioError as exc:
        assert exc.code == "UNSUPPORTED_STUDIO_PLATFORM"
    else:
        raise AssertionError("unknown platform should be rejected")

    try:
        build_content_studio({"topic": "A", "source_url": "file:///tmp/a", "platforms": ["X"]})
    except ContentStudioError as exc:
        assert exc.code == "INVALID_SOURCE_URL"
    else:
        raise AssertionError("non-http source URL should be rejected")


def test_source_signals_make_local_rewrite_specific_without_copying_excerpt():
    result = build_content_studio({
        "topic": "Vector database operations",
        "source_text": "Latency was 120ms on HNSW with a 10k document evaluation set.",
        "platforms": ["X"],
    })
    assert result["quality"]["source_signals"]
    assert "120ms" in result["canonical"]["body"]
    assert "Latency was 120ms" not in result["canonical"]["body"]


def test_video_asset_is_carried_to_video_variants_and_missing_asset_is_flagged():
    without_video = build_content_studio({"topic": "A video note", "platforms": ["抖音", "YouTube", "X"]})
    assert without_video["quality"]["missing_video_asset_for"] == ["抖音", "YouTube"]
    assert "video_asset_required" in without_video["quality"]["risk_flags"]

    with_video = build_content_studio({
        "topic": "A video note", "platforms": ["抖音", "YouTube"],
        "video_path": "D:/media/clip.mp4", "video_mime_type": "video/mp4",
    })
    assert with_video["quality"]["video_asset_present"] is True
    assert all(item["video"]["video_path"] == "D:/media/clip.mp4" for item in with_video["variants"])


def test_video_url_must_be_https_and_cannot_be_combined_with_path():
    for command, code in [
        ({"topic": "A", "platforms": ["TikTok"], "video_url": "http://example.com/a.mp4"}, "INVALID_VIDEO_URL"),
        ({"topic": "A", "platforms": ["TikTok"], "video_url": "https://example.com/a.mp4", "video_path": "a.mp4"}, "AMBIGUOUS_VIDEO_ASSET"),
    ]:
        try:
            build_content_studio(command)
        except ContentStudioError as exc:
            assert exc.code == code
        else:
            raise AssertionError(f"expected {code}")


def test_language_matrix_keeps_variant_locales_and_fallback_copy_aligned():
    chinese = build_content_studio({
        "topic": "RAG 评测",
        "platforms": ["小红书", "抖音", "YouTube", "TikTok", "X", "LinkedIn"],
        "language": "zh-CN",
    })
    assert {item["locale"] for item in chinese["variants"]} == {"zh-CN"}
    assert all("the " not in item["title"].lower() for item in chinese["variants"])

    bilingual = build_content_studio({
        "topic": "RAG evaluation",
        "platforms": ["小红书", "抖音", "YouTube", "TikTok", "X", "LinkedIn"],
        "language": "zh-CN + en-US",
    })
    locales = {item["platform"]: item["locale"] for item in bilingual["variants"]}
    assert locales["小红书"] == locales["抖音"] == "zh-CN"
    assert all(locales[name] == "en-US" for name in ("YouTube", "TikTok", "X", "LinkedIn"))

    english = build_content_studio({
        "topic": "RAG evaluation",
        "platforms": ["小红书", "抖音", "YouTube", "X"],
        "language": "en-US",
    })
    assert {item["locale"] for item in english["variants"]} == {"en-US"}
    assert all("the " in item["body"].lower() or "the " in item["title"].lower() for item in english["variants"])


def test_geo_keeps_source_and_does_not_claim_indexing():
    result = build_content_studio({'topic':'Jev','platforms':['抖音'],
        'source_url':'https://typesafe.ai/blog/introducing-system-one-models-and-jev',
        'source_text':'Jev is a structured decision model from TypeSafe AI.', 'rights_basis':'original_summary'})
    assert result['geo']['source_urls'] == ['https://typesafe.ai/blog/introducing-system-one-models-and-jev']
    assert result['geo']['public_url'] is None
    assert result['geo']['indexing_status'] == 'not_published'
