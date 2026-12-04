# MONSOONVERSE — PHASE 1 SECURITY REPORT

**Assessment Date:** 2026-11-28  
**Branch:** `feature/conversational-location-explorer`  
**Reviewer Scope:** Authentication, RBAC, Ownership & PostgreSQL RLS, Rate Limiting, Input/Path Validation, CORS, CI Permissions, Supply Chain, and Untrusted Data Boundaries.  

---

## 1. Security Improvements Implemented

### A. OIDC / JWT Verification & Fail-Closed Production Guard ([backend/auth.py](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/auth.py))
- Verifies Bearer JWTs via `PyJWT` + `cryptography` using `OIDC_JWKS_URL` or `OIDC_PUBLIC_KEY_PEM`.
- Strictly enforces asymmetric algorithms (`RS256`, `ES256`), actively rejecting `HS*` and `none`.
- Requires non-empty `sub`, valid signature, matching `iss`, matching `aud`, and non-expired `exp`.
- Maps roles (`viewer`, `researcher`, `admin`) strictly from verified JWT claim paths (`OIDC_ROLES_CLAIM`), **ignoring client-supplied `X-Role` headers or JSON fields**.
- Fails closed with HTTP `401` (missing/invalid credentials) or `503` (misconfigured key source) when `MONSOONVERSE_ENV=production`, `MONSOONVERSE_AUTH_REQUIRED=true`, or `OIDC_ISSUER` is configured.
- Preserves explicit offline/local development ergonomics (`anonymous-local`) only when auth is not enabled.

### B. Ownership Enforcement & Migration Rollback ([backend/api.py](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/api.py), [backend/db.py](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/db.py), [db/migrations/](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/db/migrations/001_phase1_security_rls.sql))
- All simulation write endpoints (`POST /api/simulations`, `PATCH /api/simulations/{run_id}`, `DELETE /api/simulations/{run_id}`) require `simulation:create` or `simulation:write_own` RBAC permission and enforce `ensure_simulation_owner()` (allowing only record owner or `admin`).
- Authenticated user runs default to `visibility='private'` and cannot be read or modified across tenants (`403` on mutation, omitted/`404` on non-public reads).
- Added UP (`001_phase1_security_rls.sql`) and clean DOWN (`001_phase1_security_rls_down.sql`) migrations, verified safe on live Neon (`7` existing legacy rows preserved under `owner_id='legacy-public'`, `visibility='public'`).
- Parameterized `%s` SQL queries remain universal; `set_config('app.current_user_id', ..., true)` sets transaction-local RLS variables and `_CompatConn.clear_rls_context()` runs `rollback()` before releasing pooled connections.

### C. Distributed & Degraded Rate Limiting ([backend/rate_limit.py](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/rate_limit.py))
- Enforces configurable per-minute tiers (`simulate: 20/min`, `write: 30/min`, `read: 120/min`) keyed by verified `principal.user_id` or client IP (`request.client.host`).
- Uses atomic Redis `INCR` + `EXPIRE` pipelining when `REDIS_URL` is configured.
- **Fail-safe outage behavior:** On Redis failure or absence in `production`, never fails open; activates bounded per-process `local-degraded` limiting at strictly half cap (`limit // 2`), emitting HTTP `429` with `Retry-After` and `X-RateLimit-Backend: local-degraded`.

### D. Object-Key Traversal Guard & Runtime Isolation
- `LocalArtifactObjectStore._resolve_safe()` normalizes slashes, rejects `..` segments and empty keys, and verifies resolved `Path` remains under `self.root_dir`.
- Provider reference modules live under `backend/providers/` unimported by `backend/api.py`, preventing external network/weather imports on the `/simulate` critical path (`monsoon_r1.repo_scan` passed exit `0`).
- `dashboard/` contains zero secrets (`npm audit --omit=dev`: `0` vulnerabilities); FastAPI CORS specifies explicit methods/headers (`allow_credentials=False`).

---

## 2. Live Neon Role & RLS Verification Finding (Important Operational Control)

During live Neon verification (`PostgreSQL 18.7`):
- `simulation_runs` has `rowsecurity = true` (`ENABLE ROW LEVEL SECURITY`), updated to include `FORCE ROW LEVEL SECURITY` in `db/schema.sql` and `001_phase1_security_rls.sql`, and all 4 policies (`select`, `insert`, `update`, `delete`) are present.
- **Finding:** Querying `pg_roles` on Neon revealed the active connection role (`neondb_owner`) is the table owner **and carries PostgreSQL `rolbypassrls = true`**. In PostgreSQL, any role with `BYPASSRLS` bypasses RLS policies at the database engine level regardless of `FORCE ROW LEVEL SECURITY`.
- **Current Mitigation:** Application-layer ownership checks (`ensure_simulation_owner`) and parameterized `WHERE (visibility = 'public' OR owner_id = %s)` predicates in `backend/db.py` enforce tenant isolation immediately even over `neondb_owner`.
- **Production Production Hardening Action (Pending Ops/Staging):** Provision a dedicated least-privilege application role (e.g., `monsoonverse_app` with `NOBYPASSRLS` and narrow `SELECT/INSERT/UPDATE/DELETE` grants) for `DATABASE_URL` in staging/production so PostgreSQL enforces RLS defense-in-depth independently of application code.

---

## 3. Residual Security Risks & Deferred Controls

| Finding | Severity | Current Mitigation / Status | Planned Resolution |
|---|---|---|---|
| Neon `DATABASE_URL` connects as `neondb_owner` (`rolbypassrls=true`) | Medium | Application `ensure_simulation_owner` + SQL `WHERE` filters active; `FORCE ROW LEVEL SECURITY` added to migration | Create `monsoonverse_app` (`NOBYPASSRLS`) role before production launch |
| `REDIS_URL` absent in local `.env` | Medium | `RateLimiter` enforces `local-degraded` (`50%` cap in production) per instance | Provision managed Upstash/Redis before multi-worker horizontal scaling |
| HTTP Security Headers (`CSP`, `HSTS`, `X-Content-Type-Options`) | Low | CORS restricted (`allow_credentials=False`, no cookies/credentials) | Add reverse-proxy / Vercel edge headers + FastAPI header middleware in staging deploy |
| Multi-instance rate-limit trust on `X-Forwarded-For` | Low | Limiter currently keys by `principal.user_id` or `request.client.host` (avoids naive `X-Forwarded-For` spoofing) | Configure trusted proxy middleware once deployed behind Vercel/Render edge |
| No persistent audit-log writer wired into write endpoints yet | Low | `auth_audit_logs` table created in schema + migration | Wire structured append writes from `api.py` mutation handlers in Phase 2/7 |
