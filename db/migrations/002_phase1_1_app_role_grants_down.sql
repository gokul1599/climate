-- Migration 002 (DOWN / Rollback): Revoke monsoonverse_app grants cleanly (preserving schema/data)
REVOKE ALL ON TABLE simulation_runs, auth_audit_logs, provider_registry FROM monsoonverse_app;
REVOKE ALL ON SEQUENCE simulation_runs_id_seq, auth_audit_logs_id_seq FROM monsoonverse_app;
REVOKE USAGE ON SCHEMA public FROM monsoonverse_app;
-- Note: DROP ROLE is omitted intentionally if active connections still exist; run DROP ROLE monsoonverse_app manually once sessions drain.
