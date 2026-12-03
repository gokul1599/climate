# ADR-002: Dual Storage Plane — Neon PostgreSQL (+ PostGIS) for Metadata/Vectors & Object Storage for Gridded Scientific Arrays

- **Status:** Proposed (Phase 1 Verification & Schema Migration)
- **Date:** 2026-11-28
- **Related Files:** `backend/db.py`, `db/schema.sql`, `artifacts/local_resnet_v4/`

## Context
The current `db/schema.sql` stores a single summary table `simulation_runs` in Neon PostgreSQL using JSONB for regional rollups, connecting via a fresh `_connect()` TLS session per API request. Expanding MonsoonVerse to store India admin boundaries, CWC/OpenAQ stations, hazard polygons, multi-decadal gridded NWP/ERA5/CMIP6 weather fields, and Sentinel EO rasters (`NDVI`, flood maps) would rapidly bloat relational storage, saturate network I/O, and drive high database compute costs if multidimensional tensors were stored directly as PostgreSQL rows.

## Decision
1. **Relational & Spatial Control Plane (Neon PostgreSQL + PostGIS):**
   - Retain Neon PostgreSQL for `simulation_runs` (preserved intact), auth/RBAC/API keys, provider/dataset provenance, alert subscriptions, warning polygons, station registries, partitioned `observations`, and verification metric tables.
   - Enable `CREATE EXTENSION IF NOT EXISTS postgis;` (confirmed supported on Neon) and replace per-request `_connect()` with bounded `psycopg_pool` connection pooling.
   - Verify Neon PostGIS spatial join & monthly partitioned `observations` latency under benchmark queries in Phase 1 before finalizing single-cluster vs dedicated analytical separation.
2. **Scientific Array & Artifact Store (S3-Compatible Object Storage):**
   - Store all gridded multi-dimensional arrays (`ECMWF`, `GFS`, `ERA5`, `ERA5-Land`, `CMIP6`), raw ingested GRIB2/NetCDF archives, Cloud-Optimized GeoTIFFs (`COG` for radar/NDVI/SoilGrids), `Zarr` cubes, `Parquet` extracts, and versioned ML checkpoints (`artifacts/`) in S3-compatible object storage, referenced from PostgreSQL `dataset_versions` / `forecast_layer_manifests` via immutable URIs and SHA-256 checksums.

## Alternatives Considered
- **All-in-Postgres Rasters/Rows:** Rejected due to explosive storage/compute bloat on hourly 0.1°–0.25° gridded tensors.
- **NoSQL-Only Store:** Rejected because spatial intersections (`PostGIS` GIST), ACID provenance lineage, and transactional alert deduplication benefit strongly from PostgreSQL.

## Consequences
- **Positive:** Cost-effective cloud-native tensor access (`Zarr`/`COG` range reads), spatial SQL accuracy, full compatibility with existing Neon infrastructure.
- **Negative / Risk:** Must guarantee atomic catalog registration (write/verify S3 object before committing manifest pointer in Postgres) and bucket lifecycle cleanup for ephemeral raw NWP runs.
