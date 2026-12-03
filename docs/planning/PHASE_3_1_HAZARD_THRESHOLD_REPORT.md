# PHASE 3.1 — HAZARD THRESHOLD REPORT

**Date:** 2026-11-28

## Official IMD Threshold Corrections
1. **24-Hour Heavy Rainfall (`classify_imd_24h_rainfall`):**
   - `64.5–115.5 mm`: `HEAVY`
   - `115.6–204.4 mm`: `VERY_HEAVY`
   - `> 204.4 mm`: `EXTREMELY_HEAVY` *(corrected from `>= 204.5` to `> 204.4`)*
2. **Heatwave (`classify_imd_heatwave`):**
   - Plains `>= 40.0°C`, Coastal `>= 37.0°C`, Hills `>= 30.0°C`; departure `+4.5..+6.4°C` (`HEATWAVE`), `>= +6.5°C` (`SEVERE_HEATWAVE`); Plains absolute override `>= 45.0°C` / `>= 47.0°C`.
3. **Cold Wave & Cold Day (`classify_imd_coldwave`, `classify_imd_cold_day`):**
   - Added **Coastal Cold Wave** (`Tmin <= 15.0°C` AND departure `<= -4.5°C` / `<= -6.5°C`).
   - Added **Cold Day / Severe Cold Day** (`Tmin <= 10.0°C` plains or `<= 0.0°C` hills, AND `Tmax` departure `-4.5..-6.4°C` / `<= -6.5°C`).
   - Mapped coastal (`mumbai`, `chennai`, `kochi`, `thiruvananthapuram`, `visakhapatnam`, `panaji`, `port_blair`, `puducherry`) and hill (`shimla`, `srinagar`, `leh`, `dehradun`, `gangtok`) cities to their true IMD station categories in `monsoon_service.py`.
4. **SPI Drought (`compute_spi_gamma`):**
   - Added `a_stat <= 1e-9` degenerate-variance guard for constant precipitation series, plus `fit_quality` (`PROVISIONAL_30YR` vs `ROBUST_50YR_PLUS`), `zero_precip_probability`, and `methodology_version` (`WMO-SPI-2012-Thom1958`).
