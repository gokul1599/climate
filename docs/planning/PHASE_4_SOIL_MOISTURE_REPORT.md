# PHASE 4 — SOIL MOISTURE REPORT

**Date:** 2026-11-29

- **Copernicus ERA5-Land (`reanalysis-era5-land`, CC BY 4.0):** Labeled `REANALYSIS_SOIL_WATER_ESTIMATE` (`TemporalClass.REANALYSIS`, ~9 km / `0.1°`), 4 vertical layers: `swvl1` (0–7 cm), `swvl2` (7–28 cm), `swvl3` (28–100 cm), `swvl4` (100–289 cm), units `m³/m³`.
- **NASA NSIDC SMAP (`SPL3SMP_E` v006):** Labeled `SATELLITE_SURFACE_RETRIEVAL` (`0–5 cm` L-band surface ONLY, `is_root_zone=False`, 9 km EASE-Grid 2.0). Decodes `retrieval_qual_flag` (`0`/`8` recommended) and `surface_flag` bitmasks (`static_water_fraction`, `urban_area`, `snow_or_ice`, `frozen_ground_model`, `dense_vegetation_vwc_gt_3kg_m2`, `rfi_contamination`).
- **ISRIC SoilGrids:** `rest.isric.org` marked `NOT_SUITABLE` (officially paused beta); static WebDAV GeoTIFFs documented at `https://files.isric.org/soilgrids/latest/data/` (never conflated with dynamic soil moisture).
- **Available Water Fraction & Anomalies:** `compute_available_water_fraction` requires local `field_capacity > wilting_point > 0`; `compute_soil_moisture_anomaly` requires `>= 10` compatible seasonal years.
