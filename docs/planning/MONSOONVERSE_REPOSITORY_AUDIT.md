# MONSOONVERSE — FORENSIC REPOSITORY AUDIT

**Audit Date:** 2026-11-28  
**Authoritative Blueprint Compared Against:** `MONSOONVERSE_MASTER_IDEA.md` (v1.0, 28 Nov 2026)  
**Active Repository Path:** `Yugaantar-Track2/MonsoonVerse`  
**Audit Method:** Read-only source inspection, live build/test execution, Git history/worktree inspection, and API/database verification (zero edits to existing source files).

---

## 1. Git & Working-Tree Forensic State

| Field | Observed Value |
|---|---|
| **Active Branch** | `feature/conversational-location-explorer` |
| **HEAD Commit** | `5e3bcae` (`5e3bcaed14465e7452826bea60af91371b777e78`) — `docs(release): finalize release verification matrix and audit gate reports` |
| **Relation to `release/final-integration`** | Identical commit (`git log release/final-integration..feature/conversational-location-explorer` is empty); all post-release features reside cleanly as uncommitted working-tree changes. |
| **Remote Tracking (`origin`)** | `origin/main` (`b423298`), `origin/feat/neon-persistence` (`b423298`), `origin/improve/forecast-skill-and-readiness` (`07bf094`), `origin/research/operation-70-70` (`f368871`). Active `feature/conversational-location-explorer` and `release/final-integration` have no upstream tracking branch yet. |
| **Linked Worktree** | `maintenance/claude-bugfixes` at `C:/Users/gokul/MonsoonVerse-BackendAudit` (`f368871`) |
| **Local Branches** | `main`, `feat/neon-persistence`, `improve/forecast-skill-and-readiness`, `qa/monsoonverse-100-percent`, `completion/mission-100`, `research/operation-70-70`, `ui/dashboard-spec-completion`, `release/final-integration`, `feature/conversational-location-explorer`, `maintenance/claude-bugfixes` |
| **Working Tree Changes** | **39 modified tracked files** (`dashboard/index.html`, `package.json`, `package-lock.json`, `tailwind.config.js`, `src/App.tsx`, components/pages/services/styles/types, `reports/dashboard_browser_qa.json`) + **untracked assets** (`ConversationalWeatherExplorer.tsx`, `ForecastSceneHost.tsx`, `LivingMonsoonField3D.tsx`, `AnimatedNumber.tsx`, `dashboard/src/data/*`, `indiaGeo.ts`, `locationGridMapper.ts`, `locationParser.ts`, `rollingTimeline.ts`, 4 Vitest suites, 14 audit/verification reports under `reports/`). |

**Critical Preservation Rule:** Uncommitted work on `feature/conversational-location-explorer` implements the Ink Black × Silverglass × Electric Lime 2D visual redesign, DataMeet `Admin2.shp` (`CC BY 4.0`) Lambert Conformal Conic India map reconstruction, Offline Conversational Location Explorer (`72` cities), 3D scene disconnection from `ForecastStudioPage`, and the Rolling 10-Day Local Calendar Timeline. Nothing may be reset, cleaned, or committed without explicit review.

---

## 2. Existing Architecture Inventory

```mermaid
flowchart LR
  UI["React 18 + TypeScript + Vite (dashboard/, 9 pages)"]
  API["FastAPI Monolith (backend/api.py, serve.py :8000)"]
  ML["PyTorch CPU Predictors (ml/local_resnet_v3 and ml/)"]
  ART["Local Artifacts and Eval JSONs (artifacts/, reports/, data_pipeline/)"]
  NEON["Neon PostgreSQL (backend/db.py, psycopg/pg8000)"]

  UI -- "Vite proxy / REST JSON" --> API
  API --> ML
  ML --> ART
  API -- "SQL (%s parameterized)" --> NEON
```

