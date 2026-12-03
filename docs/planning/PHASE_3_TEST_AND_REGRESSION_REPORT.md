# PHASE 3 — TEST & REGRESSION REPORT

**Date:** 2026-11-28

## Test Suites Executed
- **Backend Pytest (`pytest tests -v`):** **65 / 65 PASSED** (including 10 new Phase 3 tests in `tests/test_phase3_monsoon_hazards.py` covering onset/withdrawal gates, `cos(lat)` area weighting, anomaly gates, Rajeevan active/break persistence, trapezoidal IVT, IMD 24h rainfall / heatwave / cold-wave / Gamma SPI, unified hazard deduplication/history/expiry, cyclone track ordering, and all 10 `/api/monsoon/*` + `/api/hazards/*` ASGI routes).
- **Frontend Production Build (`tsc && vite build`):** Pending final run check (`task-5096`).
- **Frontend Vitest (`npx vitest run`):** Includes new `dashboard/src/__tests__/phase3MonsoonHazards.test.tsx`.
- **Frozen Model Checkpoints:** `local_resnet_v4`, `local_resnet_v3`, and `artifacts/model.pt` SHA-256 hashes verified unchanged.
