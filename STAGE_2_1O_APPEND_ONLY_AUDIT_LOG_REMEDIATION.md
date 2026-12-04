# STAGE 2.1O — APPEND-ONLY AUDIT LOG REMEDIATION

**Forward-Only Migration**: [`db/migrations/013_auth_audit_logs_append_only_privileges.sql`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/db/migrations/013_auth_audit_logs_append_only_privileges.sql)
**Neon Execution Status**: **Not executed against Neon** (per Stage 2.1O safety boundary; ready for owner/post-merge migration run).

---

## 1. Remediation Design
- **Idempotent & Role-Safe**: Uses `DO $$ ... END $$;` checking `pg_roles` for `monsoonverse_app` and `pg_class` for `public.auth_audit_logs` / `public.auth_audit_logs_id_seq`.
- **Ownership Guard**: Raises an exception if `monsoonverse_app` owns `auth_audit_logs`.
- **Privilege Enforcement**:
  - `REVOKE ALL ON TABLE public.auth_audit_logs FROM PUBLIC;`
  - `REVOKE UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER ON TABLE public.auth_audit_logs FROM monsoonverse_app;`
  - `GRANT INSERT, SELECT ON TABLE public.auth_audit_logs TO monsoonverse_app;`
  - `REVOKE UPDATE ON SEQUENCE public.auth_audit_logs_id_seq FROM monsoonverse_app;`
  - `GRANT USAGE, SELECT ON SEQUENCE public.auth_audit_logs_id_seq TO monsoonverse_app;`
- **Forward-Only Policy**: No `_down.sql` file is created so no rollback script can restore `UPDATE`/`DELETE` on `auth_audit_logs`. Recovery uses a reviewed forward-fix migration or Neon point-in-time branch restore.
