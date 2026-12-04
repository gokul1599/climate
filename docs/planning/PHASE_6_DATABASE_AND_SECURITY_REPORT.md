# Phase 6 — Database & Security Report

## 1. Migration 007 & Least-Privilege Role Isolation
- [007_phase6_data_foundation_ingestion_verification.sql](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/db/migrations/007_phase6_data_foundation_ingestion_verification.sql) was applied via Neon owner `DATABASE_URL` and granted cleanly to `monsoonverse_app`.
- Runtime queries use `DATABASE_APP_URL` (`monsoonverse_app`), preserving least-privilege isolation and Phase 1.1 RLS tests (`test_live_neon_monsoonverse_app_rls_isolation` passing).

## 2. Credential & Input Safety
- `CDSAPI_KEY` is never logged, returned in API responses, or stored in DB/object-store artifacts.
- `HistoricalIngestRequest` validates `provider_id` against an explicit regex allowlist (`nasa-power|copernicus-cds-era5|copernicus-cds-era5-land`), bounds `location_key` length (`1..64`), and enforces `<= 366` days per job.
- `LocalArtifactObjectStore` enforces path-traversal guards and SHA-256 verification.
