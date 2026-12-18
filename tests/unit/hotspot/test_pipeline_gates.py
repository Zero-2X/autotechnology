import json
import sqlite3

import pytest

from modules.hotspot.errors import HotspotError
from modules.hotspot.infrastructure import initialize
from modules.hotspot.pipeline import HotspotPipeline

ORG = "00000000-0000-4000-8000-000000000001"
ACTOR = "00000000-0000-4000-8000-000000000002"

SEATS = [
    {"seat_id": "critic", "model": "gpt-6.2-sol", "persona": "风控"},
    {"seat_id": "architect", "model": "claude-opus-5.5", "persona": "架构"},
    {"seat_id": "contrarian", "model": "gemini-4-carbon", "persona": "反驳"},
    {"seat_id": "decider", "model": "gemini-4-neon", "persona": "拍板"},
]
JUDGES = [
    {"judge_id": "j1", "model": "gpt-6.2-sol"},
    {"judge_id": "j2", "model": "claude-opus-5.5"},
    {"judge_id": "j3", "model": "gemini-4-carbon"},
]

GOOD_CANDIDATE = {
    "title": "Model X 发布", "summary": "Model X 推理提升 30%", "category": "new_model",
    "sources": [{"url": "https://f.test/a"}],
}
GOOD_QUOTE = {"speaker": "Alice", "claim_quote": "这是范式转变",
              "source_url": "https://f.test/q", "source_type": "interview"}


class FakeFetcher:
    def __init__(self, pages):
        self.pages = pages
        self.calls = []

    def __call__(self, url):
        self.calls.append(url)
        value = self.pages.get(url, RuntimeError("not found"))
        if isinstance(value, Exception):
            raise value
        return value


class FakeSearch:
    def __init__(self, candidates):
        self.candidates = candidates
        self.calls = []

    def __call__(self, *, query, prompt_messages, response_schema):
        self.calls.append(query)
        return {"candidates": self.candidates}


class FakeQuoteFinder:
    def __init__(self, quotes):
        self.quotes = quotes
        self.calls = []

    def __call__(self, *, prompt_messages, response_schema):
        self.calls.append(prompt_messages)
        return {"quotes": self.quotes}


def page(url, text):
    return {"url": url, "host": "f", "title": "t", "excerpt": text,
            "content_hash": "e" * 64, "content_type": "text/html", "http_status": 200}


def panel_values():
    dims = {"novelty": 70, "impact": 65, "verifiability": 80, "timing_window": 60}
    return {
        "critic": {"verdict": "pass", "dimensions": dims, "rationale": "ok", "dissent": ""},
        "architect": {"verdict": "pass", "dimensions": dims, "rationale": "ok", "dissent": ""},
        "contrarian": {"verdict": "warn", "dimensions": dims, "rationale": "hype",
                       "dissent": "未复现"},
        "decider": {"verdict": "pass", "dimensions": dims, "rationale": "跟进",
                    "dissent": "", "consensus": "值得写，标注未复现"},
    }


def panel_model(values, calls=None):
    def call(*, seat, prompt_messages, response_schema):
        if calls is not None:
            calls.append(seat["seat_id"])
        return values[seat["seat_id"]]
    return call


def judge_values():
    return {
        "j1": {"novelty": 75, "impact": 70, "verifiability": 80, "timing_window": 65},
        "j2": {"novelty": 70, "impact": 65, "verifiability": 75, "timing_window": 60},
        "j3": {"novelty": 72, "impact": 68, "verifiability": 78, "timing_window": 62},
    }


def output_judge_values():
    dims = {"accuracy": 70, "depth": 60, "readability": 75,
            "expert_citation_density": 55, "hook_strength": 65}
    return {"j1": dims, "j2": dims, "j3": {**dims, "depth": 62}}


