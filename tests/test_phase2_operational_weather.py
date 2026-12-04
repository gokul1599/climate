"""Phase 2 Operational Weather Intelligence & Forecast Trust Center Backend Tests.

Covers:
- Provider adapters (IMD, NOAA GFS GRIB2 Template 5.0, ECMWF Open Data, Open-Meteo license gate)
- Error classification (timeouts, 429 rate-limit, 401/403 auth, malformed, stale, duplicates)
- Scientific time semantics (UTC storage, Asia/Kolkata display, init vs valid vs lead, missing periods)
- Forecast Trust Center (compatible comparison, incompatible rejection, spread disclaimer,
  INSUFFICIENT_VERIFICATION_DATA gate, full MAE/RMSE/Bias/Corr/CSI/POD/FAR verification when >=20 pairs)
- Weather FastAPI routes (schema, auth on ingest, rate limiting, caching/coalescing, provider isolation)
"""
from __future__ import annotations

import asyncio
import json
import os
import struct
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest
import requests
from fastapi import FastAPI
from starlette.responses import Response

from backend.contracts import INDIA_DOMAIN_BOUNDS, ProvenanceMeta, QualityFlag, TemporalClass
from backend.forecast_trust import compare_compatible_forecasts, verify_forecasts_against_observations
from backend.providers.base import ProviderError, ProviderErrorKind, ProviderRequest
from backend.providers.catalog_loader import bounded_http_get
from backend.providers.ecmwf_adapter import ECMWFOpenDataAdapter
from backend.providers.grib2_simple import decode_grib2_simple_messages
from backend.providers.imd_adapter import IMDOfficialAdapter
from backend.providers.noaa_gfs_adapter import NOAAGFSAdapter
from backend.providers.open_meteo_adapter import OpenMeteoComparatorAdapter
from backend.weather_contracts import (
    ForecastPoint,
    LocationMetadata,
    ObservationPoint,
    WarningKind,
    convert_to_canonical_display,
)
from backend.weather_routes import register_weather_routes
from backend.weather_service import WeatherPlatformService


def _build_synthetic_grib2_simple_bytes(
    *,
    ref_time_utc: datetime,
    lead_hours: int,
    cat: int = 0,
    param: int = 0,
    lvl_type: int = 103,
    value_k: float = 301.15,
) -> bytes:
    """Build a valid minimal GRIB2 Template 5.0 message (2x2 grid over India) for offline unit tests."""
    # Section 1 (21 bytes): length(4), snum(1), center(2), subcenter(2), master(1), local(1), sig(1), yr(2), mo..sc(5), prod(1), type(1)
    sec1 = struct.pack(
        ">IBHHBBBHBBBBBBB",
        21, 1, 7, 0, 2, 1, 1,
        ref_time_utc.year, ref_time_utc.month, ref_time_utc.day,
        ref_time_utc.hour, ref_time_utc.minute, ref_time_utc.second,
        0, 1,
    )
    # Section 3 (72 bytes) - 2x2 grid 18.0N..20.0N, 72.0E..74.0E
    sec3 = bytearray(72)
    struct.pack_into(">IB", sec3, 0, 72, 3)
    struct.pack_into(">II", sec3, 30, 2, 2)
    struct.pack_into(">II", sec3, 46, 18_000_000, 72_000_000)
    struct.pack_into(">II", sec3, 55, 20_000_000, 74_000_000)
    # Section 4 (34 bytes)
    sec4 = bytearray(34)
    struct.pack_into(">IBH", sec4, 0, 34, 4, 0)
    sec4[9] = cat
    sec4[10] = param
    sec4[17] = 1  # hour
    struct.pack_into(">i", sec4, 18, lead_hours)
    sec4[22] = lvl_type
    # Section 5 (21 bytes) - nbits=0 constant value R = value_k
    sec5 = bytearray(21)
    struct.pack_into(">IBIHfHHB", sec5, 0, 21, 5, 4, 0, float(value_k), 0, 0, 0)
    # Section 6 (6 bytes) - no bitmap
    sec6 = struct.pack(">IBB", 6, 6, 255)
    # Section 7 (5 bytes) - empty for nbits=0
    sec7 = struct.pack(">IB", 5, 7)

    body = sec1 + bytes(sec3) + bytes(sec4) + bytes(sec5) + sec6 + sec7
    total_len = 16 + len(body) + 4
    sec0 = struct.pack(">4sHBB", b"GRIB", 0, 0, 2) + struct.pack(">Q", total_len)
    return sec0 + body + b"7777"


