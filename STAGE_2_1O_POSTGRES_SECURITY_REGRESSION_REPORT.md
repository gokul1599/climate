# STAGE 2.1O — POSTGRESQL SECURITY REGRESSION REPORT

**Test Coverage**:
1. [`tests/test_stage2_1o_audit_log_privileges.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/tests/test_stage2_1o_audit_log_privileges.py) & [`tests/test_stage2_1n_ci_and_migrations.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/tests/test_stage2_1n_ci_and_migrations.py): Passed locally (`171 passed in 217.71s`).
2. [`.github/workflows/ci.yml`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/.github/workflows/ci.yml) (`Database Migration Validation` job, `postgres:18` service container):
   - Applies `db/schema.sql` + `001` → `013` with `psql -v ON_ERROR_STOP=1`.
   - Re-runs `011`, `012`, and `013` with `ON_ERROR_STOP=1`.
   - Simulates broad `GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.auth_audit_logs TO monsoonverse_app` drift, re-applies `013`, and verifies:
     - `monsoonverse_app` is **not** table owner.
     - `has_table_privilege` = `True` for `SELECT`, `INSERT`; `False` for `UPDATE`, `DELETE`, `TRUNCATE`, `REFERENCES`, `TRIGGER`.
     - `has_sequence_privilege` (`USAGE`) = `True` on `auth_audit_logs_id_seq`.
     - `SET ROLE monsoonverse_app`: `INSERT` and `SELECT` succeed; `UPDATE` and `DELETE` fail with `insufficient_privilege`.
   - Runs `010_down` → `001_down` in `mv_down_test`.

**Execution Boundary**: `GITHUB_MIGRATION_CI_PENDING` — local Docker/PostgreSQL daemon is unavailable in this sandbox, and `ci.yml` has not yet been pushed to GitHub.
