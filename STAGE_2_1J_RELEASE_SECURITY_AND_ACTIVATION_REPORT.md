# STAGE 2.1J — RELEASE SECURITY & OWNER-GATED ACTIVATION REPORT

## 1. Git Baseline
- **Repository**: `https://github.com/gokul1599/climate` (`visibility: public`, `default_branch: main`)
- **Current Branch**: `feature/conversational-location-explorer`
- **Local HEAD & Remote Feature SHA**: `5a3abf997ecfdd1f55190ed497e579318321be69`
- **`origin/main` SHA**: `b42329875f1e8b5544d8cf694329d4ecb4123d43` (`11` commits ahead, `0` behind)

## 2. Exact Release File Inventory
See [`STAGE_2_1J_EXACT_RELEASE_FILE_MANIFEST.md`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/STAGE_2_1J_EXACT_RELEASE_FILE_MANIFEST.md): **10** meaningful tracked files + **15** untracked release files (`25` total release files).

## 3. Resolved Untracked-File Discrepancy
Stage 2.1I reported `7` untracked files (pre-Stage 2.1I: `1` workflow + `3` reports `2.1F..2.1H` + `3` test files `test_stage2_1f..1h*.py`) and `8` new release files before its own 3 reports were written. Post-Stage 2.1J, `git ls-files --others --exclude-standard` reconciles cleanly to **15** untracked files (`1` workflow + `4` test files + `10` Stage 2.1F–2.1J reports/manifests/checklists).

## 4. Meaningful Versus Line-Ending-Only Changes
- `git diff --ignore-space-at-eol --name-only`: **10** meaningful tracked files.
- `git diff --name-only`: **98** total `M` files, meaning **88** files are pure CRLF line-ending differences and must **not** be staged (`git add -A` strictly prohibited).

## 5. GitHub Actions `main`-Branch Restriction (`MAIN_BRANCH_GUARD_VERIFIED`)
Corrected [`.github/workflows/monsoonverse-forecast-ingestion.yml`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/.github/workflows/monsoonverse-forecast-ingestion.yml):
- **Defect**: `if: github.event_name == 'schedule' || github.event_name == 'workflow_dispatch'` allowed manual `workflow_dispatch` on a feature branch or tag.
- **Fix**: `if: github.ref == 'refs/heads/main' && (github.event_name == 'schedule' || github.event_name == 'workflow_dispatch')`.

