# MONSOONVERSE — STAGE 2.1D ENSEMBLE PERSISTENCE & VERIFICATION REPORT

**Repository:** `gokul1599/climate` (branch `feature/conversational-location-explorer`, HEAD `5e3bcae`)  
**Scope:** Ensemble Member/Summary/Probability Persistence, Cycle Accumulation, Valid-Time-Gated Probabilistic Verification, Sample Sufficiency & Calibration Readiness  
**Recommended Next Action:** **`A. Continue controlled probabilistic cycle accumulation.`** (Advance to Stage 2.2 ERA5/ERA5-Land once owner configures `CDSAPI_URL` / `CDSAPI_KEY`.)

---

## Capability Classifications

| Capability | Status | Evidence |
| :--- | :---: | :--- |
| `IMPLEMENTED` | **YES** | `db/migrations/011_stage2_1d_ensemble_persistence.sql`, `backend/ensemble_engine.py`, `backend/worker_scheduler.py`, `backend/forecast_intelligence_routes.py`, `ForecastTrustCenterPage.tsx` |
| `LIVE-ENSEMBLE-INGESTED` | **YES** | `ecmwf-ifs-ens-0p25` (`stream=enfo`, `type=pf/ef`, `2026-11-30T00:00:00Z` → `2026-12-01T00:00:00Z`, `f024`, `2t` & `tp`, `35,866,256` B) |
| `MEMBER-PERSISTENCE-VERIFIED` | **YES** | `800` rows (`50` perturbed members × `2` variables × `8` stations) persisted in `ensemble_member_forecasts`; control (`cf`) excluded |
| `SUMMARY-PERSISTENCE-VERIFIED` | **YES** | `16` rows persisted in `ensemble_forecast_summaries` (`mean`, `median`, `std_dev`, `spread`, `iqr`, `p10..p90`) |
| `PROBABILITY-PERSISTENCE-VERIFIED` | **YES** | `16` rows persisted in `ensemble_threshold_probabilities` (`moderate_rain >= 15.6 mm`, `heat_stress_35c >= 35.0 degC`) |
| `CYCLE-ACCUMULATION-ACTIVE` | **YES** | Wired into `run_scheduled_cycle_tick()` in `backend/worker_scheduler.py` with Neon S3 artifact reuse (`reused_archive: true`) |
| `LIVE-OBSERVATION-MATCHED` | **INSUFFICIENT-DATA** | Valid time `2026-12-01T00:00:00Z` is in the future (`AWAITING_VALID_TIME`); `0` live ensemble pairs matched yet |
| `LIVE-BRIER-VERIFICATION-VERIFIED` | **INSUFFICIENT-DATA** | Analytical reference tests pass; live score suppressed (`None`) until `>= 120` pairs & `>= 30` cycles |
| `LIVE-CRPS-VERIFICATION-VERIFIED` | **INSUFFICIENT-DATA** | Analytical reference tests pass; live score suppressed (`None`) until `>= 120` pairs & `>= 30` cycles |
| `RELIABILITY-ASSESSMENT-VERIFIED` | **INSUFFICIENT-DATA** | Awaiting valid-time observation accumulation |
| `SAMPLE-SUFFICIENCY-VERIFIED` | **YES** | `get_probabilistic_verification_report()` enforces `verified_pairs >= 120` & `unique_init_cycles >= 30`, returning `INSUFFICIENT-DATA` with exact counts |
| `CALIBRATION-READY` | **DEFERRED** | Only `1` ensemble cycle (`3` deterministic cycles) accumulated; requires `>= 30` independent cycles |
| `CALIBRATION-VERIFIED` | **DEFERRED** | Post-processing deferred until independent calibration split is justified |

---

## 1. Initial Implementation Audit & 2. Database Schema Decision
- **Audit Findings:** Stage 2.1 archived `forecasts/ecmwf-ifs-ens/20261130/00z/f024_2t_tp.grib2` (`35,866,256` B) in Neon S3, but decoded member values, summaries, and threshold probabilities existed only in transient API memory. Existing `forecast_point_series` uses `UNIQUE (provider_id, model_id, init_time_utc, lead_hours, station_id, variable)` and lacks ensemble member identity (`member_number`, `member_type`).
- **GRIB2 Metadata Audit (`ecCodes 2.45.0`):**
  - `tp`: `units="m"`, `stepType="accum"`, `startStep=0`, `endStep=24` (`24h` cumulative `[0, 24]`), `dataType="pf"`, `numberOfForecastsInEnsemble=51`.
  - `2t`: `units="K"`, `stepType="instant"`, `startStep=24`, `endStep=24`, `dataType="pf"`.
- **Schema Decision:** Added additive migration `db/migrations/011_stage2_1d_ensemble_persistence.sql` with `monsoonverse_app` role grants, preserving all existing tables and records.

## 3. Forward Migration Details
Applied `db/migrations/011_stage2_1d_ensemble_persistence.sql` creating 4 tables + lookup indexes:
1. `ensemble_member_forecasts` — `UNIQUE (provider_id, model_id, init_time_utc, lead_hours, station_id, variable, member_number, member_type)`
2. `ensemble_forecast_summaries` — `UNIQUE (provider_id, model_id, init_time_utc, lead_hours, location_key, variable)`
3. `ensemble_threshold_probabilities` — `UNIQUE (provider_id, model_id, init_time_utc, lead_hours, location_key, event_id, threshold)`
4. `ensemble_verification_records` — `UNIQUE (provider_id, model_id, init_time_utc, lead_hours, location_key, variable, event_id)`

