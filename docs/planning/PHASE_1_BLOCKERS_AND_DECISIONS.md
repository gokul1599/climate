# MONSOONVERSE — PHASE 1 BLOCKERS, RISKS & ARCHITECTURAL DECISIONS

**Report Date:** 2026-11-28  
**Branch:** `feature/conversational-location-explorer`  

---

## 1. Key Engineering Decisions Made During Phase 1

1. **Direct Test-Call Backwards Compatibility on FastAPI Handlers (`backend/api.py`):**
   - *Decision:* Keep optional `request: Request = None` / `response: Response = None` defaults on `/api/simulations` (`GET`, `GET /{run_id}`, `DELETE /{run_id}`), gating unauthenticated `None`-request calls via `if is_auth_required(): raise HTTPException(401)`.
   - *Rationale:* Preserves existing Phase 0/R1 unit tests (`tests/test_release_reliability.py`, `tests/test_regression_fixes.py`, `tests/test_db.py`) that invoke controller functions directly without Starlette DI while maintaining strict fail-closed auth under HTTP production configuration.
2. **PgBouncer-Aware Bounded `psycopg_pool` Sizing (`backend/db.py`):**
   - *Decision:* Auto-detect `-pooler` / `pgbouncer=true` URLs and restrict local client pool to `min_size=0, max_size=4, prepare_threshold=None`, executing transaction-local `set_config(..., true)` + `rollback()` before pool return.
   - *Rationale:* Prevents dual-pooling exhaustion and prepared-statement collisions against Neon's managed PgBouncer transaction pooler.
3. **Bounded AnyIO Threadpool vs Immediate Celery/Redis Worker Split (`backend/inference_runtime.py`):**
   - *Decision:* Offload synchronous `LocalResNet-v4` inference (~50 ms core) into a bounded `anyio.to_thread.run_sync` semaphore (`max_concurrent=4`) in Phase 1, rather than requiring Redis + worker containers to start `/simulate`.
   - *Rationale:* Keeps local/offline single-container judge compatibility intact while eliminating asyncio event-loop blocking. Explicit escalation criteria (`>4 req/s` sustained or `>2s` jobs) trigger external ARQ/Celery workers in Phase 2/5.
4. **Preserve DataMeet `CC BY 4.0` Geometry While Eliminating Monolithic JS Bundle:**
   - *Decision:* Do not simplify or degrade `dashboard/src/data/indiaStatesTopo.json`; instead remove unused `three`/`@types/three` and 5 orphaned components, add `React.lazy` route splitting across 8 pages + `ExportDialog` + dynamic `import('jspdf')`, and split `india-cartography` (`757.92 kB` raw / `190.37 kB` gzip) cleanly.
   - *Rationale:* Shrinks initial JS entry bundle by **93.0%** (`2,043.14 kB` -> `142.92 kB`) without sacrificing India state/UT territorial precision.
5. **Unimported `backend/providers/` Package Isolation:**
   - *Decision:* Keep `backend/providers/` unimported by `backend/api.py` in Phase 1.
   - *Rationale:* Guarantees `monsoon_r1.repo_scan` static checks never flag external provider URLs/metadata inside `/simulate`'s transitive import graph.

---

## 2. Explicit Phase 1 External & Operational Blockers

| Blocker | Impact | Current Phase 1 Status | Action Needed to Unblock (Ops / User Decision) |
|---|---|---|---|
| **Neon connection uses `neondb_owner` (`rolbypassrls = true`)** | PostgreSQL engine skips RLS policies for roles carrying `BYPASSRLS` | Application-layer ownership checks (`ensure_simulation_owner`) & `WHERE` clauses active; `FORCE ROW LEVEL SECURITY` added to migration | Provision a dedicated non-`BYPASSRLS`, non-owner Postgres role (e.g. `monsoonverse_app`) and update production `DATABASE_URL` |
| **No `MONSOONVERSE_S3_BUCKET` / R2 credentials configured** | Cannot measure live remote S3/R2 upload latency or store real Zarr/COG rasters remotely | Abstract `ObjectStorageBackend` & `LocalArtifactObjectStore` implemented + benchmarked (`3.916 ms` put / `1.796 ms` get for 276 KB rollout) | Provision Cloudflare R2 or AWS S3 bucket and add bucket/endpoint credentials in staging |
| **No `REDIS_URL` provisioned** | Distributed cross-replica rate limiting falls back to per-process `local-degraded` (`50%` cap in prod) | Redis atomic counter pipeline + automatic degraded fallback verified via unit tests | Provision managed Redis (e.g. Upstash) for multi-instance API deployments |
| **No OIDC Identity Provider (`OIDC_ISSUER` / `OIDC_AUDIENCE`) provisioned** | Auth operates in `anonymous-local` non-prod mode locally; `production` fails closed (`401`/`503`) | Strict RS256/ES256 PyJWT verification + JWKS client tested against generated RSA keypairs | Select OIDC provider (Clerk, Auth0, Supabase Auth, or institutional IdP) and set `OIDC_*` env vars |
| **`docker` CLI absent on Windows host** | Cannot build/verify updated `Dockerfile` locally | `Dockerfile` updated for `psycopg-pool`, `PyJWT`, `redis`, `pydantic`; validated by inspection | Build image on Linux CI / Docker-enabled workstation |
| **Upstream External Provider Portal Accounts Pending** | Live IMD/CMEMS/CDSE/FIRMS/OpenAQ polling intentionally deferred to Phase 2+ | Reference mockable adapters (`IMDPointObservationAdapter`, `ECMWFOpenForecastAdapter`) validated offline | Confirm IMD API registration & commercial policy decisions (Open-Meteo commercial vs self-hosted) before Phase 2 |

---

## 3. Readiness Handoff for Phase 2 (Subject to User Approval)

Phase 1 exit criteria are met:
- Canonical `TemporalClass` & UTC `ProvenanceMeta` contracts synced across Python, JSON Schema, and TypeScript (`4` backend contract tests + `2` frontend contract tests passing).
- FastAPI inference unblocked via bounded threadpool (`InferenceRuntime`), DB access pooled cleanly (`psycopg_pool` with `-pooler` detection), auth/RBAC/rate-limiter tested fail-closed.
- Bundle shrunk (`2,043.14 kB` -> `142.92 kB` initial JS), `0` npm prod vulnerabilities, `43/43` backend tests + `45/45` frontend tests + `monsoon_r1.repo_scan` + `monsoon_r1.schema_validator` passing after final edit.

**Recommended Next Step:** Review the 5 Phase 1 reports, commit staged Phase 1 + `feature/conversational-location-explorer` changes when ready, provision staging secrets (non-`BYPASSRLS` Neon role, Redis, S3/R2, OIDC), and authorize **Phase 2 — Operational Weather & Forecast Trust Center MVP**.