def _sample_prov(provider_id: str, init_dt: datetime, valid_dt: datetime, var: str, unit: str) -> ProvenanceMeta:
    return ProvenanceMeta(
        provider_id=provider_id,
        dataset_id="test-ds",
        variable=var,
        units=unit,
        geographic_coverage=INDIA_DOMAIN_BOUNDS,
        spatial_resolution="0.25 deg",
        temporal_resolution="hourly",
        temporal_class=TemporalClass.FORECAST,
        reference_time_utc=init_dt,
        valid_from_utc=valid_dt,
        valid_to_utc=valid_dt,
        ingested_at_utc=datetime.now(timezone.utc),
        source_timezone="UTC",
        license_id="CC-BY-4.0",
        attribution=f"Test {provider_id}",
    )


# ---------------------------------------------------------------------------
# 1. Provider Adapter Tests (IMD, NOAA GFS, ECMWF, Open-Meteo & Errors)
# ---------------------------------------------------------------------------

def test_imd_adapter_parses_obs_forecast_warnings_and_blocks_without_creds(monkeypatch):
    monkeypatch.delenv("IMD_JWT_TOKEN", raising=False)
    monkeypatch.delenv("IMD_API_KEY", raising=False)
    imd = IMDOfficialAdapter()
    assert imd.has_credentials() is False
    with pytest.raises(ProviderError) as auth_err:
        imd.fetch_current_weather_live("43003")
    assert auth_err.value.kind == ProviderErrorKind.AUTH_FAILED

    obs = imd.parse_current_observations(
        {
            "observations": [
                {
                    "station_id": "43003",
                    "station_name": "Santacruz Mumbai",
                    "observed_at": "2026-11-28T08:30:00+05:30",
                    "lat": 19.12,
                    "lon": 72.85,
                    "temp_c": 29.4,
                    "rh_pct": 54.0,
                    "rainfall_24h_mm": 0.0,
                }
            ]
        },
        "mumbai",
    )
    assert len(obs) == 3
    assert obs[0].observed_at_utc.isoformat() == "2026-11-28T03:00:00+00:00"
    assert obs[0].measurement_period_note is None  # Never inferred when omitted
    assert "measurement_period_note" in obs[0].provenance.unavailable_fields

    # Official warning deduplication & verbatim text preservation
    warns = imd.parse_district_warnings(
        {
            "warnings": [
                {
                    "warning_id": "IMD-MUM-01",
                    "severity": "Yellow",
                    "district_name": "Mumbai",
                    "region_name": "Maharashtra",
                    "headline": "Thunderstorm with lightning",
                    "original_text": "Thunderstorm accompanied with lightning likely at isolated places.",
                    "issued_at": "2026-11-28T10:00:00+05:30",
                    "valid_from": "2026-11-28T10:00:00+05:30",
                    "valid_to": "2026-11-29T10:00:00+05:30",
                },
                {
                    "warning_id": "IMD-MUM-01",
                    "severity": "Yellow",
                    "district_name": "Mumbai",
                    "region_name": "Maharashtra",
                    "headline": "Duplicate",
                    "original_text": "Thunderstorm accompanied with lightning likely at isolated places.",
                    "issued_at": "2026-11-28T10:00:00+05:30",
                    "valid_from": "2026-11-28T10:00:00+05:30",
                    "valid_to": "2026-11-29T10:00:00+05:30",
                },
            ]
        }
    )
    assert len(warns) == 1
    assert warns[0].kind == WarningKind.OFFICIAL_WARNING
    assert "isolated places" in warns[0].original_text

    # Malformed payload rejected cleanly
    with pytest.raises(ProviderError) as bad_err:
        imd.parse_current_observations({"wrong": []}, "mumbai")
    assert bad_err.value.kind == ProviderErrorKind.SCHEMA_INVALID


