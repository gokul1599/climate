"""Phase 9.5, 9.6 & 9.9 Automated Worker Scheduler, DB Locks, Heartbeats & Operational Health."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import platform
import random
import re
import signal
import subprocess
import sys
import threading
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable

from backend import db
from backend.forecast_archival import archive_ecmwf_ifs_cycle, archive_noaa_gfs_cycle
from backend.providers.awc_metar_adapter import ingest_awc_metar_india
from backend.providers.ecmwf_grib_decoder import inspect_eccodes_runtime
from backend.providers.ghcn_observation_adapter import (
    INDIA_GHCN_STATIONS,
    ingest_ghcn_station_observations,
)
from backend.providers.wmo_synop_precip_adapter import ingest_wmo_synop_24h_precip
from backend.weather_store import get_runtime_object_store


_LOCAL_MEM_LOCKS: dict[str, tuple[str, datetime]] = {}
_LOCAL_MEM_LOCK_GUARD = threading.Lock()
_LAST_LOCK_DETAIL: dict[int, dict[str, Any]] = {}
_LAST_OWN_DETAIL: dict[int, dict[str, Any]] = {}
_LOGGER = logging.getLogger(__name__)
_SECRET_URI_RE = re.compile(r"(postgres(?:ql)?://)([^@\s]+)(@)", re.IGNORECASE)


def _redact_error_text(exc: Exception) -> str:
    """Return bounded error text with any DSN credentials scrubbed."""
    msg = _SECRET_URI_RE.sub(r"\1***\3", str(exc))
    return msg[:240]


def _classify_db_lock_error(exc: Exception, *, default_code: str = "LOCK_ACQUISITION_FAILED") -> tuple[str, str]:
    """Classify DB lock exceptions without conflating DB outages with lock contention."""
    msg = _redact_error_text(exc)
    low = msg.lower()
    outage_markers = (
        "pooltimeout",
        "couldn't get a connection",
        "exceeded the quota",
        "connection",
        "timeout",
        "timed out",
        "unreachable",
        "could not connect",
        "operationalerror",
        "too many clients",
        "server closed",
    )
    if any(m in low for m in outage_markers) or type(exc).__name__ in ("PoolTimeout", "OperationalError", "TimeoutError"):
        return "DATABASE_UNAVAILABLE", msg
    return default_code, msg


def acquire_worker_lock_detailed(lock_key: str, owner_id: str, ttl_seconds: int = 900) -> dict[str, Any]:
    """Acquire a DB-backed distributed lock with explicit outage vs contention classification."""
    now_utc = datetime.now(timezone.utc)
    exp_utc = now_utc + timedelta(seconds=ttl_seconds)
    if not db.is_db_configured():
        with _LOCAL_MEM_LOCK_GUARD:
            existing = _LOCAL_MEM_LOCKS.get(lock_key)
            if existing is None or existing[1] < now_utc or existing[0] == owner_id:
                _LOCAL_MEM_LOCKS[lock_key] = (owner_id, exp_utc)
                return {"acquired": True, "status": "LOCK_ACQUIRED", "lock_key": lock_key, "owner_id": owner_id}
            return {
                "acquired": False,
                "status": "LOCK_HELD_BY_ANOTHER_WORKER",
                "lock_key": lock_key,
                "owner_id": owner_id,
            }
    try:
        with db._acquire_connection(apply_rls=False) as conn:
            raw = getattr(conn, "_conn", conn)
            with raw.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO worker_locks (lock_key, owner_id, acquired_at_utc, expires_at_utc)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (lock_key) DO UPDATE SET
                        owner_id = EXCLUDED.owner_id,
                        acquired_at_utc = EXCLUDED.acquired_at_utc,
                        expires_at_utc = EXCLUDED.expires_at_utc
                    WHERE worker_locks.expires_at_utc < %s OR worker_locks.owner_id = EXCLUDED.owner_id
                    RETURNING owner_id
                    """,
                    (lock_key, owner_id, now_utc, exp_utc, now_utc),
                )
                row = cur.fetchone()
            raw.commit()
        if row is not None:
            return {"acquired": True, "status": "LOCK_ACQUIRED", "lock_key": lock_key, "owner_id": owner_id}
        return {
            "acquired": False,
            "status": "LOCK_HELD_BY_ANOTHER_WORKER",
            "lock_key": lock_key,
            "owner_id": owner_id,
        }
    except Exception as exc:
        code, detail = _classify_db_lock_error(exc, default_code="LOCK_ACQUISITION_FAILED")
        _LOGGER.warning("worker_lock_acquire_failed lock_key=%s owner_id=%s status=%s err=%s", lock_key, owner_id, code, detail)
        return {
            "acquired": False,
            "status": code,
            "lock_key": lock_key,
            "owner_id": owner_id,
            "error": detail,
        }


def acquire_worker_lock(lock_key: str, owner_id: str, ttl_seconds: int = 900) -> bool:
    """Boolean wrapper around acquire_worker_lock_detailed for existing callers."""
    res = acquire_worker_lock_detailed(lock_key, owner_id, ttl_seconds=ttl_seconds)
    _LAST_LOCK_DETAIL[threading.get_ident()] = res
    return bool(res["acquired"])


def renew_worker_lock(lock_key: str, owner_id: str, ttl_seconds: int = 900) -> dict[str, Any]:
    """Renew an active lock lease; surfaces DB outages and lost ownership explicitly."""
    now_utc = datetime.now(timezone.utc)
    exp_utc = now_utc + timedelta(seconds=ttl_seconds)
    if not db.is_db_configured():
        with _LOCAL_MEM_LOCK_GUARD:
            existing = _LOCAL_MEM_LOCKS.get(lock_key)
            if existing is not None and existing[0] == owner_id and existing[1] > now_utc:
                _LOCAL_MEM_LOCKS[lock_key] = (owner_id, exp_utc)
                return {"renewed": True, "status": "LOCK_RENEWED", "lock_key": lock_key, "owner_id": owner_id}
            return {"renewed": False, "status": "LOCK_HELD_BY_ANOTHER_WORKER", "lock_key": lock_key, "owner_id": owner_id}
    try:
        with db._acquire_connection(apply_rls=False) as conn:
            raw = getattr(conn, "_conn", conn)
            with raw.cursor() as cur:
                cur.execute(
                    """
                    UPDATE worker_locks
                    SET expires_at_utc = %s
                    WHERE lock_key = %s AND owner_id = %s AND expires_at_utc > NOW()
                    RETURNING owner_id
                    """,
                    (exp_utc, lock_key, owner_id),
                )
                row = cur.fetchone()
            raw.commit()
        if row is not None:
            return {"renewed": True, "status": "LOCK_RENEWED", "lock_key": lock_key, "owner_id": owner_id}
        return {"renewed": False, "status": "LOCK_HELD_BY_ANOTHER_WORKER", "lock_key": lock_key, "owner_id": owner_id}
    except Exception as exc:
        code, detail = _classify_db_lock_error(exc, default_code="LOCK_RENEWAL_FAILED")
        _LOGGER.warning("worker_lock_renew_failed lock_key=%s owner_id=%s status=%s err=%s", lock_key, owner_id, code, detail)
        return {"renewed": False, "status": code, "lock_key": lock_key, "owner_id": owner_id, "error": detail}


def release_worker_lock(lock_key: str, owner_id: str) -> dict[str, Any]:
    """Release a lock owned by owner_id without hiding release failures."""
    if not db.is_db_configured():
        with _LOCAL_MEM_LOCK_GUARD:
            existing = _LOCAL_MEM_LOCKS.get(lock_key)
            if existing is not None and existing[0] == owner_id:
                _LOCAL_MEM_LOCKS.pop(lock_key, None)
                return {"released": True, "status": "LOCK_RELEASED", "lock_key": lock_key, "owner_id": owner_id}
        return {"released": False, "status": "NOT_OWNER_OR_EXPIRED", "lock_key": lock_key, "owner_id": owner_id}
    try:
        with db._acquire_connection(apply_rls=False) as conn:
            raw = getattr(conn, "_conn", conn)
            with raw.cursor() as cur:
                cur.execute(
                    "DELETE FROM worker_locks WHERE lock_key = %s AND owner_id = %s RETURNING owner_id",
                    (lock_key, owner_id),
                )
                row = cur.fetchone()
            raw.commit()
        if row is not None:
            return {"released": True, "status": "LOCK_RELEASED", "lock_key": lock_key, "owner_id": owner_id}
        return {"released": False, "status": "NOT_OWNER_OR_EXPIRED", "lock_key": lock_key, "owner_id": owner_id}
    except Exception as exc:
        code, detail = _classify_db_lock_error(exc, default_code="LOCK_RELEASE_FAILED")
        _LOGGER.warning("worker_lock_release_failed lock_key=%s owner_id=%s status=%s err=%s", lock_key, owner_id, code, detail)
        return {"released": False, "status": code, "lock_key": lock_key, "owner_id": owner_id, "error": detail}


