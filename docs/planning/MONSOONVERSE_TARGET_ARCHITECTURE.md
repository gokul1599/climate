# MONSOONVERSE — TARGET SYSTEM ARCHITECTURE & TECHNICAL STRATEGY

**Version:** 1.0 (Post-Phase 0 Audit)  
**Design Horizon:** All 8 Flagship Systems + 12 Integrated Capabilities (20 Unified Capabilities)  
**Architectural Stance:** Modular Python + TypeScript platform with dedicated asynchronous compute workers and provider adapters — avoiding premature 20-microservice fragmentation while keeping heavy raster/ML workloads cleanly separated from serverless UI hosting.

---

## 1. System Context Architecture

```mermaid
flowchart TB
  Users["End Users and Institutions (Public, Farmers, Researchers, Planners, Devs)"]
  AuthExt["External Auth and Notifications (OIDC/JWT, Consent-Gated Alerts)"]

  subgraph MV["MonsoonVerse Platform"]
    FE["2D Geospatial Web App (Vercel: React + TS + MapLibre GL)"]
    API["Core Platform API and Orchestrator (FastAPI: Provenance, Auth, Tools, Alerts)"]
    WKR["Scientific and ML Worker Pool (Containerized Python: xarray, PyTorch, GDAL)"]
    DB["Control and Spatial DB (Neon PostgreSQL + PostGIS + Audit)"]
    OBJ["Object Storage (S3-Compatible: Zarr, NetCDF, COG, Parquet)"]
    CACHE["Cache and Job Queue (Redis)"]
  end

  subgraph EXT["External Scientific Providers (Read-Only Adapters)"]
    T1["Tier A India Official (IMD, NWIC/CWC, CPCB/OGD)"]
    T2["Tier B Global NWP (ECMWF Open Data, NOAA GFS, Open-Meteo)"]
    T3["Tier C-E EO, Reanalysis and Climate (Copernicus CDS/CDSE/CMEMS, NASA POWER/FIRMS, OpenAQ)"]
    LLM["Abstracted LLM API (Tool-Constrained Grounded Narrator)"]
  end

  Users --> FE
  FE --> API
  API <--> DB
  API <--> CACHE
  API --> WKR
  WKR <--> OBJ
  WKR <--> DB
  WKR --> T1
  WKR --> T2
  WKR --> T3
  API --> LLM
  API --> AuthExt
```

---

## 2. High-Level Service Boundaries (Modular Monolith + Async Workers)

Instead of deploying 20 separate services, MonsoonVerse splits along **four operational workload boundaries**:

1. **Web Client (`dashboard/` on Vercel):** Static React/TypeScript SPA, CDN assets, vector/raster tile visualization (`MapLibre GL JS` + selective `deck.gl`), client-side schema parsing (`Zod`), server-state caching (`TanStack Query`), accessible 2D UI. **Zero provider API keys, zero heavy GRIB/NetCDF parsing, zero long-running compute.**
2. **Modular FastAPI Control & Serving API (`api/` extending `backend/`):**
   - Route modules cleanly separated by domain: `auth`, `locations`, `weather`, `monsoon`, `hazards`, `agriculture`, `hydrology`, `ocean`, `air_quality`, `climate_research`, `verification`, `assistant`, `alerts`, `simulations`, `developer`.
   - Handles auth/RBAC, query endpoints reading pre-normalised Postgres/PostGIS + cached Zarr/COG slices, scenario job submission, grounded AI tool routing, and lightweight `LocalResNet-v4` CPU simulation inside a bounded threadpool (or delegated serving worker under scale).
3. **Containerised Ingestion & Scientific Workers (`workers/` extending `data_pipeline/`, `ml/`, `evaluation/`, `impact/`):**
   - Scheduled & event-driven Python workers (e.g., ARQ / Celery + Redis, scaling to Prefect/Dagster only when DAG branching warrants it) running `xarray`, `cfgrib`/`eccodes`, `rasterio`/`rioxarray`, `geopandas`, `pyproj`, `torch`.
   - Executes provider polling, raw artifact archiving, CF-compliant normalisation, spatial regridding, forecast-vs-observation verification scoring, hazard-exposure intersections, and alert evaluation.
