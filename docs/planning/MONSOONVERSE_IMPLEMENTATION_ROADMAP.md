# MONSOONVERSE — MASTER IMPLEMENTATION ROADMAP

**Horizon:** Phases 0 → 8 (All 8 Flagship Systems + 12 Integrated Capabilities delivered within one unified platform architecture)  
**Guiding Constraint:** Every phase preserves the verified `MonsoonVerse-LocalResNet-v4` baseline (`65.56/70`, SHA-256 `5773532aca4b9d59f335aa6e547f3f19ba6ff685ea028ac27f7e6d4d3edfa6f4`), official R1 `/health` & `/simulate` contracts, offline CPU testability, and uncommitted `feature/conversational-location-explorer` work.

---

## Critical-Path Dependency Chain

```mermaid
flowchart LR
  P0["Phase 0: Audit and Baseline (Complete)"] --> P1["Phase 1: Foundation, Contracts, Storage and Cleanup"]
  P1 --> P2["Phase 2: Live Weather and Verification (#1, #2, #9, #10)"]
  P2 --> P3["Phase 3: Monsoon and Extremes (#3, #4, #18)"]
  P1 --> P4["Phase 4: Hydrology and Agriculture (#5, #12)"]
  P2 --> P5["Phase 5: Earth Twin MapLibre, EO, Ocean, AQ and Nowcast (#6, #13, #14, #15, #17)"]
  P1 --> P6["Phase 6: Climate Research and CMIP6 Scenarios (#7, #16, #19)"]
  P2 --> P7["Phase 7: AI Assistant, Alerts and Developer API (#8, #11, #20)"]
  P3 --> P7
  P4 --> P7
  P5 --> P8["Phase 8: Production Hardening and Global Expansion"]
  P6 --> P8
  P7 --> P8
```

---

## Capability-to-Phase Traceability Matrix (All 20 Capabilities)

| # | Capability | Baseline Status (Phase 0) | Target Delivery Phases |
|---|---|---|---|
| 1 | **Weather Intelligence** | Historical sim only | Phase 2 (live obs + 7–10d forecasts), Phase 8 (global) |
| 2 | **AI Forecasting Engine** | `LocalResNet-v4` offline sim | Phase 1 (async pool), Phase 2 (NWP comparison + bias corr), Phase 5 (nowcast ML) |
| 3 | **Monsoon Intelligence** | Static regional stats | Phase 3 (onset/withdrawal, active/break, climatology anomalies, bulletins) |
| 4 | **Extreme Event Intelligence** | Unvalidated heavy-rain/heat proxy | Phase 3 (official IMD warnings, cyclone tracks, thresholds), Phase 5 (exposure) |
| 5 | **Agricultural Climate Intelligence** | Not implemented | Phase 4 (crop calendars, moisture/NDVI, IMD agromet bulletins) |
| 6 | **Climate Digital Twin** | 2D India SVG (6 ERA5 fields) | Phase 1 (cleanup), Phase 5 (MapLibre GL, terrain, EO, basins, exposure layers) |
| 7 | **Historical Climate Research** | 3 sample windows + CSV/PDF | Phase 6 (ERA5/ERA5-Land subsetting, extremes stats, DOI citations) |
| 8 | **Climate AI Assistant** | Offline regex parser (`72` cities) | Phase 1 (extensible location service), Phase 7 (grounded LLM + typed citation tools) |
| 9 | **Forecast Verification & Model Intelligence** | Static Protocol A JSON | Phase 2 (live valid-time obs matching), Phase 3 (Trust Center MVP), Phase 8 (continuous SLOs) |
| 10 | **Uncertainty & Probability Intelligence** | Empirical `p05–p95` bands | Phase 2 (ECMWF/GEFS ensemble spread, threshold exceedance, Brier/reliability) |
| 11 | **Intelligent Alerts & Early Warning** | Client UI toast only | Phase 3 (official warning ingestion), Phase 7 (user rules, consent, audit, delivery) |
| 12 | **Hydrology & Water Intelligence** | `NOT IMPLEMENTED` | Phase 4 (CWC gauges, basin rainfall, flood thresholds) |
| 13 | **Ocean & Coastal Intelligence** | `NOT IMPLEMENTED` | Phase 5 (CMEMS SST/waves/currents, IMD marine/port warnings) |
| 14 | **Air Quality & Atmospheric Composition** | `NOT IMPLEMENTED` | Phase 5 (OpenAQ/CPCB PM2.5/AQI + FIRMS smoke context) |
| 15 | **Weather Nowcasting** | `NOT IMPLEMENTED` | Phase 5 (radar/satellite/lightning feeds + validated tracking) |
| 16 | **Climate Change & Future Scenarios** | `NOT IMPLEMENTED` | Phase 6 (CMIP6 SSP ensembles + multi-decadal statistics) |
| 17 | **Impact & Exposure Intelligence** | `NOT IMPLEMENTED` (`impact/` unvalidated grid proxies only) | Phase 5 (licensed population/cropland/infrastructure exposure overlay) |
| 18 | **Climate Event Investigation** | `NOT IMPLEMENTED` | Phase 3 (historical hazard archive), Phase 6 (analogue studies & dossiers) |
| 19 | **Scenario & Decision Simulator** | `PARTIALLY IMPLEMENTED` (atmospheric counterfactuals only) | Preserved & extended in Phase 6 (exposure-linked & ensemble scenarios) |
| 20 | **Developer & Research Workspace** | OpenAPI + CSV/JSON/PDF export | Phase 1 (auth/keys), Phase 6 (Zarr/NetCDF/COG exports), Phase 7 (public API/webhooks) |

