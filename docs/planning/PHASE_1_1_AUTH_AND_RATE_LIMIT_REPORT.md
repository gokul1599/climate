# MONSOONVERSE — PHASE 1.1 AUTHENTICATION & RATE-LIMITING REPORT

**Verification Date:** 2026-11-28  
**Reviewed Modules:** [backend/auth.py](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/auth.py), [backend/rate_limit.py](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/rate_limit.py), [backend/api.py](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/api.py)  

---

## 1. OIDC / JWT Security Audit ([backend/auth.py](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/auth.py))

### Security Properties Verified in Code & Tests
- **Explicit Asymmetric Algorithms:** Defaults to `RS256,ES256`; any config containing `HS*` or `none` fails closed with HTTP `503 Unsafe asymmetric OIDC algorithm configuration`.
- **Mandatory Claims & Checks:** Enforces `require: ["sub", "iss", "aud", "exp"]`, `verify_signature=True`, `verify_iss=True`, `verify_aud=True`, `verify_exp=True`, `verify_nbf=True` (`leeway=30s`), and rejects missing/whitespace/`>128`-char `sub`.
- **JWKS Rotation & Key Error Classification:** `PyJWKClient` caches keys (`lifespan=300`, `timeout=5`). `PyJWKClientConnectionError` maps to HTTP `503` (upstream key outage); unknown `kid` (`PyJWKClientError`) maps to HTTP `401` (`Unknown or invalid signing key`).
- **Server-Controlled RBAC Mapping:** Ignores arbitrary `X-Role` headers or request body roles (`_extract_roles_from_claims` intersects JWT claim roles exclusively with server-defined `ROLE_PERMISSIONS`: `viewer`, `researcher`, `admin`).
- **Fail-Closed Production Writes:** In `MONSOONVERSE_ENV=production` or `MONSOONVERSE_AUTH_REQUIRED=true` or when `OIDC_ISSUER` is configured, unauthenticated calls to `POST /api/simulations`, `PATCH /api/simulations/{run_id}`, and `DELETE /api/simulations/{run_id}` return `401`. Local development (`anonymous-local`) remains preserved when `MONSOONVERSE_ENV=development`.

### Test Matrix Verification (`test_oidc_full_attack_and_rotation_matrix` + `test_phase1_stabilization.py`)

| Attack / Edge Case | Observed Result | Evidence Status |
|---|---|---|
| Valid signed `RS256` token + key rotation (`kid-1` -> `kid-2`) | Accepted cleanly (`200`/principal resolved) | `VERIFIED LOCALLY ONLY` *(mock JWKS + generated RSA pairs)* |
| Expired `exp` token (`-5 min`) | Rejected (`HTTP 401`) | `VERIFIED LOCALLY ONLY` |
| Future `nbf` token (`+5 min`) | Rejected (`HTTP 401`) | `VERIFIED LOCALLY ONLY` |
| Wrong `iss` claim | Rejected (`HTTP 401`) | `VERIFIED LOCALLY ONLY` |
| Wrong `aud` claim | Rejected (`HTTP 401`) | `VERIFIED LOCALLY ONLY` |
| Invalid signature (mismatched private key) | Rejected (`HTTP 401`) | `VERIFIED LOCALLY ONLY` |
| Symmetric `HS256` token & unsigned `alg=none` token | Rejected (`HTTP 401`; `OIDC_ALGORITHMS=HS256` config -> `503`) | `VERIFIED LOCALLY ONLY` |
| Unknown signing key ID (`kid="unknown-kid"`) | Rejected (`HTTP 401`) | `VERIFIED LOCALLY ONLY` |
| JWKS network connection outage | Fails closed (`HTTP 503`) | `VERIFIED LOCALLY ONLY` |
| Missing or blank `sub` claim | Rejected (`HTTP 401`) | `VERIFIED LOCALLY ONLY` |
| Unrecognized token role (`superadmin_forged`) + forged `X-Role: admin` | Ignored; `principal.is_admin == False` | `VERIFIED LOCALLY ONLY` |
| Malformed non-JWT bearer string | Rejected (`HTTP 401`) | `VERIFIED LOCALLY ONLY` |
| **Live External OIDC Staging IdP (`OIDC_ISSUER` live HTTP)** | Not executed | **`BLOCKED BY CREDENTIALS OR INFRASTRUCTURE`** *(no IdP configured in `.env`)* |

---

## 2. Production Rate-Limiting Audit ([backend/rate_limit.py](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/rate_limit.py))

### Policy Changes Enforced in Phase 1.1
- **Sensitive & Expensive Endpoints (`simulate`, `write`) in `production`:** When `REDIS_URL` is unconfigured, times out, or raises a connection error, `RateLimiter` **no longer silently continues per-process**. It fails closed with **HTTP `503`** (`detail: "Request throttling safeguard temporarily unavailable; please retry shortly"`, `Retry-After: 30`), revealing **zero** internal Redis or infrastructure strings. (Single-replica operators can override only intentionally via `MONSOONVERSE_RATE_LIMIT_PROD_ALLOW_LOCAL=true`.)
- **Read-Only Endpoints (`read`) During Redis Outage in `production`:** Applies a stricter per-process fallback (`25%` of configured limit, i.e., `max(1, limit // 4)`). **Explicit Multi-Instance Limitation:** Across `N` independent API replicas during a Redis outage, effective aggregate read throughput rises up to `N * (limit // 4)` req/min rather than global atomic accuracy.
- **Response Header Hygiene:** Removed `X-RateLimit-Backend` from HTTP responses so external callers cannot fingerprint Redis vs degraded local state; preserves `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`, and `Retry-After` on `429`/`503`.

### Rate-Limit Test Coverage

| Scenario Tested | Observed Behavior | Evidence Status |
|---|---|---|
| Healthy Redis pipeline (`FakePipe`) | Atomic counter increments cleanly; emits `X-RateLimit-*` without backend disclosure | `VERIFIED LOCALLY ONLY` *(mocked Redis pipeline)* |
| Redis `TimeoutError` in `production` | `simulate`/`write` raise `503` (detail free of `"redis"`); `read` caps at `limit // 4` | `VERIFIED LOCALLY ONLY` |
| Redis `ConnectionError` in `production` | `simulate`/`write` fail closed `503`; `read` caps at `limit // 4` | `VERIFIED LOCALLY ONLY` |
| Rate-limit exhaustion | Returns `HTTP 429` + `Retry-After` >= 1s | `VERIFIED LOCALLY ONLY` |
| Concurrent burst (`5` threads on cap `3`) | Exactly `3` allow (`200`) and `2` reject (`429`) atomically | `VERIFIED LOCALLY ONLY` |
| Principal isolation (`alice` vs `bob` vs `reader-a`) | Exhausted principal never blocks independent principal | `VERIFIED LOCALLY ONLY` |
| Tier differentiation (`simulate`, `write`, `read`) | Independent counters & policy limits per tier | `VERIFIED LOCALLY ONLY` |
| **Live External Redis Integration** | Not executed | **`BLOCKED BY CREDENTIALS OR INFRASTRUCTURE`** *(`REDIS_URL` unset in `.env`)* |
