# Phase 9 — Automated Verification Report

- **Scientific Safeguards:** `match_forecast_and_observation_records()` enforces `00z` primary-cycle independence, rejects `SOURCE_INTERVAL_UNVERIFIED` (`SFLAG='2'`), `PARTIAL_DAY_ACCUMULATION` (`MFLAG in ('A','B','C','E','F')`), `MULTI_DAY_ACCUMULATION`, and `UNKNOWN_REPORTING_INTERVAL`.
- **Current Verification State:** `SOURCE_INTERVAL_UNVERIFIED` / `INSUFFICIENT_DATA` (`0 / 20` matched pairs) because Bengaluru `SFLAG='2'` records require SSOD v2 cutoff verification and GFS archival started `2026-11-29`. Calibration remains `DEFERRED`.
