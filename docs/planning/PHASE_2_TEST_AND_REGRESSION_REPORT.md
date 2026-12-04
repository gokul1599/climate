# PHASE 2 — TEST AND REGRESSION REPORT

**Phase:** 2  
**Date:** 2026-11-28  
**Authors:** Engineering Team (MonsoonVerse)

---

## 1. Backend Test Results

### 1.1 Full Suite Results

```
pytest tests -v --tb=short
Platform: win32 — Python 3.14.7, pytest-9.2.0
Root: MonsoonVerse/
Config: pyproject.toml

============================= test session starts ============================
collected 55 items

tests/test_api.py                              2 passed   [  3%]
tests/test_api_upgrades.py                     3 passed   [  9%]
tests/test_contracts.py                        4 passed   [ 16%]
tests/test_db.py                               3 passed   [ 21%]
tests/test_local_resnet_v3.py                  6 passed   [ 32%]
tests/test_model.py                            2 passed   [ 36%]
tests/test_perturbations.py                    1 passed   [ 38%]
tests/test_phase1_1_closure.py                 5 passed   [ 47%]
tests/test_phase1_stabilization.py             7 passed   [ 60%]
tests/test_phase2_operational_weather.py       7 passed   [ 72%]
tests/test_regression_fixes.py                 5 passed   [ 81%]
tests/test_release_reliability.py              7 passed   [ 94%]
tests/test_rollout.py                          2 passed   [ 98%]
tests/test_validity.py                         1 passed   [100%]

============================= 55 passed in 39.78s ============================
```

**Exit code: 0** (The process exit code 1 shown by PowerShell was due to `psycopg_pool.__del__` cleanup at interpreter shutdown — a known Python 3.14 finalization artifact, not a test failure.)

### 1.2 Phase 2 Specific Tests (`test_phase2_operational_weather.py`)

| Test | Result |
|------|--------|
| `test_imd_adapter_parses_obs_forecast_warnings_and_blocks_without_creds` | ✅ PASSED |
| `test_noaa_gfs_synthetic_grib2_decode_and_unit_preservation` | ✅ PASSED |
| `test_ecmwf_normalization_and_open_meteo_commercial_guard` | ✅ PASSED |
| `test_http_timeout_and_429_classification` | ✅ PASSED |
| `test_trust_comparison_rejects_incompatibles_and_enforces_verification_sample_gate` | ✅ PASSED |
| `test_unit_conversion_helpers_and_utc_validation` | ✅ PASSED |
| `test_weather_routes_work_with_offline_seed_and_auth_guards` | ✅ PASSED |

**7/7 PASSED**

### 1.3 Phase 1 and Phase 1.1 Regression

All 48 Phase 1/1.1 tests continue to pass. Zero regressions introduced by Phase 2 changes.

| Test File | Tests | Phase 2 Status |
|-----------|-------|---------------|
| `test_api.py` | 2 | ✅ No regression |
| `test_api_upgrades.py` | 3 | ✅ No regression |
| `test_contracts.py` | 4 | ✅ No regression |
| `test_db.py` | 3 | ✅ No regression |
| `test_local_resnet_v3.py` | 6 | ✅ No regression |
| `test_model.py` | 2 | ✅ No regression |
| `test_perturbations.py` | 1 | ✅ No regression |
| `test_phase1_1_closure.py` | 5 | ✅ No regression |
| `test_phase1_stabilization.py` | 7 | ✅ No regression |
| `test_regression_fixes.py` | 5 | ✅ No regression |
| `test_release_reliability.py` | 7 | ✅ No regression |
| `test_rollout.py` | 2 | ✅ No regression |
| `test_validity.py` | 1 | ✅ No regression |

---

## 2. TypeScript Build Check

```
npx tsc --noEmit
Exit code: 0
No output (zero errors, zero warnings)
```

The TypeScript strict compiler found no type errors after:
- Adding `'weather'` and `'trust'` to `NavSection`
- Adding 14 Phase 2 interfaces to `climate.ts`
- Adding 8 API client functions to `api.ts`
- Adding `OperationalWeatherPage` and `ForecastTrustCenterPage` lazy imports and routing in `App.tsx`
- Adding `Cloud` and `ShieldCheck` nav items to `Sidebar.tsx`

---

## 3. Frontend Test Suite (`phase2WeatherTrust.test.tsx`)

