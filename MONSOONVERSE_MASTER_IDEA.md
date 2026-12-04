# MONSOONVERSE
## Master Product, Scientific and Technical Blueprint

**Working title:** MonsoonVerse — Multiverse of Monsoon  
**Product category:** Earth-system intelligence, weather and climate decision-support platform  
**Product scope:** India-first, globally extensible  
**Document type:** Master idea / north-star product blueprint  
**Version:** 1.0  
**Prepared:** 28 November 2026  
**Status:** Strategic blueprint — not a claim that the proposed systems are already implemented  
**Primary repository:** https://github.com/gokul1599/climate  

---

## 0. The product decision

MonsoonVerse should become a unified **Earth-System Intelligence Platform** that helps people understand what the atmosphere, land, ocean and water systems are doing; what may happen next; how reliable that outlook is; and what decisions are safer or more useful as a result.

It should not become twenty disconnected mini-apps. It should be one product with:

- one location and administrative-boundary system;
- one shared 2D geospatial workspace;
- one time system that distinguishes observation time, forecast issue time and forecast valid time;
- one data-ingestion and provenance foundation;
- one model and forecast-verification foundation;
- one risk and impact engine;
- one conversational AI interface grounded in the same governed data;
- one alerts and notification system;
- one research and developer workspace.

The platform has **eight flagship systems** and **twelve integrated intelligence capabilities**. All twenty belong to the same platform and share the foundation above. They should be released in stages, but the product architecture must not isolate them into unrelated applications.

### Product principles

1. **Scientific correctness before visual spectacle.** Every number, map layer and AI explanation must have a traceable source, timestamp, unit and limitation.
2. **Evidence before confidence.** Display uncertainty and verification results. Never invent a confidence percentage to make a forecast look authoritative.
3. **India-first, not India-only.** Prioritise Indian monsoon, district, basin, agriculture and warning workflows while designing global data contracts.
4. **2D-first experience.** The main product uses clear 2D maps, charts, timelines, tables and spatial layers. Do not make 3D scenes a dependency for core workflows.
5. **Hybrid science and AI.** Combine official numerical weather prediction, observations, reanalysis, satellite products, physical diagnostics and carefully evaluated ML. An LLM explains evidence; it does not create meteorological truth.
6. **No false live forecasts.** Historical simulations and backtests must never be relabelled as current operational forecasts.
7. **Open architecture, governed integrations.** Any suitable provider may be evaluated, but API terms, licenses, quotas, privacy, cost and redistribution rights still apply.
8. **Build on the existing project.** Audit the repository and preserve working assets before refactoring or replacing anything.

---

## 1. Vision and positioning

### Vision

Make high-quality weather, monsoon, hazard and climate intelligence understandable and actionable — from a farmer or household to a researcher, district planner or developer.

### Mission

Unify trusted environmental data, forecasting models, geospatial analysis and AI-assisted interpretation into a platform where every insight can be inspected, compared, verified and traced back to evidence.

### The problem MonsoonVerse addresses

Weather data, official warnings, satellite data, river observations, crop information, historical climate records and scientific models are distributed across different portals and formats. Users often have to:

- search multiple websites to understand one weather event;
- compare model outputs without knowing their issue times, resolution or skill;
- confuse an observation, reanalysis, forecast and long-range climate projection;
- interpret rainfall without seeing terrain, river basins, soil, land cover or exposure;
- receive a generic warning without a location-specific explanation of what is exposed;
- ask an AI assistant a question without knowing which data actually supports its answer.

MonsoonVerse should turn this fragmented workflow into a common evidence-based workspace.

### Differentiation

The differentiator is not simply “more APIs” or “an AI chatbot”. It is the combination of:

- an India-aware monsoon and extreme-event intelligence layer;
- a transparent multi-model forecast and verification system;
- historical, current, forecast and future-climate data in one temporal framework;
- a 2D climate digital twin connecting atmosphere, ocean, land, water and exposure;
- crop, watershed, infrastructure and human-impact context;
- reproducible scenarios and research tools;
- AI answers that cite the platform’s own source records and reveal uncertainty.

---

## 2. Who the platform serves

| User group | Main needs | Main MonsoonVerse value |
|---|---|---|
| General public | Local conditions, rain outlook, warnings and understandable explanations | Trustworthy local weather and clear risk context |
| Farmers and agricultural advisors | Rain timing, dry spells, heat, soil moisture, crop-stage risk and advisories | Crop- and location-aware climate decisions |
| Researchers and students | Historical data, reanalysis, model comparison, event studies and exports | Reproducible scientific workspace |
| Disaster-management teams | Heavy rain, cyclone, flood, drought, heat and exposed assets | Situation awareness and evidence trails |
| Planners and infrastructure teams | Climate hazards affecting roads, settlements, utilities and facilities | Exposure and adaptation intelligence |
| Developers and institutions | Stable APIs, metadata, webhooks, exports and documentation | Governed data products and integration tools |

The platform must not imply that a consumer dashboard is an official emergency service. Official warnings remain attributed to the issuing authority. MonsoonVerse can add analysis and context, but must not impersonate an authority or silently rewrite an official warning.

---

## 3. The eight flagship systems

### System 1 — Weather Intelligence

**Purpose:** Give users a dependable view of current weather and the near-term outlook for a selected point, city, district or region.

**Capabilities**
- Current conditions with observation time and source.
- Hourly forecast and daily forecast, with the available forecast horizon clearly stated.
- Temperature, apparent temperature, precipitation, probability of precipitation, wind, humidity, pressure, cloud, visibility and relevant indices where supported.
- Rainfall accumulation views for 1-hour, 3-hour, 6-hour and 24-hour periods where source data allows.
- City, district and saved-location comparisons.
- Sunrise/sunset and daylight context where relevant.
- Weather warnings and data-freshness status.
- Forecast timeline aligned to the user's selected location timezone while retaining UTC internally.

**Key interface:** Location header, current conditions, hourly strip, daily timeline, rainfall chart, wind view, warning panel, source and update timestamp.

**Rules:** Do not display a provider's “current” model estimate as a ground observation. Label model-derived values. Do not promise a 10-, 14- or 16-day forecast if the selected source does not supply it. Different providers may have different horizons and update times.

### System 2 — AI Forecasting Engine

**Purpose:** Produce a transparent forecast synthesis and carefully evaluated regional predictions, rather than hiding model disagreement behind one number.

**Capabilities**
- Ingest selected operational NWP model runs and observations.
- Compare official and independent model guidance.
- Multi-model ensemble summaries where compatible data are available.
- Bias correction and statistical post-processing by lead time, season and region.
- ML downscaling only where training data and validation support the claimed spatial scale.
- Probabilistic precipitation and threshold exceedance products.
- Model-version registry, reproducible training/evaluation records and rollback.
- Forecast quality dashboards by variable, lead time, season, geography and event type.

**Initial approach:** Keep official NWP model guidance as a core reference. Evaluate ML models as supplements through time-separated and event-aware backtests. Preserve the current MonsoonVerse LocalResNet baseline and checkpoint as a benchmark. Do not retrain over it or promote a replacement without a separate experiment, immutable artifact, metrics and review.

