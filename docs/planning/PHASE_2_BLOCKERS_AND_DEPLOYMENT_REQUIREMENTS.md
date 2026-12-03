# PHASE 2 — BLOCKERS AND DEPLOYMENT REQUIREMENTS

**Phase:** 2  
**Date:** 2026-11-28  
**Authors:** Engineering Team (MonsoonVerse)

---

## 1. Active Blockers

### BLOCKER-01: IMD Live Access — NOT_CONFIGURED
**Severity:** High (affects primary Indian weather data)  
**Status:** Blocked by missing credentials

IMD official portal requires:
- JWT Bearer Token (from api.imd.gov.in portal registration)
- API Key for data endpoint
- Whitelisted static public IP address

**Impact:** Station observations, official nowcasts, district warnings, agromet advisories, and cyclone bulletins are unavailable. Only NOAA GFS model estimates are available for all 26 cities.

**Resolution path:** Register at api.imd.gov.in, obtain credentials, whitelist the production server IP, add to `.env`.

---

### BLOCKER-02: ECMWF Binary Decode — Windows OS Policy
**Severity:** Medium (ECMWF data available but undecodable on Windows dev env)  
**Status:** Blocked by Windows Smart App Control

`eccodes` native DLL (`_eccodes.pyd`) is blocked by Windows Smart App Control / Defender Smartscreen. ECMWF GRIB2 Template 42 (CCSDS/AEC) requires `eccodes` for decode.

**Impact:** ECMWF data classified as DEGRADED. Only index discovery works; binary data cannot be decoded in Windows dev environment.

**Resolution path:** Deploy on Linux-based container (Docker/Cloud Run). `eccodes` loads normally on Linux with `pip install cfgrib eccodes`.

---

### BLOCKER-03: Observation-Forecast Verification — Zero Samples
**Severity:** Medium (verification metrics unavailable at launch)  
**Status:** Expected — blocked by IMD credential requirement

`weather_observations` table is empty. No observation-forecast pairs exist. Verification shows `INSUFFICIENT_VERIFICATION_DATA (0/20)`.

**Resolution path:** After IMD integration (BLOCKER-01), station observations will accumulate. Verification becomes available after ~20+ pairs per location/variable.

---

### BLOCKER-04: Backend Restart Required After Phase 2 Edits
**Severity:** Low (dev environment only)  
**Status:** Resolved — task-4411 (backend daemon) was running pre-Phase 2 and has been restarted

The FastAPI daemon on port 8000 must be killed and restarted after adding `weather_routes.py` to `serve.py`. This is a standard dev environment procedure.

---

## 2. Deployment Requirements

### 2.1 Environment Variables Required

| Variable | Required | Purpose |
|----------|---------|---------|
| `DATABASE_URL` | ✅ | Neon PostgreSQL connection string |
| `IMD_JWT_TOKEN` | ⚠️ Optional | IMD JWT Bearer Token (unlocks station data) |
| `IMD_API_KEY` | ⚠️ Optional | IMD API key |
| `NOAA_GFS_MAX_STEPS` | Optional | Override default 8-step NOAA GFS fetch |
| `MONSOONVERSE_ALLOW_NONCOMMERCIAL_PROVIDERS` | Optional | Enable Open-Meteo (non-commercial gate) |
| `MONSOONVERSE_OFFLINE_LOCK` | Optional | Force offline mode (disable all external fetches) |

### 2.2 Database Migration

Migration `003_phase2_operational_weather_trust.sql` has been applied to live Neon. Tables created:
- `weather_forecast_runs`
- `weather_forecast_points`
- `weather_observations`
- `weather_warnings`
- `weather_provider_health`

**To apply to a fresh database:** Run in order: `001_`, `002_`, `003_`.

### 2.3 Object Storage

GRIB2 files are downloaded to `%TEMP%/monsoonverse_object_store/` on Windows (`/tmp/monsoonverse_object_store/` on Linux). These are **not committed** to the repository.

For production, replace with S3-compatible object storage. The `bounded_http_get()` function in `catalog_loader.py` already abstracts the fetch; storage backend can be swapped via `weather_store.py`.

### 2.4 Linux Container Requirement

For full provider coverage (especially ECMWF), deploy on Linux:
```dockerfile
FROM python:3.12-slim
RUN apt-get update && apt-get install -y eccodes libeccodes-dev
RUN pip install cfgrib eccodes
```

### 2.5 Vercel Frontend Deployment

The `<REDACTED_VERCEL_TOKEN>` token from the user is configured.

Deploy steps:
```bash
cd dashboard
npm run build  # Must pass with zero TypeScript errors
vercel --prod
```

**Important:** Set `VITE_API_BASE_URL` to point to the backend server URL in Vercel environment variables.

---

## 3. Operational Readiness Checklist

| Item | Status |
|------|--------|
| Backend Phase 2 tests (7/7) | ✅ PASS |
| Frontend TypeScript build (0 errors) | ✅ PASS |
| Neon DB migration applied | ✅ Applied |
| NOAA GFS live ingest verified | ✅ Working |
| New nav items (Weather Intelligence, Trust Center) | ✅ Implemented |
| IMD live access | ⚠️ NOT_CONFIGURED |
| ECMWF binary decode on Linux | ⚠️ Needs Linux container |
| Verification metrics (0/20 pairs) | ⚠️ Expected at launch |
| Backend Phase 1/1.1 regression | ✅ 55/55 PASS |

---

## 4. Phase 3 Prerequisites

Before starting Phase 3 (Monsoon and Extreme-Event Intelligence):

1. **IMD credentials** — Without IMD access, monsoon and warning features will have no authoritative Indian data
2. **Linux deployment** — Required for ECMWF data (key for multi-model monsoon forecasting)
3. **Observation pipeline** — Required for meaningful forecast verification
4. **Static public IP** — Required for IMD whitelist registration
5. **Object storage** — For archiving raw GRIB2/NetCDF files long-term

---

## 5. Known Limitations at Phase 2 Launch

1. **All 26 city forecasts come from a single source (NOAA GFS)** — no Indian official model data
2. **"Current conditions" is always model-estimated** (not station-observed) — clearly labeled but not ideal
3. **No real official weather warnings** — IMD warnings require IMD API credentials
4. **Verification shows 0/20 pairs** — expected until observations accumulate
5. **ECMWF is DEGRADED** on Windows dev env — full multi-model comparison requires Linux
6. **Weather Intelligence tab is functional** but shows GFS-only data, not observation-grounded local weather
