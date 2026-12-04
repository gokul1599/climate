# Phase 7 — Spatiotemporal Matching Methodology

## 1. Pathway A: Point-to-Point Station Verification (`verify_point_to_point`)
- Matches genuine `TemporalClass.OBSERVATION` station records against forecast values.
- **Hard Gates:** Rejects `NON_OBSERVATION_GROUND_TRUTH`, `VARIABLE_MISMATCH` (e.g., `t2m_max` vs `t2m`), `UNIT_MISMATCH`, `QUALITY_CONTROL_FAILED`, `SPATIAL_MISMATCH` (`max_distance_km=35.0`), and `ELEVATION_MISMATCH` (`max_elevation_diff_m=300.0`).
- Retains pair-level audit records (`station_id`, `valid_date`, `accepted`, `rejection_reason`, `distance_km`).

## 2. Pathway B: Grid-to-Grid Conservative Aggregation (`remap_imd_0p25_to_target_grid`)
- Remaps 0.25° × 0.25° IMD rainfall onto coarser model grids via cosine-latitude (`cos(lat)`) area-weighted cell-box averaging, requiring `>= 50%` valid sub-cell coverage.
- Never uses nearest-city distance matching for gridded fields and never treats individual 0.25° cells as independent physical rain gauges.
- `verify_grid_to_grid()` aggregates to daily domain-mean series before computing moving-block bootstrap confidence intervals.
