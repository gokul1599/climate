# STAGE 2.1F — ALWAYS-ON WORKER DEPLOYMENT & FIRST SCIENTIFICALLY VERIFIED PRECIPITATION CYCLE

## 1. Executive Summary
Stage 2.1F moved MonsoonVerse from an implemented precipitation-matching pipeline to a scientifically audited and **live-verified** 24-hour (`03:00 UTC → 03:00 UTC`) precipitation verification system, while establishing an honest, evidence-backed assessment of worker deployment readiness.

Key outcomes:
- **First Scientifically Verified 24h Precipitation Cycles (`FIRST_24H_PRECIPITATION_MATCH_VERIFIED`)**: By auditing stored GRIB2 `tp` messages in Neon Object Storage with native `ecCodes 2.50.0` and replacing hardcoded lead-hour arithmetic with metadata-driven interval reconstruction (`reconstruct_24h_tp_interval`), MonsoonVerse achieved **16 matched 24-hour `[03Z–03Z]` precipitation pairs across 2 independent `00z` initialization cycles (`2026-12-01 00z` and `2026-12-02 00z`) and 8 Indian WMO stations** for both **NOAA GFS 0.25°** (`MAE = 0.537 mm`, `RMSE = 1.439 mm`, `bias = +0.537 mm`) and **ECMWF IFS 0.25°** (`MAE = 0.577 mm`, `RMSE = 1.726 mm`, `bias = +0.577 mm`), including a real measurable rain event at Chennai (`43279`, `2026-12-02 03:00 UTC`: raw SYNOP `6991/` = `0.1 mm` vs GFS `5.0 mm` and IFS `6.744 mm`).
- **Critical Scientific Bugs Found & Fixed**:
  1. **GFS `tp` 4× Double-Counting Bug**: S3 GRIB2 inspection showed GFS `f024`/`f027` files contain both interval (`18-24`, `24-27`) and `0-to-end` cumulative (`0-24`, `0-27`) `tp` messages, and `forecast_point_series` stores the `0-to-end` cumulative rows (`accumulation_hours == lead_hours`). The prior `(tp(f006)-tp(f003)) + tp(f012) + tp(f018) + tp(f024) + tp(f027)` formula would have ~4× double-counted cumulative GFS precipitation. Replaced with metadata-driven `reconstruct_24h_tp_interval`.
  2. **WMO Code Table 3590 Trace (`990`) Conflation**: `decode_wmo_rrr_mm("990")` previously returned `0.0` indistinguishable from `VALID_ZERO_PRECIPITATION`. Updated to classify `990` / `79999` as `TRACE_PRECIPITATION` (`QualityFlag.PRELIMINARY`) and exclude trace observations (`TRACE_PRECIPITATION_EXCLUDED`) from exact quantitative MAE/RMSE.
- **Host Provisioning Honesty (`HOST_NOT_PROVISIONED`)**: `systemd` is PID 1 inside WSL2, `monsoonverse-worker.timer` is not installed, and `/opt/monsoonverse` is a production-template placeholder. No always-on 24/7 Linux host is provisioned (`production_deployment_ready: false`, `host_provisioning_state: HOST_NOT_PROVISIONED`).

---

## 2. Repository & Environment Verification
- **Repository**: `https://github.com/gokul1599/climate`
- **Branch**: `feature/conversational-location-explorer`
- **Baseline Commit**: `5a3abf9` (`Stage 2.1E: WMO SYNOP 24h 03Z-03Z precipitation, worker hardening, and 6-population Trust Center`)
- **Linux Runtime**: WSL2 (`Linux 6.18.33.2-microsoft-standard-WSL2`), Python `3.12.16` in `~/.venv_wsl_test`
- **Native GRIB2**: `eccodes 2.50.0` / `2.50.1` active in WSL2; Windows `.venv` remains blocked on `torch_python.dll`/`netCDF4` by Windows Application Control (`WinError 4551`).

---

