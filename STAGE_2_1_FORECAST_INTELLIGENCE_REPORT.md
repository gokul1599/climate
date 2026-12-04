# MONSOONVERSE — STAGE 2.1 FORECAST INTELLIGENCE REPORT

**Repository:** `gokul1599/climate` (branch `feature/conversational-location-explorer`, HEAD `5e3bcae`)  
**Scope:** Stage 2 Initial Forecast Data Audit, Stage 2.1A (Forecast Intelligence Foundation), Stage 2.1B (Bounded Genuine ECMWF IFS `enfo` Ensemble Experiment), Stage 2.1C Foundations (Calibration Readiness & Cluster Uncertainty), and Stage 2.2/2.3 Readiness  
**Recommended Next Subphase:** **Stage 2.1B/2.1C Automated Ensemble Persistence & Skill Accumulation** (or **Stage 2.2 ERA5** once Copernicus CDS `CDSAPI_KEY` is configured by the owner)

---

## Capability Classifications

| Capability | Status | Evidence |
| :--- | :---: | :--- |
| `IMPLEMENTED` | **YES** | `backend/forecast_intelligence.py`, `backend/ensemble_engine.py`, `backend/forecast_intelligence_routes.py`, `ForecastTrustCenterPage.tsx` |
| `MOCK-TESTED` | **YES** | `122 passed in 73.44s` (`pytest`), `69 passed in 23.80s` (`vitest`), including known-answer analytical tests |
| `LIVE-PROVIDER-VERIFIED` | **YES** | NOAA NOMADS GFS, ECMWF Open Data IFS (`oper` & `enfo`), NOAA AWC METAR, NOAA GHCN-Daily |
| `LIVE-ENSEMBLE-INGESTED` | **YES** | Genuine 50-member ECMWF IFS `enfo` (`type=pf`/`ef`, `f024`, `2t` & `tp`, `35,866,256` B) archived to Neon S3 & decoded via `ecCodes 2.45.0` |
| `FORECAST-COMPARISON-VERIFIED` | **YES** | Live valid-time comparison (`Mean |GFS − IFS|: 0.5371` over `7 / 13` compatible Mumbai slots) |
| `OBSERVATION-MATCHING-VERIFIED` | **YES** | Quality-gated AWC METAR `UTC_INSTANT_SYNOP` matching + GHCN `SFLAG='2'` exclusion |
| `DETERMINISTIC-VERIFICATION-VERIFIED` | **YES** | `mae`, `rmse`, `mean_bias`, `correlation`, `by_lead`, `by_region`, `pod`/`far`/`csi`, cluster bootstrap 95% CI |
| `PROBABILISTIC-FORECAST-VERIFIED` | **YES** | 50-member `mean`, `median`, `spread`, `iqr`, `std_dev` (`ddof=1`), `P10..P90`, empirical exceedance probabilities |
| `PROBABILISTIC-VERIFICATION-VERIFIED` | **INSUFFICIENT-DATA** | `compute_brier_score` & `compute_ensemble_crps` implemented & unit-tested; live `enfo` forecast valid `2026-12-01T00:00Z` awaits verification window |
| `CALIBRATION-VERIFIED` | **DEFERRED** | Marked `DEFERRED` (currently `3` init cycles per model vs `≥ 30` cycles & `≥ 120` pairs required) |
| `PRODUCTION-READY` | **PARTIAL (DEPLOYMENT PENDING)** | Engineering & live verification complete; unattended 24/7 systemd timer & CDS API key remain owner actions |

---

## 1. Initial Repository Audit & 2. Current Forecast Source Inventory
Live audit of Neon PostgreSQL & Neon S3 (`monsoonverse-artifacts`, `aws-ap-southeast-1`) prior to Stage 2.1 ingestion:
- **Neon S3 Bucket (Pre-2.1B):** `15` objects, `39,441,795` bytes (`forecasts/ecmwf-ifs`: 4 / `11,609,146` B; `forecasts/noaa-gfs`: 4 / `1,207,536` B; `observations/awc_metar`: 1 / `177,480` B; `observations/ghcn`: 6 / `26,447,633` B).
- **PostgreSQL `forecast_point_series`:**
  - `noaa-gfs-0p25`: `696` rows, `3` cycles (`2026-11-28 00Z`–`2026-11-30 06Z`), `8` stations, leads `[0, 6, 12, 24]`, variables `msl, rh, t2m, t2m_max, t2m_min, tp, u10, v10`.
  - `ecmwf-ifs-0p25`: `576` rows, `3` cycles (`2026-11-28 12Z`–`2026-11-30 00Z`), `8` stations, leads `[0, 6, 12, 24]`, variables `msl, t2m, td2m, tp, u10, v10`.
