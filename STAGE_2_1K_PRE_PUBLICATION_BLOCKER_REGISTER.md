# STAGE 2.1K — PRE-PUBLICATION BLOCKER REGISTER

**Overall Status**: `INTEGRATION_READY_WITH_DOCUMENTED_LIMITATIONS`

---

## 1. Technical & Security Gates (All Passed)

| Gate | Status | Evidence |
| :--- | :---: | :--- |
| **Workflow `main`-Branch Guard** | `PASSED` | `if: github.ref == 'refs/heads/main' && (github.event_name == 'schedule' || github.event_name == 'workflow_dispatch')` |
| **Secret Isolation & Pinning** | `PASSED` | Secrets scoped only to `id: worker`; `permissions: contents: read`; SHA-pinned `checkout` & `setup-python` |
| **Git Whitespace (Release Delta)** | `PASSED` | `git diff --check` exits `0` on all `10` meaningful tracked files in both Windows & WSL2 |
| **Secret & `.env` Scan** | `PASSED` | `609` files scanned, `0` real secrets (`tests/test_phase1_1_closure.py#L48` is a synthetic test fixture) |
| **Backend `pytest` Suite** | `PASSED` | WSL2 `~/.venv_wsl_test/bin/pytest -q`: **`166 passed in 272.12s`** (`0` failed, `0` skipped) |
| **Frontend Build & Vitest** | `PASSED` | `tsc && vite build` (`1m 5s`) + `npx vitest run`: **`15` files / `69` tests passed in `55.20s`** |
| **Live Browser QA** | `PASSED` | `http://127.0.0.1:4173` Forecast Trust Center: `200 OK`, `0` console/HTTP errors |
| **Frozen `.pt` Checksums** | `PASSED` | `v4`, `v3`, and `artifacts/model.pt` SHA-256 hashes verified unchanged |

---

## 2. Documented Limitations & Owner-Gated Blockers (Non-Code)

| ID | Blocker / Limitation | Severity | Owner Action Required |
| :--- | :--- | :---: | :--- |
| **BLK-1** | **88 WSL2 CRLF-Only Working-Tree Files** | Medium (Hygiene) | Use selective `git add` only (`STAGE_2_1J_PUBLICATION_PACKAGE.md`); never `git add -A` |
| **BLK-2** | **Uncommitted & Unpushed Release Delta** | Gate (Owner) | Owner reviews, commits, and pushes `feature/conversational-location-explorer` |
| **BLK-3** | **PR & `main` Merge Pending** | Gate (Owner) | Open and merge PR `feature/conversational-location-explorer` → `main` (`schedule` requires `main`) |
| **BLK-4** | **6 GitHub Repository Secrets Missing** | Gate (Owner) | Configure `DATABASE_URL`, `MONSOONVERSE_S3_BUCKET`, `AWS_ENDPOINT_URL_S3`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` |
| **BLK-5** | **First Live `workflow_dispatch` & Cron Run** | Gate (Owner) | Run 1 `workflow_dispatch` smoke test on `main`, verify Neon/S3 persistence, and observe 1 real `schedule` run |
| **BLK-6** | **Insufficient Verification Samples (`CALIBRATION_DEFERRED`)** | Scientific | All 6 populations remain `< 30` cycles / `< 120` pairs; statistical calibration remains `DEFERRED` until accumulation matures |
