# STAGE 2.2B.1 — SCIENTIFIC INTEGRITY AUDIT, INDEPENDENT CLIMATOLOGY REPRODUCTION & DATA QUALITY VALIDATION

**Date:** 2026-12-03  
**Project:** MonsoonVerse — Multiverse of Monsoon (`https://github.com/gokul1599/climate`)  
**Scope:** Independent scientific audit of the Stage 2.2B 1991–2020 Telangana Climatology Pipeline (`hyderabad`, `warangal`; Open-Meteo `era5` & `era5_land`)

---

## 1. Executive Decision

- **Overall Classification:** `SCIENTIFICALLY_VALIDATED_WITH_LIMITATIONS`
- **Data Integrity & Reproduction:** `DATA_INTEGRITY_VERIFIED` · `SCIENTIFICALLY_REPRODUCED` · `WMO_1203_METHOD_CRITERIA_MET`
- **Summary:** All `504,068` persisted daily records (`1991-01-01` to `2020-12-31`, `10,958` calendar days per location across `46` dataset/location/variable combinations) and `782` climatological normals were independently verified against Neon PostgreSQL and representative Neon S3 read-backs (`0` missing dates, `0` duplicates, `0` nulls/NaN/Inf, `24/24` valid hours on every day). Four genuine scientific/methodological defects were identified and corrected without re-downloading the 30-year backfill: (1) circular mean for `wind_dir_deg`, (2) parameter-specific WMO No. 1203 completeness rules (11-day / 5-consecutive-day rule for means; 0 missing days for `tp` sums; 12/12 months for annual normals), (3) day-weighted seasonal/annual mean aggregation, and (4) replacing the misleading `WMO_VALID` label with `WMO_1203_METHOD_CRITERIA_MET` (`GRIDDED_REANALYSIS_NOT_STATION_NORMAL`).

---

## 2. Scope & Repository State

- **Git Working Tree:** Inspected via `git status --short`; existing uncommitted Stage 1/2 work and frozen checkpoints were preserved; no `git commit` or `git push` was performed.
- **Audited Files:** `backend/open_meteo_historical.py`, `backend/climatology_pipeline.py`, `backend/era5_research_routes.py`, `dashboard/src/pages/HistoricalDataPage.tsx`, `db/migrations/012_stage2_2b_climatology_pipeline.sql`, `tests/test_stage2_2b_climatology_pipeline.py`.

---

## 3. Existing Data & Storage Evidence

- **Neon PostgreSQL (`historical_climate_series`):** `219,160` (`open-meteo-era5`) + `284,908` (`open-meteo-era5-land`) + `105` (`power-daily-merra2-ceres`).
- **Neon PostgreSQL (`historical_chunk_manifest`):** `120` verified rows (`60` per dataset, `30` years × `2` locations).
- **Neon PostgreSQL (`historical_monthly_aggregates`):** `16,560` rows (`16,560` complete).
- **Neon PostgreSQL (`historical_climatology_normals`):** `782` rows (`782` `WMO_1203_METHOD_CRITERIA_MET`).
- **Neon Object Storage (`monsoonverse-artifacts`):** `85` objects totaling `152,106,069` bytes (`145.06 MiB`, `2.83%` of 5 GiB).

---

## 4. Historical Coverage Audit

- **Expected Period:** `1991-01-01` through `2020-12-31` = `30 × 365 + 8` leap days (`1992, 1996, 2000, 2004, 2008, 2012, 2016, 2020`) = **`10,958` calendar dates** per location.
- **Observed Database Coverage (`46` groups: `10` ERA5 vars × `2` locs + `13` ERA5-Land vars × `2` locs):**
  - `min_date`: `1991-01-01`, `max_date`: `2020-12-31` across all `46` groups.
  - `total_rows = 10,958`, `distinct_dates = 10,958`, `duplicates = 0`, `missing_dates = 0`, `null_cnt = 0`, `nonfinite_cnt = 0`, `coord_pairs = 1` per group.
