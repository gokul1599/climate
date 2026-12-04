"""Stage 1.7 tests: persistent local storage, ingestion idempotency, and operational health."""
from __future__ import annotations

import hashlib
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from backend.contracts import ProvenanceMeta, TemporalClass
from backend.storage import (
    LocalArtifactObjectStore,
    S3CompatibleObjectStore,
    StorageError,
    get_storage_status,
    is_ephemeral_path,
    resolve_persistent_object_store_dir,
)
from backend.weather_contracts import ForecastPoint
from backend.weather_store import InMemoryWeatherStore
from backend.worker_scheduler import get_storage_durability_status


def test_persistent_storage_default_never_ephemeral(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MONSOONVERSE_OBJECT_STORE_DIR", raising=False)
    monkeypatch.delenv("MONSOONVERSE_LOCAL_OBJECT_STORE", raising=False)
    monkeypatch.setenv("MONSOONVERSE_ENV", "development")

    resolved = resolve_persistent_object_store_dir()
    assert not is_ephemeral_path(resolved)


def test_persistent_storage_rejects_ephemeral_in_production_and_invalid_config(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("MONSOONVERSE_ENV", "production")
    monkeypatch.setenv("MONSOONVERSE_OBJECT_STORE_DIR", str(Path(tempfile.gettempdir()) / "ephemeral_bad"))
    with pytest.raises(StorageError) as exc_info:
        resolve_persistent_object_store_dir()
    assert exc_info.value.kind == "EPHEMERAL_STORAGE_FORBIDDEN"

    not_a_dir = tmp_path / "file_not_dir"
    not_a_dir.write_bytes(b"occupied")
    with pytest.raises(StorageError) as exc_dir:
        LocalArtifactObjectStore(not_a_dir)
    assert exc_dir.value.kind == "PERSISTENT_DIR_UNAVAILABLE"


def test_persistent_storage_reinitialization_and_concurrent_writes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    target_dir = tmp_path / "nested" / "persistent_store"
    monkeypatch.setenv("MONSOONVERSE_OBJECT_STORE_DIR", str(target_dir))
    assert resolve_persistent_object_store_dir() == target_dir.resolve()

    store1 = LocalArtifactObjectStore()
    payload = b"GRIB2-SIMULATED-PAYLOAD-STAGE17"
    ref = store1.put_bytes("forecasts/noaa-gfs/20261130/06z/f024.grib2", payload)

    # Simulate process restart by instantiating a brand-new adapter instance
    store2 = LocalArtifactObjectStore()
    assert store2.exists("forecasts/noaa-gfs/20261130/06z/f024.grib2")
    head_ref = store2.head("forecasts/noaa-gfs/20261130/06z/f024.grib2")
    assert head_ref.byte_size == len(payload)
    assert head_ref.sha256 == ref.sha256
    assert store2.get_bytes("forecasts/noaa-gfs/20261130/06z/f024.grib2") == payload

    def _write_worker(idx: int) -> tuple[str, str]:
        data = f"worker-{idx}-data".encode("utf-8")
        key = f"concurrent/item_{idx}.bin"
        r = store2.put_bytes(key, data)
        return key, r.sha256

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(_write_worker, range(12)))

    for key, expected_sha in results:
        got = store2.get_bytes(key)
        assert hashlib.sha256(got).hexdigest() == expected_sha


def test_s3_idempotent_retry_and_conflict_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MONSOONVERSE_S3_BUCKET", "monsoonverse-artifacts")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test-key")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test-secret")

    payload = b"REAL-GRIB2-BYTES"
    sha = hashlib.sha256(payload).hexdigest()

    mock_client = MagicMock()
    mock_client.head_object.return_value = {
        "ContentLength": len(payload),
        "ContentType": "application/octet-stream",
        "Metadata": {"sha256": sha},
    }

    store = S3CompatibleObjectStore()
    with patch.object(store, "_client", return_value=mock_client):
        ref = store.put_bytes("forecasts/noaa-gfs/20261130/06z/f024.grib2", payload)
        assert ref.sha256 == sha
        mock_client.put_object.assert_not_called()

        with pytest.raises(StorageError) as conflict:
            store.put_bytes("forecasts/noaa-gfs/20261130/06z/f024.grib2", b"DIFFERENT-BYTES")
        assert conflict.value.kind == "OBJECT_CONFLICT"


def test_forecast_point_and_run_deduplication_and_conflict_sql() -> None:
    archival_src = (Path(__file__).resolve().parents[1] / "backend" / "forecast_archival.py").read_text(encoding="utf-8")
    assert "ON CONFLICT (provider_id, model_id, init_time_utc, model_version) DO UPDATE SET" in archival_src

    mem = InMemoryWeatherStore()
    now = datetime(2026, 11, 30, 6, 0, tzinfo=timezone.utc)
    pt = ForecastPoint(
        provider_id="noaa-gfs",
        dataset_id="noaa-gfs-0p25",
        model_id="noaa-gfs-0p25",
        model_version="20261130_06z",
        init_time_utc=now,
        valid_time_utc=now,
        lead_hours=0,
        ingested_at_utc=now,
        location_key="mumbai",
        lat=19.076,
        lon=72.8777,
        variable="t2m",
        value=28.5,
        unit="degC",
        native_value=301.65,
        native_unit="K",
        accumulation_interval_hours=0,
        provenance=ProvenanceMeta(
            provider_id="noaa-gfs",
            dataset_id="noaa-gfs-0p25",
            variable="t2m",
            units="degC",
            geographic_coverage="India",
            spatial_resolution="0.25 deg",
            temporal_resolution="6h",
            temporal_class=TemporalClass.FORECAST,
            reference_time_utc=now,
            ingested_at_utc=now,
            license_id="NOAA-Public-Domain",
            attribution="NOAA NOMADS",
        ),
    )
    assert mem.add_points([pt, pt]) == 1
    assert mem.add_points([pt]) == 0


def test_storage_health_reports_persistent_dir_and_no_secrets(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("MONSOONVERSE_OBJECT_STORE_DIR", raising=False)
    monkeypatch.delenv("MONSOONVERSE_LOCAL_OBJECT_STORE", raising=False)
    monkeypatch.setenv("MONSOONVERSE_ENV", "development")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "super-secret-value-never-expose")

    st = get_storage_status()
    dur = get_storage_durability_status()
    assert st["local_storage_persistent"] is True
    assert dur["local_storage_persistent"] is True
    assert "super-secret-value-never-expose" not in repr(st)
    assert "super-secret-value-never-expose" not in repr(dur)

    monkeypatch.setenv("MONSOONVERSE_OBJECT_STORE_DIR", str(tmp_path / "ephemeral"))
    assert get_storage_status()["local_storage_persistent"] is False
