# STAGE 2.1G — WORKER FAULT ISOLATION, ENS PRECIPITATION COVERAGE & FORECAST VERIFICATION ACCUMULATION

## 1. Repository and Git Baseline
- **Repository**: `https://github.com/gokul1599/climate`
- **Branch**: `feature/conversational-location-explorer`
- **Base Commit**: `5a3abf9` (`Stage 2.1E: WMO SYNOP 24h 03Z-03Z precipitation, worker hardening, and 6-population Trust Center`)
- **Environment**: WSL2 (`Linux 6.18.33.2-microsoft-standard-WSL2`), Python `3.12.16`, PyTorch `2.15.0+cu132`, NetCDF4 `1.7.5.1.post1`, ecCodes `2.50.0`, pytest `9.2.0` (`~/.venv_wsl_test`).

## 2. Stage 2.1F Changes Preserved
All uncommitted Stage 2.1F modifications were preserved intact without branch resets or artifact deletion:
- [`backend/providers/wmo_synop_precip_adapter.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/providers/wmo_synop_precip_adapter.py)
- [`backend/providers/ecmwf_grib_decoder.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/providers/ecmwf_grib_decoder.py)
- [`backend/forecast_matcher.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/forecast_matcher.py)
- [`backend/worker_scheduler.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/worker_scheduler.py)
- [`dashboard/src/pages/ForecastTrustCenterPage.tsx`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/dashboard/src/pages/ForecastTrustCenterPage.tsx)
- [`tests/test_stage2_1e_precip_and_worker.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/tests/test_stage2_1e_precip_and_worker.py) & [`tests/test_stage2_1f_worker_and_precip_audit.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/tests/test_stage2_1f_worker_and_precip_audit.py)
- [`STAGE_2_1F_ALWAYS_ON_WORKER_AND_PRECIPITATION_VERIFICATION_REPORT.md`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/STAGE_2_1F_ALWAYS_ON_WORKER_AND_PRECIPITATION_VERIFICATION_REPORT.md) & [`STAGE_2_COMPLETION_TRACKER.md`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/STAGE_2_COMPLETION_TRACKER.md)

## 3. Worker Failure Root Cause
1. [`backend/providers/ghcn_observation_adapter.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/providers/ghcn_observation_adapter.py) previously used `urllib.request.urlopen(req, timeout=25)` + `resp.read()` to download full-history station CSVs without connect/read timeouts, bounded retries, or total request deadlines, causing `stage21f-worker-2` to stall indefinitely in `ghcn-refresh`.
2. [`backend/worker_scheduler.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/worker_scheduler.py) lacked per-provider wall-clock deadlines and used hourly `lock_key` (`cycle-tick-YYYYMMDD-HH`) as both the lock key and execution identity without a unique per-run `execution_id`.
3. A `ThreadPoolExecutor` prototype initially blocked Python `atexit` when a provider timed out; replaced with `threading.Thread(..., daemon=True)` + `threading.Event.wait(timeout=deadline_s)` in `_run_isolated_provider`.

## 4. Provider Timeout Architecture
- **`ghcn_observation_adapter.py`**: Replaced bare `urlopen` with `requests.get(timeout=(8.0, 15.0), stream=True)`, bounded retries (`max_attempts=2`, exponential backoff), and a `30.0s` per-station stream deadline.
- **`wmo_synop_precip_adapter.py`**: Replaced `urlopen` with `requests.get(timeout=(8.0, 15.0))`, bounded retries (`2`), and a `45.0s` provider deadline.
- **`worker_scheduler.py`**: `_run_isolated_provider` isolates every provider (`noaa_gfs`: `180s`, `ecmwf_ifs`: `180s`, `ghcn_refresh`: `45s`, `awc_metar`: `45s`, `wmo_synop_24h_precip`: `50s`, `ecmwf_ifs_ensemble`: `180s`, `storage_integrity`: `90s`), classifying ticks into `COMPLETED`, `PARTIAL_SUCCESS`, `FAILED`, or `INTERRUPTED`, and releasing DB locks in `finally:`.
- **`get_operational_health()`**: Switched UI storage poll to `verify_object_store_integrity(sample_limit=3, head_only=True)` to prevent >25s `/api/operations/health` stalls.