**Required output metadata:** Model name/version, source run or issue time, valid time, lead time, initialization cycle, grid/resolution, ensemble member or statistic, units, post-processing version and uncertainty description.

### System 3 — Monsoon Intelligence

**Purpose:** Make the Indian monsoon a first-class scientific and operational domain rather than a generic rain layer.

**Capabilities**
- Monsoon onset and withdrawal monitoring using documented official definitions and indicators.
- Progression and active/break phase context.
- Rainfall distribution by state, subdivision, district, basin and selected custom regions when source resolution permits.
- Seasonal cumulative rainfall compared with a clearly named climatological baseline.
- Rainfall anomaly maps and time series.
- Moisture transport and circulation diagnostics where upper-air data permit.
- Low-pressure systems, depressions and cyclone context using official bulletins and tracks.
- Monsoon performance by year, season, region and crop calendar.
- Explainable summaries such as “where rainfall is above/below the selected normal and over what period”.

**Scientific requirements:** Define the baseline period for every anomaly. State whether rainfall is observed, forecast or reanalysis. Do not classify onset, active/break spells or withdrawal using an undocumented threshold. Do not mix station, district-aggregated and model-grid rainfall without documenting the method.

### System 4 — Extreme Event Intelligence

**Purpose:** Detect, monitor and explain high-impact weather and climate hazards.

**Hazard families**
- Extreme rainfall and severe thunderstorms.
- Cyclones and severe cyclonic systems.
- Riverine and urban flood conditions.
- Drought and agricultural dry spells.
- Heatwaves and cold waves.
- Strong winds, coastal hazards and storm surge where data support exists.
- Lightning, hail, wildfire and compound events where relevant data are available.

**Capabilities**
- Event timeline with source bulletins and observations.
- Official-warning ingestion and status/expiry tracking.
- Rainfall threshold exceedance and accumulation analysis.
- Hazard footprints and affected-area summaries.
- River-basin context, antecedent rainfall and terrain.
- Location-specific impact context and exposed assets.
- Event comparison with historical analogues, with methodology disclosed.
- Post-event review and verification report.

**Risk model:** Separate hazard, exposure and vulnerability. A risk result should explain its components and evidence. Do not state that a location will flood from rainfall alone; hydrology, drainage, terrain, upstream conditions and local observations matter.

### System 5 — Agricultural Climate Intelligence

**Purpose:** Translate climate conditions into crop- and farm-relevant context without pretending to replace agronomists or local agricultural institutions.

**Capabilities**
- Crop and crop-stage profiles.
- Rainfall adequacy, dry-spell and excess-rain indicators.
- Heat and cold stress indicators where agronomically validated.
- Soil moisture and soil-property context with resolution and source limitations.
- Vegetation indices such as NDVI/EVI when satellite observations are usable and cloud limitations are shown.
- Crop-health anomaly monitoring and optional image-based models.
- Irrigation timing support based on weather, soil, crop stage and water availability.
- Pest/disease favourability signals only when validated with suitable data and agronomic expertise.
- Official agrometeorological advisories, attributed to their issuer.
- Regional crop calendar and rainfall-risk summaries.

**Safety:** Advice must state the crop, stage, location, data date and assumptions. Never create pesticide, fertiliser or irrigation prescriptions from a generic LLM answer. Unsupported crop diagnosis must be marked as unknown, not fabricated.

### System 6 — Climate Digital Twin

**Purpose:** Provide a unified, interactive 2D spatial workspace for exploring how environmental systems and human exposure relate across India and, later, globally.

**Core 2D layers**
- Administrative boundaries and location search.
- Temperature, rainfall, wind and pressure fields.
- Official warning polygons or affected administrative regions.
- Satellite-derived vegetation and land-cover indicators.
- Elevation, slope, terrain and drainage context.
- Rivers, basins, watersheds and selected reservoir/river observations.
- Soil and land-surface context.
- Population, settlements, roads and critical facilities where licensing and authoritative datasets permit.
- Coastal/ocean layers and air-quality layers when coverage is available.

**Interaction model**
- Layer catalogue with source, units, resolution and last update.
- Time slider and playback for historical, forecast and event timelines.
- Compare dates, model runs, scenarios and historical baselines.
- Click/inspect a grid cell or feature to reveal its metadata and time series.
- Region selection by point, district, basin or polygon.
- Export selected layers/series with provenance.

**Important:** The digital twin is not a continuously accurate replica of every physical process. It is a geospatial decision-support view built from specific datasets and models. Label coverage, resolution, latency and missing areas.

### System 7 — Historical Climate Research

**Purpose:** Let users investigate climate patterns and historical events using traceable long-term datasets.

**Capabilities**
- Historical daily, hourly and monthly time series according to dataset availability.
- Seasonal and annual climate summaries.
- Rainfall and temperature anomalies against configurable reference periods.
- Trend estimation with statistical assumptions and uncertainty.
- Extreme-value frequency analysis where sample sizes and methods support it.
- Historical event explorer and year-over-year comparisons.
- Reanalysis downloads and region/time subsetting.
- Research notebooks or reproducible analysis jobs.
- Dataset citations, DOI/metadata and download manifests.

**Data distinction:** Reanalysis is a model-assimilation product, not a direct observation at every grid cell. It is highly useful for research but must be labelled accordingly.

### System 8 — Climate AI Assistant

**Purpose:** Provide natural-language access to MonsoonVerse datasets, maps, forecasts, alerts and research tools.

**Example questions**
- “Compare rainfall in Hyderabad and Vijayawada for the last seven days.”
- “Why is the forecast for this district different across models?”
- “Show the monsoon rainfall anomaly for this subdivision against 1991–2020.”
- “Which crop stages are exposed to the forecast dry spell?”
- “Summarise the official cyclone warning and the affected coastal districts.”
- “Explain what this map layer measures and when it was updated.”

**Assistant design**
- Retrieve from governed data products and approved scientific documentation.
- Use typed tools for location resolution, queries, comparisons, charts, maps and exports.
- Return citations to dataset/source records, issue time and valid time.
- Distinguish known data, model output, derived analysis and inference.
- Ask for clarification when location, period, unit or crop is ambiguous.
- Show uncertainty and missing data.
- Keep external actions read-only by default. Notifications, sharing, account changes and other writes require explicit user permissions.

**Non-goal:** The assistant must not invent current weather, issue official warnings, fabricate source citations, or convert an unverified model estimate into a factual statement.

---

## 4. Twelve integrated intelligence capabilities

These are additional capabilities inside the same MonsoonVerse platform — not separate products.

### 9. Forecast Verification & Model Intelligence
- Automated forecast-versus-observation matching by valid time and lead time.
- RMSE/MAE for continuous variables; appropriate categorical scores such as CSI/POD/FAR for threshold events; Brier score and reliability diagrams for probabilities.
- Rainfall threshold skill, heavy-rain detection and event-specific evaluation.
- Model leaderboard with transparent sample counts, periods, regions and data exclusions.
- Verification against more than one suitable observation source where possible.
- Immutable benchmark reports and regression gates for model promotion.

