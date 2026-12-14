import json
import sqlite3
import time

import pytest

from modules.hotspot.candidate import HotspotCandidateService
from modules.hotspot.domain import hash_json
from modules.hotspot.errors import HotspotError
from modules.hotspot.infrastructure import initialize
from modules.hotspot.scoring import HotspotScoreService

ORG = "00000000-0000-4000-8000-000000000001"
ACTOR = "00000000-0000-4000-8000-000000000002"
JUDGES = [
    {"judge_id": "j1", "model": "gpt-6.2-sol"},
    {"judge_id": "j2", "model": "claude-opus-5.5"},
    {"judge_id": "j3", "model": "gemini-4-carbon"},
]

HOTSPOT_VALUES = {
    "j1": {"novelty": 80, "impact": 70, "verifiability": 75, "timing_window": 90},
    "j2": {"novelty": 70, "impact": 60, "verifiability": 65, "timing_window": 80},
    "j3": {"novelty": 75, "impact": 65, "verifiability": 70, "timing_window": 85},
}
OUTPUT_VALUES = {
    "j1": {"accuracy": 80, "depth": 60, "readability": 85,
           "expert_citation_density": 50, "hook_strength": 70},
    "j2": {"accuracy": 70, "depth": 50, "readability": 75,
           "expert_citation_density": 40, "hook_strength": 60},
    "j3": {"accuracy": 75, "depth": 55, "readability": 80,
           "expert_citation_density": 45, "hook_strength": 65},
}


class FakeFetcher:
    def __call__(self, url):
        return {"url": url, "host": "f", "title": "t", "excerpt": "Model X 推理提升 30%",
                "content_hash": "d" * 64, "content_type": "text/html", "http_status": 200}


def setup_db(tmp_path):
    db = str(tmp_path / "hotspot.sqlite3")
    connection = sqlite3.connect(db)
    initialize(connection)
    connection.close()
    return db


def make_candidate(db, status="detected"):
    svc = HotspotCandidateService(db, fetcher=FakeFetcher())
    made = svc.discover(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="d",
        candidates=[{"title": "Model X 发布", "summary": "Model X 推理提升 30%",
                     "category": "new_model", "sources": [{"url": "https://f.test/a"}]}],
    )["candidates"][0]
    if status == "verified":
        svc.verify(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="v",
                   hotspot_id=made["id"])
    return made["id"]


def judge(values):
    calls = []

    def call(*, judge, prompt_messages, response_schema):
        calls.append(judge["judge_id"])
        return values[judge["judge_id"]]

    call.calls = calls
    return call


def judge_by_kind(hotspot_values, output_values):
    """One service scores both kinds, so route the stub on the prompt's kind."""
    def call(*, judge, prompt_messages, response_schema):
        kind = json.loads(prompt_messages[-1]["content"])["kind"]
        values = hotspot_values if kind == "hotspot" else output_values
        return values[judge["judge_id"]]
    return call


def score_hotspot(svc, hid, key="s"):
    return svc.score_hotspot(org_id=ORG, actor_id=ACTOR, trace_id="t",
                             idempotency_key=key, hotspot_id=hid)


def score_output(svc, hid, key="o", ref="draft-1", deliverable=None):
    return svc.score_output(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key=key,
        hotspot_id=hid, deliverable_ref=ref,
        deliverable=deliverable or {"title": "稿", "body": "正文", "platform": "小红书"},
    )


# -- aggregation -------------------------------------------------------------


def test_hotspot_score_uses_median_across_judges(tmp_path):
    db = setup_db(tmp_path)
    hid = make_candidate(db, status="verified")
    svc = HotspotScoreService(db, judge=judge(HOTSPOT_VALUES), judges=JUDGES)
    score = score_hotspot(svc, hid)["score"]
    assert score["kind"] == "hotspot"
    assert score["aggregate"]["novelty"] == 75.0   # median of 80, 70, 75
    assert score["aggregate"]["impact"] == 65.0    # median of 70, 60, 65
    assert score["scoring_version"] == "hotspot-score-v1"
    assert len(score["raw_scores"]) == 3
    assert {row["judge_id"] for row in score["raw_scores"]} == {"j1", "j2", "j3"}