def judge_model(values, calls=None):
    """One service scores both kinds; route on the kind embedded in the prompt."""
    def call(*, judge, prompt_messages, response_schema):
        kind = json.loads(prompt_messages[-1]["content"])["kind"]
        if calls is not None:
            calls.append((kind, judge["judge_id"]))
        return values[kind][judge["judge_id"]]
    return call


JUDGE_VALUES = {"hotspot": judge_values(), "output": output_judge_values()}


def deliverable_port(calls):
    def call(*, hotspot, panel, evidence, platforms):
        calls.append({"platforms": list(platforms), "evidence": len(evidence)})
        return {
            "draft_id": "draft-abc",
            "platforms": list(platforms),
            "variants": [
                {"platform": platform, "title": "标题", "body": "正文内容足够长以通过校验"}
                for platform in platforms
            ],
        }
    return call


def build(tmp_path, *, pages, candidates, quotes, search=None):
    db = str(tmp_path / "hotspot.sqlite3")
    connection = sqlite3.connect(db)
    initialize(connection)
    connection.close()
    fetcher = FakeFetcher(pages)
    draft_calls = []
    panel_calls = []
    judge_calls = []
    search = search or FakeSearch(candidates)
    quote_finder = FakeQuoteFinder(quotes)
    pipeline = HotspotPipeline(
        db,
        fetcher=fetcher,
        search=search,
        quote_finder=quote_finder,
        panel_model=panel_model(panel_values(), panel_calls),
        judge_model=judge_model(JUDGE_VALUES, judge_calls),
        draft=deliverable_port(draft_calls),
        seats=SEATS,
        judges=JUDGES,
    )
    pipeline.search_calls = search.calls
    pipeline.quote_calls = quote_finder.calls
    pipeline.panel_calls = panel_calls
    pipeline.judge_calls = judge_calls
    return pipeline, draft_calls


def run(pipeline, key="run-1", platforms=None):
    return pipeline.run(org_id=ORG, actor_id=ACTOR, trace_id="t",
                        idempotency_key=key, query="AI 新模型", platforms=platforms)


def healthy_pages():
    return {
        "https://f.test/a": page("https://f.test/a", "Model X 推理提升 30%"),
        "https://f.test/q": page("https://f.test/q", "首席科学家说：这是范式转变。"),
    }


# -- hard gates --------------------------------------------------------------


def test_run_aborts_before_gather_when_verify_fails(tmp_path):
    pages = {
        "https://f.test/a": page("https://f.test/a", "Unrelated cooking recipe."),
        "https://f.test/q": page("https://f.test/q", "首席科学家说：这是范式转变。"),
    }
    pipeline, draft_calls = build(
        tmp_path, pages=pages, candidates=[GOOD_CANDIDATE], quotes=[GOOD_QUOTE],
    )
    result = run(pipeline)

    assert result["status"] == "blocked"
    assert result["stage"] == "verify"
    assert result["candidate"]["status"] == "unverified_source"
    assert result["panel"] is None
    assert result["score"] is None
    assert result["draft"] is None
    assert draft_calls == []
    assert pipeline.quote_calls == []
    assert pipeline.panel_calls == []
    assert pipeline.judge_calls == []


def test_run_completes_all_stages_on_verified_candidates(tmp_path):
    pipeline, draft_calls = build(
        tmp_path, pages=healthy_pages(), candidates=[GOOD_CANDIDATE], quotes=[GOOD_QUOTE],
    )
    result = run(pipeline, key="run-2")

    assert result["status"] == "complete"
    assert result["stage"] == "done"
    assert result["candidate"]["status"] == "verified"
    assert result["panel"]["model_disclosure"] == "ai_panel_not_human_experts"
    assert result["score"]["hotspot"]["aggregate"]["novelty"] == 72.0
    assert "draft_id" in result["draft"]
    assert len(draft_calls) == 1
    assert draft_calls[0]["evidence"] == 1