- **Grid-Cell Identity Preserved:**
  - `open-meteo-era5` (`0.25°`): Hyderabad `(17.5, 78.5)` vs requested `(17.385, 78.4867)`; Warangal `(18.0, 79.5)` vs requested `(17.9689, 79.5941)`.
  - `open-meteo-era5-land` (`0.1°`): Hyderabad `(17.400002, 78.5)` vs requested `(17.385, 78.4867)`; Warangal `(18.0, 79.600006)` vs requested `(17.9689, 79.5941)`.
  - Elevation: `505.0 m` (Hyderabad), `265.0 m` (Warangal).

---

## 5. Dataset-Variable Compatibility Assessment

- Verified against Open-Meteo Historical Weather API (`https://archive-api.open-meteo.com/v1/archive`) documentation and live probes:
  - **`open-meteo-era5` (`models=era5`, `0.25°`, 1940+):** `t2m`, `t2m_min`, `t2m_max`, `rh2m`, `td2m`, `tp`, `sp`, `wind_speed`, `wind_dir_deg`, `ssrd`.
  - **`open-meteo-era5-land` (`models=era5_land`, `0.1°`, 1950+):** `t2m`, `t2m_min`, `t2m_max`, `rh2m`, `td2m`, `stl1..4`, `swvl1..4`. Explicitly excludes `tp`, `sp`, `wind_speed`, `wind_dir_deg`, `ssrd`.
  - `best_match` is never used; ERA5 and ERA5-Land are never merged.

---

## 6. Daily Aggregation Audit

- **Time Handling:** All timestamps normalized to explicit UTC (`00:00Z..23:00Z`), preserving leap days (`10,958` days) and `hours_valid = 24` across all `504,068` rows.
- **Sum Parameter (`tp`):** Open-Meteo hourly `precipitation` is total liquid/solid precipitation summed over the preceding hour (`mm`); daily sum is physically valid.
- **Mean & Radiation Parameters:** `t2m`, `rh2m`, `td2m`, `sp`, `wind_speed`, `ssrd` (`W/m²`, preceding-hour mean), `stl1..4`, `swvl1..4` use arithmetic daily mean over valid hours.
- **Extremes (`t2m_min`, `t2m_max`):** Derived from 24-hour UTC daily min/max of `temperature_2m`.
- **Defect Found & Corrected (`wind_dir_deg`):** `wind_direction_10m` previously used arithmetic mean (`(355° + 5°)/2 = 180°`). Corrected to **circular mean** (`atan2(mean(sin), mean(cos)) % 360`) and recomputed for all `21,916` daily rows from archived Neon S3 ERA5 JSON payloads.

---

## 7. Variable-Specific Completeness Rules

- **Project-Specific Hourly Rule:** `hours_valid >= 20` out of `24` hours/day (`83.33%`) — clearly labeled as a MonsoonVerse project QC rule (not an official WMO No. 1203 rule).
- **WMO No. 1203 Daily → Monthly Rules (Corrected in `aggregate_daily_to_monthly`):**
  - **Mean / Extreme / Circular Variables:** Monthly value computed only if `missing_days <= 10` **and** `max_consecutive_missing <= 4` (11-day / 5-consecutive-day rule).
  - **Sum Variables (`tp`):** Monthly total computed only if `missing_days == 0` (`100%` daily coverage) so rainfall totals are never understated.

---

## 8. WMO No. 1203 Section-by-Section Assessment

Reference: *WMO Guidelines on the Calculation of Climate Normals* (WMO-No. 1203), **Section 4.4 (Data completeness)**:
1. **Monthly Mean Completeness (Sec. 4.4.1):** Do not calculate monthly value if `>= 11` missing days or `>= 5` consecutive missing days. **Status:** Implemented.
2. **Monthly Sum Completeness (Sec. 4.4.2):** Do not calculate monthly precipitation total if any daily observation is missing (unless filled by an approved method). **Status:** Implemented (`missing_days == 0`).
3. **30-Year Normal Eligibility (Sec. 4.4.3):** Require `>= 80%` of years (`>= 24/30` valid years for `1991–2020`). **Status:** Implemented (`30/30` years valid in Telangana pilot).
4. **Multi-Month Normals — Seasonal & Annual (Sec. 4.4):** If any constituent month is missing, the multi-month normal is missing; annual normals require all `12/12` months; sum parameters sum constituent monthly totals, and mean parameters weight by calendar days. **Status:** Implemented after correction (previously allowed `10/12` months for mean annual normals and used unweighted monthly averages).

