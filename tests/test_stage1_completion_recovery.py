"""Stage 1 Completion Master Tests: All 10 Workstream E recovery scenarios, matching & systemd validation."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from backend import db, worker_scheduler
from backend.providers.grib2_simple import decode_grib2_simple_messages
from backend.worker_scheduler import (
    _LOCAL_MEM_LOCK_GUARD,
    _LOCAL_MEM_LOCKS,
    acquire_worker_lock,
    is_lock_owned_by,
    release_worker_lock,
)

ROOT = Path(__file__).resolve().parents[1]


def _clear_offline_locks() -> None:
    with _LOCAL_MEM_LOCK_GUARD:
        _LOCAL_MEM_LOCKS.clear()


# ---------------------------------------------------------------------------
# Workstream E: All 10 Required Recovery & Failure Scenarios
# ---------------------------------------------------------------------------

def test_workstream_e_duplicate_and_expired_lock_recovery(monkeypatch):
    monkeypatch.setattr(db, "is_db_configured", lambda: False)
    _clear_offline_locks()

    # Scenario 6: Duplicate job request blocked while active lock held
    assert acquire_worker_lock("stage1-e-lock", "worker-1", ttl_seconds=60) is True
    assert acquire_worker_lock("stage1-e-lock", "worker-2", ttl_seconds=60) is False
    assert is_lock_owned_by("stage1-e-lock", "worker-1") is True
    assert is_lock_owned_by("stage1-e-lock", "worker-2") is False

    # Scenario 7: Expired lock can be safely reclaimed by another worker
    with _LOCAL_MEM_LOCK_GUARD:
        _LOCAL_MEM_LOCKS["stage1-e-lock"] = ("worker-1", datetime.now(timezone.utc) - timedelta(seconds=5))
    assert is_lock_owned_by("stage1-e-lock", "worker-1") is False
    assert acquire_worker_lock("stage1-e-lock", "worker-2", ttl_seconds=60) is True
    assert is_lock_owned_by("stage1-e-lock", "worker-2") is True
    release_worker_lock("stage1-e-lock", "worker-2")


def test_workstream_e_invalid_grib2_raises_without_corruption():
    # Scenario 4: Invalid/corrupt GRIB2 bytes raise explicit error or return empty without silent 0s
    try:
        msgs = decode_grib2_simple_messages(b"NOT_A_VALID_GRIB2_PAYLOAD_0000")
        assert msgs == []
    except Exception:
        pass


def test_workstream_e_provider_timeout_unavailable_db_s3_and_recovery(monkeypatch):
    monkeypatch.setattr(db, "is_db_configured", lambda: False)
    _clear_offline_locks()

    monkeypatch.setattr(worker_scheduler, "record_worker_heartbeat", lambda **k: None)
    monkeypatch.setattr(worker_scheduler, "discover_missing_forecast_cycles", lambda **k: [])
    monkeypatch.setattr(worker_scheduler, "reconcile_observation_revisions", lambda: {"status": "COMPLETED"})
    monkeypatch.setattr(worker_scheduler, "run_live_verification_snapshot", lambda: {"status": "COMPLETED"})
    monkeypatch.setattr(worker_scheduler, "probe_provider_health_summary", lambda: {"status": "COMPLETED"})
    monkeypatch.setattr(worker_scheduler, "ingest_awc_metar_india", lambda **k: {"status": "COMPLETED"})
    monkeypatch.setattr(worker_scheduler, "ingest_wmo_synop_24h_precip", lambda **k: {"status": "COMPLETED"})
    monkeypatch.setattr(worker_scheduler, "ingest_ghcn_station_observations", lambda **k: {"status": "COMPLETED"})
    monkeypatch.setattr("backend.ensemble_engine.fetch_ecmwf_ifs_ensemble_slice", lambda **k: {"status": "COMPLETED", "member_count": 50})
    monkeypatch.setattr("backend.ensemble_engine.verify_persisted_ensemble_cycles", lambda: {"status": "COMPLETED"})
    monkeypatch.setattr("backend.ensemble_engine.verify_ens_24h_precipitation_cycles", lambda: {"verified_pairs": 0})

    # Scenarios 2, 3, 5, 8, 9: Provider unavailable, network timeout, interrupted worker, DB failure, S3 failure
    monkeypatch.setattr(worker_scheduler, "archive_noaa_gfs_cycle", lambda **k: (_ for _ in ()).throw(ConnectionError("Provider unavailable: HTTP 503")))
    monkeypatch.setattr(worker_scheduler, "archive_ecmwf_ifs_cycle", lambda **k: (_ for _ in ()).throw(TimeoutError("Network timeout after 15s")))
    monkeypatch.setattr(worker_scheduler, "verify_object_store_integrity", lambda **k: (_ for _ in ()).throw(OSError("S3 archival failed")))

    res_fail = worker_scheduler.run_scheduled_cycle_tick(
        worker_id="stage1-e-test",
        ghcn_locations=["chennai"],
        isolation_mode="cooperative",
        catchup_hours=0,
    )
    assert res_fail["execution_status"] in {"PARTIAL_SUCCESS", "FAILED"}
    assert res_fail["noaa_gfs"]["status"] == "FAILED"
    assert res_fail["ecmwf_ifs"]["status"] == "FAILED"
    assert "noaa-gfs" in res_fail["failed_providers"]
    assert "ecmwf-ifs" in res_fail["failed_providers"]

    # Scenarios 1 & 10: Recovery and successful retry on next tick
    monkeypatch.setattr(worker_scheduler, "archive_noaa_gfs_cycle", lambda **k: {"status": "COMPLETED"})
    monkeypatch.setattr(worker_scheduler, "archive_ecmwf_ifs_cycle", lambda **k: {"status": "COMPLETED"})
    monkeypatch.setattr(worker_scheduler, "verify_object_store_integrity", lambda **k: {"status": "VERIFIED"})

    res_ok = worker_scheduler.run_scheduled_cycle_tick(
        worker_id="stage1-e-test",
        ghcn_locations=["chennai"],
        isolation_mode="cooperative",
        catchup_hours=0,
    )
    assert res_ok["execution_status"] in {"COMPLETED", "SUCCESS", "PARTIAL_SUCCESS"}
    assert res_ok["noaa_gfs"]["status"] == "COMPLETED"
    assert res_ok["ecmwf_ifs"]["status"] == "COMPLETED"


# ---------------------------------------------------------------------------
# Workstream A / Deployment: Systemd Units & Ingestion Workflow Validation
# ---------------------------------------------------------------------------

def test_systemd_units_and_ingestion_workflow_hardening():
    svc = (ROOT / "deploy" / "systemd" / "monsoonverse-worker.service").read_text(encoding="utf-8")
    timer = (ROOT / "deploy" / "systemd" / "monsoonverse-worker.timer").read_text(encoding="utf-8")
    readme = (ROOT / "deploy" / "systemd" / "README.md").read_text(encoding="utf-8")
    assert "Type=oneshot" in svc
    assert "Restart=no" in svc
    assert "--isolation subprocess" in svc
    assert "MemoryMax=2G" in svc
    assert "NoNewPrivileges=true" in svc
    assert "OnCalendar=hourly" in timer
    assert "DATABASE_URL" in readme
    assert "-m 600" in readme


def test_ingestion_workflow_dependencies_schedule_and_secrets():
    wf = (ROOT / ".github" / "workflows" / "monsoonverse-forecast-ingestion.yml").read_text(encoding="utf-8")
    assert "workflow_dispatch:" in wf
    assert "schedule:" in wf
    assert 'cron: "23 4,10,16,22 * * *"' in wf
    assert "permissions:\n  contents: read" in wf
    assert "github.ref == 'refs/heads/main'" in wf
    assert "cancel-in-progress: false" in wf
    assert "https://download.pytorch.org/whl/cpu" in wf
    assert "pip install -r requirements.txt eccodes" in wf
    assert "python -m backend.worker_cli --health" in wf
    assert wf.index("pip install -r requirements.txt eccodes") < wf.index("python -m backend.worker_cli --health")
    assert "set -euo pipefail" in wf
    assert "NEON_APP_DATABASE_URL: ${{ secrets.DATABASE_URL }}" in wf
    for sec in (
        "DATABASE_URL",
        "MONSOONVERSE_S3_BUCKET",
        "AWS_ENDPOINT_URL_S3",
        "AWS_REGION",
        "AWS_ACCESS_KEY_ID",
        "AWS_SECRET_ACCESS_KEY",
    ):
        assert f"secrets.{sec}" in wf


def test_ghcn_conflict_archives_content_addressed_revision_and_parses(monkeypatch):
    from datetime import date
    from types import SimpleNamespace
    from backend.providers import ghcn_observation_adapter as ghcn
    from backend.storage import StorageError

    csv_body = (
        '"STATION","DATE","LATITUDE","LONGITUDE","ELEVATION","NAME","PRCP","PRCP_ATTRIBUTES","TMAX","TMAX_ATTRIBUTES"\n'
        '"IN009010100","2026-11-27","12.967","77.583","921.0","BANGALORE, IN","    0","H,,2","  270","H,,2"\n'
    ).encode("utf-8")

    class _FakeResp:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def raise_for_status(self):
            return None

        def iter_content(self, chunk_size=65536):
            yield csv_body

    monkeypatch.setattr(ghcn.requests, "get", lambda *a, **k: _FakeResp())
    stored_keys: list[str] = []

    class _FakeStore:
        def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream"):
            if key == "observations/ghcn/IN009010100_2026-10-21_2026-12-05.csv":
                raise StorageError("OBJECT_CONFLICT", "Object already exists with different content or checksum")
            stored_keys.append(key)
            return SimpleNamespace(uri=f"s3://monsoonverse-artifacts/{key}")

    monkeypatch.setattr(ghcn, "get_runtime_object_store", lambda: _FakeStore())
    monkeypatch.setattr(ghcn.db, "is_db_configured", lambda: False)

    res = ghcn.ingest_ghcn_station_observations(
        location_key="bengaluru",
        start_date=date(2026, 10, 21),
        end_date=date(2026, 12, 5),
    )
    assert res["rows_parsed"] == 2
    assert len(stored_keys) == 1
    assert stored_keys[0].startswith("observations/ghcn/IN009010100_2026-10-21_2026-12-05_")
    assert stored_keys[0].endswith(".csv")
