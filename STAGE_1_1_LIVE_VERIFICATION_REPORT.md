# STAGE 1.1 LIVE VERIFICATION REPORT

## 1. Scientific Matching Methodology (`match_instant_synop_records`)
- **Pathway:** `point_to_point` (`backend/forecast_matcher.py` + `backend/verification_pathways.py`)
- **Eligibility:** Accepts only `ObservationReportingInterval.UTC_INSTANT_SYNOP` (`noaa-awc-metar`, `TemporalClass.OBSERVATION`) matched at exact UTC top-of-hour (`YYYY-MM-DDTHH:00:00+00:00`) against instantaneous `t2m` (`degC`) forecasts.
- **Single-Cycle Independence:** Enforces 1 sample per `(location_key, valid_time_utc)` using deterministic primary cycle (`00z` for `noaa-gfs-0p25`, `12z` for `ecmwf-ifs-0p25`). Non-primary and duplicate cycles are excluded.
- **Spatial & Quality Gates:** `max_distance_km = 35.0`, `max_elevation_diff_m = 300.0`, `QualityFlag.VALID` (`"valid"`), matching variables and units (`degC`).
- **Calibration Status:** `DEFERRED` (correctly deferred until multi-week independent verification history accumulates).

## 2. Critical Bug Caught & Fixed During Live Verification
During live verification of `ecmwf-ifs-0p25`, the spatial mismatch gate rejected all 18 candidate pairs (`SPATIAL_MISMATCH`, `distance_km: 9,179–10,986 km`). Root-cause inspection of `backend/providers/ecmwf_grib_decoder.py` revealed `np.linspace(lon1, lon2, ni)` failed when ECMWF IFS encoded `lon1 = 180.0` and `lon2 = 179.75` (wrapping across 360°), collapsing all longitudes near `179.75°`. Replaced `np.linspace` with `iDirectionIncrementInDegrees` / `jDirectionIncrementInDegrees` + `[-180, 180)` normalization, cleared the 192 stale rows, and re-archived ECMWF IFS `2026-11-28 12z`. All 18 pairs subsequently passed spatial gates (`0` rejected).

## 3. Live Verification Results (`GET /api/verification/model-comparison`)
### All-India 6-Station (`location_key=all&variable=t2m&lead_hours=-1`)
| Model | Cycle | Matched Pairs | Rejected | Trust State | MAE (°C) | RMSE (°C) | Bias (°C) | Correlation | 95% Block-Bootstrap CI (MAE) |
| :--- | :--- | :---: | :---: | :--- | :---: | :---: | :---: | :---: | :---: |
| `noaa-gfs-0p25` | `00z` | **30** | 0 | `PROVISIONAL_VERIFICATION` (`VERIFIED`) | **1.3833** | **1.8141** | **-0.0147** | **0.9459** | `[0.9989, 1.7480]` |
| `ecmwf-ifs-0p25` | `12z` | **18** | 0 | `INSUFFICIENT_DATA` (`18 < 20`) | — | — | — | — | — |

### Single-City (`location_key=mumbai&variable=t2m&lead_hours=-1`)
- `noaa-gfs-0p25`: `5` matched pairs (`INSUFFICIENT_DATA`, `< 20`)
- `ecmwf-ifs-0p25`: `3` matched pairs (`INSUFFICIENT_DATA`, `< 20`)

### Daily GHCN-Daily (`location_key=bengaluru&variable=t2m_max&lead_hours=24`)
- `noaa-gfs-0p25` & `ecmwf-ifs-0p25`: `0` matched pairs (`INSUFFICIENT_DATA`; `SFLAG='2'` `SOURCE_INTERVAL_UNVERIFIED` preserved).
