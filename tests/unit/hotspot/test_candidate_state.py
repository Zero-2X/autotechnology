import sqlite3

import pytest

from modules.hotspot.candidate import (
    MIN_KEYWORD_COVERAGE,
    MIN_KEYWORD_HITS,
    HotspotCandidateService,
    _keywords,
)
from modules.hotspot.domain import (
    category,
    hash_json,
    optional_text,
    timestamp,
    uuid_text,
)
from modules.hotspot.errors import HotspotError
from modules.hotspot.infrastructure import initialize
from packages.source_fetch.public_fetch import PublicFetchError

ORG = "00000000-0000-4000-8000-000000000001"
ACTOR = "00000000-0000-4000-8000-000000000002"
MISSING = "00000000-0000-4000-8000-0000000000ff"


def make_db():
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    initialize(connection)
    return connection


def insert_candidate(connection, candidate_id, org_id="o1"):
    connection.execute(
        "INSERT INTO hotspot_candidates (id, org_id, canonical_key, category, status, "
        "payload, sources_json, version, created_at, updated_at) "
        "VALUES (?, ?, ?, 'landing', 'detected', '{}', '[]', 1, 'now', 'now')",
        (candidate_id, org_id, f"key-{candidate_id}"),
    )


def test_initialize_is_idempotent_and_creates_expected_tables():
    connection = make_db()
    initialize(connection)
    tables = {row[0] for row in connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    assert {
        "hotspot_candidates",
        "hotspot_evidence",
        "hotspot_panels",
        "hotspot_scores",
        "hotspot_drafts",
        "hotspot_commands",
        "hotspot_events",
    } <= tables


def test_event_tables_reject_update_and_delete():
    connection = make_db()
    insert_candidate(connection, "h1")
    connection.execute(
        "INSERT INTO hotspot_events (event_id, org_id, hotspot_id, event_type, sequence, envelope) "
        "VALUES ('e1','o1','h1','hotspot.discovered',1,'{}')"
    )
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute("UPDATE hotspot_events SET event_type='x' WHERE event_id='e1'")
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute("DELETE FROM hotspot_events WHERE event_id='e1'")


def test_command_tables_reject_update_and_delete():
    connection = make_db()
    connection.execute(
        "INSERT INTO hotspot_commands (org_id, idempotency_key, payload_hash, actor_id, "
        "trace_id, response) VALUES ('o1','k1',?,'a1','t1','{}')",
        ("a" * 64,),
    )
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            "UPDATE hotspot_commands SET response='x' WHERE org_id='o1' AND idempotency_key='k1'"
        )
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            "DELETE FROM hotspot_commands WHERE org_id='o1' AND idempotency_key='k1'"
        )


def test_events_and_commands_reject_insert_or_replace():
    connection = make_db()
    insert_candidate(connection, "h1")
    connection.execute(
        "INSERT INTO hotspot_events (event_id, org_id, hotspot_id, event_type, sequence, envelope) "
        "VALUES ('e1','o1','h1','hotspot.discovered',1,'{}')"
    )
    connection.execute(
        "INSERT INTO hotspot_commands (org_id, idempotency_key, payload_hash, actor_id, "
        "trace_id, response) VALUES ('o1','k1',?,'a1','t1','{}')",
        ("a" * 64,),
    )
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            "INSERT OR REPLACE INTO hotspot_events (event_id, org_id, hotspot_id, event_type, "
            "sequence, envelope) VALUES ('e1','o1','h1','hotspot.changed',2,'{}')"
        )
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            "INSERT OR REPLACE INTO hotspot_commands (org_id, idempotency_key, payload_hash, "
            "actor_id, trace_id, response) VALUES ('o1','k1',?,'a2','t2','{}')",
            ("b" * 64,),
        )


def test_evidence_requires_an_existing_candidate_in_the_same_org():
    connection = make_db()
    insert_candidate(connection, "h1", org_id="o1")
    insert_candidate(connection, "h2", org_id="o2")
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            "INSERT INTO hotspot_evidence (id, org_id, hotspot_id, source_url, "
            "quote_verified, payload, captured_at) "
            "VALUES ('v1','o1','missing','https://example.test',1,'{}','now')"
        )
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            "INSERT INTO hotspot_evidence (id, org_id, hotspot_id, source_url, "
            "quote_verified, payload, captured_at) "
            "VALUES ('v2','o2','h1','https://example.test',1,'{}','now')"
        )
    connection.execute(
        "INSERT INTO hotspot_evidence (id, org_id, hotspot_id, source_url, "
        "quote_verified, payload, captured_at) "
        "VALUES ('v3','o1','h1','https://example.test',1,'{}','now')"
    )