## 3. Worker Architecture & Systemd Audit
Audited files:
- [`backend/worker_cli.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/worker_cli.py): Supports `--health`, `--once`, and `--daemon`, with `SIGINT`/`SIGTERM` handlers setting `_RUNNING = False`. Note: in `--daemon` mode, `SIGTERM` sets `_RUNNING = False` cleanly between ticks, so systemd `TimeoutStopSec` should allow an active ingestion tick (~500–600s) to finish or use `--once` via `systemd` timer (`Type=oneshot`).
- [`backend/worker_scheduler.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/worker_scheduler.py): Implements `acquire_worker_lock`, `release_worker_lock`, `record_worker_heartbeat`, `run_scheduled_cycle_tick`, `get_operational_health`, and `get_six_population_verification_readiness`.
- [`deploy/systemd/monsoonverse-worker.service`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/deploy/systemd/monsoonverse-worker.service) & [`deploy/systemd/monsoonverse-worker.timer`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/deploy/systemd/monsoonverse-worker.timer): `Type=oneshot`, `OnCalendar=hourly`, `Persistent=true`, `RandomizedDelaySec=30`, `ProtectSystem=strict`, `NoNewPrivileges=true`. Templates are valid for a provisioned Linux host (`/opt/monsoonverse`), not active on WSL2 (`Unit monsoonverse-worker.timer could not be found`).

---

## 4. Always-On Hosting Assessment & Decision
- **WSL2**: Runs on the developer workstation; suspends when Windows sleeps/reboots. Suitable for development and manual verification ticks, **not** 24/7 autonomous accumulation.
- **Always-On Linux Host**: No always-on VM/container/systemd host is provisioned under no-paid-cloud-billing constraints.
- **Classification**: `BLOCKED_HOST_NOT_PROVISIONED` (`host_provisioning_state: "HOST_NOT_PROVISIONED"`, `scheduler_state: "SCHEDULER_CONFIGURED"`, `production_deployment_ready: false`).

---

## 5. Worker Execution, Locking & Recovery Proof
- **Lock Collision Test**: `acquire_worker_lock("stage21f-lock-collision-test", "owner-a")` returned `True`; concurrent `acquire_worker_lock(..., "owner-b")` returned `False` (`owner_b: False`).
- **Expired-Lock Recovery Test**: Inserted expired lock (`expires_at_utc = NOW() - 5m`, `owner_id = "crashed-worker"`); `acquire_worker_lock` reclaimed it (`acquired: True`).
- **Consecutive Worker Execution #1 (`stage21f-worker-1`)**: `python -m backend.worker_cli --once --lock-ttl-seconds 600 --worker-id stage21f-worker-1` exited `0` in `500.8s` (`cycle-tick-20261203-18`), completing `noaa_gfs` (`7/7` steps, `472` points), `ecmwf_ifs` (`7/7` steps, `336` points), `awc_metar` (`800` rows), `wmo_synop_24h_precip` (`56` rows, `53` valid, `0` errors), `ecmwf_ifs_ensemble` (`50/50` members), `probabilistic_verification` (`64` records updated), and `storage_integrity` (`20/20` objects, `186,912,407` bytes `VERIFIED`).
- **Consecutive Worker Execution #2 (`stage21f-worker-2`)**: Acquired `cycle-tick-20261203-18` at `18:12:07Z` after `stage21f-worker-1` released it, completed `noaa_gfs` and `ecmwf_ifs`, and entered `ghcn-refresh` at `18:16:07Z`.

---

## 6. Systemd Service & Timer Validation
- `ps -p 1 -o comm=` returned `systemd` in WSL2.
- `systemctl --user status monsoonverse-worker.timer` returned `Unit monsoonverse-worker.timer could not be found.`
- Unit files in `deploy/systemd/` remain validated templates ready for deployment once an always-on Linux host is provisioned.

---

