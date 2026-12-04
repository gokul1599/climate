# STAGE 1.5 SCIENTIFIC REGRESSION REPORT (FINAL EXECUTION)

All Stage 1 scientific safeguards remain intact and verified:
- `lead_hours=-1` explicitly reports `query_semantics: "all_leads_pooled"`, `lead_mixing_warning`, `per_lead`, and `per_station` breakdowns; invalid leads return HTTP `422`.
- METAR `t2m` (`UTC_INSTANT_SYNOP`) matched strictly at `:00Z` (`0`-minute tolerance); `:30Z` excluded.
- GFS `30` pairs (`PROVISIONAL_VERIFICATION`): MAE `1.3833 °C`, RMSE `1.8141 °C`, Bias `-0.0147 °C`, `r = 0.9459`; 95% MAE CI (`[1.0764, 1.6966]`) explicitly tagged `EXPLORATORY_CLUSTER_LIMITED`.
- GHCN `SFLAG='2'` remains `SOURCE_INTERVAL_UNVERIFIED` (`0` matches).
- ECMWF IFS (`18` pairs) remains `INSUFFICIENT_DATA` (`< 20` threshold).
- Calibration remains `DEFERRED`; reanalysis is never treated as ground truth.
