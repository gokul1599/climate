# PHASE 5 — TEST & REGRESSION REPORT

**Date:** 2026-11-29

- **Backend Pytest (`pytest tests -v`):** **74 / 74 PASSED** (`56.38s`), including `tests/test_phase5_earth_twin.py` covering CPCB AQI breakpoints/completeness, CMEMS ocean parsing, OpenAQ outlier flagging, FIRMS deduplication, and all 6 Phase 5 ASGI routes.
- **Frontend Build & Vitest (`tsc && vite build` + `npx vitest run`):** `tsc && vite build` exited `0` (`29.13s`); **12 / 12 test files, 65 / 65 tests PASSED** (`27.53s`), including `dashboard/src/__tests__/phase5EarthTwin.test.tsx`.
- **Frozen Model Checkpoints:** `local_resnet_v4`, `local_resnet_v3`, and `artifacts/model.pt` SHA-256 hashes verified unchanged.
