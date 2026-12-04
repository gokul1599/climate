# STAGE 1.2 TEST AND REGRESSION REPORT

## 1. Backend Test Suite (`pytest tests -v --tb=short`)
- **Result:** `100 passed in 53.77s` (`0` failed, `0` skipped)
- Includes `tests/test_stage1_1_closeout.py` (`5/5` passed) and `tests/test_stage1_2_closeout.py` (`3/3` passed).

## 2. Frontend Build & Vitest Suite
- **TypeScript + Vite Production Build (`npm run build`):** `PASS` (`2627 modules transformed`, `built in 18.13s`)
- **Vitest Suite (`npx vitest run`):** `15` test files passed, `69` tests passed (`Duration 24.69s`, `0` failed)

## 3. Validators & Frozen Model Integrity
- **`python -m monsoon_r1.repo_scan .`:** `PASS`
- **`python -m monsoon_r1.schema_validator http://127.0.0.1:8000`:** `RESULT: all checks passed` (`health: OK`, 6 checks `OK`)
- **Frozen Model SHA-256 Hashes (Unchanged):**
  - `artifacts/local_resnet_v4/model.pt`: `5773532ACA4B9D59F335AA6E547F3F19BA6FF685EA028AC27F7E6D4D3EDFA6F4`
  - `artifacts/local_resnet_v3/model.pt`: `9BE5FF49724110B3BE1483EAA130A6155DDA30A96432F98BFBE1F917F62A0C3E`
  - `artifacts/model.pt`: `1EBA8C5C2F09AA83F98B071872296EAE94C83BF255C48216874DB00EEAF1B208`

## 4. Browser QA (`http://127.0.0.1:5173/`, subagent `2d3dc391-e168-458a-8de6-40599fbc5131`)
- **Overview:** `PASS` (0 console errors, 0 HTTP 4xx/500s, Topbar pills hidden on Overview).
- **Forecast Trust Center:** `PASS` (all 15 Multi-Model Comparison rows populated with zero blank `" degC"` cells; Phase 8 & Phase 9 + capability matrix rendered cleanly; 0 console errors, 0 HTTP 4xx/500s).
