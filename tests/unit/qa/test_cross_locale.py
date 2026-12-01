from copy import deepcopy

import pytest

from modules.qa.cross_locale import (
    CrossLocaleFactReviewError,
    build_grounded_claims,
    make_review,
    prepare_variants,
)


def _variants():
    return prepare_variants([
        {"platform": "小红书", "locale": "zh-CN", "title": "一个可核对的发现",
         "body": "小样本测试能暴露失败边界。", "hashtags": ["#工程"], "cta": ""},
        {"platform": "X", "locale": "en-US", "title": "A testable observation",
         "body": "A small test set can expose a failure boundary.", "hashtags": ["#Engineering"], "cta": ""},
    ], language="zh-CN + en-US", allowed_locales=["zh-CN", "en-US"])


def _brief():
    return {
        "id": "brief-1", "grounding_content_hash": "a" * 64,
        "claim_specs": [{"claim_key": "claim-1", "statement": "Small test sets can expose failure boundaries."}],
        "grounding_snapshot": {"evidence": [{
            "claim_key": "claim-1", "evidence_id": "evidence-1", "source_snapshot_id": "source-1",
            "locator": "excerpt:chars:0-38", "evidence_hash": "b" * 64,
        }]},
    }


def _claims(brief=None):
    source = brief or _brief()
    evidence = {"id": "evidence-1", "status": "valid", "content_hash": "b" * 64,
                "source_snapshot_id": "source-1", "locator": "excerpt:chars:0-38",
                "quote": "A short synthetic source quote for testing."}
    return build_grounded_claims(source, lambda _: evidence)


def _output():
    return {"reviews": [
        {"platform": "小红书", "locale": "zh-CN", "claims": [
            {"claim_key": "claim-1", "status": "consistent", "explanation": "表达保留了原 Claim 的范围。",
             "variant_excerpt": "小样本测试能暴露失败边界。"}], "unmapped_assertions": []},
        {"platform": "X", "locale": "en-US", "claims": [
            {"claim_key": "claim-1", "status": "qualified", "explanation": "表达保留了核心判断，但缩小了适用范围。",
             "variant_excerpt": "A small test set can expose a failure boundary."}], "unmapped_assertions": []},
    ]}


def test_locale_is_derived_from_platform_and_language_and_brief_scope():
    assert [row["locale"] for row in _variants()] == ["zh-CN", "en-US"]
    rows = [{"platform": "YouTube", "locale": "en-US", "title": "t", "body": "body", "hashtags": [], "cta": ""}]
    with pytest.raises(CrossLocaleFactReviewError) as error:
        prepare_variants(rows, language="zh-CN", allowed_locales=["en-US", "zh-CN"])
    assert error.value.code == "FACT_REVIEW_LOCALE_MISMATCH"
    with pytest.raises(CrossLocaleFactReviewError) as error:
        prepare_variants(rows, language="en-US", allowed_locales=["zh-CN"])
    assert error.value.code == "FACT_REVIEW_LOCALE_NOT_AUTHORIZED"


def test_grounded_claims_are_built_only_from_matching_valid_knowledge_evidence():
    claims = _claims()
    assert claims[0]["claim_key"] == "claim-1"
    assert claims[0]["evidence"][0]["quote"] == "A short synthetic source quote for testing."
    with pytest.raises(CrossLocaleFactReviewError) as error:
        build_grounded_claims(_brief(), lambda _: {**_claims()[0]["evidence"][0], "status": "stale"})
    assert error.value.code == "FACT_REVIEW_EVIDENCE_UNAVAILABLE"


def test_review_is_complete_review_only_and_contains_no_source_quote():
    brief = _brief()
    result = make_review(brief=brief, variants=_variants(), claims=_claims(), model_output=_output())
    assert result["status"] == "needs_human_review"
    assert result["needs_human_review"] is True
    assert result["decision"] == "review_only"
    assert result["approved"] is False and result["published"] is False
    assert result["variants"][1]["claims"][0]["status"] == "qualified"
    assert "A short synthetic source quote for testing." not in str(result)
    assert result["review_input_hash"]


@pytest.mark.parametrize("mutate", ["missing_platform", "duplicate_claim", "fabricated_excerpt", "source_quote_leak", "source_quote_assertion"])
def test_model_output_must_cover_input_and_cannot_add_source_quote(mutate):
    output = deepcopy(_output())
    if mutate == "missing_platform":
        output["reviews"].pop()
    elif mutate == "duplicate_claim":
        output["reviews"][0]["claims"].append(deepcopy(output["reviews"][0]["claims"][0]))
    elif mutate == "fabricated_excerpt":
        output["reviews"][0]["claims"][0]["variant_excerpt"] = "This phrase is not in the draft."
    elif mutate == "source_quote_leak":
        output["reviews"][0]["claims"][0]["explanation"] = "A short synthetic source quote for testing."
    else:
        output["reviews"][0]["unmapped_assertions"] = [{
            "assertion": "A short synthetic source quote for testing.", "reason": "It appears in the draft text.",
        }]
    with pytest.raises(CrossLocaleFactReviewError):
        make_review(brief=_brief(), variants=_variants(), claims=_claims(), model_output=output)


def test_variant_and_grounding_size_limits_are_enforced():
    too_long = [{"platform": "X", "locale": "en-US", "title": "t", "body": "x" * 8001, "hashtags": [], "cta": ""}]
    with pytest.raises(CrossLocaleFactReviewError) as error:
        prepare_variants(too_long, language="en-US", allowed_locales=["en-US"])
    assert error.value.code == "FACT_REVIEW_INPUT_INVALID"
    brief = _brief()
    brief["grounding_snapshot"]["evidence"] = brief["grounding_snapshot"]["evidence"] * 101
    with pytest.raises(CrossLocaleFactReviewError) as error:
        build_grounded_claims(brief, lambda _: {"id": "evidence-1", "status": "valid", "content_hash": "b" * 64,
            "source_snapshot_id": "source-1", "locator": "excerpt:chars:0-38", "quote": "x"})
    assert error.value.code == "FACT_REVIEW_GROUNDING_INVALID"
