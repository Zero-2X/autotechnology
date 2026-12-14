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


def panel_model(values):
    def call(*, seat, prompt_messages, response_schema):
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


def judge_model(values):
    """One service scores both kinds; route on the kind embedded in the prompt."""
    def call(*, judge, prompt_messages, response_schema):
        kind = json.loads(prompt_messages[-1]["content"])["kind"]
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


def build(tmp_path, *, pages, candidates, quotes):
    db = str(tmp_path / "hotspot.sqlite3")
    connection = sqlite3.connect(db)
    initialize(connection)
    connection.close()
    fetcher = FakeFetcher(pages)
    draft_calls = []
    search = FakeSearch(candidates)
    quote_finder = FakeQuoteFinder(quotes)
    pipeline = HotspotPipeline(
        db,
        fetcher=fetcher,
        search=search,
        quote_finder=quote_finder,
        panel_model=panel_model(panel_values()),
        judge_model=judge_model(JUDGE_VALUES),
        draft=deliverable_port(draft_calls),
        seats=SEATS,
        judges=JUDGES,
    )
    pipeline.search_calls = search.calls
    pipeline.quote_calls = quote_finder.calls
    return pipeline, draft_calls


def run(pipeline, key="run-1"):
    return pipeline.run(org_id=ORG, actor_id=ACTOR, trace_id="t",
                        idempotency_key=key, query="AI 新模型")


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
    events = pipeline.candidates._connection.execute(
        "SELECT COUNT(*) FROM hotspot_events WHERE org_id = ?", (ORG,),
    ).fetchone()[0]
    assert events == 0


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
