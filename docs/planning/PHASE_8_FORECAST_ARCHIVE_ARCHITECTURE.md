# Phase 8 — Forecast Archive Architecture

## Dual-Provider Design (NOAA GFS + ECMWF IFS)
- **Primary Provider:** NOAA GFS 0.25° (`noaa-gfs-0p25`), regional NOMADS India subsetting (`6N–38N, 65E–101E`), pure-Python GRIB2 Template 5.0 + PDT 4.0/4.8 decoding, `00z` primary verification cycle policy.
- **Secondary Provider:** ECMWF IFS 0.25° Open Data (`ecmwf-ifs-0p25`, `CC-BY-4.0`), live AWS S3 `.index` discovery with explicit `ECCODES_BINARY_DECODE_UNAVAILABLE` gating on hosts without native `eccodes`.
- **Temporal Separation:** `init_time_utc`, `valid_time_utc`, `valid_interval_start_utc`/`end_utc`, observation `reporting_interval`, and `ingested_at_utc` are stored as separate fields.
