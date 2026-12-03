# Phase 8 — Performance Report

- **NOMADS Spatial Subsetting:** India bounding box (`6N–38N, 65E–101E`) downloads ~250–350 KB per lead step instead of 500+ MB global GRIB2 files; 4-step cycle archival + Neon persistence completed cleanly.
- **Schema Validator (`http://127.0.0.1:8000`):** `health: OK`, all 6 simulation checks `0.36s`–`1.64s` (`RESULT: all checks passed`).
- **Frontend Production Build (`tsc && vite build`):** `✓ built in 31.95s` with `ForecastTrustCenterPage` chunk `21.60 kB` (`5.48 kB` gzip).
