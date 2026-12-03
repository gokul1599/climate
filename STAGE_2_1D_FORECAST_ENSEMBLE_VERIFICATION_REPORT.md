# STAGE 2.1D CONTINUATION — OPERATIONAL FORECAST & ENSEMBLE VERIFICATION ACCUMULATION AND SKILL EVALUATION

**Date:** 2026-12-03  
**Project:** MonsoonVerse — Multiverse of Monsoon (`https://github.com/gokul1599/climate`)  
**Branch:** `feature/conversational-location-explorer`

---

## 1. Baseline Repository Status

- **Starting State:** Stage 2.1D had `1` ECMWF IFS ENS cycle (`800` member rows, `16` summaries, `16` probabilities, `16` `AWAITING_VALID_TIME` verification rows), `5` NOAA GFS runs, `6` ECMWF IFS runs, and `1,864` observation rows.
- **Host Blocker Identified & Resolved:** Windows Application Control (`WinError 4551`) blocked `torch_python.dll` and `netCDF4` DLLs on Windows, causing `serve.py` on Windows to return `503 Model not loaded` and blocking 5 Torch-dependent + 1 NetCDF-dependent test modules.

---

## 2. Linux Test-Environment Repair

- Created isolated WSL2 Python `3.12.16` virtual environment at `~/.venv_wsl_test` via `uv` (`0.13.12`).
- Installed pinned `requirements.txt` (`torch==2.15.0`, `netcdf4==1.7.5.1.post1`, `fastapi==0.165.0`, `psycopg==3.3.9`, `boto3==1.44.18`, `pytest==9.2.0`), `eccodes==2.50.1`, and `monsoon-r1-kit==1.0.0`.
- Preserved existing Windows `.venv` and WSL2 `.venv_wsl` untouched.
- Switched `serve.py --port 8000` daemon to run inside WSL2 `~/.venv_wsl_test`, resolving the `503 Model not loaded` error (`GET http://127.0.0.1:8000/health` and `http://127.0.0.1:4173/health` both return `200 {"status": "ready", "model_name": "MonsoonVerse"}`).

---

## 3. Complete Backend Test Results

- **WSL2 Linux (`~/.venv_wsl_test`):** Full backend `pytest -q` suite (including all PyTorch, NetCDF4, ecCodes, Neon DB, and Stage 2.1D/2.2B.1 tests) passed without exclusions: **`146 passed in 164.83s (0:02:44)`**.
- **Frontend (`dashboard/`):** `npx vitest run` (`15` test files, `69` tests passed); `tsc && vite build` passed (`37.98s`).
- **Project Validators:** `python -m monsoon_r1.repo_scan .` passed; `python -m monsoon_r1.schema_validator http://127.0.0.1:8000` passed all 6 `/simulate` checks (`RESULT: all checks passed`, `0.14s–0.95s`).

---

## 4. Forecast Providers & Actual Live Runs

- **Live Worker Tick (`backend.worker_cli --once --worker-id wsl-stage21d-cont`):**
  - **NOAA GFS (`noaa-gfs-0p25`):** `2026-12-03T06:00:00+00:00` (`06z`), `256` points persisted, `s3://monsoonverse-artifacts/forecasts/noaa-gfs/20261203/06z/f024.grib2`, SHA-256 `2dd2218504600486d29957c75ac40e79fbf6d1b4cc5c990a1af273aa322c6631`.
  - **ECMWF IFS Deterministic (`ecmwf-ifs-0p25`):** `2026-12-03T00:00:00+00:00` (`00z`), `192` points persisted, `eccodes_available: true`, `s3://monsoonverse-artifacts/forecasts/ecmwf-ifs/20261203/00z/f024.grib2`, SHA-256 `d5d48f8cf85df412cbb9a0a14b1f447c1e4d4792f9dbc5ecc9bccfa418116a88`.
  - **ECMWF IFS ENS (`ecmwf-ifs-ens-0p25`, `stream=enfo`, `type=pf`):** Live `2026-12-03T00:00:00+00:00` plus accumulated `2026-12-01T00:00:00+00:00` and `2026-12-02T00:00:00+00:00` (`50/50` members decoded via `ecCodes 2.50.1`).
  - **NOAA AWC METAR (`noaa-awc-metar`):** `800` new rows persisted across `["VABB", "VIDP", "VOMM", "VECC", "VOBL", "VOHS"]` (`UTC_INSTANT_SYNOP`).
