# MONSOONVERSE — PHASE 1.1 SECURITY CLOSURE REPORT

**Closure Verification Date:** 2026-11-28  
**Branch:** `feature/conversational-location-explorer` (HEAD `5e3bcae`)  
**Scope:** Independent code, runtime, database, OIDC, rate-limiter, storage, component-removal, and supply-chain security closure verification.  

**Evidence Taxonomy Used Across This Report:**  
`VERIFIED` | `VERIFIED LOCALLY ONLY` | `IMPLEMENTED BUT NOT INTEGRATION-TESTED` | `BLOCKED BY CREDENTIALS OR INFRASTRUCTURE` | `NOT IMPLEMENTED` | `FAILED`

---

## 1. Critical & High Remediations Applied in Phase 1.1

During Phase 1.1 independent review of the Phase 1 changes, four concrete security and infrastructure gaps were identified and closed:

1. **PostgreSQL Owner / `BYPASSRLS` Runtime Privilege Leak (FIXED -> `VERIFIED` on live Neon `neondb`):**
   - *Finding:* Live Neon inspection showed `neondb_owner` held `rolbypassrls = true`, membership in `neon_superuser`, and table ownership on `simulation_runs`, bypassing PostgreSQL RLS at the database layer. Additionally, `backend/db.py` previously had no runtime/admin URL separation and executed `ensure_schema()` DDL on runtime calls.
   - *Remediation:* Created [db/migrations/002_phase1_1_app_role_grants.sql](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/db/migrations/002_phase1_1_app_role_grants.sql) + [db/migrations/002_phase1_1_app_role_grants_down.sql](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/db/migrations/002_phase1_1_app_role_grants_down.sql) and [scripts/provision_app_role.py](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/scripts/provision_app_role.py). Provisioned **`monsoonverse_app`** (`rolsuper=false`, `rolbypassrls=false`, `rolcreaterole=false`, `rolcreatedb=false`, non-owner of tables) with least-privilege DML/sequence grants only (`DATABASE_APP_URL` stored strictly in gitignored `.env`, never printed). Updated [backend/db.py](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/db.py) so production refuses to fall back to `DATABASE_URL` / owner credentials and never issues DDL from runtime CRUD paths.

2. **Private-Record `app.rls_bypass` Escalation in Mutation Pre-Checks (FIXED -> `VERIFIED`):**
   - *Finding:* `patch_simulation()` and `remove_simulation()` in [backend/api.py](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/api.py) previously called `get_simulation_run(run_id, ..., is_admin=True)`, temporarily enabling `app.rls_bypass='on'` on non-admin user requests and returning `403` vs `404` differently across private IDs.
   - *Remediation:* Switched both handlers to `is_admin=principal.is_admin`. Non-admins never set `app.rls_bypass='on'`; private cross-tenant runs return `404` cleanly (eliminating IDOR private-ID enumeration), while attempts on foreign `visibility='public'` runs are stopped with `403` by `ensure_simulation_owner()`.

3. **Production Rate Limiter Soft Fallback & Header Info Disclosure (FIXED -> `VERIFIED LOCALLY ONLY` with mocked Redis):**
   - *Finding:* When Redis failed or was unconfigured in `MONSOONVERSE_ENV=production`, `backend/rate_limit.py` allowed up to `50%` of limit per worker on sensitive `simulate`/`write` routes (allowing `N * limit // 2` across `N` replicas) and exposed `X-RateLimit-Backend`.
   - *Remediation:* Hardened [backend/rate_limit.py](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/rate_limit.py) to **fail closed (`503` + `Retry-After`)** on `simulate` and `write` routes in `production` whenever distributed Redis is unavailable/timed out (with sanitized detail text revealing zero internal Redis names), removed `X-RateLimit-Backend` response header, and constrained read-only `read` tier fallback to `25%` (`limit // 4`) per process.

