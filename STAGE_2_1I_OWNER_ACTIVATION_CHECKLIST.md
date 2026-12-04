# STAGE 2.1I — OWNER-GATED ACTIVATION CHECKLIST

> **Authorization Boundary:** No commits, pushes, pull requests, merges to `main`, GitHub secret mutations, or billing changes have been executed automatically. Follow these exact owner-controlled steps in order.

---

## Step 1 — Review Clean Diff & Stage Only Release Files (Do NOT `git add -A`)
Because the Windows/WSL working tree contains CRLF line-ending noise on untouched `artifacts/*.json`, `docs/*.md`, and `ml/*.py` files, stage **only** the verified release files (`10` modified + `8` new files):

```bash
git status --short
git diff --ignore-all-space --stat
```

### Proposed 4-Commit Plan (on `feature/conversational-location-explorer`)
1. **Commit 1 — Stage 2.1G Worker Resilience, India SYNOP & ENS `tp` Coverage**:
   `git add backend/providers/ghcn_observation_adapter.py backend/providers/wmo_synop_precip_adapter.py backend/providers/ecmwf_grib_decoder.py backend/forecast_matcher.py backend/ensemble_engine.py`
2. **Commit 2 — Stage 2.1H Subprocess Cancellation & Missed-Cycle Recovery**:
   `git add backend/worker_cli.py backend/worker_scheduler.py`
3. **Commit 3 — GitHub Actions Scheduled Workflow & Trust Center UI**:
   `git add .github/workflows/monsoonverse-forecast-ingestion.yml dashboard/src/pages/ForecastTrustCenterPage.tsx`
4. **Commit 4 — Regression Tests, Tracker & Stage Reports**:
   `git add tests/test_stage2_1e_precip_and_worker.py tests/test_stage2_1f_worker_and_precip_audit.py tests/test_stage2_1g_resilience_and_ens_tp.py tests/test_stage2_1h_autonomous_accumulation.py STAGE_2_COMPLETION_TRACKER.md STAGE_2_1F_*.md STAGE_2_1G_*.md STAGE_2_1H_*.md STAGE_2_1I_*.md`

---

## Step 2 — Push Feature Branch & Open Pull Request (`feature/conversational-location-explorer` → `main`)
1. Push: `git push origin feature/conversational-location-explorer`
2. Open PR targeting `main` on `https://github.com/gokul1599/climate` using the PR title and description in [`STAGE_2_1I_RELEASE_READINESS_AND_ACTIVATION_REPORT.md`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/STAGE_2_1I_RELEASE_READINESS_AND_ACTIVATION_REPORT.md).
3. Verify `MonsoonVerse CI` passes on the PR.

---

## Step 3 — Merge PR to `main`
- Merge only after CI checks pass and you have reviewed `.github/workflows/monsoonverse-forecast-ingestion.yml` (`permissions: contents: read`, `cancel-in-progress: false`, SHA-pinned actions).
- **Why `main` is required:** GitHub Actions `schedule:` triggers only execute from the repository's default branch (`main`).

---

## Step 4 — Configure the 6 GitHub Repository Secrets
In `https://github.com/gokul1599/climate/settings/secrets/actions`, add:
- [ ] `DATABASE_URL` (least-privileged `monsoonverse_app` role)
- [ ] `MONSOONVERSE_S3_BUCKET` (`monsoonverse-artifacts`)
- [ ] `AWS_ENDPOINT_URL_S3`
- [ ] `AWS_REGION`
- [ ] `AWS_ACCESS_KEY_ID`
- [ ] `AWS_SECRET_ACCESS_KEY`

---

## Step 5 — Verify Workflow Visibility & Run Manual Smoke Test (`workflow_dispatch`)
1. Open `https://github.com/gokul1599/climate/actions` and confirm **MonsoonVerse Autonomous Forecast Accumulation** is listed and enabled.
2. Trigger **Run workflow** (`workflow_dispatch`) from `main`.
3. Verify the job summary shows:
   - `ecCodes` installed and `--health` passed
   - Terminal status `COMPLETED` or `PARTIAL_SUCCESS` (no secret leakage in logs)
   - Neon `worker_heartbeats` updated with `worker_id = gha-<run_id>` and `worker_locks` released.

---

## Step 6 — Verify Autonomous Cron Execution (`23 4,10,16,22 * * *`)
- Wait for the next scheduled UTC run (`04:23`, `10:23`, `16:23`, or `22:23 UTC`) and confirm a `schedule`-triggered run appears in Actions and persists new cycles in Neon (`forecast_point_series`, `ensemble_member_forecasts`, `weather_observations`).
- Only after observing a real `schedule`-triggered run should `SCHEDULED_EXECUTION_VERIFIED` be claimed.