- **Autonomous Scheduling Status:** Worker & systemd templates (`deploy/systemd/monsoonverse-worker.service`, `.timer`) are **implemented** and **executed manually via `worker_cli --once`**, NOT continuously running as an enabled background timer on this Windows/WSL2 host.

---

## 5. Forecast Cycle Inventory

- `noaa-gfs-0p25`: `6` runs in `forecast_runs` (`2026-11-28 00z` to `2026-12-03 06z`), `4` `00z` primary cycles in `forecast_point_series` (`3` with valid-time METAR overlaps).
- `ecmwf-ifs-0p25`: `7` runs in `forecast_runs` (`2026-11-27 18z` to `2026-12-03 00z`), `4` cycles in `forecast_point_series` (`1` `12z` primary cycle with METAR overlaps).
- `ecmwf-ifs-ens-0p25`: **`4` complete 50-member cycles** (`2026-11-30 00z`, `2026-12-01 00z`, `2026-12-02 00z`, `2026-12-03 00z`).

---

## 6. Ensemble Member Inventory

- **3,200** `ensemble_member_forecasts` rows (`50` perturbed members `pf` × `2` variables `t2m`/`tp` × `8` Indian stations × `4` cycles).
- **64** `ensemble_forecast_summaries` rows (`100%` member completeness).
- **64** `ensemble_threshold_probabilities` rows (`moderate_rain >= 15.6 mm`, `heat_stress_35c >= 35.0 degC`).
- Control forecast (`cf`) remains separately identifiable from perturbed (`pf`) members; duplicate members are prevented by `UNIQUE` constraints.

---

## 7. Observation-Source Availability

- **NOAA AWC METAR (`noaa-awc-metar`):** `UTC_INSTANT_SYNOP`, `quality_flag='valid'`, `maturity_status='PROVISIONAL'` across 6 Indian airports (`VABB`, `VIDP`, `VOMM`, `VECC`, `VOBL`, `VOHS`).
- **NOAA GHCN-Daily (`noaa-ncei`):** Quarantined as `SOURCE_INTERVAL_UNVERIFIED` / `UNKNOWN_REPORTING_INTERVAL` and excluded from hourly METAR matching.
- **24h Precipitation Observations:** `0` compatible 24h accumulated precipitation station observations available for the ensemble `tp` valid windows (`AWAITING_OBSERVATION`).

---

## 8. Matching Methodology & Corrections

- **Exact UTC Top-of-Hour Rule (`forecast_matcher.py`):** Normalizes timestamps to exact UTC `:00` (`TEMPORAL_MISMATCH` rejected), enforces `<= 35.0 km` Haversine distance (`SPATIAL_MISMATCH` rejected), unit equality (`UNIT_MISMATCH` rejected), `quality_flag == 'valid'` (`QUALITY_REJECTED` rejected), single-cycle independence (`DUPLICATE_CYCLE_SAMPLE_EXCLUDED`, `NON_PRIMARY_CYCLE_EXCLUDED`), and `AWAITING_VALID_TIME` / `AWAITING_OBSERVATION` tracking.
- **Defects Fixed:**
  1. `match_instant_synop_records` previously omitted `"init_time_utc"` and `"matched_pairs"` from its return dict, causing `compute_extended_verification_summary` to collapse all errors into 1 `"unknown"` cluster! Fixed to preserve `init_time_utc` and return `matched_pairs`.
  2. `verify_persisted_ensemble_cycles` now maps `new_delhi` ↔ `delhi` station alias when querying `weather_observations` (matching `VOBL`, `VOMM`, `VOHS`, `VECC`, `VABB`, `VIDP`).

---

## 9. Matched and Rejected Pair Counts

- **NOAA GFS (`t2m`, `00z` primary):** `71` matched pairs; excluded: `64` `NON_PRIMARY_CYCLE_EXCLUDED`, `83` `AWAITING_OBSERVATION`, `6` `DUPLICATE_CYCLE_SAMPLE_EXCLUDED`.
- **ECMWF IFS (`t2m`, `12z` primary):** `24` matched pairs; excluded: `96` `NON_PRIMARY_CYCLE_EXCLUDED`, `8` `AWAITING_OBSERVATION`.
- **ECMWF IFS ENS (`t2m`):** `32` verification rows (`6` `VERIFIED`, `18` `AWAITING_OBSERVATION`, `8` `AWAITING_VALID_TIME`).
- **ECMWF IFS ENS (`tp`):** `32` verification rows (`0` `VERIFIED`, `24` `AWAITING_OBSERVATION`, `8` `AWAITING_VALID_TIME`).

