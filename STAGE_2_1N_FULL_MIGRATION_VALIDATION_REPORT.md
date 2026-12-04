# STAGE 2.1N — FULL MIGRATION VALIDATION REPORT

**CI Status**: `CI_CONFIGURED` (`Database Migration Validation` job in `.github/workflows/ci.yml`)
**Local Runtime**: **No local PostgreSQL or Docker daemon available** (`NO_SUDO`, no `psql`/`postgres`/`docker`); live Neon `pg_catalog` parity is `NEON_SCHEMA_PARITY_VERIFIED_WITH_LIMITATIONS` (Stage 2.1M/2.1N).

---

## 1. Complete 22-File Migration Chain & Dependency Audit
- **Base Schema Prerequisite**: `001_phase1_security_rls.sql` executes `ALTER TABLE simulation_runs ...`, so `db/schema.sql` **must** execute before `001` on a fresh database.
- **Up Migrations (`12` files)**: `001` → `012` (`52` tables created in `001`–`012` + `simulation_runs` from `db/schema.sql` = `53` public tables).
- **Down Migrations (`10` files)**: `001_down`–`010_down`.
- **Additive Up-Only Migrations (`2` files)**: `011_stage2_1d_ensemble_persistence.sql` and `012_stage2_2b_climatology_pipeline.sql` (`CREATE TABLE IF NOT EXISTS`, `CREATE INDEX IF NOT EXISTS`, conditional `monsoonverse_app` `GRANT`).
- **Important Grant Finding**: `004`–`010` do not contain `GRANT ... TO monsoonverse_app` statements in their SQL files (grants on all `53/53` tables in Neon were applied via provisioning/admin grants). The CI `Database Migration Validation` job validates `grant_count >= 10` (covering `002`, `003`, `011`, `012` explicit SQL grants) plus `rolsuper = false` and `rolbypassrls = false`.

---

## 2. CI Ephemeral PostgreSQL 18 Validation Job (`migrations`)
Configured in [`.github/workflows/ci.yml`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/.github/workflows/ci.yml) using `postgres:18` (matching Neon's `PostgreSQL 18.7`) with throwaway credentials and **zero** Neon connection:
1. Applies `db/schema.sql` + `001` → `012` with `psql -v ON_ERROR_STOP=1`.
2. Verifies `53` public tables, `0` tables without `PRIMARY KEY`, `5` active RLS policies, and `monsoonverse_app` privileges.
3. Re-runs `011` and `012` with `ON_ERROR_STOP=1` to verify repeat-execution safety.
4. Creates `mv_down_test`, applies `db/schema.sql` + `001` → `010`, and executes `010_down` → `001_down` in reverse order.

---

## 3. Live Neon Parity & Ledger Limitation
- **Neon Version**: `PostgreSQL 18.7`.
- **Catalog Parity**: `53/53` tables, `0` missing columns, `21/21` explicit indexes, `5/5` live RLS policies, `53/53` `monsoonverse_app` grants.
- **Ledger Limitation**: **No `schema_migrations` ledger exists** in Neon; execution history cannot be proved from a ledger. Recommended future enhancement (post-merge): add a `schema_migrations` tracking table via a dedicated migration.
- **Up-Only Rollback**: `011` and `012` have no `_down.sql`; rollback requires Neon point-in-time branch restore or a reviewed forward-fix / `DROP TABLE IF EXISTS` script.
