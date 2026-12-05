# STAGE 2 CLIMATE TRENDS, ANOMALIES & EXTREMES REPORT (`S2-05`)

## 1. Climate Anomalies & Baselines (`backend/climate_statistics.py`)
- `compute_anomaly_series` computes annual departures (`anomaly`), standardized `z`-scores, and empirical historical percentile ranks relative to documented baselines (`1991-2020`, `1961-1990`).
- Preserves separation between baseline reference period, analysis period, and dataset availability.

## 2. Trend Estimation & Autocorrelation-Aware Significance
- `compute_climate_trends` computes:
  - Ordinary least-squares (OLS) slope (`per_year`, `per_decade`).
  - Non-parametric **Theil-Sen median slope** with 95% confidence interval (`theil_sen_ci95_per_decade`).
  - **Mann-Kendall** `S`, `Z`, and two-sided `p`-value with tie correction.
  - **Hamed & Rao (1998)** lag-1 rank autocorrelation adjustment (`variance_inflation_factor`, `Z_adj`, `p_value_adj`).
- Explicitly notes that statistical significance describes temporal association, not physical causation.

## 3. ETCCDI Extreme Climate Indices
- `compute_etccdi_extremes` implements 10 standard indices with documented formulas, thresholds, units, and missing-data rules (missing precipitation is never treated as 0; `CDD`/`CWD` streaks break on missing dates):
  - Temperature: `TXx`, `TNn`, `SU35`, `TR20`
  - Precipitation & Dry/Wet Spells: `Rx1day`, `Rx5day`, `R10mm`, `R20mm`, `CDD`, `CWD`
