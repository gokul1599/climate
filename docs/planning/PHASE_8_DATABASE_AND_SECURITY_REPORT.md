# Phase 8 — Database & Security Report

- **Migration 009 ([009_phase8_forecast_archive_and_obs_harmonisation.sql](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/db/migrations/009_phase8_forecast_archive_and_obs_harmonisation.sql)):** Applied via owner `DATABASE_URL` and granted cleanly to `monsoonverse_app`.
- **Idempotency:** `forecast_point_series` enforces `UNIQUE (provider_id, model_id, init_time_utc, lead_hours, station_id, variable)` and `forecast_runs` enforces `UNIQUE (provider_id, model_id, init_time_utc)`.
- **Blob Isolation:** Raw GRIB2 binaries are stored in `LocalArtifactObjectStore` with SHA-256 digests (`e823193894ea0faa6e2f05b165ba55844c1a5fd51cd15310c52209517f6581dd`), never in relational columns.
