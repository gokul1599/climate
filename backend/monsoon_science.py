"""Phase 3 Monsoon Intelligence Scientific Engine.

Implements scientifically honest monsoon diagnostics:
- Official IMD onset/withdrawal separation from derived indicators
- Area-weighted (cos(lat)) rainfall distribution & aggregation
- Climatological rainfall anomalies (absolute, percentage, standardized)
- Rajeevan et al. (2010) / IMD core-monsoon-zone active/break spell methodology
- Moisture transport (Magnus-Tetens specific humidity, trapezoidal IVT with >=3 pressure levels)

Strictly refuses to fabricate official declarations, climatologies, or IVT when inputs are missing.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any

from backend.contracts import INDIA_DOMAIN_BOUNDS, ProvenanceMeta, QualityFlag, TemporalClass
from backend.monsoon_contracts import (
    ActiveBreakAssessment,
    AtmosphericIndicatorRecord,
    MonsoonBulletinRecord,
    RainfallAggregateRecord,
    RainfallAnomalyRecord,
    ScientificClassification,
)

GRAVITY_M_S2 = 9.80665
EPSILON_GAS_RATIO = 0.62198  # R_d / R_v


def make_monsoon_provenance(
    *,
    provider_id: str,
    dataset_id: str,
    variable: str,
    units: str,
    temporal_class: TemporalClass,
    spatial_resolution: str = "0.25 deg",
    temporal_resolution: str = "6h",
    license_id: str = "US-Gov-Public-Domain",
    attribution: str = "NOAA / NCEP GFS 0.25° Open Data",
    quality_flags: list[QualityFlag] | None = None,
    unavailable_fields: list[str] | None = None,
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
        spatial_resolution=spatial_resolution,
        temporal_resolution=temporal_resolution,
        temporal_class=temporal_class,
        reference_time_utc=reference_time_utc or now_utc,
        ingested_at_utc=now_utc,
        processing_version="phase3-monsoon-1.0",
        quality_flags=quality_flags or [QualityFlag.VALID],
        license_id=license_id,
        attribution=attribution,
        unavailable_fields=unavailable_fields or [],
        limitations=limitations,
    )


def compute_vapor_pressure_hpa(temp_c: float, rh_pct: float) -> float:
    """Magnus-Tetens saturation vapor pressure (hPa) scaled by relative humidity."""
    rh_clamped = max(0.0, min(100.0, float(rh_pct)))
    es_hpa = 6.112 * math.exp((17.67 * float(temp_c)) / (float(temp_c) + 243.5))
    return (rh_clamped / 100.0) * es_hpa


def compute_specific_humidity_kg_kg(vapor_pressure_hpa: float, pressure_hpa: float) -> float:
    """Specific humidity q (kg/kg) from vapor pressure e (hPa) and total pressure p (hPa)."""
    if pressure_hpa <= 0:
        raise ValueError("pressure_hpa must be positive")
    denom = float(pressure_hpa) - (1.0 - EPSILON_GAS_RATIO) * float(vapor_pressure_hpa)
    if denom <= 0:
        raise ValueError("Invalid vapor pressure >= total pressure")
    return (EPSILON_GAS_RATIO * float(vapor_pressure_hpa)) / denom


def compute_ivt_from_pressure_levels(
    levels: list[dict[str, float]],
    *,
    region_key: str,
    valid_time_utc: datetime,
    provider_id: str,
    temporal_class: TemporalClass = TemporalClass.FORECAST,
) -> AtmosphericIndicatorRecord:
    """Compute Integrated Vapor Transport (IVT, kg m^-1 s^-1) via trapezoidal integration.

    Equation:
      IVT = (1/g) * sqrt((integral q*u dp)^2 + (integral q*v dp)^2)
    Requires >= 3 distinct pressure levels (p_hpa in [100, 1050]) with q (kg/kg), u (m/s), v (m/s).
    Never fabricates IVT from surface-only fields or TCWV alone.
    """
    valid_levels: list[dict[str, float]] = []
    for lv in levels:
        p = lv.get("p_hpa")
        q = lv.get("q_kg_kg")
        u = lv.get("u_ms")
        v = lv.get("v_ms")
        if (
            p is not None
            and q is not None
            and u is not None
            and v is not None
            and 50.0 <= float(p) <= 1050.0
            and math.isfinite(float(q))
            and math.isfinite(float(u))
            and math.isfinite(float(v))
        ):
            valid_levels.append(
                {"p_hpa": float(p), "q_kg_kg": float(q), "u_ms": float(u), "v_ms": float(v)}
            )

    # Deduplicate by pressure level and sort descending (surface -> upper troposphere)
    by_p: dict[int, dict[str, float]] = {}
    for lv in valid_levels:
        by_p[int(round(lv["p_hpa"]))] = lv
    sorted_levels = [by_p[p] for p in sorted(by_p.keys(), reverse=True)]

    if len(sorted_levels) < 3:
        return AtmosphericIndicatorRecord(
            indicator_id="ivt",
            indicator_name="Integrated Vapor Transport (IVT)",
            region_key=region_key,
            valid_time_utc=valid_time_utc,
            value=None,
            unit="kg m-1 s-1",
            classification=ScientificClassification.INSUFFICIENT_DATA,
            variables_used=["q (pressure levels)", "u (pressure levels)", "v (pressure levels)"],
            equations="IVT = (1/g) * sqrt((∫ q·u dp)^2 + (∫ q·v dp)^2)",
            pressure_integration="Trapezoidal integration in Pa across >= 3 pressure levels",
            pressure_levels_hpa=[int(round(lv["p_hpa"])) for lv in sorted_levels],
            preprocessing="Surface-only fields cannot substitute for vertically resolved pressure-level winds and humidity.",
            spatial_resolution="0.25 deg",
            temporal_resolution="6h",
            missing_inputs=["pressure_level_q", "pressure_level_u", "pressure_level_v"],
            reason=(
                f"IVT requires >= 3 pressure levels with q, u, v (found {len(sorted_levels)}). "
                "Current Phase 2/3 surface GFS subset provides 2m/10m fields only; IVT not fabricated."
            ),
            provenance=make_monsoon_provenance(
                provider_id=provider_id,
                dataset_id="pressure-level-ivt",
                variable="ivt",
                units="kg m-1 s-1",
                temporal_class=temporal_class,
                quality_flags=[QualityFlag.MISSING],
                unavailable_fields=["pressure_level_q", "pressure_level_u", "pressure_level_v"],
                limitations="Pressure-level winds/humidity not ingested in surface-only subset.",
                reference_time_utc=valid_time_utc,
            ),
        )

    qu_integral = 0.0
    qv_integral = 0.0
    for i in range(len(sorted_levels) - 1):
        lv_low = sorted_levels[i]
        lv_high = sorted_levels[i + 1]
        dp_pa = (lv_low["p_hpa"] - lv_high["p_hpa"]) * 100.0  # hPa -> Pa (positive)
        if dp_pa <= 0:
            continue
        qu_avg = 0.5 * (lv_low["q_kg_kg"] * lv_low["u_ms"] + lv_high["q_kg_kg"] * lv_high["u_ms"])
        qv_avg = 0.5 * (lv_low["q_kg_kg"] * lv_low["v_ms"] + lv_high["q_kg_kg"] * lv_high["v_ms"])
        qu_integral += qu_avg * dp_pa
        qv_integral += qv_avg * dp_pa

    ivt_val = round(math.hypot(qu_integral, qv_integral) / GRAVITY_M_S2, 2)
    levels_used = [int(round(lv["p_hpa"])) for lv in sorted_levels]
    return AtmosphericIndicatorRecord(
        indicator_id="ivt",
        indicator_name="Integrated Vapor Transport (IVT)",
        region_key=region_key,
        valid_time_utc=valid_time_utc,
        value=ivt_val,
        unit="kg m-1 s-1",
        classification=ScientificClassification.DERIVED_INDICATOR,
        variables_used=["q_kg_kg", "u_ms", "v_ms", "p_hpa"],
        equations="IVT = (1/g) * sqrt((∫ q·u dp)^2 + (∫ q·v dp)^2), g=9.80665 m/s^2",
        pressure_integration=f"Trapezoidal Pa integration across {levels_used} hPa",
        pressure_levels_hpa=levels_used,
        preprocessing="Sorted descending in pressure; Pa conversion dp_Pa = 100 * dp_hPa.",
        spatial_resolution="0.25 deg",
        temporal_resolution="6h",
        missing_inputs=[],
        reason=None,
        provenance=make_monsoon_provenance(
            provider_id=provider_id,
            dataset_id="pressure-level-ivt",
            variable="ivt",
            units="kg m-1 s-1",
            temporal_class=temporal_class,
            quality_flags=[QualityFlag.VALID],
            reference_time_utc=valid_time_utc,
        ),
    )


def aggregate_selected_city_sample_mean(
    samples: list[dict[str, Any]],
    *,
    region_key: str,
    region_name: str,
    region_type: str,
    period_kind: str,
    period_start: str,
    period_end: str,
    expected_samples: int,
    temporal_accumulation_rule: str,
    classification: ScientificClassification,
    source_name: str,
    provider_id: str,
    temporal_class: TemporalClass,
) -> RainfallAggregateRecord:
    """Compute unweighted mean across selected city point forecasts (NOT gridded area-weighted rainfall)."""
    valid_vals: list[float] = []
    for s in samples:
        val = s.get("precip_mm")
        if val is None:
            continue
        val_f = float(val)
        if math.isfinite(val_f) and val_f >= 0.0:
            valid_vals.append(val_f)

    valid_count = len(valid_vals)
    expected = max(expected_samples, valid_count, 1)
    missing_pct = round(max(0.0, min(100.0, (1.0 - (valid_count / expected)) * 100.0)), 2)

    if valid_count == 0:
        return RainfallAggregateRecord(
            region_key=region_key,
            region_name=region_name,
            region_type=region_type,
            period_kind=period_kind,
            period_start=period_start,
            period_end=period_end,
            area_weighted_mm=None,
            valid_samples=0,
            expected_samples=expected,
            missing_coverage_pct=100.0,
            spatial_aggregation_method="SELECTED_CITY_SAMPLE_MEAN (unweighted city points; not complete gridded coverage)",
            temporal_accumulation_rule=temporal_accumulation_rule,
            classification=ScientificClassification.INSUFFICIENT_DATA,
            source_name=source_name,
            provenance=make_monsoon_provenance(
                provider_id=provider_id,
                dataset_id=f"city-sample-{period_kind}",
                variable="tp",
                units="mm",
                temporal_class=temporal_class,
                quality_flags=[QualityFlag.MISSING],
                unavailable_fields=["precip_mm"],
                limitations="No valid city forecast samples available.",
            ),
        )

    sample_mean = round(sum(valid_vals) / valid_count, 2)
    return RainfallAggregateRecord(
        region_key=region_key,
        region_name=region_name,
        region_type=region_type,
        period_kind=period_kind,
        period_start=period_start,
        period_end=period_end,
        area_weighted_mm=sample_mean,
        valid_samples=valid_count,
        expected_samples=expected,
        missing_coverage_pct=missing_pct,
        spatial_aggregation_method="SELECTED_CITY_SAMPLE_MEAN (unweighted city points; not complete gridded coverage)",
        temporal_accumulation_rule=temporal_accumulation_rule,
        classification=classification,
        source_name=source_name,
        provenance=make_monsoon_provenance(
            provider_id=provider_id,
            dataset_id=f"city-sample-{period_kind}",
            variable="tp",
            units="mm",
            temporal_class=temporal_class,
            quality_flags=[QualityFlag.VALID] if missing_pct < 25.0 else [QualityFlag.PRELIMINARY],
            limitations=(
                f"Point forecast sample across {valid_count}/{expected} cities; "
                "does not represent complete district/state gridded rainfall."
            ),
        ),
    )


def aggregate_area_weighted_rainfall(
    samples: list[dict[str, Any]],
    *,
    region_key: str,
    region_name: str,
    region_type: str,
    period_kind: str,
    period_start: str,
    period_end: str,
    expected_samples: int,
    temporal_accumulation_rule: str,
    classification: ScientificClassification,
    source_name: str,
    provider_id: str,
    temporal_class: TemporalClass,
) -> RainfallAggregateRecord:
    """Compute cos(lat) area-weighted rainfall aggregate with explicit coverage accounting."""
    weighted_sum = 0.0
    weight_total = 0.0
    valid_count = 0

    for s in samples:
        val = s.get("precip_mm")
        lat = s.get("lat")
        if val is None or lat is None:
            continue
        val_f = float(val)
        lat_f = float(lat)
        if not (math.isfinite(val_f) and math.isfinite(lat_f)) or val_f < 0.0:
            continue
        w = max(0.01, math.cos(math.radians(lat_f)))
        weighted_sum += val_f * w
        weight_total += w
        valid_count += 1

    expected = max(expected_samples, valid_count, 1)
    missing_pct = round(max(0.0, min(100.0, (1.0 - (valid_count / expected)) * 100.0)), 2)

    if valid_count == 0 or weight_total <= 0.0:
        return RainfallAggregateRecord(
            region_key=region_key,
            region_name=region_name,
            region_type=region_type,
            period_kind=period_kind,
            period_start=period_start,
            period_end=period_end,
            area_weighted_mm=None,
            valid_samples=0,
            expected_samples=expected,
            missing_coverage_pct=100.0,
            spatial_aggregation_method="cos(lat) area-weighted mean",
            temporal_accumulation_rule=temporal_accumulation_rule,
            classification=ScientificClassification.INSUFFICIENT_DATA,
            source_name=source_name,
            provenance=make_monsoon_provenance(
                provider_id=provider_id,
                dataset_id=f"rainfall-{period_kind}",
                variable="tp",
                units="mm",
                temporal_class=temporal_class,
                quality_flags=[QualityFlag.MISSING],
                unavailable_fields=["precip_mm"],
                limitations="No valid precipitation samples available for this region and period.",
            ),
        )

    agg_mm = round(weighted_sum / weight_total, 2)
    return RainfallAggregateRecord(
        region_key=region_key,
        region_name=region_name,
        region_type=region_type,
        period_kind=period_kind,
        period_start=period_start,
        period_end=period_end,
        area_weighted_mm=agg_mm,
        valid_samples=valid_count,
        expected_samples=expected,
        missing_coverage_pct=missing_pct,
        spatial_aggregation_method="cos(lat) area-weighted mean",
        temporal_accumulation_rule=temporal_accumulation_rule,
        classification=classification,
        source_name=source_name,
        provenance=make_monsoon_provenance(
            provider_id=provider_id,
            dataset_id=f"rainfall-{period_kind}",
            variable="tp",
            units="mm",
            temporal_class=temporal_class,
            quality_flags=[QualityFlag.VALID] if missing_pct < 25.0 else [QualityFlag.PRELIMINARY],
            limitations=f"Missing sample coverage: {missing_pct}%." if missing_pct > 0 else None,
        ),
    )


def compute_rainfall_anomaly(
    *,
    region_key: str,
    region_name: str,
    region_type: str,
    calendar_interval: str,
    observed_or_forecast_mm: float | None,
    climatology_normal_mm: float | None,
    climatology_std_mm: float | None,
    sample_years: int,
    baseline_period: str | None,
    historical_dataset: str | None,
    sample_coverage_pct: float,
    provider_id: str,
    temporal_class: TemporalClass,
) -> RainfallAnomalyRecord:
    """Compute absolute, percentage, and standardized rainfall anomaly only when verified baseline exists."""
    if (
        observed_or_forecast_mm is None
        or climatology_normal_mm is None
        or climatology_normal_mm <= 0.0
        or sample_years < 10
        or not baseline_period
        or not historical_dataset
    ):
        return RainfallAnomalyRecord(
            region_key=region_key,
            region_name=region_name,
            region_type=region_type,
            calendar_interval=calendar_interval,
            observed_or_forecast_mm=observed_or_forecast_mm,
            climatology_normal_mm=climatology_normal_mm,
            climatology_std_mm=climatology_std_mm,
            absolute_departure_mm=None,
            percentage_departure=None,
            standardized_anomaly=None,
            baseline_period=baseline_period,
            historical_dataset=historical_dataset,
            computation_method="Departure = X - N; Pct = ((X - N)/N)*100; Z = (X - N)/sigma",
            sample_coverage_pct=sample_coverage_pct,
            classification=ScientificClassification.INSUFFICIENT_DATA,
            reason=(
                "Verified historical rainfall climatology baseline (>=10 yr reference) is not ingested "
                "for this region/interval; anomaly not fabricated."
            ),
            provenance=make_monsoon_provenance(
                provider_id=provider_id,
                dataset_id="rainfall-anomaly",
                variable="tp_anomaly",
                units="mm",
                temporal_class=temporal_class,
                quality_flags=[QualityFlag.MISSING],
                unavailable_fields=["climatology_normal_mm", "climatology_std_mm"],
                limitations="No verified climatological reference baseline ingested.",
            ),
        )

    abs_dep = round(float(observed_or_forecast_mm) - float(climatology_normal_mm), 2)
    pct_dep = round((abs_dep / float(climatology_normal_mm)) * 100.0, 2)
    std_anom = (
        round(abs_dep / float(climatology_std_mm), 3)
        if climatology_std_mm is not None and climatology_std_mm > 0.0
        else None
    )
    return RainfallAnomalyRecord(
        region_key=region_key,
        region_name=region_name,
        region_type=region_type,
        calendar_interval=calendar_interval,
        observed_or_forecast_mm=round(float(observed_or_forecast_mm), 2),
        climatology_normal_mm=round(float(climatology_normal_mm), 2),
        climatology_std_mm=round(float(climatology_std_mm), 2) if climatology_std_mm else None,
        absolute_departure_mm=abs_dep,
        percentage_departure=pct_dep,
        standardized_anomaly=std_anom,
        baseline_period=baseline_period,
        historical_dataset=historical_dataset,
        computation_method="Departure = X - N; Pct = ((X - N)/N)*100; Z = (X - N)/sigma",
        sample_coverage_pct=sample_coverage_pct,
        classification=ScientificClassification.DERIVED_INDICATOR,
        reason=None,
        provenance=make_monsoon_provenance(
            provider_id=provider_id,
            dataset_id=historical_dataset,
            variable="tp_anomaly",
            units="mm",
            temporal_class=temporal_class,
            quality_flags=[QualityFlag.VALID],
        ),
    )


def assess_active_break_spells(
    daily_core_anomalies: list[float] | None,
    *,
    is_peak_monsoon_july_august: bool = False,
) -> ActiveBreakAssessment:
    """Assess Active/Break monsoon spells using Rajeevan, Gadgil & Bhate (2010) / IMD methodology.

    Definition: Standardized daily rainfall anomaly over the Monsoon Core Zone
    (18°N–28°N, 65°E–88°E; land-only gridded daily rainfall) during July–August:
    Z > +1.0 for >= 3 consecutive days => ACTIVE; Z < -1.0 for >= 3 consecutive days => BREAK.
    Never estimates core-zone anomalies from city points or labels as official IMD declarations.
    """
    base_kwargs = dict(
        domain_name="India Monsoon Core Zone (18°N–28°N, 65°E–88°E, land-only grid)",
        meteorological_definition=(
            "Rajeevan, Gadgil & Bhate (2010) / IMD Pune standardized daily rainfall anomaly over the "
            "Monsoon Core Zone during peak monsoon months (July–August)."
        ),
        variables_used=["gridded_daily_land_rainfall_mm", "doy_climatology_mean_mm", "doy_climatology_std_mm"],
        spatial_domain="Central India Monsoon Core Zone (18°N–28°N, 65°E–88°E; land-only grid)",
        thresholds="Active: Z > +1.0; Break: Z < -1.0; Normal: -1.0 <= Z <= +1.0",
        persistence_requirement=">= 3 consecutive days meeting threshold in July–August",
        temporal_resolution="daily",
        validation_methodology="Evaluated against IMD 1°×1° / 0.25°×0.25° land-only gridded daily rainfall climatology (July–August).",
        limitations=(
            "Restricted to July–August peak monsoon; excludes June/September onset/withdrawal transients. "
            "Requires complete land-only gridded core-zone observations; never estimated from sparse city points."
        ),
        is_official_imd_declaration=False,
    )

    if not is_peak_monsoon_july_august or not daily_core_anomalies or len(daily_core_anomalies) < 3:
        return ActiveBreakAssessment(
            **base_kwargs,
            status="INSUFFICIENT_DATA",
            classification=ScientificClassification.INSUFFICIENT_DATA,
            consecutive_days_observed=len(daily_core_anomalies or []),
            standardized_index=None,
            reason=(
                "Outside July–August peak monsoon window or missing >=3 consecutive days of "
                "homogenized land-only gridded core-zone daily rainfall anomalies."
            ),
            provenance=make_monsoon_provenance(
                provider_id="monsoonverse-derived",
                dataset_id="active-break-rajeevan-2010",
                variable="active_break_index",
                units="index",
                temporal_class=TemporalClass.REANALYSIS,
                quality_flags=[QualityFlag.MISSING],
                unavailable_fields=["daily_core_zone_observed_anomaly"],
                limitations="Requires >= 3 consecutive days of July–August gridded core-zone anomalies.",
            ),
        )

    tail = [float(x) for x in daily_core_anomalies[-3:]]
    latest_z = round(tail[-1], 3)
    if all(z > 1.0 for z in tail):
        status = "ACTIVE"
        streak = 0
        for z in reversed(daily_core_anomalies):
            if float(z) > 1.0:
                streak += 1
            else:
                break
    elif all(z < -1.0 for z in tail):
        status = "BREAK"
        streak = 0
        for z in reversed(daily_core_anomalies):
            if float(z) < -1.0:
                streak += 1
            else:
                break
    else:
        status = "NORMAL"
        streak = 1

    return ActiveBreakAssessment(
        **base_kwargs,
        status=status,
        classification=ScientificClassification.DERIVED_INDICATOR,
        consecutive_days_observed=streak,
        standardized_index=latest_z,
        reason=None,
        provenance=make_monsoon_provenance(
            provider_id="monsoonverse-derived",
            dataset_id="active-break-rajeevan-2010",
            variable="active_break_index",
            units="index",
            temporal_class=TemporalClass.REANALYSIS,
            quality_flags=[QualityFlag.VALID],
        ),
    )


def build_unconfigured_imd_onset_withdrawal_bulletins() -> list[MonsoonBulletinRecord]:
    """Return explicit honest records when IMD official onset/withdrawal APIs are unconfigured."""
    prov = make_monsoon_provenance(
        provider_id="imd-india",
        dataset_id="imd-monsoon-bulletins",
        variable="monsoon_declaration",
        units="index",
        temporal_class=TemporalClass.OBSERVATION,
        license_id="IMD-Portal-Terms",
        attribution="India Meteorological Department (IMD)",
        quality_flags=[QualityFlag.MISSING],
        unavailable_fields=["valid_from_utc", "official_imd_bulletin"],
        limitations="IMD portal credentials and static IP whitelist are not configured.",
    )
    return [
        MonsoonBulletinRecord(
            bulletin_id="imd-onset-unconfigured",
            bulletin_type="onset",
            classification=ScientificClassification.INSUFFICIENT_DATA,
            declaration_status="NOT_CONFIGURED",
            region_name="Kerala / Southwest Monsoon India",
            announced_at_utc=None,
            effective_date=None,
            source_name="India Meteorological Department (IMD)",
            source_url="https://api.imd.gov.in/public/api_reference.html",
            original_text=None,
            methodology="Official IMD declaration only; never substituted by rainfall threshold.",
            uncertainty_note="IMD API credentials not configured; no official onset date fabricated.",
            provenance=prov,
        ),
        MonsoonBulletinRecord(
            bulletin_id="imd-withdrawal-unconfigured",
            bulletin_type="withdrawal",
            classification=ScientificClassification.INSUFFICIENT_DATA,
            declaration_status="NOT_CONFIGURED",
            region_name="Northwest India & All-India Withdrawal",
            announced_at_utc=None,
            effective_date=None,
            source_name="India Meteorological Department (IMD)",
            source_url="https://api.imd.gov.in/public/api_reference.html",
            original_text=None,
            methodology="Official IMD declaration only; never substituted by forecast estimate.",
            uncertainty_note="IMD API credentials not configured; no official withdrawal date fabricated.",
            provenance=prov,
        ),
    ]
