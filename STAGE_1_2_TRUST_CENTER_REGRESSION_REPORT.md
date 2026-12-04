# STAGE 1.2 TRUST CENTER REGRESSION REPORT

## 1. Root Cause of Blank Min / Mean / Max Cells
`GET /api/weather/trust/compare` returns `min_value`, `mean_value`, and `max_value` on each `spread` item, whereas `ForecastTrustCenterPage.tsx` previously read `sp.model_min`, `sp.model_mean`, and `sp.model_max`, causing those cells to render `" degC"` with no number.

## 2. Fix Implemented
- Updated `TrustSpreadPoint` in `dashboard/src/types/climate.ts` to support both `min_value`/`mean_value`/`max_value` and `model_min`/`model_mean`/`model_max` as nullable numbers.
- Added `formatStatWithUnit(value, unit)` in `dashboard/src/pages/ForecastTrustCenterPage.tsx`:
  - Returns `'—'` when `value` is `null`, `undefined`, or non-finite (never renders bare `" degC"`).
  - Preserves numeric `0` (`"0 degC"`).
  - Preserves all numeric values (`"22.75 degC"`).
- Overview Topbar refinement (hiding Backend / Model / Neon DB pills on Overview) was preserved.

## 3. Verification
- **Vitest Regression Test (`dashboard/src/__tests__/phase2WeatherTrust.test.tsx`):** `14 passed` (including explicit test for `min_value: 18.74`, `mean_value: 0`, `max_value: null`, `spread_range: undefined`).
- **Live Browser QA (`2d3dc391-e168-458a-8de6-40599fbc5131`):** All 15 rows in Multi-Model Forecast Comparison rendered real numeric values (`22.75 degC`, `30.54 degC`, `24 degC`, `0 degC`), with `0` blank `" degC"` cells, `0` console errors, and `0` HTTP 4xx/500s.