---

## Detailed Phase Breakdown

### Phase 0 — Repository Audit & Baseline Lock *(Completed in this deliverable set)*
- **Goals:** Forensic baseline audit, test/build verification, checkpoint preservation, provider terms audit, ADRs.
- **Exit Gate:** Deliverables A–E reviewed; `model.pt` (`5773532a...`), `LocalResNet-v3`, `ClimResCNN`, and uncommitted `feature/conversational-location-explorer` changes intact.

---

### Phase 1 — Shared Platform Foundation, Auth & Technical Debt Stabilization
- **Goals:** Establish canonical time/location/provenance contracts, clean dead 3D code, enable async inference & pooling, add auth/RBAC, stand up object store & worker scaffold.
- **Dependencies:** Phase 0 exit gate; confirmation of Neon PostGIS test + S3/R2 object-storage + Redis target accounts.
- **Main Components:**
  - `backend/core/`: Canonical Pydantic schemas (`TemporalClass`, `ProvenanceMeta`, `LocationRef`), `run_in_threadpool` wrapper on `/simulate`, `psycopg_pool`, Redis rate limiter (`slowapi`/custom token bucket), structured logging.
  - `backend/adapters/base.py`: `ProviderAdapter` interface + `ingestion_runs` status tracker.
  - `workers/`: Containerized Python job runner + Redis queue.
  - **Code Cleanup:** Remove unused `three` / `@types/three`, `ForecastSceneHost.tsx`, `LivingMonsoonField3D.tsx`, `IndiaGridMap.tsx`, `ImpactExplorer.tsx`, `SavedSimulations.tsx`; split Vite bundle chunks (`<500 kB`); fix stale `README.md` page references.
  - **CI/CD:** `.github/workflows/ci.yml` (`pytest`, `tsc`, `vitest`, `vite build`, `pip-audit`, `npm audit`, secret scan).
- **Database Changes:** Enable `postgis` on Neon (verified via benchmark test); add `users`, `api_keys`, `audit_logs`, `providers`, `datasets`, `dataset_versions`, `ingestion_runs`, `geographic_features`, `user_locations`, `citations`.
- **APIs & Datasets:** Local DataMeet `Admin2` states/districts loaded into `geographic_features`; bundled `72` Indian cities seeded as initial gazetteer alongside boundary spatial joins.
- **ML Requirements:** Keep `/simulate` R1 byte-identical; register `v4`, `v3`, and `incumbent` in `model_versions`.
- **Frontend Requirements:** Add TanStack Query + Zod boundary validation, global `Source & Provenance` drawer, shared `TimeHorizon` state separating `observation`/`forecast`/`historical_replay`, `VITE_API_BASE_URL` configuration & health banner, route lazy loading.
- **Testing:** Unit tests for schema contracts, RLS/auth permissions, threadpool `/simulate` concurrency, bundle-size budget check, CI workflow run.
- **Acceptance Criteria:** Auth protects `/api/simulations` writes while keeping offline/public read modes clean; `.js` main chunk `<500 kB` gzipped <200 kB; zero `three` bundle; CI green.
- **Risks & Complexity:** Medium — Schema migration & Vercel-to-API CORS/env parity.
- **External Infrastructure:** Hosted container runtime for FastAPI/workers, Redis instance, S3-compatible bucket, OIDC provider (e.g. Clerk/Auth0/Supabase Auth).