## 5. Unique Worker Execution Evidence
Each tick generates a unique `execution_id` (`<worker_id>-<YYYYMMDDTHHMMSSZ>-<8hex>`) separate from deterministic `lock_key` (`cycle-tick-YYYYMMDD-HH`):
- Run 1: `stage21g-worker-1-20261204T041502Z-004090d0` (`lock_key: cycle-tick-20261204-04`)
- Run 2: `stage21g-worker-2-20261204T042622Z-1818fd85` (`lock_key: cycle-tick-20261204-04`)

## 6. Two or More Terminal Execution Results
1. **`stage21g-worker-1`** (`stage21g-worker-1-20261204T041502Z-004090d0`): Reached terminal state **`PARTIAL_SUCCESS`** (`IDLE`) in `596.04s` (`last_success_at_utc: 2026-12-04T04:24:58Z`), completing `noaa-gfs` and `wmo-synop-ogimet` (`2026-12-04 03Z` persisted) while isolating 4 upstream timeouts (`ecmwf-ifs`, `noaa-ncei-ghcn`, `noaa-awc-metar`, `ecmwf-ifs-ens`) and releasing `cycle-tick-20261204-04`.
2. **`stage21g-worker-2`** (`stage21g-worker-2-20261204T042622Z-1818fd85`): Exited **`0`**, terminal state **`PARTIAL_SUCCESS`** (`IDLE`, `2026-12-04T04:39:50Z`), completing `noaa-gfs` (`2026-12-04 00z`, `7/7` steps, `472` points), `observation_revisions` (`FINAL: 64`, `PROVISIONAL: 3070`), `forecast_verification` (`GFS: 89`, `IFS: 48`), and `storage_integrity` (`20/20`, `189,326,981` bytes `VERIFIED`), while isolating 5 timeouts and releasing `cycle-tick-20261204-04`.

## 7. SYNOP Raw Observation Audit
Audited all **56** Stage 2.1F `wmo-synop-ogimet` rows (`2026-11-27 03Z` – `2026-12-03 03Z`) against raw `AAXX` messages and `YYGGiw` timestamps:
- **`VALID_ZERO_PRECIPITATION`**: **49** (`i_R = 3`, `0.0 mm`)
- **`SYNOPTIC_24H_PERIOD_VERIFIED`**: **4** (`i_R = 2`, Sec 3 `6RRRt_R` with `t_R = /`):
  - `43128` Hyderabad `2026-11-27 03:00Z` (`yyggiw=27034`, `6020/` → `20.0 mm`)
  - `43279` Chennai `2026-11-28 03:00Z` (`yyggiw=28034`, `6004/` → `4.0 mm`)
  - `43279` Chennai `2026-11-29 03:00Z` (`yyggiw=29034`, `6996/` → `0.6 mm`)
  - `43279` Chennai `2026-12-02 03:00Z` (`yyggiw=02034`, `6991/` → `0.1 mm`)
- **`TRACE_PRECIPITATION`**: **3** (`6990/`, `QualityFlag.PRELIMINARY`): `43279` (`11-27 03Z`), `43128` (`11-28 03Z`), `43295` (`11-28 03Z`).
- Subsequent `stage21g-worker-1` ingestion added `2026-12-04 03Z` reports, bringing total persisted `wmo-synop-ogimet` rows to **64** (`61` valid + `3` trace across `8` stations and `8` dates).

## 8. India-Specific WMO Decoding Methodology
Per WMO Manual on Codes Vol. I.1 & Vol. II (Region II India national coding provisions), `03:00 UTC` (`08:30 IST`) Indian `AAXX` reports use Section 3 `6RRR/` (`t_R = /`) for precipitation accumulated since `03:00 UTC` of the previous day, or `i_R = 3` when no precipitation occurred. Added explicit `coding_convention` provenance (`INDIA_REGION_II_6RRR_SINCE_0300`, `INDIA_REGION_II_IR3_ZERO_0300UTC`, `STANDARD_7R24`, `STANDARD_6RRR4`, `OBSERVATION_INTERVAL_UNVERIFIED`), `station_country: "IN"`, and `yyggiw` verification.

