from __future__ import annotations

import asyncio
import json
from pathlib import Path

from backend.forecast_matcher import match_forecast_and_observation_records
from backend.phase8_contracts import ObservationReportingInterval, Phase8TrustState
from backend.providers.ghcn_observation_adapter import classify_ghcn_reporting_interval
from backend.worker_scheduler import acquire_worker_lock, get_storage_durability_status, release_worker_lock
from serve import app


def test_ssod_v2_and_partial_day_classification_correction():
    # SFLAG=2 (SSOD v2) must be SOURCE_INTERVAL_UNVERIFIED per Phase 9.1 audit
    assert classify_ghcn_reporting_interval("H", "2", "t2m_max") == ObservationReportingInterval.SOURCE_INTERVAL_UNVERIFIED
    # SFLAG=S (GSOD) is SYNOPTIC_24H_PERIOD_VERIFIED
    assert classify_ghcn_reporting_interval("H", "S", "t2m_max") == ObservationReportingInterval.SYNOPTIC_24H_PERIOD_VERIFIED
    # MFLAG=A for PRCP is 6-hour partial-day precipitation, NOT multi-day
    assert classify_ghcn_reporting_interval("A", "I", "tp") == ObservationReportingInterval.PARTIAL_DAY_ACCUMULATION

    # Matching must reject SOURCE_INTERVAL_UNVERIFIED
    fcst = [
        {
            "provider_id": "noaa-gfs",
            "model_id": "noaa-gfs-0p25",
            "cycle_label": "00z",
            "lead_hours": 24,
            "valid_time_utc": "2026-11-18T00:00:00Z",
            "station_id": "IN009010100",
            "grid_distance_km": 9.8,
            "variable": "t2m_max",
            "value": 29.0,
            "unit": "degC",
        }
    ]
    obs = [
        {
            "station_id": "IN009010100",
            "valid_date": "2026-11-18",
            "variable": "t2m_max",
            "value": 28.8,
            "unit": "degC",
            "quality_flag": "valid",
            "temporal_class": "observation",
            "reporting_interval": ObservationReportingInterval.SOURCE_INTERVAL_UNVERIFIED.value,
            "maturity_status": "PROVISIONAL",
        }
    ]
    res = match_forecast_and_observation_records(fcst, obs, model_id="noaa-gfs-0p25", variable="t2m_max", lead_hours=24)
    assert res["matched_samples"] == 0
    assert res["trust_state"] == Phase8TrustState.SOURCE_INTERVAL_UNVERIFIED.value
    assert res["rejected_breakdown"]["SOURCE_INTERVAL_UNVERIFIED"] == 1


def test_worker_lock_storage_durability_and_dockerfile():
    assert Path("Dockerfile.worker").exists()
    assert "libeccodes0" in Path("Dockerfile.worker").read_text(encoding="utf-8")

    # DB lock prevents simultaneous execution by two workers
    lock_key = "test-phase9-lock"
    assert acquire_worker_lock(lock_key, "worker-a", ttl_seconds=60) is True
    assert acquire_worker_lock(lock_key, "worker-b", ttl_seconds=60) is False
    release_worker_lock(lock_key, "worker-a")
    assert acquire_worker_lock(lock_key, "worker-b", ttl_seconds=60) is True
    release_worker_lock(lock_key, "worker-b")

    st = get_storage_durability_status()
    assert "durable_production_storage" in st


def test_phase9_operations_health_endpoint():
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

    code, body = asyncio.run(_call("/api/operations/health"))
    assert code == 200
    assert "workers" in body and "storage" in body and "eccodes_host" in body
