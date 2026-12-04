-- Migration 013 (UP-ONLY): Enforce Append-Only Privileges on public.auth_audit_logs
-- Root cause (Stage 2.1O): Direct GRANT SELECT, INSERT, UPDATE, DELETE on all public tables
-- to monsoonverse_app overrode Migration 002's narrower INSERT/SELECT grant on auth_audit_logs.
-- Forward-only remediation: no _down.sql is provided so rollbacks cannot restore mutation rights.

DO $$
DECLARE
    tbl_owner TEXT;
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'monsoonverse_app') THEN
        SELECT pg_get_userbyid(c.relowner)
        INTO tbl_owner
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relname = 'auth_audit_logs';

        IF tbl_owner = 'monsoonverse_app' THEN
            RAISE EXCEPTION 'auth_audit_logs must not be owned by monsoonverse_app; operator ownership transfer required';
        END IF;

        REVOKE ALL ON TABLE public.auth_audit_logs FROM PUBLIC;
        REVOKE UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER ON TABLE public.auth_audit_logs FROM monsoonverse_app;
        GRANT INSERT, SELECT ON TABLE public.auth_audit_logs TO monsoonverse_app;

        IF EXISTS (
            SELECT 1 FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relname = 'auth_audit_logs_id_seq'
        ) THEN
            REVOKE UPDATE ON SEQUENCE public.auth_audit_logs_id_seq FROM monsoonverse_app;
            GRANT USAGE, SELECT ON SEQUENCE public.auth_audit_logs_id_seq TO monsoonverse_app;
        END IF;
    END IF;
END
$$;
