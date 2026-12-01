CREATE TABLE IF NOT EXISTS studio_source_materials (
    snapshot_id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL,
    material_json TEXT NOT NULL,
    content_hash TEXT NOT NULL CHECK(length(content_hash)=64),
    FOREIGN KEY(snapshot_id) REFERENCES source_snapshots(id),
    FOREIGN KEY(source_id) REFERENCES sources(id)
);
CREATE TRIGGER IF NOT EXISTS studio_source_materials_no_update
BEFORE UPDATE ON studio_source_materials BEGIN
    SELECT RAISE(ABORT, 'source materials are immutable');
END;
CREATE TRIGGER IF NOT EXISTS studio_source_materials_no_delete
BEFORE DELETE ON studio_source_materials BEGIN
    SELECT RAISE(ABORT, 'source materials are immutable');
END;