4. **Data Plane (`PostgreSQL/PostGIS` + `Redis` + `Object Storage`):**
   - **Neon PostgreSQL (+ PostGIS):** Control metadata, provider health, governance/citations, user locations, alert rules, audit logs, administrative/basin polygons, station catalogues, verification metric aggregates, scenario runs (`simulation_runs`).
   - **Object Storage (S3/R2-compatible):** Raw GRIB2/NetCDF files, Analysis-Ready Cloud-Optimized `Zarr` multi-dimensional grids, `COG` GeoTIFF rasters (`NDVI`, terrain DEM, radar), `Parquet` tabular archives, and immutable ML checkpoints.
   - **Redis:** Response cache (tile/forecast slices), rate-limit counters, deduplication locks, and async job queues.

---

## 3. Unified Information Architecture (11 Nav Surfaces -> 20 Capabilities)

Expanding `dashboard/src/components/Sidebar.tsx` cleanly from 9 pages without losing existing functionality:

| Primary Nav | Capabilities Served | Reuses / Evolves From |
|---|---|---|
| 1. **Overview** | #1 Weather, #11 Active Alerts, #9 Freshness Health | `OverviewPage.tsx` |
| 2. **Forecast Studio** | #1 Near-Term Weather, #2 AI Forecast Synthesis, #10 Ensemble Uncertainty, #19 Scenarios | `ForecastStudioPage.tsx` + `ScenarioLabPage.tsx` (merged or cross-linked) |
| 3. **Monsoon** | #3 Monsoon Onset/Withdrawal, Active/Break, Anomalies, Depressions | Extends `REGIONS` & monsoon diagnostics |
| 4. **Hazards** | #4 Extremes (Cyclone, Flood, Heat, Drought), #15 Nowcasting, #17 Exposure, #18 Event Dossiers | `ImpactExplorerPage.tsx` evolved with official warnings |
| 5. **Agriculture** | #5 Crop Calendars, Crop-Stage Risk, Moisture/NDVI, IMD Agromet Bulletins | New domain module |
| 6. **Earth Twin** | #6 Unified 2D Multi-Layer Map, #12 Hydrology/Basins, #13 Ocean/Coast, #14 Air Quality | `ForecastMap.tsx` -> MapLibre GL 2D canvas |
| 7. **Climate Research** | #7 ERA5/ERA5-Land Archives, #16 CMIP6 Projections, Reproducible Notebooks/Exports | `DataMethodologyPage.tsx` + subset workbench |
| 8. **AI Assistant** | #8 Grounded Conversational Explorer (LLM + Typed Data/Citation Tools) | `ConversationalWeatherExplorer.tsx` upgraded |
| 9. **Alerts** | #11 Subscriptions, Consent Preferences, Delivery Audit Trail | New notifications center |
| 10. **Trust Center** | #9 Verification Leaderboards, Calibration/Brier/CSI, Source Health & Provenance | `ModelPerformancePage.tsx` + `SystemStatusPage.tsx` |
| 11. **Developer** | #20 Public API Keys, Scopes/Quotas, Webhooks, Dataset Catalogue, `SavedSimulations`, `Settings` | `SavedSimulationsPage.tsx` + `SettingsPage.tsx` + dev docs |

*(Legacy dead components `ForecastSceneHost.tsx` and `LivingMonsoonField3D.tsx` + `three` dependencies are deprecated and scheduled for Phase 1 cleanup — reinforcing the strict 2D-first product decision.)*

---

## 4. Scientific Temporal & Provenance Data Contract

Every API payload, chart series, map layer, export, and AI tool response must enforce **six non-overlapping Temporal Classes** (`MONSOONVERSE_MASTER_IDEA.md` §6):

