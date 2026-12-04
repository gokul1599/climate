# PHASE 4 — SECURITY & PRIVACY REPORT

**Date:** 2026-11-29

- **Authentication Gate:** `/api/agriculture/farm-profiles` (`GET`, `POST`, `DELETE`) requires `resolve_principal(request, require_auth=True)` — unauthenticated requests return `401`.
- **PostgreSQL RLS:** `farmer_farm_profiles` enables `ROW LEVEL SECURITY` with policy `farmer_profiles_owner_isolation` (`owner_user_id = current_setting('app.current_user_id', true)`), preventing cross-tenant reads/writes.
- **Explicit Consent:** `FarmProfileCreate` rejects `consent_given=False` (`ValidationError`).
- **Data Minimization:** No private farm boundaries or user IDs are exposed in public endpoints or URLs; safe deletion is supported via `DELETE /api/agriculture/farm-profiles/{profile_id}`.
