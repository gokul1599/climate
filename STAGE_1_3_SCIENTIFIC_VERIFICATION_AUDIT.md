# STAGE 1.3 SCIENTIFIC VERIFICATION AUDIT

## Objective
Independently audit METAR observation semantics, `lead_hours=-1` query semantics, per-lead/per-station metrics, cluster-dependence of confidence intervals, GHCN interval rules, ECMWF sample gating, and calibration deferral.

## Audit Findings & Code Hardening
1. **Lead-Time Semantics (`lead_hours=-1`):** Confirmed `lead_hours=-1` sets `lead_hours=None` (`all_leads_pooled`); invalid leads (e.g. `lead_hours=-2`) return HTTP `422`. Added `lead_mixing_warning` and explicit `per_lead` / `per_station` breakdowns in [backend/forecast_matcher.py](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/forecast_matcher.py).
2. **METAR Temporal & Raw-Group Audit:** Verified raw METAR strings (`raw_ob`) in Neon (`VOBL 290600Z ... 25/15`, `VIDP 290600Z ... 23/12`, `VABB 290600Z ... 32/18`). Reports at `:30Z` (e.g. `VECC 290630Z`) are excluded by exact `:00Z` matching (`0`-minute tolerance) and matched only against instantaneous `t2m` (`degC`).
3. **Pair Independence & Cluster-Limited CI Audit (D5):**
   - The `30` GFS pairs span `6` stations, `5` distinct valid timestamps, `2` forecast runs, and `2` valid days (`0h: 6`, `6h: 12`, `12h: 6`, `24h: 6`).
   - Because `5` valid timestamps and `2` runs represent a small number of correlated clusters, `match_instant_synop_records()` now explicitly tags `confidence_intervals` with `reliability: "EXPLORATORY_CLUSTER_LIMITED"`, `effective_clusters`, and a `warning` that the moving-block bootstrap 95% CI (`[1.0764, 1.6966]` on MAE) is **exploratory only** and must not be treated as strong statistical significance.
4. **Per-Lead GFS Metrics:** `0h` (`6` pairs): MAE `1.19 °C`; `6h` (`12`): MAE `1.2633 °C`; `12h` (`6`): MAE `1.8267 °C`; `24h` (`6`): MAE `1.3733 °C`. Pooled MAE `1.3833 °C`, RMSE `1.8141 °C`, Bias `-0.0147 °C`, `r = 0.9459` (`PROVISIONAL_VERIFICATION`).
5. **GHCN, ECMWF & Calibration Preserved:** GHCN `SFLAG='2'` remains `SOURCE_INTERVAL_UNVERIFIED` (`0` matches); ECMWF (`18` pairs) remains `INSUFFICIENT_DATA` (`< 20`); calibration remains `DEFERRED`.

## Final Status
- **Gates G9, G10, G11:** `PASS`