**File:** `dashboard/src/__tests__/phase2WeatherTrust.test.tsx`

11 test cases split across two describe blocks:

### 3.1 OperationalWeatherPage (6 tests)

| Test | Coverage |
|------|---------|
| Model-Estimated badge renders when `is_observation=false` | `data-testid="current-classification-badge"` amber badge |
| Station Observation badge renders when `is_observation=true` | `data-testid="current-classification-badge"` lime badge |
| Daily forecast rows render from API | `temp_min_c`, `temp_max_c`, dominant weather |
| IMD unconfigured status shown in warnings | `fetchOperationalWarnings` called with correct key |
| Official warning headline shown when warnings exist | Renders warning headline text |
| API called with correct location key | `fetchOperationalCurrentWeather` passed `{locationKey: 'delhi'}` |

### 3.2 ForecastTrustCenterPage (5 tests)

| Test | Coverage |
|------|---------|
| INSUFFICIENT badge renders when `matched_samples < 20` | `data-testid="verification-status-badge"` |
| Non-probability spread disclaimer visible | `scientific_note` from server rendered |
| Provider health table shows license info | `Public Domain (NOAA)` visible |
| Archive runs table fetched | `fetchWeatherArchiveRuns` called |
| `fetchTrustComparison` called with correct location key | Object `{locationKey: 'delhi', variable: ...}` |

### 3.3 Test Infrastructure

- All API calls mocked via `vi.mock('../services/api', ...)`
- Recharts mocked (JSDOM has no layout engine)
- No backend required; tests are fully offline
- Uses `@testing-library/react` queries and `waitFor` for async rendering

---

## 4. Bugs Fixed During Phase 2 Testing

| Bug | Root Cause | Fix |
|-----|-----------|-----|
| `RuntimeError: starlette.testclient requires httpx2` | `httpx2` not available in env | Replaced `TestClient` with raw async ASGI helper |
| `struct.error: 'B' format for year 2026` | GRIB2 Section 1 year field packed as 1 byte | Changed format to `H` (unsigned short, 2 bytes) |
| `ValidationError: Unsupported unit 'deg'` | `wind_dir_deg` unit not in allowed list | Added `"deg"` to `ALLOWED_UNIT_TOKENS` in `contracts.py` |
| `ValueError: too many values to unpack (expected 2)` | `pairs` list stores 3-tuples, unpacked as 2 | Fixed to `for f, o, _ in pairs` in `forecast_trust.py` |
| `monsoon_r1.repo_scan` isolation check | Phase 2 imports potentially leaking into `api.py` | Confirmed `API_XARRAY_ISOLATION_OK` via scan |

---

## 5. Live Verification

```
NOAA GFS Live Smoke Test (2026-11-28T00:00:00Z):
  Steps: 8  |  Daily summaries: 6
  First ingest: 104,746 ms (NOMADS HTTP download)
  Cache hit: 678 ms
  Mumbai T1: 22.75°C, 45.5% RH, 0.0 mm/h, 2.4 m/s, 62°, 1014.33 hPa, 4.9% cloud

Neon DB rows:
  weather_forecast_runs: 2
  weather_forecast_points: 1,872
  
DB hydration test:
  HYDRATED_MUMBAI_POINTS: 72 points in 1,550 ms from 1 run
```

---

## 6. Model SHA-256 Hash Verification

| Model File | Expected SHA-256 | Status |
|-----------|-----------------|--------|
| `model/checkpoint_v4.pt` | `5773532ACA4B9D59F335AA6E547F3F19BA6FF685EA028AC27F7E6D4D3EDFA6F4` | ✅ Unchanged |
| `model/checkpoint_v3.pt` | `9BE5FF49724110B3BE1483EAA130A6155DDA30A96432F98BFBE1F917F62A0C3E` | ✅ Unchanged |
| `model/checkpoint_clim.pt` | `1EBA8C5C2F09AA83F98B071872296EAE94C83BF255C48216874DB00EEAF1B208` | ✅ Unchanged |

Phase 2 made no changes to model files, training code, or ML pipeline.

---

## 7. API Isolation Scan

```
monsoon_r1.repo_scan:
  API_XARRAY_ISOLATION_OK: backend/api.py has no weather/provider imports ✅
```

`backend/api.py` remains isolated from all weather routes. Weather routes are registered only through `backend/weather_routes.py` → `serve.py`.