### 10. Uncertainty & Probability Intelligence
- Ensemble spread and calibrated probability products.
- Probability of exceeding user-defined rainfall, wind, temperature or river-level thresholds.
- Confidence/uncertainty bands on charts.
- Map layers showing probability, ensemble spread and data gaps separately.
- Reliability checks by region and lead time.
- Clear separation of ensemble disagreement from forecast error probability.

### 11. Intelligent Alerts & Early Warning
- User-defined locations, areas, hazards, thresholds and quiet hours.
- Official warning ingestion with issuer, issue time, severity, expiry and source link.
- Additional MonsoonVerse-derived alerts clearly marked as platform analysis.
- Deduplication, escalation, update and cancellation logic.
- Push, email, SMS and WhatsApp integrations only after provider terms, user consent and operational costs are reviewed.
- Delivery receipts, retry policy and alert audit history.

### 12. Hydrology & Water Intelligence
- River gauge level and discharge series.
- Basin rainfall and antecedent wetness.
- Catchment and watershed context.
- Reservoir/dam and groundwater datasets where reliable coverage exists.
- Flood threshold monitoring where station-specific danger/alert levels are available.
- Water availability, drought and seasonal water-stress indicators.
- Hydrological model outputs only after calibration and validation against suitable gauge records.

### 13. Ocean & Coastal Intelligence
- Sea-surface temperature, waves, currents, sea level and marine forecasts.
- Coastal warnings, port/coastal bulletins and cyclone-related marine context.
- Storm-surge and coastal-flood analysis where validated model data exist.
- Coastal exposure and shoreline-change context from appropriate geospatial products.
- Marine data metadata must state depth, temporal interval, grid and forecast/reanalysis status.

### 14. Air Quality & Atmospheric Composition
- PM2.5, PM10, ozone, NO2, SO2, CO and other pollutants where available.
- Station measurements and gridded estimates displayed as distinct products.
- AQI breakpoints and jurisdiction-specific standards documented.
- Smoke/dust/wildfire context and atmospheric transport products where supported.
- Station coverage and sensor quality visible to users.
- Do not extrapolate a city monitor reading to every neighbourhood without a defensible spatial method.

### 15. Weather Nowcasting
- Radar and satellite imagery ingestion.
- Precipitation cell detection and movement tracking.
- Short-term precipitation estimates and severe-storm monitoring.
- Lightning and storm-cell layers where data access exists.
- Nowcast performance evaluated by lead time and event class.
- Radar/satellite outages, scan times and coverage gaps made visible.

### 16. Climate Change & Future Scenarios
- Historical climate baselines and observed trends.
- CMIP6 and future CMIP datasets as appropriate, with scenario/model metadata.
- Temperature and rainfall projections by future period and emissions pathway.
- Multi-model ensemble summaries and uncertainty ranges.
- Heat, heavy-rain, drought and coastal risk indicators.
- Adaptation context for agriculture, water, urban areas and infrastructure.

**Rule:** Climate projections are not weather forecasts. They describe scenario-dependent climate statistics over longer periods, not the weather on a particular future date.

### 17. Impact & Exposure Intelligence
- Population and settlement exposure.
- Cropland, crop calendars and agricultural assets.
- Roads, rail, hospitals, schools, utilities and other infrastructure.
- Hazard-exposure intersection by administrative area or custom region.
- Vulnerability indicators only from documented, suitable datasets.
- Clear separation between exposed assets and predicted damage.

### 18. Climate Event Investigation
- Search and browse historical events.
- Unified timeline of official bulletins, rainfall, satellite scenes, model guidance and observed impacts.
- Cyclone track, flood development, heatwave or drought progression.
- Event analogues with explicit similarity method and caveats.
- Downloadable event dossiers for research and after-action review.

### 19. Scenario & Decision Simulator
- Controlled rainfall, temperature, wind or moisture perturbations.
- Compare baseline and modified assumptions.
- Explore plausible exposure and impact changes.
- Scenario provenance, model version, input range and assumptions visible.
- Monte Carlo/ensemble experiments where computationally justified.

**Important:** A scenario is a conditional experiment, not a prediction. Do not call a hypothetical perturbation a real forecast.

### 20. Developer & Research Workspace
- Documented and versioned MonsoonVerse APIs.
- User API keys with scopes, quotas and revocation.
- Dataset and model catalogue.
- CSV, GeoJSON, GeoTIFF/COG, NetCDF, GRIB and Parquet export where appropriate.
- Reproducible research jobs and notebooks.
- Webhooks for approved alert events.
- API usage, latency and provider health dashboards.
- Dataset citation and attribution templates.

---

## 5. Product experience and information architecture

### Primary navigation

1. **Overview** — national/regional situation, saved locations, active warnings and data health.
2. **Forecast Studio** — current conditions, forecast timelines, multi-model comparison and uncertainty.
3. **Monsoon** — onset/withdrawal, progression, seasonal rainfall, anomalies and circulation context.
4. **Hazards** — cyclones, extreme rainfall, flood, drought, heat and event investigations.
5. **Agriculture** — crop calendars, crop-stage risk, rainfall/soil moisture and official advisories.
6. **Earth Twin** — interactive 2D map and environmental layers.
7. **Climate Research** — historical trends, reanalysis, future projections and research exports.
8. **AI Assistant** — conversational analysis across the platform.
9. **Alerts** — subscribed locations, warning history and notification preferences.
10. **Trust Center** — data sources, model skill, uncertainty, freshness and quality.
11. **Developer** — APIs, datasets, webhooks, examples and usage.

### Shared interface elements

- Global location search and saved places.
- Shared date/time selector, respecting the selected location timezone.
- Shared map layer selector and 2D map canvas.
- Consistent charts with units, legend, source and timestamp.
- Source/provenance drawer accessible from every data product.
- Global system-health indicator for stale or unavailable providers.
- Accessible colour palettes and non-colour indicators for warnings.

### Visual direction

Retain the established dark scientific visual language as the starting design token set:

- Ink Black: `#080B0A`
- Silverglass: `#111815`
- Primary text: `#DCE4DF`
- Secondary text: `#AAB6AF`
- Muted green-grey: `#9EB0A6`
- Electric Lime accent: `#C7F36B`

Use restrained accent colour, high contrast, clean typography, compact but readable data density, clear card hierarchy and deliberate empty/loading/error states. The experience should feel like a serious modern scientific instrument, not a generic weather template or an overloaded admin dashboard.

**2D rule:** Use 2D maps, time series, cross-sections, tables and diagrams for the core experience. Do not add decorative 3D scenes to Forecast Studio or other primary data workflows.

---

## 6. Time, geography and scientific data contracts

This is one of the most important architecture decisions. Every data point and map layer must carry enough metadata to prevent temporal and spatial misinterpretation.

### Temporal classes

