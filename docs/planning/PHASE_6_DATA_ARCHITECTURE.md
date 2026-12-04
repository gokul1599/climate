# Phase 6 — Data Architecture Report

## 1. Canonical Provenance & Temporal Class Separation
Phase 6 extends [contracts.py](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/contracts.py) (`ProvenanceMeta`, `QualityFlag`, `TemporalClass`) without duplicating provenance schemas:
- `TemporalClass.REANALYSIS` is strictly enforced on all NASA POWER and Copernicus CDS ERA5/ERA5-Land series.
- `TemporalClass.OBSERVATION` is strictly enforced as the only valid ground truth in `evaluate_forecast_pairs()`.
- `TemporalClass.HISTORICAL_REPLAY` remains isolated to neural surrogate historical replay.

## 2. Storage Architecture
- **Neon PostgreSQL (PostGIS-ready):** Stores structured metadata (`climate_provider_registry`), job state (`historical_ingestion_jobs`), normalized daily climate time-series (`historical_climate_series`), and verification audit rows (`verification_pair_audit`).
- **Object Store (`LocalArtifactObjectStore`):** Stores raw JSON ingestion payloads with SHA-256 integrity digests (e.g., `local://historical/nasa-power/mumbai/2026-11-01_2026-11-15.json`).

## 3. Route Isolation
All Phase 6 APIs live in [phase6_routes.py](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/phase6_routes.py) and are mounted via `register_phase6_routes(app)` in [serve.py](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/serve.py), leaving `backend/api.py` and `/simulate` completely untouched.
