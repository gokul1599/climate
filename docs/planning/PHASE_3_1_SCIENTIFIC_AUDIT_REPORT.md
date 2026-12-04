# PHASE 3.1 — SCIENTIFIC AUDIT REPORT & TRACEABILITY MATRIX

**Date:** 2026-11-28  
**Branch:** `feature/conversational-location-explorer` (`5e3bcae`)  
**Scope:** Independent scientific audit and controlled remediation of Phase 3 (Monsoon Intelligence & Extreme Event Intelligence).

---

## 1. Key Audit Findings & Remediation Summary

| Finding | Old Implementation | Corrected Implementation | Scientific Reference |
|---|---|---|---|
| **Active/Break Domain & Season** | `21°N–28°N, 73°E–86°E`, `JJAS` window, `>= +1.0 / <= -1.0` | `18°N–28°N, 65°E–88°E` land-only grid, **July–August** peak monsoon restriction, strict `Z > +1.0` / `Z < -1.0` for `>= 3` consecutive days | Rajeevan, Gadgil & Bhate (2010); IMD Pune / IITM ERPAS |
| **City Sample vs. Gridded Rainfall** | Used `cos(lat)` weighting on 26 city forecast points; labeled `"Area-Weighted Regional Rainfall"` (`24/26` cities due to missing A&N/Ladakh in macro-region map) | Added `aggregate_selected_city_sample_mean()` labeled `SELECTED_CITY_SAMPLE_MEAN` (`LIVE_POINT_FORECAST`, `26/26` cities); `cos(lat)` reserved strictly for regular lat/lon grids | Spatial sampling & cell-area weighting principles |
| **IMD Extreme Weather Boundaries** | Missing coastal cold wave (`<= 15°C`), missing Cold Day criteria, `>= 204.5` instead of `> 204.4`, all cities evaluated as `plains` | Added coastal cold-wave (`<= 15°C`), `classify_imd_cold_day()`, exact `> 204.4 mm` boundary, and per-city IMD station categories (`coastal`, `hills`, `plains`) | IMD Press Release / Official Heatwave & Cold-Wave Criteria |
| **SPI Degenerate Variance** | `max(1e-6, ln_mean - mean_ln)` risked blowing up `alpha` on constant positive series | Explicit `a_stat <= 1e-9` guard returning `INSUFFICIENT_DATA` (`DEGENERATE_ZERO_VARIANCE`) + `fit_quality` & `zero_precip_probability` | WMO Standardized Precipitation Index User Guide (2012) |

---

## 2. Scientific Traceability Matrix

| Indicator | Formula or Method | Required Input | Actual Input | Spatial Coverage | Baseline | Verification Status |
|---|---|---|---|---|---|---|
| **Rainfall Regional Aggregation** | Unweighted city sample mean (`SELECTED_CITY_SAMPLE_MEAN`) | Regular gridded rainfall (ideal) or city point forecasts | Live NOAA GFS `0.25°` point forecasts (`26/26` Indian cities) | 26 selected Indian cities (`LIVE_POINT_FORECAST`) | N/A | **CODE IMPLEMENTED & LIVE_POINT_FORECAST** |
| **Rainfall Anomaly** | $X - N$, $\frac{X-N}{N}\times 100$, $\frac{X-N}{\sigma}$ | Observed/forecast total + `>=10 yr` verified climatology | Forecast totals only; climatology `None` | 26 cities (climatology missing) | Not ingested (`0 yrs`) | **INSUFFICIENT_DATA (Gated)** |
| **Active/Break Spells** | Rajeevan et al. (2010): $Z > +1.0$ / $Z < -1.0$ for $\ge 3$ days in July–August | Land-only gridded daily rainfall + DOY normals (`18°N–28°N, 65°E–88°E`) | None (`NOT_INGESTED`) | Central India Monsoon Core Zone | Not ingested | **INSUFFICIENT_DATA (Gated)** |
| **Specific Humidity ($q_{2\text{m}}$)** | Magnus-Tetens $e_s(T)$, $e = \text{RH}\cdot e_s$, $q = \frac{0.62198 e}{p - 0.37802 e}$ | `t2m`, `rh`, `msl` | Live NOAA GFS `0.25°` (`t2m`, `rh`, `msl`) | Selected city points (`SURFACE_PROXY`) | N/A | **CODE IMPLEMENTED & ANALYTICALLY VERIFIED** |
| **IVT** | $\frac{1}{g}\sqrt{(\int q u\,dp)^2 + (\int q v\,dp)^2}$ (`>=3` levels) | Pressure-level $q, u, v$ (`1000..300 hPa`) | Surface-only GFS (`0` pressure levels) | N/A | N/A | **INSUFFICIENT_DATA (Gated)** |
| **Extreme 24h Rainfall** | IMD 24h: `64.5–115.5`, `115.6–204.4`, `> 204.4 mm` | 24h accumulated rainfall | Live GFS rolling 24h integrated rates (`EXPERIMENTAL_RISK`) | 26 city points | N/A | **CODE IMPLEMENTED (Model Signal Only)** |
| **Heatwave** | IMD Plains/Coastal/Hills (`40/37/30°C` + `+4.5/+6.5°C` or `45/47°C`) | Observed `Tmax` + normal `Tmax` + station category | Forecast `Tmax` (`26` cities), normal `None` | 26 city points (`coastal`/`hills`/`plains`) | Not ingested | **CODE IMPLEMENTED (Departure Gated)** |
| **Cold Wave & Cold Day** | IMD Plains/Hills/Coastal (`10/0/15°C` + `-4.5/-6.5°C` or `4/2°C`) | Observed `Tmin`/`Tmax` + normal + station category | Forecast `Tmin`/`Tmax`, normal `None` | 26 city points | Not ingested | **CODE IMPLEMENTED (Departure Gated)** |
| **SPI Drought** | Thom (1958) Gamma + Abramowitz-Stegun normal transform | `>= 30 yr` monthly precipitation totals | `0` historical years | N/A | Not ingested (`0/30 yrs`) | **INSUFFICIENT_DATA (Gated)** |
| **Cyclone Tracking** | Official IMD bulletin + chronological `valid_time_utc` track | Official IMD cyclone bulletin | `IMD NOT_CONFIGURED` | North Indian Ocean | N/A | **NOT_CONFIGURED (Gated)** |
| **Hazard-Event Lifecycle** | `dedupe_key` + immutable `HazardEventUpdate` history | Official warnings & experimental signals | Live GFS signals (`EXPERIMENTAL_RISK`) | 26 cities | N/A | **CODE IMPLEMENTED & TESTED** |
