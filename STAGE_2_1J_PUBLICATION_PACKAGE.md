# STAGE 2.1J — OWNER-GATED PUBLICATION PACKAGE

- **Branch**: `feature/conversational-location-explorer` (target: `main`)
- **Local HEAD SHA**: `5a3abf997ecfdd1f55190ed497e579318321be69`
- **Remote Feature SHA**: `5a3abf997ecfdd1f55190ed497e579318321be69`
- **`origin/main` SHA**: `b42329875f1e8b5544d8cf694329d4ecb4123d43` (`11` commits ahead, `0` behind)

---

## 1. Exact Selective Staging Commands (NEVER `git add -A`)

```bash
# Stage List A (10 meaningful tracked files)
git add \
  backend/providers/ghcn_observation_adapter.py \
  backend/providers/wmo_synop_precip_adapter.py \
  backend/providers/ecmwf_grib_decoder.py \
  backend/forecast_matcher.py \
  backend/ensemble_engine.py \
  backend/worker_cli.py \
  backend/worker_scheduler.py \
  dashboard/src/pages/ForecastTrustCenterPage.tsx \
  tests/test_stage2_1e_precip_and_worker.py \
  STAGE_2_COMPLETION_TRACKER.md

# Stage List B (15 new release files)
git add \
  .github/workflows/monsoonverse-forecast-ingestion.yml \
  tests/test_stage2_1f_worker_and_precip_audit.py \
  tests/test_stage2_1g_resilience_and_ens_tp.py \
  tests/test_stage2_1h_autonomous_accumulation.py \
  tests/test_stage2_1j_release_security.py \
  STAGE_2_1F_ALWAYS_ON_WORKER_AND_PRECIPITATION_VERIFICATION_REPORT.md \
  STAGE_2_1G_WORKER_RESILIENCE_ENS_PRECIPITATION_REPORT.md \
  STAGE_2_1H_AUTONOMOUS_FORECAST_ACCUMULATION_REPORT.md \
  STAGE_2_1I_GITHUB_ACTIONS_SECRET_INVENTORY.md \
  STAGE_2_1I_OWNER_ACTIVATION_CHECKLIST.md \
  STAGE_2_1I_RELEASE_READINESS_AND_ACTIVATION_REPORT.md \
  STAGE_2_1J_EXACT_RELEASE_FILE_MANIFEST.md \
  STAGE_2_1J_PUBLICATION_PACKAGE.md \
  STAGE_2_1J_OWNER_ACTIVATION_CHECKLIST.md \
  STAGE_2_1J_RELEASE_SECURITY_AND_ACTIVATION_REPORT.md
```

### Proposed Commit Message
```
Release MonsoonVerse autonomous forecast accumulation (Stages 2.1F-2.1J)
```

---

## 2. Proposed Pull Request (`feature/conversational-location-explorer` → `main`)

### PR Title
`Release MonsoonVerse autonomous forecast accumulation`

### PR Body
```markdown
## Summary
- **Stage 2.1F–2.1G Precipitation & SYNOP Science**:
  - Replaced hardcoded GFS precipitation arithmetic with metadata-driven `reconstruct_24h_tp_interval`, fixing 4x cumulative double-counting.
  - Separated WMO Code Table 3590 trace (`990`) from valid zero (`i_R=3`) and verified India Region II `6RRR/` at `03:00 UTC`.
  - Added ECMWF IFS ENS `00z` `f003`/`f027` `tp` (`pf`-only) ingestion and verification.
- **Stage 2.1G–2.1H Worker Reliability & Subprocess Isolation**:
  - Bounded GHCN & WMO SYNOP HTTP clients (`requests.get` connect/read timeouts, retries, deadlines).
  - Isolated provider jobs via POSIX process groups (`start_new_session=True` + `os.killpg(SIGTERM -> SIGKILL)`), preventing orphan post-timeout Neon DB/S3 writes.
  - Added unique `execution_id`, `is_lock_owned_by` stale-lock guard, and Neon-backed missed-cycle catch-up (`--catchup-hours 48`).
- **Stage 2.1H–2.1J GitHub Actions Scheduled Batch Runner & Security**:
  - Added `.github/workflows/monsoonverse-forecast-ingestion.yml` (`cron: "23 4,10,16,22 * * *"`, `workflow_dispatch`).
  - Hardened with `if: github.ref == 'refs/heads/main' && (github.event_name == 'schedule' || github.event_name == 'workflow_dispatch')`, `permissions: contents: read`, `cancel-in-progress: false`, SHA-pinned actions, and step-scoped secrets.
- **Database Compatibility**: Zero destructive migrations; uses existing least-privileged `monsoonverse_app` role.
- **Scientific Limitations**: All 6 verification populations remain below the `>= 30` cycles / `>= 120` pairs threshold (`CALIBRATION_DEFERRED`).
- **Owner Activation Required Post-Merge**: Configure the 6 repository secrets (`DATABASE_URL`, `MONSOONVERSE_S3_BUCKET`, `AWS_ENDPOINT_URL_S3`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`) and run one `workflow_dispatch` smoke test on `main`.
```
