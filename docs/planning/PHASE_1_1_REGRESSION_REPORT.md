# MONSOONVERSE — PHASE 1.1 COMPLETE REGRESSION & SCIENTIFIC PROTECTION REPORT

**Verification Date:** 2026-11-28  
**Branch:** `feature/conversational-location-explorer` (HEAD `5e3bcae` preserved intact; uncommitted branch + Phase 1/1.1 additions verified)  

---

## 1. Model Artifacts & Scientific Regression Protection (Section 8)

All three frozen model checkpoints remain bit-for-bit identical before and after Phase 1 & Phase 1.1:

| Model Variant | Artifact Path | Observed Post-Edit SHA-256 | Match Phase 1 Baseline |
|---|---|---|---|
| **MonsoonVerse-LocalResNet-v4** | `artifacts/local_resnet_v4/model.pt` | `5773532ACA4B9D59F335AA6E547F3F19BA6FF685EA028AC27F7E6D4D3EDFA6F4` | **Exact Match** (`VERIFIED`) |
| **MonsoonVerse-LocalResNet-v3** | `artifacts/local_resnet_v3/model.pt` | `9BE5FF49724110B3BE1483EAA130A6155DDA30A96432F98BFBE1F917F62A0C3E` | **Exact Match** (`VERIFIED`) |
| **ClimResCNN** | `artifacts/model.pt` | `1EBA8C5C2F09AA83F98B071872296EAE94C83BF255C48216874DB00EEAF1B208` | **Exact Match** (`VERIFIED`) |

### Contract, Classification & API Preservation Checks
- **`/health` & `/simulate` (`monsoon_r1.schema_validator`):** `RESULT: all checks passed` across `/health`, JSON-list and base64 payloads for `no perturbation`, `warm_ocean`, and `zeros` (`VERIFIED`).
- **`monsoon_r1.repo_scan .`:** Exit code `0` (`VERIFIED`).
- **Temporal Classification & Provenance (`tests/test_contracts.py` & `dashboard/src/__tests__/contracts.test.ts`):** `TemporalClass` enforces 6 disjoint classes (`observation`, `reanalysis`, `forecast`, `projection`, `scenario`, `historical_replay`); historical sample rollouts are never classified as `forecast`; UTC timezone offsets strictly enforced (`VERIFIED`).
- **Serving Import Isolation (`tests/test_api_upgrades.py` & compile check):** `python -c "import sys, backend.api; assert 'xarray' not in sys.modules"` passed (`VERIFIED`).

---

## 2. Full Backend, Storage & Frontend Suite Verification

All checks below ran **after the final Phase 1.1 source edit**:

| Check | Outcome | Observed Counts & Output | Evidence Status |
|---|---|---|---|
| `python -m compileall -q ...` | PASS | Exit `0` across `backend`, `ml`, `data_pipeline`, `evaluation`, `impact`, `db`, `serve.py`, `scripts` | `VERIFIED` |
| `pytest tests -v` (with `.env` live Neon `monsoonverse_app`) | PASS | **`48 passed, 0 failed, 0 skipped`** (`28.75s`) — includes live Neon RLS multi-tenant suite + full OIDC/JWT & rate-limit suites | `VERIFIED` *(Neon/unit)* / `VERIFIED LOCALLY ONLY` *(mock OIDC/Redis)* |
| `pytest tests -q` (offline CI vars `MONSOONVERSE_ENV=test`, `REDIS_URL=""`) | PASS | **`48 passed`** locally (`31.89s`; on clean CI runner without `.env`, `test_live_neon_monsoonverse_app_rls_isolation` gracefully skips -> `47` offline tests pass) | `VERIFIED LOCALLY ONLY` |
| SQL CI Assertions | PASS | `SQL_CI_ASSERTIONS_OK` (`001` + `002` up/down verified, zero passwords in SQL) | `VERIFIED LOCALLY ONLY` |
| `scripts/validate_storage_phase1.py` | PASS | Connected live as `monsoonverse_app` (`rolbypassrls=false`, `rls_enforced_for_role=true`); Postgres `18.7`; `PostGIS 3.6.4` available (`not enabled`); Neon read `41.31 ms`, tx rollback `194.72 ms`; local store put `5.82 ms` / get `1.43 ms` | `VERIFIED` *(Neon)* / `VERIFIED LOCALLY ONLY` *(local object store)* |
| `npx tsc --noEmit` (`dashboard/`) | PASS | Zero TypeScript errors | `VERIFIED` |
| `npm test -- --run` (`dashboard/`) | PASS | **`8 test files passed, 45/45 tests passed`** (`32.52s`) | `VERIFIED` |
| `npm run build` (`dashboard/`) | PASS | `2,609` modules; entry `index-GnuY7tmG.js` = **`142.92 kB`** (`46.12 kB` gzip) vs baseline `2,043.14 kB` (`572.00 kB` gzip) | `VERIFIED` |
| `npm audit --omit=dev` (`dashboard/`) | PASS | `found 0 vulnerabilities` | `VERIFIED` |

---

## 3. Live Browser QA Regression Summary (`http://127.0.0.1:5173`)

Verified after restarting FastAPI `:8000` on `monsoonverse_app` (`BROWSER_HOST_FACTS` confirmed `visited_origins: http://127.0.0.1:5173`, `blocked_origins: none`, `final_step_26.png`):

- **Console / Page / HTTP Errors:** `0` console errors, `0` uncaught page errors, `0` HTTP `>= 400` responses (1 user-navigated mid-flight `status: 0` cancel on fast tab switch away from System Status after `Run Live Checks` completed `936.3 ms`).
- **System Status Live Telemetry:** `/api/db-status` & `/api/system-status` reported `runtime_role: { role: "monsoonverse_app", rolsuper: false, rolbypassrls: false, is_table_owner: false, rls_enforced_for_role: true }`, `dedicated_app_role_configured: true`, `run_count: 7`.
- **All 9 Lazy/Eager Views:** `Overview`, `Forecast Studio`, `Scenario Lab`, `Impact Explorer`, `Saved Simulations` (`7` runs displayed via `monsoonverse_app`), `Model Performance` (`65.56 / 70`), `Data & Methodology`, `System Status`, and `Settings` rendered completely without broken fallbacks.
- **Interactive Flows Verified Live:**
  - Rolling 10-day timeline playback step (`Day 1 · 28 Nov` -> `Day 2 · 29 Nov`) updated timeline state and Prime/Multiverse headers consistently.
  - Location Explorer queried `"Chennai"`, resolving cleanly to Tamil Nadu Grid `(7, 15)` / `13.5°N, 80.5°E` with synchronized metrics.
  - Lazy `ExportDialog` opened (`Export Forecast & Scientific Report`, 7 export options including Day 2 CSV and Queried Locations CSV) and closed cleanly.
