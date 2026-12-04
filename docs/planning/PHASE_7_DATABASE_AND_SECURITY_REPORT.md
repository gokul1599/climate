# Phase 7 — Database & Security Report

## 1. Migration 008 & Least-Privilege Isolation
- [008_phase7_observation_and_verification.sql](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/db/migrations/008_phase7_observation_and_verification.sql) applied via Neon owner `DATABASE_URL` and granted cleanly to `monsoonverse_app`.
- Reuses `weather_observations` (from Migration 002/003) and `verification_pair_audit` (from Migration 007) without duplication.
- Phase 1.1 RLS isolation (`test_live_neon_monsoonverse_app_rls_isolation`) remains passing.

## 2. TLS & Licensing Integrity
- `probe_imd_netcdf_portal()` never disables TLS certificate verification; it honestly reports `CERTIFICATE_VERIFY_FAILED` (`TLS_OR_PORTAL_GATED`) for `imdpune.gov.in`.
- `observation_dataset_catalogue` explicitly records `redistribution_permitted=False` for IMD datasets (`IMD-Research-NonCommercial`, `IMD-DSP-Restricted`) vs `True` for NOAA GHCN-Daily (`US-Gov-Public-Domain`).