## 4–8. Persisted Members, Summaries, Probabilities & Provenance
- **Distinct Cycles Persisted:** `1` (`2026-11-30 00:00:00+00` → `2026-12-01 00:00:00+00`).
- **Persistence Run (`reused_archive: true`):**
  - `members_persisted`: `800` (`50` perturbed members `1..50` × `2` variables × `8` India stations; `dataType == "pf"` enforced so control `cf` is never counted).
  - `summaries_persisted`: `16` (`100.00%` completeness, `min_valid_members=50`, `max_valid_members=50`).
  - `probabilities_persisted`: `16` (`moderate_rain` ≥ `15.6 mm` over `24h`, `heat_stress_35c` ≥ `35.0 degC` instantaneous).
- **Raw Provenance:** `s3://monsoonverse-artifacts/forecasts/ecmwf-ifs-ens/20261130/00z/f024_2t_tp.grib2`, SHA-256 `af12230d40051aee51efeef77ebef6ec1495e838cd03b39ad722f4720dac8b19`.

## 9–16. Valid-Time Verification, Probabilistic Metrics, Sufficiency & Calibration Readiness
- `verify_persisted_ensemble_cycles()` updated `16` rows in `ensemble_verification_records`.
- Because `valid_time_utc` (`2026-12-01T00:00:00Z`) is in the future, all `t2m` records are in **`AWAITING_VALID_TIME`** (`8` records) and `tp` records are in **`AWAITING_OBSERVATION`** (`8` records awaiting compatible 24h accumulated obs), with `brier_score = None` and `crps = None`.
- Analytical reference tests (`tests/test_stage2_1d_ensemble_persistence.py`) independently verify `compute_brier_score` (`0.025`), `compute_ensemble_crps` (`0.5`), and sample-sufficiency gating (`INSUFFICIENT-DATA` when `< 120` pairs or `< 30` init cycles).
- Calibration readiness remains **`DEFERRED`**.

## 17. API Changes & 18. Forecast Trust Center Changes
- Added to `backend/forecast_intelligence_routes.py`:
  - `GET /api/forecast-intelligence/ensemble/cycles`
  - `GET /api/forecast-intelligence/ensemble/members`
  - `GET /api/forecast-intelligence/ensemble/summaries`
  - `GET /api/forecast-intelligence/ensemble/verification`
- Extended `dashboard/src/pages/ForecastTrustCenterPage.tsx` with **ECMWF IFS Ensemble Archive & Summary (Persisted)** and **Probabilistic Verification Lifecycle (Brier & CRPS)** cards backed by live Neon Postgres responses.

## 19. Neon Storage Usage & 20. Worker Scheduling
- **Actual Neon S3 Bucket Usage:** `16` objects, **`75,308,051` bytes (~71.82 MiB / 75.31 MB)** out of `5 GiB` (`~1.40%` used).
- `run_scheduled_cycle_tick()` now executes `fetch_ecmwf_ifs_ensemble_slice(..., archive_to_store=True, persist_to_db=True)` (reusing existing Neon S3 artifacts without redundant downloads) followed by `verify_persisted_ensemble_cycles()`. Unattended systemd timer remains disabled pending owner authorization.

## 21–24. Security, Tests, Browser QA & Frozen Checkpoints
- **Backend `pytest tests -v --tb=short`:** `126 passed in 82.23s` (`0` failed, `0` skipped).
- **Frontend `npx vitest run`:** `15` files, `69 passed in 24.39s`; **`npm run build`:** `21.05s`.
- **`monsoon_r1.repo_scan .`:** exited `0`; **`monsoon_r1.schema_validator http://127.0.0.1:8000`:** `RESULT: all checks passed`.
- **Secret Scan (`dashboard/dist/assets/*.js`):** `0` matches; `.env.neon-storage.local` remains gitignored.
- **Browser QA (`http://127.0.0.1:4173`, `final_step_8.png`):** `0` console/page errors, all `/api/*` HTTP 200; live persisted Mumbai summary (`Mean: 23.4076 degC`, `Spread: 0.932`, `P10–P90: 23.1082–23.7227`, `Members: 50/50 (100%)`, `Cycles: 1`, `P(heat_stress_35c >= 35 degC): 0 (0/50)`) and lifecycle (`INSUFFICIENT-DATA`, `Verified pairs: 0`, `Brier: Suppressed`, `CRPS: Suppressed`, `{"AWAITING_VALID_TIME":1}`) verified.
- **Frozen Model Hashes (Unchanged):**
  - `artifacts/local_resnet_v4/model.pt`: `5773532ACA4B9D59F335AA6E547F3F19BA6FF685EA028AC27F7E6D4D3EDFA6F4`
  - `artifacts/local_resnet_v3/model.pt`: `9BE5FF49724110B3BE1483EAA130A6155DDA30A96432F98BFBE1F917F62A0C3E`
  - `artifacts/model.pt`: `1EBA8C5C2F09AA83F98B071872296EAE94C83BF255C48216874DB00EEAF1B208`

## 25. Remaining Blockers & 26. Stage 2.2 Entry Conditions
- **Remaining Blockers:** (1) Valid time `2026-12-01T00:00:00Z` and `≥ 30` distinct cycles / `≥ 120` matched pairs needed for live probabilistic verification & calibration; (2) Copernicus CDS credentials (`CDSAPI_URL`, `CDSAPI_KEY`) required for Stage 2.2 ERA5/ERA5-Land ingestion.
- **Recommended Next Action:** **`A. Continue controlled probabilistic cycle accumulation.`**