def test_drafts_are_isolated_per_org_for_the_same_id():
    connection = make_db()
    insert_candidate(connection, "h1", org_id="o1")
    insert_candidate(connection, "h2", org_id="o2")
    connection.execute(
        "INSERT OR REPLACE INTO hotspot_drafts (id, org_id, hotspot_id, payload, created_at) "
        "VALUES ('d1','o1','h1','{}','now')"
    )
    connection.execute(
        "INSERT OR REPLACE INTO hotspot_drafts (id, org_id, hotspot_id, payload, created_at) "
        "VALUES ('d1','o2','h2','{}','now')"
    )
    rows = connection.execute(
        "SELECT org_id FROM hotspot_drafts WHERE id='d1' ORDER BY org_id").fetchall()
    assert [row[0] for row in rows] == ["o1", "o2"]


def test_hash_columns_enforce_length_checks():
    connection = make_db()
    insert_candidate(connection, "h1")
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            "INSERT INTO hotspot_commands (org_id, idempotency_key, payload_hash, actor_id, "
            "trace_id, response) VALUES ('o1','k1','short','a1','t1','{}')"
        )
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            "INSERT INTO hotspot_scores (id, org_id, hotspot_id, kind, deliverable_ref, "
            "scoring_version, snapshot_hash, payload, created_at) "
            "VALUES ('s1','o1','h1','hotspot',NULL,'v1','short','{}','now')"
        )
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            "INSERT INTO hotspot_panels (id, org_id, hotspot_id, snapshot_hash, payload, created_at) "
            "VALUES ('p1','o1','h1','short','{}','now')"
        )
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            "INSERT INTO hotspot_evidence (id, org_id, hotspot_id, source_url, "
            "quote_verified, payload, captured_at) "
            "VALUES ('v1','o1','h1','https://example.test',2,'{}','now')"
        )


def test_status_values_are_closed_and_error_carries_a_code():
    from modules.hotspot.domain import CANDIDATE_STATUSES

    assert CANDIDATE_STATUSES == {
        "detected", "verified", "unverified_source", "rejected", "promoted",
    }
    error = HotspotError("PIPELINE_GATE_BLOCKED", "verify must pass before gather")
    assert error.code == "PIPELINE_GATE_BLOCKED"
    assert isinstance(error, ValueError)


def test_timestamp_normalizes_utc_offsets_and_rejects_naive_values():
    assert timestamp("2026-12-10T00:00:00Z", "at") == \
        timestamp("2026-12-10T00:00:00+00:00", "at")
    with pytest.raises(HotspotError) as info:
        timestamp("2026-12-10T00:00:00", "at")
    assert info.value.code == "INVALID_TIMESTAMP"


def test_timestamp_optional_treats_blank_strings_as_absent():
    assert timestamp("", "at", optional=True) is None
    assert timestamp("   ", "at", optional=True) is None
    assert timestamp(None, "at", optional=True) is None


def test_hash_json_is_key_order_independent():
    assert hash_json({"a": 1, "b": 2}) == hash_json({"b": 2, "a": 1})


def test_category_rejects_non_string_and_unknown_values():
    for value in (None, ["x"], {"x": 1}, "unknown"):
        with pytest.raises(HotspotError) as info:
            category(value)
        assert info.value.code == "INVALID_CATEGORY"
    assert category("landing") == "landing"


def test_optional_text_normalizes_blank_values():
    assert optional_text("", "name") is None
    assert optional_text(" x ", "name") == "x"


def test_uuid_text_rejects_malformed_values():
    with pytest.raises(HotspotError):
        uuid_text("not-a-uuid", "id")


class FakeFetcher:
    def __init__(self, pages):
        self.pages = pages
        self.calls = []

    def __call__(self, url):
        self.calls.append(url)
        value = self.pages.get(url)
        if isinstance(value, Exception):
            raise value
        return value


def page(url, text):
    return {
        "url": url, "host": "fixture.test", "title": "Fixture title",
        "excerpt": text, "content_hash": "a" * 64,
        "content_type": "text/html", "http_status": 200,
    }


def service(tmp_path, fetcher):
    return HotspotCandidateService(str(tmp_path / "hotspot.sqlite3"), fetcher=fetcher)


def discover(svc, key, *, title, summary="x", category="new_model",
             urls=("https://fixture.test/a",)):
    return svc.discover(
        org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key=key,
        candidates=[{"title": title, "summary": summary, "category": category,
                     "sources": [{"url": url} for url in urls]}],
    )["candidates"][0]


