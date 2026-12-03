# Stage 2.2B: 30-Year Historical Climatology Pipeline (1991–2020) — Controlled Telangana Pilot

**Status:** COMPLETED  
**Date:** 2026-12-01  
**Provider:** Open-Meteo Historical Weather API (`https://archive-api.open-meteo.com/v1/archive`)  
**Attribution & License:** Weather data by Open-Meteo.com · CC BY 4.0 (Non-Commercial Free Tier; paid key or authorized source required for commercial operation)

---

## 1. Scientific & Infrastructure Summary

1. **Explicit Dataset-Variable Compatibility Matrix (`backend/climatology_pipeline.py`):**
   - **`open-meteo-era5` (`models=era5`, 0.25°):** `t2m`, `t2m_min`, `t2m_max`, `rh2m`, `td2m`, `tp`, `sp`, `wind_speed`, `wind_dir_deg`, `ssrd`.
   - **`open-meteo-era5-land` (`models=era5_land`, 0.1° / ~9 km):** `t2m`, `t2m_min`, `t2m_max`, `rh2m`, `td2m`, `stl1..stl4`, `swvl1..swvl4`. Explicitly excludes `tp`, `sp`, `wind_speed`, `wind_dir_deg`, and `ssrd` because live Open-Meteo probes confirmed `era5_land` returns unavailable/null for those variables.

2. **Database Schema (`db/migrations/012_stage2_2b_climatology_pipeline.sql`):**
   - Added `historical_chunk_manifest`, `historical_monthly_aggregates`, and `historical_climatology_normals` with `monsoonverse_app` grants.

3. **30-Year Telangana Backfill (`1991–2020`, Hyderabad & Warangal):**
   - Resumable calendar-year chunked ingestion (`run_30yr_telangana_backfill`): **60/60 yearly chunks** (`58` ingested + `2` resumed from 1991 verification, `0` failures) across `era5` and `era5_land`.
   - Every yearly raw JSON payload was archived to Neon Object Storage (`monsoonverse-artifacts`) and verified via read-back SHA-256 comparison.
   - **Neon S3 Bucket Usage:** `85` objects totaling `152,106,069` bytes (`145.06 MiB`, `2.83%` of the 5 GiB free tier).
   - **Neon PostgreSQL Persistence:**
     - `historical_chunk_manifest`: `120` verified rows (`30` years × `2` datasets × `2` locations)
     - `historical_climate_series`: `219,160` (`open-meteo-era5`) + `284,908` (`open-meteo-era5-land`) + `105` (`power-daily-merra2-ceres`)
     - `historical_monthly_aggregates`: `16,560` rows (`16,560` WMO complete)
     - `historical_climatology_normals`: `782` rows (`782` `WMO_VALID`, `0` insufficient)

4. **WMO No. 1203 Completeness & Quality-Control Rules:**
   - **Hourly → Daily:** Requires `>= 20/24` valid hours per UTC day.
   - **Daily → Monthly:** Requires `>= 80%` valid days in the calendar month; incomplete months are stored with `monthly_value = NULL` and `qc_flag = 'INCOMPLETE'`.
   - **Monthly → 1991–2020 Normals:** Monthly (`01`–`12`), Indian Meteorological Seasonal (`JF`, `MAM`, `JJAS`, `OND`), and `ANNUAL` normals require `>= 24/30` (`>= 80%`) valid years.
   - **Validated Anomalies:** `compute_validated_anomaly` strictly refuses (`status = 'insufficient_baseline'`, `eligible = False`) against incomplete baselines. Sample live verification for Hyderabad `open-meteo-era5` `tp` `JJAS` (`observed_value = 750.0 mm`): `normal_mean = 575.2067 mm`, `normal_std = 147.954 mm`, `anomaly = +174.7933 mm`, `z = 1.1814`, `pct_departure = +30.39%`, `classification = 'EXCESS'`.

5. **Verification:**
   - Backend `pytest -q`: **143 passed** (`0` failed).
   - Frontend `npx vitest run`: **15 files, 69 tests passed**.
   - Frontend `tsc && vite build`: **succeeded**.
   - Secret scan on all Stage 2.2B files: **0 hits**.
   - Frozen checkpoint SHA-256 hashes (`artifacts/model.pt`, `artifacts/local_resnet_v3/model.pt`, `artifacts/local_resnet_v4/model.pt`): **unchanged**.