def test_run_blocks_when_no_quote_survives_verification(tmp_path):
    pages = {
        "https://f.test/a": page("https://f.test/a", "Model X 推理提升 30%"),
        "https://f.test/q": page("https://f.test/q", "完全无关的页面。"),
    }
    pipeline, draft_calls = build(
        tmp_path, pages=pages, candidates=[GOOD_CANDIDATE], quotes=[GOOD_QUOTE],
    )
    result = run(pipeline, key="run-3")

    assert result["status"] == "blocked"
    assert result["stage"] == "gather"
    assert result["panel"] is None
    assert result["score"] is None
    assert result["draft"] is None
    assert result["evidence"][0]["quote_verified"] is False
    assert draft_calls == []
    assert pipeline.panel_calls == []
    assert pipeline.judge_calls == []
    assert pipeline.candidates._connection.execute(
        "SELECT COUNT(*) FROM hotspot_commands WHERE idempotency_key = 'pipeline:run-3'",
    ).fetchone()[0] == 0


def test_run_can_retry_a_verified_candidate_after_a_gather_block(tmp_path):
    pages = {
        "https://f.test/a": page("https://f.test/a", "Model X 推理提升 30%"),
        "https://f.test/q": page("https://f.test/q", "完全无关的页面。"),
    }
    pipeline, draft_calls = build(
        tmp_path, pages=pages, candidates=[GOOD_CANDIDATE], quotes=[GOOD_QUOTE],
    )
    blocked = run(pipeline, key="run-3a")
    assert blocked["stage"] == "gather"

    # A retry with a fresh key dedupes to the verified candidate instead of
    # attempting an invalid detected -> verified transition.
    retried = run(pipeline, key="run-3b")
    assert retried["status"] == "blocked"
    assert retried["stage"] == "gather"
    assert retried["candidate"]["id"] == blocked["candidate"]["id"]
    assert draft_calls == []


def test_run_fails_closed_when_search_returns_nothing(tmp_path):
    pipeline, draft_calls = build(tmp_path, pages={}, candidates=[], quotes=[])
    with pytest.raises(HotspotError) as info:
        run(pipeline, key="run-4")
    assert info.value.code == "SEARCH_RETURNED_NOTHING"
    assert pipeline.candidates.list(org_id=ORG)["total"] == 0
    assert draft_calls == []
    assert pipeline.quote_calls == []
    assert pipeline.panel_calls == []
    assert pipeline.judge_calls == []
    events = pipeline.candidates._connection.execute(
        "SELECT COUNT(*) FROM hotspot_events WHERE org_id = ?", (ORG,),
    ).fetchone()[0]
    assert events == 0
    pipeline_rows = pipeline.candidates._connection.execute(
        "SELECT COUNT(*) FROM hotspot_commands "
        "WHERE org_id = ? AND idempotency_key LIKE 'pipeline:%'",
        (ORG,),
    ).fetchone()[0]
    assert pipeline_rows == 0


# -- idempotency and persistence --------------------------------------------


def test_run_is_idempotent(tmp_path):
    pipeline, draft_calls = build(
        tmp_path, pages=healthy_pages(), candidates=[GOOD_CANDIDATE], quotes=[GOOD_QUOTE],
    )
    first = run(pipeline, key="run-5")
    second = run(pipeline, key="run-5")

    assert first == second
    assert len(draft_calls) == 1
    hotspot_id = first["candidate"]["id"]
    assert pipeline.scores.history(org_id=ORG, hotspot_id=hotspot_id) != []
    assert len(pipeline.scores.history(org_id=ORG, hotspot_id=hotspot_id)) == 2


def test_replay_does_not_call_models(tmp_path):
    pipeline, draft_calls = build(
        tmp_path, pages=healthy_pages(), candidates=[GOOD_CANDIDATE], quotes=[GOOD_QUOTE],
    )
    first = run(pipeline, key="replay-free")
    panel_after_first = list(pipeline.panel_calls)
    judge_after_first = list(pipeline.judge_calls)
    second = run(pipeline, key="replay-free")

    assert len(pipeline.search_calls) == 1
    assert len(pipeline.quote_calls) == 1
    assert pipeline.panel_calls == panel_after_first
    assert pipeline.judge_calls == judge_after_first
    assert len(draft_calls) == 1
    assert first == second