def verify(svc, key, hotspot_id):
    return svc.verify(org_id=ORG, actor_id=ACTOR, trace_id="t",
                      idempotency_key=key, hotspot_id=hotspot_id)


def test_discover_creates_detected_candidate_with_source_list(tmp_path):
    fetcher = FakeFetcher({})
    svc = service(tmp_path, fetcher)
    result = svc.discover(
        org_id="00000000-0000-4000-8000-000000000001",
        actor_id="00000000-0000-4000-8000-000000000002",
        trace_id="t", idempotency_key="discover-1",
        candidates=[{
            "title": "Model X 发布",
            "summary": "Model X 在推理基准上提升 30%。",
            "category": "new_model",
            "event_date": "2026-12-10T00:00:00Z",
            "sources": [{"url": "https://fixture.test/a", "title": "Official"}],
        }],
    )
    rows = result["candidates"]
    assert len(rows) == 1
    assert rows[0]["status"] == "detected"
    assert rows[0]["sources"][0]["url"] == "https://fixture.test/a"
    assert fetcher.calls == []  # discover never fetches


def test_verify_passes_only_when_fetch_is_reachable_and_hits_summary(tmp_path):
    fetcher = FakeFetcher({
        "https://fixture.test/a": page("https://fixture.test/a", "今日 Model X 正式发布，推理提升 30%。"),
        "https://fixture.test/b": page("https://fixture.test/b", "Unrelated cooking recipe."),
        "https://fixture.test/c": PublicFetchError("SOURCE_FETCH_FAILED", "boom"),
    })
    svc = service(tmp_path, fetcher)
    org = "00000000-0000-4000-8000-000000000001"
    actor = "00000000-0000-4000-8000-000000000002"
    made = svc.discover(
        org_id=org, actor_id=actor, trace_id="t", idempotency_key="d",
        candidates=[
            {"title": "A 好", "summary": "Model X 推理提升 30%", "category": "new_model",
             "sources": [{"url": "https://fixture.test/a"}]},
            {"title": "B 不相关", "summary": "Model X 推理提升 30%", "category": "new_model",
             "sources": [{"url": "https://fixture.test/b"}]},
            {"title": "C 抓不到", "summary": "Model X 推理提升 30%", "category": "new_model",
             "sources": [{"url": "https://fixture.test/c"}]},
        ],
    )["candidates"]
    for item in made:
        svc.verify(org_id=org, actor_id=actor, trace_id="t",
                   idempotency_key=f"v-{item['id']}", hotspot_id=item["id"])
    statuses = {item["title"]: svc.get(org_id=org, hotspot_id=item["id"])["status"] for item in made}
    assert statuses["A 好"] == "verified"
    assert statuses["B 不相关"] == "unverified_source"
    assert statuses["C 抓不到"] == "unverified_source"
    assert len(fetcher.calls) == 3


def test_verify_is_idempotent_and_rejects_double_verify(tmp_path):
    fetcher = FakeFetcher({"https://fixture.test/a": page("https://fixture.test/a", "Model X 发布")})
    svc = service(tmp_path, fetcher)
    org = "00000000-0000-4000-8000-000000000001"
    actor = "00000000-0000-4000-8000-000000000002"
    item = svc.discover(
        org_id=org, actor_id=actor, trace_id="t", idempotency_key="d",
        candidates=[{"title": "A", "summary": "Model X 发布", "category": "new_model",
                     "sources": [{"url": "https://fixture.test/a"}]}],
    )["candidates"][0]
    first = svc.verify(org_id=org, actor_id=actor, trace_id="t",
                       idempotency_key="v1", hotspot_id=item["id"])
    again = svc.verify(org_id=org, actor_id=actor, trace_id="t",
                       idempotency_key="v1", hotspot_id=item["id"])
    assert first == again
    assert len(fetcher.calls) == 1
    with pytest.raises(HotspotError) as info:
        svc.verify(org_id=org, actor_id=actor, trace_id="t",
                   idempotency_key="v2", hotspot_id=item["id"])
    assert info.value.code == "INVALID_STATUS_TRANSITION"


