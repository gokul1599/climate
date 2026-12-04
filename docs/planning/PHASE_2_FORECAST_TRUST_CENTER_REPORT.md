# PHASE 2 — FORECAST TRUST CENTER REPORT

**Phase:** 2  
**Date:** 2026-11-28  
**Authors:** Engineering Team (MonsoonVerse)

---

## 1. Overview

The Forecast Trust Center is MonsoonVerse's principal transparency and scientific accountability interface. It surfaces the multi-model comparison, observation-verification results, provider health, data licensing, and immutable archive runs that back every forecast claim on the platform.

This report documents its Phase 2 design decisions, scientific honesty contracts, and implementation.

---

## 2. Trust Architecture

### 2.1 Scientific Design Principles

The Trust Center implements the following principles from `MONSOONVERSE_MASTER_IDEA.md`:

> *Evidence before confidence. Display uncertainty and verification results. Never invent a confidence percentage to make a forecast look authoritative.*

| Principle | Implementation |
|-----------|---------------|
| Multi-model spread ≠ probability | Explicit `scientific_note` on every comparison response |
| Verification requires evidence | `MIN_REQUIRED_SAMPLES = 20` before any metric is computed |
| Provider transparency | Every provider shows real status (HEALTHY, DEGRADED, NOT_CONFIGURED) |
| Immutable archive | `is_archived: true` flag + DB primary key protect past runs from mutation |
| License disclosure | Provider health table shows full license string to users |

### 2.2 System Components

```
ForecastTrustCenterPage
├── Multi-Model Comparison Panel
│   ├── Provider/model selector
│   ├── LineChart (recharts) — raw model series per step
│   ├── Spread table (min, max, range per step)
│   └── scientific_note disclaimer (from server)
├── Observation Verification Panel
│   ├── INSUFFICIENT_VERIFICATION_DATA gate (< 20 pairs)
│   ├── VERIFIED metrics card (bias, RMSE, correlation)
│   └── Methodology disclosure
├── Archive Runs Table
│   ├── Immutable forecast run list from Neon
│   ├── Provider, model cycle, ingest time, point count
│   └── Archive flag indicator
└── Provider Health & Licensing Table
    ├── Status badge (HEALTHY / DEGRADED / NOT_CONFIGURED / ERROR)
    ├── Last OK time, latency
    ├── License/attribution string
    └── Error message display
```

---

## 3. Multi-Model Comparison

### 3.1 Data Model

`TrustComparisonResponse` uses a `Record<string, TrustSpreadPoint[]>` series structure where keys are model identifiers (e.g., `"noaa-gfs"`, `"ecmwf"`). This allows the UI chart to generate one `<Line>` per model automatically.

### 3.2 Incompatibility Rejection

`compare_compatible_forecasts()` in `backend/forecast_trust.py` rejects comparisons between:
- Providers with different grid resolutions
- Variables with incompatible units or definitions
- Time series that don't have overlapping valid times

Rejected providers are listed in `rejected_incompatible` with explicit reasons.

### 3.3 Spread Note (Scientific Disclaimer)

The spread note is **generated server-side** (not hardcoded in the UI) to prevent any client-side modification. The standard note is:

> *"Raw multi-model spread. This chart shows the range of model outputs and is NOT a calibrated probability distribution. It does not represent confidence intervals, ensemble spread, or uncertainty bands."*

This disclaimer is rendered in a visually prominent amber alert panel on every Trust Center comparison view.

---

## 4. Observation Verification

### 4.1 Sample Gate

**Minimum required samples: 20**

The gate is implemented in `verify_forecasts_against_observations()` in `backend/forecast_trust.py`:

```python
MIN_REQUIRED_SAMPLES = 20

if matched_samples < MIN_REQUIRED_SAMPLES:
    return VerificationReport(
        status='INSUFFICIENT_VERIFICATION_DATA',
        matched_samples=matched_samples,
        min_required_samples=MIN_REQUIRED_SAMPLES,
        metrics=None,
        reason='Fewer than 20 observation-forecast pairs available.'
    )
```

The UI renders this as an amber `data-testid="verification-status-badge"` with the sample count and requirement displayed.

### 4.2 Metrics (when sufficient)

When `matched_samples >= 20`, computed metrics include:
- **Bias** = mean(forecast) − mean(observed)
- **RMSE** = √(mean((forecast − observed)²))
- **Pearson Correlation**
- For precipitation: **CSI**, **POD**, **FAR** at configurable thresholds

### 4.3 Current Phase 2 State

At Phase 2 launch: `matched_samples = 0` (Neon has forecast_points but no archived observations). The verification panel shows `0 / 20` pairs and `INSUFFICIENT_VERIFICATION_DATA` status.

Verification metrics will become available after:
1. Station observations are ingested (requires IMD credentials or alternative source)
2. At least 20 observation-forecast time pairs accumulate in the same location

---

## 5. Archive Runs

The `weather_forecast_runs` table in Neon stores every ingested model cycle. All rows have `is_archived = true` after ingest completion.

**Current live state:** 2 runs (both NOAA GFS cycle `2026-11-28T00:00:00Z`) with 1,872 forecast points.

The archive is **append-only**: no existing run row or point is ever updated or deleted by the ingestion pipeline. This ensures the Trust Center can always display what was used for any past forecast.

---

## 6. Provider Health Table

| Provider | Status | License |
|---------|--------|---------|
| NOAA GFS 0.25° | HEALTHY | Public Domain (NOAA/US Government) |
| ECMWF Open Data | DEGRADED | CC BY 4.0 (ECMWF) |
| IMD Official | NOT_CONFIGURED | IMD Restricted — requires registration |
| Open-Meteo | DISABLED | CC BY 4.0 NonCommercial |

The health table is populated from `/api/weather/providers` which reads from `InMemoryWeatherStore.provider_health` — updated after every ingest cycle.

---

## 7. UI Component Details

**File:** `dashboard/src/pages/ForecastTrustCenterPage.tsx`

**Key UI elements:**
- `data-testid="verification-status-badge"` — amber when INSUFFICIENT, lime when VERIFIED
- Multi-model `LineChart` with one `<Line>` per model in the series dict
- Spread disclaimer panel (amber `AlertTriangle` icon, non-dismissable)
- `Archive` icon column in runs table (lime = archived, grey = pending)
- Provider health `CheckCircle2` / `AlertCircle` / `ShieldAlert` status icons

**Location sharing:** `selectedLocationKey` and `onChangeLocationKey` props are shared from `App.tsx` so changing location in Weather Intelligence automatically reflects in Trust Center and vice versa.
