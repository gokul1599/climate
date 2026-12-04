# STAGE 2.1E — OPERATIONAL FORECAST ACCUMULATION, RELIABLE WORKER SCHEDULING & 24-HOUR PRECIPITATION VERIFICATION

**Date:** 2026-12-03  
**Project:** MonsoonVerse — Multiverse of Monsoon (`https://github.com/gokul1599/climate`)  
**Branch / Baseline Commit:** `feature/conversational-location-explorer` (`c79a299`)

---

## 1. Initial Repository & Branch Status

- Audited `feature/conversational-location-explorer` at HEAD `c79a299`; clean working tree before Stage 2.1E changes.
- Preserved all existing Stage 2.1D forecast/ensemble data, Stage 2.2B/2.2B.1 climatology tables, and frozen model checkpoints.

---

## 2. Existing Operational Worker Audit

- Audited `backend/worker_cli.py` (`--health`, `--once`, `--daemon`, `SIGINT`/`SIGTERM` handlers), `backend/worker_scheduler.py` (`acquire_worker_lock`, `release_worker_lock`, `record_worker_heartbeat`, `run_scheduled_cycle_tick`, `verify_object_store_integrity`), `backend/forecast_archival.py`, and `backend/providers/ecmwf_grib_decoder.py`.
- Reused the existing DB-locked scheduler (`worker_locks` with TTL recovery) and Neon S3 archival without creating a duplicate queue or scheduler.

---

## 3. Actual Systemd Service / Timer Status

- Templates exist at `deploy/systemd/monsoonverse-worker.service` (`Type=oneshot`, `User=monsoonverse`, `ProtectSystem=strict`, `NoNewPrivileges=true`, `KillSignal=SIGTERM`) and `deploy/systemd/monsoonverse-worker.timer` (`OnCalendar=hourly`, `Persistent=true`).
- **Actual WSL2 Check (`systemctl --user status monsoonverse-worker.timer`):** `systemd` is PID 1 in WSL2, **but `Unit monsoonverse-worker.timer could not be found`** — the timer is **configured in repo templates (`SCHEDULER_CONFIGURED`)**, NOT installed/enabled as a system service on this host.

---

## 4. WSL2 Operational Limitations

- WSL2 on a developer laptop is **not** a dependable 24/7 production server: laptop sleep, shutdown, or WSL2 VM termination halts scheduled ingestion.
- Continuous `>= 30`-day forecast/observation accumulation requires deploying `deploy/systemd/monsoonverse-worker.{service,timer}` on an always-on Linux VM or cloud container scheduler.

---

## 5. Worker Reliability Improvements

- Extended `run_scheduled_cycle_tick` (`backend/worker_scheduler.py`) with:
  - Isolated `wmo-synop-24h-precip` ingestion step (`try/except` so a single provider failure never blocks GFS/ECMWF/METAR).
  - Updated GFS (`lead_hours=[0, 3, 6, 12, 18, 24, 27]`) and ECMWF IFS (`step_hours_list=[0, 3, 6, 12, 18, 24, 27]`) step schedules so `00z` runs capture `f003` and `f027` for exact `03:00 UTC`–`03:00 UTC` 24h precipitation alignment.

---

## 6. Repeated Execution Evidence

- Executed two consecutive `worker_cli --once` ticks (`wsl-stage21e-tick1` and `wsl-stage21e-tick2`) in WSL2 `~/.venv_wsl_test`:
  - `tick1` completed at `2026-12-03T16:20:39Z`, persisting GFS/IFS/ENS/METAR/SYNOP/S3 integrity (`20/20` objects, `176,172,453` bytes, `status: VERIFIED`), and `tick2` demonstrated duplicate-run lock guarding within the same UTC hour.

---

## 7. Observation Provider Comparison (24h Precipitation)

