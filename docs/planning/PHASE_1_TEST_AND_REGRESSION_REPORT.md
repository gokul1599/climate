# MONSOONVERSE — PHASE 1 TEST & REGRESSION REPORT

**Verification Date:** 2026-11-28  
**Branch:** `feature/conversational-location-explorer`  
**Scope:** Post-final-edit automated backend, contract, schema, frontend, security, and live R1 API checks.  

---

## 1. Test & Build Execution Summary

All automated checks below were executed **after the final Phase 1 source edit** using `Yugaantar-Track2\.venv\Scripts\python.exe` (Python `3.14.7`) and Node `dashboard/`:

| Suite / Command | Outcome | Scope & Observed Counts | Duration |
|---|---|---|---|
| `pytest tests -v` | **PASS** | **`43 passed, 0 failed, 0 skipped`** across 11 backend test modules | `23.33s` |
| `pytest tests/test_contracts.py` (included above) | **PASS** | `4` tests covering `TemporalClass`, UTC coercion, invalid provenance rejection, and TS/JSON schema sync | — |
| `pytest tests/test_phase1_stabilization.py` (included above) | **PASS** | `7` tests covering async threadpool offloading, Neon `-pooler` detection & pool lifecycle, RS256 OIDC JWT & spoofed `X-Role` rejection, cross-user RBAC, rate-limit `429` & Redis outage fallback, provider adapters, and SHA-256 local object store | — |
| `python -m monsoon_r1.repo_scan .` | **PASS** | Exit code `0` — zero anti-cheat external URL or hardcoded-date flags across `/simulate` import graph | — |
| `python -m monsoon_r1.schema_validator http://127.0.0.1:8000` | **PASS** | `RESULT: all checks passed` (`/health` + JSON lists & base64 for no perturbation, `warm_ocean`, `zeros`) | `~2.16s` combined requests |
| `npx tsc --noEmit` (`dashboard/`) | **PASS** | Zero TypeScript diagnostics after contract wiring and orphan removal | — |
| `npm test -- --run` (`dashboard/`) | **PASS** | **`8 test files passed, 45/45 tests passed`** (including `contracts.test.ts` + adjusted 15s test timeout on full `<App />` `lifecycle.test.tsx`) | `29.25s` |
| `npm run build` (`dashboard/`) | **PASS** | `2,609` modules transformed; initial JS chunk reduced to `142.92 kB` (`46.12 kB` gzip) | `26.39s` |
| `npm audit --omit=dev` (`dashboard/`) | **PASS** | `found 0 vulnerabilities` | — |
| Live Browser QA (`http://127.0.0.1:5173`, subagent + `BROWSER_HOST_FACTS`) | **PASS** | Overview + all `8` lazy-loaded tabs rendered cleanly (`0` console errors, `0` page errors, `0` HTTP `>=400` across `50` requests); Forecast Studio opened directly in 2D; `Mumbai` location query + lazy `ExportDialog` open/Escape close verified (`final_step_28.png`) | — |

---

## 2. Preserved Model Checksum Verification (Post-Final Edit)

| Model Variant | File Path | Observed SHA-256 | Match Baseline |
|---|---|---|---|
| **MonsoonVerse-LocalResNet-v4** (active) | `artifacts/local_resnet_v4/model.pt` | `5773532ACA4B9D59F335AA6E547F3F19BA6FF685EA028AC27F7E6D4D3EDFA6F4` | Exact Match |
| **MonsoonVerse-LocalResNet-v3** | `artifacts/local_resnet_v3/model.pt` | `9BE5FF49724110B3BE1483EAA130A6155DDA30A96432F98BFBE1F917F62A0C3E` | Exact Match |
| **ClimResCNN** (incumbent) | `artifacts/model.pt` | `1EBA8C5C2F09AA83F98B071872296EAE94C83BF255C48216874DB00EEAF1B208` | Exact Match |

---

## 3. Vite Production Bundle Comparison (Pre- vs Post-Phase 1)

| Metric | Pre-Phase-1 Baseline | Post-Phase-1 | Change |
|---|---|---|---|
| Entry JS bundle (`dist/assets/index-*.js`) | `2,043.14 kB` (`572.00 kB` gzip) | **`142.92 kB`** (`46.12 kB` gzip) | **-93.0% (-1,900.22 kB)** |
| Unused `three` / `@types/three` packages | Installed (`^0.187.0`) | **Removed (`npm uninstall`)** | `-7` npm packages |
| Orphaned 3D/duplicate files | `5` unused `.tsx` files + `indiaGeo` 3D exports | **Deleted cleanly** | Zero dead code |
| Route-split lazy pages | `0` (all 9 eager) | **`8` lazy pages + lazy `ExportDialog` + dynamic `jsPDF`** | Non-Overview chunks `2.31`–`37.30 kB` |
| Isolated static chunks | None | `india-cartography` `757.92 kB` (`190.37 kB` gzip), `charts-vendor` `418.13 kB`, `pdf-vendor` `391.39 kB`, `canvas-vendor` `201.42 kB`, `react-vendor` `196.74 kB` | Cartography & export deferred cleanly |

*Note:* Vite still emits a single `>500 kB` advisory exclusively on `india-cartography-*.js` (`757.92 kB` raw / `190.37 kB` gzip) because it bundles the complete DataMeet `Admin2` TopoJSON geometry untouched to preserve territorial accuracy.

---

## 4. Regression Fixes Applied During Phase 1 Verification

1. **Direct Test Invocation Compatibility (`backend/api.py`):** During full `pytest tests -v` verification, `tests/test_regression_fixes.py::test_run_id_endpoints_return_503_on_db_outage` caught `api.remove_simulation(1)` lacking default `request: Request = None`. Restored default `request: Request = None` while guarding with `if is_auth_required(): raise HTTPException(401)` when unauthenticated HTTP calls arrive without a `Request`.
2. **Lifecycle Integration Test Timing (`dashboard/src/__tests__/lifecycle.test.tsx`):** Under full parallel suite execution, rendering the full `<App />` across 3 mocked async simulations hovered right around Vitest's `5,000 ms` default (`5,073 ms` in pre-timeout run). Raised that specific test timeout to `15,000 ms` without relaxing any DOM assertions.
3. **GitHub Actions Multi-Line Python Flag (`ci.yml`):** Replaced indented multi-line `python -c "..."` strings in [ci.yml](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/.github/workflows/ci.yml) with single-line `python -c` statements to prevent YAML indentation syntax errors on Linux runners.

---

## 5. Checks Not Executed in Local Windows Environment

- **`docker build` / container run:** Blocked locally because `docker` CLI is not installed on the Windows host.
- **GitHub Actions remote runner execution:** Workflow `.github/workflows/ci.yml` is staged locally and syntactically audited, awaiting commit/push when approved.
- **Live external Redis rate-limit server & live S3 upload:** Verified with mocked Redis pipeline & outage simulation in pytest (`test_phase1_stabilization.py`) and benchmarked locally via `LocalArtifactObjectStore` (`REDIS_URL` and `MONSOONVERSE_S3_BUCKET` not provisioned in `.env`).
