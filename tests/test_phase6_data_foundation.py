from __future__ import annotations

import asyncio
import json
from datetime import date

import pytest

from backend.contracts import QualityFlag, TemporalClass
from backend.historical_ingestion import (
    HistoricalIngestionService,
    parse_nasa_power_daily_payload,
)
from backend.phase6_contracts import HistoricalIngestRequest, UnifiedProviderStatus
from backend.provider_registry import build_central_provider_registry
from backend.verification_engine import evaluate_forecast_pairs, haversine_km
from serve import app


def test_central_provider_registry_covers_all_12_providers_and_auth_states(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("CDSAPI_KEY", raising=False)
    monkeypatch.delenv("FIRMS_MAP_KEY", raising=False)
    monkeypatch.delenv("OPENAQ_API_KEY", raising=False)

    providers = build_central_provider_registry()
    assert len(providers) == 12
    by_id = {p.provider_id: p for p in providers}

    assert "nasa-power" in by_id
    assert by_id["nasa-power"].auth_required is False
    assert by_id["nasa-power"].health_status == UnifiedProviderStatus.HEALTHY

    assert by_id["copernicus-cds-era5"].auth_required is True
    assert by_id["copernicus-cds-era5"].credentials_configured is False
    assert by_id["copernicus-cds-era5"].health_status == UnifiedProviderStatus.ACCESS_REQUIRES_CREDENTIALS

    assert by_id["copernicus-cds-era5-land"].health_status == UnifiedProviderStatus.ACCESS_REQUIRES_CREDENTIALS


def test_nasa_power_parser_handles_missing_fill_and_sw_down_unit_conversion():
    sample_payload = {
        "properties": {
            "parameter": {
                "T2M": {"20261101": 28.45, "20261102": -999.0},
                "PRECTOTCORR": {"20261101": 12.34, "20261102": 0.0},
                "ALLSKY_SFC_SW_DWN": {"20261101": 10.0, "20261102": -999.0},
            }
        }
    }
    rows = parse_nasa_power_daily_payload(
        sample_payload,
        location_key="mumbai",
        lat=19.076,
        lon=72.8777,
        variables=["t2m", "tp", "sw_down"],
    )
    assert len(rows) == 6
    by_key = {(r["variable"], r["valid_date"]): r for r in rows}

    assert by_key[("t2m", "2026-11-01")]["value"] == 28.45
    assert by_key[("t2m", "2026-11-01")]["quality_flag"] == QualityFlag.VALID.value
    assert by_key[("t2m", "2026-11-01")]["temporal_class"] == TemporalClass.REANALYSIS.value

    assert by_key[("t2m", "2026-11-02")]["value"] is None
    assert by_key[("t2m", "2026-11-02")]["quality_flag"] == QualityFlag.MISSING.value

    # 10.0 MJ/m2/day * 11.574074 = 115.74 W/m2
    assert by_key[("sw_down", "2026-11-01")]["value"] == 115.74
    assert by_key[("sw_down", "2026-11-01")]["unit"] == "W/m2"
    assert by_key[("sw_down", "2026-11-02")]["quality_flag"] == QualityFlag.MISSING.value


def test_cds_era5_ingestion_enforces_credentials_gate(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("CDSAPI_KEY", raising=False)
    svc = HistoricalIngestionService()
    req = HistoricalIngestRequest(
        provider_id="copernicus-cds-era5",
        location_key="mumbai",
        start_date=date(2026, 10, 1),
        end_date=date(2026, 10, 10),
        variables=["t2m", "tp"],
    )
    result = svc.ingest_historical(req)
    assert result["status"] == "ACCESS_REQUIRES_CREDENTIALS"
    assert result["records_ingested"] == 0
    assert result["error_category"] == "CREDENTIALS_MISSING"


def test_verification_engine_rejects_reanalysis_and_enforces_sample_and_distance_gates():
    with pytest.raises(ValueError, match="TemporalClass.OBSERVATION"):
        evaluate_forecast_pairs(
            [],
            provider_id="open-meteo",
            model_id="ifs-hres",
            observation_source="nasa-power",
            observation_temporal_class=TemporalClass.REANALYSIS,
            location_key="mumbai",
            variable="t2m",
        )

    # Under 20 samples -> INSUFFICIENT_VERIFICATION_DATA
    small_pairs = [{"forecast_value": 30.0, "observed_value": 29.0, "distance_km": 5.0} for _ in range(19)]
    insufficient = evaluate_forecast_pairs(
        small_pairs,
        provider_id="open-meteo",
        model_id="ifs-hres",
        observation_source="imd-aws",
        observation_temporal_class=TemporalClass.OBSERVATION,
        location_key="mumbai",
        variable="t2m",
        lead_hours=24,
    )
    assert insufficient.status == "INSUFFICIENT_VERIFICATION_DATA"
    assert insufficient.matched_samples == 19
    assert insufficient.mae is None

    # 20 valid pairs within 50 km + 2 far pairs (> 50 km) excluded by spatial filter
    pairs = [
        {
            "forecast_value": 20.0 if i % 2 == 0 else 5.0,
            "observed_value": 18.0 if i % 2 == 0 else 4.0,
            "distance_km": 10.0,
        }
        for i in range(20)
    ] + [
        {"forecast_value": 99.0, "observed_value": 1.0, "distance_km": 75.0},
        {"forecast_value": 88.0, "observed_value": 2.0, "distance_km": 120.0},
    ]
    verified = evaluate_forecast_pairs(
        pairs,
        provider_id="open-meteo",
        model_id="ifs-hres",
        observation_source="imd-aws",
        observation_temporal_class=TemporalClass.OBSERVATION,
        location_key="mumbai",
        variable="tp",
        lead_hours=24,
        threshold_mm=15.6,
    )
    assert verified.status == "VERIFIED"
    assert verified.matched_samples == 20
    # 10 pairs have diff +2.0, 10 pairs have diff +1.0 -> bias = 1.5, mae = 1.5
    assert verified.mae == 1.5
    assert verified.bias == 1.5
    # All 10 heavy rain events (>= 15.6 mm) hit, 0 false alarms, 0 misses -> POD=1, FAR=0, CSI=1
    assert verified.pod == 1.0
    assert verified.far == 0.0
    assert verified.csi == 1.0
    assert haversine_km(19.076, 72.8777, 19.076, 72.8777) == pytest.approx(0.0, abs=1e-6)


def test_phase6_asgi_endpoints():
    async def _call(path: str, query: str = "") -> tuple[int, dict]:
        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": path,
            "raw_path": path.encode(),
            "query_string": query.encode(),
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

    code_prov, data_prov = asyncio.run(_call("/api/data-foundation/providers"))
    assert code_prov == 200
    assert data_prov["count"] == 12
    assert any(p["provider_id"] == "nasa-power" for p in data_prov["providers"])

    code_jobs, data_jobs = asyncio.run(_call("/api/historical/jobs"))
    assert code_jobs == 200
    assert "jobs" in data_jobs

    code_series, data_series = asyncio.run(
        _call("/api/historical/series", "location_key=mumbai&variable=t2m&aggregation=daily")
    )
    assert code_series == 200
    assert data_series["location_key"] == "mumbai"

    code_ver, ver = asyncio.run(
        _call("/api/verification/evaluate", "provider_id=open-meteo&model_id=ifs-hres&location_key=mumbai&variable=t2m")
    )
    assert code_ver == 200
    assert ver["status"] in ("INSUFFICIENT_VERIFICATION_DATA", "VERIFIED")
    assert ver["observation_source"] == "imd-aws-or-noaa-isd"
    assert ver["min_required_samples"] == 20
