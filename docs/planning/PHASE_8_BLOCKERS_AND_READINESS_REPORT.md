# Phase 8 — Blockers & Readiness Report

## Operational Readiness
- **NOAA GFS 0.25° Archival:** **OPERATIONAL** (live GRIB2 retrieval, Template 5.0 + PDT 4.0/4.8 decode, 256 station points persisted in Neon).
- **GHCN-Daily Observation Harmonisation:** **OPERATIONAL** (`MFLAG`/`QFLAG`/`SFLAG`, `SYNOPTIC_24H_PERIOD` vs `LOCAL_STANDARD_DAY`, `PROVISIONAL`/`FINAL` maturity).
- **ECMWF IFS 0.25° Open Data:** **PARTIALLY OPERATIONAL** (live AWS S3 `.index` discovery operational; binary GRIB2 Template 5.42 decoding gated by missing native `eccodes` library on Windows host).

## Remaining Blockers
1. **Temporal Overlap Accumulation (Data):** GFS archival started `2026-11-29` while latest GHCN-Daily `IN009010100` record is `2026-11-18`; scheduled daily runs over 20–30 days are needed to accumulate `>= 20` overlapping matched pairs.
2. **Native `eccodes` on Windows:** Required for ECMWF IFS Template 5.42 CCSDS/AEC binary GRIB2 decoding (works in Linux worker containers).
3. **IMD TLS/Portal Access:** `imdpune.gov.in` TLS chain failure & `dsp.imdpune.gov.in` registration still gate official IMD gridded/station feeds.
