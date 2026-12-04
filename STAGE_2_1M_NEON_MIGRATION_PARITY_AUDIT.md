# STAGE 2.1M — NEON MIGRATION & LIVE SCHEMA PARITY AUDIT

**Classification**: `NEON_SCHEMA_PARITY_VERIFIED_WITH_LIMITATIONS`

---

## 1. Live PostgreSQL Catalog Inspection (`neondb`)
Inspected read-only via `monsoonverse_app` / `_acquire_connection(bypass_rls=True)` against `pg_class`, `pg_namespace`, `information_schema.columns`, `pg_constraint`, `pg_indexes`, `pg_policies`, `information_schema.role_table_grants`, `information_schema.sequences`, `information_schema.views`, and `pg_trigger`:

| Check | Expected (`001`–`012` + `schema.sql`) | Live Neon State | Result |
| :--- | :---: | :---: | :---: |
| **Tables** | `52` (`001`–`012`) + `1` (`simulation_runs`) = `53` | `53` public tables (`0` missing) | `PASSED` |
| **Columns** | All columns across `52` migration tables | `0` missing columns | `PASSED` |
| **Explicit Indexes** | `21` explicit `CREATE INDEX` definitions | `21` present (`0` missing) | `PASSED` |
| **Primary Keys & Constraints** | Every table has PK | `0` tables without PK; `FK=8`, `UNIQUE=26`, `CHECK=0` | `PASSED` |
| **RLS & Policies** | `simulation_runs` (enabled+forced), `farmer_farm_profiles` (enabled); `9` policies | `simulation_runs` (`enabled=True, forced=True`), `farmer_farm_profiles` (`enabled=True, forced=False`); `9/9` policies present | `PASSED` |
| **Ownership & Role Grants** | Owner `neondb_owner`; `monsoonverse_app` (`rolsuper=False, rolbypassrls=False`) | `53/53` tables have explicit grants to `monsoonverse_app`; `30` sequences, `0` views, `0` custom triggers | `PASSED` |
| **Migration Ledger Table** | Formal ledger (`schema_migrations`, etc.) | **None found** | `LIMITATION` |

---

## 2. Up-Only Migrations (`011` and `012`) Idempotency & Rollback Assessment
- **`011_stage2_1d_ensemble_persistence.sql`**: Creates `ensemble_member_forecasts`, `ensemble_forecast_summaries`, `ensemble_threshold_probabilities`, `ensemble_verification_records` + `4` indexes via `CREATE TABLE IF NOT EXISTS` / `CREATE INDEX IF NOT EXISTS` + conditional `DO $$ IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'monsoonverse_app') THEN GRANT ... END IF; END $$;`.
- **`012_stage2_2b_climatology_pipeline.sql`**: Creates `historical_chunk_manifest`, `historical_monthly_aggregates`, `historical_climatology_normals` + `3` indexes via `CREATE TABLE IF NOT EXISTS` / `CREATE INDEX IF NOT EXISTS` + conditional `monsoonverse_app` `GRANT`.
- **Risks & Limitations**:
  1. `CREATE TABLE IF NOT EXISTS` is idempotent for missing tables, but would silently succeed if an incompatible table with the same name pre-existed (live `pg_catalog` column/index inspection confirms no incompatibility exists in Neon today).
  2. Neither `011` nor `012` has a `_down.sql` script, and no `schema_migrations` ledger tracks applied versions/checksums.
  3. **Safe Recovery Approach**: Since `011` and `012` are purely additive, use Neon point-in-time branch restore or explicit `DROP TABLE IF EXISTS ...` only in a reviewed maintenance window if rollback is ever required.
