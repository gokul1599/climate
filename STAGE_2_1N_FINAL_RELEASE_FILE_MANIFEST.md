# STAGE 2.1N — FINAL RELEASE FILE MANIFEST

**Projected PR Scope (`origin/main...HEAD` + Approved Local Delta)**: **`561` unique paths** (`522` committed + `39` net-new untracked; all `11` meaningful local tracked modifications overlap `origin/main...HEAD`).
**Approved Selective-Staging Manifest**: **`50` local files** (`11` tracked + `39` untracked).
**Excluded**: **`88`** WSL2 CRLF-only working-tree files (`git diff --ignore-cr-at-eol --name-only` omits all `88`).

---

## 1. Meaningful Tracked Modifications (`11` Files — INCLUDE)
1. `.github/workflows/ci.yml` *(added in Stage 2.1N: SHA-pinned actions + `Database Migration Validation` PG18 job)*
2. `backend/providers/ghcn_observation_adapter.py`
3. `backend/providers/wmo_synop_precip_adapter.py`
4. `backend/providers/ecmwf_grib_decoder.py`
5. `backend/forecast_matcher.py`
6. `backend/ensemble_engine.py`
7. `backend/worker_cli.py`
8. `backend/worker_scheduler.py`
9. `dashboard/src/pages/ForecastTrustCenterPage.tsx`
10. `tests/test_stage2_1e_precip_and_worker.py`
11. `STAGE_2_COMPLETION_TRACKER.md`

---

## 2. Untracked Release Files (`39` Files — INCLUDE)
- **Workflow, Migration & Tests (`8`)**: `.github/workflows/monsoonverse-forecast-ingestion.yml`, `db/migrations/013_auth_audit_logs_append_only_privileges.sql`, `tests/test_stage2_1f_worker_and_precip_audit.py`, `tests/test_stage2_1g_resilience_and_ens_tp.py`, `tests/test_stage2_1h_autonomous_accumulation.py`, `tests/test_stage2_1j_release_security.py`, `tests/test_stage2_1n_ci_and_migrations.py`, `tests/test_stage2_1o_audit_log_privileges.py`
- **Stage 2.1F–2.1J Docs (`10`)**: `STAGE_2_1F_ALWAYS_ON_WORKER_AND_PRECIPITATION_VERIFICATION_REPORT.md`, `STAGE_2_1G_WORKER_RESILIENCE_ENS_PRECIPITATION_REPORT.md`, `STAGE_2_1H_AUTONOMOUS_FORECAST_ACCUMULATION_REPORT.md`, `STAGE_2_1I_GITHUB_ACTIONS_SECRET_INVENTORY.md`, `STAGE_2_1I_OWNER_ACTIVATION_CHECKLIST.md`, `STAGE_2_1I_RELEASE_READINESS_AND_ACTIVATION_REPORT.md`, `STAGE_2_1J_EXACT_RELEASE_FILE_MANIFEST.md`, `STAGE_2_1J_OWNER_ACTIVATION_CHECKLIST.md`, `STAGE_2_1J_PUBLICATION_PACKAGE.md`, `STAGE_2_1J_RELEASE_SECURITY_AND_ACTIVATION_REPORT.md`
- **Stage 2.1K Audit Docs (`4`)**: `STAGE_2_1K_FULL_BRANCH_INTEGRATION_AUDIT.md`, `STAGE_2_1K_PULL_REQUEST_SCOPE_MANIFEST.md`, `STAGE_2_1K_GIT_HYGIENE_AND_WORKTREE_AUDIT.md`, `STAGE_2_1K_PRE_PUBLICATION_BLOCKER_REGISTER.md`
- **Stage 2.1L Final Package Docs (`4`)**: `STAGE_2_1L_FINAL_RELEASE_FILE_MANIFEST.md`, `STAGE_2_1L_PR_INTEGRATION_STRATEGY.md`, `STAGE_2_1L_FINAL_OWNER_ACTIVATION_CHECKLIST.md`, `STAGE_2_1L_RELEASE_BLOCKER_REGISTER.md`
- **Stage 2.1M Governance & Parity Docs (`4`)**: `STAGE_2_1M_MAIN_BRANCH_GOVERNANCE_PLAN.md`, `STAGE_2_1M_NEON_MIGRATION_PARITY_AUDIT.md`, `STAGE_2_1M_PROJECTED_PR_SCOPE_REPORT.md`, `STAGE_2_1M_FINAL_MERGE_GATE.md`
- **Stage 2.1N Final Hardening & Activation Docs (`5`)**: `STAGE_2_1N_CI_SUPPLY_CHAIN_HARDENING_REPORT.md`, `STAGE_2_1N_FULL_MIGRATION_VALIDATION_REPORT.md`, `STAGE_2_1N_RLS_SECURITY_CLASSIFICATION_MATRIX.md`, `STAGE_2_1N_FINAL_OWNER_ACTIVATION_PACKAGE.md`, `STAGE_2_1N_FINAL_RELEASE_FILE_MANIFEST.md`
- **Stage 2.1O Audit-Log Remediation & CI Status Docs (`4`)**: `STAGE_2_1O_AUTH_AUDIT_LOG_PRIVILEGE_ROOT_CAUSE_REPORT.md`, `STAGE_2_1O_APPEND_ONLY_AUDIT_LOG_REMEDIATION.md`, `STAGE_2_1O_POSTGRES_SECURITY_REGRESSION_REPORT.md`, `STAGE_2_1O_FINAL_RELEASE_AND_CI_STATUS.md`
