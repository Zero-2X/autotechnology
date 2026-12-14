import json
import sqlite3
import time

import pytest

from modules.hotspot.candidate import HotspotCandidateService
from modules.hotspot.domain import hash_json
from modules.hotspot.errors import HotspotError
from modules.hotspot.evidence import ExpertEvidenceService
from modules.hotspot.infrastructure import initialize
from modules.hotspot.panel import ExpertPanelService

ORG = "00000000-0000-4000-8000-000000000001"
ACTOR = "00000000-0000-4000-8000-000000000002"
SEATS = [
    {"seat_id": "critic", "model": "gpt-6.2-sol", "persona": "风控挑刺"},
    {"seat_id": "architect", "model": "claude-opus-5.5", "persona": "架构审校"},
    {"seat_id": "contrarian", "model": "gemini-4-carbon", "persona": "独立反驳"},
    {"seat_id": "decider", "model": "gemini-4-neon", "persona": "唯一拍板"},
]
PAGES = {
    "https://fixture.test/a": {
        "url": "https://fixture.test/a", "host": "fixture.test", "title": "t",
        "excerpt": "Model X 推理提升 30%", "content_hash": "c" * 64,
        "content_type": "text/html", "http_status": 200,
    },
    "https://fixture.test/q": {
        "url": "https://fixture.test/q", "host": "fixture.test", "title": "t",
        "excerpt": "首席科学家说：这是范式转变。", "content_hash": "d" * 64,
        "content_type": "text/html", "http_status": 200,
    },
    "https://fixture.test/r": {
        "url": "https://fixture.test/r", "host": "fixture.test", "title": "t",
        "excerpt": "完全不同的页面内容。", "content_hash": "e" * 64,
        "content_type": "text/html", "http_status": 200,
    },
}
QUOTE = {
    "speaker": "Alice", "speaker_role": "首席科学家", "speaker_org": "OrgA",
    "claim_quote": "这是范式转变", "source_url": "https://fixture.test/q",
    "source_type": "interview", "published_at": "2026-12-10T00:00:00Z",
}


class FakeFetcher:
    def __init__(self, pages):
        self.pages = pages

    def __call__(self, url):
        value = self.pages.get(url)
        if isinstance(value, Exception):
            raise value
        return value


def wire(tmp_path, pages=None):
    db_path = str(tmp_path / "hotspot.sqlite3")
    initialize(sqlite3.connect(db_path))
    fetcher = FakeFetcher(dict(PAGES if pages is None else pages))
    return (
        HotspotCandidateService(db_path, fetcher=fetcher),
        ExpertEvidenceService(db_path, fetcher=fetcher),
        db_path,
    )


def discover(candidate, *, title="Model X 发布", summary="Model X 推理提升 30%",
             category="new_model"):
    return candidate.discover(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="d",
        candidates=[{"title": title, "summary": summary, "category": category,
                     "sources": [{"url": "https://fixture.test/a"}]}],
    )["candidates"][0]["id"]


def verified_candidate(candidate):
    hotspot_id = discover(candidate)
    candidate.verify(org_id=ORG, actor_id=ACTOR, trace_id="t",
                     idempotency_key="v", hotspot_id=hotspot_id)
    return hotspot_id


def verified_with_evidence(candidate, evidence):
    hotspot_id = verified_candidate(candidate)
    evidence.gather(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g",
                    hotspot_id=hotspot_id, quotes=[QUOTE])
    return hotspot_id


def good_values():
    return {
        "critic": {"verdict": "warn", "dimensions": {"novelty": 70, "impact": 65,
                                                     "verifiability": 80,
                                                     "timing_window": 60},
                   "rationale": "证据尚可", "dissent": "担心基准不可复现"},
        "architect": {"verdict": "pass", "dimensions": {"novelty": 75, "impact": 70,
                                                        "verifiability": 85,
                                                        "timing_window": 65},
                      "rationale": "结构清晰", "dissent": ""},
        "contrarian": {"verdict": "pass", "dimensions": {"novelty": 60, "impact": 55,
                                                         "verifiability": 70,
                                                         "timing_window": 50},
                       "rationale": "仍有炒作成分", "dissent": "缺少第三方复现"},
        "decider": {"verdict": "pass", "dimensions": {"novelty": 68, "impact": 63,
                                                      "verifiability": 78,
                                                      "timing_window": 58},
                    "rationale": "综合建议跟进",
                    "consensus": "值得写，但必须标注未独立复现",
                    "dissent": "基准数字需来源"},
    }


