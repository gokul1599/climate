# STAGE 2 FORECAST VERIFICATION & CALIBRATION REPORT (`S2-01` & `S2-03`)

## 1. Multi-Model Alignment & Comparison (`S2-01`)
- `compare_models_at_valid_times` aligns `noaa-gfs-0p25` and `ecmwf-ifs-0p25` strictly at identical `(location_key, valid_time_utc, accumulation_hours)` using `normalize_forecast_unit` (`K -> degC`, `m -> mm`, `km/h -> m/s`, `Pa -> hPa`).
- Reports signed (`gfs_minus_ifs`) and absolute disagreement, missing-model status, optional `ecmwf-ifs-ens-0p25` context, and `MODEL_METADATA_CATALOG` strengths/limitations.
- Deterministic inter-model disagreement is explicitly labeled as NOT a calibrated probability.

## 2. Six-Population Sample Sufficiency (`S2-03`)
Per Stage 2 tracker and `backend/calibration_engine.py`, production calibration requires **`>= 30` init cycles AND `>= 120` matched pairs** per individual population (never pooling incompatible populations):
- GFS `t2m`: `6 / 30` cycles, `89 / 120` pairs → `DEFERRED`
- IFS `t2m`: `2 / 30` cycles, `48 / 120` pairs → `DEFERRED`
- ENS `t2m`: `1 / 30` cycles, `6 / 120` pairs → `DEFERRED`
- GFS `tp`: `3 / 30` cycles, `24 / 120` pairs → `DEFERRED`
- IFS `tp`: `3 / 30` cycles, `23 / 120` pairs → `DEFERRED`
- ENS `tp`: `1 / 30` cycles, `5 / 120` pairs → `DEFERRED`
*(Note: Live Neon DB re-querying is currently blocked by Neon project quota exhaustion.)*

## 3. Verification & Calibration Methodology
- Deterministic: Mean Bias, MAE, RMSE, Pearson `r`, lead-time and location breakdowns, plus cluster-aware bootstrap 95% CIs (`forecast_intelligence.py`).
- Probabilistic: Exact empirical CRPS, Brier Score, Brier Skill Score, 10-bin Reliability Diagram, Sharpness, and `M+1` Rank Histogram (`calibration_engine.py`).
- Temporal holdout: `evaluate_temporal_calibration` enforces `test_start >= train_end` (zero future leakage) and evaluates additive bias correction and empirical quantile mapping out-of-sample.
- Uncertainty separation: `decompose_forecast_uncertainty` keeps initial-condition ensemble spread, inter-model structural disagreement, observation uncertainty, calibration RMSE, and data availability separate.
