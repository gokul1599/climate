"""Stage 2.3 / S2-06 CMIP6 SSP Scenarios, ESGF Discovery & Multi-Model Climate Projection Engine.

Scientific rules enforced:
- CMIP6 future climate projections represent multi-decadal forced climate responses + internal
  variability, NEVER deterministic day-by-day weather forecasts.
- Never extrapolate from a single GCM; always report multi-model spread (P10, Median, Mean, P90)
  and separate scenario uncertainty from inter-model uncertainty.
- Preserve full CMIP6 provenance: institution_id, source_id, member_id, experiment_id,
  variable_id, table_id, grid_label, calendar, version, and source_url.
- Require an explicit resource/storage estimate before downloading large NetCDF archives.
"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

import requests

ESGF_ENDPOINTS: tuple[str, ...] = (
    "https://esgf-node.llnl.gov/esg-search/search",
    "https://esgf-data.dkrz.de/esg-search/search",
)

CMIP6_SSP_CATALOG: dict[str, dict[str, Any]] = {
    "historical": {"label": "Historical (1850-2014)", "forcing": "Observed historical forcings"},
    "ssp126": {"label": "SSP1-2.6 (Low Emissions)", "forcing": "2.6 W/m^2 radiative forcing by 2100"},
    "ssp245": {"label": "SSP2-4.5 (Intermediate)", "forcing": "4.5 W/m^2 radiative forcing by 2100"},
    "ssp370": {"label": "SSP3-7.0 (High-Medium)", "forcing": "7.0 W/m^2 radiative forcing by 2100"},
    "ssp585": {"label": "SSP5-8.5 (High Emissions)", "forcing": "8.5 W/m^2 radiative forcing by 2100"},
}

CMIP6_VARIABLES: dict[str, dict[str, str]] = {
    "tas": {"long_name": "Near-Surface Air Temperature", "native_unit": "K", "canonical_unit": "degC"},
    "tasmax": {"long_name": "Daily Maximum Near-Surface Air Temperature", "native_unit": "K", "canonical_unit": "degC"},
    "tasmin": {"long_name": "Daily Minimum Near-Surface Air Temperature", "native_unit": "K", "canonical_unit": "degC"},
    "pr": {"long_name": "Precipitation Flux", "native_unit": "kg m-2 s-1", "canonical_unit": "mm/day"},
}

CALENDAR_DAYS_PER_YEAR: dict[str, float] = {
    "standard": 365.2425,
    "gregorian": 365.2425,
    "proleptic_gregorian": 365.2425,
    "noleap": 365.0,
    "365_day": 365.0,
    "360_day": 360.0,
}


def normalize_cmip6_value(value: float, unit: str, variable_id: str) -> tuple[float, str]:
    """Convert CMIP6 native SI units (K, kg m-2 s-1) to canonical MonsoonVerse units (degC, mm/day)."""
    u = unit.strip().lower()
    if variable_id in ("tas", "tasmax", "tasmin"):
        if u in ("k", "kelvin"):
            return round(float(value) - 273.15, 4), "degC"
        return round(float(value), 4), "degC"
    if variable_id == "pr":
        if u in ("kg m-2 s-1", "kg m**-2 s**-1", "kg/m2/s"):
            return round(float(value) * 86400.0, 4), "mm/day"
        return round(float(value), 4), "mm/day"
    return round(float(value), 4), unit


def normalize_cmip6_calendar_info(calendar: str) -> dict[str, Any]:
    """Return calendar normalization metadata for 360_day, noleap/365_day, and Gregorian calendars."""
    cal = (calendar or "proleptic_gregorian").strip().lower()
    days = CALENDAR_DAYS_PER_YEAR.get(cal, 365.2425)
    return {
        "source_calendar": cal,
        "days_per_year": days,
        "requires_annual_or_monthly_rebinning": cal in ("360_day", "noleap", "365_day"),
        "note": "Monthly/seasonal/annual aggregations align 360_day and noleap calendars without synthetic leap-day fabrication.",
    }


def discover_esgf_cmip6_datasets(
    *,
    experiments: list[str] | None = None,
    variables: list[str] | None = None,
    source_ids: list[str] | None = None,
    table_id: str = "Amon",
    limit: int = 12,
    timeout_s: float = 10.0,
) -> dict[str, Any]:
    """Query official ESGF Search API for real CMIP6 dataset metadata (zero credentials required)."""
    exps = experiments or ["historical", "ssp126", "ssp245", "ssp370", "ssp585"]
    vars_ = variables or ["tas", "pr"]
    params: dict[str, Any] = {
        "project": "CMIP6",
        "experiment_id": ",".join(exps),
        "variable_id": ",".join(vars_),
        "table_id": table_id,
        "latest": "true",
        "format": "application/solr+json",
        "limit": limit,
    }
    if source_ids:
        params["source_id"] = ",".join(source_ids)

    last_err: str | None = None
    for endpoint in ESGF_ENDPOINTS:
        try:
            resp = requests.get(endpoint, params=params, timeout=timeout_s)
            resp.raise_for_status()
            payload = resp.json()
            docs = payload.get("response", {}).get("docs", [])
            datasets: list[dict[str, Any]] = []
            for d in docs:
                datasets.append(
                    {
                        "id": d.get("id"),
                        "institution_id": (d.get("institution_id") or [None])[0] if isinstance(d.get("institution_id"), list) else d.get("institution_id"),
                        "source_id": (d.get("source_id") or [None])[0] if isinstance(d.get("source_id"), list) else d.get("source_id"),
                        "member_id": (d.get("member_id") or [None])[0] if isinstance(d.get("member_id"), list) else d.get("member_id"),
                        "experiment_id": (d.get("experiment_id") or [None])[0] if isinstance(d.get("experiment_id"), list) else d.get("experiment_id"),
                        "variable_id": (d.get("variable_id") or [None])[0] if isinstance(d.get("variable_id"), list) else d.get("variable_id"),
                        "table_id": (d.get("table_id") or [None])[0] if isinstance(d.get("table_id"), list) else d.get("table_id"),
                        "grid_label": (d.get("grid_label") or [None])[0] if isinstance(d.get("grid_label"), list) else d.get("grid_label"),
                        "version": d.get("version"),
                        "size_bytes": d.get("size"),
                        "esgf_node": d.get("data_node"),
                        "source_url": endpoint,
                    }
                )
            return {
                "status": "DISCOVERED" if datasets else "NO_MATCHES",
                "esgf_endpoint": endpoint,
                "num_found": payload.get("response", {}).get("numFound", len(datasets)),
                "datasets": datasets,
            }
        except Exception as exc:
            last_err = f"{endpoint}: {exc}"
            continue

    return {
        "status": "ESGF_UNREACHABLE",
        "error": last_err,
        "datasets": [],
        "note": "ESGF nodes were unreachable; use offline/local NetCDF subsets or retry when network access is available.",
    }


def plan_cmip6_acquisition(
    *,
    models: list[str] | None = None,
    experiments: list[str] | None = None,
    variables: list[str] | None = None,
    lat_bounds: tuple[float, float] = (6.0, 38.0),
    lon_bounds: tuple[float, float] = (68.0, 98.0),
    start_year: int = 1991,
    end_year: int = 2100,
    frequency: str = "Amon",
) -> dict[str, Any]:
    """Estimate storage and transfer budget for a regional India CMIP6 subset prior to download."""
    sel_models = models or ["MPI-ESM1-2-HR", "EC-Earth3", "GFDL-ESM4", "MRI-ESM2-0", "NorESM2-MM"]
    sel_exps = experiments or ["historical", "ssp126", "ssp245", "ssp370", "ssp585"]
    sel_vars = variables or ["tas", "tasmax", "pr"]
    years = max(1, end_year - start_year + 1)
    steps_per_year = 12 if frequency == "Amon" else 365
    # India regional subset (~32x30 deg at ~1 deg = ~960 grid points * 4 bytes float32)
    bytes_per_step_regional = 960 * 4
    est_regional_bytes_per_series = years * steps_per_year * bytes_per_step_regional
    n_series = len(sel_models) * len(sel_exps) * len(sel_vars)
    total_regional_mb = round((n_series * est_regional_bytes_per_series) / (1024 * 1024), 2)
    total_global_gb = round(total_regional_mb * 60.0 / 1024.0, 2)  # ~60x larger for global grids

    return {
        "status": "PLAN_READY",
        "models": sel_models,
        "experiments": sel_exps,
        "variables": sel_vars,
        "frequency": frequency,
        "india_bbox": {"lat": list(lat_bounds), "lon": list(lon_bounds)},
        "years": years,
        "series_count": n_series,
        "estimated_regional_subset_mb": total_regional_mb,
        "estimated_unsubsetted_global_gb": total_global_gb,
        "recommendation": "Use OPeNDAP/subsetted regional NetCDF extraction rather than downloading global archives.",
    }


def compute_cmip6_multimodel_projections(
    series_records: list[dict[str, Any]],
    *,
    variable_id: str = "tas",
    baseline_start: int = 1995,
    baseline_end: int = 2014,
    horizon_start: int = 2041,
    horizon_end: int = 2060,
    apply_delta_bias_adjustment: bool = False,
    observed_baseline_mean: float | None = None,
) -> dict[str, Any]:
    """Compute multi-model CMIP6 SSP anomalies, P10/Median/Mean/P90 spread, and optional delta adjustment.

    Each record in series_records requires: source_id, experiment_id, year, value, unit, optional calendar.
    """
    if not series_records:
        return {
            "status": "NO_INGESTED_CMIP6_NETCDF_DATA",
            "variable_id": variable_id,
            "baseline_period": f"{baseline_start}-{baseline_end}",
            "horizon_period": f"{horizon_start}-{horizon_end}",
            "scenarios": {},
            "note": "No CMIP6 NetCDF time series have been ingested yet.",
        }

    # Group by (source_id, experiment_id, year)
    grouped: dict[tuple[str, str], dict[int, list[float]]] = defaultdict(lambda: defaultdict(list))
    calendars: dict[str, str] = {}
    target_unit = CMIP6_VARIABLES.get(variable_id, {}).get("canonical_unit", "unknown")
    for r in series_records:
        if r.get("value") is None:
            continue
        sid = str(r["source_id"])
        exp = str(r["experiment_id"])
        yr = int(r["year"])
        val, u = normalize_cmip6_value(float(r["value"]), str(r.get("unit") or target_unit), variable_id)
        target_unit = u
        grouped[(sid, exp)][yr].append(val)
        if r.get("calendar"):
            calendars[sid] = str(r["calendar"])

    # Compute per-model historical baseline mean
    model_baselines: dict[str, float] = {}
    for (sid, exp), yr_map in grouped.items():
        if exp == "historical":
            bvals = [sum(vs) / len(vs) for yr, vs in yr_map.items() if baseline_start <= yr <= baseline_end and vs]
            if bvals:
                model_baselines[sid] = sum(bvals) / len(bvals)

    scenarios_out: dict[str, Any] = {}
    for exp in sorted({exp for _, exp in grouped.keys() if exp != "historical"}):
        model_anoms: dict[str, float] = {}
        model_abs: dict[str, float] = {}
        for (sid, e), yr_map in grouped.items():
            if e != exp or sid not in model_baselines:
                continue
            hvals = [sum(vs) / len(vs) for yr, vs in yr_map.items() if horizon_start <= yr <= horizon_end and vs]
            if hvals:
                h_mean = sum(hvals) / len(hvals)
                anom = h_mean - model_baselines[sid]
                model_anoms[sid] = round(anom, 4)
                if apply_delta_bias_adjustment and observed_baseline_mean is not None:
                    model_abs[sid] = round(observed_baseline_mean + anom, 4)
                else:
                    model_abs[sid] = round(h_mean, 4)

        vals = sorted(model_anoms.values())
        if not vals:
            continue
        m = len(vals)
        mean_a = sum(vals) / m
        med_a = vals[m // 2] if m % 2 == 1 else 0.5 * (vals[m // 2 - 1] + vals[m // 2])
        p10_a = vals[max(0, int(0.1 * (m - 1)))]
        p90_a = vals[min(m - 1, int(0.9 * (m - 1)))]
        scenarios_out[exp] = {
            "model_count": m,
            "models": sorted(model_anoms.keys()),
            "anomaly_mean": round(mean_a, 4),
            "anomaly_median": round(med_a, 4),
            "anomaly_p10": round(p10_a, 4),
            "anomaly_p90": round(p90_a, 4),
            "intermodel_spread_p90_minus_p10": round(p90_a - p10_a, 4),
            "per_model_anomaly": model_anoms,
            "per_model_projected_value": model_abs,
            "single_model_warning": m < 2,
        }

    return {
        "status": "COMPUTED" if scenarios_out else "INSUFFICIENT_HISTORICAL_OR_FUTURE_OVERLAP",
        "variable_id": variable_id,
        "unit": target_unit,
        "baseline_period": f"{baseline_start}-{baseline_end}",
        "horizon_period": f"{horizon_start}-{horizon_end}",
        "bias_adjustment_applied": apply_delta_bias_adjustment and observed_baseline_mean is not None,
        "bias_adjustment_caveat": "Delta-change adjustment preserves model-projected climate change signals relative to an observed baseline, but does not correct changes in daily variability or extreme tail shape.",
        "calendars": {sid: normalize_cmip6_calendar_info(cal) for sid, cal in calendars.items()},
        "scenarios": scenarios_out,
        "scientific_rule": "CMIP6 projections characterize multi-model forced climate responses and spread, never day-specific weather forecasts.",
    }
