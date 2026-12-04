# MonsoonVerse — Final Release Test Matrix (Phase 6 & 7)

**Date:** `2026-11-27`  
**Branch:** `release/final-integration`  
**Active Default Model:** `MonsoonVerse-LocalResNet-v4` (`local_resnet_v4`, `seed=123`)

---

| Verification Gate | Exact Command / Runner | Scope & Environment | Exact Observed Result | Status |
|---|---|---|---|---|
| **Python Full Test Suite** | `python -m pytest tests -v` | All backend, ML, contract, validation, isolation & reliability regression tests (`tests/test_*.py`) | **`32 passed in 15.53s`** (`0` failed, `0` skipped) | **PASS** |
| **Clean-Clone Offline Verification** | `git clone --branch release/final-integration --single-branch` into `%TEMP%\mv_clean_clone_*` + `DATABASE_URL=""` `NEON_DATABASE_URL=""` | Isolated clone (no `.env`), `serve.py --port 8018`, `pytest tests -v`, live API probes | **`32 passed in 8.96s`**; `/api/db-status` -> `offline-disabled` (`connected: false`); `/api/system-status` -> `model_loaded: true`, `assets_present: true`, `local_resnet_v4` (`5773532a...fa6f4`); 5× `/simulate` 10-step (`mean=75.99 ms`, `max=83.99 ms`, `repeat_diff=0.0`); `steps=15 -> HTTP 422`; `tp=-5e-4 -> HTTP 200` | **PASS** |
| **Organiser Static Scan** | `python -m monsoon_r1.repo_scan .` | Anti-cheat + code health across full inference tree & repo | **`15.0 / 15.0`** (`anti_cheat_points=8.0`, `code_health_points=7.0`, `flags=[]`) | **PASS** |
| **Organiser Wire Validator (Offline Clone :8018)** | `python -m monsoon_r1.schema_validator http://127.0.0.1:8018` | `POST /health` + JSON lists & `b64` (`no perturbation`, `warm_ocean`, `zeros`) | **`RESULT: all checks passed`** (`0.06s–0.19s`) | **PASS** |
| **Organiser Wire Validator (Live Dev Backend :8000)** | `python -m monsoon_r1.schema_validator http://127.0.0.1:8000` | `POST /health` + JSON lists & `b64` (`no perturbation`, `warm_ocean`, `zeros`) | **`RESULT: all checks passed`** (`0.08s–0.12s`) | **PASS** |
| **Frontend TypeScript Check** | `cd dashboard && npx tsc --noEmit` | Full `dashboard/` TypeScript project | **0 errors** (exit `0`) | **PASS** |
| **Frontend Unit & Component Tests** | `cd dashboard && npm test` (`vitest run`) | Climate display conversions, playback, comparison sync, cell inspector, lifecycle | **`3 files passed, 14 tests passed in 9.70s`** | **PASS** |
| **Frontend Production Bundle** | `cd dashboard && npm run build` (`tsc && vite build`) | Production Vite bundle | **`2585 modules transformed`**, built in **`8.04s`** (exit `0`) | **PASS** |
| **Frontend Dependency Security Audit** | `cd dashboard && npm audit --omit=dev` | Production npm dependency graph | **`found 0 vulnerabilities`** | **PASS** |
| **Playwright 7-Viewport × 9-Page + Neon CRUD + Exports QA** | `node run_browser_qa.mjs` (`test-results/pw_harness`) | Headless Chrome vs live `serve.py --port 8000` & Vite `:5173` | **`BROWSER_QA_DONE console_errs=0 page_errs=0 http_errs=0 overflow_cells=0/63 exports=7`** | **PASS** |
| **Playwright Upgrade Verification** | `node verify_upgrades.mjs` (`test-results/pw_harness`) | Custom R1 JSON rejection/execution, Stress Explorer, Uncertainty Bands, Provenance | **`console_errors=[]`, `page_errors=[]`, `failed_requests=[]`, all 5 upgrade flags `true`** | **PASS** |
| **Playwright Spec Completion & `axe-core` WCAG 2 A/AA** | `node verify_spec_completion.mjs` (`test-results/pw_harness`) | 13 functional spec assertions, 9-page `axe-core` audit, 3×9 overflow checks | **13/13 checks `true`**, **`0` `axe-core` violations across all 9 pages**, **`0` overflow**, `console_errs=0`, `page_errs=0`, `failed_reqs=0` | **PASS** |
| **2-Page Technical Brief PDF Build & Visual Inspection** | `docs/generate_brief.py` + `pypdf` + `pypdfium2` PNG render (`brief_page1.png`, `brief_page2.png`) | Page count (`== 2`), visual typography/margin/table check | **`8,012` bytes, `2` pages**, clean layout, zero clipping/overlaps | **PASS** |
| **Docker Build / Container Runtime** | Static audit of `Dockerfile` & `.dockerignore` | Windows host lacks `docker` CLI on `PATH` | **NOT EXECUTED LOCALLY** (`docker` absent on host; updated `Dockerfile` `torch>=2.6.0` ready for judge Linux runtime) | **ENV LIMIT** |