def model_returning(values):
    seen = []

    def call(*, seat, prompt_messages, response_schema):
        seen.append((seat["seat_id"], prompt_messages, response_schema))
        return values.get(seat["seat_id"])

    call.seen = seen
    return call


def run(svc, hotspot_id, key="p"):
    return svc.run(org_id=ORG, actor_id=ACTOR, trace_id="t",
                   idempotency_key=key, hotspot_id=hotspot_id)


# -- configuration -----------------------------------------------------------


def test_panel_config_requires_four_seats(tmp_path):
    _, _, db = wire(tmp_path)
    model = model_returning(good_values())
    with pytest.raises(HotspotError) as info:
        ExpertPanelService(db, model=model, seats=SEATS[:3])
    assert info.value.code == "PANEL_CONFIG_INVALID"
    with pytest.raises(HotspotError) as info:
        ExpertPanelService(db, model=model, seats=SEATS + [SEATS[0]])
    assert info.value.code == "PANEL_CONFIG_INVALID"


def test_panel_config_requires_exactly_one_decider(tmp_path):
    _, _, db = wire(tmp_path)
    duplicate = [dict(seat) for seat in SEATS]
    duplicate[1]["seat_id"] = "decider"
    with pytest.raises(HotspotError) as info:
        ExpertPanelService(db, model=model_returning(good_values()), seats=duplicate)
    assert info.value.code == "PANEL_CONFIG_INVALID"


def test_panel_config_rejects_duplicate_reviewer_seat_ids(tmp_path):
    _, _, db = wire(tmp_path)
    duplicate = [dict(seat) for seat in SEATS]
    duplicate[1]["seat_id"] = "critic"
    with pytest.raises(HotspotError) as info:
        ExpertPanelService(db, model=model_returning(good_values()), seats=duplicate)
    assert info.value.code == "PANEL_CONFIG_INVALID"


# -- gates -------------------------------------------------------------------


def test_panel_requires_verified_candidate(tmp_path):
    candidate, _, db = wire(tmp_path)
    hotspot_id = discover(candidate)
    svc = ExpertPanelService(db, model=model_returning(good_values()), seats=SEATS)
    with pytest.raises(HotspotError) as info:
        run(svc, hotspot_id)
    assert info.value.code == "PIPELINE_GATE_BLOCKED"


def test_panel_requires_verified_evidence(tmp_path):
    candidate, _, db = wire(tmp_path)
    hotspot_id = verified_candidate(candidate)
    svc = ExpertPanelService(db, model=model_returning(good_values()), seats=SEATS)
    with pytest.raises(HotspotError) as info:
        run(svc, hotspot_id)
    assert info.value.code == "PANEL_EVIDENCE_REQUIRED"


# -- quorum ------------------------------------------------------------------


def test_panel_missing_seat_verdict_is_quorum_failure(tmp_path):
    candidate, evidence, db = wire(tmp_path)
    hotspot_id = verified_with_evidence(candidate, evidence)
    values = good_values()
    values.pop("architect")
    svc = ExpertPanelService(db, model=model_returning(values), seats=SEATS)
    with pytest.raises(HotspotError) as info:
        run(svc, hotspot_id)
    assert info.value.code == "PANEL_QUORUM_MISSING"
    assert svc.latest(org_id=ORG, hotspot_id=hotspot_id) is None


def test_panel_empty_seat_mapping_is_quorum_failure(tmp_path):
    candidate, evidence, db = wire(tmp_path)
    hotspot_id = verified_with_evidence(candidate, evidence)
    values = good_values()
    values["architect"] = {}
    svc = ExpertPanelService(db, model=model_returning(values), seats=SEATS)
    with pytest.raises(HotspotError) as info:
        run(svc, hotspot_id)
    assert info.value.code == "PANEL_QUORUM_MISSING"
    assert svc.latest(org_id=ORG, hotspot_id=hotspot_id) is None