| Provider | Indep. Station Obs | Known 24h Window | India Coverage | QC Metadata | Latency | Live Access | Decision |
|---|---|---|---|---|---|---|---|
| **WMO FM-12 SYNOP (Ogimet GTS)** | Yes | Yes (`03:00 UTC`–`03:00 UTC`, `6RRRt_R` & `i_R=3`) | 8/8 mapped WMO stations | High (`i_R`, `t_R`, `AAXX`) | Real-time (<1h) | **Live HTTP 200** | **SELECTED** |
| **NOAA GHCN-Daily** | Yes | `SOURCE_INTERVAL_UNVERIFIED` | 1/6 active (`13d` lag) | `MFLAG`/`QFLAG`/`SFLAG` | 13+ days | Live (`2026-11-20` max) | Kept quarantined |
| **NOAA AWC METAR** | Yes | N/A (`precip_keys=[]` in India) | 6/6 airports (`t2m`/`wspd`) | `UTC_INSTANT_SYNOP` | Real-time | Live (`t2m` only) | Used for `t2m` only |
| **NOAA ISD (`global-hourly`)** | Yes | `AA1` period hours | 0 rows `2026-11-20..12-03` | High | >14 days | Empty/HTML | Rejected |
| **IMD Portal (`imdpune.gov.in`)** | Yes | Yes (`08:30 IST`) | All India | Authoritative | Portal | `TLS_OR_PORTAL_GATED` | Blocked (`SSL`) |

---

## 8. Selected Provider & Licensing Details

- **Selected:** `wmo-synop-ogimet` (`backend/providers/wmo_synop_precip_adapter.py`), retrieving WMO GTS `AAXX` surface synoptic reports (WMO Resolution 40 open meteorological exchange).

---

## 9. Station Inventory & Coverage

- Queried all **8** Indian WMO stations (`43003` Mumbai, `42182` Delhi, `42809` Kolkata, `43279` Chennai, `43295` Bengaluru, `43128` Hyderabad, `43063` Pune, `42647` Ahmedabad) over `days_back=7`.
- Live run (`task-8128`): `56` valid `03:00 UTC` 24-hour precipitation rows parsed and persisted to Neon PostgreSQL; raw CSV archived to `s3://monsoonverse-artifacts/observations/wmo_synop/india_03z_20261203T1600Z.csv` (SHA-256 `27ddd789...`).

---

## 10. Exact Precipitation Observation Intervals

- Every persisted `wmo-synop-ogimet` row has:
  - `observed_at_utc`: exact `03:00:00+00:00` (`08:30 IST`)
  - `reporting_interval`: `SYNOPTIC_24H_PERIOD_VERIFIED`
  - `maturity_status`: `FINAL`
  - `provenance.interval_start_utc`: `D-1 03:00:00+00:00`
  - `provenance.interval_end_utc`: `D 03:00:00+00:00`
  - `i_R = 3` decoded as `0.0 mm`; `i_R in (1, 2)` decoded via WMO Code Table 3590 (`990` -> `0.0`, `991..999` -> `0.1..0.9 mm`, `001..989` -> `1..989 mm`) only when `t_R in ('4', '/')`; non-24h `t_R` rejected as `PARTIAL_DAY_ACCUMULATION`.

---

## 11. GFS / IFS Precipitation Accumulation Semantics

- **ECMWF IFS (`ecmwf-ifs-0p25`):** `tp` is cumulative since initialization (`00z`). Exact `03z`–`03z` 24h accumulation is `tp(f027) - tp(f003)`.
- **NOAA GFS (`noaa-gfs-0p25`):** `tp` uses mixed 3h/6h PDT 4.8 buckets (`f003` = `0..3h`, `f006` = `0..6h`, `f012` = `6..12h`, `f018` = `12..18h`, `f024` = `18..24h`, `f027` = `24..27h`). Exact `03z`–`03z` 24h accumulation is `(tp(f006) - tp(f003)) + tp(f012) + tp(f018) + tp(f024) + tp(f027)`.

---

## 12. Matching Methodology (`match_24h_precipitation_records`)