## 7. WMO FM-12 SYNOP Audit Results
Inspected all **56** persisted `wmo-synop-ogimet` rows in Neon PostgreSQL `weather_observations`:
- `03:00 UTC` (`08:30 IST`) bulletins only; non-`03:00 UTC` messages excluded.
- **48** rows reported `i_R = 3` (`VALID_ZERO_PRECIPITATION`, `0.0 mm`).
- **3** rows reported `6990/` in Section 3 `333` (`43128` Hyderabad & `43295` Bengaluru on `2026-11-28 03:00 UTC`, plus Bengaluru/other trace): previously misclassified as exact `0.0 mm`, now classified as `TRACE_PRECIPITATION` (`QualityFlag.PRELIMINARY`, `trace_upper_bound_mm: 0.05`).
- **2** measurable rain rows (`SYNOPTIC_24H_PERIOD_VERIFIED`):
  - `43279` Chennai `2026-11-28 03:00 UTC`: `AAXX 28034 43279 ... 333 ... 6004/` → `4.0 mm`
  - `43279` Chennai `2026-12-02 03:00 UTC`: `AAXX 02034 43279 ... 333 ... 6991/` → `0.1 mm`
- Added support for Section 3 `7R24R24R24R24` (`decode_wmo_r24_mm`), `MISSING_PRECIPITATION`, `INVALID_CODE_GROUP`, and `UNKNOWN_OBSERVATION_INTERVAL` (`t_R` outside `('4', '/')`).

---

## 8. WMO SYNOP Provider Terms & Redistribution Compliance
- Source: Ogimet `https://www.ogimet.com/getsynop` (WMO GTS SYNOP relay).
- Checked `ogimet.com/synops.phtml.en`: Ogimet relays WMO Resolution 40 ("WMO Essential") meteorological bulletins with non-commercial/attribution terms.
- Documented `license_id: "WMO-Resolution-40"`, `ogimet_terms_checked: True`, and `redistribution_policy` in every persisted row's `provenance`.

---

## 9. GRIB2 Precipitation Metadata Audit (GFS & ECMWF)
Inspected actual `.grib2` objects downloaded from Neon Object Storage (`S3CompatibleObjectStore`) via `eccodes 2.50.0`:
- **NOAA GFS (`forecasts/noaa-gfs/20261203/12z/f024.grib2`, `f027.grib2`)**:
  - Contains **two** `tp` (`paramId=228228`, `stepType=accum`, `units=kg m**-2`) messages per step:
    - Interval bucket: `stepRange='18-24'` (`lengthOfTimeRange=6`) / `'24-27'` (`lengthOfTimeRange=3`)
    - Cumulative from init: `stepRange='0-24'` (`lengthOfTimeRange=24`) / `'0-27'` (`lengthOfTimeRange=27`)
  - `forecast_point_series` upserts by `(provider_id, model_id, init_time_utc, lead_hours, station_id, variable)`, so the `0-to-end` cumulative message (`0-3`, `0-6`, `0-12`, `0-18`, `0-24`, `0-27`) is persisted.