- **PostgreSQL `weather_observations`:**
  - `noaa-awc-metar`: `1,466` rows, `6` Indian stations (`VABB, VIDP, VOMM, VECC, VOBL, VOHS`), `2026-11-27 21Z`–`2026-11-30 10Z` (`t2m`, `wind_speed`).
  - `noaa-ncei` (GHCN-Daily): `398` rows, `1` station (`IN009010100`), `2026-10-01`–`2026-11-20` (`t2m, t2m_max, t2m_min, tp`).
- **CDS API (`ERA5` / `ERA5-Land`):** `cds_configured: false` (no `CDSAPI_KEY` or `~/.cdsapirc`).

## 3. Forecast Data Model & Contract Decisions
- Added `UnifiedForecastRecord` in `backend/forecast_intelligence.py` capturing model identity, spatial identity (`EPSG:4326`), measurement identity (canonical + native GRIB param/unit), statistical processing, and provenance (`artifact_uri`, `artifact_sha256`, `retrieved_at_utc`, `ingested_at_utc`, `temporal_class=TemporalClass.FORECAST`).
- Reused existing PostgreSQL schema (`forecast_point_series`, `forecast_runs`, `forecast_ingestion_jobs`, `weather_observations`) without duplicating tables.

## 4. Model Comparison Results & 5. Observation-Matching Methodology
- `compare_models_at_valid_times()` aligns `noaa-gfs-0p25` and `ecmwf-ifs-0p25` strictly on `(location_key, valid_time_utc, variable, accumulation_hours)`.
- Live browser & API check for Mumbai `t2m` showed `Mean |GFS − IFS|: 0.5371` across `7 / 13` compatible valid-time slots, explicitly noting deterministic inter-model disagreement is not a calibrated probability.
- Observation matching filters `UTC_INSTANT_SYNOP` quality-accepted METAR records within ±60 min and ≤50 km while preserving GHCN `SFLAG='2'` exclusions.

## 6. Verification Results & 7. Sample Sufficiency Analysis
- `compute_extended_verification_summary()` computes `mae`, `rmse`, `mean_bias`, `correlation`, `by_lead`, `by_region`, and cycle-cluster bootstrap 95% confidence intervals (`_cluster_bootstrap_mae_ci`).
- With `3` independent initialization cycles per model, `sufficiency_state` is honestly classified as `EXPLORATORY_CLUSTER_LIMITED`.

## 8. Ensemble Data Availability & 9. Genuine Live Ensemble Ingestion Result
- Audited ECMWF Open Data `enfo` (`https://data.ecmwf.int/forecasts/20261130/00z/ifs/0p25/enfo/20261130000000-24h-enfo-ef.index`): `8,850` total messages; MARS metadata uses `stream="enfo"`, `type="pf"` (50 perturbed members `1..50`).
- **Bounded Live Experiment (`fetch_ecmwf_ifs_ensemble_slice` in WSL2 `ecCodes 2.45.0`):**
  - Cycle: `2026-11-30T00:00:00+00:00`, Valid: `2026-12-01T00:00:00+00:00` (`f024`), Params: `2t`, `tp` (`100` GRIB2 messages).
  - Size: `35,866,256` bytes (`expected_bytes == byte_size`).
  - Neon S3 Artifact: `s3://monsoonverse-artifacts/forecasts/ecmwf-ifs-ens/20261130/00z/f024_2t_tp.grib2`, SHA-256 `af12230d40051aee51efeef77ebef6ec1495e838cd03b39ad722f4720dac8b19` (`head()` verified).
  - Decoded: `50 / 50` members (`100.0%` completeness) across 8 India stations (e.g., Mumbai `t2m` mean `23.4076 °C`, spread `0.932 °C`, std `0.2429 °C`; New Delhi `t2m` mean `13.2126 °C`, spread `1.052 °C`, std `0.2399 °C`; Vijayawada `t2m` mean `20.6626 °C`, spread `2.872 °C`).

