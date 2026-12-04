# STAGE 1.5 TEST AND REGRESSION REPORT (FINAL EXECUTION)

## Latest Passing Execution (After Final Code/Test Changes)
- **Backend (`pytest tests -v --tb=short`):** **`106 passed in 104.19s`** (exit code `0`, `0` failed, `0` skipped) — includes all 5 tests in [test_stage1_5_closeout.py](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/tests/test_stage1_5_closeout.py).
- **WSL2 `.venv_wsl` S3 Adapter Check:** `.venv_wsl/bin/python` imported `boto3 1.44.15`, `eccodes 2.45.0`, `psycopg 3.3.2` and verified `S3CompatibleObjectStore` (`s3v4`, `addressing_style="path"`, `ap-southeast-1`, exit code `0`).
- **Frontend Build (`npm run build`):** `21.96s` (exit code `0`, `2627` modules).
- **Frontend Vitest (`npx vitest run --reporter=basic`):** `15` test files / `69` tests passed in `22.38s` (exit code `0`).
- **Validators (`monsoon_r1.repo_scan` & `monsoon_r1.schema_validator`):** `RESULT: all checks passed` (exit code `0`).
- **Bundle Secret Scan (`dashboard/dist/assets/*.js`):** `SECRET_LEAKS_FOUND: 0`.
- **Frozen Model Hashes:** All 3 SHA-256 hashes verified unchanged.

## Historical Exit-Code-1 Diagnosis
1. Earlier `task-6590`: transient Windows Application Control `WinError 4551` on `torch_python.dll` during concurrent FastAPI startup.
2. Earlier `task-6599`: `StorageError` assertion string mismatch (fixed in `test_stage1_5_closeout.py`).
3. Earlier `task-6654`: `ModuleNotFoundError: No module named 'boto3'` in `.venv` (fixed by installing `boto3>=1.34,<2` and updating `requirements.txt`).
All three are resolved and verified in the final `106 passed` run (`task-6738`).