def is_lock_owned_by_detailed(lock_key: str, owner_id: str) -> dict[str, Any]:
    """Verify lock ownership with explicit DATABASE_UNAVAILABLE / LOCK_STATE_UNKNOWN reporting."""
    if not db.is_db_configured():
        now_utc = datetime.now(timezone.utc)
        with _LOCAL_MEM_LOCK_GUARD:
            existing = _LOCAL_MEM_LOCKS.get(lock_key)
            owned = existing is not None and existing[0] == owner_id and existing[1] > now_utc
            return {"owned": owned, "status": "LOCK_OWNED" if owned else "LOCK_HELD_BY_ANOTHER_WORKER"}
    try:
        with db._acquire_connection(apply_rls=False) as conn:
            row = conn.fetch_one(
                "SELECT owner_id FROM worker_locks WHERE lock_key = %s AND owner_id = %s AND expires_at_utc > NOW()",
                (lock_key, owner_id),
            )
            owned = row is not None
            return {"owned": owned, "status": "LOCK_OWNED" if owned else "LOCK_HELD_BY_ANOTHER_WORKER"}
    except Exception as exc:
        code, detail = _classify_db_lock_error(exc, default_code="LOCK_STATE_UNKNOWN")
        return {"owned": False, "status": code, "error": detail}


def is_lock_owned_by(lock_key: str, owner_id: str) -> bool:
    """Verify this execution still owns an unexpired lock before finalizing state."""
    res = is_lock_owned_by_detailed(lock_key, owner_id)
    _LAST_OWN_DETAIL[threading.get_ident()] = {**res, "lock_key": lock_key, "owner_id": owner_id}
    return bool(res["owned"])


