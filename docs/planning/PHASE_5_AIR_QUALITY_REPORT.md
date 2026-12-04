# PHASE 5 — AIR QUALITY REPORT

**Date:** 2026-11-29

- **Sources Separated:** CPCB National AQI (`cpcb-india`, primary Indian authority) vs. OpenAQ v3 (`openaq-v3`, supplementary, 60 req/min & 2,000 req/hr, `X-API-Key` server-side).
- **Official Indian CPCB AQI (`compute_cpcb_aqi`):**
  - Implements exact 8-pollutant breakpoints (`PM2.5`, `PM10`, `NO2`, `SO2`, `NH3`, `CO`, `O3`), piecewise linear sub-index formula, and `max(sub_indices)`.
  - Enforces `>= 3` valid pollutants, mandatory `PM2.5` or `PM10`, and `>= 16/24h` completeness (`6/8h` for CO/O3). Labeled `MONSOONVERSE_CALCULATED_CPCB_METHOD`; never substitutes US AQI.
  - Flags extreme sensor spikes (`is_outlier_flagged`) without silently altering raw source readings.
