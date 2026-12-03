"""Deduplicated operational weather metadata, archive persistence, and TTL cache."""
from __future__ import annotations

import json
import os
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend import db
from backend.storage import (
    LocalArtifactObjectStore,
    ObjectStorageBackend,
    S3CompatibleObjectStore,
    get_storage_status,
    resolve_persistent_object_store_dir,
)
from backend.weather_contracts import (
    ForecastPoint,
    LocationMetadata,
    ObservationPoint,
    ProviderHealthState,
    ProviderStatusSnapshot,
    WeatherWarningRecord,
)


def get_runtime_object_store() -> ObjectStorageBackend:
    """Return S3CompatibleObjectStore when configured (or fail loudly on partial config), else LocalArtifactObjectStore."""
    status = get_storage_status()
    if status.get("durable_production_storage") or status.get("neon_storage_partial_config"):
        return S3CompatibleObjectStore()
    return LocalArtifactObjectStore(resolve_persistent_object_store_dir())


class InMemoryWeatherStore:
    """Thread-safe fallback store when database persistence is dormant/offline."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.runs: dict[tuple[str, str, str, str], dict[str, Any]] = {}
        self.points: list[ForecastPoint] = []
        self.observations: list[ObservationPoint] = []
        self.warnings: list[WeatherWarningRecord] = []
        self.health: dict[str, ProviderStatusSnapshot] = {}

    def record_run(self, run: dict[str, Any]) -> None:
        key = (run["provider_id"], run["model_id"], run["init_time_utc"], run["model_version"])
        with self._lock:
            if key not in self.runs:
                self.runs[key] = run

    def add_points(self, pts: list[ForecastPoint]) -> int:
        added = 0
        with self._lock:
            existing = {
                (p.provider_id, p.model_id, p.init_time_utc, p.valid_time_utc, p.location_key, p.variable, p.accumulation_interval_hours)
                for p in self.points
            }
            for pt in pts:
                k = (pt.provider_id, pt.model_id, pt.init_time_utc, pt.valid_time_utc, pt.location_key, pt.variable, pt.accumulation_interval_hours)
                if k not in existing:
                    self.points.append(pt)
                    existing.add(k)
                    added += 1
        return added

    def add_observations(self, obs: list[ObservationPoint]) -> int:
        added = 0
        with self._lock:
            existing = {(o.provider_id, o.station_id, o.observed_at_utc, o.variable) for o in self.observations}
            for o in obs:
                k = (o.provider_id, o.station_id, o.observed_at_utc, o.variable)
                if k not in existing:
                    self.observations.append(o)
                    existing.add(k)
                    added += 1
        return added

    def add_warnings(self, warnings: list[WeatherWarningRecord]) -> int:
        added = 0
        with self._lock:
            existing = {(w.provider_id, w.warning_id, w.issued_at_utc) for w in self.warnings}
            for w in warnings:
                k = (w.provider_id, w.warning_id, w.issued_at_utc)
                if k not in existing:
                    self.warnings.append(w)
                    existing.add(k)
                    added += 1
        return added


_MEM_STORE = InMemoryWeatherStore()


def get_memory_store() -> InMemoryWeatherStore:
    return _MEM_STORE


def _phase2_tables_ready() -> bool:
    if not db.is_db_configured():
        return False
    try:
        with db._acquire_connection(apply_rls=False) as conn:
            row = conn.fetch_one("SELECT to_regclass('public.forecast_runs') AS tbl")
            return bool(row and row.get("tbl"))
    except Exception:
        return False


def save_location_metadata(loc: LocationMetadata) -> None:
    if not _phase2_tables_ready():
        return
    try:
        with db._acquire_connection(apply_rls=False) as conn:
            conn.execute_write(
                """
                INSERT INTO weather_locations (location_key, canonical_name, state, district, lat, lon, timezone_name)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (location_key) DO UPDATE SET
                    canonical_name = EXCLUDED.canonical_name,
                    state = EXCLUDED.state,
                    district = EXCLUDED.district
                """,
                (loc.location_key, loc.canonical_name, loc.state, loc.district or "", loc.lat, loc.lon, loc.timezone_name),
            )
    except Exception:
        pass


def archive_forecast_run_and_points(
    run_meta: dict[str, Any],
    points: list[ForecastPoint],
) -> tuple[int | None, int]:
    """Persist forecast run & deduplicated points (never overwrites existing runs)."""
    _MEM_STORE.record_run(run_meta)
    mem_added = _MEM_STORE.add_points(points)
    if not _phase2_tables_ready():
        return None, mem_added

    try:
        with db._acquire_connection(apply_rls=False) as conn:
            cur = conn._conn.cursor()
            cur.execute(
                """
                INSERT INTO forecast_runs (
                    provider_id, model_id, model_version, init_time_utc, cycle_label,
                    spatial_resolution, artifact_uri, artifact_sha256, status, metadata
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                ON CONFLICT (provider_id, model_id, init_time_utc, model_version) DO UPDATE SET
                    status = EXCLUDED.status
                RETURNING id
                """,
                (
                    run_meta["provider_id"],
                    run_meta["model_id"],
                    run_meta.get("model_version", "1.0"),
                    run_meta["init_time_utc"],
                    run_meta.get("cycle_label", run_meta.get("model_version", "latest")),
                    run_meta.get("spatial_resolution", "0.25 deg"),
                    run_meta.get("artifact_uri"),
                    run_meta.get("artifact_sha256"),
                    run_meta.get("status", "completed"),
                    json.dumps(run_meta),
                ),
            )
            run_row = cur.fetchone()
            run_id = int(run_row["id"]) if isinstance(run_row, dict) else int(run_row[0])

            pt_rows = [
                (
                    run_id,
                    pt.location_key,
                    pt.lat,
                    pt.lon,
                    pt.valid_time_utc.isoformat(),
                    pt.lead_hours,
                    pt.variable,
                    pt.value,
                    pt.unit,
                    pt.original_value,
                    pt.original_unit,
                    pt.accumulation_interval_hours if pt.accumulation_interval_hours is not None else -1,
                    pt.temporal_class.value,
                    json.dumps(pt.provenance.model_dump(mode="json")),
                )
                for pt in points
            ]
            if pt_rows:
                cur.executemany(
                    """
                    INSERT INTO forecast_points (
                        run_id, location_key, lat, lon, valid_time_utc, lead_hours, variable,
                        value, unit, original_value, original_unit, accumulation_hours, temporal_class, provenance
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                    ON CONFLICT (run_id, location_key, valid_time_utc, variable, accumulation_hours) DO NOTHING
                    """,
                    pt_rows,
                )
                inserted_db = max(0, cur.rowcount) if cur.rowcount and cur.rowcount > 0 else len(pt_rows)
            else:
                inserted_db = 0
            cur.close()
            conn._conn.commit()
            return run_id, max(mem_added, inserted_db)
    except Exception:
        return None, mem_added


def record_provider_health(snap: ProviderStatusSnapshot) -> None:
    _MEM_STORE.health[snap.provider_id] = snap
    if not _phase2_tables_ready():
        return
    try:
        with db._acquire_connection(apply_rls=False) as conn:
            conn.execute_write(
                """
                INSERT INTO provider_health_log (
                    provider_id, state, last_success_at_utc, last_failure_at_utc,
                    last_data_at_utc, latency_ms, error_category, retry_count, detail, updated_at_utc
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                ON CONFLICT (provider_id) DO UPDATE SET
                    state = EXCLUDED.state,
                    last_success_at_utc = COALESCE(EXCLUDED.last_success_at_utc, provider_health_log.last_success_at_utc),
                    last_failure_at_utc = COALESCE(EXCLUDED.last_failure_at_utc, provider_health_log.last_failure_at_utc),
                    last_data_at_utc = COALESCE(EXCLUDED.last_data_at_utc, provider_health_log.last_data_at_utc),
                    latency_ms = EXCLUDED.latency_ms,
                    error_category = EXCLUDED.error_category,
                    retry_count = EXCLUDED.retry_count,
                    detail = EXCLUDED.detail,
                    updated_at_utc = NOW()
                """,
                (
                    snap.provider_id,
                    snap.state.value,
                    snap.last_success_at_utc.isoformat() if snap.last_success_at_utc else None,
                    snap.last_failure_at_utc.isoformat() if snap.last_failure_at_utc else None,
                    snap.last_data_at_utc.isoformat() if snap.last_data_at_utc else None,
                    snap.latency_ms,
                    snap.error_category,
                    snap.retry_count,
                    (snap.detail or "")[:400],
                ),
            )
    except Exception:
        pass


def load_recent_runs(limit: int = 20) -> list[dict[str, Any]]:
    if _phase2_tables_ready():
        try:
            with db._acquire_connection(apply_rls=False) as conn:
                rows = conn.fetch_all(
                    """
                    SELECT id, provider_id, model_id, model_version, init_time_utc, cycle_label,
                           spatial_resolution, artifact_uri, artifact_sha256, status, ingested_at_utc, metadata
                    FROM forecast_runs
                    ORDER BY init_time_utc DESC, ingested_at_utc DESC
                    LIMIT %s
                    """,
                    (max(1, min(100, limit)),),
                )
                out: list[dict[str, Any]] = []
                for r in rows:
                    item = dict(r)
                    for k in ("init_time_utc", "ingested_at_utc"):
                        if item.get(k) is not None and hasattr(item[k], "isoformat"):
                            item[k] = item[k].isoformat()
                    out.append(item)
                if out:
                    return out
        except Exception:
            pass
    return sorted(_MEM_STORE.runs.values(), key=lambda x: x.get("init_time_utc", ""), reverse=True)[:limit]


def save_observations(observations: list[ObservationPoint]) -> int:
    """Persist deduplicated station observations to memory and Neon PostgreSQL."""
    mem_added = _MEM_STORE.add_observations(observations)
    if not observations or not _phase2_tables_ready():
        return mem_added
    try:
        with db._acquire_connection(apply_rls=False) as conn:
            cur = conn._conn.cursor()
            inserted = 0
            for o in observations:
                cur.execute(
                    """
                    INSERT INTO weather_observations (
                        provider_id, station_id, location_key, lat, lon, observed_at_utc,
                        variable, value, unit, original_value, original_unit, quality_flag,
                        temporal_class, provenance
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                    ON CONFLICT (provider_id, station_id, observed_at_utc, variable) DO NOTHING
                    """,
                    (
                        o.provider_id,
                        o.station_id,
                        o.location_key,
                        o.lat,
                        o.lon,
                        o.observed_at_utc.isoformat(),
                        o.variable,
                        o.value,
                        o.unit,
                        o.original_value,
                        o.original_unit,
                        o.quality_flag.value,
                        o.temporal_class.value,
                        json.dumps(o.provenance.model_dump(mode="json")),
                    ),
                )
                inserted += cur.rowcount
            cur.close()
            conn._conn.commit()
            return max(mem_added, inserted)
    except Exception:
        return mem_added


def save_warnings(warnings: list[WeatherWarningRecord]) -> int:
    """Persist deduplicated official IMD warnings to memory and Neon PostgreSQL."""
    mem_added = _MEM_STORE.add_warnings(warnings)
    if not warnings or not _phase2_tables_ready():
        return mem_added
    try:
        with db._acquire_connection(apply_rls=False) as conn:
            cur = conn._conn.cursor()
            inserted = 0
            for w in warnings:
                cur.execute(
                    """
                    INSERT INTO weather_warnings (
                        warning_id, provider_id, issuer, severity, kind, region_name, district_name,
                        headline, original_text, issued_at_utc, valid_from_utc, valid_to_utc,
                        source_url, provenance
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                    ON CONFLICT (provider_id, warning_id, issued_at_utc) DO NOTHING
                    """,
                    (
                        w.warning_id,
                        w.provider_id,
                        w.issuer,
                        w.severity,
                        w.kind.value,
                        w.region_name,
                        w.district_name,
                        w.headline,
                        w.original_text,
                        w.issued_at_utc.isoformat(),
                        w.valid_from_utc.isoformat(),
                        w.valid_to_utc.isoformat(),
                        w.source_url,
                        json.dumps(w.provenance.model_dump(mode="json")),
                    ),
                )
                inserted += cur.rowcount
            cur.close()
            conn._conn.commit()
            return max(mem_added, inserted)
    except Exception:
        return mem_added


def hydrate_location_from_db(location_key: str) -> int:
    """Hydrate in-memory cache from persisted Neon forecast_points & observations on cold startup."""
    if not _phase2_tables_ready():
        return 0
    if any(p.location_key == location_key for p in _MEM_STORE.points):
        return 0
    loaded = 0
    try:
        with db._acquire_connection(apply_rls=False) as conn:
            rows = conn.fetch_all(
                """
                SELECT r.provider_id, r.model_id, r.model_version, r.init_time_utc, r.cycle_label,
                       r.spatial_resolution, r.artifact_uri, r.artifact_sha256, r.status,
                       p.location_key, p.lat, p.lon, p.valid_time_utc, p.lead_hours, p.variable,
                       p.value, p.unit, p.original_value, p.original_unit, p.accumulation_hours,
                       p.temporal_class, p.provenance
                FROM forecast_points p
                JOIN forecast_runs r ON r.id = p.run_id
                WHERE p.location_key = %s
                ORDER BY r.init_time_utc DESC, p.valid_time_utc ASC
                LIMIT 400
                """,
                (location_key,),
            )
            pts: list[ForecastPoint] = []
            for r in rows:
                prov = r["provenance"] if isinstance(r["provenance"], dict) else json.loads(r["provenance"])
                acc = r["accumulation_hours"]
                pts.append(
                    ForecastPoint(
                        provider_id=r["provider_id"],
                        dataset_id=str(prov.get("dataset_id") or r["model_id"]),
                        model_id=r["model_id"],
                        model_version=r["model_version"],
                        location_key=r["location_key"],
                        lat=float(r["lat"]),
                        lon=float(r["lon"]),
                        init_time_utc=r["init_time_utc"],
                        valid_time_utc=r["valid_time_utc"],
                        ingested_at_utc=prov.get("ingested_at_utc") or r["init_time_utc"],
                        lead_hours=int(r["lead_hours"]),
                        accumulation_interval_hours=None if (acc is None or int(acc) < 0) else int(acc),
                        variable=r["variable"],
                        value=r["value"],
                        unit=r["unit"],
                        original_value=r["original_value"],
                        original_unit=r["original_unit"],
                        provenance=prov,
                    )
                )
                _MEM_STORE.record_run(
                    {
                        "provider_id": r["provider_id"],
                        "model_id": r["model_id"],
                        "model_version": r["model_version"],
                        "init_time_utc": r["init_time_utc"].isoformat()
                        if hasattr(r["init_time_utc"], "isoformat")
                        else str(r["init_time_utc"]),
                        "cycle_label": r["cycle_label"],
                        "spatial_resolution": r["spatial_resolution"],
                        "artifact_uri": r["artifact_uri"],
                        "artifact_sha256": r["artifact_sha256"],
                        "status": r["status"],
                    }
                )
            if pts:
                loaded += _MEM_STORE.add_points(pts)

            if not any(o.location_key == location_key for o in _MEM_STORE.observations):
                obs_rows = conn.fetch_all(
                    """
                    SELECT provider_id, station_id, location_key, lat, lon, observed_at_utc,
                           variable, value, unit, original_value, original_unit, provenance
                    FROM weather_observations
                    WHERE location_key = %s
                    ORDER BY observed_at_utc DESC
                    LIMIT 200
                    """,
                    (location_key,),
                )
                obs_list = [
                    ObservationPoint(
                        provider_id=r["provider_id"],
                        station_id=r["station_id"],
                        location_key=r["location_key"],
                        lat=float(r["lat"]),
                        lon=float(r["lon"]),
                        observed_at_utc=r["observed_at_utc"],
                        variable=r["variable"],
                        value=r["value"],
                        unit=r["unit"],
                        original_value=r["original_value"],
                        original_unit=r["original_unit"],
                        provenance=r["provenance"] if isinstance(r["provenance"], dict) else json.loads(r["provenance"]),
                    )
                    for r in obs_rows
                ]
                if obs_list:
                    loaded += _MEM_STORE.add_observations(obs_list)

            if not _MEM_STORE.warnings:
                warn_rows = conn.fetch_all(
                    """
                    SELECT warning_id, provider_id, issuer, severity, kind, region_name, district_name,
                           headline, original_text, issued_at_utc, valid_from_utc, valid_to_utc,
                           source_url, provenance
                    FROM weather_warnings
                    WHERE valid_to_utc >= NOW()
                    ORDER BY issued_at_utc DESC
                    LIMIT 100
                    """
                )
                if warn_rows:
                    loaded += _MEM_STORE.add_warnings(
                        [
                            WeatherWarningRecord(
                                warning_id=r["warning_id"],
                                provider_id=r["provider_id"],
                                issuer=r["issuer"],
                                severity=r["severity"],
                                kind=r["kind"],
                                region_name=r["region_name"],
                                district_name=r["district_name"],
                                headline=r["headline"],
                                original_text=r["original_text"],
                                issued_at_utc=r["issued_at_utc"],
                                valid_from_utc=r["valid_from_utc"],
                                valid_to_utc=r["valid_to_utc"],
                                source_url=r["source_url"],
                                provenance=r["provenance"]
                                if isinstance(r["provenance"], dict)
                                else json.loads(r["provenance"]),
                            )
                            for r in warn_rows
                        ]
                    )
    except Exception:
        pass
    return loaded
