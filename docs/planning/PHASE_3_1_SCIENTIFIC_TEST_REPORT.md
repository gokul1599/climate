# PHASE 3.1 — SCIENTIFIC TEST REPORT

**Date:** 2026-11-28

## Executed Checks
- **Backend Pytest (`pytest tests -v`):** **67 / 67 PASSED** (`44.28s`), including analytical IVT integral (`305.91 kg m^-1 s^-1`), unweighted `SELECTED_CITY_SAMPLE_MEAN`, Rajeevan (2010) July–August gate & strict `> +1.0` boundary, IMD 24h rainfall boundaries (`64.4/64.5/115.5/115.6/204.4/204.5`), coastal heatwave/cold-wave, Cold Day / Severe Cold Day, and SPI constant/zero-variance guards.
- **Frontend Production Build (`tsc && vite build`) & Vitest (`npx vitest run`):** `tsc && vite build` exited `0` (`16.33s`); **10 / 10 test files, 60 / 60 tests PASSED** (`20.82s`).
- **Frozen Model Checkpoints:** All 3 SHA-256 hashes verified unchanged (`5773532ACA...`, `9BE5FF4972...`, `1EBA8C5C2F...`).
