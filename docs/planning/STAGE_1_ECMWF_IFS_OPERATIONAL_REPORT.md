# Stage 1 — ECMWF IFS Operational Report

- **Mirror Resilience Decision:** AWS S3 (`ecmwf-forecasts.s3.eu-central-1.amazonaws.com`) returned `HTTP 503` and Azure returned `HTTP 409`; Google Cloud Storage (`https://storage.googleapis.com/ecmwf-open-data`) was evaluated and verified `HTTP 200`.
- **Live Decoded & Persisted Run (WSL2 Linux `ecCodes 2.45.0`):**
  - **Job ID:** `fcst-job-ecmwf-ifs-20261128-12z-ae5a0a` (`COMPLETED`, `4/4` steps: `0, 6, 12, 24h`)
  - **Cycle:** `2026-11-28T12:00:00+00:00` (`CC-BY-4.0`)
  - **Points Persisted:** `192` (`10u`, `10v`, `2d`, `2t`, `msl`, `tp` across 8 Indian WMO/GSN stations)
  - **GRIB2 SHA-256 (f024):** `628cf18dd26b0f16bc780e6fa84b11e1fa4c9d333db223f4e5ec25422fbe84be`
