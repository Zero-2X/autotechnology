import sqlite3

import pytest

from modules.hotspot.errors import HotspotError
from modules.hotspot.infrastructure import initialize


def make_db():
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    initialize(connection)
    return connection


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
    connection.execute(
        "INSERT INTO hotspot_events (event_id, org_id, hotspot_id, event_type, sequence, envelope) "
        "VALUES ('e1','o1','h1','hotspot.discovered',1,'{}')"
    )
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute("UPDATE hotspot_events SET event_type='x' WHERE event_id='e1'")
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute("DELETE FROM hotspot_events WHERE event_id='e1'")


def test_status_values_are_closed_and_error_carries_a_code():
    from modules.hotspot.domain import CANDIDATE_STATUSES

    assert CANDIDATE_STATUSES == {
        "detected", "verified", "unverified_source", "rejected", "promoted",
    }
    error = HotspotError("PIPELINE_GATE_BLOCKED", "verify must pass before gather")
    assert error.code == "PIPELINE_GATE_BLOCKED"
    assert isinstance(error, ValueError)
