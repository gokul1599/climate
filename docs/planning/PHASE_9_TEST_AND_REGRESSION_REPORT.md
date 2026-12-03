# Phase 9 — Test & Regression Report

## 1. Backend Test Suite (`pytest`)
- **Full suite (`pytest tests -v --tb=short`):** `89 passed in 46.43s` (exit code `0`) across all 16 backend test modules (Phases 1–9), including [test_phase9_linux_worker.py](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/tests/test_phase9_linux_worker.py).

## 2. Frontend Build & Unit Tests (`tsc`, `vite`, `vitest`)
- **Build (`npm run build` / `tsc && vite build`):** `✓ built in 16.69s` (exit code `0`).
- **Vitest (`npx vitest run`):** `15` test files passed, `68` tests passed (exit code `0`).

## 3. Repository & Schema Validators
- `python -m monsoon_r1.repo_scan .` and `python -m monsoon_r1.schema_validator http://127.0.0.1:8000`: `RESULT: all checks passed` (`0.08s`–`0.15s`, exit code `0`).

## 4. Linux Worker & ecCodes 2.45.0 Verification (WSL2 Ubuntu)
- `python3 -m backend.worker_cli --health`: `{"status": "ok", "eccodes": {"available": true, "python_eccodes_version": "2.45.0", "c_library_version": "2.45.0"}}`
- `python3 -m backend.worker_cli --once --worker-id wsl-linux-worker-1`: `COMPLETED` NOAA GFS (`4/4` leads, `256` points), `101` Bengaluru GHCN rows refreshed, `0` rows available for 5 other stations in `2026-10-15..2026-11-29`.
- Native `ecCodes 2.45.0` GFS decode (`12` messages) and Template 5.42 `grid_ccsds` encode+decode (`496` points) passed inside WSL2 Ubuntu.

## 5. Browser QA (`http://127.0.0.1:5173/` — Forecast Trust Center)
- Verified `wsl-linux-worker-1 (IDLE) • ecCodes: YES` on `Linux 6.18.33.2-microsoft-standard-WSL2`, `local_artifact_object_store (DEV_LOCAL_ONLY)` warning, `145` observation revision records, honest `WAITING_FOR_OBSERVATIONS` / `INSUFFICIENT_DATA`, zero console errors, zero React warnings, and zero failed HTTP requests.

## 6. Frozen Model SHA-256 Verification
- `artifacts/local_resnet_v4/model.pt`: `5773532ACA4B9D59F335AA6E547F3F19BA6FF685EA028AC27F7E6D4D3EDFA6F4`
- `artifacts/local_resnet_v3/model.pt`: `9BE5FF49724110B3BE1483EAA130A6155DDA30A96432F98BFBE1F917F62A0C3E`
- `artifacts/model.pt`: `1EBA8C5C2F09AA83F98B071872296EAE94C83BF255C48216874DB00EEAF1B208`
