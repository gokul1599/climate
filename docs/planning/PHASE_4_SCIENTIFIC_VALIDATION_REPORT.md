# PHASE 4 — SCIENTIFIC VALIDATION REPORT

**Date:** 2026-11-29

1. **Hydrology Separation:** `river_level_m` (GTS/MSL datum), `discharge_m3_s`, `water_level_m` (reservoir), and `live_storage_bcm` are distinct models; `ReservoirRecord` rejects `pct_of_capacity` when `full_capacity_bcm` is unknown.
2. **Soil Moisture Depth & Product Separation:** ERA5-Land (`REANALYSIS_SOIL_WATER_ESTIMATE`, `TemporalClass.REANALYSIS`) and SMAP (`SATELLITE_SURFACE_RETRIEVAL`, `is_root_zone=False`, `0–5 cm`) are strictly separated and quality-filtered (`retrieval_qual_flag` in `{0, 8}`, `surface_flag` bitmasks).
3. **Crop Stage & Irrigation Honesty:** `determine_crop_stage` returns `CROP_STAGE_UNKNOWN` without `sowing_date`; `compute_irrigation_water_balance` refuses to prescribe exact irrigation volumes without soil hydraulics.