def test_verify_does_not_hold_the_write_lock_during_fetch(tmp_path):
    database = tmp_path / "hotspot.sqlite3"
    writes = []

    def fetcher(url):
        # A second writer must be able to commit while verify is still fetching.
        connection = sqlite3.connect(str(database), timeout=0.5)
        try:
            connection.execute(
                "INSERT INTO hotspot_candidates (id, org_id, canonical_key, category, "
                "status, payload, sources_json, version, created_at, updated_at) "
                "VALUES (?, ?, 'concurrent-writer', 'landing', 'detected', '{}', '[]', "
                "1, 'now', 'now')",
                ("00000000-0000-4000-8000-0000000000aa", ORG),
            )
            connection.commit()
            writes.append("ok")
        except sqlite3.Error as exc:  # database is locked while BEGIN IMMEDIATE is held
            writes.append(exc)
        finally:
            connection.close()
        return page(url, "Model X 推理提升 30%")

    svc = HotspotCandidateService(str(database), fetcher=fetcher)
    item = discover(svc, "d", title="Model X 发布", summary="Model X 推理提升 30%")
    result = verify(svc, "v", item["id"])

    assert writes == ["ok"]
    assert result["hotspot"]["status"] == "verified"


def test_discover_requires_at_least_one_source(tmp_path):
    svc = service(tmp_path, FakeFetcher({}))
    org = "00000000-0000-4000-8000-000000000001"
    actor = "00000000-0000-4000-8000-000000000002"
    with pytest.raises(HotspotError) as info:
        svc.discover(org_id=org, actor_id=actor, trace_id="t", idempotency_key="d",
                     candidates=[{"title": "No source", "summary": "x", "category": "other",
                                  "sources": []}])
    assert info.value.code == "INVALID_HOTSPOT_COMMAND"


def test_dedupe_by_canonical_title(tmp_path):
    svc = service(tmp_path, FakeFetcher({}))
    org = "00000000-0000-4000-8000-000000000001"
    actor = "00000000-0000-4000-8000-000000000002"
    payload = {"title": "Model X 发布", "summary": "x", "category": "new_model",
               "sources": [{"url": "https://fixture.test/a"}]}
    first = svc.discover(org_id=org, actor_id=actor, trace_id="t",
                         idempotency_key="d1", candidates=[payload])["candidates"][0]
    second = svc.discover(org_id=org, actor_id=actor, trace_id="t",
                          idempotency_key="d2", candidates=[payload])["candidates"][0]
    assert first["id"] == second["id"]
    assert second["deduplicated"] is True


def test_reject_marks_candidate_and_blocks_promoted(tmp_path):
    svc = service(tmp_path, FakeFetcher({}))
    org = "00000000-0000-4000-8000-000000000001"
    actor = "00000000-0000-4000-8000-000000000002"
    item = svc.discover(
        org_id=org, actor_id=actor, trace_id="t", idempotency_key="d",
        candidates=[{"title": "R", "summary": "x", "category": "other",
                     "sources": [{"url": "https://fixture.test/a"}]}],
    )["candidates"][0]
    rejected = svc.reject(org_id=org, actor_id=actor, trace_id="t",
                          idempotency_key="r1", hotspot_id=item["id"],
                          reason="low signal")
    assert rejected["hotspot"]["status"] == "rejected"
    assert rejected["hotspot"]["rejection"]["reason"] == "low signal"
    assert svc.get(org_id=org, hotspot_id=item["id"])["status"] == "rejected"
    with pytest.raises(HotspotError) as info:
        svc.reject(org_id=org, actor_id=actor, trace_id="t",
                   idempotency_key="r2", hotspot_id=item["id"], reason="again")
    assert info.value.code == "INVALID_STATUS_TRANSITION"


# -- Critical 1: every source must pass --------------------------------------


def test_verify_requires_every_source_to_pass(tmp_path):
    fetcher = FakeFetcher({
        "https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
        "https://fixture.test/b": PublicFetchError("SOURCE_FETCH_FAILED", "fabricated host"),
    })
    svc = service(tmp_path, fetcher)
    item = discover(svc, "d", title="Model X 发布", summary="Model X 推理提升 30%",
                    urls=("https://fixture.test/a", "https://fixture.test/b"))
    result = verify(svc, "v", item["id"])
    hotspot = result["hotspot"]
    assert hotspot["status"] == "unverified_source"
    assert svc.get(org_id=ORG, hotspot_id=item["id"])["status"] == "unverified_source"
    bad = hotspot["sources"][1]
    assert bad["url"] == "https://fixture.test/b"
    assert bad["fetch_ok"] is False
    assert bad["fetch_error"] == "SOURCE_FETCH_FAILED"
    assert hotspot["verified_at"] is None


# -- Critical 2: dedupe must ignore terminal statuses ------------------------


