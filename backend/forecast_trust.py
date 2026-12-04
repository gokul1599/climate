"""Forecast Trust Center comparison, spread, and observation-verification engine.

Scientific strictness guarantees:
1. Never compares forecasts of incompatible temporal classes or mismatched units.
2. Multi-model spread never masquerades as calibrated ensemble probability.
3. Verification metrics return explicit INSUFFICIENT_VERIFICATION_DATA when matched
   forecast-observation sample counts are below threshold (never fabricates rankings).
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Iterable

from backend.contracts import TemporalClass
from backend.weather_contracts import (
    ForecastPoint,
    MultiModelSpreadPoint,
    ObservationPoint,
    VerificationMetricReport,
)


def compare_compatible_forecasts(
    points: Iterable[ForecastPoint],
    *,
    location_key: str,
    variable: str,
    target_unit: str | None = None,
    allowed_models: list[str] | None = None,
) -> dict[str, object]:
    """Compare models only across compatible valid times, units, and FORECAST temporal class."""
    filtered: list[ForecastPoint] = []
    rejected: list[dict[str, str]] = []
    seen_models: set[str] = set()

    for pt in points:
        if pt.location_key != location_key or pt.variable != variable:
            continue
        if pt.temporal_class != TemporalClass.FORECAST:
            rejected.append(
                {
                    "model_id": pt.model_id,
                    "reason": f"Incompatible temporal_class {pt.temporal_class.value!r} (only 'forecast' permitted)",
                }
            )
            continue
        if target_unit and pt.unit != target_unit:
            rejected.append(
                {
                    "model_id": pt.model_id,
                    "reason": f"Incompatible unit {pt.unit!r} vs expected {target_unit!r}",
                }
            )
            continue
        if allowed_models and pt.model_id not in allowed_models:
            continue
        if pt.value is None or math.isnan(pt.value):
            continue
        filtered.append(pt)
        seen_models.add(pt.model_id)

    expected_models = sorted(set(allowed_models) if allowed_models else seen_models)
    by_valid: dict[str, dict[str, ForecastPoint]] = {}
    for pt in filtered:
        # Quantize matching window cleanly to UTC hour ISO
        v_hour = pt.valid_time_utc.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0).isoformat()
        model_bucket = by_valid.setdefault(v_hour, {})
        # Keep most recent run initialization if duplicate valid time exists for same model
        existing = model_bucket.get(pt.model_id)
        if existing is None or pt.init_time_utc > existing.init_time_utc:
            model_bucket[pt.model_id] = pt

    series: list[dict[str, object]] = []
    spread_points: list[MultiModelSpreadPoint] = []
    unit_used = target_unit or (filtered[0].unit if filtered else "unknown")

    for v_iso in sorted(by_valid.keys()):
        model_map = by_valid[v_iso]
        values_by_model = {mid: float(pt.value) for mid, pt in model_map.items() if pt.value is not None}
        init_by_model = {mid: pt.init_time_utc.isoformat() for mid, pt in model_map.items()}
        lead_by_model = {mid: pt.lead_hours for mid, pt in model_map.items()}
        missing = [m for m in expected_models if m not in values_by_model]

        series.append(
            {
                "valid_time_utc": v_iso,
                "values_by_model": values_by_model,
                "init_time_by_model": init_by_model,
                "lead_hours_by_model": lead_by_model,
                "missing_models": missing,
            }
        )

        if values_by_model:
            vals = list(values_by_model.values())
            mn, mx = min(vals), max(vals)
            mean_v = sum(vals) / len(vals)
            spread_points.append(
                MultiModelSpreadPoint(
                    valid_time_utc=datetime.fromisoformat(v_iso),
                    variable=variable,
                    unit=unit_used,
                    model_count=len(vals),
                    min_value=round(mn, 3),
                    max_value=round(mx, 3),
                    mean_value=round(mean_v, 3),
                    spread_range=round(mx - mn, 3),
                    models_present=sorted(values_by_model.keys()),
                    missing_models=missing,
                )
            )

    return {
        "location_key": location_key,
        "variable": variable,
        "unit": unit_used,
        "models_compared": expected_models,
        "series": series,
        "spread": [s.model_dump(mode="json") for s in spread_points],
        "rejected_incompatible": rejected,
        "scientific_note": (
            "Forecast comparison aligns identical valid_time_utc steps while disclosing each model's "
            "initialization cycle and resolution. Multi-model spread is deterministic disagreement only "
            "(NOT calibrated probability)."
        ),
    }


def verify_forecasts_against_observations(
    forecasts: Iterable[ForecastPoint],
    observations: Iterable[ObservationPoint],
    *,
    provider_id: str,
    model_id: str,
    location_key: str,
    variable: str,
    lead_hours: int | None = None,
    threshold_mm: float = 2.5,
    min_required_samples: int = 20,
    max_time_diff_minutes: int = 30,
) -> VerificationMetricReport:
    """Pair valid forecast points with actual station observations and verify sample adequacy."""
    fc_list = [
        f
        for f in forecasts
        if f.provider_id == provider_id
        and f.model_id == model_id
        and f.location_key == location_key
        and f.variable == variable
        and (lead_hours is None or f.lead_hours == lead_hours)
    ]
    obs_list = [
        o
        for o in observations
        if o.location_key == location_key
        and o.variable == variable
        and o.temporal_class == TemporalClass.OBSERVATION
    ]

    if not fc_list or not obs_list:
        return VerificationMetricReport(
            status="INSUFFICIENT_VERIFICATION_DATA",
            provider_id=provider_id,
            model_id=model_id,
            observation_source=obs_list[0].provider_id if obs_list else None,
            location_key=location_key,
            variable=variable,
            lead_hours=lead_hours,
            threshold_mm=threshold_mm if variable == "tp" else None,
            matched_samples=0,
            min_required_samples=min_required_samples,
            missing_data_rate=1.0 if fc_list else None,
            reason=(
                "No paired station observations available to evaluate live forecast skill "
                "(historical model rollout evaluation stays strictly isolated on /api/evaluation)."
            ),
        )

    obs_source = obs_list[0].provider_id
    pairs: list[tuple[float, float, datetime]] = []
    for fc in fc_list:
        if fc.value is None or math.isnan(fc.value):
            continue
        best_obs: ObservationPoint | None = None
        best_dt = float("inf")
        for ob in obs_list:
            if ob.value is None or math.isnan(ob.value) or ob.unit != fc.unit:
                continue
            dt_min = abs((fc.valid_time_utc - ob.observed_at_utc).total_seconds()) / 60.0
            if dt_min <= max_time_diff_minutes and dt_min < best_dt:
                best_dt = dt_min
                best_obs = ob
        if best_obs is not None and best_obs.value is not None:
            pairs.append((float(fc.value), float(best_obs.value), fc.valid_time_utc))

    missing_rate = round(1.0 - (len(pairs) / max(1, len(fc_list))), 4)
    times = sorted(p[2] for p in pairs)
    window = [times[0].isoformat(), times[-1].isoformat()] if times else []

    if len(pairs) < min_required_samples:
        return VerificationMetricReport(
            status="INSUFFICIENT_VERIFICATION_DATA",
            provider_id=provider_id,
            model_id=model_id,
            observation_source=obs_source,
            location_key=location_key,
            variable=variable,
            lead_hours=lead_hours,
            threshold_mm=threshold_mm if variable == "tp" else None,
            matched_samples=len(pairs),
            min_required_samples=min_required_samples,
            missing_data_rate=missing_rate,
            evaluation_window_utc=window,
            reason=(
                f"Only {len(pairs)} time-matched forecast-observation pairs exist "
                f"(minimum {min_required_samples} required to report scientific skill metrics)."
            ),
        )

    fc_vals = [p[0] for p in pairs]
    ob_vals = [p[1] for p in pairs]
    n = len(pairs)
    errs = [f - o for f, o, _ in pairs]
    mae = sum(abs(e) for e in errs) / n
    rmse = math.sqrt(sum(e * e for e in errs) / n)
    bias = sum(errs) / n

    mean_f = sum(fc_vals) / n
    mean_o = sum(ob_vals) / n
    num = sum((f - mean_f) * (o - mean_o) for f, o, _ in pairs)
    den = math.sqrt(sum((f - mean_f) ** 2 for f in fc_vals) * sum((o - mean_o) ** 2 for o in ob_vals))
    corr = (num / den) if den > 1e-12 else 0.0

    pod = far = csi = None
    if variable == "tp":
        hits = sum(1 for f, o, _ in pairs if f >= threshold_mm and o >= threshold_mm)
        misses = sum(1 for f, o, _ in pairs if f < threshold_mm and o >= threshold_mm)
        false_alarms = sum(1 for f, o, _ in pairs if f >= threshold_mm and o < threshold_mm)
        pod = round(hits / max(1, hits + misses), 4) if (hits + misses) > 0 else None
        far = round(false_alarms / max(1, hits + false_alarms), 4) if (hits + false_alarms) > 0 else None
        denom = hits + misses + false_alarms
        csi = round(hits / denom, 4) if denom > 0 else None

    return VerificationMetricReport(
        status="VERIFIED",
        provider_id=provider_id,
        model_id=model_id,
        observation_source=obs_source,
        location_key=location_key,
        variable=variable,
        lead_hours=lead_hours,
        threshold_mm=threshold_mm if variable == "tp" else None,
        matched_samples=n,
        min_required_samples=min_required_samples,
        missing_data_rate=missing_rate,
        evaluation_window_utc=window,
        mae=round(mae, 4),
        rmse=round(rmse, 4),
        bias=round(bias, 4),
        correlation=round(corr, 4),
        csi=csi,
        pod=pod,
        far=far,
        reason=f"Verified across {n} matched pairs against {obs_source}.",
    )
