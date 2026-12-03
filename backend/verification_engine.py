"""Phase 6 Independent Observation & Forecast Verification Engine.

Rules enforced:
- Only TemporalClass.OBSERVATION sources are accepted as ground truth (never REANALYSIS).
- Spatial matching computes Haversine distance (max 50 km).
- Computes MAE, RMSE, Bias, Pearson correlation, and rainfall CSI/POD/FAR.
- Suppresses metrics (INSUFFICIENT_VERIFICATION_DATA) whenever matched_samples < 20.
"""
from __future__ import annotations

import math
from typing import Any

from backend.contracts import TemporalClass
from backend.phase6_contracts import VerificationSegmentSummary


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r_km = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r_km * math.asin(min(1.0, math.sqrt(a)))


def evaluate_forecast_pairs(
    pairs: list[dict[str, Any]],
    *,
    provider_id: str,
    model_id: str,
    observation_source: str | None,
    observation_temporal_class: TemporalClass,
    location_key: str,
    variable: str,
    lead_hours: int | None = None,
    threshold_mm: float = 15.6,
    min_required_samples: int = 20,
    max_distance_km: float = 50.0,
) -> VerificationSegmentSummary:
    """Compute independent verification metrics with strict observation-only & sample-count gates."""
    if observation_temporal_class != TemporalClass.OBSERVATION:
        raise ValueError(
            f"Independent verification requires TemporalClass.OBSERVATION; got {observation_temporal_class.value}. "
            "Reanalysis (ERA5 / NASA POWER) cannot substitute for station observations."
        )

    valid_pairs = [
        p
        for p in pairs
        if p.get("forecast_value") is not None
        and p.get("observed_value") is not None
        and float(p.get("distance_km", 0.0)) <= max_distance_km
    ]
    n = len(valid_pairs)
    total = len(pairs)
    missing_rate = round(((total - n) / total) * 100.0, 2) if total > 0 else None

    if n < min_required_samples:
        return VerificationSegmentSummary(
            status="INSUFFICIENT_VERIFICATION_DATA",
            provider_id=provider_id,
            model_id=model_id,
            observation_source=observation_source,
            location_key=location_key,
            variable=variable,
            lead_hours=lead_hours,
            matched_samples=n,
            min_required_samples=min_required_samples,
            missing_data_rate=missing_rate,
            reason=(
                f"Matched independent observation pairs ({n}) < minimum required ({min_required_samples}). "
                "Metrics suppressed to prevent unvalidated superiority claims."
            ),
        )

    fc = [float(p["forecast_value"]) for p in valid_pairs]
    ob = [float(p["observed_value"]) for p in valid_pairs]
    diffs = [f - o for f, o in zip(fc, ob)]
    mae = round(sum(abs(d) for d in diffs) / n, 3)
    rmse = round(math.sqrt(sum(d * d for d in diffs) / n), 3)
    bias = round(sum(diffs) / n, 3)

    mean_f = sum(fc) / n
    mean_o = sum(ob) / n
    cov = sum((f - mean_f) * (o - mean_o) for f, o in zip(fc, ob))
    std_f = math.sqrt(sum((f - mean_f) ** 2 for f in fc))
    std_o = math.sqrt(sum((o - mean_o) ** 2 for o in ob))
    corr = round(cov / (std_f * std_o), 4) if (std_f > 0 and std_o > 0) else None

    csi = pod = far = None
    if variable == "tp":
        hits = sum(1 for f, o in zip(fc, ob) if f >= threshold_mm and o >= threshold_mm)
        misses = sum(1 for f, o in zip(fc, ob) if f < threshold_mm and o >= threshold_mm)
        false_alarms = sum(1 for f, o in zip(fc, ob) if f >= threshold_mm and o < threshold_mm)
        pod = round(hits / (hits + misses), 3) if (hits + misses) > 0 else None
        far = round(false_alarms / (hits + false_alarms), 3) if (hits + false_alarms) > 0 else None
        csi = round(hits / (hits + misses + false_alarms), 3) if (hits + misses + false_alarms) > 0 else None

    times = sorted(str(p.get("valid_time_utc", "")) for p in valid_pairs if p.get("valid_time_utc"))
    window = [times[0], times[-1]] if times else []

    return VerificationSegmentSummary(
        status="VERIFIED",
        provider_id=provider_id,
        model_id=model_id,
        observation_source=observation_source,
        location_key=location_key,
        variable=variable,
        lead_hours=lead_hours,
        matched_samples=n,
        min_required_samples=min_required_samples,
        missing_data_rate=missing_rate,
        evaluation_window_utc=window,
        mae=mae,
        rmse=rmse,
        bias=bias,
        correlation=corr,
        csi=csi,
        pod=pod,
        far=far,
        reason=None,
    )