## 9. Observation Interval Verification
Only `03:00 UTC` bulletins with `i_R = 3`, `7R24`, or `6RRR4` / India `6RRR/` receive `SYNOPTIC_24H_PERIOD_VERIFIED` (`[D-1 03:00Z, D 03:00Z]`). Non-`03Z` bulletins and partial `t_R` codes (`1, 2, 3`) are excluded/quarantined.

## 10. Reconciled Station and Report Counts
- Stage 2.1F baseline: **56** total (`49` zero + `4` measurable + `3` trace = `53` valid + `3` trace).
- Stage 2.1G live total: **64** total across `8` Indian stations (`42182`, `42647`, `42809`, `43003`, `43063`, `43128`, `43279`, `43295`), `0` missing/invalid, `latest_obs_date_utc: 2026-12-04`.

## 11. Independent Chennai Case Reproduction
- **Event**: `2026-12-01 00z` cycle, `[2026-12-01 03:00Z, 2026-12-02 03:00Z]`, Chennai (`43279`).
- **Observation**: Raw `AAXX 02034 43279 ... 333 ... 6991/` (`INDIA_REGION_II_6RRR_SINCE_0300`, Code Table 3590 `991` = **`0.1 mm`**).
- **Forecasts**: NOAA GFS `f027[0-27h] - f003[0-3h]` = **`5.0 mm`** (`err = +4.900 mm`); ECMWF IFS `f027[0-27h] - f003[0-3h]` = **`6.744 mm`** (`err = +6.644 mm`).

## 12. GFS Metric Reproduction
Independent calculation over the `16` Stage 2.1F matched pairs (`2026-12-01 00z` and `2026-12-02 00z`, `8` stations each):
- **Errors (`fc - obs`)**: `4` positive (`+4.900`, `+0.688`, `+2.937`, `+0.062`), `0` negative, `12` zero (`0.0` vs `0.0`).
- **Resolution of `MAE == Bias`**: Because `neg = 0`, `|err| == err` for all 16 pairs: `sum(err) = +8.587 mm`, `MAE = Bias = +8.587 / 16 = +0.537 mm`, `RMSE = sqrt(33.113 / 16) = 1.439 mm`. Sign convention (`fc - obs`) and grouping are verified correct.

## 13. ECMWF Metric Reproduction
- **Stage 2.1F 16-pair reproduction**: `3` positive (`+6.644`, `+1.038`, `+1.556`), `0` negative, `13` zero; `sum(err) = +9.238 mm`; `MAE = Bias = +0.577 mm`; `RMSE = sqrt(47.641 / 16) = 1.726 mm`.
- **Stage 2.1G updated live total (with `2026-12-03 00z` cycle matched against `2026-12-04 03Z` SYNOP)**: **`23` matched pairs across `3` independent `00z` cycles** (`EXPLORATORY`), `MAE = 0.494 mm`, `RMSE = 1.489 mm`, `mean_bias = +0.494 mm` (`1` quantized negative diff rejected cleanly as `NEGATIVE_DERIVED_PRECIPITATION`).

## 14. ECMWF ENS Precipitation Availability
Inspected live ECMWF Open Data `enfo` `.index` and GRIB2 via `eccodes 2.50.0` for `2026-12-03 00z` `step=3h` & `step=27h`:
- `50` perturbed members (`dataType='pf'`, `number=1..50`) with `shortName='tp'`, `paramId=228`, `stepType='accum'`, `startStep=0`, `endStep=3` (`0-3`) and `endStep=27` (`0-27`), `units='m'`. Control (`cf`) is separated and excluded.

