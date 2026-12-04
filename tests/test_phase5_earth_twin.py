"""Phase 5 Backend Tests — Earth Twin, Ocean, Air Quality (CPCB AQI), Nowcasting & Exposure."""
from __future__ import annotations

import asyncio

from backend.phase5_routes import register_phase5_routes
from backend.providers.cmems_ocean_adapter import CMEMSOceanAdapter
from backend.providers.cpcb_openaq_adapter import CPCBAndOpenAQAdapter, compute_cpcb_aqi, compute_cpcb_subindex
from backend.providers.nowcast_firms_adapter import NowcastAndFIRMSAdapter


def test_cpcb_indian_national_aqi_breakpoints_and_completeness_rules():
    # Exact breakpoint checks: PM2.5 = 30 -> 50 (Good), 60 -> 100 (Satisfactory), 90 -> 200 (Moderate)
    assert compute_cpcb_subindex("pm25", 30.0) == 50
    assert compute_cpcb_subindex("pm25", 60.0) == 100
    assert compute_cpcb_subindex("pm25", 90.0) == 200

    # Completeness rule 1: < 3 pollutants -> INSUFFICIENT_DATA
    res_two = compute_cpcb_aqi({"pm25": 45.0, "no2": 30.0})
    assert res_two["status"] == "INSUFFICIENT_DATA"
    assert res_two["aqi"] is None

    # Completeness rule 2: 3 pollutants WITHOUT PM2.5 or PM10 -> INSUFFICIENT_DATA
    res_no_pm = compute_cpcb_aqi({"no2": 50.0, "so2": 20.0, "co": 1.0})
    assert res_no_pm["status"] == "INSUFFICIENT_DATA"

    # Completeness rule 3: < 16h out of 24h drops that pollutant
    res_hours = compute_cpcb_aqi(
        {"pm25": 75.0, "no2": 50.0, "so2": 30.0},
        valid_hours_by_pollutant={"pm25": 12, "no2": 20, "so2": 20},
    )
    assert res_hours["status"] == "INSUFFICIENT_DATA"

    # Valid CPCB AQI calculation -> max(sub_indices)
    res_ok = compute_cpcb_aqi(
        {"pm25": 75.0, "no2": 50.0, "so2": 30.0},
        valid_hours_by_pollutant={"pm25": 20, "no2": 20, "so2": 20},
    )
    assert res_ok["status"] == "CALCULATED"
    assert res_ok["method"] == "MONSOONVERSE_CALCULATED_CPCB_METHOD"
    assert res_ok["prominent_pollutant"] == "pm25"
    assert res_ok["category"] == "Moderately Polluted"
    assert 140 <= res_ok["aqi"] <= 160


def test_cmems_ocean_openaq_outlier_and_firms_dedup():
    cmems = CMEMSOceanAdapter()
    ocean = cmems.parse_ocean_points(
        [{"valid_time_utc": "2026-11-29T00:00:00Z", "lat": 15.0, "lon": 70.0, "sst_c": 28.4, "significant_wave_height_m": 1.6}]
    )
    assert ocean[0].product_id == "GLOBAL_ANALYSISFORECAST_PHY_001_024"
    assert ocean[0].sst_c == 28.4

    aq = CPCBAndOpenAQAdapter()
    meas = aq.parse_measurements(
        [
            {"station_id": "S1", "station_name": "Delhi", "city": "Delhi", "state": "Delhi", "lat": 28.6, "lon": 77.2, "observed_at_utc": "2026-11-29T00:00:00Z", "pollutant": "pm25", "value": 9999.0},
        ],
        provider_id="openaq-v3",
    )
    assert meas[0].is_outlier_flagged is True

    firms = NowcastAndFIRMSAdapter()
    fires = firms.parse_firms_detections(
        [
            {"acq_time_utc": "2026-11-29T02:00:00Z", "lat": 21.1, "lon": 79.1, "frp_mw": 14.5},
            {"acq_time_utc": "2026-11-29T02:00:00Z", "lat": 21.1, "lon": 79.1, "frp_mw": 14.5},
        ]
    )
    assert len(fires) == 1
    assert "hotspot" in fires[0].disclaimer.lower()


def test_phase5_api_routes_asgi():
    from fastapi import FastAPI

    app = FastAPI()
    register_phase5_routes(app)

    async def _call(path: str) -> tuple[int, str]:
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
        return status_code, b"".join(chunks).decode("utf-8")

    for ep in [
        "/api/earth-twin/layers",
        "/api/earth-twin/live-cities.geojson",
        "/api/ocean/overview",
        "/api/air-quality/overview",
        "/api/nowcast/overview",
        "/api/exposure/overview",
    ]:
        code, body = asyncio.run(_call(ep))
        assert code == 200, f"{ep} returned {code}: {body}"
