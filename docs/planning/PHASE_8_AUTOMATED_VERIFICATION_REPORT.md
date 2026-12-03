# Phase 8 — Automated Verification Report

## Trust States & Live Results
- Implemented Phase 8 trust states: `COLLECTING_FORECASTS`, `WAITING_FOR_OBSERVATIONS`, `INSUFFICIENT_DATA`, `PROVISIONAL_VERIFICATION`, `VERIFIED`, `SUPERSEDED`, `INVALID_MATCHES`.
- **Live Bengaluru (`IN009010100`) Verification State:**
  - Archived GFS points (`2026-11-29 00z`, leads `0, 6, 12, 24h`): `256` total points across 8 stations (`32` points per station).
  - Persisted GHCN-Daily Bengaluru observations (`2026-10-01`..`2026-11-18`): `145` total rows (`45` `t2m_max`).
  - **Overlapping Matched Pairs:** `0 / 20` (`INSUFFICIENT_DATA` for `noaa-gfs-0p25`, `COLLECTING_FORECASTS` for `ecmwf-ifs-0p25`) because GFS archival began `2026-11-29` while GHCN-Daily `IN009010100` latest record is `2026-11-18`. Zero scores were fabricated; calibration remains `DEFERRED`.
