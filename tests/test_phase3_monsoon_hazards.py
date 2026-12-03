"""Phase 3 Backend Scientific & API Tests — Monsoon Intelligence & Extreme Event Intelligence."""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import pytest

from backend.contracts import TemporalClass
from backend.extreme_events import (
    UnifiedHazardEngine,
    build_model_rainfall_signal_event,
    classify_imd_24h_rainfall,
    classify_imd_cold_day,
    classify_imd_coldwave,
    classify_imd_heatwave,
    compute_spi_gamma,
    sort_cyclone_track_chronologically,
)
from backend.monsoon_contracts import (
    CycloneTrackPoint,
    EventLifecycleState,
    HazardCategory,
    HazardEventRecord,
    ScientificClassification,
)
from backend.monsoon_routes import register_monsoon_routes
from backend.monsoon_science import (
    aggregate_area_weighted_rainfall,
    aggregate_selected_city_sample_mean,
    assess_active_break_spells,
    build_unconfigured_imd_onset_withdrawal_bulletins,
    compute_ivt_from_pressure_levels,
    compute_rainfall_anomaly,
    compute_specific_humidity_kg_kg,
    compute_vapor_pressure_hpa,
)


def test_onset_withdrawal_never_fabricates_official_imd_dates():
    bulletins = build_unconfigured_imd_onset_withdrawal_bulletins()
    assert len(bulletins) == 2
    for b in bulletins:
        assert b.classification == ScientificClassification.INSUFFICIENT_DATA
        assert b.declaration_status == "NOT_CONFIGURED"
        assert b.effective_date is None
        assert b.announced_at_utc is None


def test_area_weighted_rainfall_uses_cos_lat_and_reports_coverage():
    # Equator (lat=0, cos=1.0) vs 60N (cos=0.5)
    samples = [
        {"lat": 0.0, "precip_mm": 100.0},
        {"lat": 60.0, "precip_mm": 40.0},
    ]
    rec = aggregate_area_weighted_rainfall(
        samples,
        region_key="test_reg",
        region_name="Test Region",
        region_type="subdivision",
        period_kind="daily",
        period_start="2026-11-28",
        period_end="2026-11-28",
        expected_samples=4,
        temporal_accumulation_rule="24h sum",
        classification=ScientificClassification.MODEL_FORECAST,
        source_name="NOAA GFS",
        provider_id="noaa-gfs",
        temporal_class=TemporalClass.FORECAST,
    )
    # Weighted mean = (100*1.0 + 40*0.5) / (1.0 + 0.5) = 120 / 1.5 = 80.0
    assert rec.area_weighted_mm == pytest.approx(80.0, abs=0.05)
    assert rec.valid_samples == 2
    assert rec.expected_samples == 4
    assert rec.missing_coverage_pct == pytest.approx(50.0, abs=0.01)


def test_area_weighted_rainfall_empty_returns_insufficient_data():
    rec = aggregate_area_weighted_rainfall(
        [],
        region_key="empty",
        region_name="Empty",
        region_type="state",
        period_kind="daily",
        period_start="2026-11-28",
        period_end="2026-11-28",
        expected_samples=3,
        temporal_accumulation_rule="24h sum",
        classification=ScientificClassification.MODEL_FORECAST,
        source_name="NOAA GFS",
        provider_id="noaa-gfs",
        temporal_class=TemporalClass.FORECAST,
    )
    assert rec.area_weighted_mm is None
    assert rec.classification == ScientificClassification.INSUFFICIENT_DATA
    assert rec.missing_coverage_pct == 100.0


