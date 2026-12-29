-- PRakash Cloud PostgreSQL target schema (preparatory only).
-- Do not run against production until the application database adapter is migrated
-- and a verified backup/restore rehearsal has been completed.

CREATE TABLE IF NOT EXISTS customers (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    api_key_hash TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS deployments (
    id TEXT PRIMARY KEY,
    customer_id TEXT REFERENCES customers(id) ON DELETE RESTRICT,
    project_name TEXT NOT NULL,
    repository_url TEXT NOT NULL,
    branch TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('queued', 'building', 'live', 'failed')),
    created_at TEXT NOT NULL,
    message TEXT NOT NULL,
    claimed_by TEXT,
    lease_expires_at TEXT,
    attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
    max_attempts INTEGER NOT NULL DEFAULT 3 CHECK (max_attempts >= 1),
    CHECK (attempt_count <= max_attempts)
);

CREATE TABLE IF NOT EXISTS audit_events (
    id BIGSERIAL PRIMARY KEY,
    actor_type TEXT NOT NULL,
    actor_id TEXT,
    event_type TEXT NOT NULL,
    target_id TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_deployments_customer_created
    ON deployments(customer_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_deployments_created_at
    ON deployments(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_deployments_state_created
    ON deployments(state, created_at);
CREATE INDEX IF NOT EXISTS idx_audit_events_created
    ON audit_events(created_at DESC);
