# MONSOONVERSE — STAGE 2.1R INFRASTRUCTURE RECOVERY & SCIENTIFIC DATA ACTIVATION REPORT

- **Milestone**: `STAGE_2_1R_INFRASTRUCTURE_RECOVERY_AND_SCIENTIFIC_DATA_ACTIVATION`
- **Repository**: `https://github.com/gokul1599/climate`
- **Branch**: `feat/stage2-1r-recovery-and-activation` (branched from `origin/main` `ed927e291b65682ac0ba4fc49816f85c73c7ef91`)
- **Timestamp (UTC)**: `2026-12-05T17:23:06Z`
- **Final Milestone Decision**: **`STAGE_2_1R_BLOCKED_EXTERNAL_DEPENDENCIES`**

---

## 1. Verified Repository Baseline & Git/CI Status

- **Verified `origin/main`**: `ed927e291b65682ac0ba4fc49816f85c73c7ef91` (`Merge pull request #7 from gokul1599/fix/stage2-1q-operational-reliability`)
- **Open PRs (`gh pr list -R gokul1599/climate --state open`)**: none (`0` open PRs)
- **Preserved Stage 2.1Q Artifacts**:
  1. `STAGE_2_COMPLETION_TRACKER.md`
  2. `STAGE_2_1Q_FINAL_INTEGRATION_AND_ACTIVATION_REPORT.md`
  3. `STAGE_2_1Q_GITHUB_PR_AND_CI_RESULTS.md`
  4. `STAGE_2_1Q_LIVE_NEON_SECURITY_VERIFICATION.md`
  5. `STAGE_2_1Q_OWNER_PUBLICATION_EXECUTION_LOG.md`

---

## 2. Infrastructure Readiness Matrix (Bounded Live Probes)

| Component | Probe | Actual Status | Evidence | Next Action |
|---|---|---|---|---|
| **PostgreSQL (Neon)** | `ws.acquire_worker_lock_detailed('probe-21r', owner_id='probe-21r', ttl_seconds=30)` | `DATABASE_UNAVAILABLE` | `couldn't get a connection after 10.00 sec`; Neon pooler returned `ERROR: Your account or project has exceeded the quota. Upgrade your plan to increase limits.` | Owner must restore/upgrade Neon PostgreSQL quota |
| **S3 Storage (Neon)** | `ws.verify_object_store_integrity(sample_limit=1, head_only=True)` | `STORAGE_RATE_LIMITED` | `An error occurred (SlowDown) when calling the ListObjectsV2 operation (reached max retries: 1): Requests for this account are currently blocked.` | Owner must clear Neon S3 account-level `SlowDown` throttling |
| **Worker Locks** | `acquire_worker_lock_detailed` | `DATABASE_UNAVAILABLE` | Correctly classified as `DATABASE_UNAVAILABLE` (not misclassified as `LOCK_HELD_BY_ANOTHER_WORKER`) | Unblocked automatically once Neon PostgreSQL quota is restored |
| **Object Integrity** | `verify_object_store_integrity` | `STORAGE_RATE_LIMITED` | Correctly classified as `STORAGE_RATE_LIMITED` (not misclassified as corruption) | Re-run bounded integrity check after S3 throttling clears |
| **Copernicus CDS** | `era5_research.inspect_cds_access()` | `CREDENTIALS_MISSING` | `cdsapirc_present: False`, `env_cdsapi_key_present: False`, `env_cdsapi_url_present: False`, `cdsapi_installed: False` | Owner provisions `~/.cdsapirc` / `CDSAPI_KEY` + accepts CDS licences + installs `cdsapi>=0.7.7` |
| **ESGF CMIP6 Discovery** | `cmip6_engine.discover_esgf_cmip6_datasets(limit=2)` | `DISCOVERED` | Reachable at `https://esgf-node.llnl.gov/esg-search/search` (`num_found: 13633`) | Run bounded regional NetCDF ingestion once Neon S3 is unblocked |

---

## 3. Scientific Capability & Data Activation Status (`3.0 / 6` = `50.0%`)

