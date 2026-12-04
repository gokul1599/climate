# MONSOONVERSE — STAGE 2.2A OPEN-METEO LIVE PILOT REPORT

**Repository:** `gokul1599/climate` (branch `feature/conversational-location-explorer`, HEAD `5e3bcae`)  
**Scope:** Switch active Stage 2.2A ERA5/ERA5-Land pilot provider to no-key **Open-Meteo Historical Weather API** (`https://archive-api.open-meteo.com/v1/archive`), while preserving Copernicus CDS as an optional disabled-by-default fallback.  
**Recommendation:** **Advance to Stage 2.2B** (bounded historical chunked backfill & 1991–2020 WMO baseline computation via Open-Meteo non-commercial research tier, keeping commercial deployment gated on paid Open-Meteo key or authorized CDS access).

---

## Capability Classifications

| Capability | Status | Evidence |
| :--- | :---: | :--- |
| `IMPLEMENTED` | **YES** | `backend/open_meteo_historical.py`, `backend/era5_research_routes.py`, `dashboard/src/pages/HistoricalDataPage.tsx` |
| `MOCK-TESTED` | **YES** | `tests/test_stage2_2a_open_meteo_historical.py` (HTTP 400/429/timeout, invalid JSON, array length mismatch, Neon S3 dedup/roundtrip) |
| `LIVE-OPEN-METEO-ERA5-VERIFIED` | **YES** | Live `models=era5` (`2020-07-15`→`2020-07-17`, Hyderabad & Warangal, `720` hourly values, `0` missing, `100.0%` complete) |
| `LIVE-OPEN-METEO-ERA5LAND-VERIFIED` | **YES** | Live `models=era5_land` (`2020-07-15`→`2020-07-17`, Hyderabad & Warangal, `1,296` hourly values, `0` missing, `100.0%` complete) |
| `NEON-ARCHIVED` | **YES** | Both exact JSON API responses archived in Neon S3 (`reanalysis/open-meteo/era5/...json`, `reanalysis/open-meteo/era5_land/...json`) |
| `ROUNDTRIP-VERIFIED` | **YES** | Both uploaded objects downloaded back, byte-compared, and SHA-256 verified (`roundtrip_verified: true`) |
| `DATABASE-METADATA-VERIFIED` | **YES** | `historical_ingestion_jobs` (`2` completed jobs) + `historical_climate_series` (`30` ERA5 rows + `54` ERA5-Land rows) |
| `BASELINE-VERIFIED` | **INSUFFICIENT-DATA** | 3-day pilot is below 30-year (`1991–2020` / `1961–1990`) WMO completeness threshold; gated honestly |
| `ANOMALY-VERIFIED` | **INSUFFICIENT-DATA** | Anomaly math verified; live anomaly gated until 30-year baseline is ingested in Stage 2.2B |

---

## 1. Existing CDS Implementation Audit
- `backend/era5_research.py` (`reanalysis-era5-single-levels`, `reanalysis-era5-land`) and `backend/providers/era5_land_adapter.py` are preserved untouched as an optional future provider (disabled/gated when `~/.cdsapirc` and `cdsapi` are absent).

## 2–5. Open-Meteo Adapter, Endpoint, Explicit Models & Variables
- **Endpoint:** `https://archive-api.open-meteo.com/v1/archive` (`GET`, bounded `25s` timeout, 3-attempt exponential backoff on `429`/`5xx`/network timeouts, fail-fast on `400`).
- **Explicit Models (never `best_match`):**
  - **`models=era5`** (`upstream_dataset="ERA5"`, `dataset_id="open-meteo-era5"`, `0.25°`): `temperature_2m` (`°C`), `dew_point_2m` (`°C`), `precipitation` (`mm`), `wind_speed_10m` (`m/s` via `wind_speed_unit=ms`), `wind_direction_10m` (`°`).
  - **`models=era5_land`** (`upstream_dataset="ERA5-Land"`, `dataset_id="open-meteo-era5-land"`, `0.1°`): `temperature_2m` (`°C`), `soil_temperature_0_to_7cm`, `7_to_28cm`, `28_to_100cm`, `100_to_255cm` (`°C`), `soil_moisture_0_to_7cm`, `7_to_28cm`, `28_to_100cm`, `100_to_255cm` (`m³/m³`).
- **Source Semantics:** `provider="open-meteo"`, `temporal_class="reanalysis"`, `artifact_type="API_RESPONSE"`, `product_type="PROCESSED_REANALYSIS_TIMESERIES"`.

## 6–13. Live Telangana Pilot Results, Coordinates, Neon Archival & DB Persistence
Pilot Period: **`2020-07-15` → `2020-07-17` (72 UTC hours)**, `timezone=UTC`, `cell_selection=nearest`:

| Dataset | Job ID | Requested → Returned Grid Coords & Elev | Bytes | Neon S3 Key & SHA-256 | Completeness / Missing | DB Rows |
| :--- | :--- | :--- | ---: | :--- | :---: | ---: |
| **Open-Meteo ERA5** (`open-meteo-era5`) | `om-era5-d166b14ac8-eca281` | Hyderabad `(17.3850, 78.4867)` → `(17.5, 78.5)` `505.0 m`; Warangal `(17.9689, 79.5941)` → `(18.0, 79.5)` `265.0 m` | `7,062` | `reanalysis/open-meteo/era5/2020-07-15_2020-07-17_d166b14ac8.json` (`cfd16a4a70e2a95d98d6f880474c41ffb2c2385a83fc3fc92db9d39ce07fa721`) | `100.0%` (`720` hourly, `0` missing, `0` dupes) | `30` |
| **Open-Meteo ERA5-Land** (`open-meteo-era5-land`) | `om-era5_land-1e455c7a26-040d76` | Hyderabad `(17.3850, 78.4867)` → `(17.400002, 78.5)` `505.0 m`; Warangal `(17.9689, 79.5941)` → `(18.0, 79.600006)` `265.0 m` | `11,405` | `reanalysis/open-meteo/era5_land/2020-07-15_2020-07-17_1e455c7a26.json` (`f7d62a00dd009a868b788ae419d882097ba800d6241317243f31b0dbd49f6faa`) | `100.0%` (`1,296` hourly, `0` missing, `0` dupes) | `54` |

Both objects passed `roundtrip_verified: true` (exact byte equality + SHA-256 equality after `get_bytes()`).

## 14–15. API, Dashboard & Licence/Attribution Handling
- **APIs (`backend/era5_research_routes.py`):** Updated `GET /api/climate-research/datasets` (`active_provider="open-meteo"`, `persisted_open_meteo_summary`) and added `POST /api/climate-research/open-meteo/pilot` and `GET /api/climate-research/open-meteo/series`.
- **Dashboard (`dashboard/src/pages/HistoricalDataPage.tsx`):** Displays visible attribution **`Weather data by Open-Meteo.com · CC BY 4.0 (Non-Commercial Free Tier · Processed Reanalysis Time Series)`**, `Open-Meteo: ACTIVE (No-Key)`, `CDS Fallback: CREDENTIALS_MISSING`, persisted row counts (`30` ERA5, `54` ERA5-Land), and `WMO 1991–2020 Standard Normal: INSUFFICIENT_DATA`.
- **Commercial Compliance Note:** Free Open-Meteo endpoint (`10,000 req/day`) is CC BY 4.0 **Non-Commercial only**; commercial MonsoonVerse deployment requires a paid Open-Meteo plan or authorized CDS/ECMWF access.

## 16–20. Tests, Browser QA, Security, Frozen Hashes & Limitations
- **Backend Non-Torch `pytest` (16 suites):** `78 passed in 44.05s` (0 failed, 0 skipped; includes `tests/test_stage2_2a_open_meteo_historical.py`). *Note:* The 15 `torch`-importing test files hit Windows Application Control (`OSError: [WinError 4551]` on `torch_python.dll`) on Windows `.venv` after the earlier server restart (`schema_validator` against `serve.py` is similarly blocked on Windows `.venv` until AppControl allows `torch_python.dll` or `uvicorn`/`pytest` are installed in `.venv_wsl`).
- **Frontend `npx vitest run`:** `15` files, `69 passed in 28.89s`; **`npm run build`:** `31.57s`.
- **`monsoon_r1.repo_scan .`:** exited `0`; **secret scan (`dashboard/dist/assets/*.js`):** `0` matches.
- **Browser QA (`http://127.0.0.1:4173`, Historical Data, `final_step_16.png`):** All Historical Data & Climate Research APIs HTTP 200; Open-Meteo attribution, `Open-Meteo: ACTIVE (No-Key)`, `30 daily rows` (`open-meteo-era5`), `54 daily rows` (`open-meteo-era5-land`), and `INSUFFICIENT_DATA` baseline verified.
- **Frozen Model Hashes (Unchanged):**
  - `artifacts/local_resnet_v4/model.pt`: `5773532ACA4B9D59F335AA6E547F3F19BA6FF685EA028AC27F7E6D4D3EDFA6F4`
  - `artifacts/local_resnet_v3/model.pt`: `9BE5FF49724110B3BE1483EAA130A6155DDA30A96432F98BFBE1F917F62A0C3E`
  - `artifacts/model.pt`: `1EBA8C5C2F09AA83F98B071872296EAE94C83BF255C48216874DB00EEAF1B208`
