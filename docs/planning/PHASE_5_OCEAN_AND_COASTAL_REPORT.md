# PHASE 5 — OCEAN & COASTAL REPORT

**Date:** 2026-11-29

- **Copernicus Marine Service (`CMEMSOceanAdapter`):**
  - `GLOBAL_ANALYSISFORECAST_PHY_001_024` (`0.083°`, ~8 km, 50 depth levels, hourly/daily: `thetao`, `so`, `uo`/`vo`, `zos`, `mlotst`).
  - `GLOBAL_ANALYSISFORECAST_WAV_001_027` (`0.083°`, 3-hourly: `VHM0`, `VTPK`, `VMDR`, swell).
  - Regional Indian Ocean subsetting via Copernicus Marine Toolbox (`COPERNICUSMARINE_USERNAME` / `COPERNICUSMARINE_PASSWORD` required).
- **IMD Marine Warnings:** Port, coastal, sea-area, and fishermen bulletins strictly separated from model ocean conditions; returns `NOT_CONFIGURED` without fabricating warnings.
