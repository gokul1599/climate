# Phase 6 — Data Quality & Provenance Report

## 1. Fill Value & Unit Normalization
- `parse_nasa_power_daily_payload()` detects NASA POWER fill values (`<= -900.0`, e.g., `-999.0`), converts them to `value=None`, and assigns `QualityFlag.MISSING` rather than interpolating or dropping dates.
- `ALLSKY_SFC_SW_DWN` (MJ/m²/day) is converted to `W/m2` (`* 11.574074`) with explicit unit metadata.

## 2. Provenance Integrity
Every persisted ingestion job and series record attaches `ProvenanceMeta`:
- `temporal_class = "reanalysis"`
- `spatial_resolution = "0.5 x 0.625 deg (MERRA-2)"`
- `limitations = "Reanalysis product (0.5x0.625 deg); NOT a direct ground station observation."`
- UTC-normalized `reference_time_utc`, `valid_from_utc`, `valid_to_utc`, and `ingested_at_utc`.