## 6. Secret-Isolation Verification (`SECRET_ISOLATION_VERIFIED`)
Secrets (`DATABASE_URL`, `MONSOONVERSE_S3_BUCKET`, `AWS_ENDPOINT_URL_S3`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`) are scoped **only** to the `id: worker` step inside the `refs/heads/main`-guarded job — never at workflow-wide scope, never on `pull_request` / `pull_request_target`, and never on feature branches or tags.

## 7. Workflow Trigger/Ref Test Results
Verified in [`tests/test_stage2_1j_release_security.py`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/tests/test_stage2_1j_release_security.py):
- `schedule` + `refs/heads/main` → **Allowed**
- `workflow_dispatch` + `refs/heads/main` → **Allowed**
- `workflow_dispatch` + `refs/heads/feature/conversational-location-explorer` → **Blocked**
- `workflow_dispatch` + `refs/tags/v2.1.0` → **Blocked**
- `pull_request` / `pull_request_target` → **Absent / Blocked**

## 8. Action Pinning and Permissions (`WORKFLOW_SECURITY_VERIFIED`)
- `actions/checkout@11d5960a326750d5838078e36cf38b85af677262` (`v4`)
- `actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065` (`v5`)
- `permissions: contents: read` (no write permissions).

## 9. Concurrency and Cancellation Assessment
- Workflow: `concurrency: { group: monsoonverse-forecast-ingestion, cancel-in-progress: false }`, `timeout-minutes: 20`.
- Worker: `--lock-ttl-seconds 1200` (`20 min` matching job timeout), POSIX `start_new_session=True` + `os.killpg(SIGTERM -> SIGKILL)` subprocess isolation, `is_lock_owned_by` stale-lock guard, and `--catchup-hours 48` (`max_cycles=1`, `budget_s=150s`).

## 10. Secret Inventory
6 required repository secrets verified against source code: `DATABASE_URL`, `MONSOONVERSE_S3_BUCKET`, `AWS_ENDPOINT_URL_S3`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` (see [`STAGE_2_1I_GITHUB_ACTIONS_SECRET_INVENTORY.md`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/STAGE_2_1I_GITHUB_ACTIONS_SECRET_INVENTORY.md)).

## 11. Neon Role and Object-Storage Evidence
- **PostgreSQL Role**: `monsoonverse_app` (`rolsuper = False`, `rolbypassrls = False`).
- **Neon Object Storage**: `175` objects, `450,429,550` bytes (`8.39%` of `5 GiB`, `4.581 GB` remaining, `NORMAL`).
- **Six Populations**: GFS `t2m` (`6/30`, `89/120`), IFS `t2m` (`2/30`, `48/120`), ENS `t2m` (`1/30`, `6/120`), GFS `tp` (`3/30`, `24/120`), IFS `tp` (`3/30`, `23/120`), ENS `tp` (`1/30`, `5/120`). Calibration `DEFERRED`.

## 12. Cost Review (`COST_REVIEW_COMPLETED`)
- GitHub standard `ubuntu-latest` runners are free/unlimited for public repos (`gokul1599/climate` is `public`); classified as `SCHEDULED_BATCH_RUNNER` (note 60-day inactivity rule and possible cron delays).
- 4×/day Neon S3 growth (~45–60 MB/day, ~1.5 GB/month) fits within the 5 GiB free tier with 90-day retention & `75%`/`90%` quota guardrails.

## 13. Backend/Frontend Tests
- **Backend (`~/.venv_wsl_test/bin/pytest -q`)**: **`166 passed in 401.29s`** (`0` failed, `0` skipped — Torch, NetCDF4, ecCodes all executed).
- **Frontend (`npx tsc --noEmit && npm run build && npx vitest run`)**: **`15` files / `69` tests passed** (`54.60s`); `tsc` & Vite production build passed (`52.46s`).

## 14. Validators
- Workflow security & trigger/ref matrix tests passed (`test_stage2_1h_autonomous_accumulation.py`, `test_stage2_1j_release_security.py`).
- No `.env` or secret files tracked.

## 15. Browser QA
Verified on `http://127.0.0.1:4173` (Forecast Trust Center): all 6 populations, `Deficit` column, `DEFERRED` calibration, `SCHEDULED_BATCH_RUNNER_CONFIGURED (PENDING_MAIN_MERGE)`, `HOST_NOT_PROVISIONED`, and `0` console/HTTP errors across `35` requests.

## 16. Frozen Checkpoint Hashes
- `artifacts/local_resnet_v4/model.pt`: `5773532aca4b9d59f335aa6e547f3f19ba6ff685ea028ac27f7e6d4d3edfa6f4`
- `artifacts/local_resnet_v3/model.pt`: `9be5ff49724110b3be1483eaa130a6155dda30a96432f98bfbe1f917f62a0c3e`
- `artifacts/model.pt`: `1eba8c5c2f09aa83f98b071872296eae94c83bf255c48216874db00eeaf1b208` (matches `artifacts/incumbent_manifest.json` & `.github/workflows/ci.yml`)

## 17. Proposed Commit and PR Instructions
See [`STAGE_2_1J_PUBLICATION_PACKAGE.md`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/STAGE_2_1J_PUBLICATION_PACKAGE.md).

## 18. Owner Activation Checklist
See [`STAGE_2_1J_OWNER_ACTIVATION_CHECKLIST.md`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/STAGE_2_1J_OWNER_ACTIVATION_CHECKLIST.md).

## 19. Current Publication Status
`RELEASE_AUDIT_PASSED` · `RELEASE_FILE_MANIFEST_RECONCILED` · `MAIN_BRANCH_GUARD_VERIFIED` · `SECRET_ISOLATION_VERIFIED` · `WORKFLOW_SECURITY_VERIFIED` · `COST_REVIEW_COMPLETED` · `RELEASE_CANDIDATE_READY_FOR_OWNER_APPROVAL` · `COMMIT_PENDING_OWNER_AUTHORIZATION` · `PUSH_PENDING_OWNER_AUTHORIZATION` · `PR_PENDING_OWNER_AUTHORIZATION` · `MAIN_MERGE_PENDING_OWNER_AUTHORIZATION` · `SECRETS_PENDING_OWNER_CONFIGURATION` · `WORKFLOW_DISPATCH_PENDING` · `SCHEDULED_EXECUTION_NOT_VERIFIED`

## 20. Remaining Blockers
Owner review, selective staging/commit/push, PR merge to `main`, 6 repository secrets configuration, `workflow_dispatch` smoke test, and real `schedule` cron observation.

## 21. Recommended Next Task
Owner executes Steps 1–11 of [`STAGE_2_1J_OWNER_ACTIVATION_CHECKLIST.md`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/STAGE_2_1J_OWNER_ACTIVATION_CHECKLIST.md) to publish the release candidate to `main` and verify the first `workflow_dispatch` and cron-scheduled runs.
