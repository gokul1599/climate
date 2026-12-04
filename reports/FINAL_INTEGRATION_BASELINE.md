# MonsoonVerse — Final Integration Baseline Audit (Phase 0)

**Audit Timestamp (UTC):** `2026-11-27T01:20:00Z` (`2026-11-27 06:50 IST`)  
**Workspace:** `C:\Users\gokul\OneDrive\Documents\projects\Yugaantar-Track2\MonsoonVerse`  
**Repository:** `https://github.com/gokul1599/climate`

---

## 1. Complete Branch, Worktree & Remote Inventory

| Ref / Location | Commit Hash | Relationship / Notes | Status |
|---|---|---|---|
| `main` (`origin/main`) | `b42329875f1e8b5544d8cf694329d4ecb4123d43` | Frozen original hackathon submission baseline | Untouched / Protected |
| `qa/monsoonverse-100-percent` (local) | `479843b0430aee874ce87c8a3a7a98f45ddbbe73` | Prior QA & export hardening candidate | Untouched / Preserved |
| `completion/mission-100` (local) | `a85695c5a32f256f056e3378115fe0195c7c3f02` | `LocalResNet-v3` promotion (`64.49 / 70`) | Untouched / Preserved |
| `research/operation-70-70` (`origin/research/operation-70-70`) | `f368871ed9ea95a82f083cc3576ee69871b5255a` | `LocalResNet-v4` promotion (`65.56 / 70`) | Untouched / Preserved |
| `ui/dashboard-spec-completion` (local `HEAD`) | `1eaba010160ea878d7a958b60104803915453e37` | Completed dashboard spec built directly on top of `f368871` | Clean base for UI + v4 |
| `maintenance/claude-bugfixes` (worktree `C:\Users\gokul\MonsoonVerse-BackendAudit`) | `f368871ed9ea95a82f083cc3576ee69871b5255a` | Contains only `reports/CLAUDE_CONFIRMED_BUGS.md` and `reports/CLAUDE_INITIAL_CODE_AUDIT.md`; zero code edits | Untouched / Isolated |
| Devin (`maintenance/devin-bugfixes` reports in `C:\Users\gokul\Downloads\DEVIN_*.md`) | Reference-only (branch not on local repo or `origin`) | Documents confirmed bugs `BUG-01..BUG-06`, recommendations `R-01..R-08`, security findings `S-01..S-04` | Reconciled cleanly in Phase 2 |

### Working Tree State Before Integration Branching
On `ui/dashboard-spec-completion` (`1eaba01`):
- `M reports/dashboard_browser_qa.json` (fresh QA pass from final dashboard audit)
- `?? reports/FINAL_DASHBOARD_RELEASE_AUDIT.md` (final dashboard QA signoff)
- Zero unapproved source modifications.

---

## 2. Protected Checkpoints & Contract Integrity (Verified SHA-256)

| Asset | Purpose | Verified SHA-256 | Protection Rule |
|---|---|---|---|
| `artifacts/local_resnet_v4/model.pt` | Promoted default model (`MonsoonVerse-LocalResNet-v4`, `65.56 / 70`) | `5773532aca4b9d59f335aa6e547f3f19ba6ff685ea028ac27f7e6d4d3edfa6f4` | **NEVER MODIFY** |
| `artifacts/local_resnet_v3/model.pt` | Preserved challenger (`MonsoonVerse-LocalResNet-v3`, `64.49 / 70`) | `9be5ff49724110b3be1483eaa130a6155dda30a96432f98bfbe1f917f62a0c3e` | **NEVER MODIFY** |
| `artifacts/model.pt` | Preserved incumbent (`MonsoonVerse-ClimResCNN`, `39.87 / 70`) | `1eba8c5c2f09aa83f98b071872296eae94c83bf255c48216874db00eeaf1b208` | **NEVER MODIFY** |
| `monsoon_r1/contract.py` & `monsoon_r1/scoring.py` | Official R1 wire contract (`MAX_STEPS=14`, `SCORE_STEPS=10`) & grader math | Inspected (`MAX_STEPS=14`, `SCORE_STEPS=10`) | **NEVER MODIFY** |

---

## 3. Component Audit Matrix (Baseline Gaps Found)

