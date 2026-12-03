"""Phase 8.2, 8.3 & 8.4 Operational Forecast Archival Worker (NOAA GFS + ECMWF IFS).

Retrieves regional India GRIB2 subsets via NOAA NOMADS filter_gfs_0p25.pl,
decodes Template 5.0 + PDT 4.0/4.8 metadata, extracts station-level forecasts
at all 8 mapped Indian WMO/GSN stations, and persists idempotently to Neon.
ECMWF IFS Open Data discovers live AWS S3 .index catalogs (CC BY 4.0) and gates
binary Template 5.42 decoding honestly on eccodes availability.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from backend import db
from backend.contracts import QualityFlag
from backend.phase8_contracts import ForecastJobStatus
from backend.providers.catalog_loader import bounded_http_get, get_provider_config
from backend.providers.ecmwf_adapter import ECMWFOpenDataAdapter
from backend.providers.ecmwf_grib_decoder import fetch_and_decode_ecmwf_step
from backend.providers.grib2_simple import (
    DecodedGribMessage,
    decode_grib2_simple_messages,
    sample_bilinear_point,
    sample_nearest_point,
)
from backend.providers.ghcn_observation_adapter import INDIA_GHCN_STATIONS
from backend.providers.noaa_gfs_adapter import NOAAGFSAdapter
from backend.verification_engine import haversine_km
from backend.weather_store import get_runtime_object_store

PRIMARY_VERIFICATION_CYCLE_UTC = "00z"


def _save_forecast_job(job: dict[str, Any]) -> None:
    if not db.is_db_configured():
        return
    try:
        with db._acquire_connection(apply_rls=False) as conn:
            raw = getattr(conn, "_conn", conn)
            with raw.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO forecast_ingestion_jobs (
                        job_id, provider_id, model_id, init_time_utc, cycle_label,
                        status, retry_count, error_category, error_detail,
                        steps_requested, steps_completed, points_persisted,
                        artifact_uri, artifact_sha256, started_at_utc, completed_at_utc
                    ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    ON CONFLICT (job_id) DO UPDATE SET
                        status = EXCLUDED.status,
                        steps_completed = EXCLUDED.steps_completed,
                        points_persisted = EXCLUDED.points_persisted,
                        error_category = EXCLUDED.error_category,
                        error_detail = EXCLUDED.error_detail,
                        artifact_uri = EXCLUDED.artifact_uri,
                        artifact_sha256 = EXCLUDED.artifact_sha256,
                        completed_at_utc = EXCLUDED.completed_at_utc
                    """,
                    (
                        job["job_id"],
                        job["provider_id"],
                        job["model_id"],
                        job["init_time_utc"],
                        job["cycle_label"],
                        job["status"],
                        job.get("retry_count", 0),
                        job.get("error_category"),
                        job.get("error_detail"),
                        job.get("steps_requested", 0),
                        job.get("steps_completed", 0),
                        job.get("points_persisted", 0),
                        job.get("artifact_uri"),
                        job.get("artifact_sha256"),
                        job.get("started_at_utc"),
                        job.get("completed_at_utc"),
                    ),
                )
            raw.commit()
    except Exception:
        pass