4. **OIDC `nbf`, JWKS Key Rotation & Outage Classification (FIXED -> `VERIFIED LOCALLY ONLY` with mock JWKS):**
   - *Remediation:* Updated [backend/auth.py](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/auth.py) to enforce `"verify_nbf": True`, set `lifespan=300` on `PyJWKClient`, classify `PyJWKClientConnectionError` cleanly as HTTP `503`, and reject unknown `kid` / `alg=none` / missing-`sub` / `HS256` tokens cleanly as HTTP `401`.

---

## 2. Security Control Verification Matrix

| Control Area | Target / Mechanism | Status | Evidence & File Paths |
|---|---|---|---|
| **SQL Injection** | Parameterized `%s` queries across all `backend/db.py` CRUD paths | `VERIFIED` | [backend/db.py](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/db.py) |
| **PostgreSQL Tenant RLS (Live DB)** | Non-owner `NOBYPASSRLS` role `monsoonverse_app`, `FORCE ROW LEVEL SECURITY`, `NULLIF` guards | `VERIFIED` | [test_phase1_1_closure.py](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/tests/test_phase1_1_closure.py), `/api/system-status` |
| **Broken Object-Level Auth / IDOR** | `ensure_simulation_owner` + `owner_id` WHERE + Postgres RLS on `SELECT`/`UPDATE`/`DELETE` | `VERIFIED` | `test_cross_user_mutation_blocked_and_admin_allowed`, `test_live_neon_monsoonverse_app_rls_isolation` |
| **Authentication / JWT Validation** | PyJWT `RS256`/`ES256`, `iss`/`aud`/`exp`/`nbf`/`sub`, unknown `kid`, `alg=none` blocked | `VERIFIED LOCALLY ONLY` | [backend/auth.py](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/auth.py) (mocked JWKS/RSA; no live OIDC IdP in `.env`) |
| **Production OIDC Provider Integration** | Real `OIDC_ISSUER` / `OIDC_AUDIENCE` / remote JWKS endpoint | `BLOCKED BY CREDENTIALS OR INFRASTRUCTURE` | No OIDC IdP credentials configured |
| **Rate Limiting (Mocked Redis & Outage)** | Redis pipeline + fail-closed `503` on `simulate`/`write` + `25%` cap on `read` | `VERIFIED LOCALLY ONLY` | [backend/rate_limit.py](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/rate_limit.py), `test_rate_limiter_redis_healthy_timeout_and_concurrency` |
| **Live Redis Service Integration** | Real `REDIS_URL` managed instance | `BLOCKED BY CREDENTIALS OR INFRASTRUCTURE` | `REDIS_URL` unset in `.env` |
| **Object Storage Key/Type/Size Safety** | `validate_object_key`, `validate_object_payload`, atomic `.part.tmp` cleanup, `head`/`delete` | `VERIFIED LOCALLY ONLY` | [backend/storage.py](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/storage.py), `test_object_store_lifecycle_and_validation` |
| **Live S3 / R2 Bucket Verification** | Private bucket upload/checksum/delete over S3/R2 SDK | `BLOCKED BY CREDENTIALS OR INFRASTRUCTURE` | `MONSOONVERSE_S3_BUCKET` and S3 credentials unset |
| **Input & Payload Bounds (`/simulate`)** | `20 MB` body cap, `MAX_STEPS=14`, finite float / negative-`tp` validation | `VERIFIED` | `tests/test_release_reliability.py`, `tests/test_regression_fixes.py` |
| **Secret Management** | `.gitignore` excludes `.env`; zero passwords in SQL migrations or printed logs | `VERIFIED` | [.gitignore](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/.gitignore), [002_phase1_1_app_role_grants.sql](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/db/migrations/002_phase1_1_app_role_grants.sql) |
| **Frontend Supply Chain** | `npm audit --omit=dev` after `three`/`@types/three` removal | `VERIFIED` | `found 0 vulnerabilities` |
| **Container Build (`Dockerfile`)** | Host `docker build` / non-root `appuser` check | `BLOCKED BY CREDENTIALS OR INFRASTRUCTURE` | `docker` CLI unavailable on Windows host |
| **Edge HTTP Security Headers (`CSP`/`HSTS`)** | Reverse-proxy / Vercel edge headers & middleware | `NOT IMPLEMENTED` | Deferred to staging deployment gateway / Phase 8 |
