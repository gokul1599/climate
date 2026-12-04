# MONSOONVERSE — STAGE 2.2A ERA5 & ERA5-LAND PILOT REPORT

**Repository:** `gokul1599/climate` (branch `feature/conversational-location-explorer`, HEAD `5e3bcae`)  
**Scope:** CDS Credential & Dataset Audit, ERA5 & ERA5-Land Reanalysis Contracts, Temporal/Spatial Validation, WMO 1991–2020 & 1961–1990 Normal/Anomaly Foundation, Research APIs & Historical Research UI  
**Final Next-Stage Decision:** **`B. Resolve CDS access or ingestion blockers.`** (Owner action: install `cdsapi>=0.7.7`, configure `~/.cdsapirc` with `chmod 600`, and accept Copernicus CDS terms for `reanalysis-era5-single-levels` & `reanalysis-era5-land`.)

---

## Capability Classifications

| Capability | Status | Evidence |
| :--- | :---: | :--- |
| `IMPLEMENTED` | **YES** | `backend/era5_research.py`, `backend/era5_research_routes.py`, `serve.py`, `dashboard/src/pages/HistoricalDataPage.tsx` |
| `MOCK-TESTED` | **YES** | `132 passed in 80.09s` (`pytest`), `69 passed in 21.36s` (`vitest`), including known-answer analytical tests |
| `CDS-AUTHENTICATED` | **NO (BLOCKED)** | `~/.cdsapirc` absent on Windows & WSL2; `CDSAPI_KEY` unset; `cdsapi` package not installed |
| `DATASET-TERMS-ACCEPTED` | **PENDING OWNER** | Requires owner manual acceptance on Copernicus CDS dataset pages |
| `LIVE-ERA5-RETRIEVED` | **DEFERRED** | Gated honestly (`ACCESS_REQUIRES_CREDENTIALS`); no fabricated download |
| `LIVE-ERA5LAND-RETRIEVED` | **DEFERRED** | Gated honestly (`ACCESS_REQUIRES_CREDENTIALS`); no fabricated download |
| `LIVE-NEON-ARCHIVED` | **DEFERRED (FOR ERA5)** | Neon S3 currently holds `16` Stage 1/2.1 objects (`75,308,051` B); ready for `reanalysis/era5/...` |
| `LIVE-ROUNDTRIP-VERIFIED` | **DEFERRED (FOR ERA5)** | Ready once CDS credentials are configured |
| `DATABASE-METADATA-VERIFIED` | **YES** | Reuses `historical_ingestion_jobs` & `historical_climate_series` (`007_phase6_data_foundation_ingestion_verification.sql`) |
| `TEMPORAL-VALIDATION-VERIFIED` | **YES** | `validate_hourly_series_completeness` & `deaccumulate_era5_land_tp` unit-tested with known-answer fixtures |
| `SPATIAL-VALIDATION-VERIFIED` | **YES** | Validated Telangana `[19.5, 77.0, 15.8, 81.0]` bbox, `0.25°` ERA5 vs `0.1°` ERA5-Land resolution separation |
| `HISTORICAL-BASELINE-VERIFIED` | **INSUFFICIENT-DATA** | `compute_climatological_normal` enforces `>= 80%` completeness (`1991-2020` & `1961-1990`), returning `INSUFFICIENT_DATA` |
| `ANOMALY-VERIFIED` | **INSUFFICIENT-DATA** | `compute_climate_anomaly` handles absolute/pct anomalies & zero baselines safely; awaits live baseline |

---

## 1. Initial Repository Audit & 2–3. CDS Credential & Terms Status
- **Windows:** `%USERPROFILE%\.cdsapirc` absent (`False`), `CDSAPI_URL`/`CDSAPI_KEY` unset, `cdsapi` not installed (`xarray 2026.9.0`, `netCDF4 1.7.5.1.post1` present).
- **WSL2:** `$HOME/.cdsapirc` absent (`false`), `CDSAPI_URL`/`CDSAPI_KEY` unset, `cdsapi` not installed (`eccodes 2.45.0` present).
- **Owner Action Required:**
  1. Register/sign in at `https://cds.climate.copernicus.eu` and accept dataset terms on `reanalysis-era5-single-levels` and `reanalysis-era5-land`.
  2. Create `$HOME/.cdsapirc` (`chmod 600`) containing `url: https://cds.climate.copernicus.eu/api` and `key: <PERSONAL_ACCESS_TOKEN>`.
  3. Install `cdsapi>=0.7.7` (and `xarray`/`netCDF4` in `.venv_wsl` if decoding NetCDF on WSL2).

