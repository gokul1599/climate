# MONSOONVERSE — API, DATASET & ENGINEERING WORKFLOW REGISTER

**Verification Date:** 2026-11-28  
**Mandatory Evidence Labels Used:**  
`VERIFIED FROM OFFICIAL DOCUMENTATION` | `VERIFIED FROM PROVIDER TERMS` | `NEEDS DIRECT PROVIDER CONFIRMATION` | `NOT SUITABLE` | `NOT YET INVESTIGATED`

---

## 1. Evaluation of Supplied Reference Repositories

### A. `public-apis/public-apis` (`https://github.com/public-apis/public-apis`)
- **Evidence Status:** `VERIFIED FROM OFFICIAL DOCUMENTATION`
- **Repository License:** **MIT License** (applies solely to the directory listing code/README; grants **zero** commercial, caching, or API usage rights for listed third-party APIs).
- **Relevant Categories Reviewed:** `Weather`, `Environment`, `Geocoding`, `Government`, `Open Data`, `Science & Math`, `Transportation`.
- **Assessment for MonsoonVerse:** Treat strictly as a **discovery index**. Catalogue entries frequently go stale or carry restrictive terms (e.g., *RainViewer* deprecated Nowcast/IR/free composite endpoints; *Open-Meteo* is non-commercial free only; several weather entries offer global NWP interpolations unsuitable as official Indian warnings). No API from `public-apis` may enter MonsoonVerse without independent verification against primary provider docs and terms.

### B. `affaan-m/ECC` — Everything Claude Code (`https://github.com/affaan-m/ECC`)
- **Evidence Status:** `VERIFIED FROM OFFICIAL DOCUMENTATION`
- **Repository License:** **MIT License**
- **Platform Support & Install:** Universal installer (`npx ecc-universal install` / repo scripts). Primary native support for **Claude Code**; adapters/project-local config paths exist for **Codex**, **Cursor**, **Gemini CLI / Antigravity**, **OpenCode**, **Zed**, **Copilot**, with varying feature depth across hooks vs native plugins.
- **High-Value Workflows to Adopt Selectively (Development-Time Only):**
  - `mle-workflow` & `mle-reviewer`: Enforce dataset contracts, train/val leakage audits (`2005–2019 -> 2020–2021`), evaluation tracking, and rollback gates on ML upgrades beyond `LocalResNet-v4`.
  - `agent-security-hardening` & AgentShield checks: Inspect coding-agent configs, enforce least-privilege tool boundaries, and treat all ingested web/API/bulletin text as untrusted data.
  - `react-testing`: Accessible React Testing Library queries, fake timers, and clean Vitest boundary mocking.
  - `python-reviewer` & `architect` & `deep-research`: Typed Pydantic/FastAPI reviews and multi-source citation rigor.
- **Constraints:** Never bundle ECC into Python/Node runtime dependencies; audit executable hooks/skills before enabling locally; MonsoonVerse scientific constraints override generic agent templates.

---

## 2. Candidate Data Provider & Dataset Register

