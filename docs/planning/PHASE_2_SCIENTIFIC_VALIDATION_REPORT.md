# PHASE 2 — SCIENTIFIC VALIDATION REPORT

**Phase:** 2  
**Date:** 2026-11-28  
**Authors:** Engineering Team (MonsoonVerse)

---

## 1. Scientific Honesty Framework

Phase 2 establishes binding scientific honesty contracts that govern all operational weather data presentation. These contracts are enforced at the code level, not only by documentation.

---

## 2. Forecast Classification

### 2.1 Station Observation vs. Model-Estimated Current Conditions

Every current-conditions response carries `is_observation: bool`:

| `is_observation` | Badge displayed | UI color |
|-----------------|-----------------|---------|
| `true` | "Station Observation" | Lime green (`#C7F36B`) |
| `false` | "Model-Estimated Current Conditions" | Amber (`#F59E0B`) |

This distinction is enforced at the React component level via `data-testid="current-classification-badge"` and tested in the frontend test suite.

**Rationale:** No NOAA GFS model output should be presented as an observation. GFS output represents a 3-6 hour model forecast, not a measured station reading. Users making decisions must clearly see this distinction.

### 2.2 Multi-Model Spread

The Forecast Trust Center presents multi-model comparison charts with this explicit disclaimer:

> "Raw multi-model spread. This chart shows the range of model outputs and is NOT a calibrated probability distribution. It does not represent confidence intervals."

This disclaimer is generated server-side in `compare_compatible_forecasts()` and surfaced on every trust comparison response.

### 2.3 Provider Incompatibility Rejection

`compare_compatible_forecasts()` rejects comparisons between providers with incompatible grids, variables, or time steps. The API returns `{"status": "INCOMPATIBLE"}` with a reason string rather than producing misleading merged output.

---

## 3. Forecast Verification Gate

### 3.1 Minimum Sample Requirement

`verify_forecasts_against_observations()` enforces `MIN_REQUIRED_SAMPLES = 20` observation-forecast pairs before computing any verification metrics.

When `matched_samples < 20`, the response is:
```json
{
  "status": "INSUFFICIENT_VERIFICATION_DATA",
  "matched_samples": <actual count>,
  "min_required_samples": 20,
  "metrics": null
}
```

**Rationale:** With fewer than 20 paired samples, bias, RMSE, and correlation estimates are statistically unreliable. Presenting fabricated scores would mislead users into trusting unvalidated models.

### 3.2 When Verification Is Available

When `matched_samples >= 20`, the following metrics are computed:
- **Bias (°C / mm):** Mean forecast minus mean observed
- **RMSE:** Root mean squared error
- **Pearson correlation coefficient**

The verification badge changes from `INSUFFICIENT` (amber) to `VERIFIED` (lime) with numeric scores.

### 3.3 Verification Period

Verification compares forecast points archived in Neon (`weather_forecast_points`) against observations (`weather_observations`) for matched `(location_key, step_utc)` pairs. At Phase 2 launch, `matched_samples = 0` as no archived observations exist yet. Verification will become meaningful after several days of continuous ingest.

---

## 4. Data Provenance Chain

Each `ForecastPoint` and `ObservationPoint` carries:
- `provider`: Which system produced this value
- `quality_flag`: `MODELLED`, `OBSERVED`, or `DERIVED`
- `retrieval_utc`: When the data was fetched
- `model_cycle_utc`: Which model run this value belongs to

This provenance chain is preserved from NOMADS HTTP download through GRIB2 decode, Neon storage, and API response.

---

## 5. What Phase 2 Does NOT Claim

| Claim | Actual Status |
|-------|--------------|
| Live IMD station data | NOT available (credentials required) |
| Calibrated probability forecasts | NOT available (raw model spread only) |
| Ensemble probabilistic output | NOT available (Phase 5 target) |
| Skill scores / hindcast validation | NOT available (Phase 3 target) |
| AI-augmented forecast corrections | NOT available (Phase 4 target) |
| Downscaled local forecasts | NOT available (Phase 4 target) |

---

## 6. Scientific Limitations Noted

1. **GFS 0.25° grid:** Spatial resolution is ~28 km at equator. Sub-grid phenomena (local convection, orographic effects) are not captured.
2. **3-hourly steps:** Convective initiation timing may be off by up to 90 minutes.
3. **No bias correction:** Raw model output is not bias-corrected for Indian climatological conditions. IMD post-processing corrections are not applied.
4. **Monsoon representation:** GFS historically underestimates Bay of Bengal low-pressure system intensification. MJO phase handling is model-dependent.
5. **Lead time degradation:** Forecast skill drops significantly after Day 5 for mesoscale events in complex terrain (Western Ghats, Himalayas, Northeastern states).

These limitations will be systematically addressed in Phases 3–5 through ensemble processing, ML bias correction, and specialized Indian monsoon model integration.
