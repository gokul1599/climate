# Stage 1 — Forecast Matching & Verification Report

- **Pipeline Demonstrated:** `match_forecast_and_observation_records()` enforces `00z` primary-cycle independence, `SOURCE_INTERVAL_UNVERIFIED` rejection, `PARTIAL_DAY_ACCUMULATION` rejection, and `PROVISIONAL_VERIFICATION` / `VERIFIED` state transitions (`test_end_to_end_matching_accepts_verified_interval_and_rejects_unverified` verified).
- **Live Overlap:** `0 / 20` matched pairs (`WAITING_FOR_OBSERVATIONS` / `SOURCE_INTERVAL_UNVERIFIED`) because Bengaluru carries `SFLAG='2'` and `2026-11-28..29` forecasts post-date `2026-11-18`. Calibration remains `DEFERRED`.
