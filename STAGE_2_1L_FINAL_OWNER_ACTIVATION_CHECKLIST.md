# STAGE 2.1L — FINAL OWNER ACTIVATION CHECKLIST

*(Replaces [`STAGE_2_1J_OWNER_ACTIVATION_CHECKLIST.md`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/STAGE_2_1J_OWNER_ACTIVATION_CHECKLIST.md).)*

---

## 1. Pre-Commit Scope & Hygiene Rules
- **Committed Branch Scope (`origin/main...HEAD`)**: `522` files (`11` commits, `+77,485 / -1,769` lines, `7` binaries = `21.73 MB`).
- **Local Release Delta**: **`33` files** (`10` meaningful tracked modifications + `23` untracked files) per [`STAGE_2_1L_FINAL_RELEASE_FILE_MANIFEST.md`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/STAGE_2_1L_FINAL_RELEASE_FILE_MANIFEST.md).
- **Deliberately Excluded**: `88` WSL2 CRLF-only working-tree files and `.env` (gitignored). **Never run `git add -A` or `git add .`**.

---

## 2. Exact Selective Staging & Push Commands (Owner-Executed)

```powershell
# Run from repo root on Windows PowerShell (or explicitly list all 33 paths)
git add `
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
  tests/test_stage2_1f_worker_and_precip_audit.py `
  tests/test_stage2_1g_resilience_and_ens_tp.py `
  tests/test_stage2_1h_autonomous_accumulation.py `
  tests/test_stage2_1j_release_security.py `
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
  STAGE_2_1L_RELEASE_BLOCKER_REGISTER.md

git diff --cached --stat   # Verify exactly 33 files staged
git diff --cached --check  # Verify exit code 0
git commit -m "Release MonsoonVerse platform integration and autonomous forecast ingestion (Stages 2.1F-2.1L)"
git push origin feature/conversational-location-explorer
```

---

## 3. PR, Merge, Secret Configuration & Activation Sequence
1. **Open Single Comprehensive PR**: `feature/conversational-location-explorer` → `main` on `https://github.com/gokul1599/climate` (Option A).
2. **Verify Required CI & Reviews**: Confirm `MonsoonVerse CI` passes (`.github/workflows/ci.yml`), verify `001`–`012` migrations (`53` Neon tables already applied), and confirm `monsoonverse-forecast-ingestion.yml` has `if: github.ref == 'refs/heads/main' && ...`, `permissions: contents: read`, `cancel-in-progress: false`, and SHA-pinned actions.
3. **Merge PR to `main`**: Required before GitHub Actions can schedule cron runs (`23 4,10,16,22 * * *` UTC = `09:53, 15:53, 21:53, 03:53` IST) or expose `workflow_dispatch` on `main`.
4. **Configure 6 Repository Secrets** (`Settings → Secrets and variables → Actions`):
   - `DATABASE_URL` (least-privileged `monsoonverse_app` role)
   - `MONSOONVERSE_S3_BUCKET`
   - `AWS_ENDPOINT_URL_S3`
   - `AWS_REGION`
   - `AWS_ACCESS_KEY_ID`
   - `AWS_SECRET_ACCESS_KEY`
5. **Manual `workflow_dispatch` Smoke Test on `main`**: Trigger **MonsoonVerse Autonomous Forecast Accumulation** on `main` and verify runner startup, `ecCodes`, Neon DB/S3 persistence (`worker_heartbeats`, `forecast_ingestion_jobs`, `forecast_point_series`), lock release, and zero secret leaks.
6. **Scheduled Cron Verification**: Observe at least one `schedule`-triggered run (`04:23`, `10:23`, `16:23`, or `22:23 UTC`) before claiming `SCHEDULED_EXECUTION_VERIFIED`.

---

## 4. Rollback & Failure Response
- **Workflow / Ingestion Failure**: Disable the workflow in GitHub Actions UI or revert the PR commit; worker subprocess `killpg` + `--lock-ttl-seconds 1200` prevent orphan writes and stale locks.
- **Database Rollback**: `001`–`010` include `_down.sql` scripts; `011` and `012` are additive up-only (`CREATE TABLE IF NOT EXISTS`) and require manual `DROP TABLE` or Neon point-in-time branch restore if rollback is ever needed.
- **Remaining Scientific & Operational Limitations**: All 6 populations remain below `>= 30` cycles / `>= 120` pairs (`CALIBRATION_DEFERRED`; Brier/CRPS/skill validation deferred); scheduled GitHub Actions batch runs are **not** equivalent to an always-on production host (`HOST_NOT_PROVISIONED`).
