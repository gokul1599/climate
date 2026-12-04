# PHASE 4 — BLOCKERS & READINESS REPORT

**Date:** 2026-11-29

## Remaining External Credential Blockers
1. **CWC / NWDP (`DATA_GOV_IN_API_KEY` / `NWDP_API_KEY`):** Required for live hourly river level, discharge, and daily reservoir storage telemetry.
2. **Copernicus CDS (`CDSAPI_KEY`):** Required for live ERA5-Land `swvl1`–`swvl4` NetCDF/GRIB subsetting.
3. **NASA Earthdata (`EARTHDATA_TOKEN`):** Required for live SMAP `SPL3SMP_E` v006 HDF5 retrievals.
4. **IMD Agromet (`IMD_API_KEY` + `IMD_JWT_TOKEN` + static IP):** Required for live district/block AAS bulletins.

## Phase 4 Status
- **CODE IMPLEMENTED & MOCK VERIFIED:** **YES**
- **LIVE SOURCE VERIFIED:** **PARTIAL** (NOAA GFS live weather context; CWC/ERA5-Land/SMAP/IMD Agromet gated by credentials)
- **OPERATIONALLY LIVE / PRODUCTION READY:** **NO** (pending external provider credentials & deployment)