| Class | Meaning | Example label |
|---|---|---|
| Observation | Measurement or reported observation at a real time | Observed at 10:30 IST |
| Reanalysis | Retrospective data-assimilation product | ERA5 reanalysis, valid 00 UTC |
| Forecast | Prediction produced by a specific model run | ECMWF IFS, issued 00 UTC, valid +72 h |
| Projection | Long-range climate-model scenario output | CMIP6 SSP pathway, 2041–2060 |
| Scenario | Conditional synthetic experiment | +10% rainfall perturbation, experiment v3 |
| Historical replay | Past event or model replay | Replay of event date; not a live forecast |

### Required time fields

- `observed_at` where a measurement time exists;
- `issued_at` or `initialization_time` for a forecast or warning;
- `valid_from` and `valid_to` for the time represented;
- `ingested_at` for platform ingestion;
- `updated_at` for the provider's latest update;
- `timezone` for user presentation, with UTC stored canonically.

A rolling calendar can display Day 1 as the selected location's current local date and Day 2 as the next local date. However, the values shown on those dates must retain their actual source valid times. A UI date rollover must never shift or relabel a forecast that was issued for another valid period.

### Required spatial fields

- Geometry or grid identifier.
- Coordinate reference system (CRS).
- Spatial resolution or station location.
- Administrative hierarchy and boundary-version reference where relevant.
- Source footprint and coverage limitations.
- Aggregation/downscaling method if transformed to another geography.

### Minimum provenance record

Every dataset or derived product should expose:

- provider and dataset name;
- source URL or citation/DOI;
- data licence and terms reference;
- issue/update/observation/valid time as applicable;
- units and variable definition;
- spatial and temporal resolution;
- ingestion timestamp and processing version;
- quality-control flags and missing-data status;
- upstream source dependencies;
- transformation/aggregation steps;
- known limitations.

Adopt established scientific conventions where feasible, including CF metadata for climate variables and interoperable geospatial formats such as GeoJSON, GeoTIFF/COG, NetCDF, Zarr and STAC.

---

## 7. Data-source and API strategy

MonsoonVerse should use a provider-adapter architecture. It should not couple the frontend or core domain logic directly to one vendor's JSON response.

### Tier A — Indian official and institutional sources

| Source | Potential role | Integration stance |
|---|---|---|
| India Meteorological Department (IMD) | City/district forecasts, current weather, nowcast, warnings, rainfall, cyclone, marine, radar/lightning and agromet information | Primary India authority for official forecasts and warnings. Use its API management portal and confirm access, authentication, terms and allowed reuse before production. |
| Central Water Commission (CWC) / National Water Data Portal | Hourly river-level and discharge telemetry, station geography and basin context | High-priority hydrology source. Validate whether a given feed is current, historical or scheduled; portal listings can include distinct historical periods and future programme datasets. |
| CPCB / State Pollution Control Boards | Indian air-quality monitoring and official AQI context | Evaluate official access route, schema, station metadata, data licence and update reliability. |
| Government and state open-data portals | District boundaries, administrative codes, agriculture, water and exposure datasets | Use only with source-level quality, licence and refresh review. |
| IMD Agromet services | Crop-specific advisory bulletins | Preserve issuing institution and bulletin timestamp; do not rewrite as an official MonsoonVerse advisory. |

The current IMD API reference lists city forecasts, forecast by latitude/longitude, subdivision and district rainfall forecasts, current weather, district/station nowcasts, warnings, river-basin QPF, marine bulletins, cyclone tracks/warnings/cones, radar/lightning and agromet advisories. The reference and new API management portal are the starting points for integration, not proof that every endpoint is openly callable without registration.

### Tier B — Global operational forecast and observation sources

| Source | Potential role | Caveats |
|---|---|---|
| ECMWF IFS / AIFS Open Data | Global operational forecast guidance and model comparison | The open-data subset is not the full ECMWF archive. Track its changing parameters, cycles, retention and terms. Attribute CC BY 4.0 data and comply with ECMWF terms. |
| NOAA / NCEP / GFS | Global forecast guidance and complementary analysis | Select suitable official distribution and data products; normalise grid, units, run times and missing values. |
| NOAA NCEI Climate Data Online | Historical station and climate datasets | API token and request limits apply; useful for US/global climate research datasets where coverage is available, not a substitute for Indian official observations. |
| Open-Meteo | Fast integration for prototyping and independent model comparison | Free API use is non-commercial, with published request limits and CC BY 4.0 attribution requirements. Commercial deployments need an appropriate paid licence or a properly evaluated self-hosting route. Do not confuse its API service licence with the AGPLv3 source-code licence. |

### Tier C — Historical climate and reanalysis

| Source | Potential role | Caveats |
|---|---|---|
| Copernicus Climate Data Store — ERA5 | Global hourly atmospheric, land-surface and sea-state reanalysis; historical research and model evaluation | Reanalysis, not a real-time observation feed or an operational forecast. Understand ERA5T latency and product versioning. |
| ERA5-Land | Higher-resolution land-surface historical context, including soil and land variables | Approximately 9 km global land grid; still a reanalysis/land product and not field-scale measurement. |
| NASA POWER | Daily/hourly/monthly/climatological solar and meteorological parameters, especially useful for agriculture/energy research | Confirm parameter, temporal resolution, spatial scale and data lineage for each query. |
| CMIP6 / ESGF / Copernicus CDS | Long-term climate scenarios, historical simulations and multi-model uncertainty | Use for climate risk and adaptation, not specific-day weather. Retain model, experiment, scenario, ensemble and period metadata. |

### Tier D — Earth observation and geospatial intelligence

| Source | Potential role | Caveats |
|---|---|---|
| Copernicus Data Space Ecosystem | Sentinel and other EO catalogue, product access, visualisation and processing APIs (including STAC/openEO/Sentinel Hub pathways) | Authentication, quotas, product availability, cloud masks and licensing must be reviewed. |
| NASA Earthdata | Satellite, land, atmosphere, precipitation and environmental research datasets | Select data products individually and inspect their product-level terms and latency. |
| Google Earth Engine | Cloud-scale geospatial computation and large EO archives | Requires a configured Cloud project and registration. Commercial operational use requires an appropriate paid plan; non-commercial eligibility must be genuine and maintained. Do not assume a free research setup permits commercial use. |
| NASA FIRMS | Satellite fire detections and wildfire-event context | API access uses a MAP_KEY and rate/usage limits. Hotspots are detections, not a complete ground-truth fire perimeter. |

### Tier E — Water, ocean, air quality and soil

