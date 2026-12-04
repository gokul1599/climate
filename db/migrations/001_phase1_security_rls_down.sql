-- Migration 001 (DOWN / Rollback): Remove RLS policies & Phase 1 governance additions safely
DROP POLICY IF EXISTS simulation_runs_owner_select ON simulation_runs;
DROP POLICY IF EXISTS simulation_runs_owner_insert ON simulation_runs;
DROP POLICY IF EXISTS simulation_runs_owner_update ON simulation_runs;
DROP POLICY IF EXISTS simulation_runs_owner_delete ON simulation_runs;
ALTER TABLE simulation_runs DISABLE ROW LEVEL SECURITY;

DROP INDEX IF EXISTS idx_simulation_runs_owner_created;
ALTER TABLE simulation_runs DROP COLUMN IF EXISTS visibility;
ALTER TABLE simulation_runs DROP COLUMN IF EXISTS owner_id;

DROP TABLE IF EXISTS provider_registry;
DROP TABLE IF EXISTS auth_audit_logs;
