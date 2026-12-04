# Phase 8 — ECMWF IFS Integration Report

## Live Discovery & Capability Gate Evidence
Executed `POST /api/forecast-archive/ingest` (`{"provider_id":"ecmwf-open-data"}`):
- **Job ID:** `fcst-job-ecmwf-ifs-20261127-18z-aabe6b`
- **Cycle Discovered:** `2026-11-27T18:00:00Z` (`43` surface `.index` parameters available on AWS S3 `ecmwf-forecasts`, `CC-BY-4.0`)
- **Status:** `PARTIAL` (`error_category: ECCODES_BINARY_DECODE_UNAVAILABLE`, `points_persisted: 0`) because native `eccodes` C library is not installed on the Windows host to decode GRIB2 Template 5.42 (CCSDS/AEC). Zero forecast values were fabricated.
- **Note on `data.ecmwf.int`:** Direct HTTPS probe returned `CERTIFICATE_VERIFY_FAILED`; AWS S3 `ecmwf-forecasts` `.index` discovery succeeded over verified TLS.
