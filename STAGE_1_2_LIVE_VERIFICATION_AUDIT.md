# STAGE 1.2 LIVE VERIFICATION AUDIT

## A. Query Semantics (`lead_hours=-1`)
- `lead_hours=-1` sets `lead_hours=None` in `match_instant_synop_records()`, pooling all archived forecast leads (`0h`, `6h`, `12h`, `24h`).
- **Stage 1.2 Fix:** The response now explicitly labels `query_semantics: "all_leads_pooled"`, `ci_target: "mae"`, and returns separate **`per_lead`** and **`per_station`** metric breakdowns so pooled exploratory aggregates never obscure lead-dependent error growth.

## B. METAR Temporal & Raw-Group Validation
- Sample raw METAR strings verified in Neon `weather_observations`:
  - `VOBL`: `METAR VOBL 290600Z 05009KT 5000 HZ FEW012 25/15 Q1022 NOSIG` → `25.0 degC`
  - `VIDP`: `METAR VIDP 290600Z 12005KT 1800 ... 23/12 Q1023 NOSIG` → `23.0 degC`
  - `VABB`: `METAR VABB 290600Z 11007KT 2500 FU NSC 32/18 Q1016 NOSIG` → `32.0 degC`
  - `VECC`: `METAR VECC 290630Z ... 28/18` → `:30Z` report excluded by exact top-of-hour `:00Z` matching (`0`-minute tolerance), preventing temporal misalignment.
- Matched strictly against instantaneous `2m` temperature (`t2m`, `degC`), never daily GHCN `TMAX`/`TMIN`.

## C. Spatial Validation
- Nearest-grid `0.25°` matching (`max_distance_km = 35.0 km`): `VABB` (`16.72 km`), `VECC` (`12.25 km`), `VOBL` (`9.71 km`), `VIDP` (`9.23 km`), `VOMM` (`7.26 km`), `VOHS` (`6.41 km`). Grid points are explicitly labeled `nearest_grid_0p25` (not direct station forecasts).

## D. Pair Independence (30 NOAA GFS Pairs)
- `distinct_stations`: `6` (`5` matches each)
- `distinct_valid_timestamps`: `5`
- `distinct_runs`: `2` (`gfs-20261128-00z`, `gfs-20261129-00z`)
- `distinct_valid_days`: `2` (`2026-11-28`, `2026-11-29`)
- `matches_per_lead`: `0h: 6`, `6h: 12`, `12h: 6`, `24h: 6` (single primary `00z` cycle enforced; no duplicate-cycle inflation).

## E. Per-Lead & Per-Station GFS Metrics (Exploratory)
- **Pooled (30 pairs, `PROVISIONAL_VERIFICATION`):** MAE `1.3833 °C`, RMSE `1.8141 °C`, Bias `-0.0147 °C`, Pearson `r = 0.9459`, 95% moving-block-bootstrap CI on **MAE** (`block_size=5`, `500` resamples): `[0.9989, 1.7480]`.
- **Per-Lead:** `0h` (`6` pairs): MAE `1.19 °C`, RMSE `1.9132 °C`, Bias `+0.5333 °C`; `6h` (`12` pairs): MAE `1.2633 °C`, RMSE `1.566 °C`, Bias `-0.3767 °C`; `12h` (`6` pairs): MAE `1.8267 °C`, RMSE `1.9547 °C`, Bias `-0.7667 °C`; `24h` (`6` pairs): MAE `1.3733 °C`, RMSE `2.0174 °C`, Bias `+0.9133 °C`.
- **Per-Station (`5` pairs each):** `VECC` MAE `0.746 °C`, `VOBL` `0.762 °C`, `VOHS` `1.08 °C`, `VOMM` `1.168 °C`, `VABB` `1.888 °C`, `VIDP` `2.656 °C`.
- **ECMWF IFS (`12z`):** `18` matched pairs (`INSUFFICIENT_DATA`, `< 20` threshold).
- **Calibration:** `DEFERRED`.
