CREATE TABLE IF NOT EXISTS studio_topic_families (
    id TEXT PRIMARY KEY,
    org_id TEXT NOT NULL,
    topic_key TEXT NOT NULL,
    canonical_topic TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL CHECK(status IN ('active','archived')),
    revision INTEGER NOT NULL CHECK(revision >= 1),
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_by TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(org_id,id),
    UNIQUE(org_id,topic_key)
);
CREATE INDEX IF NOT EXISTS ix_studio_topic_families_status
    ON studio_topic_families(org_id,status,updated_at DESC);
CREATE TRIGGER IF NOT EXISTS studio_topic_families_identity_immutable
BEFORE UPDATE ON studio_topic_families
WHEN NEW.id != OLD.id OR NEW.org_id != OLD.org_id OR NEW.created_by != OLD.created_by OR NEW.created_at != OLD.created_at
BEGIN SELECT RAISE(ABORT, 'topic family identity is immutable'); END;
CREATE TRIGGER IF NOT EXISTS studio_topic_families_no_delete
BEFORE DELETE ON studio_topic_families BEGIN SELECT RAISE(ABORT, 'topic families are retained'); END;

CREATE TABLE IF NOT EXISTS studio_topic_candidates (
    id TEXT PRIMARY KEY,
    org_id TEXT NOT NULL,
    family_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    snapshot_id TEXT NOT NULL,
    snapshot_hash TEXT NOT NULL CHECK(length(snapshot_hash)=64),
    source_locale TEXT NOT NULL,
    source_region TEXT NOT NULL CHECK(source_region IN ('CN','US','EU','GLOBAL')),
    target_locale TEXT NOT NULL CHECK(target_locale IN ('zh-CN','en-US')),
    direction TEXT NOT NULL CHECK(direction IN ('zh_to_en','en_to_zh')),
    editorial_angle TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('active','archived')),
    revision INTEGER NOT NULL CHECK(revision >= 1),
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_by TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    archive_reason TEXT,
    archived_by TEXT,
    archived_at TEXT,
    UNIQUE(org_id,id),
    UNIQUE(org_id,family_id,snapshot_id,target_locale),
    FOREIGN KEY(org_id,family_id) REFERENCES studio_topic_families(org_id,id),
    FOREIGN KEY(org_id,source_id) REFERENCES sources(org_id,id),
    FOREIGN KEY(org_id,snapshot_id) REFERENCES source_snapshots(org_id,id)
);
CREATE INDEX IF NOT EXISTS ix_studio_topic_candidates_family
    ON studio_topic_candidates(org_id,family_id,status,direction,created_at DESC);
CREATE INDEX IF NOT EXISTS ix_studio_topic_candidates_snapshot
    ON studio_topic_candidates(org_id,snapshot_id);
CREATE TRIGGER IF NOT EXISTS studio_topic_candidates_identity_immutable
BEFORE UPDATE ON studio_topic_candidates
WHEN NEW.id != OLD.id OR NEW.org_id != OLD.org_id OR NEW.family_id != OLD.family_id
  OR NEW.source_id != OLD.source_id OR NEW.snapshot_id != OLD.snapshot_id OR NEW.snapshot_hash != OLD.snapshot_hash
  OR NEW.source_locale != OLD.source_locale OR NEW.created_by != OLD.created_by OR NEW.created_at != OLD.created_at
BEGIN SELECT RAISE(ABORT, 'topic candidate source identity is immutable'); END;
CREATE TRIGGER IF NOT EXISTS studio_topic_candidates_no_delete
BEFORE DELETE ON studio_topic_candidates BEGIN SELECT RAISE(ABORT, 'topic candidates are retained'); END;

CREATE TABLE IF NOT EXISTS studio_topic_commands (
    org_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    payload_hash TEXT NOT NULL CHECK(length(payload_hash)=64),
    actor_id TEXT NOT NULL,
    response TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY(org_id,idempotency_key)
);
CREATE TRIGGER IF NOT EXISTS studio_topic_commands_no_update
BEFORE UPDATE ON studio_topic_commands BEGIN SELECT RAISE(ABORT, 'topic commands are append-only'); END;
CREATE TRIGGER IF NOT EXISTS studio_topic_commands_no_delete
BEFORE DELETE ON studio_topic_commands BEGIN SELECT RAISE(ABORT, 'topic commands are append-only'); END;

CREATE TABLE IF NOT EXISTS studio_topic_events (
    event_id TEXT PRIMARY KEY,
    org_id TEXT NOT NULL,
    family_id TEXT,
    candidate_id TEXT,
    event_type TEXT NOT NULL CHECK(event_type IN (
        'topic.family.created','topic.family.updated','topic.candidate.added',
        'topic.candidate.updated','topic.candidate.archived')),
    aggregate_version INTEGER NOT NULL CHECK(aggregate_version >= 1),
    actor_id TEXT NOT NULL,
    trace_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    payload_hash TEXT NOT NULL CHECK(length(payload_hash)=64),
    payload TEXT NOT NULL,
    CHECK((family_id IS NOT NULL AND candidate_id IS NULL) OR (family_id IS NULL AND candidate_id IS NOT NULL)),
    FOREIGN KEY(org_id,family_id) REFERENCES studio_topic_families(org_id,id),
    FOREIGN KEY(org_id,candidate_id) REFERENCES studio_topic_candidates(org_id,id)
);
CREATE INDEX IF NOT EXISTS ix_studio_topic_events_family
    ON studio_topic_events(org_id,family_id,occurred_at);
CREATE INDEX IF NOT EXISTS ix_studio_topic_events_candidate
    ON studio_topic_events(org_id,candidate_id,occurred_at);
CREATE TRIGGER IF NOT EXISTS studio_topic_events_no_update
BEFORE UPDATE ON studio_topic_events BEGIN SELECT RAISE(ABORT, 'topic events are append-only'); END;
CREATE TRIGGER IF NOT EXISTS studio_topic_events_no_delete
BEFORE DELETE ON studio_topic_events BEGIN SELECT RAISE(ABORT, 'topic events are append-only'); END;