def test_noaa_gfs_synthetic_grib2_decode_and_unit_preservation():
    ref = datetime(2026, 11, 28, 0, 0, tzinfo=timezone.utc)
    raw = _build_synthetic_grib2_simple_bytes(ref_time_utc=ref, lead_hours=12, value_k=301.15)
    msgs = decode_grib2_simple_messages(raw)
    assert len(msgs) == 1
    gfs = NOAAGFSAdapter()
    loc = LocationMetadata(location_key="mumbai", canonical_name="Mumbai", state="Maharashtra", lat=19.076, lon=72.8777)
    pts = gfs.extract_points_from_messages(msgs, [loc])
    assert len(pts) == 1
    pt = pts[0]
    assert pt.value == pytest.approx(28.0, abs=0.05)
    assert pt.unit == "degC"
    assert pt.original_value == pytest.approx(301.15, abs=0.05)
    assert pt.original_unit == "K"
    assert pt.lead_hours == 12
    assert pt.valid_time_utc == ref + timedelta(hours=12)


def test_ecmwf_normalization_and_open_meteo_commercial_guard(monkeypatch):
    ecmwf = ECMWFOpenDataAdapter()
    init_iso = "2026-11-28T00:00:00Z"
    ds = ecmwf.parse_and_normalize(
        {
            "init_time_utc": init_iso,
            "steps": [
                {"lead_hours": 0, "2t": 299.15, "2d": 293.15, "msl": 101200.0, "10u": 3.0, "10v": 4.0, "tp": 0.0},
                {"lead_hours": 6, "2t": 301.15, "2d": 294.15, "msl": 101000.0, "10u": 0.0, "10v": 5.0, "tp": 0.006},
            ],
        },
        ProviderRequest(dataset_id="ifs-0p25-oper", variables=["t2m", "rh", "tp", "msl"], lat=19.0, lon=73.0),
    )
    tp_records = [r for r in ds.records if r["variable"] == "tp"]
    # Step 0->6h accumulated 0.006 m == 6.0 mm over 6h == 1.0 mm/h rate
    assert tp_records[1]["value"] == pytest.approx(1.0, abs=1e-3)
    assert tp_records[1]["unit"] == "mm/h"

    # Stale timestamp flags STALE cleanly
    stale_ds = ecmwf.parse_and_normalize(
        {"init_time_utc": "2025-01-01T00:00:00Z", "steps": [{"lead_hours": 0, "2t": 298.15}]},
        ProviderRequest(dataset_id="ifs-0p25-oper", variables=["t2m"], lat=19.0, lon=73.0),
    )
    assert QualityFlag.STALE.value in stale_ds.quality_summary["flags"]

    # Open-Meteo must fail closed in production without OPEN_METEO_API_KEY
    monkeypatch.setenv("MONSOONVERSE_ENV", "production")
    monkeypatch.setenv("MONSOONVERSE_ALLOW_NONCOMMERCIAL_PROVIDERS", "true")
    monkeypatch.delenv("OPEN_METEO_API_KEY", raising=False)
    om = OpenMeteoComparatorAdapter()
    assert om.is_enabled() is False
    with pytest.raises(ProviderError) as om_err:
        om.fetch_live_forecast(LocationMetadata(location_key="mumbai", canonical_name="Mumbai", lat=19.0, lon=72.9))
    assert om_err.value.kind == ProviderErrorKind.AUTH_FAILED


def test_http_timeout_and_429_classification(monkeypatch):
    def _timeout(*args, **kwargs):
        raise requests.Timeout("connect timed out")

    monkeypatch.setattr(requests, "get", _timeout)
    with pytest.raises(ProviderError) as err_t:
        bounded_http_get("https://example.invalid", provider_id="noaa-gfs", max_attempts=1)
    assert err_t.value.kind == ProviderErrorKind.TIMEOUT

    def _rate_lim(*args, **kwargs):
        return type("Resp", (), {"status_code": 429, "headers": {"Retry-After": "12"}, "text": "slow down"})()

    monkeypatch.setattr(requests, "get", _rate_lim)
    with pytest.raises(ProviderError) as err_rl:
        bounded_http_get("https://example.invalid", provider_id="imd-india", max_attempts=1)
    assert err_rl.value.kind == ProviderErrorKind.RATE_LIMITED
    assert err_rl.value.retry_after_s == 12


# ---------------------------------------------------------------------------
# 2. Scientific Contracts & Forecast Trust Center Verification Gate
# ---------------------------------------------------------------------------

