# PHASE 3 — MONSOON SCIENCE REPORT

**Date:** 2026-11-28

## 1. Implemented Methodologies & Equations
- **Onset & Withdrawal (`build_unconfigured_imd_onset_withdrawal_bulletins`):** Official IMD declarations are strictly separated from derived/model indicators. When IMD credentials are absent, explicit `NOT_CONFIGURED` / `INSUFFICIENT_DATA` records are returned; no official date is ever synthesized from rainfall thresholds.
- **Area-Weighted Rainfall Aggregation (`aggregate_area_weighted_rainfall`):**
  $$\bar{P} = \frac{\sum_i P_i \cos(\phi_i)}{\sum_i \cos(\phi_i)}$$
  Reports `valid_samples`, `expected_samples`, `missing_coverage_pct`, `spatial_aggregation_method`, and `temporal_accumulation_rule`.
- **Rainfall Anomalies (`compute_rainfall_anomaly`):** Computes absolute departure ($X - N$), percentage departure ($\frac{X - N}{N} \times 100$), and standardized anomaly ($\frac{X - N}{\sigma}$). Gated by `sample_years >= 10` and non-null verified baseline normals; returns `INSUFFICIENT_DATA` when climatology is absent.
- **Active & Break Spells (`assess_active_break_spells`):** Implements Rajeevan et al. (2010) / IMD Monsoon Core Zone (`21°N–28°N, 73°E–86°E`) standardized daily rainfall anomaly (`Z >= +1.0` for `>= 3` consecutive days = `ACTIVE`; `Z <= -1.0` for `>= 3` consecutive days = `BREAK`). Never labeled as an official IMD declaration (`is_official_imd_declaration=False`).
- **Moisture & Circulation (`compute_vapor_pressure_hpa`, `compute_specific_humidity_kg_kg`, `compute_ivt_from_pressure_levels`):**
  - Magnus-Tetens saturation vapor pressure: $e_s(T) = 6.112 \exp\left(\frac{17.67 T}{T + 243.5}\right)$
  - Specific humidity: $q = \frac{0.62198\, e}{p - (1 - 0.62198)\, e}$
  - Trapezoidal IVT: $\text{IVT} = \frac{1}{g} \sqrt{\left(\int_{p_{\text{top}}}^{p_{\text{sfc}}} q u\, dp\right)^2 + \left(\int_{p_{\text{top}}}^{p_{\text{sfc}}} q v\, dp\right)^2}$ with $g = 9.80665\text{ m s}^{-2}$, requiring `>= 3` distinct pressure levels (`INSUFFICIENT_DATA` on surface-only subsets).