def test_panel_rejects_invalid_dimensions(tmp_path):
    candidate, evidence, db = wire(tmp_path)
    hotspot_id = verified_with_evidence(candidate, evidence)
    bad = good_values()
    bad["critic"]["dimensions"]["impact"] = 140
    svc = ExpertPanelService(db, model=model_returning(bad), seats=SEATS)
    with pytest.raises(HotspotError) as info:
        run(svc, hotspot_id)
    assert info.value.code == "INVALID_SCORE_COMPONENT"


def test_panel_rejects_missing_dimension(tmp_path):
    candidate, evidence, db = wire(tmp_path)
    hotspot_id = verified_with_evidence(candidate, evidence)
    bad = good_values()
    bad["contrarian"]["dimensions"].pop("timing_window")
    svc = ExpertPanelService(db, model=model_returning(bad), seats=SEATS)
    with pytest.raises(HotspotError) as info:
        run(svc, hotspot_id)
    assert info.value.code == "INVALID_SCORE_COMPONENT"


@pytest.mark.parametrize("bad_value", ["80", True])
def test_panel_rejects_non_numeric_dimensions(tmp_path, bad_value):
    candidate, evidence, db = wire(tmp_path)
    hotspot_id = verified_with_evidence(candidate, evidence)
    bad = good_values()
    bad["critic"]["dimensions"]["impact"] = bad_value
    svc = ExpertPanelService(db, model=model_returning(bad), seats=SEATS)
    with pytest.raises(HotspotError) as info:
        run(svc, hotspot_id)
    assert info.value.code == "INVALID_SCORE_COMPONENT"


def test_panel_rejects_unknown_verdict(tmp_path):
    candidate, evidence, db = wire(tmp_path)
    hotspot_id = verified_with_evidence(candidate, evidence)
    bad = good_values()
    bad["critic"]["verdict"] = "maybe"
    svc = ExpertPanelService(db, model=model_returning(bad), seats=SEATS)
    with pytest.raises(HotspotError) as info:
        run(svc, hotspot_id)
    assert info.value.code == "INVALID_PANEL_VERDICT"


# -- recorded panel ----------------------------------------------------------


def test_panel_records_seats_consensus_and_disclosure(tmp_path):
    candidate, evidence, db = wire(tmp_path)
    hotspot_id = verified_with_evidence(candidate, evidence)
    values = good_values()
    model = model_returning(values)
    svc = ExpertPanelService(db, model=model, seats=SEATS)
    result = run(svc, hotspot_id)
    panel = result["panel"]

    assert panel["model_disclosure"] == "ai_panel_not_human_experts"
    assert [seat["seat_id"] for seat in panel["seats"]] == [
        "critic", "architect", "contrarian", "decider",
    ]
    assert panel["consensus"] == values["decider"]["consensus"]
    assert panel["consensus"] != values["decider"]["rationale"]
    assert {"seat_id": "critic", "note": "担心基准不可复现"} in panel["dissent"]
    assert {"seat_id": "contrarian", "note": "缺少第三方复现"} in panel["dissent"]
    assert not any(item["seat_id"] == "decider" for item in panel["dissent"])
    assert panel["evidence_ids"] == [
        row["id"] for row in evidence.verified(org_id=ORG, hotspot_id=hotspot_id)
    ]
    assert len(panel["evidence_ids"]) == 1
    assert panel["decider_verdict"] == "pass"

    _, messages, _ = model.seen[0]
    joined = " ".join(message["content"] for message in messages)
    assert "这是范式转变" in joined
    assert "Alice" in joined

    stored = sqlite3.connect(db).execute(
        "SELECT payload, snapshot_hash FROM hotspot_panels "
        "WHERE org_id = ? AND hotspot_id = ?",
        (ORG, hotspot_id),
    ).fetchone()
    assert stored is not None
    assert json.loads(stored[0]) == panel
    snapshot_hash = result["snapshot_hash"]
    assert stored[1] == snapshot_hash
    assert panel["snapshot_hash"] == snapshot_hash
    assert len(snapshot_hash) == 64
    content = {
        key: value for key, value in panel.items()
        if key not in {"id", "org_id", "snapshot_hash", "created_at"}
    }
    assert hash_json(content) == snapshot_hash
    int(snapshot_hash, 16)


