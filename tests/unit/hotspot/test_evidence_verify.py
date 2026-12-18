import json
import sqlite3

import pytest

from modules.hotspot.candidate import HotspotCandidateService
from modules.hotspot.domain import hash_json
from modules.hotspot.errors import HotspotError
from modules.hotspot.evidence import ExpertEvidenceService
from modules.hotspot.infrastructure import initialize

ORG = "00000000-0000-4000-8000-000000000001"
ACTOR = "00000000-0000-4000-8000-000000000002"


class FakeFetcher:
    def __init__(self, pages):
        self.pages = pages

    def __call__(self, url):
        if url not in self.pages:
            raise RuntimeError("unexpected url " + url)
        value = self.pages[url]
        if isinstance(value, Exception):
            raise value
        return value


class RecordingFetcher(FakeFetcher):
    def __init__(self, pages):
        super().__init__(pages)
        self.calls = []

    def __call__(self, url):
        self.calls.append(url)
        return super().__call__(url)


def page(url, text):
    return {"url": url, "host": "fixture.test", "title": "t", "excerpt": text,
            "content_hash": "b" * 64, "content_type": "text/html", "http_status": 200}


def make(tmp_path, pages):
    candidate, evidence, _ = make_recording(tmp_path, pages)
    return candidate, evidence


def make_recording(tmp_path, pages):
    db = str(tmp_path / "hotspot.sqlite3")
    fetcher = RecordingFetcher(pages)
    initialize(sqlite3.connect(db))
    candidate = HotspotCandidateService(db, fetcher=fetcher)
    evidence = ExpertEvidenceService(db, fetcher=fetcher)
    return candidate, evidence, fetcher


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


def test_gather_rejects_unknown_source_type_as_unverified_row(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    rows = evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[{"speaker": "Alice", "claim_quote": "这是范式转变",
                 "source_url": "https://fixture.test/q", "source_type": "blog"}])["evidence"]
    assert rows[0]["quote_verified"] is False
    assert rows[0]["verify_error"] == "INVALID_SOURCE_TYPE"
    assert len(evidence.list(org_id=ORG, hotspot_id=hid)) == 1


def test_gather_rejects_list_source_type_without_raw_type_error(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    rows = evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[{"speaker": "Alice", "claim_quote": "这是范式转变",
                 "source_url": "https://fixture.test/q", "source_type": ["interview"]}])["evidence"]
    assert rows[0]["verify_error"] == "INVALID_SOURCE_TYPE"
    assert evidence.verified(org_id=ORG, hotspot_id=hid) == []


def test_gather_rejects_dict_source_type_without_raw_type_error(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    rows = evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[{"speaker": "Alice", "claim_quote": "这是范式转变",
                 "source_url": "https://fixture.test/q", "source_type": {"x": 1}}])["evidence"]
    assert rows[0]["verify_error"] == "INVALID_SOURCE_TYPE"
    assert evidence.verified(org_id=ORG, hotspot_id=hid) == []


def test_gather_rejects_non_string_source_type_as_unverified_row(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    rows = evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[{"speaker": "Alice", "claim_quote": "这是范式转变",
                 "source_url": "https://fixture.test/q", "source_type": 7}])["evidence"]
    assert rows[0]["verify_error"] == "INVALID_SOURCE_TYPE"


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


