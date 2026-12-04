# STAGE 2.1P — LIVE AUDIT-LOG SECURITY VERIFICATION

**Neon Security Status**: **`NEON_SECURITY_REMEDIATION_PENDING`** *(Migration `013` has **not** been applied to live Neon yet.)*

---

## 1. Live Neon Catalog Inspection (`public.auth_audit_logs`, Read-Only)
- **Ownership (`pg_class`)**: `relowner = 16393` (`neondb_owner`), `relrowsecurity = False`, `relforcerowsecurity = False`. `monsoonverse_app` does **not** own `auth_audit_logs`.
- **Direct ACL (`aclexplode(relacl)`)**:
  - `relacl_text`: `{neondb_owner=arwdDxtm/neondb_owner,monsoonverse_app=arwd/neondb_owner}`
  - `neondb_owner` → `monsoonverse_app`: `SELECT`, `INSERT`, **`UPDATE`**, **`DELETE`** (`is_grantable = False`).
  - `PUBLIC`: No ACL entry.
- **Role Properties & Inheritance (`pg_roles`, `pg_auth_members`)**:
  - `monsoonverse_app`: `rolsuper=False, rolinherit=False, rolcreaterole=False, rolcreatedb=False, rolcanlogin=True, rolbypassrls=False`.
  - Membership: `neondb_owner` is a member/admin of `monsoonverse_app` (`inherit_option=False, admin_option=True`), **not** vice versa — zero inherited privileges.
- **Default ACLs (`pg_default_acl`)**: Only `cloud_admin` → `neon_superuser` defaults exist.
- **Effective Privileges (`has_table_privilege` / `has_sequence_privilege`)**:
  - `SELECT=True, INSERT=True, UPDATE=True, DELETE=True, TRUNCATE=False, REFERENCES=False, TRIGGER=False`
  - `auth_audit_logs_id_seq`: `USAGE=True, SELECT=True, UPDATE=False`.

---

## 2. Migration Record Distinction
- [`db/migrations/013_auth_audit_logs_append_only_privileges.sql`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/db/migrations/013_auth_audit_logs_append_only_privileges.sql) exists in the local repository and is validated by [`tests/test_stage2_1o_audit_log_privileges.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/tests/test_stage2_1o_audit_log_privileges.py), but has **not** yet been executed in GitHub CI or applied to live Neon (`NEON_SECURITY_REMEDIATION_PENDING`).
- No `schema_migrations` ledger table exists in Neon, so historical migration execution order cannot be proved from a ledger.
