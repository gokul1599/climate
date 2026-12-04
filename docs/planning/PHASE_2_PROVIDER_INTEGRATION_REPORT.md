# PHASE 2 — PROVIDER INTEGRATION REPORT

**Phase:** 2  
**Date:** 2026-11-28  
**Authors:** Engineering Team (MonsoonVerse)

---

## 1. Provider Summary

| Provider | ID | Status | License | Notes |
|---------|-----|--------|---------|-------|
| NOAA GFS 0.25° | `noaa-gfs` | HEALTHY | Public Domain | Live ingest confirmed |
| ECMWF Open Data | `ecmwf` | DEGRADED | CC BY 4.0 | S3 index OK; GRIB2 Template 42 blocked (Windows Smart App Control) |
| IMD Official | `imd` | NOT_CONFIGURED | IMD Restricted | Requires JWT + API key + whitelisted static IP |
| Open-Meteo | `open-meteo` | DISABLED | CC BY 4.0 NonCommercial | Non-commercial gate; must set `MONSOONVERSE_ALLOW_NONCOMMERCIAL_PROVIDERS=true` |

---

## 2. NOAA GFS — NOMADS OpenDAP Retirement

**Critical Finding:** The NOMADS `/dods` OpenDAP interface was **retired** and no longer serves data at standard OpenDAP endpoints. This is a permanent infrastructure change by NOAA.

**Resolution:** Switched to `filter_gfs_0p25.pl` CGI endpoint at `https://nomads.ncep.noaa.gov/cgi-bin/filter_gfs_0p25.pl`, which allows bounding-box-restricted GRIB2 download for India (3°N–38°N, 65°E–98°E).

**Implementation:**
- `backend/providers/noaa_gfs_adapter.py` constructs parametric URLs for each forecast step
- Fetches 3-hourly steps: `003`, `006`, `009`, ..., `024` (8 steps default)
- Decodes GRIB2 Template 5.0 using pure-Python/NumPy decoder (`grib2_simple.py`)
- No dependency on external `eccodes` or `cfgrib` libraries

**Live Test Result (2026-11-28T00:00:00Z):**
```
Steps fetched: 8
Daily summaries: 6 days
First ingest: 104,746 ms (NOMADS HTTP download)
Cached re-fetch: 678 ms (memory cache hit)
Mumbai Step 1: 22.75°C, 45.5% RH, 0.0 mm/h, 2.4 m/s, 62°, 1014.33 hPa, 4.9% cloud
```

---

## 3. ECMWF Open Data — AWS S3 Index

**Integration:** ECMWF publishes open model data to AWS S3 (`ecmwf-forecasts` bucket) with CC BY 4.0 licensing.

**Discovery:** Index JSON file structure at `s3://ecmwf-forecasts/{date}/{time}z/ifs/0p25/` queried via HTTP. Live HTTP 200 OK confirmed for index discovery.

**Limitation (Windows/Phase 2):** ECMWF data uses GRIB2 Template 42 (CCSDS/AEC compression), which requires the `eccodes` native library. On Windows, `eccodes` is distributed as a native `.pyd` DLL that is blocked by Windows Smart App Control (`Smartscreen`) in the development environment. This prevents GRIB2 binary decode on Windows.

**Classification:** `DEGRADED` (index alive; binary decode blocked by OS policy)  
**Production Resolution:** Deploy on Linux-based cloud (Docker/GCP Cloud Run) where `eccodes` loads normally via `cfgrib`.

---

## 4. IMD Official Portal — Configuration Requirements

**Status:** `NOT_CONFIGURED`

**Required for live IMD access:**
1. JWT Bearer Token (issued by IMD API portal)
2. API Key for the IMD weather data endpoint
3. A whitelisted **static public IP address** registered with IMD

**Current state:** No IMD credentials in `.env`. The adapter correctly returns `NOT_CONFIGURED` without attempting unauthenticated access.

**Provider file:** `backend/providers/imd_adapter.py` — Full implementation ready for credential injection.

**Expected response when configured:**  
Station observations for 100+ IMD surface synoptic stations across India, updated every 3 hours.

---

## 5. Open-Meteo — Non-Commercial Restriction

**License:** CC BY 4.0 NonCommercial — **Free tier is explicitly non-commercial only.**  
**Gate:** Adapter refuses to fetch data unless `MONSOONVERSE_ALLOW_NONCOMMERCIAL_PROVIDERS=true` is set in the environment.

**Commercial API:** Open-Meteo offers a commercial plan with SLA at `customer-{id}.open-meteo.com`. This requires a separate subscription and API key.

---

## 6. GRIB2 Template 5.0 Pure-Python Decoder (`grib2_simple.py`)

A self-contained NumPy GRIB2 decoder was written to avoid all external dependencies for NOAA GFS data.

**Sections decoded:**
- Section 0: Indicator (message length, edition)
- Section 1: Identification (reference time extraction with `H` format for year ≥256)
- Section 3: Grid Definition (Template 3.0 — regular lat/lon)
- Section 4: Product Definition (Template 4.0/4.8 — parameter, level, step)
- Section 5: Data Representation (Template 5.0 — simple packing)
- Section 7: Data (bitmap masked grid values)

**Key bug fixed during development:** Section 1 struct format initially used `B` (1 byte) for the year field, which overflows for year 2026. Corrected to `H` (unsigned short, 2 bytes).

**Variables supported:** `t2m` (2m temperature), `r` (relative humidity), `tp` (precipitation), `u10/v10` (wind components), `msl` (sea-level pressure), `tcc` (total cloud cover).

---

## 7. Provider Catalog (`backend/providers/catalog.json`)

Machine-readable catalog with:
- Provider endpoint URLs
- License SPDX identifiers
- Commercial restrictions
- Attribution requirements
- Rate limits
- Contact/registration URLs

This catalog powers the `/api/weather/providers` endpoint and the Forecast Trust Center's provider health table.

---

## 8. Deployment Requirements for Full Provider Coverage

| Requirement | Purpose |
|------------|---------|
| Linux container (Docker/Cloud Run) | ECMWF `eccodes` GRIB2 Template 42 decode |
| IMD API credentials in `.env` | Live IMD station observations |
| Static public IP whitelisted with IMD | IMD API access |
| `MONSOONVERSE_ALLOW_NONCOMMERCIAL_PROVIDERS=true` | Open-Meteo for non-commercial research use |
| `NOAA_GFS_MAX_STEPS` env override | Extend default 8-step fetch |
