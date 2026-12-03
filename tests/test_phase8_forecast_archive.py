from __future__ import annotations

import asyncio
import json
from datetime import date, datetime, timezone

import numpy as np

from backend.forecast_matcher import match_forecast_and_observation_records
from backend.phase8_contracts import ObservationReportingInterval, Phase8TrustState
from backend.providers.ghcn_observation_adapter import (
    INDIA_GHCN_STATIONS,
    classify_ghcn_reporting_interval,
    parse_ghcn_daily_csv,
)
from backend.providers.grib2_simple import DecodedGribMessage, sample_bilinear_point
from serve import app


def test_ghcn_harmonisation_flags_and_reporting_intervals():
    assert classify_ghcn_reporting_interval("H", "2", "t2m_max") == ObservationReportingInterval.SOURCE_INTERVAL_UNVERIFIED
    assert classify_ghcn_reporting_interval("H", "S", "t2m_max") == ObservationReportingInterval.SYNOPTIC_24H_PERIOD_VERIFIED
    assert classify_ghcn_reporting_interval("", "I", "t2m_max") == ObservationReportingInterval.LOCAL_STANDARD_DAY
    assert classify_ghcn_reporting_interval("A", "I", "tp") == ObservationReportingInterval.PARTIAL_DAY_ACCUMULATION
    assert classify_ghcn_reporting_interval("", "", "t2m_max") == ObservationReportingInterval.UNKNOWN_REPORTING_INTERVAL

    csv_text = (
        '"STATION","DATE","LATITUDE","LONGITUDE","ELEVATION","NAME","PRCP","PRCP_ATTRIBUTES","TMAX","TMAX_ATTRIBUTES"\n'
        '"IN009010100","2026-11-18","12.967","77.583","921.0","BANGALORE, IN","  100","H,,2","  288","H,,2"\n'
    )
    rows = parse_ghcn_daily_csv(
        csv_text,
        location_key="bengaluru",
        station_meta=INDIA_GHCN_STATIONS["bengaluru"],
        start_date=date(2026, 11, 18),
        end_date=date(2026, 11, 18),
    )
    assert len(rows) == 2
    assert rows[0]["mflag"] == "H"
    assert rows[0]["sflag"] == "2"
    assert rows[0]["reporting_interval"] == ObservationReportingInterval.SOURCE_INTERVAL_UNVERIFIED.value
    assert rows[0]["observed_at_utc"].hour == 0
    assert rows[0]["maturity_status"] in ("PROVISIONAL", "FINAL")


def test_bilinear_interpolation_and_automated_matching_gates():
    lats = np.array([12.75, 13.0, 13.25], dtype=np.float64)
    lons = np.array([77.25, 77.5, 77.75], dtype=np.float64)
    grid = np.array([[20.0, 22.0, 24.0], [22.0, 24.0, 26.0], [24.0, 26.0, 28.0]], dtype=np.float64)
    msg = DecodedGribMessage(
        discipline=0,
        category=0,
        parameter=0,
        level_type=103,
        ref_time_utc=datetime(2026, 11, 29, 0, 0, tzinfo=timezone.utc),
        lead_hours=24,
        valid_time_utc=datetime(2026, 11, 30, 0, 0, tzinfo=timezone.utc),
        lats=lats,
        lons=lons,
        grid=grid,
    )
    val, glat, glon = sample_bilinear_point(msg, 12.967, 77.583)
    assert val is not None and 24.0 < val < 25.0
    assert glat == 13.0 and glon == 77.5

    # Matching enforces single-cycle independence & rejects UNKNOWN_REPORTING_INTERVAL + MULTI_DAY_ACCUMULATION
    fcst_rows = []
    obs_rows = []
    for d in range(1, 23):
        vdate = f"2026-10-{d:02d}"
        # Two cycles for same day: 00z (primary) and 12z (must be excluded)
        fcst_rows.append(
            {
                "provider_id": "noaa-gfs",
                "model_id": "noaa-gfs-0p25",
                "cycle_label": "00z",
                "lead_hours": 24,
                "valid_time_utc": f"{vdate}T00:00:00Z",
                "accumulation_hours": 24,
                "station_id": "IN009010100",
                "grid_distance_km": 9.8,
                "variable": "tp",
                "value": 18.0,
                "unit": "mm",
            }
        )
        fcst_rows.append(
            {
                "provider_id": "noaa-gfs",
                "model_id": "noaa-gfs-0p25",
                "cycle_label": "12z",
                "lead_hours": 24,
                "valid_time_utc": f"{vdate}T12:00:00Z",
                "accumulation_hours": 24,
                "station_id": "IN009010100",
                "grid_distance_km": 9.8,
                "variable": "tp",
                "value": 99.0,
                "unit": "mm",
            }
        )
        obs_rows.append(
            {
                "station_id": "IN009010100",
                "valid_date": vdate,
                "variable": "tp",
                "value": 16.0,
                "unit": "mm",
                "quality_flag": "valid",
                "temporal_class": "observation",
                "reporting_interval": "SYNOPTIC_24H_PERIOD_VERIFIED",
                "maturity_status": "PROVISIONAL",
            }
        )

    res = match_forecast_and_observation_records(
        fcst_rows, obs_rows, model_id="noaa-gfs-0p25", variable="tp", lead_hours=24
    )
    assert res["matched_samples"] == 22
    assert res["trust_state"] == Phase8TrustState.PROVISIONAL_VERIFICATION.value
    assert res["rejected_breakdown"]["NON_PRIMARY_CYCLE_EXCLUDED"] == 22


def test_phase8_asgi_endpoints():
    async def _call(path: str) -> tuple[int, dict]:
        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": path,
            "raw_path": path.encode(),
            "query_string": b"",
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
        "/api/forecast-archive/overview",
        "/api/forecast-archive/series",
        "/api/verification/model-comparison",
    ]:
        code, body = asyncio.run(_call(ep))
        assert code == 200, f"{ep} returned {code}: {body}"