---

### Phase 2 — Operational Weather & Forecast Trust Center MVP *(COMPLETE — 2026-11-28)*
- **Goals:** Deliver real-time weather & multi-model forecasts (#1, #2) and automated verification (#9, #10) without conflating historical simulations with live weather.
- **Status:** **COMPLETE** (see `PHASE_2_IMPLEMENTATION_REPORT.md`, `PHASE_2_PROVIDER_INTEGRATION_REPORT.md`, `PHASE_2_SCIENTIFIC_VALIDATION_REPORT.md`, `PHASE_2_FORECAST_TRUST_CENTER_REPORT.md`, `PHASE_2_TEST_AND_REGRESSION_REPORT.md`, and `PHASE_2_BLOCKERS_AND_DEPLOYMENT_REQUIREMENTS.md`).
- **Delivered Components:** Provider adapters (`imd_adapter.py`, `noaa_gfs_adapter.py`, `ecmwf_adapter.py`, `open_meteo_adapter.py` + `grib2_simple.py`), `weather_service.py`, `forecast_trust.py`, `weather_store.py`, `weather_routes.py`, Neon migration `003_phase2_operational_weather_trust.sql`, and frontend `OperationalWeatherPage.tsx` + `ForecastTrustCenterPage.tsx`.
- **Phase 3 Prerequisites:** Live IMD API credentials + static public IP whitelist for official district/subdivision warnings & AWS observations; Linux container worker with `eccodes`/`cfgrib` for full ECMWF Open Data decoding and 20+ matched observation-forecast pairs to unlock `VERIFIED` status.

---

### Phase 3 — Monsoon & Extreme-Event Intelligence *(COMPLETE — 2026-11-28)*
- **Goals:** Build India-first monsoon domain intelligence (#3), authoritative hazards/warnings (#4), and event history archive (#18).
- **Status:** **COMPLETE** (see `PHASE_3_IMPLEMENTATION_REPORT.md`, `PHASE_3_MONSOON_SCIENCE_REPORT.md`, `PHASE_3_EXTREME_EVENT_REPORT.md`, `PHASE_3_PROVIDER_AND_DATA_REPORT.md`, `PHASE_3_SCIENTIFIC_VALIDATION_REPORT.md`, `PHASE_3_TEST_AND_REGRESSION_REPORT.md`, and `PHASE_3_BLOCKERS_AND_LIMITATIONS.md`).
- **Delivered Components:** `monsoon_contracts.py`, `monsoon_science.py`, `extreme_events.py`, `monsoon_service.py`, `monsoon_routes.py`, Neon migration `004_phase3_monsoon_extreme_events.sql`, and frontend `MonsoonIntelligencePage.tsx` + `ExtremeEventsPage.tsx`.
- **Phase 4 Prerequisites:** Provision IMD portal credentials + static IP for official bulletins/warnings/cyclones; ingest 30-year rainfall climatology (`IMD 0.25°` / `ERA5`) for anomalies & Gamma SPI; add Linux worker with `eccodes`/`cfgrib` for pressure-level IVT.
- **Acceptance Criteria:** Every warning displays issuer, issue time, expiry, and polygon; every monsoon anomaly names its exact baseline period & dataset type.
- **Risks & Complexity:** High — Aligning subdivision vs district boundary geometries across IMD & DataMeet cleanly.

---

### Phase 4 — Hydrology, Water & Agriculture Intelligence
- **Goals:** Connect atmospheric forecasts & rain anomalies to river basins (#12) and regional crop-stage decision context (#5).
- **Dependencies:** Phase 1 PostGIS basins/features + Phase 2/3 rain/temperature pipelines; CWC portal schema verification.
- **Main Components:** CWC / NWIC hourly river-level & discharge adapter, watershed rainfall aggregation & antecedent wetness (`API`), NASA POWER agro-meteorology adapter, crop calendar & stage vulnerability rules engine, IMD Agromet advisory scraper/ingest.
- **Database Changes:** `basins`, `river_gauges`, `hydrology_series`, `crop_profiles`, `crop_calendars`, `advisories`.
- **APIs & Datasets:** NWIC/CWC River Level & Discharge telemetry; IMD River Basin QPF & Agromet Advisory API; NASA POWER (daily 0.5°×0.625° solar/met); *Note: Do NOT depend on `ISRIC SoilGrids REST` (`paused/no-SLA`); evaluate static Cog/GeoTIFF download of SoilGrids or Indian soil maps.*
- **ML Requirements:** Evaluate calibrated rainfall-runoff / river-level anomaly baselines strictly against CWC gauge records before enabling predictive flood-stage curves.
- **Frontend Requirements:** New **Agriculture** workspace (crop selection, stage calendar, dry/wet spell risk, official agromet advisories) + Basin/River gauge layers inside `Earth Twin` & `Hazards`.
- **Testing:** Resolution-honesty UI checks (coarse satellite soil moisture cannot claim plot-level accuracy), missing-gauge fallback tests, agronomic disclaimer assertions.
- **Acceptance Criteria:** Crop outputs cite crop/stage/data timestamp/resolution; river views separate gauge danger threshold from model QPF estimates.
- **Risks & Complexity:** Medium-High — NWIC dataset update cadence variance across Indian states (live vs historical archives).

---

### Phase 5 — Earth Twin 2D Engine, Ocean, Air Quality, Nowcasting & Exposure
- **Goals:** Upgrade 2D map engine to `MapLibre GL JS` (+ `deck.gl` where profiled) uniting atmospheric, terrain, EO, ocean (#13), air quality (#14), nowcast (#15), and exposure (#17) layers (#6).
- **Dependencies:** Phase 1 object store + COG/tile serving; Phase 2/3 hazard feeds; Phase 4 basin geometries.
- **Main Components:** `MapLibre GL JS` canvas with tile/layer catalogue, Copernicus Marine (`CMEMS`) coastal/SST/waves adapter, IMD Marine/Port bulletins, OpenAQ v3 + CPCB (`data.gov.in`) AQI ingestion, NASA FIRMS fire hotspots, IMD radar/lightning nowcast ingestion, population/infrastructure exposure intersections in PostGIS.
- **Database Changes:** `layer_catalogue`, `aq_stations`, `marine_bulletins`, `exposure_layers`, `risk_products`.
- **APIs & Datasets:** Copernicus Marine Service (`copernicusmarine` NetCDF/Zarr), Copernicus Data Space (`Sentinel-2`/`3` NDVI/water extent via STAC/COG), OpenAQ v3 (`X-API-Key` + `/licenses`), CPCB/OGD India, NASA FIRMS (`MAP_KEY`), IMD Radar/Lightning & Marine APIs.
- **ML Requirements:** Nowcast precipitation advection + validation (`CSI`/`FAR` at +1h..+6h); spatial AQI interpolation must show station coverage gaps transparently rather than extrapolating uniformly across unmonitored rural districts.
- **Frontend Requirements:** Dedicated **Earth Twin** multi-layer 2D workspace (time slider, swipe/split compare, layer provenance drawer, legend & gap masks); interactive MapLibre migration of `ForecastMap` preserving all accessibility/keyboard inspect parity.
- **Testing:** MapLibre keyboard accessibility + `axe-core` WCAG 2.1 AA regression, tile caching latency tests, station gap rendering tests.
- **Acceptance Criteria:** Zero 3D dependencies in Forecast Studio/Earth Twin; layers render smoothly with attribution, resolution, and missing-data masks at 360px–1920px viewports.
- **Risks & Complexity:** High — Managing satellite/EO quota budgets and COG tile performance.
- **External Infrastructure:** Dedicated tile server (`titiler` or equivalent container), larger S3/R2 storage tier for Sentinel/radar rasters.

---

### Phase 6 — Historical Climate Research, Projections & Decision Lab
- **Goals:** Power reproducible historical research (#7), future CMIP6 climate scenarios (#16), event dossiers (#18), and exposure-coupled counterfactual experiments (#19).
- **Dependencies:** Phase 1 S3 `Zarr`/`Parquet` pipeline; Phase 5 exposure layers.
- **Main Components:** Asynchronous research job runner (ERA5 / ERA5-Land `0.1°` hourly/monthly subsetting, extreme-value return periods, Sen's slope trend estimation with CIs), CMIP6 SSP scenario catalogue (`CDS` / `ESGF`), enhanced Scenario Lab (`LocalResNet-v4` counterfactuals + exposure delta), reproducible DOI-cited dataset export (`NetCDF`, `COG`, `Zarr`, `Parquet`, `CSV`).
- **Database Changes:** `research_jobs`, `climate_projection_summaries`, `event_dossiers`.
- **APIs & Datasets:** Copernicus CDS ERA5 & ERA5-Land (`CC BY 4.0`), Copernicus/ESGF CMIP6 SSP1-2.6/2-4.5/5-8.5, IMD historical gridded rainfall/temp (where licensed).
- **ML Requirements:** Track any new climate downscaling / emulator experiments in `model_versions`; strictly enforce UI distinction: *"CMIP6 SSP statistics are multi-decadal projections, NOT specific-day weather forecasts"*.
- **Frontend Requirements:** **Climate Research** workspace (time-series extractor, historical analogue browser, SSP warming/monsoon projection bands, research export manifest generator).
- **Testing:** Projection vs forecast labelling guards, reproducible job checksum determinism tests, large-export streaming tests.
- **Acceptance Criteria:** Research exports bundle machine-readable `citations.json` + exact subset parameters; async jobs survive client disconnects cleanly.
- **Risks & Complexity:** High — CDS queue latency (async requests take minutes to hours) and egress costs.

---

### Phase 7 — Grounded Climate AI Assistant, Personalized Alerts & Developer Ecosystem
- **Goals:** Launch tool-grounded conversational AI (#8), consent-based user alerts (#11), and public developer API/webhooks (#20).
- **Dependencies:** Phases 1–4 governed datasets & verified warning/forecast endpoints.
- **Main Components:**
  - **AI Assistant:** LLM adapter layer (provider-agnostic), typed read-only tools (`get_forecast`, `get_monsoon_anomaly`, `get_official_warnings`, `get_crop_context`, `verify_model_skill`, `cite_dataset`), strict schema enforcement forcing numerical values & citations verbatim from tools, prompt-injection delimiter sanitisation on external bulletins, explicit write confirmation modal for alert creation.
  - **Alerts Engine:** User threshold subscriptions + quiet hours + opt-in consent record, deduplication/escalation/expiry worker, delivery channels (email/push/webhook initially; SMS/WhatsApp only after vendor/cost/regulatory sign-off).
  - **Developer Workspace:** Scoped API key provisioning, OpenAPI v1 docs, webhook delivery with HMAC signatures + retry backoff, usage & quota analytics.
- **Database Changes:** `alert_subscriptions`, `alert_deliveries`, `webhook_endpoints`, `webhook_deliveries`, `assistant_audit_traces`.
- **APIs & Datasets:** Outbound email/push provider + chosen LLM inference API (server-side secret key).
- **ML / AI Evaluation:** Automated factual-grounding eval suite checking citation coverage (`100%` on factual claims), numeric tolerance (`0` hallucinated weather readings), adversarial prompt-injection tests, and abstention accuracy.
- **Frontend Requirements:** Unified **AI Assistant**, **Alerts**, and **Developer** workspaces + inline AI Copilot drawer across Studio/Hazards/Twin.
- **Testing:** Red-team prompt-injection suite, alert idempotency/deduplication tests, scoped API-key RBAC tests, WCAG checks.
- **Acceptance Criteria:** Assistant cannot output an uncited weather number or bypass read-only guardrails; alert opt-out/deletion works immediately with audit trail.
- **Risks & Complexity:** Very High — Hallucination prevention, alert fatigue/reliability, abuse prevention on public API keys.
- **External Infrastructure:** Transactional email/push service, LLM API budget/quotas, WAF/API gateway rate limiting.

---

### Phase 8 — Production Hardening, SLOs & Global Extensibility
- **Goals:** Harden performance, security, DR, and generalize geospatial/provider adapters beyond India.
- **Dependencies:** All prior phases operational in staging.
- **Main Components:** Multi-region/country administrative boundary ingestion (Natural Earth / GADM / national portals per license), global WMO/ECMWF/GFS coverage unlock, load testing (`k6`/`Locust`), automated Neon PITR restore drills, S3 lifecycle & cost anomaly alerts, penetration test & external domain-expert meteorological audit.
- **Acceptance Criteria:** Verified SLOs measured from baseline telemetry (not arbitrary `99.99%` claims), passing chaos/failover tests across every provider outage scenario, zero critical/high security findings.
- **Risks & Complexity:** High — Cross-region coordinate grids, global timezones, multi-tier API cost scaling.


---

## Phase 6 Completion Status
- **Status:** **IMPLEMENTED & VERIFIED**
- **Delivered:** Central 12-provider registry, live NASA POWER MERRA-2/CERES daily historical ingestion (`TemporalClass.REANALYSIS`), `CDSAPI_KEY`-gated Copernicus CDS ERA5/ERA5-Land, observation-only `evaluate_forecast_pairs()` verification engine (`>= 20` pairs, `<= 50 km`), and the `Historical Data` frontend explorer.
- **Verification:** `79` backend tests + `5` post-final-edit Phase 6 tests, `66` Vitest tests (`13` files), `tsc && vite build`, `monsoon_r1.repo_scan` & `schema_validator`, and Browser QA all passed.


---

## Phase 7 Completion Status
- **Status:** **IMPLEMENTED & VERIFIED**
- **Delivered:** India Observation Source Catalogue, IMD 0.25° NetCDF/GRD adapter, live NOAA GHCN-Daily India station ingestion (`145` Bengaluru records persisted), point-to-point & grid-to-grid verification pathways, frozen model backtest split guards, and upgraded Historical Data & Forecast Trust Center UI.
- **Verification:** `83` backend tests, `67` Vitest tests (`14` files), `tsc && vite build`, `monsoon_r1.repo_scan` & `schema_validator`, and 11-page Browser QA.


---

## Phase 8 Completion Status
- **Status:** **IMPLEMENTED & VERIFIED**
- **Delivered:** Live NOAA GFS 0.25° GRIB2 archival (`256` station points persisted for `2026-11-29 00z`), ECMWF IFS 0.25° AWS S3 `.index` discovery (`43` surface params, `PARTIAL` gated on `eccodes`), GHCN-Daily `MFLAG`/`QFLAG`/`SFLAG` interval harmonisation (`145` Bengaluru rows synced), automated matcher, and upgraded Forecast Trust Center UI.
- **Verification:** `86` backend tests, `68` Vitest tests (`15` files), `tsc && vite build`, `monsoon_r1.repo_scan` & `schema_validator`, and Browser QA.


---

## Phase 9 Completion Status
- **Status:** **IMPLEMENTED & VERIFIED (WSL2 LINUX WORKER)**
- **Delivered:** `Dockerfile.worker`, native `ecCodes 2.45.0` GRIB2 & Template 5.42 CCSDS/AEC decoding in WSL2 Ubuntu, DB-backed worker locks & heartbeats, `SFLAG='2'` scientific audit (`145` revisions), and Phase 9 operations monitoring in Forecast Trust Center.
- **Verification:** `89` backend tests, `68` Vitest tests (`15` files), `tsc && vite build`, `monsoon_r1` validators, and Browser QA.


---

## Stage 1 Completion Status
- **Status:** **IMPLEMENTED & VERIFIED (LOCAL / WSL2 LINUX)**
- **Tracker:** See [STAGE_1_COMPLETION_TRACKER.md](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/docs/planning/STAGE_1_COMPLETION_TRACKER.md).
- **Production Infrastructure Remaining:** Docker host build + `MONSOONVERSE_S3_BUCKET` durable object storage + recurring multi-week observation accumulation (`>= 20` verified pairs).
