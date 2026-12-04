-- Phase 9: Linux Worker Locks & Heartbeat Monitoring

CREATE TABLE IF NOT EXISTS worker_locks (
    lock_key TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    acquired_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at_utc TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS worker_heartbeats (
    worker_id TEXT PRIMARY KEY,
    host_os TEXT NOT NULL,
    eccodes_available BOOLEAN NOT NULL DEFAULT FALSE,
    status TEXT NOT NULL,
    current_job TEXT,
    uptime_seconds DOUBLE PRECISION NOT NULL DEFAULT 0,
    restart_count INTEGER NOT NULL DEFAULT 0,
    last_success_at_utc TIMESTAMPTZ,
    last_heartbeat_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb
);