## 10. Probability Methodology, 11. Verification Metrics & 12. Calibration Readiness
- Empirical exceedance probabilities (`compute_threshold_probability`) use documented thresholds (`EVENT_THRESHOLDS`) and explicitly raise `ValueError` if called on deterministic models (`noaa-gfs-0p25`, `ecmwf-ifs-0p25`).
- Quantiles (`P10..P90`) use Hyndman & Fan Type 7 linear interpolation; std dev uses `ddof=1`.
- `compute_brier_score` and `compute_ensemble_crps` are implemented and verified against analytical known-answer tests; live ensemble verification awaits valid time `2026-12-01T00:00:00Z`.
- Calibration readiness (`assess_calibration_readiness`) is marked **`DEFERRED`** until `≥ 30` independent init cycles and `≥ 120` matched pairs accumulate.

## 13. Backend API Changes & 14. Dashboard Changes
- Registered `backend/forecast_intelligence_routes.py` in `serve.py`:
  - `GET /api/forecast-intelligence/comparison`
  - `GET /api/forecast-intelligence/verification`
  - `GET /api/forecast-intelligence/ensemble/thresholds`
  - `GET /api/forecast-intelligence/ensemble/live-slice`
  - `GET /api/forecast-intelligence/research-readiness`
- Added API helpers in `dashboard/src/services/api.ts` and integrated the **Stage 2.1 Forecast Intelligence, Inter-Model Disagreement & Calibration Readiness** panel into `dashboard/src/pages/ForecastTrustCenterPage.tsx`.

## 15. Storage & Capacity Analysis
- Pre-2.1B bucket usage was `39.44 MB` (`0.73%` of `5 GiB`); adding the `35.87 MB` `enfo` `2t/tp` slice brings total usage to `~75.31 MB` (`~1.40%` of `5 GiB`), leaving `~4.93 GiB` free.
- Note: Stage 1.7's `4.983 GB / 5.0 GB NORMAL` metric reflects a 10-object integrity sample (`17.88 MB`), not full-bucket accounting (`list_objects_v2` total).

## 16. Security, 17. Backend Tests, 18. Frontend Tests/Build, 19. Browser QA & 20. Frozen Checkpoints
- **Backend `pytest tests -v --tb=short`:** `122 passed in 73.44s` (0 failed, 0 skipped).
- **Frontend `npx vitest run`:** `15` test files, `69 passed in 23.80s`.
- **Frontend `npm run build`:** `tsc && vite build` succeeded in `22.58s`.
- **`monsoon_r1.repo_scan .`:** exited `0`.
- **`monsoon_r1.schema_validator http://127.0.0.1:8000`:** `RESULT: all checks passed`.
- **Secret Scan (`dashboard/dist/assets/*.js`):** `0` matches; `.env.neon-storage.local` remains gitignored/untracked.
- **Browser QA (`http://127.0.0.1:4173`, Forecast Trust Center):** `0` console/page errors, all Stage 2.1 APIs HTTP 200, live `Mean |GFS − IFS|: 0.5371` (`7 / 13` slots), `DEFERRED`, `ERA5: CREDENTIALS_MISSING`, `CMIP6: METADATA_DESIGN_READY_NOT_INGESTED` verified in screenshot (`final_step_12.png`).
- **Frozen Checkpoints (Unchanged):**
  - `artifacts/local_resnet_v4/model.pt`: `5773532ACA4B9D59F335AA6E547F3F19BA6FF685EA028AC27F7E6D4D3EDFA6F4`
  - `artifacts/local_resnet_v3/model.pt`: `9BE5FF49724110B3BE1483EAA130A6155DDA30A96432F98BFBE1F917F62A0C3E`
  - `artifacts/model.pt`: `1EBA8C5C2F09AA83F98B071872296EAE94C83BF255C48216874DB00EEAF1B208`

## 21. Remaining Scientific Blockers & 22. Recommended Stage 2.2 / Next Task
- **Blockers:** (a) Only `3` independent init cycles accumulated so far (`DEFERRED` calibration & `INSUFFICIENT-DATA` probabilistic verification); (b) Copernicus CDS credentials (`CDSAPI_URL` / `CDSAPI_KEY`) not yet configured for ERA5/ERA5-Land.
- **Recommended Next Subphase:** **Stage 2.1B/2.1C Persistence & Accumulation** (persist decoded `enfo` ensemble statistics/probabilities into Neon Postgres and accumulate ≥30 forecast cycles) alongside owner-supplied CDS credentials for **Stage 2.2 (ERA5 / ERA5-Land)**.
