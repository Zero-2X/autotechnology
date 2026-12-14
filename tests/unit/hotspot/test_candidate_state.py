import sqlite3

import pytest

from modules.hotspot.candidate import HotspotCandidateService
from modules.hotspot.domain import (
    category,
    hash_json,
    optional_text,
    timestamp,
    uuid_text,
)
from modules.hotspot.errors import HotspotError
from modules.hotspot.infrastructure import initialize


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


from packages.source_fetch.public_fetch import PublicFetchError  # noqa: E402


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
    return HotspotCandidateService(
        str(tmp_path / "hotspot.sqlite3"), fetcher=fetcher, fetch_timeout=1.0,
    )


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