## 4–6. Official Dataset Audit, Variable Selection & Temporal/Spatial Semantics
- **`reanalysis-era5-single-levels`** (`0.25°`, 1h from 1940, DOI `10.24381/cds.adbb2d47`, CC BY 4.0, ~5-day ERA5T lag): `t2m` (`K -> degC`), `td2m` (`K -> degC`), `tp` (`m -> mm`, hourly incremental), `msl` (`Pa -> hPa`), `u10`, `v10`.
- **`reanalysis-era5-land`** (`0.1° / ~9 km`, 1h from 1950, DOI `10.24381/cds.e2161bac`, CC BY 4.0): `t2m` (`K -> degC`), `tp` (`m -> mm`, **cumulative from 00:00 UTC** — de-accumulated via `deaccumulate_era5_land_tp()`), `swvl1` (`0–7 cm`), `swvl2` (`7–28 cm`).
- **ARCO Zarr Decision:** Documented evaluation — Stage 2.2A uses bounded CDS NetCDF/GRIB2 requests archived immutably in Neon S3 for complete variable parity and SHA-256 provenance.

## 7–16. Adapter, Request Manifests, Pilot Gating, Temporal/Spatial Validation & Normals
- `backend/era5_research.py` implements `inspect_cds_access()`, `build_cds_request_manifest()`, `deaccumulate_era5_land_tp()`, `validate_hourly_series_completeness()`, `compute_climatological_normal()` (`1991-2020` standard normal vs `1961-1990` climate-change reference), `compute_climate_anomaly()`, and `run_era5_pilot_ingest()`.
- Calling `run_era5_pilot_ingest()` without CDS credentials returns `status: "ACCESS_REQUIRES_CREDENTIALS"` with exact owner actions; no live retrieval was fabricated.

## 17–18. Neon Storage & Historical Estimates
- **Current Neon S3 Usage:** `16` objects, `75,308,051` bytes (`~71.82 MiB`, `~1.40%` of `5 GiB`).
- **Pilot Estimate:** Telangana 2-day hourly NetCDF (`[19.5, 77.0, 15.8, 81.0]`, `~16×17` ERA5 / `~38×41` ERA5-Land grid cells, 2–3 variables) is `< 1 MB`.
- **30-Year Regional Estimate:** A 30-year (`1991–2020`) Telangana-scale daily/monthly summary + bounded NetCDF archive fits comfortably within the remaining `~4.93 GiB` free Neon S3 tier if chunked by year/month.

## 19–24. APIs, Dashboard, Tests, Browser QA, Security & Frozen Checkpoints
- **Routes (`backend/era5_research_routes.py` registered in `serve.py`):**
  - `GET /api/climate-research/datasets`
  - `GET /api/climate-research/cds-status`
  - `POST /api/climate-research/pilot`
  - `GET /api/climate-research/baselines`
  - `GET /api/climate-research/anomalies`
- **Dashboard (`dashboard/src/pages/HistoricalDataPage.tsx`):** Added **Stage 2.2A ERA5 & ERA5-Land Reanalysis Foundation** section displaying `CDS: CREDENTIALS_MISSING`, ERA5/ERA5-Land DOIs, and WMO 1991–2020 `INSUFFICIENT_DATA` baseline state.
- **Backend `pytest tests -v --tb=short`:** `132 passed in 80.09s` (includes `tests/test_stage2_2a_era5_research.py`).
- **Frontend `npx vitest run`:** `15` files, `69 passed in 21.36s`; **`npm run build`:** `17.23s`.
- **`monsoon_r1.repo_scan .`:** exited `0`; **`monsoon_r1.schema_validator http://127.0.0.1:8000`:** `RESULT: all checks passed`.
- **Secret Scan (`dashboard/dist/assets/*.js`):** `0` matches for actual secrets (`AWS_SECRET_ACCESS_KEY`, `npg_`, `ep-*neon.tech`).
- **Browser QA (`http://127.0.0.1:4173`, Historical Data, `final_step_24.png`):** `0` console/page errors, all `/api/climate-research/*` and `/api/historical/*` HTTP 200.
- **Frozen Model Hashes (Unchanged):**
  - `artifacts/local_resnet_v4/model.pt`: `5773532ACA4B9D59F335AA6E547F3F19BA6FF685EA028AC27F7E6D4D3EDFA6F4`
  - `artifacts/local_resnet_v3/model.pt`: `9BE5FF49724110B3BE1483EAA130A6155DDA30A96432F98BFBE1F917F62A0C3E`
  - `artifacts/model.pt`: `1EBA8C5C2F09AA83F98B071872296EAE94C83BF255C48216874DB00EEAF1B208`

## 25–26. Remaining Blockers & Next-Stage Decision
- **Decision:** **`B. Resolve CDS access or ingestion blockers.`** Once `cdsapi>=0.7.7`, `~/.cdsapirc`, and CDS dataset terms acceptance are in place, execute the Telangana live pilot and proceed to Stage 2.2B.