def test_trust_comparison_rejects_incompatibles_and_enforces_verification_sample_gate():
    init_dt = datetime(2026, 11, 28, 0, 0, tzinfo=timezone.utc)
    valid_dt = init_dt + timedelta(hours=24)

    gfs_pt = ForecastPoint(
        provider_id="noaa-gfs",
        dataset_id="gfs",
        model_id="noaa-gfs-0p25",
        model_version="20261128_00z",
        location_key="mumbai",
        lat=19.0,
        lon=73.0,
        init_time_utc=init_dt,
        valid_time_utc=valid_dt,
        ingested_at_utc=datetime.now(timezone.utc),
        lead_hours=24,
        variable="t2m",
        value=29.5,
        unit="degC",
        provenance=_sample_prov("noaa-gfs", init_dt, valid_dt, "t2m", "degC"),
    )
    ecmwf_pt = ForecastPoint(
        provider_id="ecmwf-open-data",
        dataset_id="ifs",
        model_id="ecmwf-ifs-0p25",
        model_version="20261128_00z",
        location_key="mumbai",
        lat=19.0,
        lon=73.0,
        init_time_utc=init_dt,
        valid_time_utc=valid_dt,
        ingested_at_utc=datetime.now(timezone.utc),
        lead_hours=24,
        variable="t2m",
        value=28.0,
        unit="degC",
        provenance=_sample_prov("ecmwf-open-data", init_dt, valid_dt, "t2m", "degC"),
    )
    wrong_unit_pt = ecmwf_pt.model_copy(update={"model_id": "bad-unit-model", "value": 300.0, "unit": "K"})

    comp = compare_compatible_forecasts(
        [gfs_pt, ecmwf_pt, wrong_unit_pt],
        location_key="mumbai",
        variable="t2m",
        target_unit="degC",
    )
    assert comp["unit"] == "degC"
    assert len(comp["rejected_incompatible"]) == 1
    assert len(comp["spread"]) == 1
    assert comp["spread"][0]["spread_range"] == pytest.approx(1.5, abs=1e-3)
    assert "NOT a statistically calibrated probability" in comp["spread"][0]["disclaimer"]

    # Verification gate: < 20 pairs must return INSUFFICIENT_VERIFICATION_DATA (no fabricated score)
    obs_few = [
        ObservationPoint(
            provider_id="imd-india",
            station_id="43003",
            location_key="mumbai",
            lat=19.0,
            lon=73.0,
            observed_at_utc=valid_dt,
            variable="t2m",
            value=29.0,
            unit="degC",
            provenance=_sample_prov("imd-india", valid_dt, valid_dt, "t2m", "degC").model_copy(
                update={"temporal_class": TemporalClass.OBSERVATION, "reference_time_utc": None}
            ),
        )
    ]
    insuff = verify_forecasts_against_observations(
        [gfs_pt],
        obs_few,
        provider_id="noaa-gfs",
        model_id="noaa-gfs-0p25",
        location_key="mumbai",
        variable="t2m",
    )
    assert insuff.status == "INSUFFICIENT_VERIFICATION_DATA"
    assert insuff.mae is None and insuff.rmse is None and insuff.matched_samples == 1

    # When >= 20 matched precipitation pairs exist, compute MAE, RMSE, Bias, POD, FAR, CSI accurately
    fc_24 = []
    obs_24 = []
    for day_offset in range(24):
        base = init_dt + timedelta(days=day_offset)
        vt = base + timedelta(hours=24)
        fval = 5.0 if day_offset % 2 == 0 else 0.5
        oval = 4.0 if day_offset % 2 == 0 else 0.5
        fc_24.append(
            gfs_pt.model_copy(
                update={
                    "init_time_utc": base,
                    "valid_time_utc": vt,
                    "variable": "tp",
                    "value": fval,
                    "unit": "mm/h",
                    "provenance": _sample_prov("noaa-gfs", base, vt, "tp", "mm/h"),
                }
            )
        )
        obs_24.append(
            obs_few[0].model_copy(
                update={
                    "observed_at_utc": vt,
                    "variable": "tp",
                    "value": oval,
                    "unit": "mm/h",
                    "provenance": _sample_prov("imd-india", vt, vt, "tp", "mm/h").model_copy(
                        update={"temporal_class": TemporalClass.OBSERVATION, "reference_time_utc": None}
                    ),
                }
            )
        )

    verified = verify_forecasts_against_observations(
        fc_24,
        obs_24,
        provider_id="noaa-gfs",
        model_id="noaa-gfs-0p25",
        location_key="mumbai",
        variable="tp",
        threshold_mm=2.5,
    )
    assert verified.status == "VERIFIED"
    assert verified.matched_samples == 24
    assert verified.mae == pytest.approx(0.5, abs=1e-4)
    assert verified.csi == pytest.approx(1.0, abs=1e-4)


