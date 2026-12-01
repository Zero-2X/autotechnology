CREATE TABLE IF NOT EXISTS studio_source_subscriptions (
    subscription_id TEXT PRIMARY KEY,
    org_id TEXT NOT NULL,
    canonical_url TEXT NOT NULL,
    collection_type TEXT NOT NULL CHECK(collection_type IN ('rss_atom','page_watch')),
    collection_basis TEXT NOT NULL CHECK(collection_basis IN ('owned','permission','open_license','public_reference')),
    collection_note TEXT NOT NULL,
    terms_url TEXT,
    terms_excerpt TEXT NOT NULL,
    interval_seconds INTEGER NOT NULL CHECK(interval_seconds BETWEEN 3600 AND 604800),
    status TEXT NOT NULL CHECK(status IN ('draft','enabled','paused')),
    revision INTEGER NOT NULL DEFAULT 1,
    next_poll_at TEXT NOT NULL,
    last_poll_at TEXT,
    last_status TEXT,
    last_error_code TEXT,
    etag TEXT,
    last_modified TEXT,
    failure_count INTEGER NOT NULL DEFAULT 0,
    lease_owner TEXT,
    lease_until TEXT,
    created_by TEXT NOT NULL,
    updated_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    payload TEXT NOT NULL,
    UNIQUE(org_id, subscription_id),
    UNIQUE(org_id, canonical_url)
);
CREATE INDEX IF NOT EXISTS ix_studio_source_subscriptions_due
    ON studio_source_subscriptions(org_id, status, next_poll_at);

CREATE TABLE IF NOT EXISTS studio_collection_runs (
    run_id TEXT PRIMARY KEY,
    org_id TEXT NOT NULL,
    subscription_id TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('running','completed','partial','failed','interrupted')),
    started_at TEXT NOT NULL,
    finished_at TEXT,
    item_count INTEGER NOT NULL DEFAULT 0,
    new_count INTEGER NOT NULL DEFAULT 0,
    updated_count INTEGER NOT NULL DEFAULT 0,
    duplicate_count INTEGER NOT NULL DEFAULT 0,
    near_duplicate_count INTEGER NOT NULL DEFAULT 0,
    rejected_count INTEGER NOT NULL DEFAULT 0,
    error_code TEXT,
    response_hash TEXT,
    payload TEXT NOT NULL,
    FOREIGN KEY(org_id, subscription_id) REFERENCES studio_source_subscriptions(org_id, subscription_id)
);
CREATE INDEX IF NOT EXISTS ix_studio_collection_runs_recent
    ON studio_collection_runs(org_id, subscription_id, started_at DESC);
CREATE TRIGGER IF NOT EXISTS studio_collection_runs_terminal_immutable
BEFORE UPDATE ON studio_collection_runs
WHEN OLD.status != 'running' OR NEW.run_id != OLD.run_id OR NEW.org_id != OLD.org_id
  OR NEW.subscription_id != OLD.subscription_id OR NEW.actor_id != OLD.actor_id OR NEW.started_at != OLD.started_at
BEGIN SELECT RAISE(ABORT, 'terminal collection runs are immutable'); END;
CREATE TRIGGER IF NOT EXISTS studio_collection_runs_no_delete
BEFORE DELETE ON studio_collection_runs BEGIN SELECT RAISE(ABORT, 'collection runs are append-only'); END;

CREATE TABLE IF NOT EXISTS studio_collection_observations (
    subscription_id TEXT NOT NULL,
    org_id TEXT NOT NULL,
    item_key TEXT NOT NULL,
    canonical_url TEXT NOT NULL,
    exact_hash TEXT NOT NULL CHECK(length(exact_hash)=64),
    snapshot_id TEXT NOT NULL,
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    seen_count INTEGER NOT NULL DEFAULT 1 CHECK(seen_count >= 1),
    relation TEXT NOT NULL CHECK(relation IN ('new','updated','exact_duplicate','near_duplicate','changed_near_duplicate')),
    related_snapshot_id TEXT,
    PRIMARY KEY(org_id, subscription_id, item_key),
    FOREIGN KEY(org_id, subscription_id) REFERENCES studio_source_subscriptions(org_id, subscription_id),
    FOREIGN KEY(snapshot_id) REFERENCES source_snapshots(id)
);
CREATE INDEX IF NOT EXISTS ix_studio_collection_observations_exact
    ON studio_collection_observations(org_id, subscription_id, exact_hash);
CREATE TRIGGER IF NOT EXISTS studio_collection_observations_identity_immutable
BEFORE UPDATE ON studio_collection_observations
WHEN NEW.org_id != OLD.org_id OR NEW.subscription_id != OLD.subscription_id OR NEW.item_key != OLD.item_key
  OR NEW.canonical_url != OLD.canonical_url OR NEW.first_seen_at != OLD.first_seen_at
