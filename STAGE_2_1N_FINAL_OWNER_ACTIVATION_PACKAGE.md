# STAGE 2.1N — FINAL OWNER ACTIVATION PACKAGE

**Final Status**: **`FINAL_RELEASE_READY_WITH_DOCUMENTED_LIMITATIONS`**
*(Supersedes all prior owner checklists. Execute in exact order; never use `git add -A`.)*

---

## 1. Exact Selective Staging, Commit & Push (Owner-Executed)

Run from `C:\Users\gokul\OneDrive\Documents\projects\Yugaantar-Track2\MonsoonVerse` on Windows PowerShell:

```powershell
# Stage 2.1O: Stage exactly 50 files (11 meaningful tracked modifications + 39 untracked release files)
git add `
  .github/workflows/ci.yml `
  backend/providers/ghcn_observation_adapter.py `
  backend/providers/wmo_synop_precip_adapter.py `
  backend/providers/ecmwf_grib_decoder.py `
  backend/forecast_matcher.py `
  backend/ensemble_engine.py `
  backend/worker_cli.py `
  backend/worker_scheduler.py `
  dashboard/src/pages/ForecastTrustCenterPage.tsx `
  tests/test_stage2_1e_precip_and_worker.py `
  STAGE_2_COMPLETION_TRACKER.md `
  .github/workflows/monsoonverse-forecast-ingestion.yml `
  db/migrations/013_auth_audit_logs_append_only_privileges.sql `
  tests/test_stage2_1f_worker_and_precip_audit.py `
  tests/test_stage2_1g_resilience_and_ens_tp.py `
  tests/test_stage2_1h_autonomous_accumulation.py `
  tests/test_stage2_1j_release_security.py `
  tests/test_stage2_1n_ci_and_migrations.py `
  tests/test_stage2_1o_audit_log_privileges.py `
  STAGE_2_1F_ALWAYS_ON_WORKER_AND_PRECIPITATION_VERIFICATION_REPORT.md `
  STAGE_2_1G_WORKER_RESILIENCE_ENS_PRECIPITATION_REPORT.md `
  STAGE_2_1H_AUTONOMOUS_FORECAST_ACCUMULATION_REPORT.md `
  STAGE_2_1I_GITHUB_ACTIONS_SECRET_INVENTORY.md `
  STAGE_2_1I_OWNER_ACTIVATION_CHECKLIST.md `
  STAGE_2_1I_RELEASE_READINESS_AND_ACTIVATION_REPORT.md `
  STAGE_2_1J_EXACT_RELEASE_FILE_MANIFEST.md `
  STAGE_2_1J_OWNER_ACTIVATION_CHECKLIST.md `
  STAGE_2_1J_PUBLICATION_PACKAGE.md `
  STAGE_2_1J_RELEASE_SECURITY_AND_ACTIVATION_REPORT.md `
  STAGE_2_1K_FULL_BRANCH_INTEGRATION_AUDIT.md `
  STAGE_2_1K_PULL_REQUEST_SCOPE_MANIFEST.md `
  STAGE_2_1K_GIT_HYGIENE_AND_WORKTREE_AUDIT.md `
  STAGE_2_1K_PRE_PUBLICATION_BLOCKER_REGISTER.md `
  STAGE_2_1L_FINAL_RELEASE_FILE_MANIFEST.md `
  STAGE_2_1L_PR_INTEGRATION_STRATEGY.md `
  STAGE_2_1L_FINAL_OWNER_ACTIVATION_CHECKLIST.md `
  STAGE_2_1L_RELEASE_BLOCKER_REGISTER.md `
  STAGE_2_1M_MAIN_BRANCH_GOVERNANCE_PLAN.md `
  STAGE_2_1M_NEON_MIGRATION_PARITY_AUDIT.md `
  STAGE_2_1M_PROJECTED_PR_SCOPE_REPORT.md `
  STAGE_2_1M_FINAL_MERGE_GATE.md `
  STAGE_2_1N_CI_SUPPLY_CHAIN_HARDENING_REPORT.md `
  STAGE_2_1N_FULL_MIGRATION_VALIDATION_REPORT.md `
  STAGE_2_1N_RLS_SECURITY_CLASSIFICATION_MATRIX.md `
  STAGE_2_1N_FINAL_OWNER_ACTIVATION_PACKAGE.md `
  STAGE_2_1N_FINAL_RELEASE_FILE_MANIFEST.md `
  STAGE_2_1O_AUTH_AUDIT_LOG_PRIVILEGE_ROOT_CAUSE_REPORT.md `
  STAGE_2_1O_APPEND_ONLY_AUDIT_LOG_REMEDIATION.md `
  STAGE_2_1O_POSTGRES_SECURITY_REGRESSION_REPORT.md `
  STAGE_2_1O_FINAL_RELEASE_AND_CI_STATUS.md

git diff --cached --stat   # Confirm 50 files staged
git diff --cached --check  # Confirm exit code 0
git commit -m "Release MonsoonVerse platform integration, CI hardening & autonomous ingestion (Stages 2.1F-2.1N)"
git push origin feature/conversational-location-explorer
```

---

## 2. Safe PR, Branch Protection & Activation Sequence
1. Open **one comprehensive PR**: `feature/conversational-location-explorer` → `main` on `https://github.com/gokul1599/climate` (`555` unique projected paths).
2. Wait for all `3` GitHub Actions CI checks to pass on the PR:
   - `Backend & Contract Verification`
   - `Frontend Typecheck, Unit Tests & Production Build`
   - `Database Migration Validation`
3. Configure `main` branch protection (`Settings → Branches → Add branch protection rule`):
   - Require a pull request before merging (`0` required approvals for solo owner)
   - Require status checks to pass (`strict: true`): select `Backend & Contract Verification`, `Frontend Typecheck, Unit Tests & Production Build`, and `Database Migration Validation` (once confirmed green on the PR)
   - Require conversation resolution before merging
   - Disallow force pushes & branch deletions; do not enable unnecessary bypasses.
4. Review [`STAGE_2_1N_FULL_MIGRATION_VALIDATION_REPORT.md`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/STAGE_2_1N_FULL_MIGRATION_VALIDATION_REPORT.md) and [`STAGE_2_1N_RLS_SECURITY_CLASSIFICATION_MATRIX.md`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/STAGE_2_1N_RLS_SECURITY_CLASSIFICATION_MATRIX.md), then merge the PR to `main`.
5. Configure the `6` repository secrets (`DATABASE_URL`, `MONSOONVERSE_S3_BUCKET`, `AWS_ENDPOINT_URL_S3`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`).
6. Run **one** manual `workflow_dispatch` on `main` for **MonsoonVerse Autonomous Forecast Accumulation**, verify Neon/S3 persistence and lock release, then observe **one** `schedule` cron run (`23 4,10,16,22 * * *` UTC = `09:53, 15:53, 21:53, 03:53` IST).