1. `observation` — Gauge/AWS/CPCB/station measurement (`observed_at` UTC).
2. `reanalysis` — Data assimilation retrospective (`ERA5` / `ERA5-Land` / `ERA5T`; labelled as reanalysis, never ground truth).
3. `forecast` — Operational NWP/calibrated forecast (`issued_at`, `valid_from`, `valid_to`, `lead_hours`, `model_version`).
4. `projection` — Climate pathway statistics (`CMIP6` SSP2-4.5 / SSP5-8.5 multi-decade statistics; never weather on a date).
5. `scenario` — Counterfactual model experiment (`LocalResNet-v4` `warm_ocean` / `monsoon_stall` / custom shock).
6. `historical_replay` — Archived event backtest or historical sample rollout (explicitly marked `rolling_calendar_anchor != initialization_time`).

**Mandatory Provenance Envelope (`ProvenanceMeta`):**
`provider_id`, `dataset_id`, `dataset_version`, `temporal_class`, `variable_cf_name`, `unit`, `crs`, `spatial_resolution`, `observed_at`, `issued_at`, `valid_from`, `valid_to`, `ingested_at`, `quality_flags[]`, `license_spdx_or_terms`, `attribution_text`, `limitations_note`.

---

## 5. Provider-Adapter Ingestion Pipeline

```mermaid
flowchart LR
  SCHED["Scheduler / Poll Trigger"] --> AD["Typed ProviderAdapter (IMD, ECMWF, NOAA, NASA, OpenAQ, CWC)"]
  AD -->|"health_check and bounded fetch"| RAW["Immutable Raw Landing (S3 raw/provider/run)"]
  RAW --> NORM["CF normalise and Units/CRS (xarray, pyproj, pandas)"]
  NORM --> VAL["Range, Geometry, NaN and Freshness validate"]
  VAL -->|"Pass"| CUR["Curated Write (Zarr/COG in S3 + PostGIS metadata)"]
  VAL -->|"Fail"| QUAR["Quarantine + Alert Provider Health"]
  CUR --> LINEAGE["Provenance and DatasetVersion Record (PostgreSQL)"]
```

- **Abstract Base Contract (`ProviderAdapter`):** Every adapter implements `discover()`, `health_check()`, `fetch()`, `normalise()`, `validate()`, `persist()`, `attribute()`, `report_status()`.
- **No Silent Substitution:** If `IMD` District Warning API is stale or unreachable (`503`/timeout), UI & API display `"IMD Warning Feed Degraded (last valid update: UTC ...)"`; global NWP (`ECMWF`/`GFS`) may display in parallel clearly labelled as model guidance, never relabelled as an official warning.

---

## 6. Database & Object Storage Design

Extending `db/schema.sql` while keeping existing `simulation_runs` backward-compatible:

| Table Group | Core Tables | Storage Medium & Indexing |
|---|---|---|
| **Identity & Auth** | `users`, `user_sessions`, `api_keys` (hashed prefix, scopes, rate tier), `audit_logs` | Neon PostgreSQL (RLS enabled by `user_id`) |
| **Provider Governance** | `providers`, `datasets`, `dataset_versions`, `ingestion_runs`, `citations` | Neon PostgreSQL (lineage FK from every derived product) |
| **Geography & Assets** | `geographic_features` (India states, districts, IMD subdivisions, CWC basins, stations — PostGIS `GEOMETRY(Geometry, 4326)` + GIST index), `user_locations` | Neon PostgreSQL + PostGIS (spatial intersections) |
| **Time-Series & Catalogues** | `observations` (monthly partitioned by `observed_at`), `forecast_runs`, `forecast_layer_manifests` (points to S3 Zarr/COG URIs!), `warnings` (status, severity, `valid_from`, `expires_at`, polygon FK), `hazard_events`, `advisories` | PostgreSQL metadata + S3 Zarr/COG for multi-dim rasters & GRIB slices |
| **ML, Evaluation & Twins** | `model_versions` (`artifact_uri`, `sha256`, `status`: `benchmark`/`shadow`/`promoted`), `verification_metrics` (`model_version_id`, `lead_hours`, `region`, `rmse`, `csi`, `brier`, `sample_count`), `scenarios`, `simulation_runs` (existing) | PostgreSQL + S3 `artifacts/` |
| **Alerts** | `alert_subscriptions` (explicit `consent_granted_at`, channels, quiet hours), `alert_deliveries` (idempotency key, retry count, receipt) | PostgreSQL + Redis idempotency cache |