def test_panel_uses_only_verified_evidence(tmp_path):
    candidate, evidence, db = wire(tmp_path)
    hotspot_id = verified_candidate(candidate)
    evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g",
        hotspot_id=hotspot_id,
        quotes=[
            QUOTE,
            {"speaker": "Bob", "claim_quote": "从未说过的话",
             "source_url": "https://fixture.test/r", "source_type": "social"},
        ],
    )
    model = model_returning(good_values())
    svc = ExpertPanelService(db, model=model, seats=SEATS)
    panel = run(svc, hotspot_id)["panel"]

    assert len(panel["evidence_ids"]) == 1
    assert panel["evidence_ids"] == [
        row["id"] for row in evidence.verified(org_id=ORG, hotspot_id=hotspot_id)
    ]
    _, messages, _ = model.seen[0]
    joined = " ".join(message["content"] for message in messages)
    assert "这是范式转变" in joined
    assert "从未说过的话" not in joined
    assert "Bob" not in joined


# -- gate statuses -----------------------------------------------------------


def test_panel_runs_on_a_promoted_candidate(tmp_path):
    candidate, evidence, db = wire(tmp_path)
    hotspot_id = verified_with_evidence(candidate, evidence)
    connection = sqlite3.connect(db)
    connection.execute(
        "UPDATE hotspot_candidates SET status = 'promoted' WHERE org_id = ? AND id = ?",
        (ORG, hotspot_id),
    )
    connection.commit()
    connection.close()
    svc = ExpertPanelService(db, model=model_returning(good_values()), seats=SEATS)
    result = run(svc, hotspot_id)
    assert result["panel"]["decider_verdict"] == "pass"
    assert svc.latest(org_id=ORG, hotspot_id=hotspot_id) is not None


# -- idempotency -------------------------------------------------------------


def test_panel_replay_never_calls_the_model(tmp_path):
    candidate, evidence, db = wire(tmp_path)
    hotspot_id = verified_with_evidence(candidate, evidence)
    model = model_returning(good_values())
    svc = ExpertPanelService(db, model=model, seats=SEATS)
    run(svc, hotspot_id, key="p")
    model.seen.clear()
    replay = run(svc, hotspot_id, key="p")
    assert replay["panel"]["id"] is not None
    assert model.seen == []


def test_panel_run_is_idempotent(tmp_path):
    candidate, evidence, db = wire(tmp_path)
    hotspot_id = verified_with_evidence(candidate, evidence)
    model = model_returning(good_values())
    svc = ExpertPanelService(db, model=model, seats=SEATS)
    first = run(svc, hotspot_id, key="p")
    assert len(model.seen) == 4
    again = run(svc, hotspot_id, key="p")
    assert first == again
    assert len(model.seen) == 4
    rows = svc._connection.execute(
        "SELECT COUNT(*) FROM hotspot_panels WHERE org_id = ? AND hotspot_id = ?",
        (ORG, hotspot_id),
    ).fetchone()[0]
    assert rows == 1


# -- failures leave no row ---------------------------------------------------


def test_panel_model_failure_propagates_and_writes_nothing(tmp_path):
    candidate, evidence, db = wire(tmp_path)
    hotspot_id = verified_with_evidence(candidate, evidence)

    def exploding(*, seat, prompt_messages, response_schema):
        raise RuntimeError("model backend unavailable")

    svc = ExpertPanelService(db, model=exploding, seats=SEATS)
    with pytest.raises(RuntimeError):
        run(svc, hotspot_id)
    assert svc.latest(org_id=ORG, hotspot_id=hotspot_id) is None
    count = svc._connection.execute(
        "SELECT COUNT(*) FROM hotspot_panels WHERE org_id = ? AND hotspot_id = ?",
        (ORG, hotspot_id),
    ).fetchone()[0]
    assert count == 0
    commands = svc._connection.execute(
        "SELECT COUNT(*) FROM hotspot_commands WHERE org_id = ? AND idempotency_key = 'p'",
        (ORG,),
    ).fetchone()[0]
    assert commands == 0