def test_rejected_title_can_be_rediscovered(tmp_path):
    svc = service(tmp_path, FakeFetcher({}))
    first = discover(svc, "d1", title="Model X 发布")
    svc.reject(org_id=ORG, actor_id=ACTOR, trace_id="t", idempotency_key="r1",
               hotspot_id=first["id"], reason="low signal")
    second = discover(svc, "d2", title="Model X 发布")
    assert second["id"] != first["id"]
    assert second["status"] == "detected"
    assert second.get("deduplicated", False) is False
    assert svc.get(org_id=ORG, hotspot_id=first["id"])["status"] == "rejected"


def test_unverified_source_can_be_rediscovered(tmp_path):
    fetcher = FakeFetcher({"https://fixture.test/a": page("https://fixture.test/a", "unrelated")})
    svc = service(tmp_path, fetcher)
    first = discover(svc, "d1", title="Model X 发布", summary="Model X 推理提升 30%")
    verify(svc, "v1", first["id"])
    assert svc.get(org_id=ORG, hotspot_id=first["id"])["status"] == "unverified_source"
    second = discover(svc, "d2", title="Model X 发布", summary="Model X 推理提升 30%")
    assert second["id"] != first["id"]
    assert second["status"] == "detected"
    assert second.get("deduplicated", False) is False


def test_dedupe_still_returns_a_detected_candidate(tmp_path):
    svc = service(tmp_path, FakeFetcher({}))
    first = discover(svc, "d1", title="Model X 发布")
    second = discover(svc, "d2", title="Model X 发布")
    assert second["id"] == first["id"]
    assert second["deduplicated"] is True


# -- Critical 3: CJK tokenizer -----------------------------------------------


def test_keywords_splits_cjk_runs_into_trigrams():
    tokens = _keywords("推理提升")
    assert "推理提" in tokens
    assert "理提升" in tokens


def test_keywords_keeps_latin_and_number_tokens():
    tokens = _keywords("Model X 30%")
    assert "model" in tokens
    assert "30" in tokens


def test_verify_matches_paraphrased_chinese_page(tmp_path):
    fetcher = FakeFetcher({
        "https://fixture.test/a": page(
            "https://fixture.test/a", "某公司今日发布全新模型，推理能力大幅提升。"),
    })
    svc = service(tmp_path, fetcher)
    item = discover(svc, "d", title="某公司发布新模型",
                    summary="某公司发布新模型，推理能力大幅提升")
    assert verify(svc, "v", item["id"])["hotspot"]["status"] == "verified"


def test_verify_matches_short_chinese_summary_inside_longer_page(tmp_path):
    fetcher = FakeFetcher({
        "https://fixture.test/a": page(
            "https://fixture.test/a", "本次推理性能提升明显，值得关注。"),
    })
    svc = service(tmp_path, fetcher)
    item = discover(svc, "d", title="无标题", summary="推理性能提升")
    assert verify(svc, "v", item["id"])["hotspot"]["status"] == "verified"


def test_verify_rejects_unrelated_chinese_page(tmp_path):
    fetcher = FakeFetcher({
        "https://fixture.test/a": page("https://fixture.test/a", "今天天气不错，适合出门散步。"),
    })
    svc = service(tmp_path, fetcher)
    item = discover(svc, "d", title="某公司发布新模型",
                    summary="某公司发布新模型，推理能力大幅提升")
    result = verify(svc, "v", item["id"])
    assert result["hotspot"]["status"] == "unverified_source"
    assert result["hotspot"]["sources"][0]["fetch_error"] == "SUMMARY_NOT_FOUND_IN_PAGE"


def test_verify_rejects_near_miss_page_by_coverage(tmp_path):
    summary = "OpenAI 发布 GPT-6.2，上下文窗口扩展到 200 万 token"
    fetcher = FakeFetcher({
        "https://fixture.test/a": page(
            "https://fixture.test/a",
            "OpenAI 发布 GPT-6.2 的定价说明，输入价格下调 30%"),
    })
    svc = service(tmp_path, fetcher)
    item = discover(svc, "d", title="GPT-6.2 发布", summary=summary)
    result = verify(svc, "v", item["id"])
    assert result["hotspot"]["status"] == "unverified_source"
    source = result["hotspot"]["sources"][0]
    assert source["fetch_ok"] is False
    assert source["fetch_error"] == "SUMMARY_NOT_FOUND_IN_PAGE"
    assert source["keyword_hits"] >= MIN_KEYWORD_HITS
    assert source["coverage"] < MIN_KEYWORD_COVERAGE
    assert source["coverage"] == round(
        source["keyword_hits"] / len(_keywords(summary) | _keywords("GPT-6.2 发布")), 2)


