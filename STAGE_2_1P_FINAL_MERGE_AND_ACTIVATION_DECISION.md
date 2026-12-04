# STAGE 2.1P — FINAL MERGE & ACTIVATION DECISION

**Final Status**: **`OWNER_PUBLICATION_ACTION_REQUIRED`**
*(Alongside `NEON_SECURITY_REMEDIATION_PENDING`, `BRANCH_GOVERNANCE_PENDING`, and `GITHUB_MIGRATION_CI_PENDING`.)*

---

## 1. Separated Readiness Decisions
- **Code Merge Readiness**: **Not yet mergeable** — local Stage 2.1N/2.1O release delta (`50` files; `561` projected PR paths) is uncommitted/unpushed, no PR exists, `Database Migration Validation` CI has not executed on GitHub, and `main` branch protection is disabled (`protected = false`, rulesets `[]`).
- **Live Database Readiness**: **Remediation pending** — `public.auth_audit_logs` in Neon still grants `UPDATE` and `DELETE` to `monsoonverse_app` until the owner executes [`db/migrations/013_auth_audit_logs_append_only_privileges.sql`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/db/migrations/013_auth_audit_logs_append_only_privileges.sql) with an authorized admin/owner role.
- **Worker Activation Readiness**: **Not yet active** — `.github/workflows/monsoonverse-forecast-ingestion.yml` is local-only and `6` repository secrets (`DATABASE_URL`, `MONSOONVERSE_S3_BUCKET`, `AWS_ENDPOINT_URL_S3`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`) remain unconfigured/unverified on GitHub.
- **Scientific Forecast Readiness**: **Deferred** — all `6` populations remain below `>= 30` cycles / `>= 120` pairs; Brier score, CRPS, calibration, and production skill remain unvalidated; `HOST_NOT_PROVISIONED`.

---

## 2. Exact Required Owner Actions (In Order)
1. Selectively stage, commit, and push the approved manifest from [`STAGE_2_1N_FINAL_OWNER_ACTIVATION_PACKAGE.md`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/STAGE_2_1N_FINAL_OWNER_ACTIVATION_PACKAGE.md) (never `git add -A`; exclude the `88` CRLF-only files; also include the `3` new `STAGE_2_1P_*.md` reports if desired).
2. Open one PR `feature/conversational-location-explorer` → `main` on `https://github.com/gokul1599/climate`.
3. Verify all `3` GitHub Actions CI checks pass on the PR head SHA (`Backend & Contract Verification`, `Frontend Typecheck, Unit Tests & Production Build`, `Database Migration Validation`).
4. Configure `main` branch protection (`0` approvals for solo owner, `strict: true` required checks matching the 3 exact CI check names, conversation resolution, no force push/deletion).
5. Apply `db/migrations/013_auth_audit_logs_append_only_privileges.sql` to live Neon using `neondb_owner` (or authorized admin role) and re-verify `has_table_privilege('monsoonverse_app', 'public.auth_audit_logs', 'UPDATE'/'DELETE') = false`.
6. Merge the PR to `main`, configure the `6` repository secrets, run one `workflow_dispatch` smoke test, and observe one `schedule` cron run (`23 4,10,16,22 * * *` UTC).
