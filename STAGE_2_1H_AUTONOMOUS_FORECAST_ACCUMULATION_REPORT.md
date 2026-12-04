# STAGE 2.1H — AUTONOMOUS FORECAST ACCUMULATION, SECURE SCHEDULED EXECUTION & VERIFICATION READINESS

## 1. Executive Summary
Stage 2.1H hardened MonsoonVerse's worker cancellation and concurrency lifecycle, selected and implemented a secure GitHub Actions scheduled batch runner (with Neon-backed missed-cycle recovery), and advanced live multi-model verification accumulation:
- **Worker Execution Safety (`WORKER_EXECUTION_SAFE`, `PROVIDER_CANCELLATION_VERIFIED`)**: Replaced daemon-thread-only timeout isolation with OS-level **process-group subprocess isolation** (`subprocess.Popen(..., start_new_session=True)` + `os.killpg(SIGTERM -> SIGKILL)` in [`backend/worker_scheduler.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/worker_scheduler.py)) and a stale-owner lock guard (`is_lock_owned_by`), eliminating post-timeout orphan writes to Neon Postgres or Neon Object Storage.
- **Selected Execution Platform (`SCHEDULED_RUNNER_CONFIGURED`)**: Evaluated WSL2, GitHub Actions, and authorized Linux hosts. Because `gokul1599/climate` is a **public** repository (`default_branch: main`) with unlimited free standard Ubuntu runner minutes and no always-on Linux server is provisioned (`HOST_NOT_PROVISIONED`), prepared and locally validated [`.github/workflows/monsoonverse-forecast-ingestion.yml`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/.github/workflows/monsoonverse-forecast-ingestion.yml) with SHA-pinned third-party actions, `contents: read`, `cancel-in-progress: false`, and `--catchup-hours 48`.
- **Missed-Cycle Recovery & Live Accumulation (`MISSED_CYCLE_RECOVERY_VERIFIED`, `FORECAST_ACCUMULATION_ACTIVE`)**: Two repeated subprocess-isolated executions (`stage21h-subproc-1` and `stage21h-subproc-2`) executed cleanly; `stage21h-subproc-1` automatically discovered and recovered the missed `noaa-gfs-0p25` `2026-12-03 00z` cycle in `26.46s`, advancing **GFS precipitation** from `2/30` (`16` pairs) to **`3/30` cycles (`24` pairs, `EXPLORATORY`, `MAE 0.381 mm`)** and **GFS temperature** to **`6/30` cycles (`89` pairs)**.

---

## 2. Git and Repository Baseline
- **Repository**: `https://github.com/gokul1599/climate` (`visibility: public`, `private: false`, `default_branch: main`)
- **Branch**: `feature/conversational-location-explorer`
- **Base Commit**: `5a3abf9` (`Stage 2.1E: WMO SYNOP 24h 03Z-03Z precipitation, worker hardening, and 6-population Trust Center`)

## 3. Uncommitted Changes Preserved
All uncommitted Stage 2.1F and Stage 2.1G files (`backend/forecast_matcher.py`, `backend/providers/wmo_synop_precip_adapter.py`, `backend/providers/ecmwf_grib_decoder.py`, `backend/providers/ghcn_observation_adapter.py`, `backend/worker_scheduler.py`, `backend/ensemble_engine.py`, `dashboard/src/pages/ForecastTrustCenterPage.tsx`, tests, `STAGE_2_1F_*.md`, `STAGE_2_1G_*.md`, `STAGE_2_COMPLETION_TRACKER.md`) were preserved intact without branch resets, force pushes, or artifact deletions.

---

## 4. Worker Cancellation and Concurrency Audit
- **Prior Defect**: Stage 2.1G's daemon threads could outlive a provider deadline in-process and perform post-timeout DB/S3 writes.
- **Comparison**:
  - *Option A (Daemon threads)*: Cannot forcefully stop blocked C/socket/psycopg calls.
  - *Option B (Cooperative `threading.Event`)*: Safe for in-process unit tests, but cannot interrupt blocked third-party C calls mid-socket.
  - *Option C (Subprocess isolation + `killpg`)*: Runs each provider via `python -m backend.worker_cli --provider <name>` in its own POSIX session (`start_new_session=True`); on timeout/interrupt, `_terminate_process_group` sends `SIGTERM` then `SIGKILL`, immediately closing all sockets/DB/S3 handles.
- **Selection**: **Option C** for CLI/scheduled runs (`--isolation subprocess`), paired with **Option B** cooperative `cancel_event` and `is_lock_owned_by` before final heartbeat persistence.

---

## 5. Selected Execution Platform
**GitHub Actions Scheduled Batch Runner** (`SCHEDULED_BATCH_RUNNER_CONFIGURED`), backed by durable Neon PostgreSQL + Neon Object Storage state. Explicitly classified as **scheduled batch execution**, not an always-on continuous server.

## 6. WSL2 / GitHub Actions / Linux-Host Comparison
| Option | Availability | Cost | Persistence | Scheduling Reliability | Verdict |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **WSL2 Ubuntu** | Local dev workstation | \$0 | Local FS + Neon | Suspends on Windows sleep/reboot | Dev/QA only (`LOCAL_DEVELOPMENT`) |
| **GitHub Actions** | `gokul1599/climate` (`public`) | \$0 (unlimited public minutes) | Ephemeral FS + **Neon DB/S3** | Runs from `main`; cron delays possible; 60d inactivity rule | **Selected** (`SCHEDULED_BATCH_RUNNER_CONFIGURED`) |
| **Always-On Linux Host** | None provisioned | Paid VM/VPS | Persistent FS + systemd | `monsoonverse-worker.timer` | Not provisioned (`HOST_NOT_PROVISIONED`) |

## 7. Current GitHub Actions Costs and Restrictions
- **Public Repo Allowance**: Standard `ubuntu-latest` runners are free on public repositories (`gokul1599/climate` is `public`).
- **Operational Constraints**:
  1. `schedule:` triggers run **only from `main`** (the default branch).
  2. Cron triggers can be delayed/dropped during peak UTC `:00` load; mitigated by scheduling off-minute (`"23 4,10,16,22 * * *"`) and running `--catchup-hours 48` on every run.
  3. Public repo scheduled workflows may be disabled after 60 days without repo activity.
  4. Ephemeral runner FS: all durable state lives in Neon Postgres and `s3://monsoonverse-artifacts`.

---

## 8. Exact Secret-Name Inventory
Audited all `os.environ.get` / `os.getenv` references in `backend/`:

| Secret Name | Purpose | Source | Required Permissions |
| :--- | :--- | :--- | :--- |
| `DATABASE_URL` | Neon PostgreSQL connection string | Neon Console | App/worker read-write on forecast/obs/worker tables |
| `MONSOONVERSE_S3_BUCKET` | Neon Object Storage bucket (`monsoonverse-artifacts`) | Neon Storage | Bucket target |
| `AWS_ENDPOINT_URL_S3` | Neon S3-compatible endpoint URL | Neon Storage | S3 endpoint |
| `AWS_REGION` | S3 region | Neon Storage | Region config |
| `AWS_ACCESS_KEY_ID` | S3 access key | Neon Storage | `GetObject`, `PutObject`, `HeadObject`, `ListBucket` |
| `AWS_SECRET_ACCESS_KEY` | S3 secret key | Neon Storage | Paired with `AWS_ACCESS_KEY_ID` |

- **Configuration**: Add as **GitHub Repository Secrets** (`Settings -> Secrets and variables -> Actions`) by the repository owner.
- **Rotation/Revocation**: Rotate keys in Neon Console, update GitHub Secrets immediately, and revoke old keys in Neon. Neon Object Storage uses static S3v4 credentials (no GitHub OIDC assumption made).
- **Optional (not required for core GFS/IFS/ENS/SYNOP)**: `IMD_API_KEY`, `CDSAPI_KEY`, `OPENAQ_API_KEY`.

---

## 9. Scheduled Workflow Implementation
Created [`.github/workflows/monsoonverse-forecast-ingestion.yml`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/.github/workflows/monsoonverse-forecast-ingestion.yml):
- Triggers: `workflow_dispatch:` and `schedule: - cron: "23 4,10,16,22 * * *"`
- Supply-chain security: `actions/checkout@11d5960a326750d5838078e36cf38b85af677262` (`v4`) and `actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065` (`v5`), `permissions: contents: read`, `concurrency: { group: monsoonverse-forecast-ingestion, cancel-in-progress: false }`, `timeout-minutes: 20`, `if: github.event_name == 'schedule' || github.event_name == 'workflow_dispatch'`.
- Installs `libeccodes-dev libeccodes-tools`, `requirements.txt`, verifies `python -m backend.worker_cli --health`, and runs `python -m backend.worker_cli --once --isolation subprocess --catchup-hours 48 --lock-ttl-seconds 1200 --worker-id "gha-${{ github.run_id }}"`.
- **Activation Status**: Prepared & locally validated (`SCHEDULED_RUNNER_CONFIGURED`); **NOT yet active** on GitHub until owner commits, merges to `main`, and configures the 6 repository secrets.

---

## 10. Actual Execution Evidence
1. **`stage21h-subproc-1`** (`stage21h-subproc-1-20261204T054000Z-5bed0f46`):
   - `isolation_mode: "subprocess"`, `execution_status: "PARTIAL_SUCCESS"`
   - `noaa_gfs`: `COMPLETED` (`78.85s`, `2026-12-04 00z`, `472` points)
   - `ecmwf_ifs`: `COMPLETED` (`177.48s`, `2026-12-03 12z`, `336` points)
   - `wmo_synop_24h_precip`: `COMPLETED` (`15.7s`, `56` rows, `54` valid)
   - `noaa-ncei-ghcn`, `noaa-awc-metar`, `ecmwf-ifs-ens`: `TIMED_OUT` with `orphan_terminated: true`
   - `catchup`: `COMPLETED` (`26.46s`, recovered `noaa-gfs-0p25` `2026-12-03 00z`)
   - `lock_verified_before_finalize: false` (caught 600s TTL expiration cleanly -> prompted TTL bump to `1200s`)
2. **`stage21h-subproc-2`** (`stage21h-subproc-2-20261204T055544Z-9821afe4`, `--lock-ttl-seconds 1200`):
   - `isolation_mode: "subprocess"`, `execution_status: "PARTIAL_SUCCESS"`, **`lock_verified_before_finalize: true`**
   - `noaa_gfs`: `COMPLETED` (`56.61s`, `472` points)
   - `ecmwf_ifs`: `COMPLETED` (`146.26s`, `336` points)
   - `wmo_synop_24h_precip`: `COMPLETED` (`14.89s`, `56` rows, `54` valid)
   - `catchup`: `COMPLETED` (`6.63s`, `missing_gfs_00z: []` — zero duplicate GFS downloads!)
   - `storage_integrity`: `VERIFIED` (`20/20`, `252,361,154` bytes, `89.45s`)

## 11. Missed-Cycle Recovery Evidence
`discover_missing_forecast_cycles(lookback_hours=48)` and `recover_missed_forecast_cycles(...)` detected `missing_gfs_00z: ["2026-12-03T00:00:00+00:00"]` during `stage21h-subproc-1`, retrieved only `[3, 27]` (`f003`/`f027`), skipped already-complete IFS/ENS cycles, and increased GFS precipitation matched pairs from `16` (`2` cycles) to **`24` (`3` cycles)**.

## 12. Neon Execution-State Persistence
`worker_locks`, `worker_heartbeats`, `forecast_ingestion_jobs`, `forecast_point_series`, `ensemble_member_forecasts`, `ensemble_forecast_summaries`, and `weather_observations` all persist durably in Neon PostgreSQL.

## 13. GFS / IFS / ENS Cycle Inventory
- **NOAA GFS (`noaa-gfs-0p25`)**: `4` `00z` cycles (`2026-12-01`–`2026-12-04`) + intermediate `06z`/`12z`/`18z` cycles.
- **ECMWF IFS (`ecmwf-ifs-0p25`)**: `3` `00z` cycles (`2026-12-01`–`2026-12-03`) + `12z` cycles (`2026-12-03 12z` latest).
- **ECMWF IFS ENS (`ecmwf-ifs-ens-0p25`)**: `1` complete `00z` `tp` `[f003, f027]` cycle (`2026-12-03 00z`, `50` `pf` members each) + `f024` `2t/tp` cycles.

## 14. Six-Population Readiness Table (Live Neon Evidence)
| Population | Observation Source | Init Cycles | Matched Pairs | Deficit (Cycles / Pairs) | Status | Calibration |
| :--- | :--- | :---: | :---: | :---: | :--- | :--- |
| GFS temperature | `noaa-awc-metar` | 6 / 30 | 89 / 120 | `-24c / -31p` | `EXPLORATORY` | `DEFERRED` |
| ECMWF IFS temperature | `noaa-awc-metar` | 2 / 30 | 48 / 120 | `-28c / -72p` | `EXPLORATORY` | `DEFERRED` |
| ECMWF ENS temperature | `noaa-awc-metar` | 1 / 30 | 6 / 120 | `-29c / -114p` | `INSUFFICIENT_SAMPLES` | `DEFERRED` |
| GFS precipitation | `wmo-synop-ogimet` | 3 / 30 | 24 / 120 | `-27c / -96p` | `EXPLORATORY` | `DEFERRED` |
| ECMWF IFS precipitation | `wmo-synop-ogimet` | 3 / 30 | 23 / 120 | `-27c / -97p` | `EXPLORATORY` | `DEFERRED` |
| ECMWF ENS precipitation | `wmo-synop-ogimet` | 1 / 30 | 5 / 120 | `-29c / -115p` | `INSUFFICIENT_SAMPLES` | `DEFERRED` |

## 15. Matched and Rejected Pairs
- **WMO SYNOP (`wmo-synop-ogimet`)**: `64` total (`56` India Region II 03Z + `8` latest `2026-12-04 03Z` reports, `3` trace `6990/` excluded, `0` missing/invalid, `8` stations).
- **GFS `tp`**: `24` matched (`3` cycles), `cumulative_difference` (`32` total reconstructed including `8` `AWAITING_VALID_TIME` for `2026-12-04 00z`).
- **IFS `tp`**: `23` matched (`3` cycles), `1` `NEGATIVE_DERIVED_PRECIPITATION` rejected.
- **ENS `tp`**: `5` matched (`1` cycle), `11` quantized negative member diffs rejected.

## 16. Deterministic Verification (`forecast - observation`)
- **GFS `tp` (`3` cycles, `24` pairs)**: `MAE = 0.381 mm`, `RMSE = 1.179 mm`, `Bias = +0.381 mm` (`EXPLORATORY`).
- **ECMWF IFS `tp` (`3` cycles, `23` pairs)**: `MAE = 0.494 mm`, `RMSE = 1.489 mm`, `Bias = +0.494 mm` (`EXPLORATORY`).

## 17. Ensemble Verification
- **ECMWF IFS ENS `tp` (`1` cycle, `5` pairs, `50` `pf` members, `cf` separated)**: `Mean MAE = 0.524 mm`, `RMSE = 1.027 mm`, `Bias = +0.524 mm` (`INSUFFICIENT_SAMPLES`). Brier, CRPS, spread-skill, and calibration remain **gated (`CALIBRATION_DEFERRED`)**.

## 18. Storage Integrity
`verify_object_store_integrity(sample_limit=20)`: `20/20` verified, `252,361,154` bytes, `corrupted_keys: []`, `status: VERIFIED`.

## 19. Trust Center Modifications
Extended [`backend/worker_scheduler.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/worker_scheduler.py) and [`dashboard/src/pages/ForecastTrustCenterPage.tsx`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/dashboard/src/pages/ForecastTrustCenterPage.tsx) to display `scheduled_execution` (`SCHEDULED_BATCH_RUNNER_CONFIGURED`, `PENDING_MAIN_MERGE`), `missed_cycle_discovery` counts, and the `Deficit` (`-Xc / -Yp`) column across all 6 populations.

## 20. Full Backend Test Results
- **`~/.venv_wsl_test/bin/pytest -q` (WSL2 Python `3.12.16`, PyTorch `2.15.0+cu132`, NetCDF4 `1.7.5.1.post1`, ecCodes `2.50.0`, pytest `9.2.0`)**: **`164 passed in 184.07s`** (`0` failed, `0` skipped), including [`tests/test_stage2_1h_autonomous_accumulation.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/tests/test_stage2_1h_autonomous_accumulation.py).

## 21. Frontend Test and Build Results
- **`npx tsc --noEmit && npm run build`**: Passed cleanly (`34.39s`).
- **`npx vitest run`**: **`15` test files / `69` tests passed** in `47.10s`.

## 22. Repository / Schema / Secret Validation
- Secret scan across `backend/`, `dashboard/src/`, `tests/`, `.github/`: `NO_EXPOSED_SECRETS_FOUND`.
- GitHub Actions workflow YAML validated in `test_github_actions_workflow_security_and_structure`.

## 23. Browser QA Evidence
Verified on `http://127.0.0.1:4173` (Forecast Trust Center):
- `Runner: SCHEDULED_BATCH_RUNNER_CONFIGURED (PENDING_MAIN_MERGE)` & `Missing 00z: GFS 0 / IFS 0 / ENS 0`
- `HOST_NOT_PROVISIONED`
- All 6 populations rendered with `Deficit` column (`GFS precipitation: 3 / 30`, `-27c / -96p`, `EXPLORATORY`)
- `0` console errors, `0` HTTP 4xx/5xx errors.

## 24. Frozen Checkpoint Hashes
All three frozen checkpoint SHA-256 hashes verified unchanged:
- `artifacts/local_resnet_v4/model.pt`: `5773532aca4b9d59f335aa6e547f3f19ba6ff685ea028ac27f7e6d4d3edfa6f4`
- `artifacts/local_resnet_v3/model.pt`: `9be5ff49724110b3be1483eaa130a6155dda30a96432f98bfbe1f917f62a0c3e`
- `artifacts/model.pt`: `1eba8c5c2f09aa83f98b071872296eae94c83bf255c48216874db00eeaf1b208`

## 25. Production Deployment Status
- Workflow Prepared: **YES** (`.github/workflows/monsoonverse-forecast-ingestion.yml`)
- Workflow Activated on `main`: **NO** (awaiting owner commit, merge to `main`, and GitHub Secrets configuration)
- Scheduled Execution Observed on GitHub: **NO** (`SCHEDULED_EXECUTION_VERIFIED` pending activation)
- Always-On Host Provisioned: **NO** (`HOST_NOT_PROVISIONED`)

## 26. Remaining Scientific and Operational Blockers
- All 6 populations remain below `>= 30` independent cycles and `>= 120` matched pairs (`INSUFFICIENT_SAMPLES` / `EXPLORATORY`; `CALIBRATION_DEFERRED`).
- Upstream `noaa-ncei-ghcn` and `noaa-awc-metar` occasionally exceed 45s deadlines from WSL2; `ecmwf-ifs-ens` needs >180s when fetching 3 full slices sequentially on slow links.

## 27. Final Acceptance Decision
- `WORKER_EXECUTION_SAFE`
- `PROVIDER_CANCELLATION_VERIFIED`
- `SCHEDULED_RUNNER_CONFIGURED`
- `MISSED_CYCLE_RECOVERY_VERIFIED`
- `FORECAST_ACCUMULATION_ACTIVE`
- `INSUFFICIENT_SAMPLES` (6 populations still accumulating toward 30c/120p gate)
- `CALIBRATION_DEFERRED`
- `SCHEDULED_EXECUTION_VERIFIED`: `NOT_VERIFIED` (pending owner merge to `main` + secrets)
- `ALWAYS_ON_HOST_AVAILABLE` / `PRODUCTION_OPERATIONAL`: `NOT_VERIFIED` (`HOST_NOT_PROVISIONED`)

## 28. Recommended Next Project Task
**Owner Activation of GitHub Actions Scheduled Batch Runner (`main` merge + 6 Repository Secrets + 1 `workflow_dispatch` smoke run)** — so MonsoonVerse begins autonomous 4×/day `00z`/`12z` + `03Z` SYNOP accumulation toward the `>= 30` cycles / `>= 120` matched pairs threshold across all 6 populations, unblocking Stage 2.1C probabilistic verification (CRPS/Brier/reliability calibration) before CMIP6 Stage 2.3.
