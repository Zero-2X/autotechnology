import sqlite3

import pytest

from modules.hotspot.candidate import HotspotCandidateService
from modules.hotspot.errors import HotspotError
from modules.hotspot.evidence import ExpertEvidenceService
from modules.hotspot.infrastructure import initialize

ORG = "00000000-0000-4000-8000-000000000001"
ACTOR = "00000000-0000-4000-8000-000000000002"


class FakeFetcher:
    def __init__(self, pages):
        self.pages = pages

    def __call__(self, url):
        value = self.pages.get(url)
        if isinstance(value, Exception):
            raise value
        if value is None:
            raise RuntimeError("unexpected url " + url)
        return value


def page(url, text):
    return {"url": url, "host": "fixture.test", "title": "t", "excerpt": text,
            "content_hash": "b" * 64, "content_type": "text/html", "http_status": 200}


def make(tmp_path, pages):
    db = str(tmp_path / "hotspot.sqlite3")
    fetcher = FakeFetcher(pages)
    initialize(sqlite3.connect(db))
    candidate = HotspotCandidateService(db, fetcher=fetcher)
    evidence = ExpertEvidenceService(db, fetcher=fetcher)
    return candidate, evidence


def verified_candidate(candidate):
    made = candidate.discover(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="d",
        candidates=[{"title": "Model X 发布", "summary": "Model X 推理提升 30%",
                     "category": "new_model", "sources": [{"url": "https://fixture.test/a"}]}],
    )["candidates"][0]
    candidate.verify(org_id=ORG, actor_id=ACTOR, trace_id="t",
                     idempotency_key="v", hotspot_id=made["id"])
    return made["id"]


def test_gather_requires_verified_candidate(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。")}
    candidate, evidence = make(tmp_path, pages)
    made = candidate.discover(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="d",
        candidates=[{"title": "Unverified", "summary": "x", "category": "other",
                     "sources": [{"url": "https://fixture.test/a"}]}],
    )["candidates"][0]
    with pytest.raises(HotspotError) as info:
        evidence.gather(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g",
                        hotspot_id=made["id"], quotes=[{
                            "speaker": "Alice", "claim_quote": "这是范式转变",
                            "source_url": "https://fixture.test/q",
                            "source_type": "interview"}])
    assert info.value.code == "PIPELINE_GATE_BLOCKED"


def test_gather_marks_verbatim_hit_and_keeps_misses_unverified(tmp_path):
    pages = {
        "https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
        "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变，不是渐进优化。"),
        "https://fixture.test/r": page("https://fixture.test/r", "完全不同的页面内容。"),
    }
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    result = evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[
            {"speaker": "Alice", "speaker_role": "首席科学家", "speaker_org": "OrgA",
             "claim_quote": "这是范式转变", "source_url": "https://fixture.test/q",
             "source_type": "interview", "published_at": "2026-12-10T00:00:00Z"},
            {"speaker": "Bob", "claim_quote": "从未说过的话", "source_url": "https://fixture.test/r",
             "source_type": "social"},
        ],
    )
    rows = result["evidence"]
    by_speaker = {row["speaker"]: row for row in rows}
    assert by_speaker["Alice"]["quote_verified"] is True
    assert by_speaker["Alice"]["fetched_hash"] == "b" * 64
    assert by_speaker["Bob"]["quote_verified"] is False
    assert by_speaker["Bob"]["verify_error"] == "QUOTE_NOT_FOUND_IN_PAGE"


def test_gather_rejects_fetch_failure_without_aborting_the_batch(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": RuntimeError("down")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    rows = evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[{"speaker": "Alice", "claim_quote": "从未说过的话",
                 "source_url": "https://fixture.test/q", "source_type": "other"}],
    )["evidence"]
    assert rows[0]["quote_verified"] is False
    assert rows[0]["verify_error"] == "SOURCE_FETCH_FAILED"


def test_verified_evidence_only_returns_quote_verified_rows(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    evidence.gather(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
                    quotes=[{"speaker": "Alice", "claim_quote": "这是范式转变",
                             "source_url": "https://fixture.test/q", "source_type": "interview"}])
    assert len(evidence.verified(org_id=ORG, hotspot_id=hid)) == 1


# -- whitespace normalization ------------------------------------------------


def test_gather_verifies_quote_after_whitespace_normalization(tmp_path):
    pages = {
        "https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
        "https://fixture.test/q": page(
            "https://fixture.test/q", "首席科学家说：\n\n这是\t范式   转变，不是渐进优化。"),
    }
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    rows = evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[{"speaker": "Alice", "claim_quote": "这是 范式 转变",
                 "source_url": "https://fixture.test/q", "source_type": "interview"}],
    )["evidence"]
    assert rows[0]["quote_verified"] is True
    assert rows[0]["verify_error"] is None


