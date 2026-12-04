# Phase 6 — Performance Report

## 1. API & Simulation Latency
Verified via `python -m monsoon_r1.schema_validator http://127.0.0.1:8000` after Phase 6 integration:
- `health`: `OK`
- `[JSON lists (canonical)] no perturbation`: `0.25s`
- `[JSON lists (canonical)] warm_ocean`: `0.25s`
- `[JSON lists (canonical)] zeros`: `0.25s`
- `[base64 (also tolerated)] no perturbation`: `0.22s`
- `[base64 (also tolerated)] warm_ocean`: `0.14s`
- `[base64 (also tolerated)] zeros`: `0.15s`

## 2. Frontend Build & Chunking
- `tsc && vite build` completed in `31.14s` with `HistoricalDataPage` code-split into its own lazy chunk (`dist/assets/HistoricalDataPage-CUZr6F3s.js`, `12.56 kB` / `3.82 kB` gzip).
