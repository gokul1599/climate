"""Stage 2.1 Forecast Intelligence Service: Unified Contracts, Multi-Model Comparison, Verification & Research Readiness."""
from __future__ import annotations

import math
import os
import random
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from backend import db
from backend.contracts import TemporalClass
from backend.forecast_matcher import match_instant_synop_records


class UnifiedForecastRecord(BaseModel):
    """Provider-independent normalized forecast record preserving original provider metadata & provenance."""

    model_config = ConfigDict(extra="allow")

    # Model identity
    provider_id: str
    model_id: str
    model_version: str
    stream: str = "oper"
    forecast_type: str = "fc"
    resolution: str = "0.25 deg"
    init_time_utc: datetime
    issue_time_utc: datetime | None = None
    lead_hours: int
    valid_time_utc: datetime
    ensemble_member: int | None = None

    # Spatial identity
    location_key: str
    station_id: str | None = None
    lat: float
    lon: float
    grid_lat: float | None = None
    grid_lon: float | None = None
    grid_distance_km: float | None = None
    crs: str = "EPSG:4326"
    spatial_method: str = "nearest_grid_point"

    # Measurement identity
    variable: str
    source_param: str
    value: float | None = None
    unit: str
    native_value: float | None = None
    native_unit: str
    statistical_processing: str = "instantaneous"
    accumulation_hours: int | None = None
    quality_flag: str = "valid"

    # Provenance
    artifact_uri: str | None = None
    artifact_sha256: str | None = None
    retrieved_at_utc: datetime | None = None
    ingested_at_utc: datetime | None = None
    processing_version: str = "stage2.1-v1"
    decoding_version: str = "eccodes-2.45.0"
    license_id: str = "open-data"
    attribution: str = ""
    temporal_class: TemporalClass = TemporalClass.FORECAST


def _cluster_bootstrap_mae_ci(
    cluster_errors: dict[str, list[float]],
    *,
    n_resamples: int = 400,
    seed: int = 2026,
) -> dict[str, Any]:
    """Cycle/station cluster-aware bootstrap 95% CI for MAE (never assumes record-level independence)."""
    clusters = [errs for errs in cluster_errors.values() if errs]
    k = len(clusters)
    if k < 2:
        return {
            "ci_method": "cluster_bootstrap_2026",
            "independent_clusters": k,
            "ci_95_low": None,
            "ci_95_high": None,
            "sufficiency_state": "INSUFFICIENT_CLUSTERS",
        }
    rng = random.Random(seed)
    means: list[float] = []
    for _ in range(n_resamples):
        sampled = [clusters[rng.randrange(k)] for _ in range(k)]
        flat = [abs(e) for c in sampled for e in c]
        if flat:
            means.append(sum(flat) / len(flat))
    means.sort()
    lo_idx = max(0, int(0.025 * len(means)))
    hi_idx = min(len(means) - 1, int(0.975 * len(means)))
    return {
        "ci_method": "cluster_bootstrap_by_init_cycle",
        "independent_clusters": k,
        "ci_95_low": round(means[lo_idx], 4),
        "ci_95_high": round(means[hi_idx], 4),
        "sufficiency_state": "VERIFIED" if k >= 10 else "EXPLORATORY_CLUSTER_LIMITED",
    }


MODEL_METADATA_CATALOG: dict[str, dict[str, Any]] = {
    "noaa-gfs-0p25": {
        "model_name": "NOAA GFS 0.25°",
        "provider_id": "noaa-gfs",
        "resolution": "0.25 deg (~28 km)",
        "cycles_utc": ["00z", "06z", "12z", "18z"],
        "strengths": [
            "4x daily global initialization with rapid NOMADS availability",
            "Strong synoptic-scale pressure and monsoon trough placement",
        ],
        "limitations": [
            "Coarser convective parameterization over steep Western Ghats orography",
            "Deterministic single realization; does not quantify initial-condition spread",
        ],
    },
    "ecmwf-ifs-0p25": {
        "model_name": "ECMWF IFS Open Data 0.25°",
        "provider_id": "ecmwf-open-data",
        "resolution": "0.25 deg (~28 km open-data grid)",
        "cycles_utc": ["00z", "12z"],
        "strengths": [
            "High-skill 4D-Var global data assimilation and tropical boundary-layer physics",
            "Consistent 6-parameter India extraction (t2m, d2m, 10u, 10v, msl, tp)",
        ],
        "limitations": [
            "2x daily primary cycles (00z/12z) in open-data stream",
            "Deterministic single realization; requires ECMWF ENS for spread",
        ],
    },
    "ecmwf-ifs-ens-0p25": {
        "model_name": "ECMWF IFS Ensemble (enfo) 0.25°",
        "provider_id": "ecmwf-open-data",
        "resolution": "0.25 deg (50 perturbed members)",
        "cycles_utc": ["00z", "12z"],
        "strengths": [
            "Quantifies initial-condition and stochastic physics uncertainty across 50 members",
            "Supports threshold exceedance probabilities and prediction intervals",
        ],
        "limitations": [
            "Raw ensemble frequencies are uncalibrated until >=30 cycles & >=120 pairs verify reliability",
            "Large GRIB2 volume (~35 MB/slice) increases retrieval latency",
        ],
    },
}

