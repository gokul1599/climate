# STAGE 2.1M — FINAL MERGE GATE

**Final Merge-Gate Status**: **`PRE_MERGE_READY_WITH_DOCUMENTED_LIMITATIONS`**

---

## 1. Eleven-Point Merge Gate

| # | Condition | Classification | Evidence / Action |
| :-: | :--- | :---: | :--- |
| 1 | **Exact Release Manifest Reconciled** | `PASSED` | `10` tracked + `23` Stage 2.1L untracked (+ `4` Stage 2.1M docs = `37` local files); `88` CRLF-only files excluded |
| 2 | **Projected PR Scope Computed** | `PASSED` | Unique union = `545` paths (`549` with Stage 2.1M docs); all `10` local modifications overlap `origin/main...HEAD` |
| 3 | **Main-Branch Protection Plan Verified** | `OWNER ACTION REQUIRED` | `main` is `protected=false`, rulesets `[]`; owner must enable PR + CI check rules per `STAGE_2_1M_MAIN_BRANCH_GOVERNANCE_PLAN.md` |
| 4 | **Required CI Check Names Identified** | `PASSED` | Exact `.github/workflows/ci.yml` job names: `Backend & Contract Verification` & `Frontend Typecheck, Unit Tests & Production Build` |
| 5 | **CI Workflow Coverage Understood** | `PASSED WITH LIMITATIONS` | Covers `pytest`, `tsc`, `vitest`, `vite build`, `.pt` SHA-256, `001`/`002` SQL syntax; does not validate `003`–`012` SQL or pin actions to SHAs |
| 6 | **Migration Schema Parity Classified** | `PASSED WITH LIMITATIONS` | `NEON_SCHEMA_PARITY_VERIFIED_WITH_LIMITATIONS` (`53/53` tables, `0` missing cols/indexes/policies, `53/53` grants; no `schema_migrations` ledger; `011`/`012` up-only) |
| 7 | **Frozen Checkpoints Verified** | `PASSED` | Full SHA-256 hashes of `local_resnet_v4/model.pt`, `local_resnet_v3/model.pt`, and `artifacts/model.pt` match `ci.yml` & `incumbent_manifest.json` |
| 8 | **No Real Secrets in Release Scope** | `PASSED` | `609` files scanned, `0` real secrets (`tests/test_phase1_1_closure.py#L48` is a synthetic fixture); only `.env.example` tracked |
| 9 | **Workflow Security Validated** | `PASSED` | `monsoonverse-forecast-ingestion.yml` has `refs/heads/main` guard, `contents: read`, SHA-pinned actions, step-scoped 6 secrets (`DATABASE_URL`, `MONSOONVERSE_S3_BUCKET`, `AWS_ENDPOINT_URL_S3`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` verified in `backend/`). Remote `origin/feature` has `ci.yml` only (`schedule`/`dispatch` not active until merged to `main`). |
| 10 | **Owner-Reviewed PR Description Prepared** | `PASSED` | Single comprehensive PR (`feature/conversational-location-explorer` → `main`) ready in `STAGE_2_1L_FINAL_OWNER_ACTIVATION_CHECKLIST.md` |
| 11 | **Remaining Limitations Explicitly Acknowledged** | `PASSED WITH LIMITATIONS` | 6 populations `< 30` cycles / `< 120` pairs (`CALIBRATION_DEFERRED`), Brier/CRPS/skill unvalidated, `HOST_NOT_PROVISIONED` |

---

## 2. Test & Verification Provenance
- **Backend `pytest` (WSL2)**: `166 passed in 272.12s (0:04:32)` (`0` failed, `0` skipped) — freshly verified in Stage 2.1K against current worktree (`task-8875`).
- **Frontend (`tsc && vite build && npx vitest run`)**: `tsc` & Vite build (`1m 5s`), `15` files / `69` tests passed (`55.20s`) — freshly verified in Stage 2.1K (`task-8869`).
- **Local Browser QA (`http://127.0.0.1:4173`)**: Forecast Trust Center only (`200 OK`, `0` console/HTTP errors) — freshly verified in Stage 2.1K (`9b94dd47`).
- **Neon Role & S3**: `monsoonverse_app` (`rolsuper=False, rolbypassrls=False`), `175` S3 keys — freshly verified in Stage 2.1K/2.1M (`task-8863`, `task-8943`).