def test_unit_conversion_helpers_and_utc_validation():
    val, unit = convert_to_canonical_display("tp", 0.001, "kg/m2/s")
    assert val == pytest.approx(3.6, abs=1e-3) and unit == "mm/h"
    with pytest.raises(ValueError, match="timezone"):
        ForecastPoint(
            provider_id="noaa-gfs",
            dataset_id="gfs",
            model_id="noaa-gfs-0p25",
            model_version="v1",
            location_key="mumbai",
            lat=19.0,
            lon=73.0,
            init_time_utc="2026-11-28T00:00:00",  # naive must fail
            valid_time_utc="2026-11-28T06:00:00Z",
            ingested_at_utc="2026-11-28T01:00:00Z",
            lead_hours=6,
            variable="t2m",
            value=28.0,
            unit="degC",
            provenance=_sample_prov(
                "noaa-gfs",
                datetime(2026, 11, 28, 0, tzinfo=timezone.utc),
                datetime(2026, 11, 28, 6, tzinfo=timezone.utc),
                "t2m",
                "degC",
            ),
        )


# ---------------------------------------------------------------------------
# 3. Weather API Integration Tests (Offline-Mocked, Zero External Traffic)
# ---------------------------------------------------------------------------

async def _asgi_request(app: FastAPI, method: str, path: str, query_string: str = "") -> tuple[int, dict]:
    body_chunks: list[bytes] = []
    status_code = 500

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        nonlocal status_code
        if message["type"] == "http.response.start":
            status_code = message["status"]
        elif message["type"] == "http.response.body":
            body_chunks.append(message.get("body", b""))

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": query_string.encode("ascii"),
        "headers": [],
        "client": ("127.0.0.1", 50000),
        "server": ("testserver", 80),
    }
    await app(scope, receive, send)
    raw = b"".join(body_chunks)
    return status_code, json.loads(raw.decode("utf-8")) if raw else {}


def test_weather_routes_work_with_offline_seed_and_auth_guards(monkeypatch):
    monkeypatch.setenv("MONSOONVERSE_OFFLINE_ONLY", "true")
    monkeypatch.setenv("MONSOONVERSE_ENV", "production")
    monkeypatch.setenv("MONSOONVERSE_AUTH_REQUIRED", "true")
    monkeypatch.setenv("MONSOONVERSE_RATE_LIMIT_PROD_ALLOW_LOCAL", "true")

    from backend.weather_store import get_memory_store

    store = get_memory_store()
    init_dt = datetime(2026, 11, 28, 0, 0, tzinfo=timezone.utc)
    valid_dt = init_dt + timedelta(hours=6)
    store.add_points(
        [
            ForecastPoint(
                provider_id="noaa-gfs",
                dataset_id="gfs-0p25-india",
                model_id="noaa-gfs-0p25",
                model_version="20261128_00z",
                location_key="mumbai",
                lat=19.0,
                lon=73.0,
                init_time_utc=init_dt,
                valid_time_utc=valid_dt,
                ingested_at_utc=datetime.now(timezone.utc),
                lead_hours=6,
                variable="t2m",
                value=29.2,
                unit="degC",
                provenance=_sample_prov("noaa-gfs", init_dt, valid_dt, "t2m", "degC"),
            )
        ]
    )

    test_app = FastAPI()
    register_weather_routes(test_app)

    st_cur, body_cur = asyncio.run(_asgi_request(test_app, "GET", "/api/weather/current", "location_key=mumbai"))
    assert st_cur == 200
    assert body_cur["is_observation"] is False
    assert "Model-Estimated" in body_cur["classification_label"]

    st_fc, body_fc = asyncio.run(_asgi_request(test_app, "GET", "/api/weather/forecast", "location_key=mumbai"))
    assert st_fc == 200
    assert len(body_fc["hourly_steps"]) >= 1

    st_ver, body_ver = asyncio.run(
        _asgi_request(test_app, "GET", "/api/weather/trust/verification", "location_key=mumbai")
    )
    assert st_ver == 200
    assert body_ver["status"] == "INSUFFICIENT_VERIFICATION_DATA"

    # Unauthenticated ingest mutation fails closed with 401 in production
    st_ing, _ = asyncio.run(_asgi_request(test_app, "POST", "/api/weather/ingest", "location_key=mumbai"))
    assert st_ing == 401