## 15. ENS Ingestion and Member Completeness
- Ingested `2026-12-03 00z` `f003_tp.grib2` (`50/50` perturbed members) and `f027_tp.grib2` (`50/50` perturbed members) to Neon S3 and `ensemble_member_forecasts`.
- Implemented `reconstruct_ens_24h_tp_members` and `verify_ens_24h_precipitation_cycles` in [`backend/ensemble_engine.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/ensemble_engine.py), achieving **5 verified `03Z–03Z` ENS precipitation pairs across `1` independent `00z` cycle** (`bengaluru`: `42/50` valid members, `0.009 mm`; `chennai`: `50/50`, `2.271 mm`; `hyderabad`: `49/50`, `0.339 mm`; `kolkata`: `50/50`, `0.0 mm`; `mumbai`: `50/50`, `0.0 mm`; `3` stations `AWAITING_OBSERVATION`; `11` quantized negative member diffs rejected). `ensemble_mean_mae = 0.524 mm`, `ensemble_mean_rmse = 1.027 mm`, `ensemble_mean_bias = +0.524 mm`.

## 16. Six-Population Readiness Results
| Population | Observation Source | Init Cycles | Deficit (Cycles) | Matched Pairs | Deficit (Pairs) | Status | Calibration |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| GFS temperature | `noaa-awc-metar` | 4 / 30 | 26 | 89 / 120 | 31 | `EXPLORATORY` | `DEFERRED` |
| ECMWF IFS temperature | `noaa-awc-metar` | 2 / 30 | 28 | 48 / 120 | 72 | `EXPLORATORY` | `DEFERRED` |
| ECMWF ENS temperature | `noaa-awc-metar` | 1 / 30 | 29 | 6 / 120 | 114 | `INSUFFICIENT_SAMPLES` | `DEFERRED` |
| GFS precipitation | `wmo-synop-ogimet` | 2 / 30 | 28 | 16 / 120 | 104 | `INSUFFICIENT_SAMPLES` | `DEFERRED` |
| ECMWF IFS precipitation | `wmo-synop-ogimet` | 3 / 30 | 27 | 23 / 120 | 97 | `EXPLORATORY` | `DEFERRED` |
| ECMWF ENS precipitation | `wmo-synop-ogimet` | 1 / 30 | 29 | 5 / 120 | 115 | `INSUFFICIENT_SAMPLES` | `DEFERRED` |

## 17. Neon Database and Storage Verification
- `storage_integrity`: `20/20` objects, `189,326,981` bytes (`S3CompatibleObjectStore`), `corrupted_keys: []`, `status: VERIFIED`.
- Both `f003_tp.grib2` and `f027_tp.grib2` ENS artifacts archived and SHA-256 read-back verified in `s3://monsoonverse-artifacts`.

## 18. Frontend and Backend Changes
- [`backend/providers/ghcn_observation_adapter.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/providers/ghcn_observation_adapter.py): Bounded `requests.get(timeout=(8,15), stream=True)` + retries + `30s` deadline.
- [`backend/providers/wmo_synop_precip_adapter.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/providers/wmo_synop_precip_adapter.py): Bounded `requests.get` + India Region II `coding_convention`, `station_country`, `yyggiw` provenance.
- [`backend/worker_scheduler.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/worker_scheduler.py): Daemon-thread `_run_isolated_provider`, unique `execution_id`, `PARTIAL_SUCCESS`/`FAILED`/`INTERRUPTED` classification, ENS `f003`/`f027` `tp` integration, `latest_execution`, enriched `wmo_synop_freshness`, and fast `head_only=True` UI health check.
- [`backend/ensemble_engine.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/ensemble_engine.py): `reconstruct_ens_24h_tp_members` and `verify_ens_24h_precipitation_cycles`.
- [`dashboard/src/pages/ForecastTrustCenterPage.tsx`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/dashboard/src/pages/ForecastTrustCenterPage.tsx): Worker `latest_execution` details, enriched SYNOP counts, and per-model 24h `tp` skill metrics.
- [`tests/test_stage2_1g_resilience_and_ens_tp.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/tests/test_stage2_1g_resilience_and_ens_tp.py): New Stage 2.1G regression tests.

## 19. Full Regression Results
- **Backend (`~/.venv_wsl_test/bin/pytest -q` in WSL2)**: **`159 passed`** in `78.72s` (`0` failed, `0` skipped — Torch, NetCDF4, ecCodes all executed).
- **Frontend (`npx tsc --noEmit && npm run build && npx vitest run`)**: **`15` files / `69` tests passed** in `25.32s`; TypeScript & Vite production build passed.
- **Secret Scan**: `NO_EXPOSED_SECRETS_FOUND`.

## 20. Browser QA
Verified on `http://127.0.0.1:4173` (Forecast Trust Center) with `0` console errors and `0` HTTP 4xx/5xx errors across `35` network requests:
- `stage21g-worker-2` (`stage21g-worker-2-20261204T042622Z-1818fd85`), `PARTIAL_SUCCESS`, `Timeouts: 5`, `Locks: 3`, `HOST_NOT_PROVISIONED`.
- All 6 populations rendered (`ECMWF IFS precipitation`: `3 / 30` `EXPLORATORY`; `ECMWF ENS precipitation`: `1 / 30` `INSUFFICIENT_SAMPLES`).
- Stage 2.1G banner rendered `FIRST_24H_PRECIPITATION_MATCH_VERIFIED`, `WMO SYNOP (03Z): 64 total`, and live `GFS` / `IFS` / `ENS` MAE/RMSE/Bias.

## 21. Frozen Model Hash Verification
All three frozen checkpoint SHA-256 hashes verified unchanged:
- `artifacts/local_resnet_v4/model.pt`: `5773532aca4b9d59f335aa6e547f3f19ba6ff685ea028ac27f7e6d4d3edfa6f4`
- `artifacts/local_resnet_v3/model.pt`: `9be5ff49724110b3be1483eaa130a6155dda30a96432f98bfbe1f917f62a0c3e`
- `artifacts/model.pt`: `1eba8c5c2f09aa83f98b071872296eae94c83bf255c48216874db00eeaf1b208`

## 22. Deployment-Host Limitations
Local WSL2 suspends when the Windows workstation sleeps. No always-on Linux VM/server is provisioned (`HOST_NOT_PROVISIONED`, `production_deployment_ready: false`); `deploy/systemd/monsoonverse-worker.{service,timer}` remain ready for deployment on a non-root `monsoonverse` user once an always-on host is provisioned.

## 23. Remaining Scientific and Operational Blockers
- All 6 populations remain below `>= 30` independent init cycles and `>= 120` matched pairs (`INSUFFICIENT_SAMPLES` / `EXPLORATORY`; calibration `DEFERRED`).
- Upstream `noaa-ncei-ghcn` and `ecmwf-ifs-ens` (when fetching 3 full slices sequentially) can hit timeouts on slow network days.

## 24. Final Acceptance Classification
- `WORKER_RESILIENCE_VERIFIED`
- `TWO_TERMINAL_EXECUTIONS_VERIFIED`
- `PROVIDER_FAILURE_ISOLATION_VERIFIED`
- `SYNOP_INDIA_CODING_VERIFIED`
- `OBSERVATION_INTERVAL_VERIFIED`
- `METRIC_REPRODUCTION_VERIFIED`
- `ENS_PRECIPITATION_INGESTION_VERIFIED`
- `ENS_PRECIPITATION_MATCH_VERIFIED`
- `HOST_NOT_PROVISIONED`
- `INSUFFICIENT_SAMPLES` (for statistical skill claims & calibration across all 6 populations)

## 25. Recommended Next Task
Provision an always-on Linux host with `deploy/systemd/monsoonverse-worker.timer` (or an authorized zero-cost GitHub Actions / Linux cron runner) to autonomously accumulate `>= 30` independent `00z` cycles and `>= 120` matched pairs across all 6 populations before enabling Stage 2.1C Brier/CRPS/reliability calibration. Changes remain uncommitted and unpushed on `feature/conversational-location-explorer` pending user authorization.
