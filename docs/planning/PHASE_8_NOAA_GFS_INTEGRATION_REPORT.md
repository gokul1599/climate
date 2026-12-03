# Phase 8 — NOAA GFS Integration Report

## Live Retrieval & Decoding Evidence
Executed `POST /api/forecast-archive/ingest` (`{"provider_id":"noaa-gfs","lead_hours":[0,6,12,24]}`):
- **Job ID:** `fcst-job-gfs-20261129-00z-e891d5` (`status: COMPLETED`, `steps: 4 / 4`)
- **Cycle:** `2026-11-29 00z` (`0.25°` India subset)
- **Station Points Persisted:** `256` rows across 8 Indian WMO/GSN stations (`8` variables × `4` leads × `8` stations) in Neon `forecast_point_series`.
- **GRIB2 SHA-256 (f024):** `e823193894ea0faa6e2f05b165ba55844c1a5fd51cd15310c52209517f6581dd`
- **Spatial Extraction:** Bilinear interpolation (`bilinear_0p25_with_nearest_diag`) for continuous fields (`t2m`, `t2m_max`, `t2m_min`, `rh`, `u10`, `v10`, `msl`) and nearest-grid-cell (`nearest_grid_cell_precip`) for `APCP:surface` (`tp`), preserving `native_value`/`native_unit` (`K`, `Pa`, `kg/m2`).
