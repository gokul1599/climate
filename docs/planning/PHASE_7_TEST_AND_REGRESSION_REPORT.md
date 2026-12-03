# Phase 7 — Test & Regression Report

## 1. Backend Test Suite (`pytest`)
- **Full suite (`pytest tests -v --tb=short`):** `83 passed in 61.71s` (exit code `0`) across all 14 backend test modules (Phases 1–7).
- **Phase 7 suite (`tests/test_phase7_observations_verification.py`):** `4 passed in 13.14s`, verifying IMD NetCDF/GRD parsing & leap-year/QC, NOAA GHCN-Daily CSV parsing, point-to-point & grid-to-grid verification pathways, temporal leakage guard, conditional calibration deferral, and all Phase 7 ASGI routes.

## 2. Frontend Build & Unit Tests (`tsc`, `vite`, `vitest`)
- **Build (`npm run build` / `tsc && vite build`):** `✓ built in 34.64s` (exit code `0`).
- **Vitest (`npx vitest run`):** `14` test files passed, `67` tests passed (exit code `0`), including [phase7ObservationsVerification.test.tsx](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/dashboard/src/__tests__/phase7ObservationsVerification.test.tsx).

## 3. Repository & Schema Validators
- `python -m monsoon_r1.repo_scan .` and `python -m monsoon_r1.schema_validator http://127.0.0.1:8000`: `RESULT: all checks passed` (`0.17s`–`0.34s`).

## 4. Browser End-to-End QA (11 Pages, `http://127.0.0.1:5173/`)
- Verified **Historical Data**, **Forecast Trust Center**, **Earth Twin 2D**, **Weather Intelligence**, **Monsoon Intelligence**, **Hydrology & Water**, **Agriculture & Irrigation**, **Ocean & Coastal**, **Air Quality**, **Nowcasting**, and **Impact & Exposure** — all loaded cleanly with zero console errors, zero React duplicate-key warnings, and zero failed HTTP requests (`>= 400`).

## 5. Frozen Model SHA-256 Verification
- `artifacts/local_resnet_v4/model.pt`: `5773532ACA4B9D59F335AA6E547F3F19BA6FF685EA028AC27F7E6D4D3EDFA6F4`
- `artifacts/local_resnet_v3/model.pt`: `9BE5FF49724110B3BE1483EAA130A6155DDA30A96432F98BFBE1F917F62A0C3E`
- `artifacts/model.pt`: `1EBA8C5C2F09AA83F98B071872296EAE94C83BF255C48216874DB00EEAF1B208`