| Provider / Dataset | Domain & Variables | Coverage & Resolution | Update Cadence / Latency | Auth, Quotas & Cost | License, Attribution & Commercial Status | Evidence Status | Recommendation for MonsoonVerse |
|---|---|---|---|---|---|---|---|
| **India Meteorological Department (IMD) API Portal** (`api.imd.gov.in`) | City 7d forecast, lat/lon forecast, current weather, AWS/ARG, district/subdivision warnings & rainfall, cyclone tracks/cone, marine/port, river-basin QPF, radar/lightning, agromet | **India** (stations, cities, 36 subdivisions, districts, basins) | Real-time / hourly (nowcast/AWS) to daily | Account registration; DEV & PROD keys + **JWT Bearer Token**; PROD typically requires static public IP; quotas not publicly listed | Official Gov. of India agency portal; institutional email rules & commercial/redistribution API terms not verified openly | `VERIFIED FROM OFFICIAL DOCUMENTATION` *(endpoints/auth)*; `NEEDS DIRECT PROVIDER CONFIRMATION` *(exact quotas, commercial & redistribution SLA)* | **Tier A Primary India Authority** for official warnings, cyclone tracks, observations & agromet. Never impersonate or rewrite warning text. |
| **Central Water Commission (CWC) / National Water Data Portal (`nwdp.nwic.gov.in`)** | Hourly telemetric river water level/stage & hourly/manual daily river discharge across Indian basins | **India basins & gauge stations** | Hourly telemetry + historical station archives | Public portal / API endpoints; exact programmatic rate-limit & key policy need direct test | Gov. of India (NWIC / Ministry of Jal Shakti); some listings hold distinct historical windows — must check live vs historical per basin | `VERIFIED FROM OFFICIAL DOCUMENTATION` *(dataset catalog)*; `NEEDS DIRECT PROVIDER CONFIRMATION` *(exact API schema/quotas/NDSAP terms)* | **Tier A Hydrology Primary** for Phase 4 basin & flood danger-level context after verifying live station continuity. |
| **CPCB Air Quality via `data.gov.in` (OGD India)** | CAAQMS PM2.5, PM10, NO2, SO2, CO, O3, official India AQI | **India monitoring stations** | Hourly / daily | Free API key via OGD portal registration | National Data Sharing and Accessibility Policy (**NDSAP**); requires attribution to CPCB / `data.gov.in`; verify commercial redistribution per dataset resource | `NEEDS DIRECT PROVIDER CONFIRMATION` *(exact per-resource SLA & uptime on OGD)* | **Tier A/E India AQI Reference** paired alongside OpenAQ v3 for India monitoring stations. |
| **ECMWF Open Data (IFS & AIFS)** (`ecmwf.int`) | Global operational NWP (`IFS` deterministic & ensemble) & AI (`AIFS` single/ens): surface + pressure-level vars | **Global**; `0.25°` standard (`IFS` & `AIFS`) + `0.1°` (~9 km) high-res tier (`IFS`) | 00/06/12/18 UTC cycles | Open programmatic access (no paid key; open-data subset only, not full MARS archive) | **CC BY 4.0** + ECMWF Terms of Use (**commercial & redistribution permitted** with ECMWF attribution) | `VERIFIED FROM OFFICIAL DOCUMENTATION` & `VERIFIED FROM PROVIDER TERMS` | **Tier B Primary Global NWP Benchmark** (Phase 2). Subset specific India bbox vars in worker S3 store. |
| **NOAA / NCEP Global Forecast System (GFS on AWS Open Data)** | Global forecast variables across 64–127 vertical levels | **Global**; `0.25°` horizontal | 4×/day (`00/06/12/18Z`); hourly to +120h, 3-hourly to +384h (16d); ~30d rolling S3 window | Public S3 (`noaa-gfs-bdp-pds`, `--no-sign-request`, zero AWS account/token needed) | US Government / NOAA Open Data (public domain; acknowledge NOAA/NCEP; check AWS egress if downloading outside AWS) | `VERIFIED FROM OFFICIAL DOCUMENTATION` | **Tier B Multi-Model Counterpart** to ECMWF IFS in Phase 2 Forecast Studio & verification. |
| **NOAA NCEI Climate Data Online (CDO v2 API)** | Historical GHCND station observations & climate summaries | **Global stations** (strong US/sparse regional gaps in parts of India) | Historical daily/monthly | Free email-issued token (`token` header); **5 req/sec**, **10,000 req/day** | Open US public climate archives | `VERIFIED FROM OFFICIAL DOCUMENTATION` | **Secondary Historical Supplement** only; not a substitute for IMD/ERA5 over India. |
| **Open-Meteo API & Server** (`open-meteo.com`) | Merged NWP weather, air quality, flood, marine, elevation & climate APIs | **Global** (model-dependent 1–25 km) | Hourly / sub-daily | Free tier: **<10k/day, 5k/hr, 600/min** (no key); Paid tiers: **$29–$99+/mo** with key & SLA | Data: **CC BY 4.0** (*non-commercial only on free API!*); Paid required for ads/subscriptions/commercial; Server source: **AGPLv3** (network-service source disclosure!) | `VERIFIED FROM PROVIDER TERMS` | **Fast Dev Prototyping Only (`free tier`)**; require commercial license OR separate legal review of **AGPLv3** compliance before production self-hosting. |
| **Copernicus CDS — ERA5 & ERA5-Land** | Global atmospheric (`0.25°`, 137 levels) & land (`0.1°` / ~9 km, soil/temp/precip) hourly reanalysis | **Global** (`ERA5` `0.25°`, `ERA5-Land` `0.1°`, 1950–present) | `ERA5T` / `ERA5-Land-T`: **~5-day lag**; final QA: **2–3 months** | Free CDS API account/key + request queue quotas | **CC BY 4.0** (free commercial & redistribution with ECMWF/Copernicus attribution) | `VERIFIED FROM OFFICIAL DOCUMENTATION` & `VERIFIED FROM PROVIDER TERMS` | **Tier C Primary Research & Reanalysis Backbone** (already basis of `LocalResNet-v4` via WeatherBench 2). Label explicitly as Reanalysis, not ground station obs. |
| **Copernicus CDS / ESGF CMIP6** | Future SSP scenarios & historical multi-model climate projections | **Global** (GCM-dependent ~0.5°–2.5°) | Multi-decadal archives | CDS/ESGF accounts & async queues | Dataset-specific CMIP6 open research/CC licenses (must track per-model `source_id` / `experiment_id` license — some models are CC BY-NC-SA!) | `NEEDS DIRECT PROVIDER CONFIRMATION` *(per-GCM commercial rights in CMIP6 matrix)* | **Tier C Future Climate Projections (Phase 6)** — check per-GCM commercial terms before exposing in commercial API tier. |
| **Copernicus Data Space Ecosystem (CDSE)** | Sentinel-1/2/3/5P Earth Observation, STAC, openEO, Sentinel Hub | **Global** (`10 m`–`1 km` EO) | Near-real-time hours to daily | Account auth; **30-day sliding download quota** (throttled priority when exceeded; upgrade path for institutional ops) | Open Copernicus Data Policy (`CC BY` / EU Open) | `VERIFIED FROM OFFICIAL DOCUMENTATION` | **Tier D Primary EO Source** (NDVI, flood extent, optical/SAR masks in Phase 5) instead of relying solely on paid Google Earth Engine. |
| **Copernicus Marine Service (CMEMS)** | Ocean currents, SST, sea level, waves, biogeochemistry (NetCDF-4 & cloud-native Zarr + STAC) | **Global** (`1/12°` / `0.083°` physics & regional products) | Hourly / daily forecasts & reanalysis | Account auth via `copernicusmarine` Python/CLI | Free open Copernicus Marine Licence (most products; certain third-party/OSI SAF layers `CC BY 4.0`; verify per Product User Manual) | `VERIFIED FROM OFFICIAL DOCUMENTATION` | **Tier E Primary Ocean & Coastal Provider** (Phase 5 Earth Twin ocean/marine layers). |
| **NASA POWER API** (`power.larc.nasa.gov`) | Solar (`1°×1°` CERES) & agro-meteorology (`0.5°×0.625°` MERRA-2): precip, temp, humidity, radiation, wind | **Global** | Hourly / daily / monthly / climatology | **No mandatory key**; informal rate limits (~30 req/min on heavy endpoints — self-throttle required) | NASA Open Data / US public domain; requires citation/acknowledgment | `VERIFIED FROM OFFICIAL DOCUMENTATION` | **Tier C Agriculture Research Complement** (Phase 4 solar radiation & agro baseline alongside IMD/ERA5-Land). |
| **NASA FIRMS** (`firms.modaps.eosdis.nasa.gov`) | MODIS / VIIRS active thermal anomalies & fire hotspots | **Global** (`375 m`–`1 km`) | **~60 min NRT** global overpass; (<60s URT US/Canada only) | Free **`MAP_KEY`**; **5,000 transactions / 10 min** (multi-day queries weighted; `429` reset window) | NASA Open Data (free commercial/public/research use; hotspots != exact burn perimeters) | `VERIFIED FROM OFFICIAL DOCUMENTATION` | **Tier D/E Wildfire & Smoke Signal** (Phase 5 Hazards + Air Quality smoke context). |
| **OpenAQ v3 API** (`docs.openaq.org`) | Aggregated public ground-station PM2.5, PM10, O3, NO2, SO2, CO | **Global (discovered public networks only — uneven coverage)** | Near-real-time to hourly | Free key (`X-API-Key` header); **60 req/min, 2,000 req/hr**; strict `429`/ban enforcement | Underlying datasets carry heterogeneous licenses (queryable via `/licenses`); mandatory source attribution; high-volume commercial use requires paid Services Agreement | `VERIFIED FROM OFFICIAL DOCUMENTATION` & `VERIFIED FROM PROVIDER TERMS` | **Tier E Air Quality Aggregator** (Phase 5) filtered cleanly via `/licenses` metadata + station coverage transparency. |
| **ISRIC SoilGrids REST (`rest.isric.org`)** | Global soil organic carbon, pH, clay/sand/silt maps (250 m) | **Global** (250 m) | Static product | Free REST capped at **5 calls/min**; **beta, NO SLA, frequently paused / outages** | CC BY 4.0 | `VERIFIED FROM OFFICIAL DOCUMENTATION` & `VERIFIED FROM PROVIDER TERMS` | **`NOT SUITABLE` (REST API).** Do not depend on `rest.isric.org` in production; ingest static SoilGrids GeoTIFFs/WebDAV into object storage or use national soil datasets in Phase 4. |
| **Google Earth Engine (GEE)** | Cloud-scale geospatial analytics & petabyte EO catalog | **Global** | Catalog-dependent | Google Cloud Project + billing; free tier strictly **academic/non-commercial only**; operational/startup/SaaS uses require **Commercial Plan** (monthly fee + Online/Batch EECU + GB-mo storage) | Strictly gated by commercial vs non-commercial eligibility | `VERIFIED FROM PROVIDER TERMS` | **Conditional / `NEEDS DIRECT PROVIDER CONFIRMATION` on commercial unit economics.** Prefer **CDSE + COG in Phase 5**, evaluating GEE commercial pricing only if batch compute justifies cost. |
| **RainViewer API** (`rainviewer.com`) | Weather radar tiles (deprecated Nowcast, IR satellite & raw composite tiers for free use) | **Global partial** (radar-network dependent; sparse outside radar footprints) | Near-real-time | Strict IP cap (~100 req/min); public API restricted to **personal/educational/small-community non-commercial use** | Free commercial use **not permitted**; Nowcast & IR satellite removed from public free API | `VERIFIED FROM PROVIDER TERMS` | **`NOT SUITABLE` for MonsoonVerse Nowcasting.** Use official **IMD Radar/Lightning APIs** + Copernicus/INSAT pathways for India instead. |
| **DataMeet India Boundaries (`Admin2.shp` already in repo)** | Indian States (28) & Union Territories (8) administrative polygons | **India** | Static boundary snapshot | Bundled locally (`dashboard/src/data/indiaStatesTopo.json`) | **CC BY 4.0** (attributed in `indiaGeo.ts` & UI) | `VERIFIED FROM PROVIDER TERMS` | **Already Integrated & Retained**; supplement with verified district/watershed boundaries in Phase 1/4. |
| **Natural Earth** | Public-domain global coastlines & coarse Admin-0/1 polygons | **Global** (1:10m / 1:50m) | Static boundary releases | Zero key / local bundle (`sriLankaContext.json`) | **Public Domain** | `VERIFIED FROM PROVIDER TERMS` | **Not adequate for India state/district admin** (`MONSOONVERSE` cartography audit); keep as regional context & Phase 8 global fallback. |
| **NASA Earthdata / GES DISC** | Satellite precipitation (`GPM IMERG`), soil moisture (`SMAP`), atmospheric products | **Global** | Product-dependent (~4h Early IMERG to monthly) | Free Earthdata Login token (URS OAuth/netrc) | NASA Open Data (`CC BY` / Open) | `NOT YET INVESTIGATED` *(detailed quota & latency checks pending Phase 4/5)* | **High-value candidate** for Phase 4 (`SMAP`) & Phase 5 (`GPM IMERG` heavy-rain verification). Investigate exact sub-product latency before Phase 4 kickoff. |