- **Frontend (`dashboard/`):** React `18.3.1`, TypeScript `5.6.3`, Vite `5.4.11`, Tailwind CSS `3.4.15`, Recharts `2.13.3`, `d3-geo` `3.1.2`, `topojson-client` `3.1.0`, `jspdf` `4.2.1`, `lucide-react` `0.460.0`. (Note: `three` `^0.187.0` and `@types/three` remain in `dashboard/package.json` despite 3D removal from `ForecastStudioPage.tsx`.)
- **Navigation (`dashboard/src/components/Sidebar.tsx`):** 9 pages — `Overview`, `Forecast Studio`, `Scenario Lab`, `Impact Explorer`, `Saved Simulations`, `Model Performance`, `Data & Methodology`, `System Status`, `Settings`. *(Note: root `README.md` L37 still cites older page names `Spatial Analytics` / `Region Comparison`.)*
- **Backend (`serve.py`, `backend/`):** FastAPI (`1.0.0`), synchronous PyTorch CPU inference (`LocalResNetV3Predictor` / `MonsoonPredictor`), `backend/validation.py` (`20 MB` cap, `MAX_STEPS = 14`, strict tensor & finite JSON validation), `backend/db.py` (dual `psycopg`/`pg8000` driver with offline fallback).
- **Database (`db/schema.sql`):** Single table `simulation_runs` (`id`, `created_at`, `scenario`, `window_id`, `window_label`, `doy_sincos`, `steps`, `inference_ms`, `regional_summary` JSONB, `anomalies` JSONB, `name`, `model_version`, `configuration` JSONB, `notes`) with 2 indexes on `created_at` and `(scenario, created_at)`. No PostGIS, no auth/user tables, no provider/observation/forecast tables.

---

## 3. Feature & Capability Audit Matrix (Against `MONSOONVERSE_MASTER_IDEA.md`)

Statuses assigned strictly from observed source files and test runs: `VERIFIED COMPLETE` | `PARTIALLY IMPLEMENTED` | `IMPLEMENTED BUT UNVERIFIED` | `NOT IMPLEMENTED` | `BLOCKED`.