---

## 9. Reanalysis vs Station-Normal Classification

- **Finding:** `WMO_VALID` previously implied official WMO station-normal certification.
- **Correction:** Replaced `WMO_VALID` with **`WMO_1203_METHOD_CRITERIA_MET`** and added `data_origin: "GRIDDED_REANALYSIS_NOT_STATION_NORMAL"` in API responses and `"Gridded Reanalysis · WMO No. 1203 Method Criteria"` in `HistoricalDataPage.tsx`.

---

## 10. Monthly, Seasonal, and Annual Calculation Verification

- Verified `JF` (`[1,2]`), `MAM` (`[3,4,5]`), `JJAS` (`[6,7,8,9]`), `OND` (`[10,11,12]`), and `ANNUAL` (`1..12`), with `12/12` months required for annual normals and calendar-day weighting for multi-month mean variables.

---

## 11. Independent Numerical Reproduction Tables

Independently reproduced from raw `historical_climate_series` via direct PostgreSQL + Python `statistics` (pre-weighting vs post-day-weighting comparison):

| # | Sample | Dataset | Loc | Var | Period | Valid Yrs | Prod Mean | Indep Mean | Diff | Day-Weighted Mean | Decision |
|---:|---|---|---|---|---|---:|---:|---:|---:|---:|---|
| 1 | Hyd Jan `t2m` | `open-meteo-era5` | `hyderabad` | `t2m` | `01` | 30 | `22.4641` °C | `22.4641` °C | `0.0` | `22.4641` °C | `SCIENTIFICALLY_REPRODUCED` |
| 2 | Hyd Jul `t2m` | `open-meteo-era5` | `hyderabad` | `t2m` | `07` | 30 | `26.6542` °C | `26.6542` °C | `0.0` | `26.6542` °C | `SCIENTIFICALLY_REPRODUCED` |
| 3 | Wgl Jan `t2m` | `open-meteo-era5` | `warangal` | `t2m` | `01` | 30 | `22.9153` °C | `22.9153` °C | `0.0` | `22.9153` °C | `SCIENTIFICALLY_REPRODUCED` |
| 4 | Wgl JJAS `t2m` | `open-meteo-era5` | `warangal` | `t2m` | `JJAS` | 30 | `28.6408` °C | `28.6408` °C | `0.0` | `28.6290` °C | Corrected to day-weighted (`-0.0118` °C) |
| 5 | Hyd Jul `tp` | `open-meteo-era5` | `hyderabad` | `tp` | `07` | 30 | `170.5700` mm | `170.5700` mm | `0.0` | `170.5700` mm | `SCIENTIFICALLY_REPRODUCED` |
| 6 | Hyd Jul `swvl1` | `open-meteo-era5-land` | `hyderabad` | `swvl1` | `07` | 30 | `0.3171` m³/m³ | `0.3171` m³/m³ | `0.0` | `0.3171` m³/m³ | `SCIENTIFICALLY_REPRODUCED` |
| 7 | Hyd Jul `stl1` | `open-meteo-era5-land` | `hyderabad` | `stl1` | `07` | 30 | `26.8339` °C | `26.8339` °C | `0.0` | `26.8339` °C | `SCIENTIFICALLY_REPRODUCED` |
| 8 | Hyd JJAS `tp` | `open-meteo-era5` | `hyderabad` | `tp` | `JJAS` | 30 | `575.2067` mm | `575.2067` mm | `0.0` | `575.2067` mm | `SCIENTIFICALLY_REPRODUCED` |
| 9 | Hyd Annual `t2m` | `open-meteo-era5` | `hyderabad` | `t2m` | `ANNUAL` | 30 | `26.5571` °C | `26.5571` °C | `0.0` | `26.5572` °C | Corrected to day-weighted (`+0.0001` °C) |
| 10 | Hyd Annual `tp` | `open-meteo-era5` | `hyderabad` | `tp` | `ANNUAL` | 30 | `747.4867` mm | `747.4867` mm | `0.0` | `747.4867` mm | `SCIENTIFICALLY_REPRODUCED` |

