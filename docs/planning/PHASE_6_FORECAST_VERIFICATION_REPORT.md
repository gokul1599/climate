# Phase 6 — Forecast Verification Report

## 1. Scientific & Statistical Verification Rules
[verification_engine.py](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/verification_engine.py) implements `evaluate_forecast_pairs()` with hard scientific gates:
1. **Observation-Only Ground Truth:** Raises `ValueError` if `observation_temporal_class != TemporalClass.OBSERVATION`. Reanalysis (ERA5, NASA POWER) is strictly rejected as verification ground truth.
2. **Spatial Proximity Gate:** Computes `haversine_km()` and excludes pairs where `distance_km > 50.0` (`max_distance_km=50.0`).
3. **Minimum Sample Gate (`>= 20`):** Returns `status = "INSUFFICIENT_VERIFICATION_DATA"` with `mae=None`, `rmse=None`, `bias=None`, `correlation=None`, `csi=None`, `pod=None`, `far=None` whenever `matched_samples < 20`.
4. **Metrics Computed When `matched_samples >= 20`:** Continuous MAE, RMSE, Bias, Pearson correlation; categorical rainfall CSI, POD, and FAR at `threshold_mm=15.6` (IMD Moderate/Heavy boundary).

## 2. Live Runtime Verification State
Because Neon `weather_observations` currently has `0` ground-station observation rows, `GET /api/verification/evaluate` and the Forecast Trust Center honestly report `INSUFFICIENT_VERIFICATION_DATA` (`0/20` matched samples) with zero fabricated scores.
