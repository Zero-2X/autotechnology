import sqlite3

import pytest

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