---

## 3. Phase 2 Runtime Adapter Status (2026-11-28)

Registered in `backend/providers/catalog.json` and implemented under `backend/providers/`:

| Provider ID | Adapter Module | Runtime State | Verification & Notes |
|---|---|---|---|
| `noaa_gfs` | `backend/providers/noaa_gfs_adapter.py` | **HEALTHY** | Confirmed live via NOMADS `filter_gfs_0p25.pl` with pure-Python `grib2_simple.py` decoding; public domain (NOAA/NCEP). |
| `ecmwf_open_data` | `backend/providers/ecmwf_adapter.py` | **DEGRADED** *(Windows host)* | CC BY 4.0; requires `eccodes` / `cfgrib` C library (unavailable on current Windows host without conda/Linux container; operational on Linux workers). |
| `imd` | `backend/providers/imd_adapter.py` | **NOT_CONFIGURED** | Requires IMD API Portal JWT + API key + static public IP whitelist; returns explicit unconfigured state rather than synthetic warnings/observations. |
| `open_meteo` | `backend/providers/open_meteo_adapter.py` | **GATED / NON-COMMERCIAL** | CC BY 4.0 NonCommercial (`ALLOW_NONCOMMERCIAL_OPEN_METEO` / `OPEN_METEO_COMMERCIAL_LICENSE` env gate); disabled by default in commercial mode. |