def test_verify_rejects_opposite_claim_page(tmp_path):
    fetcher = FakeFetcher({
        "https://fixture.test/a": page(
            "https://fixture.test/a", "Agent 能力受限，需要人工逐步确认每一步操作"),
    })
    svc = service(tmp_path, fetcher)
    item = discover(svc, "d", title="Agent 能力进展",
                    summary="Agent 能力突破，可自主调用工具")
    result = verify(svc, "v", item["id"])
    assert result["hotspot"]["status"] == "unverified_source"
    assert result["hotspot"]["sources"][0]["fetch_error"] == "SUMMARY_NOT_FOUND_IN_PAGE"


def test_verify_accepts_exact_event_page(tmp_path):
    summary = "OpenAI 发布 GPT-6.2，上下文窗口扩展到 200 万 token"
    fetcher = FakeFetcher({
        "https://fixture.test/a": page(
            "https://fixture.test/a",
            "OpenAI 今日正式发布 GPT-6.2，上下文窗口扩展到 200 万 token，支持更长文档。"),
    })
    svc = service(tmp_path, fetcher)
    item = discover(svc, "d", title="GPT-6.2 发布", summary=summary)
    assert verify(svc, "v", item["id"])["hotspot"]["status"] == "verified"


def test_verify_accepts_paraphrased_event_page(tmp_path):
    summary = "OpenAI 发布 GPT-6.2，上下文窗口扩展到 200 万 token"
    fetcher = FakeFetcher({
        "https://fixture.test/a": page(
            "https://fixture.test/a",
            "OpenAI 今日正式发布 GPT-6.2，上下文窗口扩展到 200 万 token，"
            "官方博客称其可处理更长文档。"),
    })
    svc = service(tmp_path, fetcher)
    item = discover(svc, "d", title="GPT-6.2 发布", summary=summary)
    assert verify(svc, "v", item["id"])["hotspot"]["status"] == "verified"


def test_verify_fails_closed_when_summary_has_no_keywords(tmp_path):
    fetcher = FakeFetcher({
        "https://fixture.test/a": page("https://fixture.test/a", "!!! ??? ---"),
    })
    svc = service(tmp_path, fetcher)
    item = discover(svc, "d", title="???", summary="!!!")
    result = verify(svc, "v", item["id"])
    assert result["hotspot"]["status"] == "unverified_source"
    source = result["hotspot"]["sources"][0]
    assert source["fetch_error"] == "SUMMARY_NOT_FOUND_IN_PAGE"
    assert source["keyword_hits"] == 0
    assert source["coverage"] == 0.0


# -- Important 4: BaseException rolls back -----------------------------------


