ALTER TABLE browser_publish_reservations ADD COLUMN attempt_id TEXT;
ALTER TABLE browser_publish_reservations ADD COLUMN protocol_version INTEGER NOT NULL DEFAULT 1;
ALTER TABLE browser_publish_reservations ADD COLUMN owner_json TEXT;
ALTER TABLE browser_publish_reservations ADD COLUMN claimed_at REAL;