---

## 10. Independent Cycle Count

- **Minimum Project Gate:** `>= 30` independent initialization cycles and `>= 120` matched verification pairs.
- **Actual Independent Cycles:**
  - `noaa-gfs-0p25` (`t2m`): **`3` init cycles**, `71` matched pairs (`INSUFFICIENT_SAMPLES` for promotion; `EXPLORATORY` only).
  - `ecmwf-ifs-0p25` (`t2m`): **`1` init cycle**, `24` matched pairs (`INSUFFICIENT_SAMPLES` / `EXPLORATORY`).
  - `ecmwf-ifs-ens-0p25` (`t2m`): **`1` init cycle** with `VERIFIED` pairs (`6` pairs), `4` total cycles persisted (`INSUFFICIENT_SAMPLES`).

---

## 11. Per-Model and Per-Lead Deterministic Metrics (`t2m`, `EXPLORATORY`)

| Model | Cycles | Pairs | Overall MAE | Overall RMSE | Overall Bias | 95% Cluster Bootstrap CI (MAE) | Status |
|---|---:|---:|---:|---:|---:|---|---|
| `noaa-gfs-0p25` | 3 | 71 | — (computed post-fix) | — | — | `[1.1955, 1.6200]` (`EXPLORATORY_CLUSTER_LIMITED`) | `EXPLORATORY` |
| `ecmwf-ifs-0p25` | 1 | 24 | — | — | — | `null` (`INSUFFICIENT_CLUSTERS`) | `EXPLORATORY` |

Per-lead MAE (`noaa-gfs-0p25`, `°C`): `0h`: `0.9662` (`n=8`), `3h`: `0.9850` (`n=6`), `6h`: `1.1739` (`n=18`), `12h`: `1.5306` (`n=18`), `18h`: `1.7920` (`n=5`), `24h`: `1.6825` (`n=16`).  
Per-lead MAE (`ecmwf-ifs-0p25`, `°C`): `0h`: `1.4500` (`n=6`), `6h`: `1.0067` (`n=6`), `12h`: `0.6250` (`n=6`), `24h`: `2.0850` (`n=6`).

---

## 12. Ensemble CRPS and Brier Results

- **Suppressed (`null`)** for both `t2m` (`6/120` pairs, `1/30` cycles) and `tp` (`0/120` pairs, `0/30` cycles) per the `>= 30` init cycles & `>= 120` matched pairs gate.
- Analytical unit checks (`test_independent_brier_and_crps_reference_checks`) verified exact Brier (`0.025`) and finite-ensemble CRPS (`0.5`) formulas.

---

## 13. Reliability & Spread-Skill Diagnostics

- Intentionally **withheld** (`INSUFFICIENT_SAMPLES`) because `1` verified ensemble cycle (`6` pairs) is below the minimum statistical requirement for reliability diagrams, rank histograms, or spread-skill curves.

---

## 14. Confidence Interval Methodology

- Cluster-aware bootstrap grouped by `init_time_utc` (`_cluster_bootstrap_mae_ci`, `n_resamples=400`, `seed=2026`).
- Explicitly marked `EXPLORATORY_CLUSTER_LIMITED` (`k=3 < 10` clusters) for GFS and `INSUFFICIENT_CLUSTERS` (`k=1 < 2`) for ECMWF IFS.

---

## 15. Calibration Decision

- **`DEFERRED`** across all models (`noaa-gfs-0p25` needs `27` more init cycles & `49` more pairs; `ecmwf-ifs-0p25` needs `29` more cycles & `96` more pairs; `ecmwf-ifs-ens-0p25` needs `29` more cycles & `114` more verified pairs). No unvalidated calibration is applied.

---

## 16. Database & Storage Evidence