def test_judge_may_return_provider_envelope(tmp_path):
    # The composition root projects provider bookkeeping away, but the domain
    # must also tolerate a judge port that returns the whole generate_structured
    # envelope: required dimensions are a subset of the response, not equality.
    db = setup_db(tmp_path)
    hid = make_candidate(db, status="verified")

    def envelope_judge(*, judge, prompt_messages, response_schema):
        return {
            **HOTSPOT_VALUES[judge["judge_id"]],
            "source": "model", "model_used": True, "request_id": "x",
        }

    svc = HotspotScoreService(db, judge=envelope_judge, judges=JUDGES)
    score = score_hotspot(svc, hid)["score"]
    assert score["aggregate"]["novelty"] == 75.0
    for row in score["raw_scores"]:
        assert set(row["per_dimension"]) == set(HOTSPOT_VALUES["j1"])


def test_median_is_not_mean_or_max(tmp_path):
    db = setup_db(tmp_path)
    hid = make_candidate(db, status="verified")
    # 0, 10, 100 pins median (10) against both mean (36.67) and max (100).
    values = {
        "j1": {name: 0 for name in HOTSPOT_VALUES["j1"]},
        "j2": {name: 10 for name in HOTSPOT_VALUES["j1"]},
        "j3": {name: 100 for name in HOTSPOT_VALUES["j1"]},
    }
    svc = HotspotScoreService(db, judge=judge(values), judges=JUDGES)
    aggregate = score_hotspot(svc, hid)["score"]["aggregate"]
    assert aggregate["novelty"] == 10.0
    assert aggregate["novelty"] != pytest.approx(36.67, abs=0.01)
    assert aggregate["novelty"] != 100.0


# -- gates and commands ------------------------------------------------------


def test_hotspot_score_requires_verified_candidate(tmp_path):
    db = setup_db(tmp_path)
    hid = make_candidate(db, status="detected")
    svc = HotspotScoreService(db, judge=judge(HOTSPOT_VALUES), judges=JUDGES)
    with pytest.raises(HotspotError) as info:
        score_hotspot(svc, hid)
    assert info.value.code == "PIPELINE_GATE_BLOCKED"


def test_output_score_requires_verified_candidate(tmp_path):
    db = setup_db(tmp_path)
    hid = make_candidate(db, status="detected")
    svc = HotspotScoreService(db, judge=judge(OUTPUT_VALUES), judges=JUDGES)
    with pytest.raises(HotspotError) as info:
        score_output(svc, hid)
    assert info.value.code == "PIPELINE_GATE_BLOCKED"


def test_output_score_requires_deliverable_ref(tmp_path):
    db = setup_db(tmp_path)
    hid = make_candidate(db, status="verified")
    svc = HotspotScoreService(db, judge=judge(OUTPUT_VALUES), judges=JUDGES)
    with pytest.raises(HotspotError) as info:
        score_output(svc, hid, ref="")
    assert info.value.code == "INVALID_HOTSPOT_COMMAND"


def test_output_score_aggregates_and_keeps_separate_kind(tmp_path):
    db = setup_db(tmp_path)
    hid = make_candidate(db, status="verified")
    svc = HotspotScoreService(
        db, judge=judge_by_kind(HOTSPOT_VALUES, OUTPUT_VALUES), judges=JUDGES,
    )
    score_hotspot(svc, hid, key="h")
    score = score_output(svc, hid, key="o")["score"]
    assert score["kind"] == "output"
    assert score["deliverable_ref"] == "draft-1"
    assert score["aggregate"]["readability"] == 80.0  # median of 85, 75, 80
    assert score["scoring_version"] == "output-score-v1"
    history = svc.history(org_id=ORG, hotspot_id=hid)
    assert {row["kind"] for row in history} == {"hotspot", "output"}
    assert len(history) == 2


def test_output_score_rejects_unknown_hotspot(tmp_path):
    db = setup_db(tmp_path)
    svc = HotspotScoreService(db, judge=judge(OUTPUT_VALUES), judges=JUDGES)
    with pytest.raises(HotspotError) as info:
        score_output(svc, "00000000-0000-4000-8000-0000000000ff")
    assert info.value.code == "HOTSPOT_NOT_FOUND"


# -- component validation ----------------------------------------------------