| Source | Potential role | Caveats |
|---|---|---|
| Copernicus Marine Service | Global ocean and marine data through programmatic services, NetCDF/Zarr files and map services | Check product-specific temporal/depth coverage and service availability. |
| OpenAQ | Global public air-quality observations | Its coverage is only the public data it has discovered or received; it is not a complete inventory of all monitors. Comply with third-party source terms. |
| NASA FIRMS | Fire detections supporting wildfire and smoke context | Use alongside other observations; do not infer fire impact from hotspot count alone. |
| ISRIC SoilGrids | Soil-property context | Its REST API is currently reported as paused in the inspected status page and is beta/no-SLA. Do not make it a production dependency until service status is rechecked. Prefer an approved bulk-data route or alternative source if needed. |
| IQAir / AQICN / Weatherstack / Storm Glass and similar catalogue entries | Optional commercial/secondary products after evaluation | API keys, pricing, attribution and redistribution rights vary. Compare against official/institutional sources before selecting. |

### What the two supplied GitHub repositories contribute

#### A. `public-apis/public-apis`

Repository: https://github.com/public-apis/public-apis  

**Finding:** This is a community-curated directory of third-party APIs. Its README includes categories such as Weather, Environment, Geocoding, Government, Open Data, Science & Math and Transportation. The repository itself is MIT-licensed, but that licence applies to the catalogue project — it does **not** grant MonsoonVerse permission to use every API listed in it.

**Useful discovery leads from the inspected catalogue**
- Weather: Open-Meteo, RainViewer, NOAA AviationWeather, NASA POWER, OpenAQ/AQICN and other weather services.
- Environment: OpenAQ, IQAir, sensor.community, SoilGrids and wildfire-related entries.
- Geocoding: geocoders and administrative-division sources for location lookup and geography enrichment.
- Open Data / Government / Science: potential public datasets, scientific publication metadata and government data portals.
- Marine/transportation: NOAA CO-OPS and marine data services where relevant.

**How MonsoonVerse should use it**
1. Treat it as a discovery index and research checklist, not as a source of truth for live data.
2. Shortlist a provider only when it fills a real data gap in a named MonsoonVerse system.
3. Read the provider's own API documentation, terms, licence, privacy and rate-limit policy.
4. Record attribution, commercial permission, redistribution, caching and retention conditions.
5. Test source timestamps, units, coverage, missing values, latency and outage behaviour.
6. Add the provider behind a typed adapter with a fallback where justified.
7. Revalidate the entry periodically; the catalogue can change and listings can be stale.

**Do not** integrate every API in the catalogue. Many entries are unrelated to climate, geographically limited, paid, experimental, or unsuitable as a critical dependency.

#### B. `affaan-m/ECC`

Repository: https://github.com/affaan-m/ECC  

**Finding:** ECC is an MIT-licensed AI-agent engineering toolkit. Its README describes a workflow of plan → test → implement → review → verify → remember → improve, supported by agents, skills, hooks, rules, memory and security scanning. It is not a climate dataset, forecasting model or runtime service for the MonsoonVerse application.

**High-value ECC capabilities for this project**
- `mle-workflow`: production ML engineering — data contracts, reproducible training, evaluation, model deployment, monitoring and rollback.
- `mle-reviewer`: reviews data leakage, reproducibility, offline/online evaluation, model serving, monitoring and rollback.
- `deep-research`: structures multi-source technical research and cited due diligence; its README warns that MCP tool names and quotas can drift, so verify live tools before relying on them.
- `agent-security-hardening`: trust boundaries, untrusted-content handling, least privilege, authorization before side effects and credential protection.
- `react-testing`: user-visible component and hook tests, accessible queries, request mocking and browser-test boundaries.
- `python-reviewer`: typed, secure and maintainable Python review.
- `architect`: architecture choices, interfaces, trade-offs, scalability and maintainability.
- AgentShield/security workflows: inspect agent instructions, hooks, MCP configuration, permissions and secrets in the development environment.

**Recommended use**
- Use ECC as a selective developer workflow around Claude Code or another supported coding agent.
- Enable the skills that match the current task; do not install every hook or agent blindly.
- Keep the MonsoonVerse project rules as the authoritative product/science requirements.
- Ask agents to inspect the current repository before proposing structural rewrites.
- Require tests and independent review for model, data-ingestion, alerting and security changes.
- Review third-party skills and executable hooks before enabling them. Treat external webpages, API responses, datasets and agent outputs as untrusted data.

ECC should improve how MonsoonVerse is built and reviewed; it should not become a runtime dependency for end users.

---

## 8. Provider integration architecture

### Provider adapter pattern

Each external source gets an isolated adapter with a stable internal contract:

- `discover()` — dataset and endpoint metadata;
- `health_check()` — endpoint reachability and provider status;
- `fetch()` — bounded request with pagination/time/geography controls;
- `normalise()` — units, coordinates, timestamps, variable names and schemas;
- `validate()` — range, missingness, freshness, geometry and metadata checks;
- `persist()` — store raw immutable response/file and canonical records;
- `attribute()` — preserve source and licence metadata;
- `report_status()` — latency, errors, quota, freshness and last successful ingestion.

The platform should preserve raw provider data where licence and storage terms allow, alongside a normalised representation. A derived product must keep links to the exact source records and processing version used to create it.

### Source-selection scorecard

Evaluate each candidate across the following dimensions before production use:

1. Scientific/measurement authority and provenance.
2. Geographic coverage — India, state, district, basin, global, station or grid.
3. Temporal coverage, latency and update frequency.
4. Spatial and temporal resolution.
5. Variable quality, completeness and known biases.
6. API uptime, published SLA and support route.
7. Authentication, quotas, throttling and concurrency limits.
8. Licence, attribution, redistribution, caching and commercial-use rights.
9. Cost at projected call/data volume.
10. Privacy implications and data residency.
11. Provider outage handling and alternative source.
12. Suitability for the intended scientific or operational decision.

A popular API is not automatically a scientifically appropriate API. Free access is not the same as unrestricted use.

---

## 9. Recommended technical architecture

### Architecture stance

Start with a **modular, testable platform and separately executable data/model workers**, not an early microservices maze. Split services only when scaling, security, team ownership or operational requirements justify it.

### Frontend

- React + TypeScript using the existing Vite project if the repository audit confirms it remains the right foundation.
- Tailwind CSS with a documented design-token system.
- MapLibre GL JS for primary 2D map interaction.
- deck.gl only for high-volume geospatial visualisation where profiling shows value.
- A charting library selected for time-series, scientific axes, uncertainty bands and export needs.
- TanStack Query or an equivalent server-state cache for API data.
- Zod or an equivalent runtime schema validator at frontend boundaries.
- Accessible component system, keyboard navigation, responsive layout and reduced-motion support.

Avoid adding multiple overlapping state-management or visualisation libraries without a measured need.

### Application API

- Python + FastAPI for data products, model orchestration, analysis endpoints and typed schemas.
- Pydantic for request/response contracts.
- API versioning and explicit authentication/authorisation.
- Separate read/query endpoints from expensive asynchronous jobs.
- Job creation returns a job identifier; clients poll or subscribe to job status instead of holding long HTTP requests open.

### Data and compute