def test_replay_returns_prior_when_models_would_differ(tmp_path):
    pipeline, _ = build(
        tmp_path, pages=healthy_pages(), candidates=[GOOD_CANDIDATE], quotes=[GOOD_QUOTE],
    )
    first = run(pipeline, key="replay-diff")
    # The same key now receives a search stub that would discover something else.
    pipeline._search = FakeSearch([{
        "title": "完全不同的事件", "summary": "另一件事发生了",
        "category": "other", "sources": [{"url": "https://f.test/other"}],
    }])
    second = run(pipeline, key="replay-diff")

    assert second == first
    assert second["candidate"]["id"] == first["candidate"]["id"]


def test_replay_with_a_different_payload_is_rejected(tmp_path):
    pipeline, _ = build(
        tmp_path, pages=healthy_pages(), candidates=[GOOD_CANDIDATE], quotes=[GOOD_QUOTE],
    )
    run(pipeline, key="replay-payload")
    with pytest.raises(HotspotError) as info:
        pipeline.run(org_id=ORG, actor_id=ACTOR, trace_id="t",
                     idempotency_key="replay-payload", query="另一个话题")
    assert info.value.code == "IDEMPOTENCY_KEY_REUSED"


def test_blocked_run_is_retryable_under_the_same_key(tmp_path):
    pages = {
        "https://f.test/a": page("https://f.test/a", "Unrelated cooking recipe."),
        "https://f.test/q": page("https://f.test/q", "首席科学家说：这是范式转变。"),
    }
    pipeline, _ = build(
        tmp_path, pages=pages, candidates=[GOOD_CANDIDATE], quotes=[GOOD_QUOTE],
    )
    blocked = run(pipeline, key="retry-same")
    assert blocked["stage"] == "verify"
    assert pipeline.candidates._connection.execute(
        "SELECT COUNT(*) FROM hotspot_commands WHERE idempotency_key = 'pipeline:retry-same'",
    ).fetchone()[0] == 0

    # The operator fixes the source page, then retries under the SAME key.
    pipeline._fetcher = FakeFetcher({
        "https://f.test/a": page("https://f.test/a", "Model X 推理提升 30%"),
        "https://f.test/q": page("https://f.test/q", "首席科学家说：这是范式转变。"),
    })
    pipeline.candidates._fetcher = pipeline._fetcher
    pipeline.evidence._fetcher = pipeline._fetcher
    retried = run(pipeline, key="retry-same")
    assert retried["status"] == "complete"


def test_gather_blocked_run_is_retryable_under_the_same_key(tmp_path):
    pages = {
        "https://f.test/a": page("https://f.test/a", "Model X 推理提升 30%"),
        "https://f.test/q": page("https://f.test/q", "完全无关的页面。"),
    }
    pipeline, _ = build(
        tmp_path, pages=pages, candidates=[GOOD_CANDIDATE], quotes=[GOOD_QUOTE],
    )
    blocked = run(pipeline, key="retry-gather")
    assert blocked["stage"] == "gather"

    pipeline._fetcher = FakeFetcher(healthy_pages())
    pipeline.candidates._fetcher = pipeline._fetcher
    pipeline.evidence._fetcher = pipeline._fetcher
    retried = run(pipeline, key="retry-gather")
    assert retried["status"] == "complete"
    assert retried["candidate"]["id"] == blocked["candidate"]["id"]