def test_score_rejects_out_of_range_and_missing_dimension(tmp_path):
    db = setup_db(tmp_path)
    hid = make_candidate(db, status="verified")
    out_of_range = {
        **HOTSPOT_VALUES,
        "j2": {"novelty": 70, "impact": 60, "verifiability": -1, "timing_window": 80},
    }
    svc = HotspotScoreService(db, judge=judge(out_of_range), judges=JUDGES)
    with pytest.raises(HotspotError) as info:
        score_hotspot(svc, hid, key="s1")
    assert info.value.code == "INVALID_SCORE_COMPONENT"

    missing = {
        **HOTSPOT_VALUES,
        "j3": {"novelty": 75, "impact": 65, "timing_window": 85},
    }
    svc = HotspotScoreService(db, judge=judge(missing), judges=JUDGES)
    with pytest.raises(HotspotError) as info:
        score_hotspot(svc, hid, key="s2")
    assert info.value.code == "INVALID_SCORE_COMPONENT"

    boolean = {
        **HOTSPOT_VALUES,
        "j1": {"novelty": True, "impact": 70, "verifiability": 75, "timing_window": 90},
    }
    svc = HotspotScoreService(db, judge=judge(boolean), judges=JUDGES)
    with pytest.raises(HotspotError) as info:
        score_hotspot(svc, hid, key="s3")
    assert info.value.code == "INVALID_SCORE_COMPONENT"


# -- idempotency and failures ------------------------------------------------


def test_output_score_digest_binds_platform(tmp_path):
    db = setup_db(tmp_path)
    hid = make_candidate(db, status="verified")
    svc = HotspotScoreService(db, judge=judge(OUTPUT_VALUES), judges=JUDGES)
    score_output(svc, hid, key="o", deliverable={
        "title": "稿", "body": "正文", "platform": "小红书",
    })
    with pytest.raises(HotspotError) as info:
        score_output(svc, hid, key="o", deliverable={
            "title": "稿", "body": "正文", "platform": "公众号",
        })
    assert info.value.code == "IDEMPOTENCY_KEY_REUSED"


@pytest.mark.parametrize("platform", [["小红书"], {"name": "小红书"}])
def test_output_score_rejects_non_string_platform(tmp_path, platform):
    db = setup_db(tmp_path)
    hid = make_candidate(db, status="verified")
    svc = HotspotScoreService(db, judge=judge(OUTPUT_VALUES), judges=JUDGES)
    with pytest.raises(HotspotError) as info:
        score_output(svc, hid, deliverable={
            "title": "稿", "body": "正文", "platform": platform,
        })
    assert info.value.code == "INVALID_HOTSPOT_COMMAND"


def test_score_is_idempotent(tmp_path):
    db = setup_db(tmp_path)
    hid = make_candidate(db, status="verified")
    model = judge(HOTSPOT_VALUES)
    svc = HotspotScoreService(db, judge=model, judges=JUDGES)
    first = score_hotspot(svc, hid, key="s")
    assert model.calls == ["j1", "j2", "j3"]
    again = score_hotspot(svc, hid, key="s")
    assert first == again
    assert model.calls == ["j1", "j2", "j3"]
    count = svc._connection.execute(
        "SELECT COUNT(*) FROM hotspot_scores WHERE org_id = ? AND hotspot_id = ?",
        (ORG, hid),
    ).fetchone()[0]
    assert count == 1


def _reject_mid_run(db, hid):
    """Reject the candidate from a second service while the judges run."""
    rejected = []

    def call(*, judge, prompt_messages, response_schema):
        if not rejected:
            HotspotCandidateService(db, fetcher=FakeFetcher()).reject(
                org_id=ORG, actor_id=ACTOR, trace_id="t",
                idempotency_key="r", hotspot_id=hid, reason="changed my mind",
            )
            rejected.append(True)
        kind = json.loads(prompt_messages[-1]["content"])["kind"]
        values = HOTSPOT_VALUES if kind == "hotspot" else OUTPUT_VALUES
        return values[judge["judge_id"]]

    call.rejected = rejected
    return call