def test_rainfall_anomaly_gates_missing_baseline_and_computes_when_valid():
    missing = compute_rainfall_anomaly(
        region_key="west_coast",
        region_name="West Coast",
        region_type="subdivision",
        calendar_interval="2026-06",
        observed_or_forecast_mm=320.0,
        climatology_normal_mm=None,
        climatology_std_mm=None,
        sample_years=0,
        baseline_period=None,
        historical_dataset=None,
        sample_coverage_pct=100.0,
        provider_id="monsoonverse",
        temporal_class=TemporalClass.REANALYSIS,
    )
    assert missing.classification == ScientificClassification.INSUFFICIENT_DATA
    assert missing.absolute_departure_mm is None
    assert missing.percentage_departure is None

    valid = compute_rainfall_anomaly(
        region_key="west_coast",
        region_name="West Coast",
        region_type="subdivision",
        calendar_interval="2026-06",
        observed_or_forecast_mm=300.0,
        climatology_normal_mm=250.0,
        climatology_std_mm=50.0,
        sample_years=30,
        baseline_period="1991-2020",
        historical_dataset="IMD-0p25-Gridded",
        sample_coverage_pct=100.0,
        provider_id="imd-india",
        temporal_class=TemporalClass.REANALYSIS,
    )
    assert valid.classification == ScientificClassification.DERIVED_INDICATOR
    assert valid.absolute_departure_mm == 50.0
    assert valid.percentage_departure == 20.0
    assert valid.standardized_anomaly == 1.0


def test_active_break_methodology_and_persistence_gate():
    # Outside July-August peak monsoon -> INSUFFICIENT_DATA
    off_season = assess_active_break_spells([1.5, 1.5, 1.5], is_peak_monsoon_july_august=False)
    assert off_season.status == "INSUFFICIENT_DATA"

    insufficient = assess_active_break_spells([1.2, 1.4], is_peak_monsoon_july_august=True)
    assert insufficient.status == "INSUFFICIENT_DATA"
    assert insufficient.is_official_imd_declaration is False

    # Boundary: exactly +1.0 is NOT > +1.0
    boundary = assess_active_break_spells([1.0, 1.0, 1.0], is_peak_monsoon_july_august=True)
    assert boundary.status == "NORMAL"

    active = assess_active_break_spells([0.5, 1.1, 1.3, 1.5], is_peak_monsoon_july_august=True)
    assert active.status == "ACTIVE"
    assert active.consecutive_days_observed == 3
    assert active.is_official_imd_declaration is False

    brk = assess_active_break_spells([-1.2, -1.5, -1.1], is_peak_monsoon_july_august=True)
    assert brk.status == "BREAK"
    assert brk.consecutive_days_observed == 3


def test_selected_city_sample_mean_unweighted_and_analytical_ivt():
    rec = aggregate_selected_city_sample_mean(
        [{"precip_mm": 10.0}, {"precip_mm": 20.0}, {"precip_mm": 30.0}],
        region_key="test_cities",
        region_name="Test Cities",
        region_type="selected_city_sample",
        period_kind="forecast_horizon",
        period_start="2026-11-28",
        period_end="2026-12-03",
        expected_samples=4,
        temporal_accumulation_rule="5-day forecast",
        classification=ScientificClassification.MODEL_FORECAST,
        source_name="NOAA GFS",
        provider_id="noaa-gfs",
        temporal_class=TemporalClass.FORECAST,
    )
    assert rec.area_weighted_mm == 20.0
    assert "SELECTED_CITY_SAMPLE_MEAN" in rec.spatial_aggregation_method
    assert rec.missing_coverage_pct == 25.0

    # Analytical IVT: q=0.01, u=10, v=0 across 1000..700 hPa (dp=30000 Pa) => 300/9.80665 = 30.591 -> 305.91
    now = datetime.now(timezone.utc)
    ivt_exact = compute_ivt_from_pressure_levels(
        [
            {"p_hpa": 1000, "q_kg_kg": 0.01, "u_ms": 10.0, "v_ms": 0.0},
            {"p_hpa": 850, "q_kg_kg": 0.01, "u_ms": 10.0, "v_ms": 0.0},
            {"p_hpa": 700, "q_kg_kg": 0.01, "u_ms": 10.0, "v_ms": 0.0},
        ],
        region_key="analytical",
        valid_time_utc=now,
        provider_id="ecmwf-open-data",
    )
    assert ivt_exact.value == pytest.approx(305.91, abs=0.05)