*(Rule: Multi-dimensional 3D/4D gridded arrays MUST NOT be inserted as relational rows in Neon PostgreSQL; Postgres stores only manifests, bounding boxes, and S3 Zarr/COG pointers plus point/station extractions.)*

---

## 7. Geospatial Processing & Rendering Stack

- **Data CRS:** Store canonical vectors in `EPSG:4326`; compute area/distance metrics in equal-area / regional projections (e.g., `EPSG:7755` India NSF LCC or UTM zones via `pyproj`); regrid rasters explicitly using `xESMF` / `rioxarray` recording interpolation method (`bilinear` for continuous fields, `conservative` for precipitation flux!).
- **Map Engine Transition:** Keep DataMeet `Admin2.shp` (`CC BY 4.0`) + existing 32×36 SVG renderer working cleanly during Phase 1, then adopt **MapLibre GL JS** (`dashboard/`) serving vector tiles (`PMTiles`/PostGIS MVT) for states/districts/basins + raster/COG tiles (`titiler` / COG server) for EO/rainfall layers, adding **deck.gl** only for high-density wind vectors, storm cells, or station scatter plots (>5k features) while maintaining 2D-only core ergonomics.

---

## 8. ML Lifecycle, Benchmark Preservation & Serving Strategy

- **Preserved Benchmarks:** `MonsoonVerse-LocalResNet-v4` (`5773532aca4b...`, `65.56/70` Protocol A), `LocalResNet-v3` (`9be5ff49...`), and incumbent `ClimResCNN` (`1eba8c5c...`) remain permanently registered in `model_versions` as immutable reference baselines.
- **Serving Fix:** Immediately wrap `/simulate` model execution in `run_in_threadpool` (bounded worker threads) in Phase 1; extract heavy ensemble/downscaling or >100-window batch scoring into dedicated GPU/CPU inference workers communicating via Redis job IDs (`202 Accepted` + `GET /api/jobs/{id}`).
- **Forecast Trust Center Verification Engine:** Matches `ForecastRun` against multiple verified sources (`IMD` gridded/stations, `ERA5`/`ERA5T` reanalysis) strictly aligned on valid time, spatial grid, and variable definitions; tracks `RMSE`, `MAE`, `Bias`, `CSI`, `POD`, `FAR`, `Brier Score`, `CRPS`, reliability bins, and sample counts; blocks model promotion on leakage checks or regression gates.

---

## 9. Grounded Climate AI Assistant Architecture

```mermaid
flowchart LR
  Q["User Natural Language Question"] --> PARSE["Location and Intent Router (Offline Parser + Typed Params)"]
  PARSE --> GATE["Auth and Scope Guard (Read-Only Default; Explicit Approval for Writes)"]
  GATE --> TOOLS["Typed Backend Data Tools (get_weather, get_monsoon, get_warnings, compare_models)"]
  TOOLS --> DATA["Governed Stores (PostGIS, Forecasts, Official Bulletins, Citations)"]
  DATA --> PROMPT["Sanitized Context Assembly (Untrusted External Text Delimited)"]
  PROMPT --> LLM["Provider-Abstracted LLM (Numeric Claims Restricted to Tool Output)"]
  LLM --> OUT["Structured Answer + Citations + Abstention Flag"]
```

- **Strict Grounding Rules:** Numeric values (`rainfall mm`, `temp °C`, `CSI`, `probabilities`) come strictly from typed tool responses, never LLM parametric memory; external bulletins/HTML scraped from portals are wrapped as untrusted data with prompt-injection stripping; missing/stale data forces explicit abstention (`"Insufficient verified observation coverage for..."`).
- **Offline Compatibility:** Preserve existing zero-network `locationParser.ts` + `locationGridMapper.ts` fast path so local location mapping works even if no LLM key is configured.

---

## 10. Alerting, Security & Observability Architecture