- Rejects `00z`–`00z` forecasts lacking `f003`/`f027` as `TEMPORAL_MISMATCH` (never compares `00z–00z` against `03z–03z`).
- Rejects GHCN-Daily rows with `SOURCE_INTERVAL_UNVERIFIED`.
- Enforces `grid_distance_km <= 35.0` (`SPATIAL_MISMATCH`), `unit == 'mm'` (`UNIT_MISMATCH`), and `quality_flag == 'valid'` (`QUALITY_REJECTED`).

---

## 13. Matched & Rejected Case Counts (Live Neon State)

- **GFS `tp`:** `0` matched pairs; rejected: `29` `SOURCE_INTERVAL_UNVERIFIED`, `32` `TEMPORAL_MISMATCH` (older cycles without `f003`/`f027`), `24` `NON_00Z_CYCLE_EXCLUDED`.
- **ECMWF IFS `tp`:** `0` matched pairs; rejected: `29` `SOURCE_INTERVAL_UNVERIFIED`, `16` `TEMPORAL_MISMATCH`, `8` `NON_00Z_CYCLE_EXCLUDED`, `7` `AWAITING_VALID_TIME` (`2026-12-03 00z` waiting for `2026-12-04 03:00Z`), `1` `QUALITY_REJECTED`.

---

## 14–16. Forecast Cycles, Independent Cycles & 6-Population Verification Matrix

| Population | Observation Source | Init Cycles | Matched Pairs | Status | Calibration |
|---|---|---:|---:|---|---|
| GFS temperature | `noaa-awc-metar` (`UTC_INSTANT_SYNOP`) | 3 / 30 | 71 / 120 | `EXPLORATORY` | `DEFERRED` |
| ECMWF IFS temperature | `noaa-awc-metar` (`UTC_INSTANT_SYNOP`) | 1 / 30 | 24 / 120 | `EXPLORATORY` | `DEFERRED` |
| ECMWF ENS temperature | `noaa-awc-metar` (`UTC_INSTANT_SYNOP`) | 1 / 30 | 6 / 120 | `INSUFFICIENT_SAMPLES` | `DEFERRED` |
| GFS precipitation | `wmo-synop-ogimet` (`03Z-03Z`) | 0 / 30 | 0 / 120 | `INSUFFICIENT_SAMPLES` | `DEFERRED` |
| ECMWF IFS precipitation | `wmo-synop-ogimet` (`03Z-03Z`) | 0 / 30 | 0 / 120 | `INSUFFICIENT_SAMPLES` | `DEFERRED` |
| ECMWF ENS precipitation | `wmo-synop-ogimet` (`03Z-03Z`) | 0 / 30 | 0 / 120 | `INSUFFICIENT_SAMPLES` | `DEFERRED` |

---

## 17–19. Deterministic, Ensemble & Calibration Eligibility

- Deterministic skill (`MAE`, `RMSE`, `Bias`, cluster-bootstrap CI) is `EXPLORATORY` for `t2m` (`3` GFS / `1` IFS cycles) and `INSUFFICIENT_SAMPLES` for `tp`.
- Ensemble Brier Score, CRPS, reliability diagrams, and calibration remain **suppressed / `CALIBRATION_DEFERRED`** across all 6 populations until `>= 30` independent init cycles and `>= 120` matched pairs accumulate.

---

## 20. Neon Database & Storage Evidence

- `storage_integrity`: `20/20` sampled objects verified (`176,172,453` bytes, `0` corrupted keys).
- `wmo-synop-ogimet`: `56` valid 24h `tp` rows persisted; `s3://monsoonverse-artifacts/observations/wmo_synop/india_03z_20261203T1600Z.csv`.

---

## 21. API & Dashboard Changes

- Added `GET /api/forecast-intelligence/verification-readiness` (`backend/forecast_intelligence_routes.py`, `backend/worker_scheduler.py`).
- Integrated `Stage 2.1E Six-Population Verification Readiness` table into `dashboard/src/pages/ForecastTrustCenterPage.tsx`.

