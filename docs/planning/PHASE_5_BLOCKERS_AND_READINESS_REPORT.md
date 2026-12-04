# PHASE 5 — BLOCKERS & READINESS REPORT

**Date:** 2026-11-29

## External Credential Blockers
1. **Copernicus Marine (`COPERNICUSMARINE_USERNAME` / `PASSWORD`):** Required for live CMEMS Indian Ocean SST/currents/waves subsets.
2. **CPCB / OGD (`DATA_GOV_IN_API_KEY`) & OpenAQ (`OPENAQ_API_KEY`):** Required for live CAAQMS / OpenAQ station pollutant feeds.
3. **IMD Radar/Lightning/Marine (`IMD_API_KEY` + `IMD_JWT_TOKEN` + static IP):** Required for live radar imagery, lightning events, and marine warnings.
4. **NASA FIRMS (`NASA_FIRMS_MAP_KEY`):** Required for live VIIRS/MODIS active-fire hotspots.
5. **WorldPop / GHSL / OSM Archives:** Staging COG/PMTiles in object storage required for live population & infrastructure counts.

## Status Classification
- **CODE IMPLEMENTED & MOCK VERIFIED:** **YES**
- **LIVE SOURCE VERIFIED:** **PARTIAL** (MapLibre 2D + DataMeet boundaries + live NOAA GFS 26-city GeoJSON layer)
- **OPERATIONALLY LIVE / DEPLOYMENT VERIFIED:** **NO**
