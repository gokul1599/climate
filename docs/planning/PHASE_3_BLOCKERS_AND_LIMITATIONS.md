# PHASE 3 — BLOCKERS & LIMITATIONS

**Date:** 2026-11-28

## Remaining External Dependencies & Honest Limitations
1. **IMD API Portal Credentials & Static IP Whitelist:** Official onset/withdrawal bulletins, district/subdivision observed rainfall, cyclone tracks/cones, and official district warnings remain `NOT_CONFIGURED` until IMD portal credentials and static public IP are provisioned.
2. **Historical Climatology & Station Archives:** Multi-decade (30-year) daily/monthly rainfall normals (`IMD 0.25°` / `ERA5`) are not yet ingested into `rainfall_climatology`, so rainfall anomalies, active/break core-zone series, and Gamma SPI remain honestly gated as `INSUFFICIENT_DATA` in live endpoints.
3. **Pressure-Level Atmospheric Fields:** Current live NOAA GFS subset ingests 2m/10m/surface fields only; vertically resolved IVT (`1000..300 hPa`) and `850 hPa` Low-Level Jet diagnostics require pressure-level ingestion (Linux worker + `eccodes`/`cfgrib` for ECMWF or GFS pressure-level subsetting).
4. **In-Memory Hazard Event Store:** `UnifiedHazardEngine` currently runs in-memory inside `MonsoonAndHazardService`; Neon tables (`hazard_events`, `hazard_event_history`, `cyclone_tracks`) are migrated and ready for persistent worker writes in Phase 4+.