def test_rerun_with_different_platforms_rebuilds_the_draft(tmp_path):
    pipeline, draft_calls = build(
        tmp_path, pages=healthy_pages(), candidates=[GOOD_CANDIDATE], quotes=[GOOD_QUOTE],
    )
    run(pipeline, key="platforms-a", platforms=["小红书"])
    result = run(pipeline, key="platforms-b", platforms=["抖音"])

    assert [call["platforms"] for call in draft_calls] == [["小红书"], ["抖音"]]
    assert result["draft"]["platforms"] == ["抖音"]
    assert [variant["platform"] for variant in result["draft"]["variants"]] == ["抖音"]


def test_same_platforms_reuse_the_draft_across_keys(tmp_path):
    pipeline, draft_calls = build(
        tmp_path, pages=healthy_pages(), candidates=[GOOD_CANDIDATE], quotes=[GOOD_QUOTE],
    )
    first = run(pipeline, key="platforms-same-a", platforms=["小红书", "抖音"])
    second = run(pipeline, key="platforms-same-b", platforms=["抖音", "小红书"])

    assert len(draft_calls) == 1
    assert second["draft"]["draft_id"] == first["draft"]["draft_id"]


def test_empty_platforms_are_rejected(tmp_path):
    pipeline, draft_calls = build(
        tmp_path, pages=healthy_pages(), candidates=[GOOD_CANDIDATE], quotes=[GOOD_QUOTE],
    )
    with pytest.raises(HotspotError) as info:
        run(pipeline, key="platforms-empty", platforms=[])
    assert info.value.code == "INVALID_HOTSPOT_COMMAND"
    assert draft_calls == []
    assert pipeline.search_calls == []


def test_draft_without_variants_is_an_error(tmp_path):
    pipeline, _ = build(
        tmp_path, pages=healthy_pages(), candidates=[GOOD_CANDIDATE], quotes=[GOOD_QUOTE],
    )
    pipeline._draft = lambda **_kwargs: {"draft_id": "draft-empty", "variants": []}
    with pytest.raises(HotspotError) as info:
        run(pipeline, key="draft-empty")
    assert info.value.code == "DRAFT_EMPTY"


def test_overlong_base_key_is_rejected_before_any_work(tmp_path):
    pipeline, draft_calls = build(
        tmp_path, pages=healthy_pages(), candidates=[GOOD_CANDIDATE], quotes=[GOOD_QUOTE],
    )
    with pytest.raises(HotspotError) as info:
        run(pipeline, key="k" * 151)
    assert info.value.code == "INVALID_HOTSPOT_COMMAND"
    assert pipeline.search_calls == []
    assert pipeline.quote_calls == []
    assert pipeline.candidates.list(org_id=ORG)["total"] == 0
    assert draft_calls == []


def test_long_base_key_retry_still_fits_the_command_key_limit(tmp_path):
    pages = {
        "https://f.test/a": page("https://f.test/a", "Unrelated cooking recipe."),
        "https://f.test/q": page("https://f.test/q", "首席科学家说：这是范式转变。"),
    }
    pipeline, _ = build(
        tmp_path, pages=pages, candidates=[GOOD_CANDIDATE], quotes=[GOOD_QUOTE],
    )
    key = "k" * 150
    assert run(pipeline, key=key)["stage"] == "verify"
    pipeline._fetcher = FakeFetcher(healthy_pages())
    pipeline.candidates._fetcher = pipeline._fetcher
    pipeline.evidence._fetcher = pipeline._fetcher
    assert run(pipeline, key=key)["status"] == "complete"
    longest = pipeline.candidates._connection.execute(
        "SELECT MAX(length(idempotency_key)) FROM hotspot_commands",
    ).fetchone()[0]
    assert longest <= 200