---

## 12. JJAS Anomaly Reproduction

- **Target:** `open-meteo-era5`, `hyderabad`, `tp`, `JJAS`, `1991–2020` baseline, user-supplied/hypothetical comparison value `750.0 mm` (explicitly labeled as hypothetical/observed input in UI, not a specific historical year).
- **Independent Calculation:**
  - `normal_mean = 575.2067 mm`, `normal_std (ddof=1) = 147.9540 mm`
  - `anomaly = 750.0 - 575.2067 = +174.7933 mm`
  - `z = 174.7933 / 147.9540 = 1.1814`
  - `pct_departure = (174.7933 / 575.2067) * 100 = +30.39%` -> IMD band `EXCESS` (`>= +20%`).
- **Safeguards Added:** `compute_validated_anomaly` now rejects unknown datasets, incompatible dataset/variable pairs (e.g., `tp` on `open-meteo-era5-land`), non-finite values, and negative precipitation.

---

## 13. Neon PostgreSQL Integrity

- `ORPHAN_SERIES_ROWS: 0` (every `historical_climate_series` row has a valid `historical_ingestion_jobs` parent).
- `historical_chunk_manifest`: `60` `open-meteo-era5` + `60` `open-meteo-era5-land`, all `status='verified'` and `sha256_verified=True`.
- `historical_climatology_normals`: `782` rows, all `qc_flag='WMO_1203_METHOD_CRITERIA_MET'`.

---

## 14. Neon Object-Storage Integrity

- Bucket `monsoonverse-artifacts`: `85` objects, `152,106,069` bytes (`145.06 MiB`, `2.83%` of 5 GiB).
- **Representative Read-Back Audit (`6/6` sampled objects verified):**
  - `open-meteo-era5` `1991` (`994,631` B), `2005` (`993,303` B), `2020` (`997,425` B): `bytes_match=True`, `sha_match=True`.
  - `open-meteo-era5-land` `1991` (`1,332,487` B), `2005` (`1,331,575` B), `2020` (`1,336,557` B): `bytes_match=True`, `sha_match=True`.
  - Remaining `79` objects were SHA-256 verified at ingestion time and were not re-downloaded during this audit.

---

## 15. Corrections Implemented

1. Circular mean for `wind_dir_deg` (`backend/open_meteo_historical.py`, `backend/climatology_pipeline.py`) + recomputed `21,916` daily rows from S3 archives.
2. Parameter-specific WMO No. 1203 completeness (`missing_days <= 10` & `max_consecutive_missing <= 4` for means/extremes; `missing_days == 0` for `tp` sums; `12/12` months for annual normals).
3. Calendar-day-weighted seasonal/annual means for non-sum variables.
4. `WMO_1203_METHOD_CRITERIA_MET` status label + `GRIDDED_REANALYSIS_NOT_STATION_NORMAL` provenance + UI wording updates (`dashboard/src/pages/HistoricalDataPage.tsx`).
5. Hardened `compute_validated_anomaly` input/compatibility checks + regression tests (`tests/test_stage2_2b_climatology_pipeline.py`).

---

## 16. Backend & Frontend Regression Evidence

- **Stage 2.2B Regression Suite (`tests/test_stage2_2b_climatology_pipeline.py`):** `7 passed in 2.51s`.
- **Full Backend Pytest (`pytest -q`):**
  - Blocked on this Windows host by **Windows Application Control (`WinError 4551`)** blocking `torch_python.dll` (5 Torch test modules errored on collection) and `netCDF4` DLL (`1` failure in `test_phase7_observations_verification.py`), which also caused `_PREDICTOR = None` (`503 Model not loaded`) in `test_api.py`, `test_db.py`, `test_release_reliability.py`. All `124` non-DLL-blocked tests passed. WSL2 `.venv_wsl` does not have `pytest`/`torch` installed.
- **Frontend (`dashboard/`):** `npx vitest run` (`15` files, `69` tests passed); `tsc && vite build` passed (`1m 1s`).
- **Validators & Secret Scan:** `python -m monsoon_r1.repo_scan .` passed (exit 0); `schema_validator` returned `503` because `serve.py` could not load `_PREDICTOR` under `WinError 4551`; secret scan returned `[]` (`0` hits).

