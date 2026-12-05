# MONSOONVERSE — STAGE 1 VERIFICATION EVIDENCE

## 1. Live Linux (`WSL2`) Worker & Real-Provider Runs
- **Environment**: WSL2 Ubuntu (`ecCodes 2.50.0` Python & C library), `python -m backend.worker_cli --health` → `rc=0`.
- **NOAA GFS (`noaa-gfs`)**: `COMPLETED` in `43.73s`, cycle `2026-12-05T00:00:00+00:00`; Neon DB `forecast_point_series` (`3,176` rows, `10` cycles); Neon S3 `forecasts/noaa-gfs/20261205/00z/f027.grib2` (`336,626` bytes, SHA-256 `c0e77e3d874c55d6...`).
- **ECMWF IFS (`ecmwf-ifs`)**: `COMPLETED` in `114.96s`, cycle `2026-12-04T12:00:00+00:00`; Neon DB `forecast_point_series` (`1,776` rows, `8` cycles); Neon S3 `forecasts/ecmwf-ifs/20261204/12z/f027.grib2` (`3,049,495` bytes, SHA-256 `67fff8ed3d863b1a...`).
- **NOAA GHCN (`noaa-ncei-ghcn`)**: `COMPLETED` in `37.87s`; Neon DB `weather_observations` (`noaa-ncei`: `408` rows; `noaa-awc-metar`: `2,666` rows; `wmo-synop-ogimet`: `64` rows); Neon S3 `observations/ghcn/IN024141500_2026-10-21_2026-12-05.csv` (`3,014,352` bytes, SHA-256 `760d96fd6ede6b94...`).
- **Neon S3 Inventory**: `195` total keys listed.

## 2. Reproducibility & Automated Test Suites
- **Reproducible Verification**: 2 consecutive executions of `get_forecast_archive_overview()` and `compute_extended_verification_summary()` returned `deterministic_identical: True`.
- **Backend (`~/.venv_wsl_test/bin/pytest -q`)**: **`175 passed in 120.88s (0:02:00)`** (`0` failed, `0` skipped — includes `tests/test_stage1_completion_recovery.py`).
- **Frontend (`tsc && npm run build && npx vitest run`)**: `tsc` & Vite build (`33.79s`), **`15` files / `69` tests passed (`38.23s`)**.

## 3. GitHub Actions Scheduled & Manual Workflow Evidence
- **Scheduled Run (`47474636623`)**: `https://github.com/gokul1599/climate/actions/runs/47474636623` (`event: schedule`, `createdAt: 2026-12-05T03:41:26Z`, `conclusion: failure`). Confirmed `schedule` (`23 4,10,16,22 * * *` UTC) is enabled and triggers automatically on `main`; failed at `worker_cli --health` due to `ModuleNotFoundError: No module named 'eccodes'`.
- **Workflow Fix Applied Locally**: Updated [`.github/workflows/monsoonverse-forecast-ingestion.yml`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/.github/workflows/monsoonverse-forecast-ingestion.yml) to install CPU-only `torch` and Python `eccodes` (`11 passed in 13.16s` on workflow/recovery tests).
- **Manual `workflow_dispatch`**: Not attempted because `gh secret list -R gokul1599/climate` confirmed `0/6` required secrets are configured.