def test_imd_boundaries_coastal_cold_day_and_spi_constant_series():
    assert classify_imd_24h_rainfall(64.4) == "MODERATE"
    assert classify_imd_24h_rainfall(64.5) == "HEAVY"
    assert classify_imd_24h_rainfall(115.5) == "HEAVY"
    assert classify_imd_24h_rainfall(115.6) == "VERY_HEAVY"
    assert classify_imd_24h_rainfall(204.4) == "VERY_HEAVY"
    assert classify_imd_24h_rainfall(204.5) == "EXTREMELY_HEAVY"

    # Coastal heatwave & hills heatwave
    assert classify_imd_heatwave(36.9, 32.0, terrain_type="coastal")["category"] == "NONE"
    assert classify_imd_heatwave(37.0, 32.5, terrain_type="coastal")["category"] == "HEATWAVE"
    assert classify_imd_heatwave(30.0, 23.5, terrain_type="hills")["category"] == "SEVERE_HEATWAVE"

    # Coastal cold wave
    assert classify_imd_coldwave(15.0, 19.5, terrain_type="coastal")["category"] == "COLD_WAVE"
    assert classify_imd_coldwave(15.1, 20.5, terrain_type="coastal")["category"] == "NONE"

    # Cold day
    assert classify_imd_cold_day(14.0, 18.5, 8.0, terrain_type="plains")["category"] == "COLD_DAY"
    assert classify_imd_cold_day(12.0, 18.5, 8.0, terrain_type="plains")["category"] == "SEVERE_COLD_DAY"
    assert classify_imd_cold_day(14.0, 18.5, 11.0, terrain_type="plains")["category"] == "NONE"

    # SPI constant series & all-zero series
    spi_const = compute_spi_gamma([100.0] * 35, 100.0, accumulation_months=1)
    assert spi_const["status"] == "INSUFFICIENT_DATA"
    spi_zero = compute_spi_gamma([0.0] * 35, 0.0, accumulation_months=1)
    assert spi_zero["status"] == "INSUFFICIENT_DATA"


def test_ivt_requires_pressure_levels_and_computes_trapezoidal_integral():
    now = datetime.now(timezone.utc)
    # Surface-only (<3 levels) must refuse to fabricate IVT
    missing = compute_ivt_from_pressure_levels(
        [{"p_hpa": 1000, "q_kg_kg": 0.015, "u_ms": 5.0, "v_ms": 2.0}],
        region_key="mumbai",
        valid_time_utc=now,
        provider_id="noaa-gfs",
    )
    assert missing.classification == ScientificClassification.INSUFFICIENT_DATA
    assert missing.value is None

    # 3 pressure levels: 1000, 850, 700 hPa
    e_hpa = compute_vapor_pressure_hpa(28.0, 80.0)
    q_sfc = compute_specific_humidity_kg_kg(e_hpa, 1000.0)
    assert 0.015 < q_sfc < 0.025

    ivt = compute_ivt_from_pressure_levels(
        [
            {"p_hpa": 1000, "q_kg_kg": 0.018, "u_ms": 8.0, "v_ms": 0.0},
            {"p_hpa": 850, "q_kg_kg": 0.012, "u_ms": 14.0, "v_ms": 0.0},
            {"p_hpa": 700, "q_kg_kg": 0.006, "u_ms": 10.0, "v_ms": 0.0},
        ],
        region_key="mumbai",
        valid_time_utc=now,
        provider_id="ecmwf-open-data",
    )
    assert ivt.classification == ScientificClassification.DERIVED_INDICATOR
    assert ivt.value is not None and ivt.value > 200.0
    assert ivt.pressure_levels_hpa == [1000, 850, 700]


def test_imd_rainfall_heatwave_coldwave_and_spi_gates():
    assert classify_imd_24h_rainfall(64.5) == "HEAVY"
    assert classify_imd_24h_rainfall(115.6) == "VERY_HEAVY"
    assert classify_imd_24h_rainfall(204.5) == "EXTREMELY_HEAVY"

    hw_abs = classify_imd_heatwave(45.5, None, terrain_type="plains")
    assert hw_abs["category"] == "HEATWAVE"
    hw_dep = classify_imd_heatwave(42.0, 35.0, terrain_type="plains")
    assert hw_dep["category"] == "SEVERE_HEATWAVE"
    hw_missing = classify_imd_heatwave(41.0, None, terrain_type="plains")
    assert hw_missing["category"] == "INSUFFICIENT_DATA"

    cw_abs = classify_imd_coldwave(3.5, None, terrain_type="plains")
    assert cw_abs["category"] == "COLD_WAVE"
    cw_dep = classify_imd_coldwave(8.0, 15.0, terrain_type="plains")
    assert cw_dep["category"] == "SEVERE_COLD_WAVE"

    spi_short = compute_spi_gamma([100.0] * 10, 80.0, accumulation_months=1)
    assert spi_short["status"] == "INSUFFICIENT_DATA"
    assert spi_short["spi"] is None

    # 30 years of varied seasonal totals
    hist_30 = [150.0 + (i % 10) * 15.0 for i in range(30)]
    spi_valid = compute_spi_gamma(hist_30, 120.0, accumulation_months=1)
    assert spi_valid["status"] == "COMPUTED"
    assert spi_valid["spi"] is not None and spi_valid["spi"] < 0.0