- **Authoritative Precedence:** Official `IMD` warnings and `CWC` flood-danger bulletins always take UI visual priority and retain immutable issuer text/timestamps; MonsoonVerse model threshold alerts carry an explicit `"Supplementary Model Indicator — Not an Official Warning"` badge.
- **Security Controls:** TLS everywhere, OIDC/JWT auth + RBAC, Postgres RLS per tenant/user on `user_locations` & `api_keys`, `slowapi`/Redis token-bucket rate limiting, Pydantic strict boundary schemas, Content Security Policy (`CSP`), Dependabot / `pip-audit` / `npm audit` CI checks, immutable `audit_logs` on exports, alerts, and key mutations.
- **Observability:** Structured JSON logs (`request_id`, `trace_id`, `provider_id`, `model_version`, `job_id`), OpenTelemetry metrics (`ingestion_freshness_lag_seconds`, `provider_error_rate`, `inference_duration_ms`, `queue_depth`, `ai_abstention_rate`), provider circuit breakers, and live staleness banners exposed in `Trust Center`.

---

## 11. Deployment & Environment Boundary

| Tier | Host / Runtime | Responsibility | Key Constraints |
|---|---|---|---|
| **Frontend Web App** | Vercel (Static + Edge CDN) | React SPA, MapLibre GL tiles, SSR-free fast loads | Zero secrets; connects via `VITE_API_BASE_URL` over HTTPS |
| **Core API Server** | Dedicated Container Host (Fly.io / Cloud Run / AWS ECS / VM) | FastAPI endpoints, SSE/polling, lightweight CPU `LocalResNet-v4` threadpool | Avoids Vercel serverless timeout limits & cold-starts for PyTorch/NetCDF |
| **Scientific Workers** | Containerized Worker Pool (`Dockerfile` base) | Scheduled IMD/ECMWF/NOAA/CWC ingestion, `xarray`/`cfgrib` regridding, evaluation, alerts | Persistent queue (Redis), mounts object-store credentials via secret manager |
| **Databases & Storage** | Neon PostgreSQL (PostGIS) + S3/Cloudflare R2 + Upstash/Managed Redis | Metadata/geometries in Postgres; raw+Zarr+COG+weights in Object Store | Backups, PITR enabled in Neon, lifecycle tiering on raw GRIB archives |

---

## 12. Major Architecture Trade-Offs

| Decision | Recommended Choice | Alternatives Rejected | Key Advantages | Key Disadvantages / Mitigations |
|---|---|---|---|---|
| **Service Topology** | Modular FastAPI monolith + dedicated worker containers | 20 micro-services from Day 1; Vercel Python serverless | Shared contracts, simple local dev, avoids distributed RPC bugs & serverless timeouts | Single codebase discipline needed; mitigate with domain modules & clean interfaces |
| **Spatial & Tensor Storage** | Split: Neon Postgres (+ PostGIS) for metadata/vectors + S3 Zarr/COG for grids | Storing all GRIB/NetCDF tensors in Postgres BYTEA/rows | Fast spatial queries without bloating transactional DB costs | Two storage planes to keep consistent via atomic `dataset_versions` pointer manifests |
| **2D Map Stack** | Staged upgrade: current SVG -> `MapLibre GL JS` + `COG` + selective `deck.gl` | Staying SVG-only forever; re-introducing Three.js 3D | Vector/raster tiles scale to sub-district India & global grids while honoring 2D-first rule | Learning curve & tile pipeline; mitigate by phasing district boundaries & raster COG server |
| **Operational Forecast Synthesis** | Multi-model side-by-side (`IMD` + `ECMWF IFS` + `NOAA GFS`) before learned calibration | Immediate replacement with custom ML | Scientific honesty & immediate operational utility before multi-year training validation | Less uniform UI output initially; mitigated with harmonized CF units & Trust Center metrics |
| **AI Assistant Architecture** | Typed read-only tool orchestration + provider abstraction | Free-form RAG dumping unvalidated web text into single vendor SDK | Eliminates hallucinated weather numbers & enforces consent on writes | Slightly constrained conversational range; appropriate for safety-critical domain |

---

## 13. Phase 2 Implemented Additions (2026-11-28)

