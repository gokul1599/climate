# PHASE 3 — PROVIDER & DATA REPORT

**Date:** 2026-11-28

| Source / Dataset | Status | Real vs. Gated | Notes |
|---|---|---|---|
| **NOAA / NCEP GFS 0.25°** | **LIVE SOURCE VERIFIED** | Real downloaded GRIB2 India subset | Supplies 2m/10m surface forecast variables (`t2m`, `rh`, `tp`, `u10`, `v10`, `wind_speed`, `msl`, `tcc`) for 26 Indian cities in Neon/store. |
| **ECMWF Open Data 0.25°** | **DEGRADED** *(Windows host)* | Index verified; decode blocked on Windows | Requires Linux worker with `eccodes`/`cfgrib` for pressure-level $(q, u, v)$ & surface decoding. |
| **IMD Official API Portal** | **NOT_CONFIGURED** | Blocked by missing credentials + static IP | Required for official onset/withdrawal bulletins, district/subdivision rainfall, cyclone tracks, and official warnings. |
| **30-Year Rainfall Climatology** | **INSUFFICIENT_DATA** | Not yet ingested in `rainfall_climatology` | Required for percentage/standardized rainfall anomalies, active/break core-zone index, and Gamma SPI. |
| **Soil Moisture (SMAP / ERA5-Land)** | **NOT_INGESTED** | Deferred to Phase 4 | No soil moisture values are invented in Phase 3 drought monitoring. |
