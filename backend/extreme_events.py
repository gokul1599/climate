"""Phase 3 Extreme Event Intelligence & Unified Hazard Engine.

Implements:
- Official IMD heavy rainfall (24h), heatwave, and cold-wave criteria
- Strict separation of OFFICIAL_SOURCE vs EXPERIMENTAL_RISK (model-derived)
- Standardized Precipitation Index (SPI) with Gamma-normal transform & >=30yr gate
- Cyclone track chronological ordering & official-only authority
- Unified HazardEvent lifecycle & immutable update history (no duplicate or deleted history)
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any

from backend.contracts import INDIA_DOMAIN_BOUNDS, ProvenanceMeta, QualityFlag, TemporalClass
from backend.monsoon_contracts import (
    CycloneEventRecord,
    CycloneTrackPoint,
    EventLifecycleState,
    HazardCategory,
    HazardEventRecord,
    HazardEventUpdate,
    ScientificClassification,
)


def _hazard_provenance(
    *,
    provider_id: str,
    dataset_id: str,
    variable: str,
    units: str,
    temporal_class: TemporalClass,
    quality_flags: list[QualityFlag] | None = None,
    limitations: str | None = None,
    reference_time_utc: datetime | None = None,
) -> ProvenanceMeta:
    now_utc = datetime.now(timezone.utc)
    return ProvenanceMeta(
        schema_version="1.0",
        provider_id=provider_id,
        dataset_id=dataset_id,
        variable=variable,
        units=units,
        geographic_coverage=INDIA_DOMAIN_BOUNDS,
        spatial_resolution="0.25 deg",
        temporal_resolution="24h",
        temporal_class=temporal_class,
        reference_time_utc=reference_time_utc or now_utc,
        ingested_at_utc=now_utc,
        processing_version="phase3-hazards-1.0",
        quality_flags=quality_flags or [QualityFlag.VALID],
        license_id="US-Gov-Public-Domain" if "noaa" in provider_id else "IMD-Portal-Terms",
        attribution=provider_id,
        limitations=limitations,
    )


def classify_imd_24h_rainfall(rain_24h_mm: float) -> str:
    """Official IMD 24-hour accumulated rainfall intensity categories (mm/24h).

    Heavy: 64.5–115.5 mm | Very Heavy: 115.6–204.4 mm | Extremely Heavy: > 204.4 mm.
    """
    val = float(rain_24h_mm)
    if val > 204.4:
        return "EXTREMELY_HEAVY"
    if val >= 115.6:
        return "VERY_HEAVY"
    if val >= 64.5:
        return "HEAVY"
    if val >= 15.6:
        return "MODERATE"
    if val > 0.0:
        return "LIGHT"
    return "DRY"


def classify_imd_heatwave(
    tmax_c: float,
    normal_tmax_c: float | None,
    terrain_type: str = "plains",
) -> dict[str, Any]:
    """Official IMD Heatwave classification (never uses generic thresholds as official warnings).

    Plains: Tmax >= 40°C; Coastal: Tmax >= 37°C; Hills: Tmax >= 30°C.
    Departure from normal: +4.5..+6.4°C => HEATWAVE; >= +6.5°C => SEVERE_HEATWAVE.
    Absolute threshold (plains): >= 45°C => HEATWAVE; >= 47°C => SEVERE_HEATWAVE.
    """
    t = float(tmax_c)
    tt = terrain_type.lower()
    base_min = {"plains": 40.0, "coastal": 37.0, "hills": 30.0}.get(tt, 40.0)

    if tt == "plains" and t >= 47.0:
        return {"category": "SEVERE_HEATWAVE", "basis": "IMD absolute plains Tmax >= 47.0°C", "departure_c": (t - normal_tmax_c) if normal_tmax_c is not None else None}
    if tt == "plains" and t >= 45.0:
        return {"category": "HEATWAVE", "basis": "IMD absolute plains Tmax >= 45.0°C", "departure_c": (t - normal_tmax_c) if normal_tmax_c is not None else None}

    if normal_tmax_c is None:
        return {
            "category": "INSUFFICIENT_DATA" if t >= base_min else "NONE",
            "basis": f"Tmax={t:.1f}°C vs {tt} base {base_min}°C; climatological normal_tmax_c missing for departure check.",
            "departure_c": None,
        }

    dep = round(t - float(normal_tmax_c), 2)
    if t >= base_min and dep >= 6.5:
        return {"category": "SEVERE_HEATWAVE", "basis": f"IMD Tmax>={base_min}°C & departure +{dep}°C (>=6.5°C)", "departure_c": dep}
    if t >= base_min and dep >= 4.5:
        return {"category": "HEATWAVE", "basis": f"IMD Tmax>={base_min}°C & departure +{dep}°C (4.5..6.4°C)", "departure_c": dep}
    return {"category": "NONE", "basis": f"Below IMD {tt} heatwave criteria", "departure_c": dep}


def classify_imd_coldwave(
    tmin_c: float,
    normal_tmin_c: float | None,
    terrain_type: str = "plains",
) -> dict[str, Any]:
    """Official IMD Cold-Wave classification (plains, hills, and coastal stations).

    Plains: Tmin <= 10°C (absolute <= 4°C Cold Wave, <= 2°C Severe);
    Hills: Tmin <= 0°C;
    Coastal: Tmin <= 15°C AND departure <= -4.5°C (<= -6.5°C Severe).
    Official subdivision declaration requires >= 2 stations for >= 2 consecutive days.
    """
    t = float(tmin_c)
    tt = terrain_type.lower()
    base_max = {"plains": 10.0, "hills": 0.0, "coastal": 15.0}.get(tt, 10.0)

    if tt == "plains" and t <= 2.0:
        return {"category": "SEVERE_COLD_WAVE", "basis": "IMD absolute plains Tmin <= 2.0°C", "departure_c": (t - normal_tmin_c) if normal_tmin_c is not None else None}
    if tt == "plains" and t <= 4.0:
        return {"category": "COLD_WAVE", "basis": "IMD absolute plains Tmin <= 4.0°C", "departure_c": (t - normal_tmin_c) if normal_tmin_c is not None else None}

    if normal_tmin_c is None:
        return {
            "category": "INSUFFICIENT_DATA" if t <= base_max else "NONE",
            "basis": f"Tmin={t:.1f}°C vs {tt} base <={base_max}°C; climatological normal_tmin_c missing.",
            "departure_c": None,
        }

    dep = round(t - float(normal_tmin_c), 2)
    if t <= base_max and dep <= -6.5:
        return {"category": "SEVERE_COLD_WAVE", "basis": f"IMD {tt} Tmin<={base_max}°C & departure {dep}°C (<=-6.5°C)", "departure_c": dep}
    if t <= base_max and dep <= -4.5:
        return {"category": "COLD_WAVE", "basis": f"IMD {tt} Tmin<={base_max}°C & departure {dep}°C (-4.5..-6.4°C)", "departure_c": dep}
    return {"category": "NONE", "basis": f"Above IMD {tt} cold-wave criteria", "departure_c": dep}


def classify_imd_cold_day(
    tmax_c: float,
    normal_tmax_c: float | None,
    tmin_c: float,
    terrain_type: str = "plains",
) -> dict[str, Any]:
    """Official IMD Cold Day / Severe Cold Day classification.

    Pre-condition: Tmin <= 10°C (plains) or <= 0°C (hills).
    Cold Day: Tmax departure -4.5..-6.4°C; Severe Cold Day: Tmax departure <= -6.5°C.
    """
    tt = terrain_type.lower()
    tmin_limit = 0.0 if tt == "hills" else 10.0
    if float(tmin_c) > tmin_limit:
        return {"category": "NONE", "basis": f"Tmin {tmin_c:.1f}°C > {tmin_limit}°C pre-condition", "departure_c": None}
    if normal_tmax_c is None:
        return {"category": "INSUFFICIENT_DATA", "basis": "Climatological normal_tmax_c missing for Cold Day departure check.", "departure_c": None}
    dep = round(float(tmax_c) - float(normal_tmax_c), 2)
    if dep <= -6.5:
        return {"category": "SEVERE_COLD_DAY", "basis": f"IMD Tmin<={tmin_limit}°C & Tmax departure {dep}°C (<=-6.5°C)", "departure_c": dep}
    if dep <= -4.5:
        return {"category": "COLD_DAY", "basis": f"IMD Tmin<={tmin_limit}°C & Tmax departure {dep}°C (-4.5..-6.4°C)", "departure_c": dep}
    return {"category": "NONE", "basis": "Tmax departure above Cold Day threshold", "departure_c": dep}


def compute_spi_gamma(
    historical_totals_mm: list[float],
    target_total_mm: float,
    *,
    accumulation_months: int = 1,
) -> dict[str, Any]:
    """Compute Standardized Precipitation Index (SPI) using Gamma distribution fit.

    Requires >= 30 years of homogeneous historical accumulation totals for the same calendar window.
    Uses Thom (1958) method-of-moments Gamma approximation + Abramowitz & Stegun (1964) normal quantile.
    """
    clean = [float(x) for x in historical_totals_mm if x is not None and math.isfinite(float(x)) and float(x) >= 0.0]
    if len(clean) < 30:
        return {
            "status": "INSUFFICIENT_DATA",
            "spi": None,
            "accumulation_months": accumulation_months,
            "sample_years": len(clean),
            "min_required_years": 30,
            "distribution": "Gamma (Thom 1958)",
            "reason": f"SPI requires >= 30 historical years for {accumulation_months}-month window (found {len(clean)}).",
        }

    n = len(clean)
    zeros = sum(1 for x in clean if x == 0.0)
    positives = [x for x in clean if x > 0.0]
    q_zero = zeros / n

    if len(positives) < 10:
        return {
            "status": "INSUFFICIENT_DATA",
            "spi": None,
            "accumulation_months": accumulation_months,
            "sample_years": n,
            "min_required_years": 30,
            "distribution": "Gamma (Thom 1958)",
            "reason": "Too many zero-precipitation years to fit Gamma parameters reliably.",
        }

    mean_pos = sum(positives) / len(positives)
    ln_mean = math.log(mean_pos)
    mean_ln = sum(math.log(x) for x in positives) / len(positives)
    a_stat = ln_mean - mean_ln
    if a_stat <= 1e-9:
        return {
            "status": "INSUFFICIENT_DATA",
            "spi": None,
            "accumulation_months": accumulation_months,
            "sample_years": n,
            "min_required_years": 30,
            "distribution": "Gamma (Thom 1958)",
            "fit_quality": "DEGENERATE_ZERO_VARIANCE",
            "zero_precip_probability": round(q_zero, 4),
            "methodology_version": "WMO-SPI-2012-Thom1958",
            "reason": "Positive precipitation series has zero variance (constant values); Gamma distribution cannot be fit.",
        }
    alpha = (1.0 + math.sqrt(1.0 + (4.0 * a_stat) / 3.0)) / (4.0 * a_stat)
    beta = mean_pos / alpha

    # Cumulative probability H(x) = q + (1 - q) * G(x; alpha, beta)
    if target_total_mm <= 0.0:
        h_prob = max(1e-6, q_zero)
    else:
        # Regularized lower incomplete gamma via series/continued fraction
        g_prob = _gamma_cdf(target_total_mm / beta, alpha)
        h_prob = q_zero + (1.0 - q_zero) * g_prob
    h_prob = max(1e-6, min(1.0 - 1e-6, h_prob))

    spi_val = round(_normal_ppf(h_prob), 3)
    return {
        "status": "COMPUTED",
        "spi": spi_val,
        "accumulation_months": accumulation_months,
        "sample_years": n,
        "min_required_years": 30,
        "distribution": "Gamma (Thom 1958) + Abramowitz-Stegun normal transform",
        "fit_quality": "PROVISIONAL_30YR" if n < 50 else "ROBUST_50YR_PLUS",
        "zero_precip_probability": round(q_zero, 4),
        "methodology_version": "WMO-SPI-2012-Thom1958",
        "alpha": round(alpha, 4),
        "beta": round(beta, 4),
        "reason": None,
    }


def _gamma_cdf(x: float, a: float) -> float:
    if x <= 0.0:
        return 0.0
    if x < a + 1.0:
        # Series representation
        ap = a
        term = 1.0 / a
        total = term
        for _ in range(200):
            ap += 1.0
            term *= x / ap
            total += term
            if abs(term) < abs(total) * 1e-10:
                break
        return min(1.0, total * math.exp(-x + a * math.log(x) - math.lgamma(a)))
    # Continued fraction representation
    b = x + 1.0 - a
    c = 1.0 / 1e-30
    d = 1.0 / max(1e-30, b)
    h = d
    for i in range(1, 200):
        an = -i * (i - a)
        b += 2.0
        d = an * d + b
        if abs(d) < 1e-30:
            d = 1e-30
        c = b + an / c
        if abs(c) < 1e-30:
            c = 1e-30
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-10:
            break
    q = math.exp(-x + a * math.log(x) - math.lgamma(a)) * h
    return max(0.0, min(1.0, 1.0 - q))


def _normal_ppf(p: float) -> float:
    """Abramowitz & Stegun 26.2.23 rational approximation for standard normal inverse CDF."""
    c0, c1, c2 = 2.515517, 0.802853, 0.010328
    d1, d2, d3 = 1.432788, 0.189269, 0.001308
    if p <= 0.5:
        t = math.sqrt(-2.0 * math.log(p))
        return -(t - (c0 + c1 * t + c2 * t * t) / (1.0 + d1 * t + d2 * t * t + d3 * t * t * t))
    t = math.sqrt(-2.0 * math.log(1.0 - p))
    return t - (c0 + c1 * t + c2 * t * t) / (1.0 + d1 * t + d2 * t * t + d3 * t * t * t)


class UnifiedHazardEngine:
    """In-memory / DB-backed unified hazard event manager with deduplication & immutable history."""

    def __init__(self) -> None:
        self._events_by_dedupe: dict[str, HazardEventRecord] = {}

    def upsert_event(self, candidate: HazardEventRecord) -> HazardEventRecord:
        existing = self._events_by_dedupe.get(candidate.dedupe_key)
        if existing is None:
            if not candidate.history:
                candidate.history = [
                    HazardEventUpdate(
                        updated_at_utc=candidate.updated_at_utc,
                        lifecycle_state=candidate.lifecycle_state,
                        severity=candidate.severity,
                        summary=f"Initial {candidate.classification.value} record: {candidate.title}",
                        source_bulletin_id=candidate.source_bulletin,
                    )
                ]
            self._events_by_dedupe[candidate.dedupe_key] = candidate
            return candidate

        # Preserve prior history; append update without deleting previous severity records
        new_history = list(existing.history)
        new_history.append(
            HazardEventUpdate(
                updated_at_utc=candidate.updated_at_utc,
                lifecycle_state=EventLifecycleState.UPDATED
                if candidate.lifecycle_state not in (EventLifecycleState.EXPIRED, EventLifecycleState.CLOSED)
                else candidate.lifecycle_state,
                severity=candidate.severity,
                summary=f"Updated ({existing.severity} -> {candidate.severity}): {candidate.title}",
                source_bulletin_id=candidate.source_bulletin,
            )
        )
        updated = existing.model_copy(
            update={
                "title": candidate.title,
                "severity": candidate.severity,
                "lifecycle_state": EventLifecycleState.UPDATED
                if candidate.lifecycle_state not in (EventLifecycleState.EXPIRED, EventLifecycleState.CLOSED)
                else candidate.lifecycle_state,
                "valid_to_utc": max(existing.valid_to_utc, candidate.valid_to_utc),
                "updated_at_utc": candidate.updated_at_utc,
                "source_bulletin": candidate.source_bulletin or existing.source_bulletin,
                "history": new_history,
            }
        )
        self._events_by_dedupe[candidate.dedupe_key] = updated
        return updated

    def expire_stale_events(self, now_utc: datetime | None = None) -> int:
        now = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
        expired_count = 0
        for key, ev in list(self._events_by_dedupe.items()):
            if ev.valid_to_utc < now and ev.lifecycle_state not in (
                EventLifecycleState.EXPIRED,
                EventLifecycleState.CLOSED,
            ):
                hist = list(ev.history) + [
                    HazardEventUpdate(
                        updated_at_utc=now,
                        lifecycle_state=EventLifecycleState.EXPIRED,
                        severity=ev.severity,
                        summary="Validity window elapsed; transitioned to EXPIRED.",
                    )
                ]
                self._events_by_dedupe[key] = ev.model_copy(
                    update={"lifecycle_state": EventLifecycleState.EXPIRED, "updated_at_utc": now, "history": hist}
                )
                expired_count += 1
        return expired_count

    def list_events(self) -> list[HazardEventRecord]:
        return sorted(self._events_by_dedupe.values(), key=lambda e: e.updated_at_utc, reverse=True)


def build_model_rainfall_signal_event(
    *,
    location_key: str,
    location_name: str,
    region_name: str,
    rain_24h_mm: float,
    valid_from_utc: datetime,
    valid_to_utc: datetime,
    issue_time_utc: datetime,
    provider_id: str,
    forecast_run_id: int | None = None,
) -> HazardEventRecord | None:
    """Create an EXPERIMENTAL_RISK heavy rainfall signal from forecast 24h accumulation (never official)."""
    cat = classify_imd_24h_rainfall(rain_24h_mm)
    if cat not in ("HEAVY", "VERY_HEAVY", "EXTREMELY_HEAVY"):
        return None
    dedupe_key = f"exp_rain:{location_key}:{valid_from_utc.strftime('%Y%m%d%H')}"
    return HazardEventRecord(
        event_id=f"exp-rain-{location_key}-{valid_from_utc.strftime('%Y%m%d%H')}",
        dedupe_key=dedupe_key,
        hazard_category=HazardCategory.EXTREME_RAINFALL,
        title=f"Model 24h Heavy Rainfall Signal ({rain_24h_mm:.1f} mm/24h) — {location_name}",
        classification=ScientificClassification.EXPERIMENTAL_RISK,
        is_official=False,
        lifecycle_state=EventLifecycleState.MONITORING,
        severity=cat,
        methodology="24h rolling sum of forecast precipitation rate against IMD 24h intensity thresholds (64.5 / 115.6 / 204.5 mm).",
        region_name=region_name,
        district_name=location_name,
        provider_id=provider_id,
        issue_time_utc=issue_time_utc,
        valid_from_utc=valid_from_utc,
        valid_to_utc=valid_to_utc,
        updated_at_utc=issue_time_utc,
        forecast_run_id=forecast_run_id,
        confidence_or_uncertainty="Unverified single-model NWP signal; subject to Phase 2 verification gate.",
        data_coverage_pct=100.0,
        quality_flags=[QualityFlag.UNVALIDATED_PROXY],
        disclaimer="Experimental Model Risk Signal — NOT an Official IMD Warning.",
        provenance=_hazard_provenance(
            provider_id=provider_id,
            dataset_id="nwp-24h-rain-signal",
            variable="tp_24h",
            units="mm/24h",
            temporal_class=TemporalClass.FORECAST,
            quality_flags=[QualityFlag.UNVALIDATED_PROXY],
            limitations="Model-derived experimental signal; official warnings originate solely from IMD.",
            reference_time_utc=issue_time_utc,
        ),
    )


def sort_cyclone_track_chronologically(track: list[CycloneTrackPoint]) -> list[CycloneTrackPoint]:
    """Ensure cyclone track points are strictly ordered by valid_time_utc ascending."""
    return sorted(track, key=lambda pt: pt.valid_time_utc)
