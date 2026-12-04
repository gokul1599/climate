# PHASE 4 — TEST & REGRESSION REPORT

**Date:** 2026-11-29

- **Backend Pytest (`pytest tests -v`):** **71 / 71 PASSED** (`54.88s`), including `tests/test_phase4_hydro_soil_agri.py` covering CWC stage/discharge/reservoir separation, ERA5-Land vs SMAP quality flags, IMD Agromet verbatim preservation, `CROP_STAGE_UNKNOWN`, FAO-56 Penman-Monteith & Hargreaves $ET_0$, USDA SCS effective rainfall, farm consent validation, and `401` auth guard.
- **Frontend Build & Vitest (`tsc && vite build` + `npx vitest run`):** `tsc && vite build` exited `0` (`25.97s`); **11 / 11 test files, 63 / 63 tests PASSED** (`28.06s`), including `dashboard/src/__tests__/phase4HydroSoilAgri.test.tsx`.
- **Frozen Model Checkpoints:** `local_resnet_v4`, `local_resnet_v3`, and `artifacts/model.pt` SHA-256 hashes verified unchanged.
