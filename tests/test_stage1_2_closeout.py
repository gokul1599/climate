"""Stage 1.2 Closeout Tests: S3 Storage Adapter, Per-Lead/Station Verification Audit, Scheduler & Capability Matrix."""
from __future__ import annotations

import hashlib
from unittest.mock import MagicMock

import pytest

from backend.forecast_matcher import match_instant_synop_records
from backend.phase8_contracts import ObservationReportingInterval
from backend.storage import S3CompatibleObjectStore, get_storage_status
from backend.worker_scheduler import get_operational_health, run_scheduled_cycle_tick


def test_s3_compatible_store_upload_retry_list_and_dedup(monkeypatch) -> None:
    monkeypatch.setenv("MONSOONVERSE_S3_BUCKET", "mv-test-bucket")
    monkeypatch.setenv("MONSOONVERSE_S3_ENDPOINT", "https://r2.example.invalid")
    monkeypatch.setenv("MONSOONVERSE_S3_ACCESS_KEY_ID", "test-key")
    monkeypatch.setenv("MONSOONVERSE_S3_SECRET_ACCESS_KEY", "test-secret")
    monkeypatch.setenv("MONSOONVERSE_S3_RETENTION_DAYS", "120")

    payload = b"GRIB2_REAL_PAYLOAD"
    sha = hashlib.sha256(payload).hexdigest()

    fake_client = MagicMock()
    # Single non-retried head_object check raises NotFound -> triggers put_object;
    # second put_bytes calls head_object -> returns matching SHA-256 -> skips duplicate upload
    fake_client.head_object.side_effect = [
        Exception("NotFound"),
        {"ContentLength": len(payload), "ContentType": "application/octet-stream", "Metadata": {"sha256": sha}},
    ]
    fake_client.list_objects_v2.return_value = {"Contents": [{"Key": "forecasts/gfs/a.grib2"}, {"Key": "forecasts/ecmwf/b.grib2"}]}

    store = S3CompatibleObjectStore(max_attempts=2)
    monkeypatch.setattr(store, "_client", lambda: fake_client)

    ref1 = store.put_bytes("forecasts/gfs/a.grib2", payload)
    assert ref1.uri == "s3://mv-test-bucket/forecasts/gfs/a.grib2"
    assert ref1.sha256 == sha
    assert fake_client.put_object.call_count == 1

    ref2 = store.put_bytes("forecasts/gfs/a.grib2", payload)
    assert ref2.sha256 == sha
    assert fake_client.put_object.call_count == 1  # Duplicate skipped

    keys = store.list_keys("forecasts/")
    assert keys == ["forecasts/ecmwf/b.grib2", "forecasts/gfs/a.grib2"]

    st = get_storage_status()
    assert st["durable_production_storage"] is True
    assert st["retention_days"] == 120
    assert st["recommended_provider"] == "neon_object_storage"


def test_match_instant_synop_computes_per_lead_per_station_and_independence() -> None:
    fcst_rows = [
        {
            "run_id": "gfs-20261129-00z",
            "provider_id": "noaa-gfs",
            "model_id": "noaa-gfs-0p25",
            "cycle_label": "00z",
            "lead_hours": 0,
            "valid_time_utc": "2026-11-29T00:00:00+00:00",
            "location_key": "mumbai",
            "station_id": "IN012070800",
            "grid_distance_km": 16.7,
            "variable": "t2m",
            "value": 26.0,
            "unit": "degC",
        },
        {
            "run_id": "gfs-20261129-00z",
            "provider_id": "noaa-gfs",
            "model_id": "noaa-gfs-0p25",
            "cycle_label": "00z",
            "lead_hours": 6,
            "valid_time_utc": "2026-11-29T06:00:00+00:00",
            "location_key": "delhi",
            "station_id": "IN022021900",
            "grid_distance_km": 9.2,
            "variable": "t2m",
            "value": 24.0,
            "unit": "degC",
        },
    ]
    obs_rows = [
        {
            "location_key": "mumbai",
            "station_id": "VABB",
            "observed_at_utc": "2026-11-29T00:00:00+00:00",
            "variable": "t2m",
            "value": 25.0,
            "unit": "degC",
            "quality_flag": "valid",
            "temporal_class": "observation",
            "reporting_interval": ObservationReportingInterval.UTC_INSTANT_SYNOP.value,
            "maturity_status": "PROVISIONAL",
        },
        {
            "location_key": "delhi",
            "station_id": "VIDP",
            "observed_at_utc": "2026-11-29T06:00:00+00:00",
            "variable": "t2m",
            "value": 22.0,
            "unit": "degC",
            "quality_flag": "valid",
            "temporal_class": "observation",
            "reporting_interval": ObservationReportingInterval.UTC_INSTANT_SYNOP.value,
            "maturity_status": "PROVISIONAL",
        },
    ]

    res = match_instant_synop_records(fcst_rows, obs_rows, model_id="noaa-gfs-0p25", variable="t2m", lead_hours=None, primary_cycle="00z")
    assert res["query_semantics"] == "all_leads_pooled"
    assert res["ci_target"] == "mae"
    assert res["per_lead"]["0h"]["mae"] == pytest.approx(1.0)
    assert res["per_lead"]["6h"]["mae"] == pytest.approx(2.0)
    assert res["per_station"]["VABB"]["location_key"] == "mumbai"
    assert res["per_station"]["VIDP"]["mae"] == pytest.approx(2.0)
    assert res["independence_audit"]["distinct_stations"] == 2
    assert res["independence_audit"]["distinct_valid_timestamps"] == 2
    assert res["independence_audit"]["distinct_runs"] == 1


def test_operational_health_exposes_capability_matrix(monkeypatch) -> None:
    monkeypatch.setattr("backend.storage.load_storage_env", lambda *a, **kw: None)
    monkeypatch.delenv("MONSOONVERSE_S3_BUCKET", raising=False)
    monkeypatch.delenv("AWS_ACCESS_KEY_ID", raising=False)
    monkeypatch.delenv("AWS_SECRET_ACCESS_KEY", raising=False)
    monkeypatch.delenv("AWS_ENDPOINT_URL_S3", raising=False)
    monkeypatch.setattr("backend.worker_scheduler.db.is_db_configured", lambda: False)
    health = get_operational_health()
    cap = health["capability_matrix"]
    assert cap["readiness_summary"]["development_runtime_ready"] is True
    assert cap["readiness_summary"]["external_storage_provider"] == "neon_object_storage"
    assert cap["readiness_summary"]["external_storage_configured"] is False
    assert cap["readiness_summary"]["external_storage_verified"] is False
    assert cap["readiness_summary"]["production_deployment_ready"] is False
    assert cap["native_linux_runtime"]["docker_optional_not_tested"] is True
    assert cap["native_linux_runtime"]["systemd_state"] == "TEMPLATE_VALIDATED_NOT_RUNTIME_TESTED"
    assert cap["object_storage"]["external_storage_verified"] is False
    assert cap["scheduler"]["lock_guarded"] is True
    assert cap["verification"]["india_wide_validated"] is False
