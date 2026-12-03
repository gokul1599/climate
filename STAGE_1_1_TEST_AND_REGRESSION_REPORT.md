# STAGE 1.1 TEST AND REGRESSION REPORT

## 1. Backend Test Suite (`pytest tests -v --tb=short`)
- **Result:** `97 passed in 63.22s (0:01:03)` (`0` failed, `0` skipped)
- **Stage 1.1 New Tests (`tests/test_stage1_1_closeout.py` — 5/5 passed):**
  1. `test_parse_awc_metar_json_normalizes_india_stations`
  2. `test_match_instant_synop_records_enforces_independence_and_reaches_provisional`
  3. `test_match_instant_synop_rejects_unverified_ghcn_interval`
  4. `test_verify_object_store_integrity_detects_valid_and_corrupted`
  5. `test_scheduler_skips_when_lock_held`

## 2. Frontend Build & Unit Tests
- **TypeScript + Vite Production Build (`npm run build`):** `PASS` (`2627 modules transformed`, `built in 23.39s`)
- **Vitest Suite (`npx vitest run`):** `15` test files passed, `68` tests passed (`Duration 36.44s`, `0` failed)

## 3. Repository & Serving Schema Validators
- **`python -m monsoon_r1.repo_scan .`:** `PASS`
- **`python -m monsoon_r1.schema_validator http://127.0.0.1:8000`:** `RESULT: all checks passed` (`health: OK`, 6 perturbation/encoding checks `OK`)

## 4. Frozen Model SHA-256 Integrity Check
All 3 frozen model checkpoints verified unchanged:
- `artifacts/local_resnet_v4/model.pt`: `5773532ACA4B9D59F335AA6E547F3F19BA6FF685EA028AC27F7E6D4D3EDFA6F4`
- `artifacts/local_resnet_v3/model.pt`: `9BE5FF49724110B3BE1483EAA130A6155DDA30A96432F98BFBE1F917F62A0C3E`
- `artifacts/model.pt`: `1EBA8C5C2F09AA83F98B071872296EAE94C83BF255C48216874DB00EEAF1B208`

## 5. Browser QA (`http://127.0.0.1:5173/`, subagent `bb02d541-6402-4473-9e45-1f0b69df693a`)
- **Overview Page:** `PASS` (0 console errors, 0 HTTP 4xx/500 responses).
- **Forecast Trust Center:**
  - **Phase 8 Forecast Archive & Model Comparison:** `PASS` (live `t2m` METAR matched counts `5/20` GFS & `3/20` ECMWF for default city, plus 14 archived station-point rows).
  - **Phase 9 Linux Worker Operations, Storage & Observation Maturity:** `PASS` (`wsl-linux-worker-1 (IDLE) • ecCodes: YES`, `Linux 6.18.33.2-microsoft-standard-WSL2`, `DEV_LOCAL_ONLY`, `145 revision records`, `20` active segments).
  - **Pre-existing Phase 2 Multi-Model Comparison Table Note:** `Min`/`Mean`/`Max` cells render blank (`" degC"`) when summary stats are absent.
- **Historical Data:** `PASS` (0 console errors, 0 HTTP 4xx/500 responses, 12 providers, 4 datasets + 8 GHCN stations).