- **Relational metadata/control plane:** PostgreSQL. Neon can remain a candidate because it is already part of the user's development stack; verify extension support, connection behaviour, storage/compute economics and query performance before making it the only geospatial store.
- **Spatial database:** PostGIS-capable PostgreSQL for boundaries, stations, assets, geometry and spatial indexes, if the selected managed database supports the required extensions and workload.
- **Object storage:** S3-compatible storage for large NetCDF, GRIB, GeoTIFF/COG, Zarr and Parquet products. Do not place large raster/time-series payloads directly in relational rows.
- **Cache/queue:** Redis or a managed queue/cache for short-lived responses, job coordination and rate limits where appropriate.
- **Workers:** Containerised Python workers for ingestion, regridding, raster analysis, ML training and inference. Add orchestration such as Prefect/Dagster or a cloud-native scheduler only when job dependencies and recovery justify it.
- **Scientific libraries:** xarray, Dask where scale needs it, cfgrib/ecCodes for GRIB, rasterio/rioxarray, GeoPandas, Shapely, pyproj, NumPy, pandas and PyTorch as appropriate.

### Deployment boundary

- Vercel is suitable for the frontend and lightweight application endpoints.
- Put heavy GRIB/NetCDF ingestion, raster processing, regridding, model training and GPU inference in dedicated container/worker compute rather than forcing them into the frontend deployment.
- Vercel functions have configurable execution-duration limits, and those limits depend on plan/runtime. This reinforces the need to make scientific processing asynchronous and independently deployable.
- Store secrets in server-side environment/secret management. Never expose provider keys in browser bundles.
- Use separate environments for development, staging and production.

### AI architecture

- LLM provider abstraction so the assistant is not hard-coded to one model provider.
- Retrieval from approved documentation, dataset metadata, platform analyses and source bulletins.
- Typed tools for data queries, forecast comparison, map generation, event lookup and report export.
- Citation objects returned by the tools, not invented by the language model.
- Prompt-injection defence for external pages, files, weather bulletins and user-uploaded content.
- Human approval for sensitive or irreversible actions.
- Evaluate groundedness, numeric correctness, citation coverage, refusal behaviour and latency.

### Observability

- Structured logs with request/job/source/model identifiers.
- Metrics for API latency, job duration, ingestion freshness, provider failures, queue depth, forecast generation and AI tool errors.
- Error tracking and distributed tracing.
- Provider-health dashboard and stale-data warnings.
- Cost monitoring by provider, data product, model and feature.

---

## 10. Core data model (conceptual)

The following entities are a conceptual starting point. The repository audit and data-volume estimates must determine the final schema and storage layout.

| Entity | Responsibility |
|---|---|
| `Provider` | Provider identity, API base, terms, licence, quota and health configuration |
| `Dataset` | Dataset definition, variables, coverage, resolution, citation and access policy |
| `DatasetVersion` | Source release/version and immutable metadata |
| `IngestionRun` | Job ID, requested range, status, logs, counts and validation report |
| `Observation` | Station/grid/point measurement with time, value, unit and quality flags |
| `ForecastRun` | Model, initialization time, domain/grid, version and source files |
| `ForecastValue` | Variable, location/grid, valid time, lead time, statistic/member and value |
| `EnsembleMember` | Ensemble membership and metadata |
| `GeographicFeature` | Administrative areas, stations, basins, rivers, assets and geometries |
| `Warning` | Issuer, alert ID, area, severity, issue/valid/expiry time and source link |
| `HazardEvent` | Event identity, event type, footprint, timeline and evidence |
| `RiskProduct` | Hazard, exposure, vulnerability, method and uncertainty |
| `Advisory` | Issuer, crop/region, issue/valid time and original bulletin |
| `ModelVersion` | Training data, code, configuration, weights, metrics and approval state |
| `VerificationMetric` | Metric, variable, threshold, region, lead time, sample count and evaluation window |
| `Scenario` | Input perturbation, assumptions, model version, result and provenance |
| `UserLocation` | User-owned place with explicit privacy/access controls |
| `AlertSubscription` | User preferences, channels, thresholds and consent |
| `Citation` | Dataset, bulletin, paper or provider reference used by an insight |

Use partitioning, object storage and analytical formats based on measured scale. Avoid turning a single transactional Postgres database into a warehouse for every full-resolution climate tensor.

---

## 11. Machine-learning and scientific validation strategy

### Model lifecycle

1. Define the product question and measurable acceptance criteria.
2. Register data sources, variables, units, grid, time coverage and licence.
3. Build an immutable, reproducible training/evaluation dataset manifest.
4. Establish a simple baseline and preserve it.
5. Split by time and event in a leakage-resistant way; never randomly mix adjacent time slices if that leaks information.
6. Train candidate models with recorded seeds, configs, dependencies and artifacts.
7. Evaluate by variable, lead time, season, region, extreme-event class and missing-data condition.
8. Compare against official NWP and simple statistical baselines.
9. Review calibration, uncertainty, robustness and failure cases.
10. Promote only after quality gates pass; keep rollback to the previous approved version.
11. Monitor data drift, forecast skill drift, missing features and operational failures.

### Existing hackathon model — preservation record

The previous hackathon work reported the following baseline. These are historical project-reported results, not independently re-measured in this document:

- Model: `MonsoonVerse-LocalResNet-v4`.
- Seed: `123`.
- Parameter count: `313,030`.
- Inputs: `24`; hidden width: `64`; residual blocks: `4`; dilations `[1, 2, 2, 1]`.
- Reported Protocol A model score: `65.56 / 70` (do not call this the overall hackathon score).
- Reported components: RMSE `27.14 / 30`; heavy-rain CSI `15 / 15`; anti-blur `10 / 10`; shock causality `13.41 / 15`.
- Reported two-seed mean: `65.44 ± 0.12`.
- Reported strengths/weakness: warm-ocean shock propagation `13 / 13`; `monsoon_stall` `2 / 13`.
- Baseline checkpoint SHA-256: `5773532aca4b9d59f335aa6e547f3f19ba6ff685ea028ac27f7e6d4d3edfa6f4`.

**Preservation instructions**
- Preserve the checkpoint and record its code/data/config provenance.
- Keep the historical benchmark script and evaluation protocol reproducible.
- Do not overwrite baseline weights.
- Create new experiment IDs and model versions for every candidate.
- Re-run the benchmark in the current repository before using the historical numbers as a release claim.
- Resolve weaknesses, including the reported monsoon-stall failure, through targeted datasets and experiments rather than prompt-level claims.

### Forecast verification principles

- Match forecasts to observations by valid time, location/grid and variable semantics.
- Evaluate each lead time separately.
- Include adequate samples and report sample counts.
- Evaluate heavy-rain thresholds and event cases separately from average weather.
- Use metrics suited to the forecast type; no single scalar score is sufficient.
- Compare against climatology and operational reference models.
- Check calibration before interpreting probabilities.
- Preserve versioned test sets and hidden/holdout periods.

---

## 12. Safety, privacy, security and governance

