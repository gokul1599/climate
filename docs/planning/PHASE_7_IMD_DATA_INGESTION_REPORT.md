# Phase 7 — IMD & Observation Data Ingestion Report

## 1. IMD 0.25° × 0.25° Gridded Rainfall Adapter
[imd_observation_adapter.py](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/providers/imd_observation_adapter.py) implements:
- **NetCDF (`parse_imd_netcdf_file`)** via `xarray`/`h5netcdf` and **Binary GRD (`parse_imd_grd_bytes`)** via `numpy` `<f4`.
- **Grid & Leap-Year Validation:** Enforces `129` latitudes (`6.5N..38.5N`), `135` longitudes (`66.5E..100.0E`), and `365`/`366` days per year.
- **Object-Store Persistence:** Stores raw gridded binaries/NetCDF in `LocalArtifactObjectStore` (`observations/imd/rainfall_0p25/{year}.{ext}`) and metadata/QC summaries in Neon `observation_gridded_artifacts`.
- **Live Portal Status:** `imdpune.gov.in` failed TLS chain verification (`CERTIFICATE_VERIFY_FAILED`); SSL verification is never bypassed. Official locally staged files can be ingested directly.

## 2. Live NOAA GHCN-Daily India Station Ingestion
Executed live `POST /api/observations/ghcn/ingest` for `bengaluru` (`IN009010100`, WMO `43295`, `12.967N, 77.583E`, elevation `921.0 m`, `2026-10-01` to `2026-11-18`):
- **Rows Parsed & Persisted:** `145` (`weather_observations`, `TemporalClass.OBSERVATION`), including `45` `t2m_max` records.
- **Unit & Time Preservation:** Native `tenths_of_degC` / `tenths_of_mm` preserved in `original_value` / `original_unit`; `08:30 IST` synoptic day mapped to `03:00 UTC`.
