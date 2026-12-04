# STAGE 2.1O — `auth_audit_logs` PRIVILEGE ROOT-CAUSE REPORT

**Target Table**: `public.auth_audit_logs` (Neon `neondb`, `PostgreSQL 18.7`)
**Root Cause**: **Direct `GRANT SELECT, INSERT, UPDATE, DELETE` from `neondb_owner` to `monsoonverse_app` on `public.auth_audit_logs`** (`relacl`: `monsoonverse_app=arwd/neondb_owner`), overriding Migration `002`'s narrower `INSERT, SELECT` grant.

---

## 1. Live Neon Catalog Evidence (Read-Only)
- **Ownership (`pg_class`)**: `relowner = 16393` (`neondb_owner`). `monsoonverse_app` does **not** own `auth_audit_logs`.
- **Direct ACL (`aclexplode(relacl)`)**:
  - `neondb_owner` → `monsoonverse_app`: `SELECT`, `INSERT`, `UPDATE`, `DELETE` (`is_grantable = False`).
  - `PUBLIC`: **No** ACL entry.
  - Column ACLs (`pg_attribute.attacl`): **None**.
- **Role Properties & Inheritance (`pg_roles`, `pg_auth_members`)**:
  - `monsoonverse_app`: `rolsuper=False, rolinherit=False, rolcreaterole=False, rolcreatedb=False, rolcanlogin=True, rolbypassrls=False`.
  - Membership: `neondb_owner` is a member/admin of `monsoonverse_app`, **not** vice versa — `monsoonverse_app` inherits **zero** privileges from `neondb_owner`.
- **Default ACLs (`pg_default_acl`)**: Only `cloud_admin` → `neon_superuser` defaults exist (none for `monsoonverse_app`).
- **Effective Privileges (`has_table_privilege` / `has_sequence_privilege`)**:
  - `SELECT=True, INSERT=True, UPDATE=True, DELETE=True, TRUNCATE=False, REFERENCES=False, TRIGGER=False`
  - `auth_audit_logs_id_seq`: `USAGE=True, SELECT=True, UPDATE=False`.
- **Backend Usage Audit**: Searching `backend/`, `scripts/`, `db/`, `tests/` confirmed **zero** `UPDATE`, `DELETE`, or retention-cleanup statements against `auth_audit_logs`; it is strictly an append-only security log (`INSERT`, `SELECT` only, no RLS required).
