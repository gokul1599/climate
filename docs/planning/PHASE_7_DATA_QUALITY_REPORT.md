# Phase 7 — Data Quality Report

## 1. Phase 6 NASA POWER Audit Fixes Applied
In [historical_ingestion.py](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/historical_ingestion.py):
- Added explicit `&time-standard=UTC` to `power.larc.nasa.gov/api/temporal/daily/point` (preventing Local Solar Time default).
- Separated `dataset_id` provenance: `power-daily-merra2` (`0.5° × 0.625°`) vs `power-daily-ceres-syn1deg` (`1.0° × 1.0°` for `ALLSKY_SFC_SW_DWN`).
- Preserved `native_value` / `native_unit` (`MJ/m2/day`) alongside converted `W/m2` (`1 MJ/m2/day = 11.574074 W/m2`).

## 2. Phase 7 Observation QC Rules
- **Missing Values:** `-999.0`, `NaN`, and `>1e10` are preserved as `NaN` / `None` (`QualityFlag.MISSING`) and **never** replaced with `0.0`.
- **Negative Rainfall & Extremes:** Negative values (`< 0.0`) fail QC (`qc_passed=False`); values `> 1000 mm/day` are counted in `extreme_count` for review.
- **GHCN Quality Flags:** Any record with a non-empty GHCN `QFLAG` is mapped to `QualityFlag.DEGRADED_PROVIDER` with `value=None` and rejected by verification.