def test_hotspot_score_revalidates_gate_inside_the_transaction(tmp_path):
    db = setup_db(tmp_path)
    hid = make_candidate(db, status="verified")
    model = _reject_mid_run(db, hid)
    svc = HotspotScoreService(db, judge=model, judges=JUDGES)
    with pytest.raises(HotspotError) as info:
        score_hotspot(svc, hid)
    assert info.value.code == "PIPELINE_GATE_BLOCKED"
    assert model.rejected == [True]
    assert svc.history(org_id=ORG, hotspot_id=hid) == []
    commands = svc._connection.execute(
        "SELECT COUNT(*) FROM hotspot_commands WHERE org_id = ? AND idempotency_key = 's'",
        (ORG,),
    ).fetchone()[0]
    assert commands == 0


def test_output_score_revalidates_gate_inside_the_transaction(tmp_path):
    db = setup_db(tmp_path)
    hid = make_candidate(db, status="verified")
    model = _reject_mid_run(db, hid)
    svc = HotspotScoreService(db, judge=model, judges=JUDGES)
    with pytest.raises(HotspotError) as info:
        score_output(svc, hid)
    assert info.value.code == "PIPELINE_GATE_BLOCKED"
    assert model.rejected == [True]
    assert svc.history(org_id=ORG, hotspot_id=hid) == []
    commands = svc._connection.execute(
        "SELECT COUNT(*) FROM hotspot_commands WHERE org_id = ? AND idempotency_key = 'o'",
        (ORG,),
    ).fetchone()[0]
    assert commands == 0


def test_judge_failure_writes_nothing(tmp_path):
    db = setup_db(tmp_path)
    hid = make_candidate(db, status="verified")

    def exploding(*, judge, prompt_messages, response_schema):
        raise RuntimeError("judge backend unavailable")

    svc = HotspotScoreService(db, judge=exploding, judges=JUDGES)
    with pytest.raises(RuntimeError):
        score_hotspot(svc, hid)
    assert svc.history(org_id=ORG, hotspot_id=hid) == []
    commands = svc._connection.execute(
        "SELECT COUNT(*) FROM hotspot_commands WHERE org_id = ? AND idempotency_key = 's'",
        (ORG,),
    ).fetchone()[0]
    assert commands == 0
    events = svc._connection.execute(
        "SELECT COUNT(*) FROM hotspot_events WHERE org_id = ? AND hotspot_id = ?",
        (ORG, hid),
    ).fetchone()[0]
    assert events == 2  # discover and verify only; the score never emitted


def test_score_rejects_duplicate_judge_ids(tmp_path):
    db = setup_db(tmp_path)
    with pytest.raises(HotspotError) as info:
        HotspotScoreService(
            db, judge=judge(HOTSPOT_VALUES),
            judges=[JUDGES[0], JUDGES[0], JUDGES[2]],
        )
    assert info.value.code == "SCORING_CONFIG_INVALID"


def test_scoring_config_requires_three_judges_and_two_models(tmp_path):
    db = setup_db(tmp_path)
    model = judge(HOTSPOT_VALUES)
    with pytest.raises(HotspotError) as info:
        HotspotScoreService(db, judge=model, judges=JUDGES[:2])
    assert info.value.code == "SCORING_CONFIG_INVALID"

    one_model = [
        {"judge_id": "j1", "model": "same-model"},
        {"judge_id": "j2", "model": "same-model"},
        {"judge_id": "j3", "model": "same-model"},
    ]
    with pytest.raises(HotspotError) as info:
        HotspotScoreService(db, judge=model, judges=one_model)
    assert info.value.code == "SCORING_CONFIG_INVALID"


# -- content-addressed snapshot hash ----------------------------------------


def test_snapshot_hash_is_content_addressed(tmp_path):
    db = setup_db(tmp_path)
    hid = make_candidate(db, status="verified")
    first = score_hotspot(
        HotspotScoreService(db, judge=judge(HOTSPOT_VALUES), judges=JUDGES), hid, key="s1",
    )["score"]
    second = score_hotspot(
        HotspotScoreService(db, judge=judge(HOTSPOT_VALUES), judges=JUDGES), hid, key="s2",
    )["score"]
    assert first["id"] != second["id"]
    assert first["snapshot_hash"] == second["snapshot_hash"]

    different = json.loads(json.dumps(HOTSPOT_VALUES))
    different["j3"]["timing_window"] = 50
    third = score_hotspot(
        HotspotScoreService(db, judge=judge(different), judges=JUDGES), hid, key="s3",
    )["score"]
    assert third["snapshot_hash"] != first["snapshot_hash"]

    stored = sqlite3.connect(db).execute(
        "SELECT payload, snapshot_hash FROM hotspot_scores WHERE id = ?", (first["id"],),
    ).fetchone()
    assert stored[1] == first["snapshot_hash"]
    payload = json.loads(stored[0])
    assert payload["snapshot_hash"] == stored[1]
    content = {
        key: value for key, value in payload.items()
        if key not in {"id", "org_id", "created_at", "snapshot_hash"}
    }
    assert hash_json(content) == stored[1]


