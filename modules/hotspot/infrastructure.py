"""SQLite tables for hotspot candidates, evidence, panels, scores, and events.

Every table is owned by the `hotspot` module and must be registered in
`docs/foundation/architecture-guard-v3.yaml`; otherwise the architecture gate
rejects any write from this module.
"""

from __future__ import annotations


def initialize(connection) -> None:
    connection.execute(
        "CREATE TABLE IF NOT EXISTS hotspot_candidates ("
        "id TEXT PRIMARY KEY, org_id TEXT NOT NULL, canonical_key TEXT NOT NULL, "
        "category TEXT NOT NULL, status TEXT NOT NULL, payload TEXT NOT NULL, "
        "sources_json TEXT NOT NULL, version INTEGER NOT NULL, created_at TEXT NOT NULL, "
        "updated_at TEXT NOT NULL, UNIQUE(org_id, id))"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS ix_hotspot_candidates_org_status "
        "ON hotspot_candidates(org_id, status, updated_at)"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS ix_hotspot_candidates_org_key "
        "ON hotspot_candidates(org_id, canonical_key)"
    )
    connection.execute(
        "CREATE TABLE IF NOT EXISTS hotspot_evidence ("
        "id TEXT PRIMARY KEY, org_id TEXT NOT NULL, hotspot_id TEXT NOT NULL, "
        "source_url TEXT NOT NULL, quote_verified INTEGER NOT NULL, "
        "payload TEXT NOT NULL, captured_at TEXT NOT NULL, "
        "UNIQUE(org_id, id), CHECK(quote_verified IN (0, 1)), "
        "FOREIGN KEY(org_id, hotspot_id) REFERENCES hotspot_candidates(org_id, id))"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS ix_hotspot_evidence_hotspot "
        "ON hotspot_evidence(org_id, hotspot_id, quote_verified)"
    )
    connection.execute(
        "CREATE TABLE IF NOT EXISTS hotspot_panels ("
        "id TEXT PRIMARY KEY, org_id TEXT NOT NULL, hotspot_id TEXT NOT NULL, "
        "snapshot_hash TEXT NOT NULL, payload TEXT NOT NULL, created_at TEXT NOT NULL, "
        "UNIQUE(org_id, id), CHECK(length(snapshot_hash) = 64), "
        "FOREIGN KEY(org_id, hotspot_id) REFERENCES hotspot_candidates(org_id, id))"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS ix_hotspot_panels_hotspot "
        "ON hotspot_panels(org_id, hotspot_id, created_at)"
    )
    connection.execute(
        "CREATE TABLE IF NOT EXISTS hotspot_scores ("
        "id TEXT PRIMARY KEY, org_id TEXT NOT NULL, hotspot_id TEXT NOT NULL, "
        "kind TEXT NOT NULL, deliverable_ref TEXT, "
        "scoring_version TEXT NOT NULL, snapshot_hash TEXT NOT NULL, "
        "payload TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(org_id, id), "
        "CHECK(length(snapshot_hash) = 64), "
        "FOREIGN KEY(org_id, hotspot_id) REFERENCES hotspot_candidates(org_id, id))"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS ix_hotspot_scores_hotspot_kind "
        "ON hotspot_scores(org_id, hotspot_id, kind, created_at)"
    )
    connection.execute(
        "CREATE TABLE IF NOT EXISTS hotspot_drafts ("
        "id TEXT NOT NULL, org_id TEXT NOT NULL, hotspot_id TEXT NOT NULL, "
        "payload TEXT NOT NULL, created_at TEXT NOT NULL, "
        "PRIMARY KEY(org_id, id), "
        "FOREIGN KEY(org_id, hotspot_id) REFERENCES hotspot_candidates(org_id, id))"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS ix_hotspot_drafts_hotspot "
        "ON hotspot_drafts(org_id, hotspot_id, created_at)"
    )
    connection.execute(
        "CREATE TABLE IF NOT EXISTS hotspot_commands ("
        "org_id TEXT NOT NULL, idempotency_key TEXT NOT NULL, payload_hash TEXT NOT NULL, "
        "actor_id TEXT NOT NULL, trace_id TEXT NOT NULL, response TEXT NOT NULL, "
        "PRIMARY KEY(org_id, idempotency_key), CHECK(length(payload_hash) = 64))"
    )
    connection.execute(
        "CREATE TABLE IF NOT EXISTS hotspot_events ("
        "event_id TEXT PRIMARY KEY, org_id TEXT NOT NULL, hotspot_id TEXT NOT NULL, "
        "event_type TEXT NOT NULL, sequence INTEGER NOT NULL, envelope TEXT NOT NULL, "
        "UNIQUE(org_id, hotspot_id, sequence), "
        "FOREIGN KEY(org_id, hotspot_id) REFERENCES hotspot_candidates(org_id, id))"
    )
    for table in ("hotspot_events", "hotspot_commands"):
        for action in ("UPDATE", "DELETE"):
            connection.execute(
                f"CREATE TRIGGER IF NOT EXISTS {table}_no_{action.lower()} BEFORE {action} ON {table} "
                f"BEGIN SELECT RAISE(ABORT, '{table} is append-only'); END"
            )
    connection.execute(
        "CREATE TRIGGER IF NOT EXISTS hotspot_events_no_replace BEFORE INSERT ON hotspot_events "
        "WHEN EXISTS (SELECT 1 FROM hotspot_events WHERE event_id = NEW.event_id) "
        "BEGIN SELECT RAISE(ABORT, 'hotspot_events is append-only'); END"
    )
    connection.execute(
        "CREATE TRIGGER IF NOT EXISTS hotspot_commands_no_replace BEFORE INSERT ON hotspot_commands "
        "WHEN EXISTS (SELECT 1 FROM hotspot_commands "
        "WHERE org_id = NEW.org_id AND idempotency_key = NEW.idempotency_key) "
        "BEGIN SELECT RAISE(ABORT, 'hotspot_commands is append-only'); END"
    )
    connection.commit()