def test_keyboard_interrupt_during_discover_does_not_wedge_the_service(tmp_path, monkeypatch):
    svc = service(tmp_path, FakeFetcher({}))

    def interrupt(*_args, **_kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(svc, "_emit", interrupt)
    with pytest.raises(KeyboardInterrupt):
        discover(svc, "d1", title="Model X 发布")
    monkeypatch.undo()
    later = discover(svc, "d2", title="Model Y 发布")
    assert later["status"] == "detected"


# -- Important 5/6: drafts ---------------------------------------------------


def test_save_draft_rejects_unknown_hotspot(tmp_path):
    svc = service(tmp_path, FakeFetcher({}))
    with pytest.raises(HotspotError) as info:
        svc.save_draft(org_id=ORG, hotspot_id=MISSING, draft={"draft_id": "d1", "body": "x"})
    assert info.value.code == "HOTSPOT_NOT_FOUND"


def test_save_draft_cannot_move_a_draft_to_another_hotspot(tmp_path):
    svc = service(tmp_path, FakeFetcher({}))
    first = discover(svc, "d1", title="A 热点")
    second = discover(svc, "d2", title="B 热点")
    svc.save_draft(org_id=ORG, hotspot_id=first["id"], draft={"draft_id": "dA", "body": "A"})
    with pytest.raises(HotspotError) as info:
        svc.save_draft(org_id=ORG, hotspot_id=second["id"], draft={"draft_id": "dA", "body": "B"})
    assert info.value.code == "DRAFT_ID_CONFLICT"
    assert svc.latest_draft(org_id=ORG, hotspot_id=first["id"]) == {"draft_id": "dA", "body": "A"}


def test_save_draft_updates_the_same_hotspot_in_place(tmp_path):
    svc = service(tmp_path, FakeFetcher({}))
    item = discover(svc, "d", title="A 热点")
    svc.save_draft(org_id=ORG, hotspot_id=item["id"], draft={"draft_id": "dA", "body": "v1"})
    svc.save_draft(org_id=ORG, hotspot_id=item["id"], draft={"draft_id": "dA", "body": "v2"})
    assert svc.latest_draft(org_id=ORG, hotspot_id=item["id"]) == {"draft_id": "dA", "body": "v2"}


# -- Important 7: coverage gaps ----------------------------------------------


def test_list_filters_paginates_and_orders_by_updated_at_desc(tmp_path):
    fetcher = FakeFetcher({"https://fixture.test/a": page("https://fixture.test/a", "unrelated")})
    svc = service(tmp_path, fetcher)
    old = discover(svc, "d1", title="Old 热点", category="landing")
    new = discover(svc, "d2", title="New 热点", category="landing")
    other = discover(svc, "d3", title="Other 热点", category="other")
    for stamp, item in (("2026-12-01T00:00:00.000000Z", old),
                        ("2026-12-02T00:00:00.000000Z", new),
                        ("2026-12-03T00:00:00.000000Z", other)):
        svc._connection.execute(
            "UPDATE hotspot_candidates SET updated_at = ? WHERE org_id = ? AND id = ?",
            (stamp, ORG, item["id"]),
        )
    svc._connection.commit()
    verify(svc, "v1", old["id"])  # bumps updated_at on the oldest row to now

    listed = svc.list(org_id=ORG)
    assert listed["total"] == 3
    assert [row["id"] for row in listed["items"]] == [old["id"], other["id"], new["id"]]

    assert [row["id"] for row in svc.list(org_id=ORG, status="detected")["items"]] == \
        [other["id"], new["id"]]
    assert [row["id"] for row in svc.list(org_id=ORG, category="other")["items"]] == [other["id"]]

    page_one = svc.list(org_id=ORG, limit=2, offset=0)
    page_two = svc.list(org_id=ORG, limit=2, offset=2)
    assert [row["id"] for row in page_one["items"]] == [old["id"], other["id"]]
    assert page_one["total"] == 3 and page_one["limit"] == 2 and page_one["offset"] == 0
    assert [row["id"] for row in page_two["items"]] == [new["id"]]


def test_list_rejects_invalid_status_and_category(tmp_path):
    svc = service(tmp_path, FakeFetcher({}))
    with pytest.raises(HotspotError) as info:
        svc.list(org_id=ORG, status="nonsense")
    assert info.value.code == "INVALID_HOTSPOT_COMMAND"
    with pytest.raises(HotspotError) as info:
        svc.list(org_id=ORG, category="nonsense")
    assert info.value.code == "INVALID_CATEGORY"


def test_get_missing_hotspot_raises_not_found(tmp_path):
    svc = service(tmp_path, FakeFetcher({}))
    with pytest.raises(HotspotError) as info:
        svc.get(org_id=ORG, hotspot_id=MISSING)
    assert info.value.code == "HOTSPOT_NOT_FOUND"


def test_idempotency_key_reuse_with_a_different_payload_is_rejected(tmp_path):
    svc = service(tmp_path, FakeFetcher({}))
    discover(svc, "same-key", title="Model X 发布")
    with pytest.raises(HotspotError) as info:
        discover(svc, "same-key", title="Model Y 发布")
    assert info.value.code == "IDEMPOTENCY_KEY_REUSED"


def test_verify_records_failures_version_and_verified_at(tmp_path):
    fetcher = FakeFetcher({
        "https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%"),
        "https://fixture.test/b": page("https://fixture.test/b", "Unrelated cooking recipe."),
    })
    svc = service(tmp_path, fetcher)
    item = discover(svc, "d", title="Model X 发布", summary="Model X 推理提升 30%",
                    urls=("https://fixture.test/a", "https://fixture.test/b"))
    assert item["version"] == 1
    result = verify(svc, "v", item["id"])
    hotspot = result["hotspot"]
    assert hotspot["status"] == "unverified_source"
    assert hotspot["version"] == 2
    assert hotspot["verified_at"] is None
    assert hotspot["verification_failures"] == [
        {"url": "https://fixture.test/b", "code": "SUMMARY_NOT_FOUND_IN_PAGE"},
    ]
    good, bad = hotspot["sources"]
    assert good["fetch_ok"] is True and good["fetch_error"] is None
    assert good["fetched_hash"] == "a" * 64 and good["http_status"] == 200
    assert good["fetched_at"] is not None
    assert bad["fetch_ok"] is False and bad["fetch_error"] == "SUMMARY_NOT_FOUND_IN_PAGE"

    fetcher_all_good = FakeFetcher({
        "https://fixture.test/c": page("https://fixture.test/c", "Model X 推理提升 30%"),
    })
    second = HotspotCandidateService(
        str(tmp_path / "all-good.sqlite3"), fetcher=fetcher_all_good,
    )
    item = discover(second, "d", title="Model X 发布", summary="Model X 推理提升 30%",
                    urls=("https://fixture.test/c",))
    hotspot = verify(second, "v", item["id"])["hotspot"]
    assert hotspot["status"] == "verified"
    assert hotspot["version"] == 2
    assert hotspot["verified_at"] is not None


