# Phase 8 — Test & Regression Report

## 1. Backend Test Suite (`pytest`)
- **Full suite (`pytest tests -v --tb=short`):** `86 passed in 76.69s` (exit code `0`) across all 15 backend test modules (Phases 1–8), including [test_phase8_forecast_archive.py](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/tests/test_phase8_forecast_archive.py).

## 2. Frontend Build & Unit Tests (`tsc`, `vite`, `vitest`)
- **Build (`npm run build` / `tsc && vite build`):** `✓ built in 31.95s` (exit code `0`).
- **Vitest (`npx vitest run`):** `15` test files passed, `68` tests passed (exit code `0`), including [phase8ForecastArchive.test.tsx](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/dashboard/src/__tests__/phase8ForecastArchive.test.tsx).

## 3. Repository & Schema Validators
- `python -m monsoon_r1.repo_scan .` and `python -m monsoon_r1.schema_validator http://127.0.0.1:8000`: `RESULT: all checks passed` (`0.36s`–`1.64s`).

## 4. Browser End-to-End QA (`http://127.0.0.1:5173/`)
- **Forecast Trust Center:** Verified `Phase 8 Operational Forecast Archive & Automated Verification`, `noaa-gfs-0p25` & `ecmwf-ifs-0p25` cards (`WAITING_FOR_OBSERVATIONS`, `0 / 20` matched, zero fabricated scores), and all 8 archived GFS variable rows (`msl: 32`, `rh: 32`, `t2m: 32`, `t2m_max: 24`, `t2m_min: 24`, `tp: 24`, `u10: 32`, `v10: 32`).
- **Historical Data & Earth Twin 2D:** Verified clean rendering with zero console errors, zero React duplicate-key warnings, and zero failed HTTP requests.

## 5. Frozen Model SHA-256 Verification
- `artifacts/local_resnet_v4/model.pt`: `5773532ACA4B9D59F335AA6E547F3F19BA6FF685EA028AC27F7E6D4D3EDFA6F4`
- `artifacts/local_resnet_v3/model.pt`: `9BE5FF49724110B3BE1483EAA130A6155DDA30A96432F98BFBE1F917F62A0C3E`
- `artifacts/model.pt`: `1EBA8C5C2F09AA83F98B071872296EAE94C83BF255C48216874DB00EEAF1B208`
