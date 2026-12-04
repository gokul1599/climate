# STAGE 2.1K — PULL REQUEST SCOPE MANIFEST

**Target PR**: `feature/conversational-location-explorer` → `main`
**Base Commit**: `b42329875f1e8b5544d8cf694329d4ecb4123d43` (`origin/main`)
**Branch HEAD**: `5a3abf997ecfdd1f55190ed497e579318321be69` (`11` commits ahead, `0` behind)

---

## 1. Full Branch Diff Breakdown (`origin/main...HEAD`: 522 Files)

| Category | Count | Notes |
| :--- | :---: | :--- |
| **Docs / Reports** | 231 | Stage 1–2.2B.1 audit reports, trackers, `README.md`, `MONSOONVERSE_MASTER_IDEA.md` |
| **Backend** | 95 | FastAPI routes, `db.py`, `ensemble_engine.py`, `forecast_matcher.py`, `worker_scheduler.py`, providers |
| **Frontend** | 71 | React/Vite pages, components, contracts, `indiaStatesTopo.json` (`758,470` B), `package-lock.json` (`207,092` B) |
| **Tests** | 44 | Python `pytest` suites + Vitest frontend test suites |
| **Model Checkpoints / Artifacts** | 32 | `local_resnet_v3` & `local_resnet_v4` (`model.pt`, `climatology.npy`, `static_fields.npz`, JSON manifests) |
| **Config / Other** | 26 | `Dockerfile`, `Dockerfile.worker`, `docker-compose.worker.yml`, `deploy/systemd/*`, `pyproject.toml`, `db/schema.sql` |
| **Migrations** | 22 | `db/migrations/001`–`011` (`up` and `down` SQL pairs) |
| **Config / CI** | 1 | `.github/workflows/ci.yml` |
| **Total** | **522** | `466` Added, `53` Modified, `3` Deleted (`+77,485 / -1,769` text lines; `7` binaries = `21.73 MB`) |

---

## 2. Local Uncommitted Release Delta Reconciliation
Stage 2.1J's [`STAGE_2_1J_EXACT_RELEASE_FILE_MANIFEST.md`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/STAGE_2_1J_EXACT_RELEASE_FILE_MANIFEST.md) is **100% verified**:
- **List A (Meaningful Tracked Modifications — 10 Files)**:
  1. `backend/providers/ghcn_observation_adapter.py`
  2. `backend/providers/wmo_synop_precip_adapter.py`
  3. `backend/providers/ecmwf_grib_decoder.py`
  4. `backend/forecast_matcher.py`
  5. `backend/ensemble_engine.py`
  6. `backend/worker_cli.py`
  7. `backend/worker_scheduler.py`
  8. `dashboard/src/pages/ForecastTrustCenterPage.tsx`
  9. `tests/test_stage2_1e_precip_and_worker.py`
  10. `STAGE_2_COMPLETION_TRACKER.md`
- **List B (New Untracked Release Files — 15 from Stage 2.1F–2.1J + 4 Stage 2.1K Audit Docs)**:
  - Core code/CI/test files (`5`): `.github/workflows/monsoonverse-forecast-ingestion.yml`, `tests/test_stage2_1f_worker_and_precip_audit.py`, `tests/test_stage2_1g_resilience_and_ens_tp.py`, `tests/test_stage2_1h_autonomous_accumulation.py`, `tests/test_stage2_1j_release_security.py`.
  - Stage 2.1F–2.1J reports/checklists (`10`): unchanged from Stage 2.1J manifest.
  - Stage 2.1K audit reports (`4`, newly added by this audit): `STAGE_2_1K_FULL_BRANCH_INTEGRATION_AUDIT.md`, `STAGE_2_1K_PULL_REQUEST_SCOPE_MANIFEST.md`, `STAGE_2_1K_GIT_HYGIENE_AND_WORKTREE_AUDIT.md`, `STAGE_2_1K_PRE_PUBLICATION_BLOCKER_REGISTER.md`.
- **List C (Excluded Line-Ending-Only Noise — 88 Files in WSL2 `git`)**: Must **never** be staged (`git add -A` strictly prohibited).