---

## Phase 6 Central Provider Registry Reconciliation
- **Live Keyless Reanalysis:** `nasa-power` (`NASA POWER Daily Reanalysis`, `power.larc.nasa.gov`, `US-Gov-Public-Domain`, `TemporalClass.REANALYSIS`) verified `HEALTHY` with live `105`-record ingestion (`hist-nasa-power-mumbai-5603d5a6`).
- **Credential-Gated Reanalysis:** `copernicus-cds-era5` and `copernicus-cds-era5-land` audited and gated under `ACCESS_REQUIRES_CREDENTIALS` when `CDSAPI_KEY` is absent.
- **Registry Endpoint:** `GET /api/data-foundation/providers` exposes all `12` audited MonsoonVerse providers.


---

## Phase 7 India Observation Provider Reconciliation
- **NOAA GHCN-Daily India (`noaa-ghcn-daily-india`):** `HEALTHY_LIVE` (`US-Gov-Public-Domain`, 3,807 IN stations, live `145` records ingested for `IN009010100` Bengaluru through `2026-11-18`).
- **IMD 0.25° Gridded Rainfall (`imd-gridded-rainfall-0p25`):** `TLS_OR_PORTAL_GATED` (`imdpune.gov.in` TLS chain failure; parser & QC ready for locally staged official NetCDF/GRD files; `IMD-Research-NonCommercial`, redistribution restricted).
- **IMD DSP Station Observations (`imd-dsp-station-obs`):** `PORTAL_REGISTRATION_REQUIRED` (`dsp.imdpune.gov.in`).