def test_gather_does_not_duplicate_an_identical_verified_quote(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    quote = {"speaker": "Alice", "claim_quote": "这是范式转变",
             "source_url": "https://fixture.test/q", "source_type": "interview"}
    first = evidence.gather(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g1",
                            hotspot_id=hid, quotes=[quote])["evidence"][0]
    second = evidence.gather(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g2",
                             hotspot_id=hid, quotes=[quote])["evidence"][0]
    rows = evidence.list(org_id=ORG, hotspot_id=hid)
    assert len(rows) == 1
    assert second["id"] == first["id"]
    assert evidence.verified(org_id=ORG, hotspot_id=hid)[0]["id"] == first["id"]


def test_gather_still_appends_unverified_audit_rows(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/r": page("https://fixture.test/r", "完全不同的页面内容。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    quote = {"speaker": "Bob", "claim_quote": "从未说过的话",
             "source_url": "https://fixture.test/r", "source_type": "social"}
    evidence.gather(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g1",
                    hotspot_id=hid, quotes=[quote])
    evidence.gather(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g2",
                    hotspot_id=hid, quotes=[quote])
    assert len(evidence.list(org_id=ORG, hotspot_id=hid)) == 2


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


def test_gather_rejects_single_character_quote_as_unverified_row(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    rows = evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[{"speaker": "Alice", "claim_quote": "是",
                 "source_url": "https://fixture.test/q", "source_type": "interview"}])["evidence"]
    assert rows[0]["quote_verified"] is False
    assert rows[0]["verify_error"] == "INVALID_QUOTE"
    assert "claim_quote" in (rows[0]["verify_detail"] or "")
    assert len(evidence.list(org_id=ORG, hotspot_id=hid)) == 1
    assert evidence.verified(org_id=ORG, hotspot_id=hid) == []


def test_gather_rejects_four_character_quote_below_the_floor(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说这是范式转变，不是渐进优化。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    rows = evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[{"speaker": "Alice", "claim_quote": "范式转变",
                 "source_url": "https://fixture.test/q", "source_type": "interview"}])["evidence"]
    assert rows[0]["verify_error"] == "INVALID_QUOTE"
    assert evidence.verified(org_id=ORG, hotspot_id=hid) == []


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
    rows = evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[{"speaker": "Alice", "claim_quote": "范式转",
                 "source_url": "https://fixture.test/q", "source_type": "interview"}])["evidence"]
    assert rows[0]["verify_error"] == "INVALID_QUOTE"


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
    rows = evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[{"speaker": "Alice", "claim_quote": "cat",
                 "source_url": "https://fixture.test/q", "source_type": "interview"}])["evidence"]
    assert rows[0]["verify_error"] == "INVALID_QUOTE"
    assert evidence.verified(org_id=ORG, hotspot_id=hid) == []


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