> **Summary Totals (Pre-Phase-1 Baseline):** Across the 20 long-term capabilities, **0** meet the full North Star `VERIFIED COMPLETE` bar, **10** are `PARTIALLY IMPLEMENTED` (#2, #3, #4, #6, #7, #8, #9, #10, #19, #20), and **10** are `NOT IMPLEMENTED` (#1, #5, #11, #12, #13, #14, #15, #16, #17, #18). Foundational platform components and cross-cutting production requirements are audited separately below.

### Cross-Cutting Platform & Baseline Engineering Requirements

| Requirement / Baseline Asset | Status | Evidence & File Paths | Gap / Notes |
|---|---|---|---|
| **Historical Deterministic AI Rollout (`/simulate`)** | `VERIFIED COMPLETE` | `backend/api.py`, `ml/local_resnet_v3/inference.py`, `tests/test_api.py`, `monsoon_r1.schema_validator` | `32` pytest pass; deterministic `1..14` step CPU inference (~50 ms core / ~113 ms HTTP). *(Note: sync PyTorch call blocks FastAPI async loop — targeted in Phase 1.)* |
| **Promoted Baseline Model (`MonsoonVerse-LocalResNet-v4`)** | `VERIFIED COMPLETE` | `artifacts/local_resnet_v4/{model.pt,manifest.json,norm_stats.json}`, `backend/model_loader.py` | SHA-256 `5773532aca4b9d59f335aa6e547f3f19ba6ff685ea028ac27f7e6d4d3edfa6f4`; `313,030` params; **`dilations=[1,2,4,1]`** in `manifest.json` & `ckpt['model_config']` (reconciling `ml/local_resnet_v3/model.py` L57 `(1,2,2,1)` default and `MONSOONVERSE_MASTER_IDEA.md` L729 stale reference). |
| **2D India Cartography (DataMeet `CC BY 4.0`)** | `VERIFIED COMPLETE` | `dashboard/src/utils/indiaGeo.ts`, `dashboard/src/data/indiaStatesTopo.json`, `dashboard/src/components/ForecastMap.tsx`, `src/__tests__/indiaGeo.test.ts` | Lambert Conformal Conic projection (`d3-geo`), 28 states + 8 UTs (`Code 38` Ladakh), 32×36 grid alignment. |
| **Rolling 10-Day Local Calendar Timeline** | `VERIFIED COMPLETE` | `dashboard/src/utils/rollingTimeline.ts`, `ForecastPlaybackControls.tsx`, `ForecastControls.tsx`, `src/__tests__/rollingTimeline.test.tsx` (`10` tests pass) | Calendar-field math (`addCalendarDays`), midnight timer + `visibilitychange`/`focus`/15s poll, preserves `SavedSimulationRun.created_at`. |
| **Neon Persistence (`simulation_runs` CRUD)** | `PARTIALLY IMPLEMENTED` | `backend/db.py`, `db/schema.sql`, `SavedSimulationsPage.tsx`, `tests/test_db.py` | Parameterized SQL (`%s`) + offline dormancy work, but lacks pooling (Neon `-pooler` vs app pool), user ownership, and Postgres RLS. |
| **Authentication, RBAC & RLS** | `NOT IMPLEMENTED` | `backend/api.py`, `db/schema.sql` | Unauthenticated write endpoints (`POST`/`PATCH`/`DELETE` `/api/simulations`), no JWT/OIDC verification, no user ownership/RLS. |
| **API Rate Limiting** | `NOT IMPLEMENTED` | `backend/api.py` | Zero throttling on expensive `/simulate` or DB write routes. |
| **Continuous Integration (GitHub Actions)** | `NOT IMPLEMENTED` | `.github/workflows/` absent | Zero automated backend/frontend/security CI workflows. |
| **Vercel Static Dashboard + Full-Stack Env** | `PARTIALLY IMPLEMENTED` | `dashboard/vercel.json`, `dashboard/vite.config.ts` | Local Vite proxies `:8000`; Vercel SPA has no `VITE_API_BASE_URL` backend, and JS chunk is `2.04 MB` (`>500 kB`) with unused `three` deps. |
| **Production Docker Image Execution** | `BLOCKED` | `Dockerfile` (non-root `appuser`, `torch>=2.6.0`) | `docker` CLI unavailable on Windows host (`Get-Command docker` empty). |
| **Raw Training NetCDF Availability (`india_climate_train.nc`)** | `BLOCKED` | `.gitignore`, `data_pipeline/metadata.json` (`2005-01-01..2021-12-31`, `6,209` days) | `.nc` dataset is absent from workspace (`.gitignore`d external asset); retraining from raw NetCDF requires re-attaching source `.nc`. |

### 20 Flagship & Integrated Capabilities (Blueprint §3–§4 Scope)

| # | Capability | Status | Observed Implementation / Evidence | Gap vs Master Blueprint |
|---|---|---|---|---|
| 1 | **Weather Intelligence** | `NOT IMPLEMENTED` | Offline sample ERA5 simulator only (`api.py`, `ForecastStudioPage.tsx`) | No live station observations, no hourly/daily operational NWP weather, no real-time sunrise/AQI/alert feeds. |
| 2 | **AI Forecasting Engine** | `PARTIALLY IMPLEMENTED` | `LocalResNet-v4`, `v3`, incumbent `ClimResCNN` (`model_loader.py`), `inference.py` | Offline 1°×1° historical ERA5 rollout works; lacks live NWP ingestion, multi-model synthesis, bias correction, probabilistic ensembles, and post-processing registry. |
| 3 | **Monsoon Intelligence** | `PARTIALLY IMPLEMENTED` | 6 monsoon sub-regions (`REGIONS` in `api.py`), `tp`/`tcwv`/wind visualization | Missing onset/withdrawal onset criteria, active/break spells, climatological anomaly normals (e.g. 1991–2020), depression tracks, and crop-calendar breakdown. |
| 4 | **Extreme Event Intelligence** | `PARTIALLY IMPLEMENTED` | Heavy-rain cells (`>=10 mm/d`), persistent streaks, unvalidated heat-stress proxy (`ImpactExplorerPage.tsx`, `impact/impact_metrics.py`) | Missing official IMD warnings ingestion, cyclone cone/tracks, hazard-exposure-vulnerability separation, river/terrain flood context, and event timelines. |
| 5 | **Agricultural Climate Intelligence** | `NOT IMPLEMENTED` | None beyond generic regional rain/temp stats | No crop calendars, crop-stage stress profiles, soil moisture/NDVI layers, irrigation timing, or official IMD agromet advisories. |
| 6 | **Climate Digital Twin** | `PARTIALLY IMPLEMENTED` | Interactive 2D India map (`ForecastMap.tsx`), `GridCellInspector.tsx`, 6 ERA5 fields, zoom/pan, city pins | Atmosphere-only 1°×1° grid; missing terrain/DEM overlay, rivers/basins, land cover, exposure assets, soil, ocean/AQ layers, and multi-provider time sync. |
| 7 | **Historical Climate Research** | `PARTIALLY IMPLEMENTED` | `data_pipeline/metadata.json`, 3 bundled sample windows (`sample_windows.npz`), CSV/JSON/PDF export (`exporters.ts`) | Users cannot query 1950–present ERA5/ERA5-Land time series, arbitrary historical periods, trend significance, or DOI-cited bulk subsets. |
| 8 | **Climate AI Assistant** | `PARTIALLY IMPLEMENTED` | Deterministic offline regex/lexicon `parseLocationQuery` (`locationParser.ts`), `locationGridMapper.ts`, `ConversationalWeatherExplorer.tsx` | Parses 72 Indian cities + decimal coords and reads model rollout offline; **no LLM reasoning**, no multi-turn RAG over bulletins/docs, no multi-source tool routing. |
| 9 | **Forecast Verification & Model Intelligence** | `PARTIALLY IMPLEMENTED` | `ModelPerformancePage.tsx`, `evaluation/{evaluate,ten_day_eval,score_optimizer_70}.py`, `reports/validation_results.json` | Strong offline Protocol A evaluation (`RMSE`, `CSI`, `Anti-Blur`, `Causality`, `p05–p95` empirical bands); lacks continuous forecast-vs-observation matching (`IMD`/`ERA5T`), Brier/CRPS, and live leaderboard. |
| 10 | **Uncertainty & Probability Intelligence** | `PARTIALLY IMPLEMENTED` | Empirical historical validation error bands (`uncertainty_bands.json`) | Point deterministic output only (`model.eval()`); no calibrated ensembles, threshold exceedance probabilities, or reliability calibration. |
| 11 | **Intelligent Alerts & Early Warning** | `NOT IMPLEMENTED` | UI toast notifications (`NotificationToast.tsx`) only | No user alert subscriptions, warning threshold engine, deduplication, official-warning ingestion, consent/audit log, or delivery channels. |
| 12 | **Hydrology & Water Intelligence** | `NOT IMPLEMENTED` | Explicit disclaimer in `ImpactExplorerPage.tsx` (rain proxy != flood) | No CWC telemetry, river gauges, basin boundaries, reservoir levels, or calibrated hydrological models. |
| 13 | **Ocean & Coastal Intelligence** | `NOT IMPLEMENTED` | None (32×36 domain merely covers atmospheric columns over sea; zero ocean physics) | No SST/waves/currents/sea level (`CMEMS`), storm surge, or IMD port/coastal/fishermen bulletins. |
| 14 | **Air Quality & Atmospheric Composition** | `NOT IMPLEMENTED` | None | No PM2.5/PM10/O3/NO2/AQI (`OpenAQ`/`CPCB`), fire hotspots (`NASA FIRMS`), or smoke transport layers. |
| 15 | **Weather Nowcasting** | `NOT IMPLEMENTED` | None | No radar/satellite cells, lightning feeds, optical-flow/ML cell tracking, or 0–6h severe storm updates. |
| 16 | **Climate Change & Future Scenarios** | `NOT IMPLEMENTED` | None | No CMIP6 SSP ensemble projections, long-term warming/precip change stats, or adaptation indicators. |
| 17 | **Impact & Exposure Intelligence** | `NOT IMPLEMENTED` | Unvalidated 1°×1° rain/heat grid indices (`impact/impact_metrics.py`) | No population, cropland, road/rail, hospital, school, or critical-infrastructure exposure intersection. |
| 18 | **Climate Event Investigation** | `NOT IMPLEMENTED` | None | No searchable cyclone/flood/heatwave archive, analogue engine, or unified bulletin+radar+reanalysis dossiers. |
| 19 | **Scenario & Decision Simulator** | `PARTIALLY IMPLEMENTED` | `ScenarioLabPage.tsx`, `ScenarioComparison.tsx`, `warm_ocean`/`monsoon_stall`/custom perturbation + custom JSON sandbox | Working deterministic counterfactual 1° atmospheric sandbox (`ScenarioLabPage`); lacks exposure-linked scenario impacts and Monte Carlo/ensemble experiments from Blueprint §4 #19. |
| 20 | **Developer & Research Workspace** | `PARTIALLY IMPLEMENTED` | FastAPI OpenAPI docs, R1 JSON/b64 `/simulate` contract, CSV/JSON/PNG/PDF exports (`ExportDialog.tsx`) | Missing versioned public `/v1` API, scoped user API keys, rate quotas, webhooks, Zarr/COG/NetCDF export, and provider SLA telemetry. |

---

## 4. Test, Build, Security & Performance Findings

### Live Verification Snapshot (Executed 2026-11-28)
- **Backend tests (`pytest tests -q`):** `32 passed in 24.39s` (`0` failed, `0` skipped).
- **Dashboard TypeScript (`npx tsc --noEmit`) & Production Build (`vite build`):** Passed (`2609` modules transformed; JS bundle `dist/assets/index-WE1gL75u.js` = `2,043.14 kB` / `572.00 kB` gzip).
- **Dashboard Unit Tests (`npm test -- --run`):** `7` test files passed, **`43/43` tests passed** (`climateDisplay`, `indiaGeo`, `locationExplorer`, `rollingTimeline` [10 tests], `components`, `lifecycle`, `immersive3D`).
- **Live HTTP Servers:** Verified `http://127.0.0.1:8000/health` returns `{"status":"ready","model_name":"MonsoonVerse"}` and `http://127.0.0.1:5173` returns HTTP `200`.
- **Checksums Verified Unchanged:**
  - `artifacts/local_resnet_v4/model.pt`: `5773532ACA4B9D59F335AA6E547F3F19BA6FF685EA028AC27F7E6D4D3EDFA6F4`
  - `artifacts/local_resnet_v3/model.pt`: `9BE5FF49724110B3BE1483EAA130A6155DDA30A96432F98BFBE1F917F62A0C3E`
  - `artifacts/model.pt` (`ClimResCNN`): `1EBA8C5C2F09AA83F98B071872296EAE94C83BF255C48216874DB00EEAF1B208`
- **Prior Browser QA Scripts (2026-11-27 post final source edit):** `verify_location_feature.mjs` (0 console/page/HTTP errors, 0 Axe violations, 0 overflow across desktop/tablet/mobile) and `verify_2d_all9_screenshots.mjs` (0 Axe violations across all 9 pages, 0/63 overflow matrix failures across 360px–1920px, 7/7 exports succeeded). *(An older harness script `verify_release_gate.mjs` hit a 10s timeout waiting for `Scenario Lab PNG` html2canvas download in an earlier run.)*

### Security Findings
1. **Unauthenticated Write Endpoints (`backend/api.py` L223–313):** `POST`, `PATCH`, and `DELETE` on `/api/simulations` have no authentication, ownership, or tenant checks. Anyone reaching the API can modify or delete saved runs.
2. **No Rate Limiting or Anti-Fan-Out Guard:** Neither FastAPI nor DB endpoints throttle repeated heavy `/simulate` calls (`14`-step rollouts) or DB queries.
3. **Permissive Wildcard Potential via `ALLOWED_ORIGINS` & Missing Security Headers:** `ALLOWED_ORIGINS` parses CSV safely, `allow_credentials=False`, but there are no `CSP`, `X-Content-Type-Options`, or `Strict-Transport-Security` middleware headers defined in FastAPI or `dashboard/vercel.json`.
4. **Secret Handling (Good Baseline):** `.env` holds only `DATABASE_URL`, is gitignored, and zero secrets are committed or leaked into browser bundles (`dashboard/`).

### Performance & Technical Debt Findings
1. **Event-Loop Blocking Inference (`backend/api.py` L67–101):** `simulate_endpoint` is `async def` yet invokes CPU-bound PyTorch `_PREDICTOR.predict_rollout(...)` directly on the asyncio event loop thread instead of `starlette.concurrency.run_in_threadpool` or a worker queue, blocking concurrent HTTP requests (~50–120 ms each).
2. **Uncached Connection-Per-Request DB Pattern (`backend/db.py` L113–141):** Every API query opens and closes a fresh TLS TCP socket to Neon PostgreSQL (`_connect()`), adding latency on `/api/simulations` and `/api/system-status`; needs `psycopg_pool` (with serverless-friendly pooling) once moving beyond MVP.
3. **Oversized Frontend Bundle (`2,043.14 kB`):** `vite build` triggers chunk size warnings (`>500 kB`) due to `three`, `jspdf`, `recharts`, and `indiaStatesTopo.json` (`758 KB`) landing in a single bundle without `React.lazy` route splitting or manual rollup chunking.
4. **Dead / Unreferenced Legacy Files (`dashboard/`):** `LivingMonsoonField3D.tsx`, `ForecastSceneHost.tsx`, `IndiaGridMap.tsx`, `ImpactExplorer.tsx`, `SavedSimulations.tsx`, plus unused `"three"` & `"@types/three"` runtime dependencies inflate install/maintenance footprint after the 2D refinement decision.
5. **Stale Documentation Strings:** `MONSOONVERSE_MASTER_IDEA.md` L729 cites `dilations [1, 2, 2, 1]` for `LocalResNet-v4` whereas `artifacts/local_resnet_v4/manifest.json` proves `[1, 2, 4, 1]`; `README.md` L37 references removed/renamed page titles (`Spatial Analytics`, `Region Comparison`).
6. **Physical Constraint Preserved (`monsoon_stall` `2/13`):** Protocol A causality deficit `-1.59` pts is a physics/variable limitation (6 surface channels only; no upper-air 850/500/200 hPa geopotential/moisture fields), documented honestly in `docs/SCIENTIFIC_LIMITATIONS.md`.
