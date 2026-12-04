"""Phase 7.3 & 7.5 Scientific Verification Pathways & Metrics Suite.

Implements two strictly distinct verification pathways:
1. Point-to-Point Station Verification (with distance, elevation, variable, unit, QC, and temporal gates).
2. Grid-to-Grid Conservative Area-Weighted Verification (0.25° IMD -> coarser model grid).

Includes IMD rainfall event metrics (POD, FAR, CSI, Frequency Bias, ETS) and
block-bootstrap confidence intervals that respect temporal/spatial dependence.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np

from backend.contracts import QualityFlag, TemporalClass
from backend.verification_engine import haversine_km

IMD_RAINFALL_THRESHOLDS_MM = {
    "light_moderate": 7.5,
    "rather_heavy": 15.6,
    "heavy": 64.5,
}


def compute_rainfall_event_metrics(
    forecast_vals: list[float],
    observed_vals: list[float],
    threshold_mm: float = 15.6,
) -> dict[str, float | int | None]:
    """Compute POD, FAR, CSI, Frequency Bias, and Equitable Threat Score (ETS)."""
    hits = misses = false_alarms = correct_neg = 0
    for f, o in zip(forecast_vals, observed_vals):
        f_ev = f >= threshold_mm
        o_ev = o >= threshold_mm
        if f_ev and o_ev:
            hits += 1
        elif (not f_ev) and o_ev:
            misses += 1
        elif f_ev and (not o_ev):
            false_alarms += 1
        else:
            correct_neg += 1

    total = hits + misses + false_alarms + correct_neg
    pod = round(hits / (hits + misses), 4) if (hits + misses) > 0 else None
    far = round(false_alarms / (hits + false_alarms), 4) if (hits + false_alarms) > 0 else None
    csi = round(hits / (hits + misses + false_alarms), 4) if (hits + misses + false_alarms) > 0 else None
    freq_bias = round((hits + false_alarms) / (hits + misses), 4) if (hits + misses) > 0 else None

    ets: float | None = None
    if total > 0:
        hits_rand = ((hits + misses) * (hits + false_alarms)) / float(total)
        denom = hits + misses + false_alarms - hits_rand
        if denom > 0:
            ets = round((hits - hits_rand) / denom, 4)

    return {
        "threshold_mm": threshold_mm,
        "hits": hits,
        "misses": misses,
        "false_alarms": false_alarms,
        "correct_negatives": correct_neg,
        "pod": pod,
        "far": far,
        "csi": csi,
        "frequency_bias": freq_bias,
        "ets": ets,
    }


def block_bootstrap_mae_ci(
    errors: list[float],
    *,
    block_size: int = 5,
    n_resamples: int = 500,
    seed: int = 42,
) -> dict[str, Any] | None:
    """Moving-block bootstrap 95% CI for MAE respecting temporal autocorrelation."""
    n = len(errors)
    if n < 20:
        return None
    arr = np.abs(np.asarray(errors, dtype=np.float64))
    b = max(1, min(block_size, n // 2))
    n_blocks = math.ceil(n / b)
    rng = np.random.default_rng(seed)
    means = np.empty(n_resamples, dtype=np.float64)
    for i in range(n_resamples):
        starts = rng.integers(0, n - b + 1, size=n_blocks)
        sample = np.concatenate([arr[s : s + b] for s in starts])[:n]
        means[i] = float(np.mean(sample))
    return {
        "method": "moving_block_bootstrap",
        "block_size": b,
        "n_resamples": n_resamples,
        "ci_95_low": round(float(np.percentile(means, 2.5)), 4),
        "ci_95_high": round(float(np.percentile(means, 97.5)), 4),
    }


def verify_point_to_point(
    pairs: list[dict[str, Any]],
    *,
    model_id: str,
    forecast_source: str,
    observation_source: str,
    variable: str,
    lead_hours: int,
    max_distance_km: float = 35.0,
    max_elevation_diff_m: float = 300.0,
    min_required_samples: int = 20,
    threshold_mm: float = 15.6,
) -> dict[str, Any]:
    """Pathway A: Point-to-point station verification with strict spatial, elevation, unit & QC gates."""
    valid_pairs: list[dict[str, Any]] = []
    audit_records: list[dict[str, Any]] = []

    for p in pairs:
        rejection: str | None = None
        if p.get("observation_temporal_class") != TemporalClass.OBSERVATION.value:
            rejection = "NON_OBSERVATION_GROUND_TRUTH"
        elif p.get("obs_variable") != variable or p.get("fcst_variable") != variable:
            rejection = "VARIABLE_MISMATCH"
        elif p.get("obs_unit") != p.get("fcst_unit"):
            rejection = "UNIT_MISMATCH"
        elif p.get("quality_flag") not in (QualityFlag.VALID.value, "valid"):
            rejection = "QUALITY_CONTROL_FAILED"
        elif p.get("forecast_value") is None or p.get("observed_value") is None:
            rejection = "MISSING_VALUE"
        else:
            dist = p.get("distance_km")
            if dist is None and all(k in p for k in ("obs_lat", "obs_lon", "fcst_lat", "fcst_lon")):
                dist = haversine_km(p["obs_lat"], p["obs_lon"], p["fcst_lat"], p["fcst_lon"])
            dist = float(dist or 0.0)
            elev_diff = abs(float(p.get("elevation_diff_m", 0.0)))
            if dist > max_distance_km:
                rejection = "SPATIAL_MISMATCH"
            elif elev_diff > max_elevation_diff_m:
                rejection = "ELEVATION_MISMATCH"

        audit_records.append(
            {
                "station_id": p.get("station_id"),
                "valid_date": p.get("valid_date"),
                "accepted": rejection is None,
                "rejection_reason": rejection,
                "distance_km": p.get("distance_km"),
            }
        )
        if rejection is None:
            valid_pairs.append(p)

    n = len(valid_pairs)
    if n < min_required_samples:
        return {
            "status": "INSUFFICIENT_DATA",
            "matching_pathway": "point_to_point",
            "model_id": model_id,
            "forecast_source": forecast_source,
            "observation_source": observation_source,
            "variable": variable,
            "lead_hours": lead_hours,
            "matched_samples": n,
            "min_required_samples": min_required_samples,
            "rejected_count": len(pairs) - n,
            "metrics": None,
            "audit_sample": audit_records[:25],
        }

    fcst = [float(p["forecast_value"]) for p in valid_pairs]
    obs = [float(p["observed_value"]) for p in valid_pairs]
    diffs = [f - o for f, o in zip(fcst, obs)]
    mae = round(sum(abs(d) for d in diffs) / n, 4)
    rmse = round(math.sqrt(sum(d * d for d in diffs) / n), 4)
    bias = round(sum(diffs) / n, 4)
    corr = None
    if np.std(fcst) > 1e-9 and np.std(obs) > 1e-9:
        corr = round(float(np.corrcoef(fcst, obs)[0, 1]), 4)

    metrics: dict[str, Any] = {
        "mae": mae,
        "rmse": rmse,
        "bias": bias,
        "correlation": corr,
        "probabilistic_metrics": "NOT_APPLICABLE_DETERMINISTIC_FORECAST",
    }
    if variable == "tp":
        metrics["rainfall_event"] = compute_rainfall_event_metrics(fcst, obs, threshold_mm=threshold_mm)

    return {
        "status": "VERIFIED",
        "matching_pathway": "point_to_point",
        "model_id": model_id,
        "forecast_source": forecast_source,
        "observation_source": observation_source,
        "variable": variable,
        "lead_hours": lead_hours,
        "matched_samples": n,
        "min_required_samples": min_required_samples,
        "rejected_count": len(pairs) - n,
        "spatial_criteria": {"max_distance_km": max_distance_km, "max_elevation_diff_m": max_elevation_diff_m},
        "metrics": metrics,
        "confidence_intervals": block_bootstrap_mae_ci(diffs),
        "audit_sample": audit_records[:25],
    }


def remap_imd_0p25_to_target_grid(
    imd_data: np.ndarray,
    imd_lats: np.ndarray,
    imd_lons: np.ndarray,
    target_lats: np.ndarray,
    target_lons: np.ndarray,
    *,
    min_cell_coverage: float = 0.5,
) -> tuple[np.ndarray, float]:
    """Pathway B helper: Area-weighted (cos(lat)) conservative box aggregation from 0.25° IMD to target grid."""
    nt = imd_data.shape[0]
    n_tlat = len(target_lats)
    n_tlon = len(target_lons)
    dlat = abs(float(target_lats[1] - target_lats[0])) / 2.0 if n_tlat > 1 else 0.5
    dlon = abs(float(target_lons[1] - target_lons[0])) / 2.0 if n_tlon > 1 else 0.5

    out = np.full((nt, n_tlat, n_tlon), np.nan, dtype=np.float32)
    cos_weights = np.cos(np.deg2rad(imd_lats))[:, None]  # (129, 1)
    covered_cells = 0

    for i, tlat in enumerate(target_lats):
        lat_idx = np.where((imd_lats >= tlat - dlat) & (imd_lats <= tlat + dlat))[0]
        if lat_idx.size == 0:
            continue
        for j, tlon in enumerate(target_lons):
            lon_idx = np.where((imd_lons >= tlon - dlon) & (imd_lons <= tlon + dlon))[0]
            if lon_idx.size == 0:
                continue
            sub = imd_data[:, lat_idx[:, None], lon_idx[None, :]]  # (T, klat, klon)
            w_sub = cos_weights[lat_idx, :]  # (klat, 1)
            w_broad = np.broadcast_to(w_sub, sub.shape[1:])
            valid = ~np.isnan(sub)
            frac = valid.mean(axis=(1, 2))
            w_masked = np.where(valid, w_broad[None, :, :], 0.0)
            w_sum = w_masked.sum(axis=(1, 2))
            val_sum = np.where(valid, sub * w_broad[None, :, :], 0.0).sum(axis=(1, 2))
            ok = (frac >= min_cell_coverage) & (w_sum > 0)
            out[ok, i, j] = (val_sum[ok] / w_sum[ok]).astype(np.float32)
            if ok.any():
                covered_cells += 1

    coverage_pct = round((covered_cells / float(n_tlat * n_tlon)) * 100.0, 2) if n_tlat * n_tlon > 0 else 0.0
    return out, coverage_pct


def verify_grid_to_grid(
    forecast_grid: np.ndarray,
    obs_remapped_grid: np.ndarray,
    *,
    model_id: str,
    forecast_source: str,
    observation_source: str,
    lead_hours: int,
    spatial_coverage_pct: float,
    min_required_days: int = 20,
    threshold_mm: float = 15.6,
) -> dict[str, Any]:
    """Pathway B: Grid-to-grid verification using domain-mean daily time steps for statistical independence."""
    if forecast_grid.shape != obs_remapped_grid.shape:
        raise ValueError(f"Grid shape mismatch: forecast {forecast_grid.shape} vs obs {obs_remapped_grid.shape}")

    nt = forecast_grid.shape[0]
    daily_fcst_mean: list[float] = []
    daily_obs_mean: list[float] = []
    for t in range(nt):
        valid = (~np.isnan(forecast_grid[t])) & (~np.isnan(obs_remapped_grid[t]))
        if valid.any():
            daily_fcst_mean.append(float(np.mean(forecast_grid[t][valid])))
            daily_obs_mean.append(float(np.mean(obs_remapped_grid[t][valid])))

    n_days = len(daily_fcst_mean)
    if n_days < min_required_days:
        return {
            "status": "INSUFFICIENT_DATA",
            "matching_pathway": "grid_to_grid_conservative",
            "model_id": model_id,
            "forecast_source": forecast_source,
            "observation_source": observation_source,
            "lead_hours": lead_hours,
            "matched_days": n_days,
            "min_required_days": min_required_days,
            "spatial_coverage_pct": spatial_coverage_pct,
            "metrics": None,
        }

    diffs = [f - o for f, o in zip(daily_fcst_mean, daily_obs_mean)]
    mae = round(sum(abs(d) for d in diffs) / n_days, 4)
    rmse = round(math.sqrt(sum(d * d for d in diffs) / n_days), 4)
    bias = round(sum(diffs) / n_days, 4)

    # Cell-level event scores reported alongside daily domain-mean CI (never inflating daily N)
    valid_all = (~np.isnan(forecast_grid)) & (~np.isnan(obs_remapped_grid))
    ev_metrics = compute_rainfall_event_metrics(
        forecast_grid[valid_all].tolist(),
        obs_remapped_grid[valid_all].tolist(),
        threshold_mm=threshold_mm,
    )

    return {
        "status": "VERIFIED",
        "matching_pathway": "grid_to_grid_conservative",
        "model_id": model_id,
        "forecast_source": forecast_source,
        "observation_source": observation_source,
        "lead_hours": lead_hours,
        "matched_days": n_days,
        "spatial_coverage_pct": spatial_coverage_pct,
        "metrics": {
            "domain_mean_mae": mae,
            "domain_mean_rmse": rmse,
            "domain_mean_bias": bias,
            "rainfall_event": ev_metrics,
            "probabilistic_metrics": "NOT_APPLICABLE_DETERMINISTIC_FORECAST",
        },
        "confidence_intervals": block_bootstrap_mae_ci(diffs),
        "note": "Daily domain-mean resampling used so spatial grid cells are not counted as independent degrees of freedom.",
    }
