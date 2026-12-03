"""Stage 1.6 Closeout Tests: Pipeline Fault Injection, Remote Verification Gate & Duplicate Safety."""
from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import MagicMock

from backend.forecast_archival import archive_noaa_gfs_cycle
from backend.storage import ObjectRef


def test_gfs_archival_fails_cleanly_when_provider_unavailable(monkeypatch) -> None:
    monkeypatch.setattr("backend.forecast_archival.NOAAGFSAdapter.discover_latest_cycle", lambda self: ("20261130", "06", datetime(2026, 11, 30, 6, 0, tzinfo=timezone.utc)))
    monkeypatch.setattr("backend.forecast_archival._fetch_gfs_surface_subset", lambda *a, **kw: (_ for _ in ()).throw(TimeoutError("NOMADS 503")))
    monkeypatch.setattr("backend.forecast_archival.db.is_db_configured", lambda: False)

    fake_store = MagicMock()
    monkeypatch.setattr("backend.forecast_archival.get_runtime_object_store", lambda: fake_store)

    res = archive_noaa_gfs_cycle(lead_hours=[24])
    assert res["status"] == "FAILED"
    assert res["steps_completed"] == 0
    assert res["points_persisted"] == 0
    assert fake_store.put_bytes.call_count == 0


def test_gfs_archival_never_succeeds_when_s3_upload_or_verification_fails(monkeypatch) -> None:
    monkeypatch.setattr("backend.forecast_archival.NOAAGFSAdapter.discover_latest_cycle", lambda self: ("20261130", "06", datetime(2026, 11, 30, 6, 0, tzinfo=timezone.utc)))
    monkeypatch.setattr("backend.forecast_archival._fetch_gfs_surface_subset", lambda *a, **kw: b"GRIB_FAKE_BYTES")
    monkeypatch.setattr("backend.forecast_archival.db.is_db_configured", lambda: False)

    # Case 1: Upload interrupted / endpoint unreachable
    bad_store = MagicMock()
    bad_store.put_bytes.side_effect = ConnectionError("Neon endpoint unreachable")
    monkeypatch.setattr("backend.forecast_archival.get_runtime_object_store", lambda: bad_store)
    res1 = archive_noaa_gfs_cycle(lead_hours=[24])
    assert res1["status"] == "FAILED"
    assert res1["steps_completed"] == 0

    # Case 2: Upload returns ObjectRef, but remote head verification reports byte_size mismatch
    mismatch_store = MagicMock()
    mismatch_store.put_bytes.return_value = ObjectRef(
        uri="s3://monsoonverse-artifacts/forecasts/noaa-gfs/20261130/06z/f024.grib2",
        key="forecasts/noaa-gfs/20261130/06z/f024.grib2",
        sha256="abc",
        byte_size=15,
        content_type="application/octet-stream",
    )
    mismatch_store.head.return_value = ObjectRef(
        uri="s3://monsoonverse-artifacts/forecasts/noaa-gfs/20261130/06z/f024.grib2",
        key="forecasts/noaa-gfs/20261130/06z/f024.grib2",
        sha256="abc",
        byte_size=1,
        content_type="application/octet-stream",
    )
    monkeypatch.setattr("backend.forecast_archival.get_runtime_object_store", lambda: mismatch_store)
    res2 = archive_noaa_gfs_cycle(lead_hours=[24])
    assert res2["status"] == "FAILED"
    assert res2["steps_completed"] == 0
