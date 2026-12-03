# PHASE 5 — PERFORMANCE REPORT

**Date:** 2026-11-29

- **Offline Basemap Strategy:** Uses bundled DataMeet `indiaStatesTopo.json` converted client-side to GeoJSON inside MapLibre GL JS (zero external basemap tile latency or commercial tile quota dependency).
- **Spatial Subsetting:** NOAA GFS India bounding box (`6°N–38°N, 65°E–101°E`), CMEMS Indian Ocean subsetting, and `pmtiles` / `cog` protocol descriptors avoid global full-resolution transfers.
- **Lazy Code Splitting:** All 5 Phase 5 pages (`EarthTwinPage`, `OceanPage`, `AirQualityPage`, `NowcastPage`, `ExposurePage`) are lazy-loaded via `React.lazy()`.