def test_stale_verified_candidate_is_not_reused(tmp_path):
    pipeline, _ = build(
        tmp_path, pages=healthy_pages(), candidates=[GOOD_CANDIDATE], quotes=[GOOD_QUOTE],
    )
    first = run(pipeline, key="stale-1")
    identity = first["candidate"]["id"]
    # Age the stored verification past the reuse window.
    row = pipeline.candidates._connection.execute(
        "SELECT payload FROM hotspot_candidates WHERE org_id = ? AND id = ?",
        (ORG, identity),
    ).fetchone()
    payload = json.loads(row["payload"])
    payload["verified_at"] = "2020-01-01T00:00:00.000000Z"
    pipeline.candidates._connection.execute(
        "UPDATE hotspot_candidates SET payload = ? WHERE org_id = ? AND id = ?",
        (json.dumps(payload, ensure_ascii=False, sort_keys=True), ORG, identity),
    )
    pipeline.candidates._connection.commit()
    with pytest.raises(HotspotError) as info:
        run(pipeline, key="stale-2")
    assert info.value.code == "CANDIDATE_NOT_REVERIFIABLE"


def test_promoted_candidate_reports_a_clear_error(tmp_path):
    pipeline, _ = build(
        tmp_path, pages=healthy_pages(), candidates=[GOOD_CANDIDATE], quotes=[GOOD_QUOTE],
    )
    first = run(pipeline, key="promoted-1")
    identity = first["candidate"]["id"]
    pipeline.candidates._connection.execute(
        "UPDATE hotspot_candidates SET status = 'promoted' WHERE org_id = ? AND id = ?",
        (ORG, identity),
    )
    pipeline.candidates._connection.commit()
    with pytest.raises(HotspotError) as info:
        run(pipeline, key="promoted-2")
    assert info.value.code == "CANDIDATE_NOT_REVERIFIABLE"
    assert "promoted" in str(info.value)


def test_run_ref_is_content_addressed(tmp_path):
    pipeline, _ = build(
        tmp_path, pages=healthy_pages(), candidates=[GOOD_CANDIDATE], quotes=[GOOD_QUOTE],
    )
    first = run(pipeline, key="ref-a")
    second = run(pipeline, key="ref-b")

    assert first["candidate"]["id"] == second["candidate"]["id"]
    assert first["run_ref"] == second["run_ref"]
    assert len(first["run_ref"]) == 64


def test_run_persists_draft(tmp_path):
    pipeline, _ = build(
        tmp_path, pages=healthy_pages(), candidates=[GOOD_CANDIDATE], quotes=[GOOD_QUOTE],
    )
    result = run(pipeline, key="run-6")
    hotspot_id = result["candidate"]["id"]

    stored = pipeline.candidates.latest_draft(org_id=ORG, hotspot_id=hotspot_id)
    assert stored["draft_id"] == result["draft"]["draft_id"]
    assert stored["variants"] == result["draft"]["variants"]
    assert pipeline.candidates.latest_draft(org_id=ORG, hotspot_id=hotspot_id) == stored


def test_run_scores_output_for_the_draft(tmp_path):
    pipeline, _ = build(
        tmp_path, pages=healthy_pages(), candidates=[GOOD_CANDIDATE], quotes=[GOOD_QUOTE],
    )
    result = run(pipeline, key="run-7")

    assert result["score"]["output"] is not None
    assert result["score"]["output"]["deliverable_ref"] == result["draft"]["draft_id"]
    assert result["score"]["output"]["kind"] == "output"


def test_run_emits_stage_events(tmp_path):
    pipeline, _ = build(
        tmp_path, pages=healthy_pages(), candidates=[GOOD_CANDIDATE], quotes=[GOOD_QUOTE],
    )
    result = run(pipeline, key="run-8")
    hotspot_id = result["candidate"]["id"]

    rows = pipeline.candidates._connection.execute(
        "SELECT event_type FROM hotspot_events WHERE org_id = ? AND hotspot_id = ?",
        (ORG, hotspot_id),
    ).fetchall()
    types = {row["event_type"] for row in rows}
    assert {
        "hotspot.discovered",
        "hotspot.verified",
        "hotspot.evidence_gathered",
        "hotspot.panel_completed",
        "hotspot.score_hotspot",
        "hotspot.score_output",
    } <= types