---

## 17. Browser QA Evidence

- **URL:** `http://127.0.0.1:4173/historical` (via Sidebar navigation)
- **Screenshot:** `C:/Users/gokul/.gemini/antigravity/brain/bbfdc898-98bc-4568-bc9c-1daa57699f66/browser_evidence/e9e177f8-a667-4604-ba91-a3ef7c6cb4d9/final_step_12.png`
- **Observed:** `0` console errors; all Stage 2.2B & Historical Data API calls returned HTTP `200`; `30/30` verified cards for Hyderabad & Warangal, `"Gridded Reanalysis · WMO No. 1203 Method Criteria"` badge, `WMO_1203_METHOD_CRITERIA_MET` QC badges, Open-Meteo CC BY 4.0 attribution, and JJAS anomaly calculation (`+174.7933 mm`, `z = 1.1814`, `EXCESS`) all rendered accurately. (Only `POST /health` returned `503` due to `WinError 4551` on `torch_python.dll`).

---

## 18. Frozen Model Hash Verification

- `artifacts/local_resnet_v4/model.pt`: `5773532aca4b9d59f335aa6e547f3f19ba6ff685ea028ac27f7e6d4d3edfa6f4` (unchanged)
- `artifacts/local_resnet_v3/model.pt`: `9be5ff49724110b3be1483eaa130a6155dda30a96432f98bfbe1f917f62a0c3e` (unchanged)
- `artifacts/model.pt`: `1eba8c5c2f09aa83f98b071872296eae94c83bf255c48216874db00eeaf1b208` (unchanged)

---

## 19. Remaining Scientific & Operational Limitations

1. **Gridded Reanalysis vs Station Observations:** Open-Meteo ERA5 (`0.25°`) and ERA5-Land (`0.1°`) represent grid-cell averages, not WMO station observations.
2. **ERA5-Land Variable Scope:** `tp`, `sp`, `wind_speed`, `wind_dir_deg`, and `ssrd` are unavailable on Open-Meteo `era5_land` and must come from `era5`.
3. **Host DLL Policy (`WinError 4551`):** Windows Application Control blocks `torch_python.dll` and `netCDF4` DLLs on this host, preventing local `/health` / `/simulate` and Torch/NetCDF pytest execution until run in an unrestricted Linux/container environment.

---

## 20. Final Acceptance Decision

- **Stage 2.2B.1 Audit Status:** **`SCIENTIFICALLY_VALIDATED_WITH_LIMITATIONS`**
- The 1991–2020 Telangana climatology data (`504,068` daily rows, `16,560` monthly aggregates, `782` normals) and Neon S3 archival (`85` objects) are `DATA_INTEGRITY_VERIFIED`, `SCIENTIFICALLY_REPRODUCED`, and `WMO_1203_METHOD_CRITERIA_MET`.

---

## 21. Recommended Next Project Task

- **Selected Next Task:** **Stage 2.1D / 2.1C — Operational Forecast & Ensemble Verification Accumulation & Skill Evaluation** (scheduled accumulation of GFS + ECMWF IFS `enfo` cycles & matched observation pairs until `>= 30` cycles / `>= 120` pairs, enabling real Brier Score, CRPS, and reliability calibration).
- **Why Highest Priority:** Forecast skill verification and probabilistic calibration directly govern real-time monsoon warning trustworthiness, and the Stage 2.1D database schema and ingestion pipeline are already built.
- **Prerequisites Satisfied:** Stage 2.1A/B/D tables (`011_stage2_1d_ensemble_persistence.sql`), Neon S3 archival, and Stage 2.2B 1991–2020 climatology baselines (`hyderabad`, `warangal`) are live.
- **What Waits:** CMIP6 future scenarios (Stage 2.3) and multi-state expansion of the 30-year climatology should wait until forecast verification/calibration accumulation is operationalized and Windows/Linux container runtime parity is verified.
- **Objective Completion Evidence:** `>= 30` archived init cycles, `>= 120` valid-time-matched forecast-observation pairs, computed Brier/CRPS/reliability metrics with cluster-bootstrap CIs, and passing full pytest in Linux/container CI.