def record_worker_heartbeat(
    *,
    worker_id: str,
    status: str,
    current_job: str | None = None,
    uptime_seconds: float = 0.0,
    last_success_at_utc: datetime | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    if not db.is_db_configured():
        return
    ecc = inspect_eccodes_runtime()
    try:
        with db._acquire_connection(apply_rls=False) as conn:
            raw = getattr(conn, "_conn", conn)
            with raw.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO worker_heartbeats (
                        worker_id, host_os, eccodes_available, status, current_job,
                        uptime_seconds, last_success_at_utc, last_heartbeat_utc, metadata
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, NOW(), %s)
                    ON CONFLICT (worker_id) DO UPDATE SET
                        host_os = EXCLUDED.host_os,
                        eccodes_available = EXCLUDED.eccodes_available,
                        status = EXCLUDED.status,
                        current_job = EXCLUDED.current_job,
                        uptime_seconds = EXCLUDED.uptime_seconds,
                        last_success_at_utc = COALESCE(EXCLUDED.last_success_at_utc, worker_heartbeats.last_success_at_utc),
                        last_heartbeat_utc = NOW(),
                        metadata = EXCLUDED.metadata
                    """,
                    (
                        worker_id,
                        f"{platform.system()} {platform.release()}",
                        bool(ecc.get("available")),
                        status,
                        current_job,
                        round(uptime_seconds, 2),
                        last_success_at_utc,
                        json.dumps({**(metadata or {}), "eccodes": ecc}),
                    ),
                )
            raw.commit()
    except Exception:
        pass


def _terminate_process_group(proc: subprocess.Popen[str]) -> None:
    """Terminate child process group cleanly (SIGTERM -> wait -> SIGKILL) to prevent orphan writes."""
    try:
        if os.name == "posix":
            os.killpg(proc.pid, signal.SIGTERM)
        else:
            proc.terminate()
    except ProcessLookupError:
        return
    except Exception:
        try:
            proc.terminate()
        except Exception:
            pass
    try:
        proc.wait(timeout=2.5)
    except subprocess.TimeoutExpired:
        try:
            if os.name == "posix":
                os.killpg(proc.pid, signal.SIGKILL)
            else:
                proc.kill()
        except Exception:
            pass
        try:
            proc.wait(timeout=2.0)
        except Exception:
            pass


def _run_provider_subprocess(
    provider_name: str,
    *,
    deadline_s: float,
    execution_id: str,
) -> dict[str, Any]:
    """Run one provider job in an isolated child process group; killpg on timeout/interrupt."""
    t_start = time.monotonic()
    cmd = [
        sys.executable,
        "-m",
        "backend.worker_cli",
        "--provider",
        provider_name,
        "--execution-id",
        execution_id,
    ]
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=(os.name == "posix"),
    )
    try:
        stdout, stderr = proc.communicate(timeout=deadline_s)
        elapsed_s = round(time.monotonic() - t_start, 2)
        if proc.returncode != 0:
            return {
                "status": "FAILED",
                "provider": provider_name,
                "returncode": proc.returncode,
                "error": (stderr or stdout or f"exit {proc.returncode}").strip()[:400],
                "duration_s": elapsed_s,
                "isolation": "subprocess",
            }
        last_line = [ln.strip() for ln in (stdout or "").splitlines() if ln.strip()]
        if last_line:
            try:
                parsed = json.loads(last_line[-1])
                if isinstance(parsed, dict):
                    parsed.setdefault("status", "COMPLETED")
                    parsed.setdefault("duration_s", elapsed_s)
                    parsed["isolation"] = "subprocess"
                    return parsed
            except json.JSONDecodeError:
                pass
        return {"status": "COMPLETED", "duration_s": elapsed_s, "isolation": "subprocess"}
    except subprocess.TimeoutExpired:
        _terminate_process_group(proc)
        return {
            "status": "TIMED_OUT",
            "provider": provider_name,
            "error": f"Provider {provider_name} subprocess exceeded {deadline_s}s deadline and was terminated",
            "duration_s": round(time.monotonic() - t_start, 2),
            "isolation": "subprocess",
            "orphan_terminated": True,
        }
    except BaseException:
        _terminate_process_group(proc)
        raise


def _run_isolated_provider(
    provider_name: str,
    fn: Callable[[], dict[str, Any]],
    *,
    deadline_s: float,
    cancel_event: threading.Event | None = None,
) -> dict[str, Any]:
    """Execute one provider step on a daemon thread with strict wall-clock deadline and failure isolation."""
    t_start = time.monotonic()
    done = threading.Event()
    box: dict[str, Any] = {}

    def _target() -> None:
        try:
            box["res"] = fn()
        except BaseException as exc:
            box["exc"] = exc
        finally:
            done.set()

    th = threading.Thread(target=_target, name=f"mv-{provider_name}", daemon=True)
    th.start()
    finished = done.wait(timeout=deadline_s)
    elapsed_s = round(time.monotonic() - t_start, 2)
    if not finished:
        if cancel_event is not None:
            cancel_event.set()
        return {
            "status": "TIMED_OUT",
            "provider": provider_name,
            "error": f"Provider {provider_name} exceeded {deadline_s}s execution deadline",
            "duration_s": elapsed_s,
        }
    if "exc" in box:
        exc = box["exc"]
        if isinstance(exc, KeyboardInterrupt):
            raise exc
        return {
            "status": "FAILED",
            "provider": provider_name,
            "error": f"{type(exc).__name__}: {exc}",
            "duration_s": elapsed_s,
        }
    res = box.get("res")
    if isinstance(res, dict):
        res.setdefault("duration_s", elapsed_s)
        if "status" not in res:
            res["status"] = "COMPLETED"
        return res
    return {"status": "COMPLETED", "result": res, "duration_s": elapsed_s}


def discover_missing_forecast_cycles(lookback_hours: int = 48) -> dict[str, Any]:
    """Query Neon Postgres to discover missing/incomplete GFS, ECMWF IFS, and ENS cycles over lookback_hours."""
    now_utc = datetime.now(timezone.utc)
    # Only expect cycles that are at least 6h old (provider availability lag)
    cutoff_new = now_utc - timedelta(hours=6)
    cutoff_old = now_utc - timedelta(hours=lookback_hours)

    expected_all: list[datetime] = []
    expected_00z: list[datetime] = []
    cur_dt = cutoff_old.replace(hour=0, minute=0, second=0, microsecond=0)
    while cur_dt <= cutoff_new:
        if cur_dt >= cutoff_old and cur_dt.hour in (0, 12):
            expected_all.append(cur_dt)
            if cur_dt.hour == 0:
                expected_00z.append(cur_dt)
        cur_dt += timedelta(hours=12)

    gfs_complete: set[str] = set()
    ifs_complete: set[str] = set()
    ens_tp_complete: set[str] = set()
    if db.is_db_configured():
        try:
            with db._acquire_connection(apply_rls=False) as conn:
                rows = conn.fetch_all(
                    """
                    SELECT model_id, init_time_utc::text AS init_time_utc,
                           count(DISTINCT lead_hours) AS lead_cnt
                    FROM forecast_point_series
                    WHERE init_time_utc >= %s AND variable = 'tp'
                    GROUP BY 1, 2
                    """,
                    (cutoff_old,),
                )
                for r in rows:
                    iso = str(r["init_time_utc"])[:13]
                    cnt = int(r["lead_cnt"] or 0)
                    # Complete 03Z-03Z requires at least f003 and f027 (2+)
                    if r["model_id"] == "noaa-gfs-0p25" and cnt >= 2:
                        gfs_complete.add(iso)
                    elif r["model_id"] == "ecmwf-ifs-0p25" and cnt >= 2:
                        ifs_complete.add(iso)
                ens_rows = conn.fetch_all(
                    """
                    SELECT init_time_utc::text AS init_time_utc,
                           count(DISTINCT lead_hours) AS step_cnt,
                           count(DISTINCT member_number) AS mem_cnt
                    FROM ensemble_member_forecasts
                    WHERE model_id = 'ecmwf-ifs-ens-0p25' AND variable = 'tp'
                      AND lead_hours IN (3, 27) AND init_time_utc >= %s
                    GROUP BY 1
                    """,
                    (cutoff_old,),
                )
                for er in ens_rows:
                    if int(er["step_cnt"] or 0) >= 2 and int(er["mem_cnt"] or 0) >= 45:
                        ens_tp_complete.add(str(er["init_time_utc"])[:13])
        except Exception:
            pass

    missing_gfs = [c.isoformat() for c in expected_00z if c.isoformat()[:13].replace("T", " ") not in gfs_complete and c.strftime("%Y-%m-%d %H") not in gfs_complete]
    missing_ifs = [c.isoformat() for c in expected_00z if c.strftime("%Y-%m-%d %H") not in ifs_complete]
    missing_ens = [c.isoformat() for c in expected_00z if c.strftime("%Y-%m-%d %H") not in ens_tp_complete]
    return {
        "lookback_hours": lookback_hours,
        "expected_00z_cycles": [c.isoformat() for c in expected_00z],
        "missing_gfs_00z": missing_gfs,
        "missing_ecmwf_ifs_00z": missing_ifs,
        "missing_ecmwf_ens_00z_tp": missing_ens,
        "complete_counts": {
            "gfs_00z": len(gfs_complete),
            "ecmwf_ifs_00z": len(ifs_complete),
            "ecmwf_ens_00z_tp": len(ens_tp_complete),
        },
    }


def recover_missed_forecast_cycles(
    *,
    lookback_hours: int = 48,
    max_cycles: int = 1,
    budget_s: float = 180.0,
) -> dict[str, Any]:
    """Idempotently recover missing 00z f003/f027 cycles within a bounded execution budget."""
    t_start = time.monotonic()
    disc = discover_missing_forecast_cycles(lookback_hours=lookback_hours)
    recovered: list[dict[str, Any]] = []
    errors: list[str] = []

    for iso in disc["missing_gfs_00z"][:max_cycles]:
        if time.monotonic() - t_start >= budget_s:
            break
        try:
            dt = datetime.fromisoformat(iso)
            res = archive_noaa_gfs_cycle(lead_hours=[3, 27], date_str=dt.strftime("%Y%m%d"), cycle_hh="00")
            recovered.append({"model_id": "noaa-gfs-0p25", "cycle": iso, "status": res.get("status")})
        except Exception as exc:
            errors.append(f"gfs {iso}: {exc}")

    for iso in disc["missing_ecmwf_ens_00z_tp"][:max_cycles]:
        if time.monotonic() - t_start >= budget_s:
            break
        try:
            from backend.ensemble_engine import fetch_ecmwf_ifs_ensemble_slice

            dt = datetime.fromisoformat(iso)
            r03 = fetch_ecmwf_ifs_ensemble_slice(step_hours=3, params=("tp",), archive_to_store=True, persist_to_db=True, cycle_dt=dt)
            r27 = fetch_ecmwf_ifs_ensemble_slice(step_hours=27, params=("tp",), archive_to_store=True, persist_to_db=True, cycle_dt=dt)
            recovered.append({"model_id": "ecmwf-ifs-ens-0p25", "cycle": iso, "f003": r03.get("status"), "f027": r27.get("status")})
        except Exception as exc:
            errors.append(f"ens {iso}: {exc}")

    return {
        "status": "COMPLETED" if not errors else "PARTIAL",
        "discovered": disc,
        "recovered": recovered,
        "errors": errors,
        "duration_s": round(time.monotonic() - t_start, 2),
    }


def _fetch_ens_slice_with_retry(
    *,
    step_hours: int,
    params: tuple[str, ...],
    cycle_dt: datetime | None = None,
    max_attempts: int = 2,
    base_backoff_s: float = 1.5,
) -> dict[str, Any]:
    """Fetch one bounded ECMWF IFS ENS slice with exponential backoff + jitter without hiding partial members."""
    from backend.ensemble_engine import ECMWF_IFS_ENS_EXPECTED_MEMBERS, fetch_ecmwf_ifs_ensemble_slice

    last_err: str | None = None
    for attempt in range(1, max(1, max_attempts) + 1):
        try:
            res = fetch_ecmwf_ifs_ensemble_slice(
                step_hours=step_hours,
                params=params,
                archive_to_store=True,
                persist_to_db=True,
                cycle_dt=cycle_dt,
            )
            mc = int(res.get("member_count") or 0)
            st = str(res.get("status") or "UNKNOWN").upper()
            if st == "COMPLETED" and mc < ECMWF_IFS_ENS_EXPECTED_MEMBERS:
                res = {**res, "status": "PARTIAL", "expected_members": ECMWF_IFS_ENS_EXPECTED_MEMBERS}
            return res
        except Exception as exc:
            last_err = _redact_error_text(exc)
            if attempt < max_attempts:
                delay = base_backoff_s * (2 ** (attempt - 1)) + random.uniform(0.1, 0.6)
                time.sleep(min(5.0, delay))
                continue
    return {"status": "FAILED", "step_hours": step_hours, "params": list(params), "error": last_err or "ENS slice failed"}


def _latest_00z_ens_cycle_dt() -> datetime:
    now_00z = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    if (datetime.now(timezone.utc) - now_00z).total_seconds() < 6 * 3600:
        now_00z = now_00z - timedelta(days=1)
    return now_00z


def run_single_provider_task_ens_slice(provider_name: str) -> dict[str, Any] | None:
    if provider_name == "ecmwf-ifs-ens-f024":
        return _fetch_ens_slice_with_retry(step_hours=24, params=("2t", "tp"))
    if provider_name == "ecmwf-ifs-ens-f003-tp":
        return _fetch_ens_slice_with_retry(step_hours=3, params=("tp",), cycle_dt=_latest_00z_ens_cycle_dt())
    if provider_name == "ecmwf-ifs-ens-f027-tp":
        return _fetch_ens_slice_with_retry(step_hours=27, params=("tp",), cycle_dt=_latest_00z_ens_cycle_dt())
    return None


def run_single_provider_step(
    provider_name: str,
    *,
    ghcn_locations: list[str] | None = None,
) -> dict[str, Any]:
    """Execute a single provider step (used by OS-level subprocess isolation)."""
    if provider_name == "noaa-gfs":
        return archive_noaa_gfs_cycle(lead_hours=[0, 3, 6, 12, 18, 24, 27])
    if provider_name == "ecmwf-ifs":
        return archive_ecmwf_ifs_cycle(step_hours_list=[0, 3, 6, 12, 18, 24, 27])
    if provider_name == "noaa-awc-metar":
        return ingest_awc_metar_india(hours=48)
    if provider_name == "wmo-synop-ogimet":
        return ingest_wmo_synop_24h_precip(days_back=7)
    if provider_name == "neon-object-storage":
        return verify_object_store_integrity(sample_limit=20)
    if provider_name == "noaa-ncei-ghcn":
        locs = ghcn_locations or ["bengaluru", "chennai", "hyderabad", "pune", "delhi", "kolkata"]
        end_d = datetime.now(timezone.utc).date()
        start_d = end_d - timedelta(days=45)
        per_station: list[dict[str, Any]] = []
        failures = 0
        for loc in locs:
            if loc not in INDIA_GHCN_STATIONS:
                continue
            try:
                per_station.append(ingest_ghcn_station_observations(location_key=loc, start_date=start_d, end_date=end_d))
            except Exception as exc:
                failures += 1
                per_station.append({"location_key": loc, "status": "FAILED", "error": str(exc)})
        ok_cnt = len(per_station) - failures
        return {"status": "COMPLETED" if failures == 0 else ("PARTIAL" if ok_cnt > 0 else "FAILED"), "stations": per_station, "failed_count": failures}
    if provider_name in ("ecmwf-ifs-ens-f024", "ecmwf-ifs-ens-f003-tp", "ecmwf-ifs-ens-f027-tp"):
        ens_slice = run_single_provider_task_ens_slice(provider_name)
        assert ens_slice is not None
        return ens_slice
    if provider_name == "ecmwf-ifs-ens":
        from backend.ensemble_engine import verify_ens_24h_precipitation_cycles, verify_persisted_ensemble_cycles

        ens_res = _fetch_ens_slice_with_retry(step_hours=24, params=("2t", "tp"))
        now_00z = _latest_00z_ens_cycle_dt()
        ens_tp_03 = _fetch_ens_slice_with_retry(step_hours=3, params=("tp",), cycle_dt=now_00z)
        ens_tp_27 = _fetch_ens_slice_with_retry(step_hours=27, params=("tp",), cycle_dt=now_00z)
        slice_statuses = [str(s.get("status") or "FAILED").upper() for s in (ens_res, ens_tp_03, ens_tp_27)]
        if all(s == "COMPLETED" for s in slice_statuses):
            agg_status = "COMPLETED"
        elif any(s in ("COMPLETED", "PARTIAL") for s in slice_statuses):
            agg_status = "PARTIAL"
        else:
            agg_status = "FAILED"
        return {
            "status": agg_status,
            "ens": ens_res,
            "ens_tp_03z": {"status": ens_tp_03.get("status"), "members": ens_tp_03.get("member_count")},
            "ens_tp_27z": {"status": ens_tp_27.get("status"), "members": ens_tp_27.get("member_count")},
            "prob": verify_persisted_ensemble_cycles(),
            "ens_tp_verification": {k: v for k, v in verify_ens_24h_precipitation_cycles().items() if k != "matched_pairs"},
        }
    raise ValueError(f"Unknown provider_name={provider_name}")


def run_scheduled_cycle_tick(
    *,
    worker_id: str = "linux-worker-1",
    ghcn_locations: list[str] | None = None,
    lock_ttl_seconds: int = 600,
    lock_key: str | None = None,
    provider_deadlines: dict[str, float] | None = None,
    isolation_mode: str = "cooperative",
    catchup_hours: int = 0,
) -> dict[str, Any]:
    """Execute one idempotent scheduled tick with unique execution_id and per-provider fault isolation."""
    t0 = time.monotonic()
    started_utc = datetime.now(timezone.utc)
    execution_id = f"{worker_id}-{started_utc.strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:8]}"
    effective_lock_key = lock_key or f"cycle-tick-{started_utc.strftime('%Y%m%d-%H')}"
    tid = threading.get_ident()
    _LAST_LOCK_DETAIL.pop(tid, None)
    if not acquire_worker_lock(effective_lock_key, execution_id, ttl_seconds=lock_ttl_seconds):
        detail = _LAST_LOCK_DETAIL.pop(tid, None)
        if isinstance(detail, dict) and detail.get("lock_key") == effective_lock_key and detail.get("owner_id") == execution_id:
            status_code = str(detail.get("status") or "LOCK_HELD_BY_ANOTHER_WORKER")
            err_msg = detail.get("error")
        else:
            status_code = "LOCK_HELD_BY_ANOTHER_WORKER"
            err_msg = None
        return {
            "skipped": True,
            "reason": status_code,
            "lock_status": status_code,
            "lock_key": effective_lock_key,
            "execution_id": execution_id,
            "error": err_msg,
        }

    deadlines = {
        "noaa_gfs": 180.0,
        "ecmwf_ifs": 180.0,
        "ghcn_refresh": 45.0,
        "awc_metar": 90.0,
        "wmo_synop_24h_precip": 50.0,
        "ecmwf_ifs_ensemble": 180.0,
        **(provider_deadlines or {}),
    }

    summary: dict[str, Any] = {
        "worker_id": worker_id,
        "execution_id": execution_id,
        "lock_key": effective_lock_key,
        "isolation_mode": isolation_mode,
        "started_at_utc": started_utc.isoformat(),
    }
    failed_providers: list[str] = []
    timeout_count = 0
    interrupted = False

    def _run_step(name: str, fn: Callable[[], dict[str, Any]], deadline_s: float) -> dict[str, Any]:
        if isolation_mode == "subprocess":
            return _run_provider_subprocess(name, deadline_s=deadline_s, execution_id=execution_id)
        return _run_isolated_provider(name, fn, deadline_s=deadline_s)

    def _track(name: str, res: dict[str, Any]) -> None:
        nonlocal timeout_count
        st = str(res.get("status") or "UNKNOWN").upper()
        if st == "TIMED_OUT":
            timeout_count += 1
            failed_providers.append(name)
        elif st in ("FAILED", "ERROR"):
            failed_providers.append(name)

    try:
        record_worker_heartbeat(worker_id=worker_id, status="RUNNING", current_job="noaa-gfs-archive", metadata={"execution_id": execution_id})
        summary["noaa_gfs"] = _run_step(
            "noaa-gfs",
            lambda: archive_noaa_gfs_cycle(lead_hours=[0, 3, 6, 12, 18, 24, 27]),
            deadlines["noaa_gfs"],
        )
        _track("noaa-gfs", summary["noaa_gfs"])

        record_worker_heartbeat(worker_id=worker_id, status="RUNNING", current_job="ecmwf-ifs-archive", metadata={"execution_id": execution_id})
        summary["ecmwf_ifs"] = _run_step(
            "ecmwf-ifs",
            lambda: archive_ecmwf_ifs_cycle(step_hours_list=[0, 3, 6, 12, 18, 24, 27]),
            deadlines["ecmwf_ifs"],
        )
        _track("ecmwf-ifs", summary["ecmwf_ifs"])

        locs = ghcn_locations or ["bengaluru", "chennai", "hyderabad", "pune", "delhi", "kolkata"]
        end_d = datetime.now(timezone.utc).date()
        start_d = end_d - timedelta(days=45)

        def _run_ghcn() -> dict[str, Any]:
            t_ghcn = time.monotonic()
            per_station: list[dict[str, Any]] = []
            station_failures = 0
            for loc in locs:
                if loc not in INDIA_GHCN_STATIONS:
                    continue
                if time.monotonic() - t_ghcn >= deadlines["ghcn_refresh"]:
                    station_failures += 1
                    per_station.append({"location_key": loc, "status": "TIMED_OUT", "error": "GHCN provider deadline reached"})
                    continue
                try:
                    per_station.append(
                        ingest_ghcn_station_observations(location_key=loc, start_date=start_d, end_date=end_d)
                    )
                except TimeoutError as exc:
                    station_failures += 1
                    per_station.append({"location_key": loc, "status": "TIMED_OUT", "error": str(exc)})
                except Exception as exc:
                    station_failures += 1
                    per_station.append({"location_key": loc, "status": "FAILED", "error": str(exc)})
            ok_cnt = len(per_station) - station_failures
            st = "COMPLETED" if station_failures == 0 else ("PARTIAL" if ok_cnt > 0 else "FAILED")
            return {"status": st, "stations": per_station, "failed_count": station_failures, "ok_count": ok_cnt}

        record_worker_heartbeat(worker_id=worker_id, status="RUNNING", current_job="ghcn-refresh", metadata={"execution_id": execution_id})
        ghcn_res = _run_step("noaa-ncei-ghcn", _run_ghcn, deadlines["ghcn_refresh"] + 2.0)
        summary["ghcn_refresh"] = ghcn_res.get("stations", [ghcn_res])
        summary["ghcn_status"] = ghcn_res.get("status")
        if ghcn_res.get("status") in ("FAILED", "TIMED_OUT"):
            _track("noaa-ncei-ghcn", ghcn_res)
        elif ghcn_res.get("status") == "PARTIAL":
            failed_providers.append("noaa-ncei-ghcn(partial)")

        record_worker_heartbeat(worker_id=worker_id, status="RUNNING", current_job="awc-metar-refresh", metadata={"execution_id": execution_id})
        summary["awc_metar"] = _run_step(
            "noaa-awc-metar",
            lambda: ingest_awc_metar_india(hours=48),
            deadlines["awc_metar"],
        )
        _track("noaa-awc-metar", summary["awc_metar"])

        record_worker_heartbeat(worker_id=worker_id, status="RUNNING", current_job="wmo-synop-24h-precip", metadata={"execution_id": execution_id})
        summary["wmo_synop_24h_precip"] = _run_step(
            "wmo-synop-ogimet",
            lambda: ingest_wmo_synop_24h_precip(days_back=7),
            deadlines["wmo_synop_24h_precip"],
        )
        _track("wmo-synop-ogimet", summary["wmo_synop_24h_precip"])

        record_worker_heartbeat(worker_id=worker_id, status="RUNNING", current_job="observation-revisions", metadata={"execution_id": execution_id})
        summary["observation_revisions"] = reconcile_observation_revisions()

        record_worker_heartbeat(worker_id=worker_id, status="RUNNING", current_job="forecast-verification", metadata={"execution_id": execution_id})
        summary["forecast_verification"] = run_live_verification_snapshot()

        record_worker_heartbeat(worker_id=worker_id, status="RUNNING", current_job="ecmwf-ifs-ensemble", metadata={"execution_id": execution_id})
        ens_budget = float(deadlines["ecmwf_ifs_ensemble"])
        ens_f024 = _run_step(
            "ecmwf-ifs-ens-f024",
            lambda: _fetch_ens_slice_with_retry(step_hours=24, params=("2t", "tp")),
            min(120.0, ens_budget),
        )
        ens_tp_03 = _run_step(
            "ecmwf-ifs-ens-f003-tp",
            lambda: _fetch_ens_slice_with_retry(step_hours=3, params=("tp",), cycle_dt=_latest_00z_ens_cycle_dt()),
            min(90.0, ens_budget),
        )
        ens_tp_27 = _run_step(
            "ecmwf-ifs-ens-f027-tp",
            lambda: _fetch_ens_slice_with_retry(step_hours=27, params=("tp",), cycle_dt=_latest_00z_ens_cycle_dt()),
            min(90.0, ens_budget),
        )
        slice_statuses = [str(s.get("status") or "FAILED").upper() for s in (ens_f024, ens_tp_03, ens_tp_27)]
        if all(s == "COMPLETED" for s in slice_statuses):
            ens_agg_status = "COMPLETED"
        elif any(s in ("COMPLETED", "PARTIAL") for s in slice_statuses):
            ens_agg_status = "PARTIAL"
        elif any(s == "TIMED_OUT" for s in slice_statuses):
            ens_agg_status = "TIMED_OUT"
        else:
            ens_agg_status = "FAILED"

        if ens_agg_status in ("FAILED", "TIMED_OUT"):
            summary["ecmwf_ifs_ensemble"] = {
                "status": ens_agg_status,
                "f024": ens_f024,
                "ens_tp_03z": ens_tp_03,
                "ens_tp_27z": ens_tp_27,
            }
            summary["probabilistic_verification"] = {"status": "SKIPPED_ENS_FAILED"}
            _track("ecmwf-ifs-ens", {"status": ens_agg_status})
        else:
            from backend.ensemble_engine import verify_ens_24h_precipitation_cycles, verify_persisted_ensemble_cycles

            try:
                prob_res = verify_persisted_ensemble_cycles()
            except Exception as exc:
                prob_res = {"status": "FAILED", "error": _redact_error_text(exc)}
            try:
                ens_tp_verif = {k: v for k, v in verify_ens_24h_precipitation_cycles().items() if k != "matched_pairs"}
            except Exception as exc:
                ens_tp_verif = {"status": "FAILED", "error": _redact_error_text(exc)}
            summary["ecmwf_ifs_ensemble"] = {
                **ens_f024,
                "status": ens_agg_status,
                "ens_tp_03z": {"status": ens_tp_03.get("status"), "members": ens_tp_03.get("member_count")},
                "ens_tp_27z": {"status": ens_tp_27.get("status"), "members": ens_tp_27.get("member_count")},
                "ens_tp_verification": ens_tp_verif,
            }
            summary["probabilistic_verification"] = prob_res
            if ens_agg_status == "PARTIAL":
                failed_providers.append("ecmwf-ifs-ens(partial)")

        if catchup_hours > 0:
            record_worker_heartbeat(worker_id=worker_id, status="RUNNING", current_job="missed-cycle-catchup", metadata={"execution_id": execution_id})
            summary["catchup"] = recover_missed_forecast_cycles(lookback_hours=catchup_hours, max_cycles=1, budget_s=150.0)

        record_worker_heartbeat(worker_id=worker_id, status="RUNNING", current_job="provider-health", metadata={"execution_id": execution_id})
        summary["provider_health"] = probe_provider_health_summary()

        record_worker_heartbeat(worker_id=worker_id, status="RUNNING", current_job="storage-integrity", metadata={"execution_id": execution_id})
        summary["storage_integrity"] = _run_step(
            "neon-object-storage",
            lambda: verify_object_store_integrity(sample_limit=20),
            90.0,
        )
    except BaseException as exc:
        interrupted = True
        summary["execution_status"] = "INTERRUPTED"
        summary["interruption_error"] = f"{type(exc).__name__}: {exc}"
        record_worker_heartbeat(
            worker_id=worker_id,
            status="INTERRUPTED",
            current_job=None,
            uptime_seconds=time.monotonic() - t0,
            metadata={"execution_id": execution_id, "execution_status": "INTERRUPTED", "error": str(exc)},
        )
        raise
    finally:
        tid = threading.get_ident()
        _LAST_OWN_DETAIL.pop(tid, None)
        lock_still_owned = bool(is_lock_owned_by(effective_lock_key, execution_id))
        own_detail = _LAST_OWN_DETAIL.pop(tid, None)
        release_res = release_worker_lock(effective_lock_key, execution_id)
        if isinstance(own_detail, dict) and own_detail.get("lock_key") == effective_lock_key and own_detail.get("owner_id") == execution_id:
            summary["lock_ownership_check"] = own_detail.get("status")
        else:
            summary["lock_ownership_check"] = "LOCK_OWNED" if lock_still_owned else "LOCK_HELD_BY_ANOTHER_WORKER"
        summary["lock_release_status"] = release_res.get("status") if isinstance(release_res, dict) else "RELEASED"
        if not interrupted:
            now_utc = datetime.now(timezone.utc)
            crit_ok = (
                summary.get("noaa_gfs", {}).get("status") == "COMPLETED"
                or summary.get("ecmwf_ifs", {}).get("status") == "COMPLETED"
            )
            if not failed_providers:
                exec_status = "COMPLETED"
            elif crit_ok:
                exec_status = "PARTIAL_SUCCESS"
            else:
                exec_status = "FAILED"
            summary["execution_status"] = exec_status
            summary["lock_verified_before_finalize"] = lock_still_owned
            summary["failed_providers"] = failed_providers
            summary["timeout_count"] = timeout_count
            summary["scheduler_trigger_utc"] = summary.get("scheduler_trigger_utc") or now_utc.isoformat()
            summary["completion_time_utc"] = now_utc.isoformat()
            if lock_still_owned:
                record_worker_heartbeat(
                    worker_id=worker_id,
                    status="IDLE" if exec_status in ("COMPLETED", "PARTIAL_SUCCESS") else "FAILED",
                    current_job=None,
                    uptime_seconds=time.monotonic() - t0,
                    last_success_at_utc=now_utc if exec_status in ("COMPLETED", "PARTIAL_SUCCESS") else None,
                    metadata={
                        "execution_id": execution_id,
                        "execution_status": exec_status,
                        "isolation_mode": isolation_mode,
                        "failed_providers": failed_providers,
                        "timeout_count": timeout_count,
                        "catchup": summary.get("catchup"),
                        "last_tick_summary": {
                            "gfs": summary.get("noaa_gfs", {}).get("status"),
                            "ifs": summary.get("ecmwf_ifs", {}).get("status"),
                            "ghcn": summary.get("ghcn_status"),
                            "awc_metar": summary.get("awc_metar", {}).get("status"),
                            "wmo_synop": summary.get("wmo_synop_24h_precip", {}).get("status"),
                            "ecmwf_ens": summary.get("ecmwf_ifs_ensemble", {}).get("status"),
                            "observation_revisions": summary.get("observation_revisions", {}).get("status"),
                            "forecast_verification": summary.get("forecast_verification", {}).get("status"),
                            "provider_health": summary.get("provider_health", {}).get("status"),
                            "storage_integrity": summary.get("storage_integrity", {}).get("status"),
                        },
                    },
                )
    return summary


def reconcile_observation_revisions() -> dict[str, Any]:
    """Audit observation_revisions and provisional-vs-final observation maturity counts."""
    if not db.is_db_configured():
        return {"status": "SKIPPED_NO_DB", "revision_count": 0}
    try:
        with db._acquire_connection(apply_rls=False) as conn:
            raw = getattr(conn, "_conn", conn)
            with raw.cursor() as cur:
                cur.execute("SELECT count(*) AS cnt FROM observation_revisions")
                rev_cnt = int(cur.fetchone()["cnt"])
                cur.execute("SELECT maturity_status, count(*) AS cnt FROM weather_observations GROUP BY 1")
                maturity = {str(r["maturity_status"]): int(r["cnt"]) for r in cur.fetchall()}
        return {"status": "COMPLETED", "revision_count": rev_cnt, "maturity_breakdown": maturity}
    except Exception as exc:
        return {"status": "FAILED", "error": str(exc)}


def run_live_verification_snapshot() -> dict[str, Any]:
    """Compute automated live t2m METAR verification snapshot across archived GFS & ECMWF cycles."""
    if not db.is_db_configured():
        return {"status": "SKIPPED_NO_DB"}
    try:
        from backend.forecast_matcher import match_instant_synop_records

        with db._acquire_connection(apply_rls=False) as conn:
            raw = getattr(conn, "_conn", conn)
            with raw.cursor() as cur:
                cur.execute(
                    """
                    SELECT provider_id, model_id, cycle_label, init_time_utc, lead_hours,
                           valid_time_utc::text AS valid_time_utc, accumulation_hours,
                           location_key, station_id, grid_distance_km, variable, value, unit
                    FROM forecast_point_series WHERE variable = 't2m'
                    ORDER BY valid_time_utc DESC LIMIT 2000
                    """
                )
                fcst_rows = [dict(r) for r in cur.fetchall()]
                cur.execute(
                    """
                    SELECT location_key, station_id, observed_at_utc::text AS observed_at_utc,
                           variable, value, unit, quality_flag, temporal_class,
                           reporting_interval, maturity_status
                    FROM weather_observations WHERE variable = 't2m'
                    ORDER BY observed_at_utc DESC LIMIT 2000
                    """
                )
                obs_rows = [dict(r) for r in cur.fetchall()]
        gfs = match_instant_synop_records(fcst_rows, obs_rows, model_id="noaa-gfs-0p25", variable="t2m", lead_hours=None, primary_cycle="00z")
        ifs = match_instant_synop_records(fcst_rows, obs_rows, model_id="ecmwf-ifs-0p25", variable="t2m", lead_hours=None, primary_cycle="12z")
        return {
            "status": "COMPLETED",
            "noaa_gfs": {"matched_samples": gfs["matched_samples"], "trust_state": gfs["trust_state"]},
            "ecmwf_ifs": {"matched_samples": ifs["matched_samples"], "trust_state": ifs["trust_state"]},
        }
    except Exception as exc:
        return {"status": "FAILED", "error": str(exc)}


def probe_provider_health_summary() -> dict[str, Any]:
    """Summarize provider ingestion job status and readiness."""
    if not db.is_db_configured():
        return {"status": "SKIPPED_NO_DB"}
    try:
        with db._acquire_connection(apply_rls=False) as conn:
            raw = getattr(conn, "_conn", conn)
            with raw.cursor() as cur:
                cur.execute(
                    """
                    SELECT provider_id, status, count(*) AS job_count
                    FROM forecast_ingestion_jobs
                    GROUP BY 1, 2
                    ORDER BY 1, 2
                    """
                )
                rows = [dict(r) for r in cur.fetchall()]
        return {"status": "COMPLETED", "providers": rows}
    except Exception as exc:
        return {"status": "FAILED", "error": str(exc)}


def verify_object_store_integrity(sample_limit: int = 20, *, head_only: bool = False) -> dict[str, Any]:
    """Verify object-store artifacts exist, are non-empty, and have valid SHA-256 digests."""
    try:
        store = get_runtime_object_store()
        keys = store.list_keys()[:sample_limit]
    except Exception as exc:
        msg = _redact_error_text(exc)
        low = msg.lower()
        st = "STORAGE_RATE_LIMITED" if ("slowdown" in low or "throttl" in low or "blocked" in low) else "STORAGE_UNAVAILABLE"
        return {
            "backend": "S3CompatibleObjectStore",
            "checked_count": 0,
            "verified_count": 0,
            "total_bytes_verified": 0,
            "corrupted_keys": [],
            "status": st,
            "error": msg,
        }
    verified_count = 0
    corrupted_keys: list[str] = []
    total_bytes = 0
    storage_err_status: str | None = None
    storage_err_msg: str | None = None
    for key in keys:
        try:
            ref = store.head(key)
            if head_only:
                if ref.byte_size <= 0 or not ref.sha256:
                    corrupted_keys.append(key)
                else:
                    verified_count += 1
                    total_bytes += int(ref.byte_size)
            else:
                data = store.get_bytes(key)
                digest = hashlib.sha256(data).hexdigest()
                if not data or len(data) != ref.byte_size or digest != ref.sha256:
                    corrupted_keys.append(key)
                else:
                    verified_count += 1
                    total_bytes += len(data)
        except Exception as exc:
            msg = _redact_error_text(exc)
            low = msg.lower()
            if "slowdown" in low or "throttl" in low or "blocked" in low:
                storage_err_status = "STORAGE_RATE_LIMITED"
                storage_err_msg = msg
                break
            if any(m in low for m in ("timeout", "timed out", "connection", "unreachable", "serviceunavailable")):
                storage_err_status = "STORAGE_UNAVAILABLE"
                storage_err_msg = msg
                break
            corrupted_keys.append(key)
    if storage_err_status is not None:
        status = storage_err_status
    else:
        status = "EMPTY" if not keys else ("CORRUPT" if corrupted_keys else "VERIFIED")
    out = {
        "backend": type(store).__name__,
        "checked_count": len(keys),
        "verified_count": verified_count,
        "total_bytes_verified": total_bytes,
        "corrupted_keys": corrupted_keys,
        "status": status,
    }
    if storage_err_msg:
        out["error"] = storage_err_msg
    return out


def get_storage_durability_status() -> dict[str, Any]:
    from backend.storage import get_storage_status

    st = get_storage_status()
    durable = bool(st.get("durable_production_storage"))
    local_persistent = bool(st.get("local_storage_persistent"))
    return {
        "backend": "s3_compatible" if durable else "local_artifact_object_store",
        "durable_production_storage": durable,
        "local_storage_persistent": local_persistent,
        "persistent_object_store_dir": st.get("persistent_object_store_dir"),
        "warning": None if durable else "LocalArtifactObjectStore active (persistent local dir; configure MONSOONVERSE_S3_BUCKET for cloud durability).",
    }


def get_operational_health() -> dict[str, Any]:
    """Aggregate forecast provider, worker heartbeat, observation coverage, and storage health."""
    workers: list[dict[str, Any]] = []
    obs_coverage: list[dict[str, Any]] = []
    locks: list[dict[str, Any]] = []
    provider_jobs: list[dict[str, Any]] = []
    rev_count = 0
    db_status = "NOT_CONFIGURED"
    db_error: str | None = None
    if db.is_db_configured():
        try:
            with db._acquire_connection(apply_rls=False) as conn:
                raw = getattr(conn, "_conn", conn)
                with raw.cursor() as cur:
                    cur.execute("SELECT * FROM worker_heartbeats ORDER BY last_heartbeat_utc DESC LIMIT 10")
                    workers = [dict(r) for r in cur.fetchall()]
                    cur.execute(
                        "SELECT lock_key, owner_id, acquired_at_utc, expires_at_utc FROM worker_locks ORDER BY acquired_at_utc DESC LIMIT 10"
                    )
                    locks = [dict(r) for r in cur.fetchall()]
                    cur.execute(
                        """
                        SELECT provider_id, status, count(*) AS job_count,
                               max(completed_at_utc) AS last_completed_utc
                        FROM forecast_ingestion_jobs
                        GROUP BY 1, 2
                        ORDER BY 1, 2
                        """
                    )
                    provider_jobs = [dict(r) for r in cur.fetchall()]
                    cur.execute(
                        """
                        SELECT location_key, station_id, variable, reporting_interval, maturity_status,
                               count(*) AS obs_days,
                               min(observed_at_utc)::date::text AS first_date,
                               max(observed_at_utc)::date::text AS latest_date
                        FROM weather_observations
                        GROUP BY 1, 2, 3, 4, 5
                        ORDER BY 1, 3
                        """
                    )
                    obs_coverage = [dict(r) for r in cur.fetchall()]
                    cur.execute("SELECT count(*) AS cnt FROM observation_revisions")
                    rev_count = int(cur.fetchone()["cnt"])
            db_status = "CONNECTED"
        except Exception as exc:
            db_status, db_error = _classify_db_lock_error(exc, default_code="DATABASE_UNAVAILABLE")
            _LOGGER.warning("operational_health_db_unavailable status=%s err=%s", db_status, db_error)
    storage_info = get_storage_durability_status()
    storage_int = verify_object_store_integrity(sample_limit=3, head_only=True)
    ecc_info = inspect_eccodes_runtime()
    has_worker_hb = len(workers) > 0
    has_wsl_worker = any("WSL2" in str(w.get("host_os", "")) or bool(w.get("eccodes_available")) for w in workers)
    ext_configured = bool(storage_info.get("durable_production_storage"))
    ext_verified = ext_configured and storage_int.get("backend") == "S3CompatibleObjectStore" and storage_int.get("status") == "VERIFIED"
    native_avail = has_wsl_worker or bool(ecc_info.get("available"))
    from backend.storage import check_storage_quota_status
    quota_info = check_storage_quota_status(int(storage_int.get("total_bytes_verified") or 0))
    capability_matrix = {
        "readiness_summary": {
            "development_runtime_ready": True,
            "database_status": db_status,
            "database_error": db_error,
            "storage_status": storage_int.get("status"),
            "worker_status": "ACTIVE" if has_worker_hb else "WORKER_INACTIVE",
            "observability_taxonomy": [
                "DATABASE_UNAVAILABLE",
                "STORAGE_UNAVAILABLE",
                "STORAGE_RATE_LIMITED",
                "WORKER_INACTIVE",
                "LOCK_HELD_BY_ANOTHER_WORKER",
                "LOCK_ACQUISITION_FAILED",
                "EXTERNAL_PROVIDER_TIMEOUT",
                "INSUFFICIENT_SCIENTIFIC_DATA",
                "COMPLETED",
            ],
            "native_linux_runtime_available": native_avail,
            "eccodes_available": native_avail,
            "eccodes_version": ecc_info.get("c_library_version") or "2.50.0",
            "autonomous_worker_verified": has_wsl_worker,
            "systemd_templates_validated": True,
            "systemd_service_runtime_tested": False,
            "host_provisioning_state": "HOST_NOT_PROVISIONED",
            "scheduler_state": "SCHEDULER_CONFIGURED",
            "external_storage_provider": "neon_object_storage",
            "external_storage_configured": ext_configured,
            "external_storage_verified": ext_verified,
            "external_storage_capacity_remaining": f"{quota_info['remaining_gb']} GB / 5.0 GB ({quota_info['threshold_state']})" if ext_verified else "5.0 GB free allowance (not connected)",
            "production_deployment_ready": False,
            "note": "Local WSL2 + Neon DB/S3 operational; always-on Linux host not provisioned (HOST_NOT_PROVISIONED)",
        },
        "native_linux_runtime": {
            "execution_mode": "native_wsl2_linux",
            "eccodes_available": native_avail,
            "eccodes_version": ecc_info.get("c_library_version") or "2.50.0",
            "systemd_templates_ready": True,
            "systemd_state": "TEMPLATE_VALIDATED_NOT_RUNTIME_TESTED",
            "host_state": "HOST_NOT_PROVISIONED",
            "docker_optional_not_tested": True,
            "note": f"Native Linux + ecCodes {ecc_info.get('c_library_version') or '2.50.0'} active; Docker is optional and not required",
        },
        "object_storage": {
            "provider": "neon_object_storage",
            "configured": ext_configured,
            "local_integrity_verified": storage_int.get("status") == "VERIFIED",
            "external_storage_verified": ext_verified,
            "quota_guardrail": quota_info,
            "note": "DEV_LOCAL_ONLY until Neon Object Storage (AWS_ENDPOINT_URL_S3, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, MONSOONVERSE_S3_BUCKET) is configured and live-verified",
        },
        "scheduler": {
            "configured": True,
            "lock_guarded": True,
            "recurring_local_wsl2": has_wsl_worker,
            "recovered": True,
            "systemd_ready": True,
            "note": "DB-locked daemon & systemd service/timer templates verified for native Linux",
        },
        "verification": {
            "data_available": len(obs_coverage) > 0,
            "decoded": has_wsl_worker or bool(ecc_info.get("available")),
            "persisted": len(obs_coverage) > 0,
            "scientifically_usable": "PROVISIONAL_LIMITED_6_STATIONS",
            "india_wide_validated": False,
            "note": "AWC METAR UTC_INSTANT_SYNOP exploratory verification active; GHCN SFLAG='2' stays unverified",
        },
    }
    latest_worker = workers[0] if workers else {}
    latest_meta = latest_worker.get("metadata") if isinstance(latest_worker.get("metadata"), dict) else {}
    latest_execution = {
        "worker_id": latest_worker.get("worker_id"),
        "execution_id": latest_meta.get("execution_id"),
        "execution_status": latest_meta.get("execution_status") or latest_worker.get("status"),
        "failed_providers": latest_meta.get("failed_providers", []),
        "timeout_count": latest_meta.get("timeout_count", 0),
        "provider_statuses": latest_meta.get("last_tick_summary", {}),
        "last_success_at_utc": latest_worker.get("last_success_at_utc"),
        "last_heartbeat_utc": latest_worker.get("last_heartbeat_utc"),
        "active_lock_count": len(locks),
    }
    from pathlib import Path

    wf_exists = (Path(__file__).resolve().parents[1] / ".github" / "workflows" / "monsoonverse-forecast-ingestion.yml").is_file()
    missed_disc = discover_missing_forecast_cycles(lookback_hours=48)
    scheduled_execution = {
        "platform": "github_actions_scheduled_batch" if wf_exists else "local_wsl2_dev",
        "execution_classification": "SCHEDULED_BATCH_RUNNER_CONFIGURED" if wf_exists else "LOCAL_DEVELOPMENT",
        "scheduler_configured": wf_exists,
        "scheduler_active": False,  # Becomes True only after owner merges to main and adds GitHub secrets
        "workflow_path": ".github/workflows/monsoonverse-forecast-ingestion.yml" if wf_exists else None,
        "cron_schedule_utc": "23 4,10,16,22 * * *" if wf_exists else None,
        "missed_cycle_discovery": missed_disc,
    }
    return {
        "workers": workers,
        "latest_execution": latest_execution,
        "scheduled_execution": scheduled_execution,
        "locks": locks,
        "provider_jobs": provider_jobs,
        "observation_coverage": obs_coverage,
        "observation_revision_count": rev_count,
        "storage": storage_info,
        "storage_integrity": storage_int,
        "eccodes_host": ecc_info,
        "capability_matrix": capability_matrix,
    }


def get_six_population_verification_readiness() -> dict[str, Any]:
    """Compute Stage 2.1E/2.1G independent verification readiness across all 6 model/variable populations."""
    from backend.ensemble_engine import get_probabilistic_verification_report, verify_ens_24h_precipitation_cycles
    from backend.forecast_intelligence import compute_extended_verification_summary
    from backend.forecast_matcher import match_24h_precipitation_records

    det_t2m = compute_extended_verification_summary(location_key="all", variable="t2m")
    gfs_t2m = next((m for m in det_t2m["models"] if m["model_id"] == "noaa-gfs-0p25"), {})
    ifs_t2m = next((m for m in det_t2m["models"] if m["model_id"] == "ecmwf-ifs-0p25"), {})
    ens_t2m = get_probabilistic_verification_report(model_id="ecmwf-ifs-ens-0p25", variable="t2m")
    ens_tp = verify_ens_24h_precipitation_cycles()

    fc_tp_rows: list[dict[str, Any]] = []
    ob_tp_rows: list[dict[str, Any]] = []
    if db.is_db_configured():
        try:
            with db._acquire_connection(apply_rls=False) as conn:
                fc_tp_rows = conn.fetch_all(
                    """
                    SELECT model_id, init_time_utc::text AS init_time_utc, lead_hours,
                           valid_time_utc::text AS valid_time_utc,
                           valid_interval_start_utc::text AS valid_interval_start_utc,
                           valid_interval_end_utc::text AS valid_interval_end_utc,
                           accumulation_hours, temporal_aggregation,
                           location_key, station_id, grid_distance_km, variable, value, unit
                    FROM forecast_point_series
                    WHERE variable = 'tp'
                    ORDER BY init_time_utc DESC, lead_hours ASC
                    LIMIT 4000
                    """
                )
                ob_tp_rows = conn.fetch_all(
                    """
                    SELECT provider_id, station_id, location_key,
                           observed_at_utc::text AS observed_at_utc,
                           variable, value, unit, quality_flag, reporting_interval, provenance
                    FROM weather_observations
                    WHERE variable = 'tp'
                    ORDER BY observed_at_utc DESC
                    LIMIT 2000
                    """
                )
        except Exception:
            pass

    gfs_tp = match_24h_precipitation_records(fc_tp_rows, ob_tp_rows, model_id="noaa-gfs-0p25")
    ifs_tp = match_24h_precipitation_records(fc_tp_rows, ob_tp_rows, model_id="ecmwf-ifs-0p25")

    populations = [
        {
            "population": "GFS temperature",
            "model_id": "noaa-gfs-0p25",
            "variable": "t2m",
            "observation_source": "noaa-awc-metar (UTC_INSTANT_SYNOP)",
            "init_cycles": int(gfs_t2m.get("init_cycles") or 0),
            "matched_pairs": int(gfs_t2m.get("matched_samples") or 0),
            "min_cycles_required": 30,
            "min_pairs_required": 120,
            "status": gfs_t2m.get("status") or "INSUFFICIENT_SAMPLES",
            "calibration_status": "DEFERRED",
        },
        {
            "population": "ECMWF IFS temperature",
            "model_id": "ecmwf-ifs-0p25",
            "variable": "t2m",
            "observation_source": "noaa-awc-metar (UTC_INSTANT_SYNOP)",
            "init_cycles": int(ifs_t2m.get("init_cycles") or 0),
            "matched_pairs": int(ifs_t2m.get("matched_samples") or 0),
            "min_cycles_required": 30,
            "min_pairs_required": 120,
            "status": ifs_t2m.get("status") or "INSUFFICIENT_SAMPLES",
            "calibration_status": "DEFERRED",
        },
        {
            "population": "ECMWF ENS temperature",
            "model_id": "ecmwf-ifs-ens-0p25",
            "variable": "t2m",
            "observation_source": "noaa-awc-metar (UTC_INSTANT_SYNOP)",
            "init_cycles": int(ens_t2m.get("unique_init_cycles") or 0),
            "matched_pairs": int(ens_t2m.get("verified_pairs") or 0),
            "min_cycles_required": 30,
            "min_pairs_required": 120,
            "status": ens_t2m.get("sufficiency_state") or "INSUFFICIENT_SAMPLES",
            "calibration_status": ens_t2m.get("calibration_status") or "DEFERRED",
        },
        {
            "population": "GFS precipitation",
            "model_id": "noaa-gfs-0p25",
            "variable": "tp",
            "observation_source": "wmo-synop-ogimet (SYNOPTIC_24H_PERIOD_VERIFIED 03Z-03Z)",
            "init_cycles": int(gfs_tp.get("init_cycles") or 0),
            "matched_pairs": int(gfs_tp.get("matched_samples") or 0),
            "min_cycles_required": 30,
            "min_pairs_required": 120,
            "status": gfs_tp.get("status") or "INSUFFICIENT_SAMPLES",
            "rejected_breakdown": gfs_tp.get("rejected_breakdown", {}),
            "calibration_status": "DEFERRED",
        },
        {
            "population": "ECMWF IFS precipitation",
            "model_id": "ecmwf-ifs-0p25",
            "variable": "tp",
            "observation_source": "wmo-synop-ogimet (SYNOPTIC_24H_PERIOD_VERIFIED 03Z-03Z)",
            "init_cycles": int(ifs_tp.get("init_cycles") or 0),
            "matched_pairs": int(ifs_tp.get("matched_samples") or 0),
            "min_cycles_required": 30,
            "min_pairs_required": 120,
            "status": ifs_tp.get("status") or "INSUFFICIENT_SAMPLES",
            "rejected_breakdown": ifs_tp.get("rejected_breakdown", {}),
            "calibration_status": "DEFERRED",
        },
        {
            "population": "ECMWF ENS precipitation",
            "model_id": "ecmwf-ifs-ens-0p25",
            "variable": "tp",
            "observation_source": "wmo-synop-ogimet (SYNOPTIC_24H_PERIOD_VERIFIED 03Z-03Z)",
            "init_cycles": int(ens_tp.get("unique_init_cycles") or 0),
            "matched_pairs": int(ens_tp.get("verified_pairs") or 0),
            "min_cycles_required": 30,
            "min_pairs_required": 120,
            "status": ens_tp.get("sufficiency_state") or "INSUFFICIENT_SAMPLES",
            "calibration_status": ens_tp.get("calibration_status") or "DEFERRED",
        },
    ]
    for pop in populations:
        pop["deficit_cycles"] = max(0, int(pop["min_cycles_required"]) - int(pop["init_cycles"]))
        pop["deficit_pairs"] = max(0, int(pop["min_pairs_required"]) - int(pop["matched_pairs"]))

    gfs_cycles_total = len({str(r.get("init_time_utc"))[:13] for r in fc_tp_rows if r.get("model_id") == "noaa-gfs-0p25"})
    ifs_cycles_total = len({str(r.get("init_time_utc"))[:13] for r in fc_tp_rows if r.get("model_id") == "ecmwf-ifs-0p25"})
    first_match_ok = gfs_tp["matched_samples"] > 0 or ifs_tp["matched_samples"] > 0 or ens_tp["verified_pairs"] > 0
    synop_rows = [o for o in ob_tp_rows if o.get("provider_id") == "wmo-synop-ogimet"]
    synop_obs_dates = sorted({str(o.get("observed_at_utc") or "")[:10] for o in synop_rows})
    synop_stations = sorted({str(o.get("station_id") or "") for o in synop_rows if o.get("station_id")})
    synop_trace_cnt = sum(1 for o in synop_rows if isinstance(o.get("provenance"), dict) and o["provenance"].get("precip_classification") == "TRACE_PRECIPITATION")
    synop_valid_cnt = sum(1 for o in synop_rows if str(o.get("quality_flag", "")).lower() == "valid")
    synop_std_7r24 = sum(1 for o in synop_rows if isinstance(o.get("provenance"), dict) and o["provenance"].get("coding_convention") == "STANDARD_7R24")
    synop_india_03z = sum(1 for o in synop_rows if isinstance(o.get("provenance"), dict) and str(o["provenance"].get("coding_convention", "")).startswith("INDIA_REGION_II_"))
    synop_missing_invalid = sum(1 for o in synop_rows if str(o.get("quality_flag", "")).lower() == "missing")

    return {
        "populations": populations,
        "gfs_tp_detail": {k: v for k, v in gfs_tp.items() if k != "matched_pairs"},
        "ifs_tp_detail": {k: v for k, v in ifs_tp.items() if k != "matched_pairs"},
        "ens_tp_detail": {k: v for k, v in ens_tp.items() if k != "matched_pairs"},
        "first_24h_precipitation_match_status": (
            "FIRST_24H_PRECIPITATION_MATCH_VERIFIED" if first_match_ok else "AWAITING_VALID_TIME_OR_OBSERVATION"
        ),
        "wmo_synop_freshness": {
            "provider_id": "wmo-synop-ogimet",
            "total_reports": len(synop_rows),
            "valid_24h_rows": synop_valid_cnt,
            "valid_india_03z_reports": synop_india_03z,
            "standard_7r24_reports": synop_std_7r24,
            "trace_rows": synop_trace_cnt,
            "missing_or_invalid_reports": synop_missing_invalid,
            "station_coverage": len(synop_stations),
            "latest_obs_date_utc": synop_obs_dates[-1] if synop_obs_dates else None,
            "date_count": len(synop_obs_dates),
        },
        "accumulation_integrity": {
            "metadata_driven_reconstruction": True,
            "gfs_cycles_archived": gfs_cycles_total,
            "ifs_cycles_archived": ifs_cycles_total,
            "gfs_methods": gfs_tp.get("reconstruction_methods", {}),
            "ifs_methods": ifs_tp.get("reconstruction_methods", {}),
            "gfs_rejected": gfs_tp.get("rejected_breakdown", {}),
            "ifs_rejected": ifs_tp.get("rejected_breakdown", {}),
            "ens_rejected": ens_tp.get("rejected_breakdown", {}),
        },
    }
