# STAGE 2 CMIP6 SSP SCENARIOS & PROJECTIONS REPORT (`S2-06`)

## 1. ESGF Discovery & Metadata (`backend/cmip6_engine.py`, `backend/cmip6_routes.py`)
- Supports `historical`, `ssp126`, `ssp245`, `ssp370`, `ssp585` across `tas`, `tasmax`, `tasmin`, `pr`.
- `discover_esgf_cmip6_datasets` queries official ESGF Search API nodes (`esgf-node.llnl.gov`, `esgf-data.dkrz.de`) with graceful offline fallback (`ESGF_UNREACHABLE`), preserving `institution_id`, `source_id`, `member_id`, `experiment_id`, `variable_id`, `table_id`, `grid_label`, `version`, and `source_url`.

## 2. Resource Planning & Normalization
- `plan_cmip6_acquisition` estimates regional India bounding-box (`6-38°N, 68-98°E`) subset sizes (~`10-30 MB` vs multi-GB unsubsetted global archives) before any download.
- `normalize_cmip6_value` converts `K -> degC` and `kg m-2 s-1 -> mm/day`.
- `normalize_cmip6_calendar_info` handles `360_day`, `noleap` (`365_day`), and Gregorian calendars without synthetic leap-day fabrication.

## 3. Multi-Model Projections & Limitations
- `compute_cmip6_multimodel_projections` computes multi-model mean, median, `p10`, `p90`, and `p90 - p10` inter-model spread, with optional delta-change bias adjustment and explicit caveats.
- **Current status:** Code, ESGF discovery, planner, and API/UI integration are complete; **no CMIP6 NetCDF archive has been ingested yet** (`NO_INGESTED_CMIP6_NETCDF_DATA`).
