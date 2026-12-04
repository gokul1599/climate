# STAGE 2.1L — RELEASE BLOCKER REGISTER

**Final Package Status**: `FINAL_OWNER_PACKAGE_READY_WITH_LIMITATIONS`

---

## 1. Verified Technical & Security Gates (All Passed)

| Gate | Status | Verified Evidence |
| :--- | :---: | :--- |
| **Remote & Local Git Refs** | `PASSED` | `HEAD` & `origin/feature/conversational-location-explorer` at `5a3abf997ecfdd1f55190ed497e579318321be69`; `origin/main` at `b42329875f1e8b5544d8cf694329d4ecb4123d43` (`11` ahead, `0` behind) |
| **Committed Scope (`origin/main...HEAD`)** | `PASSED` | `522` files (`466` Added, `53` Modified, `3` Deleted; `+77,485 / -1,769` lines; `7` binaries = `21.73 MB`); `0` stale refs to deleted components |
| **Migration Inventory (`db/migrations/`)** | `PASSED` | `22` SQL files (`001`–`010` up/down + additive `011` & `012` up-only); all `53` public tables verified present in Neon |
| **Workflow Security Guard** | `PASSED` | Local `.github/workflows/monsoonverse-forecast-ingestion.yml` has `refs/heads/main` guard, `contents: read`, SHA-pinned actions, step-scoped 6 secrets |
| **Git Hygiene & CRLF** | `PASSED` | `git diff --check` exits `0` on all `10` meaningful tracked files (Windows & WSL2); `88` WSL2 CRLF-only files excluded |
| **Backend `pytest` (WSL2)** | `PASSED` | `~/.venv_wsl_test/bin/pytest -q`: **`166 passed in 272.12s (0:04:32)`** (`0` failed, `0` skipped) |
| **Frontend Build & Vitest** | `PASSED` | `tsc && vite build` (`1m 5s`) + `npx vitest run`: **`15` files / `69` tests passed in `55.20s`** |
| **Local Browser QA** | `PASSED` | `http://127.0.0.1:4173` Forecast Trust Center: `200 OK`, `0` console errors, `0` failed HTTP requests |
| **Neon, S3, Checkpoints & Secrets** | `PASSED` | `monsoonverse_app` (`rolsuper=False, rolbypassrls=False`), `175` S3 keys, 3 `.pt` SHA-256 hashes match `ci.yml` & `incumbent_manifest.json`, `0` real secrets in `609` scanned files |

---

## 2. Remaining Release Blockers & Documented Limitations

| ID | Blocker / Limitation | Type | Owner / Next Action |
| :--- | :--- | :--- | :--- |
| **REL-1** | **Local Release Delta (`33` Files) Uncommitted & Unpushed** | Owner Gate | Selectively stage the `33` manifest files (never `git add -A`), commit, and push |
| **REL-2** | **PR & `main` Merge Pending** | Owner Gate | Open and merge single PR `feature/conversational-location-explorer` → `main` |
| **REL-3** | **Ingestion Workflow Not Published Remotely** | Owner Gate | `origin/feature` currently has only `ci.yml`; merging `monsoonverse-forecast-ingestion.yml` to `main` enables `schedule` & `workflow_dispatch` |
| **REL-4** | **6 GitHub Repository Secrets Unconfigured** | Owner Gate | Add `DATABASE_URL`, `MONSOONVERSE_S3_BUCKET`, `AWS_ENDPOINT_URL_S3`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` |
| **REL-5** | **First `workflow_dispatch` & Cron Run Unverified** | Owner Gate | Run 1 manual dispatch on `main` and observe 1 scheduled cron run (`23 4,10,16,22 * * *` UTC) |
| **REL-6** | **WSL2 88-File CRLF Working-Tree Noise** | Hygiene | Stage explicitly via Windows `git.exe` or the 33-path command in `STAGE_2_1L_FINAL_OWNER_ACTIVATION_CHECKLIST.md` |
| **REL-7** | **Scientific Accumulation Below Threshold (`CALIBRATION_DEFERRED`)** | Scientific | GFS `t2m` `6/30` (`89/120`), IFS `t2m` `2/30` (`48/120`), ENS `t2m` `1/30` (`6/120`), GFS `tp` `3/30` (`24/120`), IFS `tp` `3/30` (`23/120`), ENS `tp` `1/30` (`5/120`) |
| **REL-8** | **Always-On Production Host Not Provisioned** | Operational | `HOST_NOT_PROVISIONED`; GitHub Actions provides scheduled batch accumulation only |
