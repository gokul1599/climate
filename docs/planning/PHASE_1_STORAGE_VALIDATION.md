# MONSOONVERSE — PHASE 1 STORAGE & DATABASE VALIDATION REPORT

**Validation Date:** 2026-11-28  
**Benchmark Script:** [scripts/validate_storage_phase1.py](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/scripts/validate_storage_phase1.py)  
**Environment:** Live Neon PostgreSQL (`-pooler` endpoint in `.env`) + Local Filesystem `LocalArtifactObjectStore` (`MONSOONVERSE_S3_BUCKET` unset).

---

## 1. Neon PostgreSQL & PgBouncer Connection Pool Validation

| Check / Parameter | Observed Result | Notes |
|---|---|---|
| **PostgreSQL Engine** | `PostgreSQL 18.7 (3190d2f)` (Linux aarch64) | Verified live connection via `psycopg_pool` |
| **Neon External Pooler Detection** | `is_neon_pooler_url()` = `true` | `-pooler` hostname detected automatically |
| **Client Pool Sizing (`db.py`)** | `min_size=0`, `max_size=4`, `prepare_threshold=None` | Avoids nested pool saturation & PgBouncer prepared-statement errors |
| **Live Pool Telemetry (`/api/system-status`)** | `pooled=true`, `pool_size=3`, `pool_available=1`, `requests_waiting=0` | Initialized in FastAPI `lifespan` and closed cleanly on shutdown |
| **`simulation_runs` Schema Verification** | `16` columns (`owner_id` default `'legacy-public'`, `visibility` default `'public'`) | `7` legacy rows preserved intact (`simulation_run_count=7`) |
| **Additional Phase 1 Tables** | `auth_audit_logs`, `provider_registry` present | Schema migration `001` verified live & rollback `001_down` tested |
| **PostgreSQL RLS Policies (`simulation_runs`)** | `rowsecurity=true`; 4 policies (`select`, `insert`, `update`, `delete`) | `FORCE ROW LEVEL SECURITY` added to migration/schema; live `neondb_owner` role carries `rolbypassrls=true` (see Security Report §2) |
| **PostGIS Catalog Availability** | `postgis` version `3.6.4` in `pg_available_extensions`; currently **disabled** (`installed_version = null`) | Ready to enable via `CREATE EXTENSION IF NOT EXISTS postgis` for Phase 4 basins & spatial joins without cluster upgrade |

---

## 2. Latency & Tensor Storage Split Benchmark

Measured directly by executing `scripts/validate_storage_phase1.py` against live Neon and a clean temporary directory:

| Workload | Medium | Payload Size / Scope | Measured Time |
|---|---|---|---|
| **Metadata Read** (`SELECT COUNT(*) FROM simulation_runs`) | Live Neon `-pooler` (`psycopg_pool`) | `7` summary rows | **`61.58 ms`** |
| **Transactional Metadata Write + Rollback** (`CREATE TEMP TABLE ... ON COMMIT DROP`, `INSERT`, `ROLLBACK`) | Live Neon `-pooler` | `1` metadata row (zero persistent mutation) | **`172.37 ms`** |
| **Rollout Float32 Tensor Write (`put_bytes` + SHA-256)** | `LocalArtifactObjectStore` | `(10, 6, 32, 36)` = **`276,480 bytes`** (`69,120` flattened values) | **`3.916 ms`** |
| **Rollout Float32 Tensor Read (`get_bytes` + SHA-256 check)** | `LocalArtifactObjectStore` | **`276,480 bytes`** | **`1.796 ms`** |
| **Live S3 / Cloudflare R2 Upload** | External S3/R2 | Blocked (`MONSOONVERSE_S3_BUCKET` not set) | **Not benchmarked live** (`s3_live_benchmark_blocked: true`) |

---

## 3. Architectural Confirmation of Storage Split (ADR-002)

1. **Relational Metadata in Neon PostgreSQL:** Stores run metadata (`simulation_runs`), regional JSON summaries, user ownership (`owner_id`, `visibility`), provider registry (`provider_registry`), audit logs (`auth_audit_logs`), and future PostGIS spatial extents (`PostGIS 3.6.4` verified available).
2. **Gridded Multi-Dimensional Tensors in Object Storage (`backend/storage.py`):** Storing 10-day × 6-channel × 32 × 36 rollouts (`276,480 bytes` per scenario) or higher-resolution NWP/Zarr grids as binary objects avoids exploding Neon storage with **`69,120+` relational rows per simulation**. `LocalArtifactObjectStore` validates path safety and SHA-256 integrity locally while isolating future `S3`/`R2` adapters behind `ObjectStorageBackend`.
