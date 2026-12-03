# Phase 9 — Storage & Retention Report

- **Current Backend:** `LocalArtifactObjectStore` (`DEV_LOCAL_ONLY`, `durable_production_storage: false`) with SHA-256 integrity digests on all GRIB2 and GHCN CSV artifacts.
- **Durability Gate:** `get_storage_durability_status()` in [worker_scheduler.py](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/worker_scheduler.py) explicitly warns in the API & UI when `MONSOONVERSE_S3_BUCKET` is unset, preventing local-only storage from being misrepresented as production-durable.
- **Neon Hygiene:** Large GRIB2/CSV blobs are never stored in PostgreSQL relational columns.