- Keep secrets on the server and rotate keys when needed.
- Use least-privilege credentials for every provider and worker.
- Keep provider connectors read-only unless a write action is specifically required.
- Validate all tool arguments at the action boundary.
- Treat API responses, scraped webpages, bulletins, files and model outputs as untrusted data.
- Record explicit user consent for notification channels and sensitive location use.
- Allow users to inspect, export and delete saved locations and account data subject to lawful retention.
- Do not store precise location history unless a feature needs it and the user has opted in.
- Rate-limit user and provider requests; prevent expensive accidental fan-out.
- Enforce tenant isolation and ownership checks for private projects, API keys and alerts.
- Maintain audit logs for alert creation, account changes, exports and privileged actions.
- Review package supply chain, CI permissions, container images and agent/MCP configuration.
- Use HTTPS, secure cookies, CSRF protections where applicable, restrictive CORS, CSP and dependency scanning.
- Keep disaster warnings and crop advisories attributed to their authority; MonsoonVerse-derived risk is clearly labelled as supplementary.

### AI-specific guardrails

- The assistant may explain an official warning but may not claim to issue or modify one.
- It must show the source and time of every live data claim.
- It must abstain when the data is missing, stale or outside coverage.
- It must not extrapolate point/station observations to fine-scale neighbourhood risk without a validated method.
- It must not turn a scenario into a prediction.
- It must not make medical, financial or emergency decisions on behalf of the user.
- Tool access is scoped; data reads do not automatically grant alert writes, publishing or account changes.

---

## 13. Quality and release gates

A feature is not complete merely because the UI renders.

### Data gates
- Provider documentation and terms reviewed.
- Schema and units validated.
- Timezone, issue time and valid time tested.
- Spatial coordinates and CRS tested.
- Missing/duplicate/outlier handling documented.
- Source attribution and raw/normalised lineage retained.
- Staleness and provider failure states visible.

### Scientific gates
- Baseline and evaluation protocol documented.
- No train/test leakage in temporal or spatial split.
- Metrics reported by lead time, region, season and relevant event threshold.
- Uncertainty/calibration checked for probabilistic outputs.
- Known failure cases and applicability limitations documented.
- Promotion/rollback path established.

### Product gates
- Loading, empty, stale, unavailable and error states handled.
- Data values have units, labels, legends and source metadata.
- Map interactions are usable on desktop and mobile.
- Keyboard and screen-reader accessibility verified.
- Charts remain understandable without relying only on colour.
- Visual regression and end-to-end tests cover critical journeys.

### Operational gates
- Ingestion retries and idempotency tested.
- Queue/job recovery tested.
- Secrets and permissions reviewed.
- Rate limits, cost and provider quotas monitored.
- Logs and alerts available for failures.
- Backup/restore and data retention policy defined.

---

## 14. Recommended delivery roadmap

The roadmap is phased to reduce risk, not to reduce the scope of the unified product. Each phase should extend the same platform foundation.

### Phase 0 — Repository and scientific baseline audit

- Inspect every branch, working tree, existing UI, backend, data files, model artifact and test suite in `gokul1599/climate`.
- Identify uncommitted changes and preserve them before editing.
- Confirm the actual current branch and production deployment state.
- Re-run backend tests, frontend type-check/build/tests and browser QA.
- Verify the reported ResNet checkpoint hash and reproduce its evaluation protocol if possible.
- Build an inventory of implemented, partial, mocked, broken and proposed features.
- Create architecture decision records before major migrations.

**Exit gate:** A verified current-state report and a protected baseline. No destructive rewrite before this gate.

### Phase 1 — Shared platform foundation

- Canonical provider, dataset, time, location and provenance contracts.
- Authentication/roles and saved locations.
- API adapter framework and source-health registry.
- Postgres/PostGIS/object-storage decision backed by a small performance test.
- Ingestion job framework, raw-data archive and schema validation.
- Shared 2D map, chart components, source drawer and temporal selector.

**Exit gate:** At least one real source can be ingested, validated, persisted and displayed with correct provenance end to end.

### Phase 2 — Operational weather and trustworthy forecast workspace

- Integrate selected IMD products and at least one global forecast/model source.
- Build current conditions and hourly/daily forecasts with true source valid times.
- Add multi-model comparison and data-freshness status.
- Preserve historical simulation as a separate replay/backtest mode.
- Add the first model-verification pipeline.

**Exit gate:** Users can identify what is observed, forecast, stale and uncertain without ambiguity.

### Phase 3 — Monsoon and extreme-event intelligence

- Seasonal rainfall and anomaly framework.
- Monsoon progression and official bulletin ingestion.
- District/subdivision warnings and cyclone context.
- Extreme-rainfall thresholds and event timelines.
- Trust Center initial model/source cards.

**Exit gate:** Every hazard summary links to official and/or source data; all derived estimates show method and limits.

### Phase 4 — Hydrology and agriculture intelligence

- CWC river-level/discharge adapters and station QA.
- Basin and watershed context.
- Soil and vegetation data acquisition strategy.
- Crop calendars and region/crop-stage risk logic.
- Official agromet advisory ingestion.

**Exit gate:** Crop and flood products use verified relevant observations and do not claim field-level precision from coarse data.

### Phase 5 — Earth Twin and environmental systems

- Expand the 2D map with EO, terrain, land cover, ocean/coastal and air-quality layers.
- Add event timeline playback and multi-layer compare.
- Add exposure overlays after authoritative data licensing review.
- Add nowcasting capabilities where radar/satellite access and validation are available.

**Exit gate:** Layers are interoperable, source-attributed and responsive at target scale.

### Phase 6 — Climate research and future scenarios

- ERA5/ERA5-Land research data workflows.
- CMIP6 multi-model scenario comparisons.
- Trend/anomaly and event-study tools.
- Reproducible exports and research jobs.
- Scientific methodology pages and citations.

**Exit gate:** Historical reanalysis, forecast and future projection products cannot be confused in the UI or API.

### Phase 7 — AI assistant, alerts and developer ecosystem

- Grounded assistant with typed tools and citation enforcement.
- Personalised alerts with consent, deduplication and expiry.
- Public developer API and rate-limit management.
- Webhooks, research workspace and downloadable reports.
- Assistant evaluation and security red-team suite.

**Exit gate:** AI numeric answers can be traced to data; alerts are reliable, auditable and user-controlled.

### Phase 8 — Production hardening and global expansion

- Load, security, backup/restore and failover tests.
- Forecast/data freshness SLOs based on actual provider cadence.
- Cost and quota optimisation.
- More countries and regional data adapters.
- Institutional pilots and domain-expert review.

**Exit gate:** Operational readiness measured through evidence, not a “production-ready” label alone.

---

## 15. Initial measurable success metrics

Set final numerical targets after measuring the current system and provider characteristics. Track at least:

| Area | Metric |
|---|---|
| Data reliability | Successful ingestion rate, freshness lag, missingness and schema-failure rate by provider |
| Weather service | API availability, latency and percentage of requests with valid source metadata |
| Forecast skill | RMSE/MAE, threshold CSI/POD/FAR, Brier score and reliability by lead time/region/season |
| Extreme events | Detection lead time, false alarms, missed events and event-based skill |
| AI trust | Numeric factuality, citation coverage, unsupported-answer rate and abstention quality |
| Alerts | Delivery success, duplicate rate, time-to-delivery and user opt-out rate |
| UX | Task completion, map interaction latency, accessibility defects and user-reported clarity |
| Operations | Job recovery, retry success, provider cost, compute cost and incident resolution time |
| Research | Reproducible run rate, export integrity and citation completeness |