_CANONICAL_UNITS: dict[str, str] = {
    "t2m": "degC",
    "d2m": "degC",
    "tmax": "degC",
    "tmin": "degC",
    "tp": "mm",
    "wind_speed": "m/s",
    "msl": "hPa",
}


def normalize_forecast_unit(value: float | None, unit: str | None, variable: str) -> tuple[float | None, str]:
    """Normalize forecast value into canonical MonsoonVerse units (degC, mm, m/s, hPa)."""
    target_unit = _CANONICAL_UNITS.get(variable, (unit or "unknown").strip())
    if value is None:
        return None, target_unit
    v = float(value)
    u = (unit or target_unit).strip().lower()
    if target_unit == "degC":
        if u in ("k", "kelvin"):
            return round(v - 273.15, 4), "degC"
        if u in ("f", "degf"):
            return round((v - 32.0) * 5.0 / 9.0, 4), "degC"
        return round(v, 4), "degC"
    if target_unit == "mm":
        if u in ("m", "meter", "meters"):
            return round(v * 1000.0, 4), "mm"
        if u in ("kg/m2", "kg m-2", "kg m**-2", "mm"):
            return round(v, 4), "mm"
        return round(v, 4), "mm"
    if target_unit == "m/s":
        if u in ("km/h", "kmh", "kph"):
            return round(v / 3.6, 4), "m/s"
        if u in ("kt", "kts", "knots"):
            return round(v * 0.514444, 4), "m/s"
        return round(v, 4), "m/s"
    if target_unit == "hPa":
        if u in ("pa", "pascal"):
            return round(v / 100.0, 4), "hPa"
        return round(v, 4), "hPa"
    return round(v, 4), target_unit


