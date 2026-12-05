# STAGE 2 SCIENTIFIC VALIDATION EVIDENCE

## 1. Backend Stage 2 Scientific & API Tests (`tests/test_stage2_research_completion.py`)
Executed in WSL2 (`~/.venv_wsl_test/bin/python -m pytest tests/test_stage2_research_completion.py -q`):
- **Result:** **`7 passed in 143.22s`** (0 failed, 0 skipped)
- Includes `test_stage2_scientific_edge_cases_and_independent_references` (`scipy.stats.theilslopes` & `kendalltau` cross-checks, empty/single/constant series, and analytical Brier Score `0.0` / BSS `1.0`).

## 2. Full Repository Suite (WSL2 with `.env` vs Offline-Safe CI)
- **WSL2 full `pytest tests -q --ignore=tests/test_local_resnet_v3.py --ignore=tests/test_perturbations.py --ignore=tests/test_validity.py`:** `170 passed, 6 failed` (all 6 failures strictly caused by Neon PostgreSQL quota exhaustion / Neon S3 `SlowDown` block on `.env`: `test_live_neon_monsoonverse_app_rls_isolation`, `test_worker_lock_storage_durability_and_dockerfile`, `test_phase9_operations_health_endpoint`, `test_worker_lock_recovery_after_expired_ttl`, `test_operational_health_reports_host_not_provisioned`, `test_operational_health_and_six_pop_deficits`).
- Verified:
  1. `S2-01`: `K -> degC`, `m -> mm`, `km/h -> m/s` unit normalization, exact `(location, valid_time, accumulation_hours)` alignment, missing-model handling, signed & absolute disagreement.
  2. `S2-02`: 50-member zero-inflated precipitation exceedance (`>= 15.6 mm` = `0.2`), measurable rain (`> 0.1 mm` = `0.4`), `RAW_ENSEMBLE_FREQUENCY_UNVERIFIED` guard.
  3. `S2-03`: Exact analytical CRPS (`[2.0]` vs `5.0` -> `3.0`; `[0.0, 2.0]` vs `1.0` -> `0.5`), Brier/BSS/10-bin reliability/rank histogram, `DEFERRED` gate below 30 cycles/120 pairs, strict `test_start >= train_end` temporal holdout reducing MAE out-of-sample, separated uncertainty decomposition.
  4. `S2-05`: Monotonic `+0.5°C/decade` synthetic series recovered via Theil-Sen (`0.5000`) & Mann-Kendall (`significant_at_alpha: True`) + Hamed-Rao adjustment; ETCCDI `TXx`, `TNn`, `SU35`, `TR20`, `Rx1day`, `Rx5day`, `R10mm`, `R20mm`, `CDD`, `CWD` with missing-day spell breaks.
  5. `S2-06`: CMIP6 SI unit conversions (`298.15 K -> 25.0°C`, `1e-4 kg m-2 s-1 -> 8.64 mm/day`), `360_day` calendar, India subset planner, multi-model `ssp245` anomaly (`+1.75°C`), offline ESGF fallback.
  6. FastAPI route registration in `serve.py` and offline handler execution across all 12 Stage 2 endpoints.

## 2. Frontend TypeScript, Unit Tests & Production Build
- `npm test -- --run` (Vitest): **`15 passed (15)` test files, `69 passed (69)` tests**.
- `npm run build` (`tsc && vite build`): **PASSED** (`2627 modules transformed`, built in `1m`).