def test_panel_revalidates_evidence_inside_the_transaction(tmp_path):
    candidate, evidence, db = wire(tmp_path)
    hotspot_id = verified_candidate(candidate)
    evidence.gather(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="g",
        hotspot_id=hotspot_id,
        quotes=[
            QUOTE,
            {"speaker": "Carol", "claim_quote": "完全不同的页面内容",
             "source_url": "https://fixture.test/r", "source_type": "interview"},
        ],
    )
    values = good_values()
    base = model_returning(values)

    def delete_one_evidence(*, seat, prompt_messages, response_schema):
        if not deleted:
            connection = sqlite3.connect(db)
            connection.execute(
                "DELETE FROM hotspot_evidence WHERE org_id = ? AND hotspot_id = ? "
                "AND id = ?",
                (ORG, hotspot_id, connection.execute(
                    "SELECT id FROM hotspot_evidence WHERE org_id = ? AND hotspot_id = ? "
                    "ORDER BY id LIMIT 1", (ORG, hotspot_id),
                ).fetchone()[0]),
            )
            connection.commit()
            connection.close()
            deleted.append(True)
        return base(seat=seat, prompt_messages=prompt_messages,
                    response_schema=response_schema)

    deleted = []
    svc = ExpertPanelService(db, model=delete_one_evidence, seats=SEATS)
    with pytest.raises(HotspotError) as info:
        run(svc, hotspot_id)
    assert info.value.code == "PANEL_EVIDENCE_CHANGED"
    assert svc.latest(org_id=ORG, hotspot_id=hotspot_id) is None
    assert len(deleted) == 1


# -- content-addressed snapshot hash ----------------------------------------


def test_panel_snapshot_hash_is_content_addressed(tmp_path):
    candidate, evidence, db = wire(tmp_path)
    hotspot_id = verified_with_evidence(candidate, evidence)
    first = run(
        ExpertPanelService(db, model=model_returning(good_values()), seats=SEATS),
        hotspot_id, key="p1",
    )
    second = run(
        ExpertPanelService(db, model=model_returning(good_values()), seats=SEATS),
        hotspot_id, key="p2",
    )
    assert first["panel"]["id"] != second["panel"]["id"]
    assert first["snapshot_hash"] == second["snapshot_hash"]


def test_panel_snapshot_hash_changes_with_the_judgement(tmp_path):
    candidate, evidence, db = wire(tmp_path)
    hotspot_id = verified_with_evidence(candidate, evidence)
    first = run(
        ExpertPanelService(db, model=model_returning(good_values()), seats=SEATS),
        hotspot_id, key="p1",
    )
    different = good_values()
    different["decider"]["verdict"] = "reject"
    second = run(
        ExpertPanelService(db, model=model_returning(different), seats=SEATS),
        hotspot_id, key="p2",
    )
    assert first["snapshot_hash"] != second["snapshot_hash"]


# -- event envelope ----------------------------------------------------------


def test_panel_event_has_full_envelope(tmp_path):
    candidate, evidence, db = wire(tmp_path)
    hotspot_id = verified_with_evidence(candidate, evidence)
    svc = ExpertPanelService(db, model=model_returning(good_values()), seats=SEATS)
    result = run(svc, hotspot_id)

    envelope = json.loads(svc._connection.execute(
        "SELECT envelope FROM hotspot_events WHERE org_id = ? AND hotspot_id = ? "
        "AND event_type = 'hotspot.panel_completed'",
        (ORG, hotspot_id),
    ).fetchone()[0])
    assert envelope["actor_type"] == "user"
    assert envelope["actor_id"] == ACTOR
    assert envelope["idempotency_key"] == "p"
    assert envelope["trace_id"] == "t"
    assert envelope["aggregate_id"] == hotspot_id
    assert envelope["payload_hash"] == hash_json(envelope["payload"])
    assert envelope["payload"]["panel_id"] == result["panel"]["id"]
    assert envelope["payload"]["decider_verdict"] == "pass"
    assert envelope["payload"]["evidence_count"] == 1


# -- reads -------------------------------------------------------------------


def test_panel_latest_returns_newest(tmp_path):
    candidate, evidence, db = wire(tmp_path)
    hotspot_id = verified_with_evidence(candidate, evidence)
    svc = ExpertPanelService(db, model=model_returning(good_values()), seats=SEATS)
    first = run(svc, hotspot_id, key="p1")
    time.sleep(0.02)
    second = run(svc, hotspot_id, key="p2")

    latest = svc.latest(org_id=ORG, hotspot_id=hotspot_id)
    assert latest["id"] == second["panel"]["id"]
    assert latest["id"] != first["panel"]["id"]
    assert latest["snapshot_hash"] == second["snapshot_hash"]
    assert latest["model_disclosure"] == "ai_panel_not_human_experts"
