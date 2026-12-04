# MONSOONVERSE — PHASE 1.1 OBJECT STORAGE, DOCKER, CI & REMOVALS REPORT

**Verification Date:** 2026-11-28  
**Scope:** Object storage audit, live Neon benchmark via `monsoonverse_app`, Docker tooling check, CI workflow local validation, and forensics on Phase 1 removed components.

---

## 1. Object Storage Audit ([backend/storage.py](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/storage.py))

| Capability / Control | Implementation & Observed Behavior | Status |
|---|---|---|
| **Private Bucket Default / Public Access Block** | `get_storage_status()` enforces `"public_access_blocked_default": True` and hides raw bucket/key credentials (`"bucket_set"`, `"credentials_configured"`) | `VERIFIED LOCALLY ONLY` |
| **Object Key Path-Traversal Validation** | `validate_object_key()` restricts characters (`[A-Za-z0-9._-]+`), blocks `.`/`..`, caps length (`512`), verifies resolved `Path` stays within store root | `VERIFIED LOCALLY ONLY` |
| **Payload Size & MIME Validation** | `validate_object_payload()` rejects `0`-byte or `>128 MB` payloads and non-allowlisted MIME types (e.g., rejects `text/html`) | `VERIFIED LOCALLY ONLY` |
| **Upload, Read, Head, Delete & Partial-Write Cleanup** | Atomic `.part.tmp` upload unlinks in `finally:` on failure; `head()` verifies SHA-256 + byte size; `delete()` cleans test objects without touching siblings (`test_object_store_lifecycle_and_validation`) | `VERIFIED LOCALLY ONLY` |
| **276 KB Tensor Store Benchmark (`validate_storage_phase1.py`)** | `LocalArtifactObjectStore`: `10x6x32x36` float32 (`276,480 bytes`): `local_put_ms = 5.82 ms`, `local_get_ms = 1.43 ms` | `VERIFIED LOCALLY ONLY` |
| **Neon DB Benchmark Under `monsoonverse_app`** | `PostgreSQL 18.7`, `PostGIS 3.6.4` in catalog (not enabled), `metadata_read_ms = 41.31 ms`, `metadata_tx_write_rollback_ms = 194.72 ms` | **`VERIFIED`** *(live Neon)* |
| **Live S3 / Cloudflare R2 Staging Test** | Required env (`MONSOONVERSE_S3_BUCKET`, endpoint, access keys, `boto3` S3 adapter) absent | **`BLOCKED BY CREDENTIALS OR INFRASTRUCTURE`** |

*Note on Presigned URLs, Retry/Timeout & S3 Staging Requirements:* `get_storage_status()` defines `presigned_ttl_default_s = 300`, while concrete `boto3` S3/R2 upload/presign/abort-multipart implementation awaits staging bucket credentials (`MONSOONVERSE_S3_BUCKET`, `MONSOONVERSE_S3_ENDPOINT`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`) — currently `IMPLEMENTED BUT NOT INTEGRATION-TESTED` for remote S3.

---

## 2. Docker & GitHub Actions Verification

### Docker Container Status
- `Get-Command docker`: returned empty (`docker` binary unavailable on local Windows host).
- Inspection of [Dockerfile](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/Dockerfile): runs on `python:3.12-slim` as non-root `appuser`, installs CPU `torch>=2.6.0` + Phase 1 runtime dependencies (`psycopg-pool`, `PyJWT[crypto]`, `redis`, `pydantic`), excludes `.env`/`.nc` cleanly via `.gitignore`/explicit `COPY` paths.
- **Docker Build & Container Runtime Status:** **`BLOCKED BY CREDENTIALS OR INFRASTRUCTURE`** (awaiting Linux runner / Docker-enabled workstation).

### GitHub Actions CI Workflow ([.github/workflows/ci.yml](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/.github/workflows/ci.yml))
- Audited triggers (`push` on `main`/`release/**`/`feature/**`, `pull_request`), least-privilege `permissions: contents: read`, pinned action versions (`actions/checkout@v4`, `setup-python@v5`, `setup-node@v4`), CPU PyTorch + `requirements.txt`, zero secrets exposed, and **no deploy jobs**.
- Refined SQL validation step so active non-comment SQL assertions check `ENABLE ROW LEVEL SECURITY`, `FORCE ROW LEVEL SECURITY`, `monsoonverse_app`, `NOBYPASSRLS`, zero `PASSWORD` literals, and rollback files.
- **Local Equivalent Run Status:** **`VERIFIED LOCALLY ONLY`** (`compileall`, `xarray` import isolation, offline CI `pytest`, SQL assertions, SHA-256 checksums, `tsc`, `vitest`, `vite build`, `npm audit`). Remote GitHub Actions runner execution has **not** occurred (no push/PR permitted).

---

## 3. Audit of Phase 1 Removed Components (Section 7)

| Removed File / Symbol | Prior Content (Inspected in Git `HEAD` & Phase 0 Audit) | Functionality Replaced / Preserved By | Data / Capability Loss? | Decision |
|---|---|---|---|---|
| `dashboard/src/components/ImpactExplorer.tsx` | **1-line alias re-export:** `export { RegionalImpactTable as ImpactExplorer } from './RegionalImpactTable';` | `ImpactExplorerPage.tsx` directly imports `RegionalImpactTable.tsx` | **Zero loss** (`VERIFIED`) | Keep deleted |
| `dashboard/src/components/SavedSimulations.tsx` | **1-line alias re-export:** `export { SavedSimulationTable as SavedSimulations } from './SavedSimulationTable';` | `SavedSimulationsPage.tsx` directly imports `SavedSimulationTable.tsx` | **Zero loss** (`VERIFIED`) | Keep deleted |
| `dashboard/src/components/IndiaGridMap.tsx` | **1-line alias re-export:** `export { ForecastMap as IndiaGridMap } from './ForecastMap';` | All map pages directly use `ForecastMap.tsx` | **Zero loss** (`VERIFIED`) | Keep deleted |
| `dashboard/src/components/LivingMonsoonField3D.tsx` & `ForecastSceneHost.tsx` | Legacy untracked Three.js 3D terrain components previously disconnected during 2D refinement (`ForecastStudioPage` removed 3D mode) | 2D Lambert Conformal Conic SVG map in `ForecastMap.tsx` + `ScenarioComparison.tsx` (`ADR-003`) | **Zero active loss** (`VERIFIED`; aligned with 2D-first architecture) | Keep deleted; `three`/`@types/three` removed |
| `indiaGeo.ts` (`decimateRing`, `INDIA_3D_*`, `SRI_LANKA_3D_RINGS`) | Unused decimated ring exports solely for `LivingMonsoonField3D` | Unneeded in 2D `ForecastMap.tsx` | **Zero loss** (`VERIFIED`) | Keep removed |