- **ECMWF IFS (`forecasts/ecmwf-ifs/20261203/00z/f024.grib2`, `f027.grib2`)**:
  - Contains single cumulative `tp` (`paramId=228`, `stepType=accum`, `startStep=0`, `endStep=24/27`, `stepRange='0-24'/'0-27'`, `units=m`).
  - Updated [`backend/providers/ecmwf_grib_decoder.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/providers/ecmwf_grib_decoder.py) to read `stepType`, `startStep`, `endStep`, `stepRange`, and `paramId` directly from `eccodes` rather than hardcoding `startStep=0`.

---

## 10. Exact 24-Hour Accumulation Reconstruction Logic
Implemented [`reconstruct_24h_tp_interval`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/forecast_matcher.py) using `valid_interval_start_utc`, `valid_interval_end_utc`, `temporal_aggregation`, and `unit`:
1. `direct_24h_interval`: `[target_start, target_end]`
2. `cumulative_difference`: `[init, target_end] - [init, target_start]` (e.g., `f027[0-27h] - f003[0-3h]`)
3. `contiguous_segment_stitch` / `hybrid_cumulative_plus_contiguous_stitch`: exact non-overlapping path from `target_start` to `target_end`
4. Rejects missing metadata (`ACCUMULATION_METADATA_MISSING`), gaps/overlaps (`ACCUMULATION_WINDOW_INCOMPLETE`), unit mismatches (`UNIT_MISMATCH`), and negative derived values `< -1e-4 mm` (`NEGATIVE_DERIVED_PRECIPITATION`; e.g., 1 quantized ECMWF `2026-12-03 00z` row rejected cleanly).

---

## 11. Forecast-Observation 03Z–03Z Matching Verification
[`match_24h_precipitation_records`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/forecast_matcher.py) enforces:
- `00z` init cycles only (`NON_00Z_CYCLE_EXCLUDED` otherwise)
- Exact `[D-1 03:00 UTC, D 03:00 UTC]` window alignment
- `reporting_interval == SYNOPTIC_24H_PERIOD_VERIFIED` (`SOURCE_INTERVAL_UNVERIFIED` rejects GHCN `SFLAG='2'` rows)
- Excludes `TRACE_PRECIPITATION` (`TRACE_PRECIPITATION_EXCLUDED`)
- `grid_distance_km <= 35.0 km` and `unit == 'mm'`

---

## 12. First Scientifically Verified 24-Hour Precipitation Cycle
Ingested live `2026-12-01 00z` and `2026-12-02 00z` `f003`/`f027` cycles for both NOAA GFS and ECMWF IFS, matching persisted `2026-12-02 03:00Z` and `2026-12-03 03:00Z` WMO SYNOP observations across all 8 stations (**16 matched pairs per model**, `FIRST_24H_PRECIPITATION_MATCH_VERIFIED`):

| Cycle (`00z`) | Valid Window (`UTC`) | Station | Raw SYNOP (`03Z`) | Obs (`mm`) | GFS (`mm`) | IFS (`mm`) |
| :--- | :--- | :--- | :--- | :---: | :---: | :---: |
| `2026-12-01 00z` | `12-01 03Z → 12-02 03Z` | Chennai (`43279`) | `333 ... 6991/` | **0.1** | **5.0** | **6.744** |
| `2026-12-01 00z` | `12-01 03Z → 12-02 03Z` | Other 7 stations | `i_R=3` | **0.0** | **0.0** | **0.0** |
| `2026-12-02 00z` | `12-02 03Z → 12-03 03Z` | Bengaluru (`43295`) | `i_R=3` | **0.0** | **0.688** | **1.038** |
| `2026-12-02 00z` | `12-02 03Z → 12-03 03Z` | Chennai (`43279`) | `i_R=3` | **0.0** | **2.937** | **1.556** |
| `2026-12-02 00z` | `12-02 03Z → 12-03 03Z` | Hyderabad (`43128`) | `i_R=3` | **0.0** | **0.062** | **0.0** |
| `2026-12-02 00z` | `12-02 03Z → 12-03 03Z` | Other 5 stations | `i_R=3` | **0.0** | **0.0** | **0.0** |

---

## 13. Independent Forecast-vs-Observation Verification Reproduction
Independent reproduction from persisted `forecast_point_series` and `weather_observations`:
- **NOAA GFS (`noaa-gfs-0p25`)**: `16` pairs, `2` cycles, `8` stations, `MAE = 0.537 mm`, `RMSE = 1.439 mm`, `mean_bias = +0.537 mm`, `reconstruction_methods = {"cumulative_difference": 16}`.
- **ECMWF IFS (`ecmwf-ifs-0p25`)**: `16` pairs, `2` cycles, `8` stations, `MAE = 0.577 mm`, `RMSE = 1.726 mm`, `mean_bias = +0.577 mm`, `reconstruction_methods = {"cumulative_difference": 23}` (includes `2026-12-03 00z` awaiting `2026-12-04 03Z` valid time).

---

## 14. Six-Population Accumulation & Sufficiency Status
| Population | Observation Source | Init Cycles | Matched Pairs | Status | Calibration |
| :--- | :--- | :---: | :---: | :--- | :--- |
| GFS temperature | `noaa-awc-metar` | 4 / 30 | 77 / 120 | `EXPLORATORY` | `DEFERRED` |
| ECMWF IFS temperature | `noaa-awc-metar` | 1 / 30 | 24 / 120 | `EXPLORATORY` | `DEFERRED` |
| ECMWF ENS temperature | `noaa-awc-metar` | 1 / 30 | 6 / 120 | `INSUFFICIENT_SAMPLES` | `DEFERRED` |
| GFS precipitation | `wmo-synop-ogimet` (`03Z–03Z`) | 2 / 30 | 16 / 120 | `INSUFFICIENT_SAMPLES` | `DEFERRED` |
| ECMWF IFS precipitation | `wmo-synop-ogimet` (`03Z–03Z`) | 2 / 30 | 16 / 120 | `INSUFFICIENT_SAMPLES` | `DEFERRED` |
| ECMWF ENS precipitation | `wmo-synop-ogimet` (`03Z–03Z`) | 0 / 30 | 0 / 120 | `INSUFFICIENT_SAMPLES` | `DEFERRED` |

---

## 15. Ensemble Status & Probabilistic Verification Readiness
- `ecmwf-ifs-ens-0p25` ingested `50/50` perturbed members (`2t`, `tp`) for `2026-12-03 00z` (`100%` completeness).
- Brier Score, CRPS, and reliability calibration remain **withheld (`DEFERRED`)** until `>= 30` independent initialization cycles and `>= 120` verified pairs.

---

## 16. Database & Neon Storage Audit
- Neon PostgreSQL (`weather_observations`, `forecast_point_series`, `worker_locks`, `worker_heartbeats`, `ensemble_*`) and Neon Object Storage (`s3://monsoonverse-artifacts`) operational.
- `verify_object_store_integrity(sample_limit=20)`: `20/20` verified, `186,912,407` bytes, `corrupted_keys: []`, `status: VERIFIED`.

---

## 17. API & Trust Center UI Verification
- Updated `/api/operations/health` (`capability_matrix.readiness_summary`) to report `host_provisioning_state: "HOST_NOT_PROVISIONED"`, `scheduler_state: "SCHEDULER_CONFIGURED"`, `production_deployment_ready: false`, and `eccodes_version: "2.50.0"`.
- Updated `/api/forecast-intelligence/verification-readiness` and [`ForecastTrustCenterPage.tsx`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/dashboard/src/pages/ForecastTrustCenterPage.tsx) to surface `first_24h_precipitation_match_status`, `wmo_synop_freshness`, and `accumulation_integrity`.
- Browser QA on `http://127.0.0.1:4173` verified `FIRST_24H_PRECIPITATION_MATCH_VERIFIED`, all 6 populations, `HOST_NOT_PROVISIONED`, and zero console/HTTP 4xx/5xx errors.

---

## 18. Full Test Suite Results
- **Backend (`~/.venv_wsl_test/bin/pytest -q` in WSL2)**: **`154 passed`** in `246.69s` (`0` failed, `0` skipped), including new [`tests/test_stage2_1f_worker_and_precip_audit.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/tests/test_stage2_1f_worker_and_precip_audit.py).
- **Frontend (`npx vitest run`)**: **`15` test files passed, `69` tests passed** in `36.74s`.
- **Frontend Build (`npx tsc --noEmit && npm run build`)**: Passed cleanly.

---

## 19. Regression, Security, Secret Scan & Frozen Model Integrity
- Secret scan (`grep` across `backend/`, `dashboard/src/`, `tests/`): `NO_EXPOSED_SECRETS_FOUND`.
- Frozen checkpoint SHA-256 hashes verified unchanged:
  - `artifacts/local_resnet_v4/model.pt`: `5773532aca4b9d59f335aa6e547f3f19ba6ff685ea028ac27f7e6d4d3edfa6f4`
  - `artifacts/local_resnet_v3/model.pt`: `9be5ff49724110b3be1483eaa130a6155dda30a96432f98bfbe1f917f62a0c3e`
  - `artifacts/model.pt`: `1eba8c5c2f09aa83f98b071872296eae94c83bf255c48216874db00eeaf1b208`

---

## 20. Production Deployment Instructions (Ubuntu/Debian Linux + Systemd)
1. Provision an always-on Linux host (Ubuntu/Debian) with `libeccodes-dev` and Python `3.12`.
2. Clone repository to `/opt/monsoonverse` and create `/opt/monsoonverse/.venv_wsl` with project dependencies.
3. Create service user `monsoonverse` and populate `/etc/monsoonverse/worker.env` (`DATABASE_URL`, Neon S3 credentials).
4. Copy `deploy/systemd/monsoonverse-worker.{service,timer}` to `/etc/systemd/system/`.
5. Run `sudo systemctl daemon-reload && sudo systemctl enable --now monsoonverse-worker.timer`.

---

## 21. Exact Files Changed
- [`backend/providers/wmo_synop_precip_adapter.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/providers/wmo_synop_precip_adapter.py)
- [`backend/providers/ecmwf_grib_decoder.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/providers/ecmwf_grib_decoder.py)
- [`backend/forecast_matcher.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/forecast_matcher.py)
- [`backend/worker_scheduler.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/worker_scheduler.py)
- [`dashboard/src/pages/ForecastTrustCenterPage.tsx`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/dashboard/src/pages/ForecastTrustCenterPage.tsx)
- [`tests/test_stage2_1e_precip_and_worker.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/tests/test_stage2_1e_precip_and_worker.py)
- [`tests/test_stage2_1f_worker_and_precip_audit.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/tests/test_stage2_1f_worker_and_precip_audit.py)
- [`STAGE_2_1F_ALWAYS_ON_WORKER_AND_PRECIPITATION_VERIFICATION_REPORT.md`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/STAGE_2_1F_ALWAYS_ON_WORKER_AND_PRECIPITATION_VERIFICATION_REPORT.md)
- [`STAGE_2_COMPLETION_TRACKER.md`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/STAGE_2_COMPLETION_TRACKER.md)

---

## 22. Known Limitations & Remaining Scientific Gaps
- Sample size across all 6 populations remains below the `>= 30` init cycles / `>= 120` matched pairs threshold (`EXPLORATORY` / `INSUFFICIENT_SAMPLES`).
- `HOST_NOT_PROVISIONED`: WSL2 requires manual/awake host operation; 24/7 accumulation awaits an always-on Linux systemd host.
- `ecmwf-ifs-ens` (`tp`) is currently ingested at `f024` (`00Z->00Z`), so `03Z->03Z` ensemble precipitation verification requires adding `f003` + `f027` to the ensemble slice.

---

## 23. Honest Classification Summary
- **24h Precipitation Matching**: `FIRST_24H_PRECIPITATION_MATCH_VERIFIED` (`16` pairs, `2` cycles per model)
- **Worker Scheduling**: `SCHEDULER_CONFIGURED` / `BLOCKED_HOST_NOT_PROVISIONED`
- **Model Skill & Calibration**: `INSUFFICIENT_SAMPLES` / `CALIBRATION_DEFERRED`

---

## 24. Recommended Next Step
Provision an always-on Linux host running `deploy/systemd/monsoonverse-worker.timer` (and add `f003`/`f027` to `ecmwf-ifs-ens-0p25` ingestion) to accumulate `>= 30` independent `00z` cycles and `>= 120` matched pairs across all 6 populations before unlocking Brier/CRPS/reliability calibration.

---

## 25. Git & Commit Status
- Changes remain **uncommitted and unpushed** on `feature/conversational-location-explorer` (based on `5a3abf9`) pending user review and explicit authorization.
