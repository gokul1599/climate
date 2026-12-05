"""Regression tests for Stage 2.1Q operational reliability: lock classification, ENS slicing & observability."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Any

from backend import worker_scheduler as ws


def test_lock_classification_distinguishes_db_outage_from_contention(monkeypatch):
    # 1. Local in-memory lock acquisition, contention, duplicate & expired recovery
    ws._LOCAL_MEM_LOCKS.clear()
    monkeypatch.setattr(ws.db, "is_db_configured", lambda: False)

    r1 = ws.acquire_worker_lock_detailed("k1", "w1", ttl_seconds=60)
    assert r1["acquired"] is True and r1["status"] == "LOCK_ACQUIRED"

    # Contention by another worker
    r2 = ws.acquire_worker_lock_detailed("k1", "w2", ttl_seconds=60)
    assert r2["acquired"] is False and r2["status"] == "LOCK_HELD_BY_ANOTHER_WORKER"

    # Renewal by owner succeeds; by non-owner fails
    assert ws.renew_worker_lock("k1", "w1", ttl_seconds=120)["status"] == "LOCK_RENEWED"
    assert ws.renew_worker_lock("k1", "w2", ttl_seconds=120)["status"] == "LOCK_HELD_BY_ANOTHER_WORKER"

    # Expired lock recovery
    ws._LOCAL_MEM_LOCKS["k1"] = ("w1", datetime.now(timezone.utc) - timedelta(seconds=5))
    r3 = ws.acquire_worker_lock_detailed("k1", "w2", ttl_seconds=60)
    assert r3["acquired"] is True and r3["status"] == "LOCK_ACQUIRED"
    assert ws.release_worker_lock("k1", "w2")["status"] == "LOCK_RELEASED"

    # 2. DB quota exhaustion / PoolTimeout MUST classify as DATABASE_UNAVAILABLE (and redact DSN!)
    monkeypatch.setattr(ws.db, "is_db_configured", lambda: True)

    @contextmanager
    def _quota_fail(*args, **kwargs):
        raise RuntimeError(
            "postgresql://user:secretpass@ep-host/neondb ERROR: Your account or project has exceeded the quota"
        )
        yield  # pragma: no cover

    monkeypatch.setattr(ws.db, "_acquire_connection", _quota_fail)
    out = ws.acquire_worker_lock_detailed("k2", "w1")
    assert out["acquired"] is False
    assert out["status"] == "DATABASE_UNAVAILABLE"
    assert "secretpass" not in (out.get("error") or "")

    # run_scheduled_cycle_tick must NOT report LOCK_HELD_BY_ANOTHER_WORKER on DB outage
    tick = ws.run_scheduled_cycle_tick(lock_key="k2")
    assert tick["skipped"] is True
    assert tick["reason"] == "DATABASE_UNAVAILABLE"

    # 3. Renewal, release & ownership check failures are observable
    assert ws.renew_worker_lock("k2", "w1")["status"] == "DATABASE_UNAVAILABLE"
    assert ws.release_worker_lock("k2", "w1")["status"] == "DATABASE_UNAVAILABLE"
    own = ws.is_lock_owned_by_detailed("k2", "w1")
    assert own["owned"] is False and own["status"] == "DATABASE_UNAVAILABLE"

    # 4. Non-outage SQL error classifies as LOCK_ACQUISITION_FAILED / LOCK_STATE_UNKNOWN
    @contextmanager
    def _sql_fail(*args, **kwargs):
        raise ValueError("syntax error at or near worker_locks")
        yield  # pragma: no cover

    monkeypatch.setattr(ws.db, "_acquire_connection", _sql_fail)
    assert ws.acquire_worker_lock_detailed("k3", "w1")["status"] == "LOCK_ACQUISITION_FAILED"
    assert ws.is_lock_owned_by_detailed("k3", "w1")["status"] == "LOCK_STATE_UNKNOWN"


def test_ens_slice_retry_partial_honesty_and_aggregation(monkeypatch):
    from backend import ensemble_engine as ee

    calls: list[tuple[int, tuple[str, ...]]] = []

    def _fake_fetch(*, step_hours: int, params: tuple[str, ...], **kwargs) -> dict[str, Any]:
        calls.append((step_hours, params))
        if step_hours == 24 and len(calls) == 1:
            raise TimeoutError("transient read timeout")
        if step_hours == 27:
            return {"status": "COMPLETED", "member_count": 35, "step_hours": 27}  # partial!
        return {"status": "COMPLETED", "member_count": 50, "step_hours": step_hours}

    monkeypatch.setattr(ee, "fetch_ecmwf_ifs_ensemble_slice", _fake_fetch)
    monkeypatch.setattr(ws.time, "sleep", lambda _s: None)

    # Retry succeeds on 2nd attempt
    r24 = ws._fetch_ens_slice_with_retry(step_hours=24, params=("2t", "tp"), max_attempts=2)
    assert r24["status"] == "COMPLETED" and r24["member_count"] == 50

    # Partial member count (<50) must NEVER be labeled COMPLETED
    r27 = ws._fetch_ens_slice_with_retry(step_hours=27, params=("tp",), max_attempts=1)
    assert r27["status"] == "PARTIAL"

    # Full ENS step aggregation marks PARTIAL when any slice is partial
    monkeypatch.setattr(ee, "verify_persisted_ensemble_cycles", lambda: {"status": "COMPLETED"})
    monkeypatch.setattr(ee, "verify_ens_24h_precipitation_cycles", lambda: {"status": "COMPLETED"})
    agg = ws.run_single_provider_step("ecmwf-ifs-ens")
    assert agg["status"] == "PARTIAL"


def test_observability_distinguishes_storage_throttling_and_db_outage(monkeypatch):
    class _ThrottledStore:
        def list_keys(self):
            raise RuntimeError("An error occurred (SlowDown): Requests for this account are currently blocked.")

    monkeypatch.setattr(ws, "get_runtime_object_store", lambda: _ThrottledStore())
    st = ws.verify_object_store_integrity(sample_limit=3, head_only=True)
    assert st["status"] == "STORAGE_RATE_LIMITED"

    monkeypatch.setattr(ws.db, "is_db_configured", lambda: True)

    @contextmanager
    def _db_down(*args, **kwargs):
        raise RuntimeError("PoolTimeout: exceeded the quota")
        yield  # pragma: no cover

    monkeypatch.setattr(ws.db, "_acquire_connection", _db_down)
    health = ws.get_operational_health()
    rs = health["capability_matrix"]["readiness_summary"]
    assert rs["database_status"] == "DATABASE_UNAVAILABLE"
    assert rs["storage_status"] == "STORAGE_RATE_LIMITED"
    assert "DATABASE_UNAVAILABLE" in rs["observability_taxonomy"]
    assert "STORAGE_RATE_LIMITED" in rs["observability_taxonomy"]

    # Individual object head() SlowDown must classify as STORAGE_RATE_LIMITED, NOT CORRUPT
    class _PerObjectThrottledStore:
        def list_keys(self):
            return ["forecasts/noaa-gfs/20261205/00z/f027.grib2"]

        def head(self, key: str):
            raise RuntimeError("An error occurred (SlowDown): Requests for this account are currently blocked.")

    monkeypatch.setattr(ws, "get_runtime_object_store", lambda: _PerObjectThrottledStore())
    st_obj = ws.verify_object_store_integrity(sample_limit=3, head_only=True)
    assert st_obj["status"] == "STORAGE_RATE_LIMITED"
    assert st_obj["corrupted_keys"] == []


def test_scheduled_tick_subprocess_ens_slicing_partial_isolation(monkeypatch):
    from backend import ensemble_engine as ee

    ws._LOCAL_MEM_LOCKS.clear()
    monkeypatch.setattr(ws.db, "is_db_configured", lambda: False)
    monkeypatch.setattr(ws, "record_worker_heartbeat", lambda **k: None)
    monkeypatch.setattr(ws, "reconcile_observation_revisions", lambda: {"status": "COMPLETED"})
    monkeypatch.setattr(ws, "run_live_verification_snapshot", lambda: {"status": "COMPLETED"})
    monkeypatch.setattr(ws, "probe_provider_health_summary", lambda: {"status": "COMPLETED"})
    monkeypatch.setattr(ee, "verify_persisted_ensemble_cycles", lambda: {"status": "COMPLETED"})
    monkeypatch.setattr(ee, "verify_ens_24h_precipitation_cycles", lambda: {"verified_pairs": 0})

    subproc_calls: list[str] = []

    def _fake_subproc(provider_name: str, *, deadline_s: float, execution_id: str) -> dict[str, Any]:
        subproc_calls.append(provider_name)
        if provider_name == "ecmwf-ifs-ens-f027-tp":
            return {"status": "TIMED_OUT", "provider": provider_name, "error": "exceeded 90.0s deadline"}
        if provider_name == "ecmwf-ifs-ens-f024":
            return {"status": "COMPLETED", "member_count": 50}
        if provider_name == "ecmwf-ifs-ens-f003-tp":
            return {"status": "COMPLETED", "member_count": 50}
        if provider_name == "neon-object-storage":
            return {"status": "VERIFIED", "checked_count": 1, "verified_count": 1}
        return {"status": "COMPLETED"}

    monkeypatch.setattr(ws, "_run_provider_subprocess", _fake_subproc)
    res = ws.run_scheduled_cycle_tick(
        worker_id="audit-worker",
        ghcn_locations=["chennai"],
        isolation_mode="subprocess",
        catchup_hours=0,
    )
    assert "ecmwf-ifs-ens-f024" in subproc_calls
    assert "ecmwf-ifs-ens-f003-tp" in subproc_calls
    assert "ecmwf-ifs-ens-f027-tp" in subproc_calls
    assert res["ecmwf_ifs_ensemble"]["status"] == "PARTIAL"
    assert "ecmwf-ifs-ens(partial)" in res["failed_providers"]
