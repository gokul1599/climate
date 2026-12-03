# MONSOONVERSE — PHASE 1.1 RLS & DATABASE VERIFICATION REPORT

**Verification Date:** 2026-11-28  
**Target Database:** Live Neon PostgreSQL (`PostgreSQL 18.7`, `neondb`, `-pooler` PgBouncer endpoint)  
**Migration Artifacts:** [001_phase1_security_rls.sql](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/db/migrations/001_phase1_security_rls.sql), [001_phase1_security_rls_down.sql](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/db/migrations/001_phase1_security_rls_down.sql), [002_phase1_1_app_role_grants.sql](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/db/migrations/002_phase1_1_app_role_grants.sql), [002_phase1_1_app_role_grants_down.sql](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/db/migrations/002_phase1_1_app_role_grants_down.sql), [provision_app_role.py](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/scripts/provision_app_role.py)  

---

## 1. Live Database Role & Privilege Audit

Direct read-only introspection on live Neon (`neondb`) verified:

| Attribute | Admin Role (`neondb_owner`) | Runtime App Role (`monsoonverse_app`) | Verification Status |
|---|---|---|---|
| **`rolsuper`** | `false` | `false` | `VERIFIED` |
| **`rolbypassrls`** | `true` (member of `neon_superuser`) | **`false`** | `VERIFIED` |
| **`rolcreaterole` / `rolcreatedb`** | `true` / `true` | **`false` / `false`** | `VERIFIED` |
| **`rolcanlogin`** | `true` | **`true`** | `VERIFIED` |
| **Owner of `simulation_runs` / `auth_audit_logs` / `provider_registry`** | `true` (`tableowner`) | **`false`** | `VERIFIED` |
| **Schema `public` Privileges** | Database owner | `USAGE` only (`CREATE` revoked from `PUBLIC`) | `VERIFIED` |
| **Table Privileges (`monsoonverse_app`)** | Full owner privileges | `simulation_runs`: `SELECT, INSERT, UPDATE, DELETE` + seq; `auth_audit_logs`: `INSERT, SELECT` + seq; `provider_registry`: `SELECT` only (`TRUNCATE`/`TRIGGER`/`REFERENCES`/`DDL` omitted) | `VERIFIED` |
| **DDL Attempt on Runtime Role** | Permitted | Rejected (`psycopg.Error` InsufficientPrivilege) | `VERIFIED` |

---

## 2. RLS Configuration & Runtime Connection Separation (`backend/db.py`)

- **`simulation_runs` RLS Status:** `relrowsecurity = true` (`ENABLE ROW LEVEL SECURITY`) AND `relforcerowsecurity = true` (`FORCE ROW LEVEL SECURITY`) verified live on Neon.
- **Policies Verified:** `simulation_runs_owner_select`, `simulation_runs_owner_insert`, `simulation_runs_owner_update`, `simulation_runs_owner_delete`, using `NULLIF(current_setting('app.current_user_id', true), '')` so missing or empty identity variables never satisfy `owner_id` equality.
- **Runtime vs Admin Separation ([backend/db.py](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/db.py)):**
  - `get_app_database_url()` resolves `NEON_APP_DATABASE_URL` / `DATABASE_APP_URL`. In **`MONSOONVERSE_ENV=production`**, it returns `None` rather than falling back to `DATABASE_URL` / `neondb_owner` (`get_db_status()` reports `"mode": "blocked-missing-app-role"`).
  - `get_admin_database_url()` resolves `DATABASE_ADMIN_URL` / `DATABASE_URL` exclusively for explicit migration helpers (`run_admin_migrations`).
  - `ensure_schema()` uses read-only `to_regclass('public.simulation_runs')` on runtime connections and never issues DDL through `monsoonverse_app`.
  - Live FastAPI `/api/system-status` confirms: `role: "monsoonverse_app"`, `rolsuper: false`, `rolbypassrls: false`, `is_table_owner: false`, `rls_enforced_for_role: true`, `dedicated_app_role_configured: true`.