# -- lock discipline ---------------------------------------------------------


def test_model_calls_happen_outside_the_transaction(tmp_path):
    db = setup_db(tmp_path)
    hid = make_candidate(db, status="verified")
    inserted = []

    def judge_with_concurrent_write(*, judge, prompt_messages, response_schema):
        if not inserted:
            # A second writer would block immediately if the service held
            # BEGIN IMMEDIATE across the model call.
            other = sqlite3.connect(db, timeout=0.5)
            try:
                other.execute(
                    "INSERT INTO hotspot_candidates (id, org_id, canonical_key, category, "
                    "status, payload, sources_json, version, created_at, updated_at) "
                    "VALUES (?, ?, 'concurrent', 'other', 'detected', '{}', '[]', 1, "
                    "'2026-12-14T00:00:00.000000Z', '2026-12-14T00:00:00.000000Z')",
                    ("00000000-0000-4000-8000-0000000000aa", ORG),
                )
                other.commit()
                inserted.append(True)
            finally:
                other.close()
        return HOTSPOT_VALUES[judge["judge_id"]]

    svc = HotspotScoreService(db, judge=judge_with_concurrent_write, judges=JUDGES)
    score_hotspot(svc, hid)
    assert inserted == [True]


# -- reads -------------------------------------------------------------------


def test_latest_unknown_hotspot_returns_empty_map(tmp_path):
    db = setup_db(tmp_path)
    svc = HotspotScoreService(db, judge=judge(HOTSPOT_VALUES), judges=JUDGES)
    assert svc.latest(
        org_id=ORG, hotspot_id="00000000-0000-4000-8000-0000000000ff",
    ) == {}


def test_latest_returns_newest_score_per_kind(tmp_path):
    db = setup_db(tmp_path)
    hid = make_candidate(db, status="verified")
    svc = HotspotScoreService(db, judge=judge(HOTSPOT_VALUES), judges=JUDGES)
    first = score_hotspot(svc, hid, key="h1")["score"]
    latest = svc.latest(org_id=ORG, hotspot_id=hid)
    assert set(latest) == {"hotspot"}
    assert latest["hotspot"]["id"] == first["id"]

    time.sleep(0.02)
    second = score_hotspot(svc, hid, key="h2")["score"]
    output_model = judge(OUTPUT_VALUES)
    svc_output = HotspotScoreService(db, judge=output_model, judges=JUDGES)
    produced = score_output(svc_output, hid, key="o1")["score"]
    latest = svc.latest(org_id=ORG, hotspot_id=hid)
    assert latest["output"]["id"] == produced["id"]
    # Newest hotspot score wins, independently of the output score.
    assert latest["hotspot"]["id"] == second["id"]
    assert latest["hotspot"]["id"] != first["id"]


def test_score_emits_full_event_envelope(tmp_path):
    db = setup_db(tmp_path)
    hid = make_candidate(db, status="verified")
    svc = HotspotScoreService(db, judge=judge(HOTSPOT_VALUES), judges=JUDGES)
    score = score_hotspot(svc, hid)["score"]
    envelope = json.loads(svc._connection.execute(
        "SELECT envelope FROM hotspot_events WHERE org_id = ? AND hotspot_id = ? "
        "AND event_type = 'hotspot.score_hotspot'",
        (ORG, hid),
    ).fetchone()[0])
    assert envelope["actor_type"] == "user"
    assert envelope["actor_id"] == ACTOR
    assert envelope["trace_id"] == "t"
    assert envelope["idempotency_key"] == "s"
    assert envelope["aggregate_id"] == hid
    assert envelope["payload_hash"] == hash_json(envelope["payload"])
    assert envelope["payload"]["score_id"] == score["id"]
    assert envelope["payload"]["aggregate"] == score["aggregate"]