Do not invent a target such as “99.99% accurate” or “100% reliable”. Set thresholds from user impact, available data and baseline measurements.

---

## 16. Decisions to keep open until evidence is collected

The following decisions should be made after Phase 0/1 audits and small technical experiments:

- Whether to keep the current backend structure or split a dedicated FastAPI service.
- Whether Neon is suitable for the PostGIS/geospatial workload or should serve metadata while a different spatial/analytical store handles heavy data.
- Which object-storage provider and data lifecycle policy to use.
- Which forecast providers provide the best combination of India skill, coverage, access and price.
- Whether the operational forecast synthesis should be simple model comparison first or a calibrated ensemble.
- Whether to use Google Earth Engine, direct Copernicus/NASA processing or a hybrid approach for EO.
- Which notification providers support the required geography, consent, delivery guarantees and cost.
- Which AI model providers meet latency, privacy, cost and quality needs.
- Which datasets can legally be cached, redistributed or exposed through a paid developer API.

Do not select a vendor solely because an API appears in a directory or offers a free tier.

---

## 17. Explicit non-goals and anti-patterns

- Do not turn the application into an uncurated catalogue of every public API.
- Do not build twenty independent microservices before usage justifies them.
- Do not run large raster/model workloads inside the browser or a short-lived UI request.
- Do not store raw global climate grids as ordinary relational rows.
- Do not relabel historical simulation data as live weather forecasts.
- Do not claim fine-resolution neighbourhood prediction from coarse global grids.
- Do not show probabilities without calibration and a clear event definition.
- Do not call climate projections “weather forecasts”.
- Do not call hazard exposure a predicted loss or damage estimate.
- Do not let an LLM fabricate values, sources, citations, warnings or scientific methods.
- Do not silently change units, aggregation windows, climatological baselines or data versions.
- Do not add decorative 3D to the core Forecast Studio; the product is 2D-first.
- Do not replace the existing model or frontend before auditing and preserving current working behaviour.

---

## 18. Immediate next execution plan

After this idea file, the next engineering task should be a **read-only Phase 0 repository audit** of `https://github.com/gokul1599/climate` and the local working copy. It should:

1. Inspect current branch, remote, commit history, worktree and untracked files.
2. Map the frontend, backend, data, model, scripts, deployment and test directories.
3. Identify every implemented, partial, mocked, broken and proposed feature.
4. Inspect API integrations, environment-variable names and secret handling without printing secret values.
5. Find the preserved checkpoint, calculate its hash and inspect its model config.
6. Run existing checks without modifying source files.
7. Review the current UI and confirm the requested 2D-only Forecast Studio direction.
8. Produce a gap analysis against this master blueprint.
9. Recommend a safe architecture evolution path and a sequence of small, testable changes.
10. Make no file edits, installs, commits, pushes, deployments or destructive operations during the audit unless separately authorised.

The audit must report exact evidence and distinguish verified facts from assumptions. Only after the audit should implementation tickets and technical design documents be created.

---

## 19. Reference links and verification notes

### Supplied engineering repositories

- Public APIs catalogue: https://github.com/public-apis/public-apis
- Public APIs README: https://github.com/public-apis/public-apis/blob/master/README.md
- Public APIs licence: https://github.com/public-apis/public-apis/blob/master/LICENSE
- ECC: https://github.com/affaan-m/ECC
- ECC README: https://github.com/affaan-m/ECC/blob/main/README.md
- ECC MLE workflow: https://github.com/affaan-m/ECC/tree/main/skills/mle-workflow
- ECC deep research: https://github.com/affaan-m/ECC/tree/main/skills/deep-research
- ECC agent security hardening: https://github.com/affaan-m/ECC/tree/main/skills/agent-security-hardening
- ECC React testing: https://github.com/affaan-m/ECC/tree/main/skills/react-testing

### Official data and platform documentation reviewed for this blueprint

- IMD API reference: https://api.imd.gov.in/public/api_reference.html
- IMD API management portal: https://api.imd.gov.in/public/
- ECMWF Open Data: https://www.ecmwf.int/en/forecasts/datasets/open-data
- Copernicus Climate reanalysis overview: https://climate.copernicus.eu/climate-reanalysis
- Copernicus CMIP6 projections: https://www.ecmwf.int/en/forecasts/datasets/cmip6-climate-projections
- CMIP data access: https://www.wcrp-cmip.org/cmip-data-access/
- Copernicus Data Space APIs: https://documentation.dataspace.copernicus.eu/APIs.html
- Copernicus Marine programmatic access: https://help.marine.copernicus.eu/en/articles/4794731-programmatic-access-services-to-copernicus-marine-data
- NASA POWER API: https://power.larc.nasa.gov/api/pages/
- NASA FIRMS API: https://firms.modaps.eosdis.nasa.gov/api/
- OpenAQ API docs: https://docs.openaq.org/
- SoilGrids status/API entry: https://rest.isric.org/
- National Water Data Portal — CWC river-level telemetry: https://nwdp.nwic.gov.in/dataset/river-water-level-telemetry-hourly-central-water-commission-cwc
- National Water Data Portal — CWC river-discharge telemetry: https://nwdp.nwic.gov.in/dataset/river-discharge-telemetry-hourly-central-water-commission-cwc
- Open-Meteo terms: https://open-meteo.com/en/terms
- Open-Meteo pricing/licensing: https://open-meteo.com/en/pricing
- Google Earth Engine access: https://developers.google.com/earth-engine/guides/access
- Google Earth Engine commercial transition: https://developers.google.com/earth-engine/guides/transition_to_commercial
- Vercel function duration: https://vercel.com/docs/functions/configuring-functions/duration

### Verification notes

- API availability, provider pricing, quotas, endpoint schemas, access conditions and terms change. Recheck them at implementation time and record the verification date in each adapter's documentation.
- The Public APIs catalogue is a discovery aid. Provider documentation and legal terms are authoritative for actual integration.
- The ECC repository is an engineering aid. Review its current install and platform-support instructions before enabling it in the development environment.
- This blueprint does not claim that any proposed data source has already been integrated or that any proposed capability is implemented.

---

## 20. Final product statement

**MonsoonVerse is a unified Earth-System Intelligence Platform that connects trustworthy weather and climate data, India-first monsoon expertise, verified AI forecasting, hazard and impact intelligence, agriculture and hydrology insights, a 2D climate digital twin, historical research, and a grounded Climate AI Assistant — all through one transparent, reproducible and scientifically governed system.**

The ambition is to make MonsoonVerse exceptional not by adding the largest number of features or APIs, but by making its data trustworthy, its scientific claims defensible, its models measurable, its interface understandable and its decisions traceable.