| Capability | Implemented | Locally Tested | CI Verified | Infra Verified | Data Ingested | Scientifically Validated | Status |
|---|---|---|---|---|---|---|---|
| **S2-01** Multi-model Forecast Comparison | Yes | Yes | Yes (PR #6/#7) | Blocked (Neon) | Prior Stage 1/2 | Yes | **Complete** |
| **S2-02** Ensemble & Probabilistic Forecasting | Yes | Yes | Yes (PR #6/#7) | Blocked (Neon) | Prior Stage 1/2 | Yes | **Complete** |
| **S2-03** Calibration, Uncertainty & Forecast Skill | Yes | Yes | Yes (PR #6/#7) | Blocked (Neon DB) | `<30` cycles / `<120` pairs | Pending samples | **Blocked (Neon DB quota)** |
| **S2-04** ERA5 & ERA5-Land Historical Research | Yes | Yes | Yes (PR #6/#7) | Blocked (`CDSAPI_KEY` + S3) | Open-Meteo pilot only | Pending CDS NetCDF | **Partial / Blocked** |
| **S2-05** Climate Trends, Anomalies & Extremes | Yes | Yes | Yes (PR #6/#7) | N/A | Yes | Yes | **Complete** |
| **S2-06** CMIP6 SSP Scenarios & Projections | Yes | Yes | Yes (PR #6/#7) | ESGF `DISCOVERED`, S3 `STORAGE_RATE_LIMITED` | `NO_INGESTED_CMIP6_NETCDF_DATA` | Pending real NetCDF | **Partial / Blocked** |

### 3.1 S2-03 Calibration Population Audit
- **Populations**: `GFS t2m`, `IFS t2m`, `ENS t2m`, `GFS tp`, `IFS tp`, `ENS tp`.
- **Thresholds (`backend/calibration_engine.py`)**: `MIN_CALIBRATION_CYCLES = 30`, `MIN_CALIBRATION_PAIRS = 120` per population with strict temporal train/test separation (`test_start > train_end`).
- **Stage 2.1R Hardening**:
  - `backend/forecast_matcher.py` (`match_instant_synop_records`) now tracks `duplicate_observations_detected` and deterministically selects the highest-validity/maturity observation (`FINALIZED` > `PROVISIONAL`, `valid` > non-valid) instead of silently overwriting.
  - `backend/calibration_engine.py` (`evaluate_temporal_calibration`) now deduplicates identical `(init_time_utc, valid_time_utc, location_key)` pairs and reports `duplicate_pairs_removed`, preventing duplicate records from inflating `pairs_observed` past the `120`-pair gate.

### 3.2 S2-04 ERA5 / ERA5-Land Owner Setup Guide
1. Register/sign in at `https://cds.climate.copernicus.eu` and accept dataset terms for `reanalysis-era5-single-levels` and `reanalysis-era5-land`.
2. Configure `~/.cdsapirc` (`chmod 600`) with `url: https://cds.climate.copernicus.eu/api` and `key: <PERSONAL_ACCESS_TOKEN>` (or set `CDSAPI_URL` and `CDSAPI_KEY` in the runtime environment/GitHub Actions secrets; never commit `.cdsapirc`).
3. Install `cdsapi>=0.7.7` in the worker runtime environment.
4. Once Neon S3 is unblocked, run `era5_research.run_era5_pilot_ingest(...)` for the bounded Telangana pilot (`[19.5, 77.0, 15.8, 81.0]`).

### 3.3 S2-06 CMIP6 Scientific Selection & Ingestion Readiness
- **ESGF Discovery**: Verified live (`DISCOVERED`, `13,633` matching datasets on `https://esgf-node.llnl.gov/esg-search/search`).
- **Planned Pilot Models**: `MPI-ESM1-2-HR`, `EC-Earth3`, `GFDL-ESM4`, `MRI-ESM2-0`, `NorESM2-MM` across `historical`, `ssp126`, `ssp245`, `ssp370`, `ssp585` (`tas`, `tasmax`, `pr`, `Amon`, India subset `6-38N, 68-98E`).
- **Stage 2.1R Hardening (`backend/cmip6_engine.py`)**:
  - Added lazy-imported `validate_cmip6_netcdf` (validating NetCDF readability, variable presence, lat/lon coordinates, time monotonicity, duplicate timestamps, supported CF calendars `standard`/`gregorian`/`proleptic_gregorian`/`noleap`/`365_day`/`360_day`, unit normalization `K -> degC` and `kg m-2 s-1 -> mm/day`, and SHA-256 checksum).
  - Added `download_with_resume` (`.part` staging with HTTP `206 Partial Content` `Range` resumption and `EXTERNAL_TIMEOUT` classification) and idempotent `ingest_cmip6_netcdf_archive` (content-addressed object key reuse + `STORAGE_RATE_LIMITED` classification on S3 `SlowDown`).

---

## 4. Engineering Changes Implemented in Stage 2.1R

1. **`backend/cmip6_engine.py`**: Added `validate_cmip6_netcdf`, `download_with_resume`, `ingest_cmip6_netcdf_archive`, and `_extract_time_calendar_and_years` (lazy `xarray`/`numpy` imports to preserve `backend.api` import isolation).
2. **`backend/era5_research.py`**: Added `validate_era5_netcdf` (lazy `xarray` import) and integrated NetCDF validation, archive reuse size/validity checks, `EXTERNAL_TIMEOUT`, and `STORAGE_RATE_LIMITED` classification into `run_era5_pilot_ingest`.
3. **`backend/forecast_matcher.py`**: Added deterministic observation deduplication and `duplicate_observations_detected` reporting in `match_instant_synop_records`.
4. **`backend/calibration_engine.py`**: Added `(init_time_utc, valid_time_utc, location_key)` deduplication and `duplicate_pairs_removed` reporting in `evaluate_temporal_calibration`.
5. **`tests/test_stage2_1r_activation_and_validation.py`**: Added 10 tests covering serving import isolation (`xarray` not in `sys.modules`), NetCDF validation, unit normalization, corrupt/missing-variable/missing-spatial-coords/bad-time/bad-calendar rejection, HTTP `206` download resumption, `200` range-ignored overwrite, `Content-Length` truncation guard, interrupted `.part` recovery, unsafe URL & identifier guards, idempotent ingestion & reuse SHA-256 verification, S3 `SlowDown` (`STORAGE_RATE_LIMITED`) & `STORAGE_UNAVAILABLE` classification, ERA5 validation & credential gating, and duplicate observation/pair deduplication.

---

## 5. Verification & Regression Results

- **Backend Compilation**: `python -m compileall -q backend ml data_pipeline evaluation impact db serve.py scripts` -> **exit `0`**.
- **Serving Import Isolation**: `python -c "import sys, backend.api; assert 'xarray' not in sys.modules"` -> **`IMPORT_ISOLATION_OK`** (exit `0`).
- **SQL Migration Completeness & Checkpoint SHA-256**: **`MIGRATION_SQL_CHECK_OK`**, **`CHECKPOINT_SHA256_OK`** (exit `0`).
- **Backend Pytest (10 targeted Stage 1/2/2.1Q/2.1R/DB/ERA5/Climatology suites in WSL2)**:
  `pytest tests/test_stage2_1r_activation_and_validation.py tests/test_stage2_1q_operational_reliability.py tests/test_stage1_completion_recovery.py tests/test_stage2_1g_resilience_and_ens_tp.py tests/test_stage2_1h_autonomous_accumulation.py tests/test_stage2_research_completion.py tests/test_stage2_1o_audit_log_privileges.py tests/test_db.py tests/test_stage2_2a_era5_research.py tests/test_stage2_2b_climatology_pipeline.py -q`
  -> **`55 passed in 245.33s (0:04:05)`** (`0` failed, `0` skipped).
- **Backend API & Contract Suites (`test_api.py`, `test_api_upgrades.py`, `test_contracts.py`)**: **`9 passed in 21.32s`** (`0` failed, `0` skipped).
- **Frontend (`dashboard/`)**:
  - `npx tsc --noEmit`: **exit `0`**.
  - `npm test -- --run`: **`Test Files 15 passed (15)`**, **`Tests 69 passed (69)`** (`51.24s`).
  - `npm run build`: **exit `0`** (`2627 modules transformed`, `✓ built in 32.90s`).

---

## 6. Remaining Blockers & Owner Actions Required

1. **Neon PostgreSQL Quota (`DATABASE_UNAVAILABLE`)**: Restore/upgrade Neon project quota so worker locks, scheduled Stage 1/2 ingestion, and S2-03 cycle accumulation (`>=30` cycles / `>=120` pairs) can resume.
2. **Neon Object Storage (`STORAGE_RATE_LIMITED`)**: Clear account-level `SlowDown` throttling so raw NetCDF/GRIB2 archives can be persisted.
3. **Copernicus CDS (`CREDENTIALS_MISSING`)**: Provision `CDSAPI_KEY` / `~/.cdsapirc`, accept CDS dataset terms, and install `cdsapi>=0.7.7` in the ingestion runtime.
4. **CMIP6 NetCDF Ingestion (`NO_INGESTED_CMIP6_NETCDF_DATA`)**: Execute bounded regional NetCDF ingestion via `ingest_cmip6_netcdf_archive` once Neon S3 is unblocked.

**Final Milestone Decision**: **`STAGE_2_1R_BLOCKED_EXTERNAL_DEPENDENCIES`**