- **Backend Modules:** `backend/weather_contracts.py`, `backend/weather_locations_catalog.py`, `backend/weather_service.py`, `backend/forecast_trust.py`, `backend/weather_store.py`, `backend/weather_routes.py`, and `backend/providers/` (`base.py`, `catalog.json`, `catalog_loader.py`, `grib2_simple.py`, `imd_adapter.py`, `noaa_gfs_adapter.py`, `ecmwf_adapter.py`, `open_meteo_adapter.py`). Registered on FastAPI via `register_weather_routes(app)` in `serve.py`, keeping `backend/api.py` completely isolated.
- **Database Migration (`db/migrations/003_phase2_operational_weather_trust.sql`):** Applied to Neon PostgreSQL with `weather_forecast_runs`, `weather_forecast_points`, `weather_observations`, `weather_warnings`, and `weather_provider_health`.
- **Frontend Workspaces & Navigation:** Added `'weather'` (`OperationalWeatherPage.tsx`) and `'trust'` (`ForecastTrustCenterPage.tsx`) to `NavSection`, `Sidebar.tsx`, `App.tsx`, `types/climate.ts`, and `services/api.ts`, enforcing strict observation vs. model-estimated badges, non-probability spread disclaimers, and the `matched_samples >= 20` verification gate.

---

## 14. Phase 3 Implemented Additions (2026-11-28)

- **Backend Modules:** `backend/monsoon_contracts.py`, `backend/monsoon_science.py`, `backend/extreme_events.py`, `backend/monsoon_service.py`, `backend/monsoon_routes.py` (registered in `serve.py` via `register_monsoon_routes(app)`, keeping `backend/api.py` isolated).
- **Database Migration (`db/migrations/004_phase3_monsoon_extreme_events.sql`):** Applied to Neon PostgreSQL with `monsoon_bulletins`, `rainfall_climatology`, `rainfall_aggregates`, `atmospheric_indicators`, `hazard_events`, `hazard_event_history`, `cyclone_tracks`, and `monsoon_ai_evidence_packages`.
- **Frontend Workspaces & Navigation:** Added `'monsoon'` (`MonsoonIntelligencePage.tsx`) and `'hazards'` (`ExtremeEventsPage.tsx`) to `NavSection`, `Sidebar.tsx`, `App.tsx`, `types/climate.ts`, and `services/api.ts`.

---

## 15. Phase 4 Implemented Additions (2026-11-29)

- **Backend Modules:** `backend/phase4_contracts.py`, `backend/providers/cwc_nwdp_adapter.py`, `backend/providers/era5_land_adapter.py`, `backend/providers/smap_adapter.py`, `backend/providers/imd_agromet_adapter.py`, `backend/hydrology_service.py`, `backend/soil_moisture_service.py`, `backend/agriculture_service.py`, `backend/phase4_routes.py` (registered in `serve.py`).
- **Database Migration (`db/migrations/005_phase4_hydrology_soil_agriculture.sql`):** Applied to Neon PostgreSQL with `hydro_stations`, `hydro_observations`, `hydro_reservoirs`, `hydro_reservoir_observations`, `soil_moisture_samples`, `agromet_advisories`, and RLS-isolated `farmer_farm_profiles`.
- **Frontend Workspaces & Navigation:** Added `'hydrology'` (`HydrologyPage.tsx`), `'soil'` (`SoilMoisturePage.tsx`), and `'agriculture'` (`AgriculturePage.tsx`).

---

## 16. Phase 5 Implemented Additions (2026-11-29)

- **Earth Twin 2D Engine:** `dashboard/src/components/GeoMap.tsx` (`maplibre-gl` + `pmtiles` protocol, zero Three.js), `EarthTwinPage.tsx`, and `MapLayerDescriptor` registry in `backend/phase5_contracts.py`.
- **Backend Modules & Migration:** `backend/providers/cmems_ocean_adapter.py`, `cpcb_openaq_adapter.py`, `nowcast_firms_adapter.py`, `backend/earth_twin_service.py`, `backend/phase5_routes.py` (registered in `serve.py`), and Neon migration `006_phase5_earth_twin_ocean_aq_nowcast_exposure.sql`.
- **Frontend Workspaces:** Added `'earth-twin'` (`EarthTwinPage.tsx`), `'ocean'` (`OceanPage.tsx`), `'air-quality'` (`AirQualityPage.tsx`), `'nowcast'` (`NowcastPage.tsx`), and `'exposure'` (`ExposurePage.tsx`).