def test_unified_hazard_engine_dedupe_history_and_expiry():
    now = datetime.now(timezone.utc)
    engine = UnifiedHazardEngine()
    ev1 = build_model_rainfall_signal_event(
        location_key="mumbai",
        location_name="Mumbai",
        region_name="Maharashtra",
        rain_24h_mm=72.0,
        valid_from_utc=now,
        valid_to_utc=now + timedelta(hours=24),
        issue_time_utc=now,
        provider_id="noaa-gfs",
    )
    assert ev1 is not None
    assert ev1.is_official is False
    assert ev1.classification == ScientificClassification.EXPERIMENTAL_RISK

    engine.upsert_event(ev1)
    # Escalate severity on same dedupe_key -> must preserve history, not delete prior severity
    ev2 = ev1.model_copy(
        update={"severity": "VERY_HEAVY", "updated_at_utc": now + timedelta(hours=1)}
    )
    updated = engine.upsert_event(ev2)
    assert len(engine.list_events()) == 1
    assert updated.severity == "VERY_HEAVY"
    assert len(updated.history) == 2
    assert updated.history[0].severity == "HEAVY"
    assert updated.history[1].severity == "VERY_HEAVY"

    # Expire after valid_to_utc
    expired = engine.expire_stale_events(now + timedelta(hours=25))
    assert expired == 1
    assert engine.list_events()[0].lifecycle_state == EventLifecycleState.EXPIRED


def test_cyclone_track_chronological_ordering():
    t0 = datetime(2026, 11, 28, 0, 0, tzinfo=timezone.utc)
    pts = [
        CycloneTrackPoint(
            point_type="FORECAST_POSITION",
            valid_time_utc=t0 + timedelta(hours=12),
            lat=14.5,
            lon=83.0,
            classification=ScientificClassification.OFFICIAL_SOURCE,
        ),
        CycloneTrackPoint(
            point_type="OBSERVED_POSITION",
            valid_time_utc=t0,
            lat=13.2,
            lon=84.1,
            classification=ScientificClassification.OFFICIAL_SOURCE,
        ),
    ]
    ordered = sort_cyclone_track_chronologically(pts)
    assert ordered[0].valid_time_utc < ordered[1].valid_time_utc


def test_phase3_api_routes_asgi():
    from fastapi import FastAPI

    app = FastAPI()
    register_monsoon_routes(app)

    async def _call(path: str) -> tuple[int, dict]:
        import json

        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": path.split("?")[0],
            "raw_path": path.split("?")[0].encode(),
            "query_string": (path.split("?")[1] if "?" in path else "").encode(),
            "headers": [],
            "client": ("127.0.0.1", 12345),
            "server": ("127.0.0.1", 8000),
        }
        status_code = 500
        chunks: list[bytes] = []

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(msg):
            nonlocal status_code
            if msg["type"] == "http.response.start":
                status_code = msg["status"]
            elif msg["type"] == "http.response.body":
                chunks.append(msg.get("body", b""))

        await app(scope, receive, send)
        return status_code, json.loads(b"".join(chunks).decode("utf-8"))

    for ep in [
        "/api/monsoon/overview?location_key=mumbai",
        "/api/monsoon/onset-withdrawal",
        "/api/monsoon/rainfall-distribution",
        "/api/monsoon/anomalies",
        "/api/monsoon/active-break",
        "/api/monsoon/moisture-circulation?location_key=mumbai",
        "/api/monsoon/evidence-package?region_key=west_coast",
        "/api/hazards/summary",
        "/api/hazards/events",
        "/api/hazards/cyclones",
    ]:
        code, payload = asyncio.run(_call(ep))
        assert code == 200, f"{ep} returned {code}: {payload}"
