-- Migration 002 (UP): Phase 1.1 Dedicated Least-Privilege Application Role & Tightened RLS
-- Zero passwords live in SQL migration files.
-- Operators set login credentials via secret manager / Neon console or scripts/provision_app_role.py:
--   ALTER ROLE monsoonverse_app WITH LOGIN PASSWORD '<secret-from-manager>';

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'monsoonverse_app') THEN
        CREATE ROLE monsoonverse_app
            NOSUPERUSER
            NOCREATEDB
            NOCREATEROLE
            NOBYPASSRLS
            NOREPLICATION
            NOINHERIT
            NOLOGIN;
    ELSE
        ALTER ROLE monsoonverse_app
            NOSUPERUSER
            NOCREATEDB
            NOCREATEROLE
            NOBYPASSRLS
            NOREPLICATION
            NOINHERIT;
    END IF;
END
$$;

-- Revoke broad PUBLIC table grants and enforce schema USAGE-only for app role
REVOKE ALL ON SCHEMA public FROM monsoonverse_app;
GRANT USAGE ON SCHEMA public TO monsoonverse_app;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

REVOKE ALL ON TABLE simulation_runs, auth_audit_logs, provider_registry FROM PUBLIC;
REVOKE ALL ON TABLE simulation_runs, auth_audit_logs, provider_registry FROM monsoonverse_app;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM monsoonverse_app;

-- Least-privilege table & sequence grants for runtime API requests
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE simulation_runs TO monsoonverse_app;
GRANT USAGE, SELECT ON SEQUENCE simulation_runs_id_seq TO monsoonverse_app;

GRANT INSERT, SELECT ON TABLE auth_audit_logs TO monsoonverse_app;
GRANT USAGE, SELECT ON SEQUENCE auth_audit_logs_id_seq TO monsoonverse_app;

GRANT SELECT ON TABLE provider_registry TO monsoonverse_app;

-- Tighten RLS policies to treat empty '' session setting as unset (NULL)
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