---

## Phase 6 Update — Climate Data Foundation, Historical Ingestion & Forecast Verification
- **Migration 007 (`007_phase6_data_foundation_ingestion_verification.sql`):** Added `climate_provider_registry`, `historical_ingestion_jobs`, `historical_climate_series`, and `verification_pair_audit` in Neon PostgreSQL (`monsoonverse_app` grants applied).
- **Phase 6 Backend Modules:** `backend/phase6_contracts.py`, `backend/provider_registry.py`, `backend/historical_ingestion.py`, `backend/verification_engine.py`, and `backend/phase6_routes.py` (registered in `serve.py`).
- **Frontend:** Added `HistoricalDataPage` (`historical` nav section) with Reanalysis Time-Series Explorer, bounded ingestion trigger, job monitor, and 12-provider Central Registry.
- **Architectural Deferral:** Full CMIP6 Decision Lab deferred beyond Phase 6.


---

## Phase 7 Update — India Observation Intelligence & Scientific Forecast Verification
- **Migration 008:** Added `observation_dataset_catalogue`, `observation_gridded_artifacts`, and `verification_experiments`.
- **Observation Adapters:** `backend/observation_catalogue.py`, `backend/providers/imd_observation_adapter.py` (0.25° NetCDF/GRD + QC), and `backend/providers/ghcn_observation_adapter.py` (live NOAA GHCN-Daily India WMO/GSN stations).
- **Dual Verification Pathways & Backtesting:** `backend/verification_pathways.py` (point-to-point & grid-to-grid conservative aggregation) and `backend/backtest_engine.py` (`>= 2022-01-01` held-out leakage guard, conditional calibration deferral).


---

## Phase 8 Update — Operational Forecast Archival & Observation Harmonisation
- **Migration 009:** Extended `weather_observations` (`mflag`, `qflag`, `sflag`, `reporting_interval`, `maturity_status`, `provider_version`, `retrieved_at_utc`) and added `forecast_point_series`, `forecast_ingestion_jobs`, and `observation_revisions`.
- **Forecast Archival:** `backend/forecast_archival.py` + `backend/phase8_routes.py` (`archive_noaa_gfs_cycle()`, `archive_ecmwf_ifs_cycle()`, PDT 4.8 decoding + bilinear interpolation in `grib2_simple.py`).
- **Harmonised Matching:** `backend/forecast_matcher.py` enforcing `00z` primary-cycle independence, interval compatibility, and Phase 8 trust states.


---

## Phase 9 Update — Linux Forecast Worker, Continuous Operations & Observation Audit
- **Migration 010:** Added `worker_locks` and `worker_heartbeats` in Neon (`monsoonverse_app` grants applied).
- **Linux Worker & ecCodes:** Added `Dockerfile.worker`, `docker-compose.worker.yml`, `backend/worker_cli.py`, `backend/worker_scheduler.py`, `backend/providers/ecmwf_grib_decoder.py`, and `backend/phase9_routes.py`, verified in WSL2 Ubuntu with `ecCodes 2.45.0`.
- **GHCN `SFLAG=2` Correction:** Reclassified `SFLAG='2'` (SSOD v2) to `SOURCE_INTERVAL_UNVERIFIED` with `145` revision entries in `observation_revisions`.


---

## Stage 1 Completion Update
- **ECMWF IFS 0.25° Live Linux Decoding:** Switched primary ECMWF discovery to Google Cloud Storage (`storage.googleapis.com/ecmwf-open-data`) and decoded real cycle `2026-11-28 12z` (`0, 6, 12, 24h`) with native `ecCodes 2.45.0` inside WSL2 Ubuntu (`192` points persisted).
- **Multi-Cycle NOAA GFS Archival:** Persisted two distinct real cycles (`2026-11-28 00z` and `2026-11-29 00z`, `256` points each).
- **Storage Abstraction:** Added `S3CompatibleObjectStore` and `LocalArtifactObjectStore.list_keys()` in `backend/storage.py`.
