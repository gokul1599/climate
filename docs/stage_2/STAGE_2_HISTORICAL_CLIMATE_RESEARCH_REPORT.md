# STAGE 2 HISTORICAL CLIMATE RESEARCH REPORT (`S2-04`)

## 1. Data Source Distinction
- **Open-Meteo Historical API (`open-meteo-era5` 0.25°, `open-meteo-era5-land` 0.1°):** Non-commercial `CC BY 4.0` ERA5/ERA5-Land-derived reanalysis time series. Active in the Telangana 1991–2020 pilot (`60/60` chunks, `504,068` daily rows, `16,560` monthly aggregates, `782` `WMO_1203_METHOD_CRITERIA_MET` normals).
- **Copernicus CDS (`reanalysis-era5-single-levels`, `reanalysis-era5-land`):** Gated behind `CDSAPI_KEY` (currently unconfigured).

## 2. Implemented Capabilities
- Dataset catalog (`/api/climate-research/datasets`), series queries (`/api/climate-research/open-meteo/series`), climatology normals (`/api/climate-research/climatology`), completeness audits (`/api/climate-research/completeness`), ERA5 vs ERA5-Land comparison (`/api/climate-research/compare-era5-land`), and CSV/JSON research exports (`/api/climate-research/export`).
- Reanalysis outputs are explicitly labeled `temporal_class: "reanalysis"` and never conflated with direct station ground truth.

## 3. Scope & Limitations
- Current persisted archive covers the Telangana pilot (`hyderabad`, `warangal`, etc.), not global ERA5/ERA5-Land coverage.
- Live DB queries and new backfill runs are currently blocked until Neon PostgreSQL quota and Neon S3 access are restored.
