# STAGE 1.4 TEST AND REGRESSION REPORT

- **Backend (`pytest tests -v --tb=short`):** `101 passed` (exit code `0`, `0` failed, `0` skipped).
- **Frontend (`npm run build` + `npx vitest run`):** `tsc && vite build` passed (exit code `0`); Vitest `15` files / `69` tests passed (exit code `0`).
- **Project Validators:** `python -m monsoon_r1.repo_scan .` and `python -m monsoon_r1.schema_validator http://127.0.0.1:8000` → `RESULT: all checks passed` (exit code `0`).
- **Systemd Unit Verification:** `systemd-analyze verify deploy/systemd/monsoonverse-worker.service deploy/systemd/monsoonverse-worker.timer` exited `0`.
- **Frozen Model Hashes:** All 3 SHA-256 hashes verified unchanged.