---

## Phase 8 Operational Forecast Archive Reconciliation
- **NOAA GFS 0.25° (`noaa-gfs-0p25`):** `COMPLETED` (`4/4` leads, `256` station points persisted, `US-Gov-Public-Domain`, trailing 30-day NOMADS/NODD retention).
- **ECMWF IFS 0.25° (`ecmwf-ifs-0p25`):** `PARTIAL` (`43` surface `.index` params discovered on AWS S3 `ecmwf-forecasts`, `CC-BY-4.0`, binary decode gated by `ECCODES_BINARY_DECODE_UNAVAILABLE`).


---

## Phase 9 Provider & Worker Reconciliation
- **NOAA GHCN-Daily (`SFLAG=2` SSOD v2):** Reclassified to `SOURCE_INTERVAL_UNVERIFIED` per `readme.txt` until SSOD v2 cutoff semantics are verified; `MFLAG='H'` on `PRCP` flagged for trace ambiguity; `MFLAG='A'` on `PRCP` classified as `PARTIAL_DAY_ACCUMULATION` (6h).
- **ECMWF IFS 0.25° (`ecmwf-ifs-0p25`):** Native `ecCodes 2.45.0` CCSDS/AEC decoder verified in WSL2 Linux; live AWS S3 (`HTTP 503`), Azure (`HTTP 409`), and `data.ecmwf.int` (`TLS`) currently blocked upstream.


---

## Stage 1 Provider Reconciliation
- **ECMWF IFS 0.25° (`ecmwf-ifs-0p25`):** **OPERATIONAL IN LINUX** via Google Cloud Storage (`storage.googleapis.com/ecmwf-open-data`, `CC-BY-4.0`) + native `ecCodes 2.45.0` (`192` points persisted for `2026-11-28 12z`).
- **NOAA GFS 0.25° (`noaa-gfs-0p25`):** **OPERATIONAL** (`2026-11-28 00z` & `2026-11-29 00z`, `512` total points across 2 cycles).