def test_gather_still_rejects_a_non_list_quotes_argument(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    with pytest.raises(HotspotError) as info:
        evidence.gather(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g",
                        hotspot_id=hid, quotes="not-a-list")
    assert info.value.code == "INVALID_HOTSPOT_COMMAND"


def test_gather_still_rejects_an_empty_quotes_list(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    with pytest.raises(HotspotError) as info:
        evidence.gather(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g",
                        hotspot_id=hid, quotes=[])
    assert info.value.code == "INVALID_HOTSPOT_COMMAND"


def test_gather_still_rejects_a_non_object_quote(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    with pytest.raises(HotspotError) as info:
        evidence.gather(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g",
                        hotspot_id=hid, quotes=["not-a-quote-object"])
    assert info.value.code == "INVALID_HOTSPOT_COMMAND"


def test_gather_keeps_a_too_long_claim_quote_as_an_unverified_row(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    row = _gather_row(evidence, hid, {"speaker": "Alice", "claim_quote": "x" * 1201,
                                      "source_url": "https://fixture.test/q",
                                      "source_type": "interview"})
    assert row["quote_verified"] is False
    assert row["verify_error"] == "INVALID_QUOTE"
    assert "claim_quote" in (row["verify_detail"] or "")
    assert evidence.list(org_id=ORG, hotspot_id=hid)[0]["quote_verified"] is False


def test_gather_keeps_a_missing_claim_quote_as_an_unverified_row(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    row = _gather_row(evidence, hid, {"speaker": "Alice",
                                      "source_url": "https://fixture.test/q",
                                      "source_type": "interview"})
    assert row["quote_verified"] is False
    assert row["verify_error"] == "INVALID_QUOTE"
    assert "claim_quote" in (row["verify_detail"] or "")


def test_gather_never_fetches_an_invalid_row(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。")}
    candidate, evidence, fetcher = make_recording(tmp_path, pages)
    hid = verified_candidate(candidate)
    fetcher.calls.clear()
    _gather_row(evidence, hid, {"speaker": "Alice", "claim_quote": "是",
                                "source_url": "https://fixture.test/q",
                                "source_type": "interview"})
    assert fetcher.calls == []


# -- invalid field values become unverified rows, not aborts -----------------


def _gather_row(evidence, hid, quote):
    return evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[quote],
    )["evidence"][0]


def test_gather_keeps_missing_speaker_as_an_identifiable_row(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    row = _gather_row(evidence, hid, {"claim_quote": "这是范式转变",
                                      "source_url": "https://fixture.test/q",
                                      "source_type": "interview"})
    assert row["quote_verified"] is False
    assert row["verify_error"] == "INVALID_QUOTE"
    assert row["speaker"] == "(invalid)"


def test_gather_keeps_too_long_speaker_as_an_unverified_row(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    row = _gather_row(evidence, hid, {"speaker": "x" * 121, "claim_quote": "这是范式转变",
                                      "source_url": "https://fixture.test/q",
                                      "source_type": "interview"})
    assert row["quote_verified"] is False
    assert row["verify_error"] == "INVALID_QUOTE"
    assert "speaker" in (row["verify_detail"] or "")


def test_gather_keeps_a_missing_source_url_as_an_unverified_row(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    row = _gather_row(evidence, hid, {"speaker": "Alice", "claim_quote": "这是范式转变",
                                      "source_type": "interview"})
    assert row["quote_verified"] is False
    assert row["verify_error"] == "INVALID_QUOTE"
    assert "source_url" in (row["verify_detail"] or "")


def test_gather_keeps_an_unparseable_published_at_as_an_unverified_row(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    row = _gather_row(evidence, hid, {"speaker": "Alice", "claim_quote": "这是范式转变",
                                      "source_url": "https://fixture.test/q",
                                      "source_type": "interview",
                                      "published_at": "not-a-time"})
    assert row["quote_verified"] is False
    assert row["verify_error"] == "INVALID_QUOTE"
    assert "published_at" in (row["verify_detail"] or "")


def test_gather_counts_invalid_rows_in_the_event_total_only(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    result = evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[
            {"speaker": "Alice", "claim_quote": "这是范式转变",
             "source_url": "https://fixture.test/q", "source_type": "interview"},
            {"speaker": "Bob", "claim_quote": "是", "source_url": "https://fixture.test/q",
             "source_type": "interview"},
        ])
    assert len(result["evidence"]) == 2
    assert sum(1 for row in result["evidence"] if row["quote_verified"]) == 1
    envelope = json.loads(evidence._connection.execute(
        "SELECT envelope FROM hotspot_events WHERE org_id = ? AND hotspot_id = ? "
        "AND event_type = 'hotspot.evidence_gathered'",
        (ORG, hid),
    ).fetchone()[0])
    assert envelope["payload"]["verified"] == 1
    assert envelope["payload"]["total"] == 2


# -- mixed-script verbatim matching (Important 1) ----------------------------


@pytest.mark.parametrize("body,quote", [
    ("OpenAI发布GPT-5模型", "发布GPT-5"),
    ("OpenAI 发布 GPT-5 model", "GPT-5 model"),
    ("本周我们发布了 GPT-5，性能提升", "发布了 GPT-5"),
])
def test_gather_verifies_mixed_cjk_latin_quotes(tmp_path, body, quote):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", body)}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    row = _gather_row(evidence, hid, {"speaker": "Alice", "claim_quote": quote,
                                      "source_url": "https://fixture.test/q",
                                      "source_type": "interview"})
    assert len(quote) >= 6
    assert row["quote_verified"] is True
    assert row["verify_error"] is None


def test_gather_still_rejects_a_latin_fragment_in_a_mixed_page(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "this is a category page")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    row = _gather_row(evidence, hid, {"speaker": "Alice", "claim_quote": "categor",
                                      "source_url": "https://fixture.test/q",
                                      "source_type": "interview"})
    assert row["quote_verified"] is False
    assert row["verify_error"] == "QUOTE_NOT_FOUND_IN_PAGE"


# -- row-local fetch failures (Important 2, 9) -------------------------------


def test_gather_survives_a_non_mapping_fetch_result(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": None,
             "https://fixture.test/r": page("https://fixture.test/r", "首席科学家说：这是范式转变。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    rows = evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[
            {"speaker": "Alice", "claim_quote": "这是范式转变",
             "source_url": "https://fixture.test/q", "source_type": "interview"},
            {"speaker": "Bob", "claim_quote": "这是范式转变",
             "source_url": "https://fixture.test/r", "source_type": "interview"},
        ])["evidence"]
    assert rows[0]["quote_verified"] is False
    assert rows[0]["verify_error"] == "SOURCE_FETCH_FAILED"
    assert rows[1]["quote_verified"] is True
    assert len(evidence.list(org_id=ORG, hotspot_id=hid)) == 2


def test_gather_handles_a_mixed_batch_without_aborting(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。"),
             "https://fixture.test/down": RuntimeError("down"),
             "https://fixture.test/miss": page("https://fixture.test/miss", "完全不同的页面内容。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    rows = evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[
            {"speaker": "Alice", "claim_quote": "这是范式转变",
             "source_url": "https://fixture.test/q", "source_type": "interview"},
            {"speaker": "Bob", "claim_quote": "这也是真的话", "source_url": "https://fixture.test/down",
             "source_type": "social"},
            {"speaker": "Carol", "claim_quote": "从未说过的话", "source_url": "https://fixture.test/miss",
             "source_type": "social"},
        ])["evidence"]
    assert [row["quote_verified"] for row in rows] == [True, False, False]
    assert len(evidence.list(org_id=ORG, hotspot_id=hid)) == 3


# -- one fetch per distinct URL (Important 5) --------------------------------


def test_gather_fetches_a_repeated_url_only_once(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。")}
    candidate, evidence, fetcher = make_recording(tmp_path, pages)
    hid = verified_candidate(candidate)
    fetcher.calls.clear()
    rows = evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[
            {"speaker": "Alice", "claim_quote": "这是范式转变",
             "source_url": "https://fixture.test/q", "source_type": "interview"},
            {"speaker": "Bob", "claim_quote": "首席科学家说",
             "source_url": "https://fixture.test/q", "source_type": "talk"},
        ])["evidence"]
    assert fetcher.calls == ["https://fixture.test/q"]
    assert all(row["quote_verified"] is True for row in rows)


def test_gather_replay_does_not_fetch_at_all(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。")}
    candidate, evidence, fetcher = make_recording(tmp_path, pages)
    hid = verified_candidate(candidate)
    quote = {"speaker": "Alice", "claim_quote": "这是范式转变",
             "source_url": "https://fixture.test/q", "source_type": "interview"}
    first = evidence.gather(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g",
                            hotspot_id=hid, quotes=[quote])
    fetcher.calls.clear()
    again = evidence.gather(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g",
                            hotspot_id=hid, quotes=[quote])
    assert first == again
    assert fetcher.calls == []


# -- verified rows must carry a content hash (Minor 8) -----------------------


def test_gather_fails_closed_when_the_snapshot_has_no_content_hash(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": {**page("https://fixture.test/q", "首席科学家说：这是范式转变。"),
                                        "content_hash": None}}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    row = _gather_row(evidence, hid, {"speaker": "Alice", "claim_quote": "这是范式转变",
                                      "source_url": "https://fixture.test/q",
                                      "source_type": "interview"})
    assert row["quote_verified"] is False
    assert row["verify_error"] == "SOURCE_FETCH_FAILED"


# -- event envelope shape (Important 6) --------------------------------------


def test_evidence_gathered_event_uses_the_full_candidate_envelope(tmp_path):
    pages = {"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
             "https://fixture.test/q": page("https://fixture.test/q", "首席科学家说：这是范式转变。")}
    candidate, evidence = make(tmp_path, pages)
    hid = verified_candidate(candidate)
    evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g", hotspot_id=hid,
        quotes=[{"speaker": "Alice", "claim_quote": "这是范式转变",
                 "source_url": "https://fixture.test/q", "source_type": "interview"}])
    envelope = json.loads(evidence._connection.execute(
        "SELECT envelope FROM hotspot_events WHERE org_id = ? AND hotspot_id = ? "
        "AND event_type = 'hotspot.evidence_gathered'",
        (ORG, hid),
    ).fetchone()[0])
    assert envelope["event_id"]
    assert envelope["event_schema_version"] == 1
    assert envelope["aggregate_type"] == "HotspotCandidate"
    assert envelope["aggregate_id"] == hid
    assert envelope["aggregate_version"] == 2  # discover (1) then verify (2)
    assert envelope["actor_type"] == "user"
    assert envelope["actor_id"] == ACTOR
    assert envelope["idempotency_key"] == "g"
    assert envelope["payload"]["verified"] == 1
    assert envelope["payload"]["total"] == 1
    assert envelope["payload_hash"] == hash_json(envelope["payload"])


# -- ports (Important 4, Minor 7) --------------------------------------------


def test_judge_model_port_scores_with_the_judge_keyword():
    import inspect

    from modules.hotspot.ports import JudgeModelPort, PanelModelPort

    assert "judge" in inspect.signature(JudgeModelPort.__call__).parameters
    assert "seat" in inspect.signature(PanelModelPort.__call__).parameters


def test_candidate_still_exports_the_shared_fetch_port():
    from modules.hotspot import candidate, ports

    assert candidate.FetchPort is ports.FetchPort
