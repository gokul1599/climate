-- MonsoonVerse Neon PostgreSQL Schema (Phase 1 Baseline + RLS & Multi-User Isolation)
-- Stores simulation run summaries, ownership, RLS policies, provider metadata, and audit logs.

CREATE TABLE IF NOT EXISTS simulation_runs (
    id BIGSERIAL PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    scenario TEXT NOT NULL,
    window_id INTEGER NOT NULL,
    window_label TEXT NOT NULL,
    doy_sincos DOUBLE PRECISION[] NOT NULL,
    steps INTEGER NOT NULL,
    inference_ms DOUBLE PRECISION NOT NULL,
    regional_summary JSONB NOT NULL,
    anomalies JSONB
);

ALTER TABLE simulation_runs ADD COLUMN IF NOT EXISTS name TEXT;
ALTER TABLE simulation_runs ADD COLUMN IF NOT EXISTS model_version TEXT DEFAULT 'MonsoonVerse-ClimResCNN';
ALTER TABLE simulation_runs ADD COLUMN IF NOT EXISTS configuration JSONB DEFAULT '{}'::jsonb;
ALTER TABLE simulation_runs ADD COLUMN IF NOT EXISTS notes TEXT DEFAULT '';
ALTER TABLE simulation_runs ADD COLUMN IF NOT EXISTS owner_id TEXT NOT NULL DEFAULT 'legacy-public';
ALTER TABLE simulation_runs ADD COLUMN IF NOT EXISTS visibility TEXT NOT NULL DEFAULT 'public';

CREATE INDEX IF NOT EXISTS idx_simulation_runs_created_at
    ON simulation_runs (created_at DESC);

CREATE INDEX IF NOT EXISTS idx_simulation_runs_scenario_created
    ON simulation_runs (scenario, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_simulation_runs_owner_created
    ON simulation_runs (owner_id, created_at DESC);

ALTER TABLE simulation_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE simulation_runs FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS simulation_runs_owner_select ON simulation_runs;
CREATE POLICY simulation_runs_owner_select ON simulation_runs
    FOR SELECT
    TO PUBLIC
    USING (
        NULLIF(current_setting('app.rls_bypass', true), '') = 'on'
        OR visibility = 'public'
        OR (
            owner_id IS NOT NULL
            AND owner_id <> ''
            AND owner_id = NULLIF(current_setting('app.current_user_id', true), '')
        )
    );

DROP POLICY IF EXISTS simulation_runs_owner_insert ON simulation_runs;
CREATE POLICY simulation_runs_owner_insert ON simulation_runs
    FOR INSERT
    TO PUBLIC
    WITH CHECK (
        NULLIF(current_setting('app.rls_bypass', true), '') = 'on'
        OR (
            owner_id IS NOT NULL
            AND owner_id <> ''
            AND owner_id = NULLIF(current_setting('app.current_user_id', true), '')
        )
    );

DROP POLICY IF EXISTS simulation_runs_owner_update ON simulation_runs;
CREATE POLICY simulation_runs_owner_update ON simulation_runs
    FOR UPDATE
    TO PUBLIC
    USING (
        NULLIF(current_setting('app.rls_bypass', true), '') = 'on'
        OR (
            owner_id IS NOT NULL
            AND owner_id <> ''
            AND owner_id = NULLIF(current_setting('app.current_user_id', true), '')
        )
    )
    WITH CHECK (
        NULLIF(current_setting('app.rls_bypass', true), '') = 'on'
        OR (
            owner_id IS NOT NULL
            AND owner_id <> ''
            AND owner_id = NULLIF(current_setting('app.current_user_id', true), '')
        )
    );

DROP POLICY IF EXISTS simulation_runs_owner_delete ON simulation_runs;
CREATE POLICY simulation_runs_owner_delete ON simulation_runs
    FOR DELETE
    TO PUBLIC
    USING (
        NULLIF(current_setting('app.rls_bypass', true), '') = 'on'
        OR (
            owner_id IS NOT NULL
            AND owner_id <> ''
            AND owner_id = NULLIF(current_setting('app.current_user_id', true), '')
        )
    );

-- Phase 1 Audit & Provider Governance Metadata Tables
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
