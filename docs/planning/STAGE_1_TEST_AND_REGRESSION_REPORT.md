# Stage 1 — Test & Regression Report

- **Backend (`pytest tests -v --tb=short`):** `92 passed in 45.63s` (exit code `0`) across all 17 backend test modules (Phases 1–9 + Stage 1).
- **Frontend Build (`npm run build`):** `✓ built in 17.22s` (exit code `0`).
- **Frontend Tests (`npx vitest run`):** `15` files passed, `68` tests passed (exit code `0`).
- **Validators (`monsoon_r1.repo_scan` & `schema_validator`):** `RESULT: all checks passed` (`0.11s`–`0.24s`).
- **Browser QA (`http://127.0.0.1:5173/`):** Verified `ecmwf-ifs-0p25` (`32` pts/var), `noaa-gfs-0p25` (`64`/`48` pts/var), `wsl-linux-worker-1`, Overview Topbar pill removal, zero console errors, zero failed HTTP requests.
- **Frozen Model SHA-256 Hashes:** Unchanged (`577353...`, `9BE5FF...`, `1EBA8C...`).
