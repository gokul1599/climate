# PHASE 4 — HYDROLOGY REPORT

**Date:** 2026-11-29

- **Registry:** 5 reference CWC river stations (`Delhi Railway Bridge` / Yamuna, `Patna Gandhighat` / Ganga, `Guwahati (Pandu)` / Brahmaputra, `Polavaram` / Godavari, `Vijayawada` / Krishna) and 5 CWC reservoirs (`Bhakra`, `Tehri`, `Hirakud`, `Nagarjuna Sagar`, `Mettur`).
- **Variable Separation:** `river_level_m` (GTS/MSL datum), `discharge_m3_s` (cumecs), `water_level_m` (reservoir), and `live_storage_bcm` (`full_capacity_bcm` required for `pct_of_capacity`) are strictly separated.
- **Non-Fabrication:** `DATA_GOV_IN_API_KEY` / `NWDP_API_KEY` are absent in `.env`; telemetry fields return `None` (`NOT_CONFIGURED`) and flood probability/inundation maps are explicitly gated (`INSUFFICIENT_DATA`).
