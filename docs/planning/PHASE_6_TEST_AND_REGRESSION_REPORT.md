# Phase 6 — Test & Regression Report

## 1. Backend Test Suite (`pytest`)
- **Full suite (`pytest tests -v --tb=short`):** `79 passed in 52.30s` (exit code `0`) covering Phases 1–6.
- **Post-final-edit Phase 6 suite (`pytest tests/test_phase6_data_foundation.py -v`):** `5 passed in 10.45s` (exit code `0`), verifying:
  - `test_central_provider_registry_covers_all_12_providers_and_auth_states`
  - `test_nasa_power_parser_handles_missing_fill_and_sw_down_unit_conversion`
  - `test_cds_era5_ingestion_enforces_credentials_gate`
  - `test_verification_engine_rejects_reanalysis_and_enforces_sample_and_distance_gates`
  - `test_phase6_asgi_endpoints`

## 2. Frontend Build & Unit Tests (`tsc`, `vite`, `vitest`)
- **Build (`npm run build` / `tsc && vite build`):** `✓ built in 31.14s` (exit code `0`).
- **Vitest (`npx vitest run`):** `13` test files passed, `66` tests passed (exit code `0`), including `src/__tests__/phase6DataFoundation.test.tsx`.

## 3. Repository & Schema Validators
- `python -m monsoon_r1.repo_scan .` and `python -m monsoon_r1.schema_validator http://127.0.0.1:8000`: `RESULT: all checks passed` (exit code `0`).

## 4. Browser End-to-End QA (`http://127.0.0.1:5173/`)
- **Historical Data Explorer:** Verified `REANALYSIS` badge, `15 points • Missing: 0` Recharts time-series for Mumbai (`t2m`), live persisted job `hist-nasa-power-mumbai-5603d5a6` (`COMPLETED`, `105` records), 12-provider Central Registry (`nasa-power` `HEALTHY`, `copernicus-cds-era5` `ACCESS_REQUIRES_CREDENTIALS`), and zero console/React errors.
- **Forecast Trust Center:** Verified `INSUFFICIENT_VERIFICATION_DATA` (`Matched Pairs 0 / 20 required`) with zero fabricated verification metrics.
- **Frozen Model SHA-256 Verification:** All 3 frozen checkpoints (`local_resnet_v4/model.pt`, `local_resnet_v3/model.pt`, `model.pt`) remain byte-identical.
