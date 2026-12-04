# PHASE 3.1 — MONSOON METHODOLOGY REPORT

**Date:** 2026-11-28

## 1. Active & Break Monsoon Spells (`assess_active_break_spells`)
- **Old Implementation:** Used `21°N–28°N, 73°E–86°E`, `JJAS` window, and `>= +1.0 / <= -1.0`.
- **Corrected Implementation:** Uses the canonical **Rajeevan, Gadgil & Bhate (2010)** / IMD Pune Monsoon Core Zone (`18°N–28°N, 65°E–88°E`, land-only gridded daily rainfall), restricted strictly to **July–August** (`is_peak_monsoon_july_august`), with strict `Z > +1.0` (`ACTIVE`) and `Z < -1.0` (`BREAK`) for `>= 3` consecutive days.
- **Reason for Change:** June and September include onset/withdrawal transients that distort core-zone standardized anomalies; city points cannot substitute for land-only gridded fields.
- **Regression Test:** `test_active_break_methodology_and_persistence_gate` in `tests/test_phase3_monsoon_hazards.py`.

## 2. City Sample Mean vs. Gridded Area-Weighted Rainfall
- **Old Implementation:** Applied `cos(lat)` weighting to 26 city points and labeled output as `"Area-Weighted Regional Rainfall"` (`24/26` cities due to missing A&N/Ladakh).
- **Corrected Implementation:** Added `aggregate_selected_city_sample_mean()` labeled `SELECTED_CITY_SAMPLE_MEAN` (`LIVE_POINT_FORECAST`) across all `26/26` catalog cities, while reserving `aggregate_area_weighted_rainfall()` strictly for regular lat/lon grids.
- **Reason for Change:** `cos(lat)` weights are valid for regular grid-cell areas, not uneven city points.

## 3. Specific Humidity & IVT
- Verified Magnus-Tetens `es(T)`, `e = (RH/100)*es(T)`, `q = 0.62198*e/(p - 0.37802*e)` against analytical hand-calculated values (`test_selected_city_sample_mean_unweighted_and_analytical_ivt`).
- Verified trapezoidal IVT (`1/g * sqrt((∫ q u dp)^2 + (∫ q v dp)^2)`) against analytical constant-profile integral (`305.91 kg m^-1 s^-1`) and preserved `INSUFFICIENT_DATA` on surface-only inputs.
