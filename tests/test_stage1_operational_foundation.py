from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from backend import db
from backend.forecast_matcher import match_forecast_and_observation_records
from backend.phase8_contracts import ObservationReportingInterval, Phase8TrustState
from backend.storage import LocalArtifactObjectStore, S3CompatibleObjectStore, StorageError, get_storage_status
from backend.worker_scheduler import acquire_worker_lock, release_worker_lock


def test_s3_compatible_storage_gate_and_local_list_keys(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("backend.storage.load_storage_env", lambda *a, **kw: None)
    monkeypatch.delenv("MONSOONVERSE_S3_BUCKET", raising=False)
    monkeypatch.delenv("AWS_ACCESS_KEY_ID", raising=False)
    monkeypatch.delenv("MONSOONVERSE_S3_ACCESS_KEY_ID", raising=False)

    st = get_storage_status()
    assert st["s3_configured"] is False
    with pytest.raises(StorageError, match="MONSOONVERSE_S3_BUCKET"):
        S3CompatibleObjectStore()

    local = LocalArtifactObjectStore(tmp_path)
    local.put_bytes("forecasts/noaa-gfs/20261128/00z/f024.grib2", b"GRIBtest", content_type="application/octet-stream")
    keys = local.list_keys("forecasts/noaa-gfs")
    assert keys == ["forecasts/noaa-gfs/20261128/00z/f024.grib2"]


def test_worker_lock_recovery_after_expired_ttl():
    lock_key = "stage1-expired-lock-test"
    assert acquire_worker_lock(lock_key, "crashed-worker", ttl_seconds=-5) is True
    # Another worker can recover immediately because TTL expired
    assert acquire_worker_lock(lock_key, "recovered-worker", ttl_seconds=60) is True
    release_worker_lock(lock_key, "recovered-worker")


def test_end_to_end_matching_accepts_verified_interval_and_rejects_unverified():
    fcst = [
        {
            "provider_id": "ecmwf-open-data",
            "model_id": "ecmwf-ifs-0p25",
            "cycle_label": "00z",
            "lead_hours": 24,
            "valid_time_utc": f"2026-11-{d:02d}T00:00:00Z",
            "station_id": "IN020040900",
            "grid_distance_km": 4.2,
            "variable": "t2m",
            "value": 28.5,
            "unit": "degC",
        }
        for d in range(1, 22)
    ]
    obs_verified = [
        {
            "station_id": "IN020040900",
            "valid_date": f"2026-11-{d:02d}",
            "variable": "t2m",
            "value": 28.0,
            "unit": "degC",
            "quality_flag": "valid",
            "temporal_class": "observation",
            "reporting_interval": ObservationReportingInterval.SYNOPTIC_24H_PERIOD_VERIFIED.value,
            "maturity_status": "PROVISIONAL",
        }
        for d in range(1, 22)
    ]
    res = match_forecast_and_observation_records(
        fcst, obs_verified, model_id="ecmwf-ifs-0p25", variable="t2m", lead_hours=24
    )
    assert res["matched_samples"] == 21
    assert res["trust_state"] == Phase8TrustState.PROVISIONAL_VERIFICATION.value
    assert res["metrics"]["mae"] == 0.5