def _save_forecast_run(run_rec: dict[str, Any]) -> None:
    if not db.is_db_configured():
        return
    try:
        with db._acquire_connection(apply_rls=False) as conn:
            raw = getattr(conn, "_conn", conn)
            with raw.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO forecast_runs (
                        provider_id, model_id, model_version, init_time_utc, cycle_label,
                        spatial_resolution, artifact_uri, artifact_sha256, status, metadata
                    ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    ON CONFLICT (provider_id, model_id, init_time_utc, model_version) DO UPDATE SET
                        status = EXCLUDED.status,
                        artifact_uri = EXCLUDED.artifact_uri,
                        artifact_sha256 = EXCLUDED.artifact_sha256,
                        metadata = EXCLUDED.metadata
                    """,
                    (
                        run_rec["provider_id"],
                        run_rec["model_id"],
                        run_rec["model_version"],
                        run_rec["init_time_utc"],
                        run_rec["cycle_label"],
                        run_rec["spatial_resolution"],
                        run_rec.get("artifact_uri"),
                        run_rec.get("artifact_sha256"),
                        run_rec["status"],
                        json.dumps(run_rec.get("metadata", {})),
                    ),
                )
            raw.commit()
    except Exception:
        pass


def _fetch_gfs_surface_subset(date_str: str, cycle_hh: str, lead_hour: int) -> bytes:
    cfg = get_provider_config("noaa-gfs")
    params = {
        "dir": f"/gfs.{date_str}/{cycle_hh}/atmos",
        "file": f"gfs.t{cycle_hh}z.pgrb2.0p25.f{lead_hour:03d}",
        "var_TMP": "on",
        "var_TMAX": "on",
        "var_TMIN": "on",
        "var_RH": "on",
        "var_APCP": "on",
        "var_PRATE": "on",
        "var_UGRD": "on",
        "var_VGRD": "on",
        "var_PRMSL": "on",
        "lev_2_m_above_ground": "on",
        "lev_10_m_above_ground": "on",
        "lev_mean_sea_level": "on",
        "lev_surface": "on",
        "subregion": "",
        "toplat": "38",
        "bottomlat": "6",
        "leftlon": "65",
        "rightlon": "101",
    }
    resp = bounded_http_get(cfg["nomads_filter_url"], provider_id="noaa-gfs", params=params, timeout_s=20.0, max_attempts=3)
    if resp.content[:4] != b"GRIB":
        raise ValueError("NOMADS filter did not return GRIB2 binary")
    return resp.content


def extract_gfs_station_points(
    messages: list[DecodedGribMessage],
    *,
    run_id: str,
    cycle_label: str,
    artifact_uri: str | None,
    artifact_sha256: str | None,
) -> list[dict[str, Any]]:
    """Extract station-level UnifiedForecastPoint dicts from decoded GFS GRIB2 messages."""
    # (discipline, cat, param, level_type) -> (var_name, source_param, native_unit, norm_unit, continuous_interp)
    gfs_map: dict[tuple[int, int, int, int], tuple[str, str, str, str, bool]] = {
        (0, 0, 0, 103): ("t2m", "TMP:2m", "K", "degC", True),
        (0, 0, 4, 103): ("t2m_max", "TMAX:2m", "K", "degC", True),
        (0, 0, 5, 103): ("t2m_min", "TMIN:2m", "K", "degC", True),
        (0, 1, 1, 103): ("rh", "RH:2m", "%", "%", True),
        (0, 1, 8, 1): ("tp", "APCP:surface", "kg/m2", "mm", False),
        (0, 2, 2, 103): ("u10", "UGRD:10m", "m/s", "m/s", True),
        (0, 2, 3, 103): ("v10", "VGRD:10m", "m/s", "m/s", True),
        (0, 3, 1, 101): ("msl", "PRMSL:msl", "Pa", "hPa", True),
    }

    now_utc = datetime.now(timezone.utc)
    rows: list[dict[str, Any]] = []
    for m in messages:
        spec = gfs_map.get((m.discipline, m.category, m.parameter, m.level_type))
        if not spec:
            continue
        var_name, source_param, native_unit, norm_unit, use_bilinear = spec

        for loc_key, st in INDIA_GHCN_STATIONS.items():
            slat, slon = float(st["lat"]), float(st["lon"])
            near_val, glat, glon = sample_nearest_point(m, slat, slon)
            if use_bilinear:
                val_raw, _, _ = sample_bilinear_point(m, slat, slon)
                spatial_method = "bilinear_0p25_with_nearest_diag"
            else:
                val_raw = near_val
                spatial_method = "nearest_grid_cell_precip"

            if val_raw is None:
                continue

            # Normalize units cleanly while preserving native_value & native_unit
            if native_unit == "K":
                norm_val = round(val_raw - 273.15, 2)
            elif native_unit == "Pa":
                norm_val = round(val_raw / 100.0, 2)
            elif var_name == "rh":
                norm_val = round(max(0.0, min(100.0, val_raw)), 1)
            else:
                norm_val = round(val_raw, 3)

            dist_km = round(haversine_km(slat, slon, glat, glon), 2)
            rows.append(
                {
                    "run_id": run_id,
                    "provider_id": "noaa-gfs",
                    "model_id": "noaa-gfs-0p25",
                    "cycle_label": cycle_label,
                    "init_time_utc": m.ref_time_utc,
                    "lead_hours": m.lead_hours,
                    "valid_time_utc": m.valid_time_utc,
                    "valid_interval_start_utc": m.valid_interval_start_utc,
                    "valid_interval_end_utc": m.valid_interval_end_utc,
                    "accumulation_hours": m.accumulation_hours,
                    "temporal_aggregation": m.temporal_aggregation,
                    "station_id": st["station_id"],
                    "location_key": loc_key,
                    "station_lat": slat,
                    "station_lon": slon,
                    "grid_lat": glat,
                    "grid_lon": glon,
                    "grid_distance_km": dist_km,
                    "spatial_method": spatial_method,
                    "variable": var_name,
                    "source_param": source_param,
                    "value": norm_val,
                    "native_value": round(val_raw, 4),
                    "native_unit": native_unit,
                    "unit": norm_unit,
                    "quality_flag": QualityFlag.VALID.value,
                    "provenance": {
                        "dataset_id": "gfs-0p25-india",
                        "pdt_num": m.pdt_num,
                        "nearest_diagnostic_value": round(near_val, 4) if near_val is not None else None,
                        "artifact_uri": artifact_uri,
                        "artifact_sha256": artifact_sha256,
                        "license_id": "US-Gov-Public-Domain",
                        "attribution": "NOAA / NCEP Global Forecast System (GFS 0.25° Open Data)",
                        "ingested_at_utc": now_utc.isoformat(),
                    },
                }
            )
    return rows


def archive_noaa_gfs_cycle(
    lead_hours: list[int] | None = None,
    *,
    date_str: str | None = None,
    cycle_hh: str | None = None,
) -> dict[str, Any]:
    """Run one complete NOAA GFS 0.25° India subset archival job into Neon + ObjectStore."""
    leads = lead_hours or [0, 3, 6, 12, 18, 24]
    adapter = NOAAGFSAdapter()
    if date_str and cycle_hh:
        dstr = date_str
        hh = cycle_hh.zfill(2)
        init_dt = datetime.strptime(f"{dstr}{hh}", "%Y%m%d%H").replace(tzinfo=timezone.utc)
    else:
        dstr, hh, init_dt = adapter.discover_latest_cycle()
    cycle_label = f"{hh}z"
    run_id = f"gfs-{dstr}-{cycle_label}"
    job_id = f"fcst-job-gfs-{dstr}-{cycle_label}-{uuid.uuid4().hex[:6]}"
    started_utc = datetime.now(timezone.utc)

    _save_forecast_job(
        {
            "job_id": job_id,
            "provider_id": "noaa-gfs",
            "model_id": "noaa-gfs-0p25",
            "init_time_utc": init_dt,
            "cycle_label": cycle_label,
            "status": ForecastJobStatus.DOWNLOADING.value,
            "steps_requested": len(leads),
            "started_at_utc": started_utc,
        }
    )

    store = get_runtime_object_store()
    all_rows: list[dict[str, Any]] = []
    steps_ok = 0
    last_uri: str | None = None
    last_sha: str | None = None
    last_err: str | None = None

    for lh in leads:
        try:
            grib_bytes = _fetch_gfs_surface_subset(dstr, hh, lh)
            sha256 = hashlib.sha256(grib_bytes).hexdigest()
            obj_ref = store.put_bytes(
                f"forecasts/noaa-gfs/{dstr}/{cycle_label}/f{lh:03d}.grib2",
                grib_bytes,
                content_type="application/octet-stream",
            )
            verified_ref = store.head(obj_ref.key)
            if verified_ref.byte_size != len(grib_bytes) or (verified_ref.sha256 and verified_ref.sha256 != sha256):
                raise ValueError(f"Remote artifact verification mismatch for {obj_ref.key}")
            uri = getattr(obj_ref, "uri", str(obj_ref))
            last_uri, last_sha = uri, sha256
            msgs = decode_grib2_simple_messages(grib_bytes)
            pts = extract_gfs_station_points(
                msgs,
                run_id=run_id,
                cycle_label=cycle_label,
                artifact_uri=uri,
                artifact_sha256=sha256,
            )
            all_rows.extend(pts)
            steps_ok += 1
        except Exception as exc:
            last_err = f"f{lh:03d}: {type(exc).__name__}: {exc}"

    persisted = 0
    if db.is_db_configured() and all_rows:
        with db._acquire_connection(apply_rls=False) as conn:
            raw = getattr(conn, "_conn", conn)
            with raw.cursor() as cur:
                for r in all_rows:
                    cur.execute(
                        """
                        INSERT INTO forecast_point_series (
                            run_id, provider_id, model_id, cycle_label, init_time_utc,
                            lead_hours, valid_time_utc, valid_interval_start_utc,
                            valid_interval_end_utc, accumulation_hours, temporal_aggregation,
                            station_id, location_key, station_lat, station_lon,
                            grid_lat, grid_lon, grid_distance_km, spatial_method,
                            variable, source_param, value, native_value, native_unit,
                            unit, quality_flag, provenance
                        ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                        ON CONFLICT (provider_id, model_id, init_time_utc, lead_hours, station_id, variable) DO UPDATE SET
                            value = EXCLUDED.value,
                            native_value = EXCLUDED.native_value,
                            valid_interval_start_utc = EXCLUDED.valid_interval_start_utc,
                            valid_interval_end_utc = EXCLUDED.valid_interval_end_utc,
                            accumulation_hours = EXCLUDED.accumulation_hours,
                            provenance = EXCLUDED.provenance
                        """,
                        (
                            r["run_id"],
                            r["provider_id"],
                            r["model_id"],
                            r["cycle_label"],
                            r["init_time_utc"],
                            r["lead_hours"],
                            r["valid_time_utc"],
                            r["valid_interval_start_utc"],
                            r["valid_interval_end_utc"],
                            r["accumulation_hours"],
                            r["temporal_aggregation"],
                            r["station_id"],
                            r["location_key"],
                            r["station_lat"],
                            r["station_lon"],
                            r["grid_lat"],
                            r["grid_lon"],
                            r["grid_distance_km"],
                            r["spatial_method"],
                            r["variable"],
                            r["source_param"],
                            r["value"],
                            r["native_value"],
                            r["native_unit"],
                            r["unit"],
                            r["quality_flag"],
                            json.dumps(r["provenance"]),
                        ),
                    )
                    persisted += 1
            raw.commit()

    final_status = (
        ForecastJobStatus.COMPLETED.value
        if steps_ok == len(leads)
        else (ForecastJobStatus.PARTIAL.value if steps_ok > 0 else ForecastJobStatus.FAILED.value)
    )
    completed_utc = datetime.now(timezone.utc)

    _save_forecast_run(
        {
            "provider_id": "noaa-gfs",
            "model_id": "noaa-gfs-0p25",
            "model_version": "gfs-v16",
            "init_time_utc": init_dt,
            "cycle_label": cycle_label,
            "spatial_resolution": "0.25 deg",
            "artifact_uri": last_uri,
            "artifact_sha256": last_sha,
            "status": final_status,
            "metadata": {
                "steps_requested": leads,
                "steps_completed": steps_ok,
                "points_persisted": persisted,
                "primary_verification_cycle": PRIMARY_VERIFICATION_CYCLE_UTC,
            },
        }
    )
    _save_forecast_job(
        {
            "job_id": job_id,
            "provider_id": "noaa-gfs",
            "model_id": "noaa-gfs-0p25",
            "init_time_utc": init_dt,
            "cycle_label": cycle_label,
            "status": final_status,
            "error_category": "PARTIAL_STEP_FAILURE" if final_status == "PARTIAL" else None,
            "error_detail": last_err,
            "steps_requested": len(leads),
            "steps_completed": steps_ok,
            "points_persisted": persisted,
            "artifact_uri": last_uri,
            "artifact_sha256": last_sha,
            "started_at_utc": started_utc,
            "completed_at_utc": completed_utc,
        }
    )

    return {
        "job_id": job_id,
        "run_id": run_id,
        "provider_id": "noaa-gfs",
        "model_id": "noaa-gfs-0p25",
        "init_time_utc": init_dt.isoformat(),
        "cycle_label": cycle_label,
        "status": final_status,
        "steps_requested": len(leads),
        "steps_completed": steps_ok,
        "points_persisted": persisted,
        "artifact_uri": last_uri,
        "artifact_sha256": last_sha,
    }


def archive_ecmwf_ifs_cycle(step_hours_list: list[int] | None = None) -> dict[str, Any]:
    """Discover latest ECMWF IFS 0.25° Open Data cycle and decode via native ecCodes when available."""
    steps = step_hours_list or [0, 6, 12, 24]
    adapter = ECMWFOpenDataAdapter()
    idx_meta = adapter.discover_latest_cycle_index(model="ifs")
    init_dt = datetime.fromisoformat(idx_meta["init_time_utc"])
    date_str = init_dt.strftime("%Y%m%d")
    cycle_hh = f"{init_dt.hour:02d}"
    cycle_label = f"{cycle_hh}z"
    sfc_vars = idx_meta.get("sfc_params_available", [])
    job_id = f"fcst-job-ecmwf-ifs-{date_str}-{cycle_label}-{uuid.uuid4().hex[:6]}"
    started_utc = datetime.now(timezone.utc)
    ecc_ok, ecc_err = adapter.eccodes_available()

    if not ecc_ok:
        status = ForecastJobStatus.PARTIAL.value
        err_cat = "ECCODES_BINARY_DECODE_UNAVAILABLE"
        _save_forecast_run(
            {
                "provider_id": "ecmwf-open-data",
                "model_id": "ecmwf-ifs-0p25",
                "model_version": "ifs-oper-0p25",
                "init_time_utc": init_dt,
                "cycle_label": cycle_label,
                "spatial_resolution": "0.25 deg",
                "artifact_uri": idx_meta.get("index_url"),
                "artifact_sha256": None,
                "status": status,
                "metadata": {
                    "index_entry_count": len(sfc_vars),
                    "surface_variables": sfc_vars,
                    "eccodes_available": False,
                    "eccodes_detail": ecc_err,
                    "license_id": "CC-BY-4.0",
                },
            }
        )
        _save_forecast_job(
            {
                "job_id": job_id,
                "provider_id": "ecmwf-open-data",
                "model_id": "ecmwf-ifs-0p25",
                "init_time_utc": init_dt,
                "cycle_label": cycle_label,
                "status": status,
                "error_category": err_cat,
                "error_detail": ecc_err,
                "steps_requested": len(steps),
                "steps_completed": 0,
                "points_persisted": 0,
                "artifact_uri": idx_meta.get("index_url"),
                "started_at_utc": started_utc,
                "completed_at_utc": datetime.now(timezone.utc),
            }
        )
        return {
            "job_id": job_id,
            "provider_id": "ecmwf-open-data",
            "model_id": "ecmwf-ifs-0p25",
            "init_time_utc": init_dt.isoformat(),
            "cycle_label": cycle_label,
            "status": status,
            "eccodes_available": False,
            "error_category": err_cat,
            "index_url": idx_meta.get("index_url"),
            "index_entry_count": len(sfc_vars),
            "sfc_params_available": sfc_vars,
            "points_persisted": 0,
        }

    # Native ecCodes available (Linux worker): download byte-ranged GRIB2 steps & decode
    all_rows: list[dict[str, Any]] = []
    steps_ok = 0
    last_uri: str | None = None
    last_sha: str | None = None
    last_err: str | None = None
    decoded_params_all: set[str] = set()

    for sh in steps:
        try:
            res = fetch_and_decode_ecmwf_step(
                date_str=date_str,
                cycle_hh=cycle_hh,
                step_hours=sh,
                model="ifs",
                mirror_base_url=idx_meta.get("mirror_base_url"),
            )
            all_rows.extend(res["station_points"])
            decoded_params_all.update(res["decoded_params"])
            last_uri = res["artifact_uri"]
            last_sha = res["artifact_sha256"]
            steps_ok += 1
        except Exception as exc:
            last_err = f"step {sh}h: {type(exc).__name__}: {exc}"

    persisted = 0
    if db.is_db_configured() and all_rows:
        with db._acquire_connection(apply_rls=False) as conn:
            raw = getattr(conn, "_conn", conn)
            with raw.cursor() as cur:
                for r in all_rows:
                    cur.execute(
                        """
                        INSERT INTO forecast_point_series (
                            run_id, provider_id, model_id, cycle_label, init_time_utc,
                            lead_hours, valid_time_utc, valid_interval_start_utc,
                            valid_interval_end_utc, accumulation_hours, temporal_aggregation,
                            station_id, location_key, station_lat, station_lon,
                            grid_lat, grid_lon, grid_distance_km, spatial_method,
                            variable, source_param, value, native_value, native_unit,
                            unit, quality_flag, provenance
                        ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                        ON CONFLICT (provider_id, model_id, init_time_utc, lead_hours, station_id, variable) DO UPDATE SET
                            value = EXCLUDED.value,
                            native_value = EXCLUDED.native_value,
                            provenance = EXCLUDED.provenance
                        """,
                        (
                            r["run_id"],
                            r["provider_id"],
                            r["model_id"],
                            r["cycle_label"],
                            r["init_time_utc"],
                            r["lead_hours"],
                            r["valid_time_utc"],
                            r["valid_interval_start_utc"],
                            r["valid_interval_end_utc"],
                            r["accumulation_hours"],
                            r["temporal_aggregation"],
                            r["station_id"],
                            r["location_key"],
                            r["station_lat"],
                            r["station_lon"],
                            r["grid_lat"],
                            r["grid_lon"],
                            r["grid_distance_km"],
                            r["spatial_method"],
                            r["variable"],
                            r["source_param"],
                            r["value"],
                            r["native_value"],
                            r["native_unit"],
                            r["unit"],
                            r["quality_flag"],
                            json.dumps(r["provenance"]),
                        ),
                    )
                    persisted += 1
            raw.commit()

    final_status = (
        ForecastJobStatus.COMPLETED.value
        if steps_ok == len(steps)
        else (ForecastJobStatus.PARTIAL.value if steps_ok > 0 else ForecastJobStatus.FAILED.value)
    )
    _save_forecast_run(
        {
            "provider_id": "ecmwf-open-data",
            "model_id": "ecmwf-ifs-0p25",
            "model_version": "ifs-oper-0p25",
            "init_time_utc": init_dt,
            "cycle_label": cycle_label,
            "spatial_resolution": "0.25 deg",
            "artifact_uri": last_uri or idx_meta.get("index_url"),
            "artifact_sha256": last_sha,
            "status": final_status,
            "metadata": {
                "steps_requested": steps,
                "steps_completed": steps_ok,
                "points_persisted": persisted,
                "decoded_params": sorted(decoded_params_all),
                "eccodes_available": True,
                "license_id": "CC-BY-4.0",
            },
        }
    )
    _save_forecast_job(
        {
            "job_id": job_id,
            "provider_id": "ecmwf-open-data",
            "model_id": "ecmwf-ifs-0p25",
            "init_time_utc": init_dt,
            "cycle_label": cycle_label,
            "status": final_status,
            "error_category": "PARTIAL_STEP_FAILURE" if final_status == "PARTIAL" else None,
            "error_detail": last_err,
            "steps_requested": len(steps),
            "steps_completed": steps_ok,
            "points_persisted": persisted,
            "artifact_uri": last_uri,
            "artifact_sha256": last_sha,
            "started_at_utc": started_utc,
            "completed_at_utc": datetime.now(timezone.utc),
        }
    )
    return {
        "job_id": job_id,
        "provider_id": "ecmwf-open-data",
        "model_id": "ecmwf-ifs-0p25",
        "init_time_utc": init_dt.isoformat(),
        "cycle_label": cycle_label,
        "status": final_status,
        "eccodes_available": True,
        "steps_requested": len(steps),
        "steps_completed": steps_ok,
        "points_persisted": persisted,
        "decoded_params": sorted(decoded_params_all),
        "artifact_uri": last_uri,
        "artifact_sha256": last_sha,
    }