| Area | Current State on `1eaba01` | Action Needed |
|---|---|---|
| **ML Model & Artifacts (`ml/`, `artifacts/local_resnet_v4/`)** | Promoted `LocalResNet-v4` (`seed=123`, `65.56 / 70`), `13/13` warm BoB, `2/13` stall, `10/10` anti-blur, `313,030` params, `50.21 ms` eval latency. Linearly included in `1eaba01`. | **Keep intact (0 edits).** |
| **Frontend Dashboard (`dashboard/`)** | Completed spec (`°C`, `hPa`, wind vectors, playback, cell inspector, Neon CRUD, exports, `0` axe-core WCAG violations). Linearly included in `1eaba01`. | **Keep intact (re-verify after backend fixes).** |
| **Backend Validation (`backend/validation.py`)** | `BUG-01`: Accepts `steps` `1..30` while `inference.py` enforces `1..14` -> causes HTTP 500 on steps 15..30. `BUG-02`: Checks `min(tp) < -1e-3` without clamping `[-1e-3, 0)` -> causes HTTP 500 inside `inference.py`. `BUG-05`: Missing `validate_save_simulation_payload` before Neon DB write. | **Fix in Phase 2** (`MAX_STEPS=14`, clamp `[-1e-3, 0)->0.0`, add save payload validator). |
| **Backend Model Loader (`backend/model_loader.py`)** | `BUG-03`: Unknown `MONSOONVERSE_MODEL_VARIANT` silently falls back to `incumbent`. Also check asset list per variant (`norm_stats.json` vs `stats.json`). | **Fix in Phase 2** (strict alias validation raising `ValueError`, add `required_asset_paths(variant)`, clean variant metadata handling). |
| **Backend API (`backend/api.py`)** | `BUG-04`: `/api/system-status` hardcodes root `artifacts/` incumbent file list instead of active `v4` assets. Needs safe error mapping (`ValueError -> 422`, `RuntimeError -> 500`), request size bound (`<= 20 MB`), and save payload validation (`422`). | **Fix in Phase 2.** |
| **Backend DB (`backend/db.py`)** | `BUG-06`: `_connect()` uses bare `except Exception: pass` across `import psycopg` + `psycopg.connect(...)` masking real `psycopg` connection failures. Line 183/200 default `model_version` still says `'MonsoonVerse-ClimResCNN'`. | **Fix in Phase 2** (fallback to `pg8000` on `ImportError` only; sync default fallback string or pass active model). |
| **Dependencies & Docker (`requirements.txt`, `Dockerfile`)** | `Dockerfile` pins `torch==2.5.1` (CVE-2025-32434 `<2.6.0`). `requirements.txt` omits `pg8000` and `python-dotenv` and allows `torch>=2.2`. `.venv` uses `torch 2.15.0+cpu`, `fastapi 0.165.0`, `numpy 2.5.5`. | **Update in Phase 3/5** (`torch>=2.6.0`, add `pg8000`, `python-dotenv`). |
| **Documentation & `brief.pdf`** | `README.md`, `docs/brief_content.md`, `docs/generate_brief.py`, `docs/SCIENTIFIC_LIMITATIONS.md`, and `reports/FINAL_IMPLEMENTATION_REPORT.md` describe stale `ClimResCNN` or `LocalResNet-v3` (`64.49 / 70`) instead of `LocalResNet-v4` (`65.56 / 70`) + final UI & backend fixes. | **Rebuild in Phase 4** + visually verify exact 2-page `brief.pdf`. |

---

## 4. Dependency-Aware Integration Plan

1. **Phase 1 — Safe Branch Setup (`release/final-integration`):** Create `release/final-integration` directly from `ui/dashboard-spec-completion` (`1eaba01`, which already cleanly descends from `research/operation-70-70` `f368871`) and preserve `reports/FINAL_DASHBOARD_RELEASE_AUDIT.md`, `reports/dashboard_browser_qa.json`, and this baseline report. Never touch `main`, `ui/dashboard-spec-completion`, `research/operation-70-70`, or Claude's worktree.
2. **Phase 2 — Reconcile Claude + Devin Backend Audits:** Write `reports/BACKEND_FIX_RECONCILIATION.md`, then apply reconciled fixes to `backend/{validation.py,model_loader.py,api.py,db.py}` and add offline regression tests (`tests/test_release_reliability.py`).
3. **Phase 3 & 5 — Contract, Dependency & Security Hardening:** Update `requirements.txt` and `Dockerfile`, verify `/health`, `/simulate`, `/api/*`, `npm audit --omit=dev`, secrets/CORS scan, and document in `reports/FINAL_SCIENTIFIC_VALIDATION.md` & `reports/FINAL_SECURITY_AUDIT.md`.
4. **Phase 4 — Documentation & 2-Page PDF Rebuild:** Update `README.md`, `docs/SCIENTIFIC_LIMITATIONS.md`, `reports/FINAL_IMPLEMENTATION_REPORT.md`, `docs/brief_content.md`, `docs/brief_validation.md`, and `docs/generate_brief.py`; regenerate `brief.pdf` and visually inspect both pages.
5. **Phase 6 & 7 — Offline, Clean-Clone & Full Test Matrix:** Test `DATABASE_URL=""`, `serve.py` (`0.0.0.0`), clean-clone reproducible install in temp directory, full `pytest`, `monsoon_r1.{repo_scan,schema_validator}`, `tsc`, `vitest`, `vite build`, `run_browser_qa.mjs`, `verify_upgrades.mjs`, `verify_spec_completion.mjs` (`axe-core`), and re-verify all checkpoint SHA-256 hashes; record in `reports/FINAL_RELEASE_TEST_MATRIX.md`.
6. **Phase 8 — Release Gate Audit:** Produce `reports/FINAL_RELEASE_AUDIT.md`, commit cleanly on `release/final-integration`, and present final readiness summary without pushing or merging to `main`.