def test_gather_still_rejects_reordered_words(tmp_path):
    pages = {
        "https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
        "https://fixture.test/q": page("https://fixture.test/q", "范式转变是这是"),
    }
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    rows = evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[{"speaker": "Alice", "claim_quote": "这是范式转变",
                 "source_url": "https://fixture.test/q", "source_type": "interview"}],
    )["evidence"]
    assert rows[0]["quote_verified"] is False
    assert rows[0]["verify_error"] == "QUOTE_NOT_FOUND_IN_PAGE"


# -- closed source_type set --------------------------------------------------


def test_gather_rejects_unknown_source_type(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    with pytest.raises(HotspotError) as info:
        evidence.gather(
            org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
            quotes=[{"speaker": "Alice", "claim_quote": "这是范式转变",
                     "source_url": "https://fixture.test/q", "source_type": "blog"}])
    assert info.value.code == "INVALID_EVIDENCE_SOURCE_TYPE"


def test_gather_rejects_list_source_type_without_raw_type_error(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    with pytest.raises(HotspotError) as info:
        evidence.gather(
            org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
            quotes=[{"speaker": "Alice", "claim_quote": "这是范式转变",
                     "source_url": "https://fixture.test/q", "source_type": ["interview"]}])
    assert info.value.code == "INVALID_EVIDENCE_SOURCE_TYPE"
    assert evidence.list(org_id=ORG, hotspot_id=hid) == []


def test_gather_rejects_dict_source_type_without_raw_type_error(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    with pytest.raises(HotspotError) as info:
        evidence.gather(
            org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
            quotes=[{"speaker": "Alice", "claim_quote": "这是范式转变",
                     "source_url": "https://fixture.test/q", "source_type": {"x": 1}}])
    assert info.value.code == "INVALID_EVIDENCE_SOURCE_TYPE"
    assert evidence.list(org_id=ORG, hotspot_id=hid) == []


def test_gather_defaults_absent_source_type_to_other(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    rows = evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[{"speaker": "Alice", "claim_quote": "这是范式转变",
                 "source_url": "https://fixture.test/q"}],
    )["evidence"]
    assert rows[0]["source_type"] == "other"
    assert rows[0]["quote_verified"] is True


# -- idempotency -------------------------------------------------------------


def test_gather_replays_on_the_same_key_and_payload(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    quote = {"speaker": "Alice", "claim_quote": "这是范式转变",
             "source_url": "https://fixture.test/q", "source_type": "interview"}
    first = evidence.gather(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g",
                            hotspot_id=hid, quotes=[quote])
    again = evidence.gather(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g",
                            hotspot_id=hid, quotes=[quote])
    assert first == again
    assert len(evidence.list(org_id=ORG, hotspot_id=hid)) == 1


def test_gather_rejects_key_reuse_with_a_different_payload(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[{"speaker": "Alice", "claim_quote": "这是范式转变",
                 "source_url": "https://fixture.test/q", "source_type": "interview"}])
    with pytest.raises(HotspotError) as info:
        evidence.gather(
            org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
            quotes=[{"speaker": "Bob", "claim_quote": "这是范式转变",
                     "source_url": "https://fixture.test/q", "source_type": "interview"}])
    assert info.value.code == "IDEMPOTENCY_KEY_REUSED"


# -- reads -------------------------------------------------------------------


def test_list_returns_verified_and_unverified_rows(tmp_path):
    pages = {
        "https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
        "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。"),
        "https://fixture.test/r": page("https://fixture.test/r", "完全不同的页面内容。"),
    }
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[
            {"speaker": "Alice", "claim_quote": "这是范式转变",
             "source_url": "https://fixture.test/q", "source_type": "interview"},
            {"speaker": "Bob", "claim_quote": "从未说过的话",
             "source_url": "https://fixture.test/r", "source_type": "social"},
        ])
    listed = evidence.list(org_id=ORG, hotspot_id=hid)
    assert len(listed) == 2
    assert {row["speaker"]: row["quote_verified"] for row in listed} == {
        "Alice": True, "Bob": False,
    }
    assert [row["speaker"] for row in evidence.verified(org_id=ORG, hotspot_id=hid)] == ["Alice"]


# -- quote length guard ------------------------------------------------------


def test_gather_keeps_unverified_rows_out_of_verified_reads(tmp_path):
    pages = {
        "https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
        "https://fixture.test/r": page("https://fixture.test/r", "完全不同的页面内容。"),
    }
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    rows = evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[{"speaker": "Bob", "claim_quote": "从未说过的话",
                 "source_url": "https://fixture.test/r", "source_type": "social"}],
    )["evidence"]
    assert rows[0]["quote_verified"] is False
    assert len(evidence.list(org_id=ORG, hotspot_id=hid)) == 1
    assert evidence.verified(org_id=ORG, hotspot_id=hid) == []


def test_gather_rejects_single_character_quote(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    with pytest.raises(HotspotError) as info:
        evidence.gather(
            org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
            quotes=[{"speaker": "Alice", "claim_quote": "是",
                     "source_url": "https://fixture.test/q", "source_type": "interview"}])
    assert info.value.code == "INVALID_HOTSPOT_COMMAND"
    assert evidence.list(org_id=ORG, hotspot_id=hid) == []


def test_gather_rejects_four_character_quote_below_the_floor(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说这是范式转变，不是渐进优化。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    with pytest.raises(HotspotError) as info:
        evidence.gather(
            org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
            quotes=[{"speaker": "Alice", "claim_quote": "范式转变",
                     "source_url": "https://fixture.test/q", "source_type": "interview"}])
    assert info.value.code == "INVALID_HOTSPOT_COMMAND"
    assert evidence.list(org_id=ORG, hotspot_id=hid) == []


def test_gather_verifies_pure_cjk_quote_inside_sentence(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page(
                 "https://fixture.test/q", "首席科学家说这是范式转变，不是渐进优化。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    rows = evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[{"speaker": "Alice", "claim_quote": "这是范式转变",
                 "source_url": "https://fixture.test/q", "source_type": "interview"}],
    )["evidence"]
    assert rows[0]["quote_verified"] is True


def test_gather_rejects_pure_cjk_fragment_of_a_longer_word(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page(
                 "https://fixture.test/q", "首席科学家说这是范式转变，不是渐进优化。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    with pytest.raises(HotspotError) as info:
        evidence.gather(
            org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
            quotes=[{"speaker": "Alice", "claim_quote": "范式转",
                     "source_url": "https://fixture.test/q", "source_type": "interview"}])
    assert info.value.code == "INVALID_HOTSPOT_COMMAND"


def test_gather_verifies_latin_quote_on_a_word_boundary(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "this is a category page")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    rows = evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[{"speaker": "Alice", "claim_quote": "category",
                 "source_url": "https://fixture.test/q", "source_type": "interview"}],
    )["evidence"]
    assert rows[0]["quote_verified"] is True


def test_gather_rejects_latin_quote_that_is_a_word_fragment(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "this is a category page")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    rows = evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[{"speaker": "Alice", "claim_quote": "categor",
                 "source_url": "https://fixture.test/q", "source_type": "interview"}],
    )["evidence"]
    assert rows[0]["quote_verified"] is False
    assert rows[0]["verify_error"] == "QUOTE_NOT_FOUND_IN_PAGE"


def test_gather_rejects_short_latin_word_at_validation(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "the cat sat")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    with pytest.raises(HotspotError) as info:
        evidence.gather(
            org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
            quotes=[{"speaker": "Alice", "claim_quote": "cat",
                     "source_url": "https://fixture.test/q", "source_type": "interview"}])
    assert info.value.code == "INVALID_HOTSPOT_COMMAND"
    assert evidence.list(org_id=ORG, hotspot_id=hid) == []


def test_gather_rejects_more_than_twenty_quotes(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    quote = {"speaker": "Alice", "claim_quote": "这是范式转变",
             "source_url": "https://fixture.test/q", "source_type": "interview"}
    with pytest.raises(HotspotError) as info:
        evidence.gather(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g",
                        hotspot_id=hid, quotes=[quote] * 21)
    assert info.value.code == "INVALID_HOTSPOT_COMMAND"
