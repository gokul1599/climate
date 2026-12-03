# STAGE 1.3 TEST AND REGRESSION REPORT

## Backend Suite (`pytest tests -v --tb=short`)
- **Result:** `101 passed in 53.78s` (exit code `0`, `0` failed, `0` skipped)
- Includes `tests/test_stage1_1_closeout.py` (`5/5`), `tests/test_stage1_2_closeout.py` (`3/3`), and `tests/test_stage1_3_closeout.py` (`1/1`).

## Frontend Build & Vitest Suite
- **TypeScript + Vite Production Build (`npm run build`):** `PASS` (`2627 modules transformed`, `built in 19.47s`, exit code `0`)
- **Vitest Suite (`npx vitest run --reporter=basic`):** `15` test files passed, `69` tests passed (`Duration 24.19s`, exit code `0`)

## Project Validators
- **`python -m monsoon_r1.repo_scan .`:** `PASS` (exit code `0`)
- **`python -m monsoon_r1.schema_validator http://127.0.0.1:8000`:** `RESULT: all checks passed` (`health: OK`, 6 checks `OK`, exit code `0`)

## Final Status
- **Gates G12 & G13:** `PASS`