---

## 3. Live Multi-Tenant RLS Integration Test Results (`test_live_neon_monsoonverse_app_rls_isolation`)

Executed live against Neon `neondb` connecting directly as **`monsoonverse_app`** with a bounded `max_size=1` `ConnectionPool` and verified cleanup removing only the two synthetic test IDs in `finally:` (preserving all 7 baseline rows):

| # | Assertion | Verification Method | Status |
|---|---|---|---|
| 1 | User A accesses permitted User A private record | `db.get_simulation_run(id_a, owner_id='rls-test-user-a')` | `VERIFIED` |
| 2 | User B accesses permitted User B private record | `db.get_simulation_run(id_b, owner_id='rls-test-user-b')` | `VERIFIED` |
| 3 | User A cannot `SELECT` User B's private record | Raw SQL `SELECT` as `monsoonverse_app` under `SET LOCAL app.current_user_id = 'rls-test-user-a'` returned `None` (`0` rows) | `VERIFIED` |
| 4 | User A cannot `UPDATE` User B's private record | Raw SQL `UPDATE` as `monsoonverse_app` affected `0` rows (`rowcount == 0`) | `VERIFIED` |
| 5 | User A cannot `DELETE` User B's private record | Raw SQL `DELETE` as `monsoonverse_app` affected `0` rows (`rowcount == 0`) | `VERIFIED` |
| 6 | Missing / empty identity reveals zero protected records | Raw SQL `SELECT` with `app.current_user_id` unset (`''`) returned `[]` | `VERIFIED` |
| 7 | Expired / invalid JWT cannot establish DB context | Rejected at HTTP `401` inside `auth.verify_bearer_token` prior to pool checkout | `VERIFIED LOCALLY ONLY` *(mock JWKS/RSA)* |
| 8 | Pooled connection reuse (`max_size=1`) cannot leak User A's identity | Sequential checkout on identical physical connection verified `(current_setting('app.current_user_id', true) or '') == ''` and `[]` private rows | `VERIFIED` |
| 9 | Admin / background operations documented separately | Admin migrations & cleanup use `get_admin_database_url()`; API non-admin routes strictly use `is_admin=principal.is_admin` (`False` for normal users) | `VERIFIED` |

---

## 4. Migration Safety & Rollback Review

- **Migrations Applied Live:** `001_phase1_security_rls.sql` (schema + RLS) and `002_phase1_1_app_role_grants.sql` (`monsoonverse_app` non-login base role + least-privilege grants + tightened `NULLIF` policies). Both scripts use idempotent DDL (`ADD COLUMN IF NOT EXISTS`, `DROP POLICY IF EXISTS`, `DO $$ ... IF NOT EXISTS`).
- **Lock & Availability Risk:** `ALTER TABLE ... ENABLE/FORCE ROW LEVEL SECURITY` takes a brief `ACCESS EXCLUSIVE` lock on `simulation_runs` (~tens of ms on small metadata tables); `CREATE POLICY` / `GRANT` / `REVOKE` require brief metadata locks. Safe on low-volume metadata tables, best scheduled in maintenance windows at high traffic.
- **Rollback Files:** `001_phase1_security_rls_down.sql` and `002_phase1_1_app_role_grants_down.sql` reverse grants and policies without credentials (`DROP ROLE` is intentionally left manual after active sessions drain). *Note: Downward rollbacks were verified by static SQL assertions (`SQL_CI_ASSERTIONS_OK`); intentionally NOT executed destructively against the configured Neon DB.*
- **External Ops Setup Note:** In deployment secrets (Vercel / Cloud Run / Render / Fly), set **`DATABASE_APP_URL`** to the `monsoonverse_app` connection string (never `neondb_owner`), and store **`DATABASE_ADMIN_URL`** exclusively in your migration/ops runner secret manager. Zero passwords exist in SQL files or Python source.
