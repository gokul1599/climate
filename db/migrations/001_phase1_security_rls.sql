-- Migration 001 (UP): Phase 1 Ownership, PostgreSQL RLS, Audit Logs & Provider Registry
-- Safe for existing Neon deployments: legacy rows retain owner_id='legacy-public', visibility='public'.

ALTER TABLE simulation_runs ADD COLUMN IF NOT EXISTS owner_id TEXT NOT NULL DEFAULT 'legacy-public';
ALTER TABLE simulation_runs ADD COLUMN IF NOT EXISTS visibility TEXT NOT NULL DEFAULT 'public';

CREATE INDEX IF NOT EXISTS idx_simulation_runs_owner_created
    ON simulation_runs (owner_id, created_at DESC);

ALTER TABLE simulation_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE simulation_runs FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS simulation_runs_owner_select ON simulation_runs;
CREATE POLICY simulation_runs_owner_select ON simulation_runs
    FOR SELECT
    USING (
        current_setting('app.rls_bypass', true) = 'on'
        OR visibility = 'public'
        OR owner_id = current_setting('app.current_user_id', true)
    );

DROP POLICY IF EXISTS simulation_runs_owner_insert ON simulation_runs;
CREATE POLICY simulation_runs_owner_insert ON simulation_runs
    FOR INSERT
    WITH CHECK (
        current_setting('app.rls_bypass', true) = 'on'
        OR owner_id = current_setting('app.current_user_id', true)
    );

DROP POLICY IF EXISTS simulation_runs_owner_update ON simulation_runs;
CREATE POLICY simulation_runs_owner_update ON simulation_runs
    FOR UPDATE
    USING (
        current_setting('app.rls_bypass', true) = 'on'
        OR owner_id = current_setting('app.current_user_id', true)
    )
    WITH CHECK (
        current_setting('app.rls_bypass', true) = 'on'
        OR owner_id = current_setting('app.current_user_id', true)
    );

DROP POLICY IF EXISTS simulation_runs_owner_delete ON simulation_runs;
CREATE POLICY simulation_runs_owner_delete ON simulation_runs
    FOR DELETE
    USING (
        current_setting('app.rls_bypass', true) = 'on'
        OR owner_id = current_setting('app.current_user_id', true)
    );

CREATE TABLE IF NOT EXISTS auth_audit_logs (
    id BIGSERIAL PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    user_id TEXT NOT NULL,
    action TEXT NOT NULL,
    resource_type TEXT NOT NULL,
    resource_id TEXT,
    outcome TEXT NOT NULL,
    detail TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS provider_registry (
    provider_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    license_id TEXT NOT NULL,
    attribution TEXT NOT NULL,
    last_health_check_at TIMESTAMPTZ,
    status TEXT NOT NULL DEFAULT 'registered',
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb
);