---

## 22–23. Full Backend, Frontend & Validator Results

- **WSL2 Linux Backend `pytest -q` (`~/.venv_wsl_test`):** **`149 passed in 204.54s (0:03:24)`** (0 failed, 0 skipped, including `tests/test_stage2_1e_precip_and_worker.py`, PyTorch, NetCDF4, and ecCodes).
- **Frontend (`dashboard/`):** `npx vitest run` (`15` files, `69` tests passed); `tsc && vite build` passed (`42.50s`).
- **Validators & Secret Scan:** `python -m monsoon_r1.repo_scan .` passed; `python -m monsoon_r1.schema_validator http://127.0.0.1:8000` passed all 6 `/simulate` checks; secret scan `[]` (`0` hits).

---

## 24. Browser QA Evidence

- **URL:** `http://127.0.0.1:4173/` → **Forecast Trust Center**
- **Screenshot:** `C:/Users/gokul/.gemini/antigravity/brain/bbfdc898-98bc-4568-bc9c-1daa57699f66/browser_evidence/027ad893-a543-4282-a66b-1a60c76e56be/final_step_14.png`
- **Observed:** `0` console errors, `0` failed HTTP requests, all 6 population rows rendered with live Neon counts, `DEFERRED` calibration, and suppressed Brier/CRPS.

---

## 25. Frozen Checkpoint Verification

- `artifacts/local_resnet_v4/model.pt`: `5773532aca4b9d59f335aa6e547f3f19ba6ff685ea028ac27f7e6d4d3edfa6f4` (unchanged)
- `artifacts/local_resnet_v3/model.pt`: `9be5ff49724110b3be1483eaa130a6155dda30a96432f98bfbe1f917f62a0c3e` (unchanged)
- `artifacts/model.pt`: `1eba8c5c2f09aa83f98b071872296eae94c83bf255c48216874db00eeaf1b208` (unchanged)

---

## 26. Remaining Operational & Scientific Blockers

1. **Always-On Linux Host Required:** WSL2 on a laptop is not a 24/7 production server; `monsoonverse-worker.timer` must be deployed on an always-on Linux VM/container to accumulate `>= 30` daily `00z` cycles.
2. **Sample Deficit:** `0/30` cycles for `tp` (first `03z–03z` valid time for the newly ingested `2026-12-03 00z` cycle arrives `2026-12-04 03:00Z`) and `1–3/30` cycles for `t2m`.

---

## 27. Final Acceptance Classification

- `WORKER_IMPLEMENTED` · `SCHEDULER_CONFIGURED` · `OBSERVATION_PROVIDER_VERIFIED` · `PRECIPITATION_INTERVAL_VERIFIED` · `FORECAST_CYCLE_PERSISTENCE_VERIFIED` · `MATCHING_VERIFIED`
- `SCHEDULED_EXECUTION_VERIFIED` (2 consecutive manual ticks in WSL2; `PRODUCTION_OPERATIONAL` **NOT** claimed on laptop WSL2)
- `DETERMINISTIC_SKILL_VERIFIED` / `ENSEMBLE_SKILL_VERIFIED`: **`INSUFFICIENT_SAMPLES`** · **`CALIBRATION_DEFERRED`**

---

## 28. Recommended Next Task

- **Selected Next Task:** **Always-On Cloud/Linux Worker Deployment (`deploy/systemd/monsoonverse-worker.timer` on a 24/7 Linux host) + 30-Day Cycle Accumulation Monitoring** until all 6 populations cross `>= 30` independent `00z` cycles and `>= 120` matched pairs, unlocking `DETERMINISTIC_SKILL_VERIFIED`, `ENSEMBLE_SKILL_VERIFIED`, and chronological split calibration.
- **Why First:** Every ingestion, decoding, 24h `03Z–03Z` precipitation matching, and verification component is now built and tested; only continuous 24/7 execution over 30 days separates MonsoonVerse from full statistical skill and calibration promotion.