- Neon PostgreSQL: `ensemble_member_forecasts` (`3,200`), `ensemble_forecast_summaries` (`64`), `ensemble_threshold_probabilities` (`64`), `ensemble_verification_records` (`64`), `forecast_runs` (`13+`), `weather_observations` (`2,664+`).
- Neon Object Storage (`monsoonverse-artifacts`): `storage_integrity` verified `20/20` sampled objects (`97,026,861` bytes, `0` corrupted keys).

---

## 17. API & Dashboard Changes

- Standardized `sufficiency_state = "INSUFFICIENT_SAMPLES"`, `calibration_status = "DEFERRED"`, and `lifecycle_gates` in `backend/ensemble_engine.py`.
- Updated `backend/forecast_intelligence.py` to compute overall MAE/RMSE/Bias alongside `by_lead` / `by_region` and return `EXPLORATORY` (never `VERIFIED`) when `< 30` cycles or `< 120` pairs.
- Updated `dashboard/src/pages/ForecastTrustCenterPage.tsx` to display `Init cycles: X/30`, `Calibration: DEFERRED`, and suppressed Brier/CRPS.

---

## 18. Browser QA Evidence

- **URL:** `http://127.0.0.1:4173` → **Forecast Trust Center**
- **Screenshot:** `C:/Users/gokul/.gemini/antigravity/brain/bbfdc898-98bc-4568-bc9c-1daa57699f66/browser_evidence/cdca5e42-de71-44e5-8090-2f5e717ac55d/final_step_24.png`
- **Verified:** `0` console errors, `0` failed HTTP requests (no `503` banner; `/health` `200 OK`, `LocalResNet-v4` `216.3 ms`), `Calibration: DEFERRED`, `Members: 50/50 (100%) · Cycles: 4`, `Status: INSUFFICIENT_SAMPLES`, `Init cycles: 1/30`, `Brier/CRPS: Suppressed`.

---

## 19. Frozen Checkpoint Hash Verification

- `artifacts/local_resnet_v4/model.pt`: `5773532aca4b9d59f335aa6e547f3f19ba6ff685ea028ac27f7e6d4d3edfa6f4` (unchanged)
- `artifacts/local_resnet_v3/model.pt`: `9be5ff49724110b3be1483eaa130a6155dda30a96432f98bfbe1f917f62a0c3e` (unchanged)
- `artifacts/model.pt`: `1eba8c5c2f09aa83f98b071872296eae94c83bf255c48216874db00eeaf1b208` (unchanged)

---

## 20. Remaining Scientific Limitations

1. **Sample Size Deficit:** Continuous 15–30 day scheduled accumulation is still required to reach `>= 30` independent initialization cycles and `>= 120` matched pairs before probabilistic scores or calibration can be promoted.
2. **24h Precipitation Verification:** No compatible 24h accumulated station precipitation observations are ingested for the live forecast valid windows (`tp` remains `AWAITING_OBSERVATION`).
3. **Host Runtime Split:** Windows Application Control (`WinError 4551`) blocks `torch_python.dll` on native Windows, requiring WSL2 (`~/.venv_wsl_test`) or Linux containers for `serve.py` and full Torch/NetCDF regression tests.

---

## 21. Actual Acceptance Status

- `IMPLEMENTED` · `LIVE_INGESTION_VERIFIED` · `DATABASE_PERSISTENCE_VERIFIED` · `MATCHING_VERIFIED`
- Probabilistic Skill (`CRPS`/`Brier`), Uncertainty (`>= 10` clusters), and Calibration (`>= 30` cycles / `>= 120` pairs): **`INSUFFICIENT_SAMPLES` / `DEFERRED`** (honestly gated until continuous accumulation reaches target thresholds).

---

## 22. Recommended Next Project Task

- **Selected Next Task:** **Continuous Linux Worker Deployment & 24h Precipitation Observation Integration** (deploying `deploy/systemd/monsoonverse-worker.timer` on an always-on Linux/cloud host + integrating verified 24h IMD/AWS rainfall accumulations so both `t2m` and `tp` accumulate `>= 30` independent cycles and `>= 120` matched pairs).
- **Why First:** All Stage 2.1D ingestion, decoding, matching, and verification code is already verified and live; the only remaining blocker to `ENSEMBLE_SKILL_VERIFIED` and `CALIBRATION_ELIGIBLE` is continuous multi-week cycle accumulation and 24h rainfall ground truth. Stage 2.3 (CMIP6) should wait until operational forecast skill verification is continuously accumulating.