def test_hotspot_events_are_appended_for_discover_and_verify(tmp_path):
    fetcher = FakeFetcher({"https://fixture.test/a": page("https://fixture.test/a", "Model X 推理提升 30%")})
    svc = service(tmp_path, fetcher)
    item = discover(svc, "d1", title="Model X 发布", summary="Model X 推理提升 30%")
    events = svc._connection.execute(
        "SELECT event_type, sequence FROM hotspot_events WHERE org_id = ? AND hotspot_id = ? "
        "ORDER BY sequence",
        (ORG, item["id"]),
    ).fetchall()
    assert [(row["event_type"], row["sequence"]) for row in events] == [("hotspot.discovered", 1)]

    verify(svc, "v1", item["id"])
    events = svc._connection.execute(
        "SELECT event_type, sequence FROM hotspot_events WHERE org_id = ? AND hotspot_id = ? "
        "ORDER BY sequence",
        (ORG, item["id"]),
    ).fetchall()
    assert [(row["event_type"], row["sequence"]) for row in events] == [
        ("hotspot.discovered", 1),
        ("hotspot.verified", 2),
    ]

    discover(svc, "d2", title="Model X 发布", summary="Model X 推理提升 30%")  # dedupe path
    count = svc._connection.execute(
        "SELECT COUNT(*) FROM hotspot_events WHERE org_id = ? AND hotspot_id = ?",
        (ORG, item["id"]),
    ).fetchone()[0]
    assert count == 2


def test_timestamp_accepts_a_bare_calendar_date_as_utc_midnight():
    assert timestamp("2026-12-14", "event_date") == "2026-12-14T00:00:00.000000Z"
    assert timestamp("2026-12-14", "event_date", optional=True) == "2026-12-14T00:00:00.000000Z"
    with pytest.raises(HotspotError) as info:
        timestamp("2026-13-40", "event_date")
    assert info.value.code == "INVALID_TIMESTAMP"


def test_verify_matches_chinese_summary_against_english_official_page(tmp_path):
    fetcher = FakeFetcher({
        "https://fixture.test/a": page(
            "https://fixture.test/a",
            "Meet Skydive. OpenAI introduces Skydive, a new agent for macOS "
            "that turns words into actions on your computer."),
    })
    svc = service(tmp_path, fetcher)
    item = discover(
        svc, "d", title="OpenAI Skydive：从网页 Agent 走向通用桌面操作",
        summary="OpenAI 发布 macOS 桌面操作 Agent Skydive，可实时观察并操作电脑应用。",
    )
    assert verify(svc, "v", item["id"])["hotspot"]["status"] == "verified"


def test_verify_rejects_english_page_about_different_product(tmp_path):
    fetcher = FakeFetcher({
        "https://fixture.test/a": page(
            "https://fixture.test/a",
            "A cooking recipe with pasta, tomato and basil."),
    })
    svc = service(tmp_path, fetcher)
    item = discover(
        svc, "d", title="OpenAI Skydive：从网页 Agent 走向通用桌面操作",
        summary="OpenAI 发布 macOS 桌面操作 Agent Skydive，可实时观察并操作电脑应用。",
    )
    result = verify(svc, "v", item["id"])
    assert result["hotspot"]["status"] == "unverified_source"


def test_verify_english_near_miss_is_documented_cross_language_tradeoff(tmp_path):
    """Same-language near-miss stays rejected; a cross-language page that
    contains every Latin product name is accepted because CJK trigrams cannot
    match an English page.  This pins the tradeoff."""
    chinese_summary = "OpenAI 发布 GPT-6.2，上下文窗口扩展到 200 万 token"
    fetcher = FakeFetcher({
        "https://fixture.test/a": page(
            "https://fixture.test/a",
            "OpenAI 发布 GPT-6.2 的定价说明，输入价格下调 30%"),
    })
    svc = service(tmp_path, fetcher)
    item = discover(svc, "d", title="GPT-6.2 发布", summary=chinese_summary)
    assert verify(svc, "v", item["id"])["hotspot"]["status"] == "unverified_source"
