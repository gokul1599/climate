# Phase 7 — Forecast Verification Report

## 1. Metrics Implemented
- **Continuous Deterministic:** MAE, RMSE, Mean Bias, Pearson correlation, `matched_samples`, `rejected_count`.
- **Rainfall Event (IMD Thresholds: 7.5 / 15.6 / 64.5 mm):** POD, FAR, CSI, Frequency Bias, and Equitable Threat Score (ETS).
- **Statistical Confidence:** Moving-block bootstrap 95% CI (`block_size=5`, `n_resamples=500`) respecting temporal autocorrelation.
- **Probabilistic Metrics:** Explicitly marked `NOT_APPLICABLE_DETERMINISTIC_FORECAST` (no deterministic-to-probability fabrication).

## 2. Live Runtime Verification State
- Verified `GET /api/verification/summary?location_key=bengaluru&variable=t2m_max`:
  - `persisted_observation_count`: `45` (live GHCN-Daily `IN009010100`)
  - `matched_samples`: `0` / `20` required (because `forecast_runs` stores run-level archive metadata without overlapping daily point forecast values for `2026-10-01..2026-11-18`)
  - `status`: `INSUFFICIENT_DATA` (zero fabricated metrics).