BEGIN SELECT RAISE(ABORT, 'collection observation identity is immutable'); END;
CREATE TRIGGER IF NOT EXISTS studio_collection_observations_no_delete
BEFORE DELETE ON studio_collection_observations BEGIN SELECT RAISE(ABORT, 'collection observations are append-only'); END;

CREATE TABLE IF NOT EXISTS studio_collection_decisions (
    decision_id TEXT PRIMARY KEY,
    org_id TEXT NOT NULL,
    subscription_id TEXT NOT NULL,
    run_id TEXT NOT NULL,
    item_key_hash TEXT NOT NULL CHECK(length(item_key_hash)=64),
    status TEXT NOT NULL CHECK(status IN ('new','updated','exact_duplicate','near_duplicate','changed_near_duplicate','rejected')),
    exact_hash TEXT,
    related_snapshot_id TEXT,
    snapshot_id TEXT,
    reason_code TEXT,
    occurred_at TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    payload TEXT NOT NULL,
    FOREIGN KEY(org_id, subscription_id) REFERENCES studio_source_subscriptions(org_id, subscription_id),
    FOREIGN KEY(run_id) REFERENCES studio_collection_runs(run_id)
);
CREATE INDEX IF NOT EXISTS ix_studio_collection_decisions_run
    ON studio_collection_decisions(org_id, subscription_id, run_id);
CREATE TRIGGER IF NOT EXISTS studio_collection_decisions_no_update
BEFORE UPDATE ON studio_collection_decisions BEGIN SELECT RAISE(ABORT, 'collection decisions are append-only'); END;
CREATE TRIGGER IF NOT EXISTS studio_collection_decisions_no_delete
BEFORE DELETE ON studio_collection_decisions BEGIN SELECT RAISE(ABORT, 'collection decisions are append-only'); END;

CREATE TABLE IF NOT EXISTS studio_collection_commands (
    org_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    payload_hash TEXT NOT NULL CHECK(length(payload_hash)=64),
    actor_id TEXT NOT NULL,
    response TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY(org_id, idempotency_key)
);
CREATE TRIGGER IF NOT EXISTS studio_collection_commands_no_update
BEFORE UPDATE ON studio_collection_commands BEGIN SELECT RAISE(ABORT, 'collection commands are append-only'); END;
CREATE TRIGGER IF NOT EXISTS studio_collection_commands_no_delete
BEFORE DELETE ON studio_collection_commands BEGIN SELECT RAISE(ABORT, 'collection commands are append-only'); END;

CREATE TABLE IF NOT EXISTS studio_collection_events (
    event_id TEXT PRIMARY KEY,
    org_id TEXT NOT NULL,
    subscription_id TEXT NOT NULL,
    run_id TEXT,
    event_type TEXT NOT NULL CHECK(event_type IN ('source.subscription.created','source.subscription.updated','source.subscription.enabled',
        'source.subscription.paused','source.collection.started','source.collection.completed',
        'source.collection.partial','source.collection.failed','source.collection.interrupted')),
    aggregate_version INTEGER NOT NULL CHECK(aggregate_version >= 1),
    actor_id TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    payload_hash TEXT NOT NULL CHECK(length(payload_hash)=64),
    payload TEXT NOT NULL,
    UNIQUE(org_id,subscription_id,aggregate_version,event_type),
    FOREIGN KEY(org_id,subscription_id) REFERENCES studio_source_subscriptions(org_id,subscription_id)
);
CREATE INDEX IF NOT EXISTS ix_studio_collection_events_subscription
    ON studio_collection_events(org_id,subscription_id,aggregate_version);
CREATE TRIGGER IF NOT EXISTS studio_collection_events_no_update
BEFORE UPDATE ON studio_collection_events BEGIN SELECT RAISE(ABORT, 'collection events are append-only'); END;
CREATE TRIGGER IF NOT EXISTS studio_collection_events_no_delete
BEFORE DELETE ON studio_collection_events BEGIN SELECT RAISE(ABORT, 'collection events are append-only'); END;

CREATE TABLE IF NOT EXISTS studio_collection_hosts (
    org_id TEXT NOT NULL,
    host TEXT NOT NULL,
    last_attempt_at TEXT NOT NULL,
    next_allowed_at TEXT NOT NULL,
    PRIMARY KEY(org_id, host)
);
CREATE TRIGGER IF NOT EXISTS studio_collection_hosts_org_immutable
BEFORE UPDATE ON studio_collection_hosts WHEN NEW.org_id != OLD.org_id OR NEW.host != OLD.host
BEGIN SELECT RAISE(ABORT, 'collection host identity is immutable'); END;