def compare_models_at_valid_times(
    *,
    location_key: str = "bengaluru",
    variable: str = "t2m",
    limit: int = 40,
    records: list[dict[str, Any]] | None = None,
    ensemble_summaries: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compare NOAA GFS and ECMWF IFS strictly at equivalent (location_key, valid_time_utc, variable).

    Supports both live DB queries and offline/local-archive record lists, with canonical unit
    normalization, signed & absolute disagreement, ensemble context, and model limitations.
    """
    rows: list[dict[str, Any]] = []
    ens_rows: list[dict[str, Any]] = []
    if records is not None:
        rows = [
            dict(r)
            for r in records
            if str(r.get("variable")) == variable
            and (location_key == "all" or str(r.get("location_key")) == location_key)
        ]
        ens_rows = list(ensemble_summaries or [])
    elif db.is_db_configured():
        try:
            with db._acquire_connection(apply_rls=False) as conn:
                where = ["variable = %s"]
                params: list[Any] = [variable]
                if location_key != "all":
                    where.append("location_key = %s")
                    params.append(location_key)
                rows = conn.fetch_all(
                    f"""
                    SELECT run_id, provider_id, model_id, cycle_label,
                           init_time_utc::text AS init_time_utc,
                           lead_hours,
                           valid_time_utc::text AS valid_time_utc,
                           COALESCE(accumulation_hours, 0) AS accumulation_hours,
                           temporal_aggregation, location_key, station_id,
                           grid_distance_km, spatial_method, variable, source_param,
                           value, native_value, native_unit, unit
                    FROM forecast_point_series
                    WHERE {' AND '.join(where)}
                    ORDER BY valid_time_utc DESC, init_time_utc DESC
                    LIMIT 1500
                    """,
                    tuple(params),
                )
        except Exception:
            rows = []

    ens_by_slot: dict[tuple[str, str], dict[str, Any]] = {}
    for er in ens_rows:
        ekey = (str(er.get("location_key")), str(er.get("valid_time_utc")))
        ens_by_slot[ekey] = er

    # Group by (location_key, valid_time_utc, accumulation_hours); keep latest init per model
    grouped: dict[tuple[str, str, int], dict[str, dict[str, Any]]] = defaultdict(dict)
    for r in rows:
        key = (str(r["location_key"]), str(r["valid_time_utc"]), int(r.get("accumulation_hours") or 0))
        mid = str(r["model_id"])
        existing = grouped[key].get(mid)
        if existing is None or str(r["init_time_utc"]) > str(existing["init_time_utc"]):
            norm_val, norm_unit = normalize_forecast_unit(r.get("value"), r.get("unit"), variable)
            rec_copy = dict(r)
            rec_copy["value"] = norm_val
            rec_copy["unit"] = norm_unit
            grouped[key][mid] = rec_copy

    expected_models = ["noaa-gfs-0p25", "ecmwf-ifs-0p25"]
    comparisons: list[dict[str, Any]] = []
    for (loc, vtime, acc), model_map in sorted(grouped.items(), key=lambda x: x[0][1], reverse=True)[:limit]:
        gfs = model_map.get("noaa-gfs-0p25")
        ifs = model_map.get("ecmwf-ifs-0p25")
        missing = [m for m in expected_models if m not in model_map]
        disagreement_abs = None
        disagreement_signed = None
        if gfs and ifs and gfs.get("value") is not None and ifs.get("value") is not None:
            diff = float(gfs["value"]) - float(ifs["value"])
            disagreement_signed = round(diff, 4)
            disagreement_abs = round(abs(diff), 4)
        ens_ctx = ens_by_slot.get((loc, vtime))
        comparisons.append(
            {
                "location_key": loc,
                "valid_time_utc": vtime,
                "variable": variable,
                "accumulation_hours": acc,
                "unit": (gfs or ifs or {}).get("unit", _CANONICAL_UNITS.get(variable, "unknown")),
                "models": {
                    m: {
                        "provider_id": rec.get("provider_id"),
                        "run_id": rec.get("run_id"),
                        "cycle_label": rec.get("cycle_label"),
                        "init_time_utc": rec.get("init_time_utc"),
                        "lead_hours": rec.get("lead_hours"),
                        "value": rec.get("value"),
                        "unit": rec.get("unit"),
                        "grid_distance_km": rec.get("grid_distance_km"),
                        "spatial_method": rec.get("spatial_method", "nearest_grid_point"),
                    }
                    for m, rec in model_map.items()
                },
                "ensemble_context": (
                    {
                        "model_id": "ecmwf-ifs-ens-0p25",
                        "median": ens_ctx.get("p50", ens_ctx.get("median")),
                        "p10": ens_ctx.get("p10"),
                        "p90": ens_ctx.get("p90"),
                        "spread": ens_ctx.get("spread"),
                        "member_count_valid": ens_ctx.get("member_count_valid"),
                    }
                    if ens_ctx
                    else None
                ),
                "disagreement_abs": disagreement_abs,
                "disagreement_signed_gfs_minus_ifs": disagreement_signed,
                "missing_models": missing,
                "compatible_comparison": len(missing) == 0,
                "alignment_method": "exact_valid_time_location_accumulation_match",
                "note": (
                    "Deterministic inter-model disagreement is NOT a calibrated probability."
                    if len(missing) == 0
                    else f"Partial coverage: missing {', '.join(missing)}"
                ),
            }
        )

    matched_count = sum(1 for c in comparisons if c["compatible_comparison"])
    mean_disagreement = (
        round(
            sum(c["disagreement_abs"] for c in comparisons if c["disagreement_abs"] is not None) / matched_count,
            4,
        )
        if matched_count > 0
        else None
    )

    return {
        "status": "AVAILABLE" if comparisons else "NO_FORECAST_DATA",
        "location_key": location_key,
        "variable": variable,
        "canonical_unit": _CANONICAL_UNITS.get(variable, "unknown"),
        "expected_models": expected_models,
        "model_metadata": MODEL_METADATA_CATALOG,
        "total_valid_slots": len(comparisons),
        "compatible_pair_slots": matched_count,
        "mean_intermodel_disagreement": mean_disagreement,
        "comparisons": comparisons,
    }


def compute_extended_verification_summary(
    *,
    location_key: str = "all",
    variable: str = "t2m",
) -> dict[str, Any]:
    """Compute Stage 2.1 deterministic verification across GFS and IFS with cluster CIs & calibration readiness."""
    fcst_rows: list[dict[str, Any]] = []
    obs_rows: list[dict[str, Any]] = []

    if db.is_db_configured():
        try:
            with db._acquire_connection(apply_rls=False) as conn:
                fc_where = ["variable = %s"]
                fc_params: list[Any] = [variable]
                ob_where = ["variable = %s"]
                ob_params: list[Any] = [variable]
                if location_key != "all":
                    fc_where.append("location_key = %s")
                    fc_params.append(location_key)
                    ob_where.append("location_key = %s")
                    ob_params.append(location_key)

                fcst_rows = conn.fetch_all(
                    f"""
                    SELECT provider_id, model_id, cycle_label, init_time_utc::text AS init_time_utc,
                           lead_hours, valid_time_utc::text AS valid_time_utc, accumulation_hours,
                           location_key, station_id, grid_distance_km, variable, value, unit
                    FROM forecast_point_series
                    WHERE {' AND '.join(fc_where)}
                    ORDER BY valid_time_utc DESC LIMIT 3000
                    """,
                    tuple(fc_params),
                )
                obs_rows = conn.fetch_all(
                    f"""
                    SELECT location_key, station_id, observed_at_utc::date::text AS valid_date,
                           observed_at_utc::text AS observed_at_utc, variable, value, unit,
                           quality_flag, temporal_class, reporting_interval, maturity_status
                    FROM weather_observations
                    WHERE {' AND '.join(ob_where)}
                    ORDER BY observed_at_utc DESC LIMIT 3000
                    """,
                    tuple(ob_params),
                )
        except Exception:
            pass

    models_out: list[dict[str, Any]] = []
    for mid, primary_cycle in (("noaa-gfs-0p25", "00z"), ("ecmwf-ifs-0p25", "12z")):
        res = match_instant_synop_records(
            fcst_rows,
            obs_rows,
            model_id=mid,
            variable=variable,
            lead_hours=None,
            primary_cycle=primary_cycle,
        )
        matched_pairs = res.get("matched_pairs", [])
        cluster_errors: dict[str, list[float]] = defaultdict(list)
        by_region: dict[str, list[float]] = defaultdict(list)
        for p in matched_pairs:
            err = float(p["forecast_value"]) - float(p["observed_value"])
            cluster_errors[str(p.get("init_time_utc", "unknown"))].append(err)
            by_region[str(p.get("location_key", "unknown"))].append(err)

        ci = _cluster_bootstrap_mae_ci(cluster_errors)
        region_breakdown = {
            reg: {
                "pairs": len(errs),
                "mae": round(sum(abs(e) for e in errs) / len(errs), 3),
                "rmse": round(math.sqrt(sum(e * e for e in errs) / len(errs)), 3),
                "mean_bias": round(sum(errs) / len(errs), 3),
            }
            for reg, errs in sorted(by_region.items())
        }
        all_errs = [e for errs in cluster_errors.values() for e in errs]
        n_errs = len(all_errs)
        n_cycles = len(cluster_errors)
        overall_mae = round(sum(abs(e) for e in all_errs) / n_errs, 3) if n_errs > 0 else None
        overall_rmse = round(math.sqrt(sum(e * e for e in all_errs) / n_errs), 3) if n_errs > 0 else None
        overall_bias = round(sum(all_errs) / n_errs, 3) if n_errs > 0 else None
        if n_errs < 20:
            model_status = "INSUFFICIENT_SAMPLES"
        elif n_errs < 120 or n_cycles < 30:
            model_status = "EXPLORATORY"
        else:
            model_status = "VERIFIED"

        models_out.append(
            {
                "model_id": mid,
                "status": model_status,
                "matched_samples": res.get("matched_samples", 0),
                "init_cycles": n_cycles,
                "stations": len(by_region),
                "mae": res.get("mae") if res.get("mae") is not None else overall_mae,
                "rmse": res.get("rmse") if res.get("rmse") is not None else overall_rmse,
                "mean_bias": res.get("bias") if res.get("bias") is not None else overall_bias,
                "correlation": res.get("correlation"),
                "confidence_interval_mae": ci,
                "by_lead": res.get("per_lead", {}),
                "by_region": region_breakdown,
                "excluded_counts": res.get("excluded_counts", {}),
                "scientific_note": res.get("scientific_note"),
            }
        )

    calibration = assess_calibration_readiness(models_out)
    return {
        "location_key": location_key,
        "variable": variable,
        "observation_filter": "UTC_INSTANT_SYNOP (quality-accepted)",
        "models": models_out,
        "calibration_readiness": calibration,
    }


def assess_calibration_readiness(models_summary: list[dict[str, Any]]) -> dict[str, Any]:
    """Assess whether sample size and independent cycle count justify statistical post-processing."""
    min_cycles_required = 30
    min_pairs_required = 120
    per_model: list[dict[str, Any]] = []
    for m in models_summary:
        pairs = int(m.get("matched_samples") or 0)
        cycles = int(m.get("init_cycles") or 0)
        ready = pairs >= min_pairs_required and cycles >= min_cycles_required
        missing = []
        if cycles < min_cycles_required:
            missing.append(f"need {min_cycles_required - cycles} more independent init cycles (have {cycles})")
        if pairs < min_pairs_required:
            missing.append(f"need {min_pairs_required - pairs} more matched pairs (have {pairs})")
        per_model.append(
            {
                "model_id": m.get("model_id"),
                "calibration_status": "READY_FOR_SPLIT_EVALUATION" if ready else "DEFERRED",
                "matched_pairs": pairs,
                "init_cycles": cycles,
                "min_pairs_required": min_pairs_required,
                "min_cycles_required": min_cycles_required,
                "missing_requirements": missing,
                "leakage_guard": "Temporal holdout split required before promoting any calibrated product.",
            }
        )
    overall = "READY" if all(p["calibration_status"] != "DEFERRED" for p in per_model) and per_model else "DEFERRED"
    return {
        "overall_status": overall,
        "models": per_model,
        "local_resnet_v4_benchmark": {
            "checkpoint": "artifacts/local_resnet_v4/model.pt",
            "status": "FROZEN_PRESERVED",
            "note": "Evaluated separately on historical India grids; never modified or treated as live NWP.",
        },
    }


def get_research_readiness_metadata() -> dict[str, Any]:
    """Return Stage 2.2 (ERA5 / ERA5-Land) and Stage 2.3 (CMIP6) compatibility & credential readiness metadata."""
    cds_configured = bool(
        os.environ.get("CDSAPI_KEY")
        or os.environ.get("CDSAPI_URL")
        or os.path.exists(os.path.expanduser("~/.cdsapirc"))
    )
    return {
        "stage_2_2_era5": {
            "status": "CREDENTIALS_MISSING" if not cds_configured else "CONFIGURED_NOT_INGESTED",
            "cds_configured": cds_configured,
            "temporal_class": TemporalClass.REANALYSIS.value,
            "datasets": [
                {
                    "dataset_id": "reanalysis-era5-single-levels",
                    "name": "ERA5 hourly data on single levels",
                    "resolution": "0.25 deg",
                    "docs": "https://confluence.ecmwf.int/pages/viewpage.action?pageId=216495524",
                },
                {
                    "dataset_id": "reanalysis-era5-land",
                    "name": "ERA5-Land hourly data from 1950 to present",
                    "resolution": "0.1 deg",
                    "docs": "https://confluence.ecmwf.int/pages/viewpage.action?pageId=627854121",
                },
            ],
            "owner_action_if_missing": (
                "Configure CDSAPI_URL and CDSAPI_KEY (or ~/.cdsapirc) after accepting Copernicus CDS terms before Stage 2.2."
                if not cds_configured
                else None
            ),
            "scientific_rule": "Reanalysis is classified as TemporalClass.REANALYSIS and never substitutes for ground station observations.",
        },
        "stage_2_3_cmip6": {
            "status": "METADATA_DESIGN_READY_NOT_INGESTED",
            "temporal_class": TemporalClass.PROJECTION.value,
            "docs": "https://www.wcrp-cmip.org/cmip-data-access/",
            "planned_scenarios": ["ssp126", "ssp245", "ssp585"],
            "planned_variables": ["tas", "tasmax", "pr"],
            "planned_periods": ["2041-2060", "2081-2100"],
            "required_metadata_fields": [
                "institution_id",
                "source_id",
                "experiment_id",
                "member_id",
                "variable_id",
                "grid_label",
                "calendar",
                "units",
                "frequency",
                "version",
                "doi",
                "license",
            ],
            "scientific_rule": "CMIP6 future climate projections must never be presented as specific-day weather forecasts.",
        },
    }
