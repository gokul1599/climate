"""FastAPI routes for Phase 8 Operational Forecast Archival & Automated Verification.

Registered in serve.py via register_phase8_routes(app).
Strictly isolated from backend/api.py and /simulate.
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, FastAPI, Query

from backend import db
from backend.forecast_archival import archive_ecmwf_ifs_cycle, archive_noaa_gfs_cycle
from backend.forecast_matcher import (
    get_forecast_archive_overview,
    match_forecast_and_observation_records,
    match_instant_synop_records,
)
from backend.phase8_contracts import ForecastArchiveIngestRequest

router = APIRouter(tags=["Phase 8 Forecast Archive & Automated Verification"])


@router.get("/api/forecast-archive/overview")
def forecast_archive_overview() -> dict[str, Any]:
    return get_forecast_archive_overview()


@router.post("/api/forecast-archive/ingest")
def trigger_forecast_archive_ingest(req: ForecastArchiveIngestRequest) -> dict[str, Any]:
    if req.provider_id == "ecmwf-open-data":
        return archive_ecmwf_ifs_cycle()
    return archive_noaa_gfs_cycle(lead_hours=req.lead_hours)


@router.get("/api/forecast-archive/series")
def get_forecast_archive_series(
    location_key: str = Query(default="bengaluru"),
    variable: str = Query(default="t2m"),
    model_id: str = Query(default="noaa-gfs-0p25"),
    limit: int = Query(default=100, ge=1, le=500),
) -> dict[str, Any]:
    points: list[dict[str, Any]] = []
    if db.is_db_configured():
        try:
            with db._acquire_connection(apply_rls=False) as conn:
                raw = getattr(conn, "_conn", conn)
                with raw.cursor() as cur:
                    cur.execute(
                        """
                        SELECT run_id, provider_id, model_id, cycle_label, init_time_utc,
                               lead_hours, valid_time_utc, valid_interval_start_utc,
                               valid_interval_end_utc, accumulation_hours, temporal_aggregation,
                               station_id, grid_distance_km, spatial_method,
                               variable, source_param, value, native_value, native_unit, unit
                        FROM forecast_point_series
                        WHERE location_key = %s AND variable = %s AND model_id = %s
                        ORDER BY valid_time_utc DESC, lead_hours ASC
                        LIMIT %s
                        """,
                        (location_key, variable, model_id, limit),
                    )
                    points = [dict(r) for r in cur.fetchall()]
        except Exception:
            points = []
    return {"location_key": location_key, "variable": variable, "model_id": model_id, "points": points, "count": len(points)}


@router.get("/api/verification/model-comparison")
def get_verification_model_comparison(
    location_key: str = Query(default="bengaluru"),
    variable: str = Query(default="t2m_max"),
    lead_hours: int = Query(default=24, ge=-1, le=384),
) -> dict[str, Any]:
    fcst_rows: list[dict[str, Any]] = []
    obs_rows: list[dict[str, Any]] = []
    is_instant = variable in ("t2m", "wind_speed")
    if db.is_db_configured():
        try:
            with db._acquire_connection(apply_rls=False) as conn:
                raw = getattr(conn, "_conn", conn)
                with raw.cursor() as cur:
                    fc_where = ["variable = %s"]
                    fc_params: list[Any] = [variable]
                    if location_key != "all":
                        fc_where.append("location_key = %s")
                        fc_params.append(location_key)
                    if lead_hours >= 0:
                        fc_where.append("lead_hours = %s")
                        fc_params.append(lead_hours)
                    cur.execute(
                        f"""
                        SELECT provider_id, model_id, cycle_label, init_time_utc, lead_hours,
                               valid_time_utc::text AS valid_time_utc, accumulation_hours,
                               location_key, station_id, grid_distance_km, variable, value, unit
                        FROM forecast_point_series
                        WHERE {' AND '.join(fc_where)}
                        ORDER BY valid_time_utc DESC
                        LIMIT 2000
                        """,
                        tuple(fc_params),
                    )
                    fcst_rows = [dict(r) for r in cur.fetchall()]

                    ob_where = ["variable = %s"]
                    ob_params: list[Any] = [variable]
                    if location_key != "all":
                        ob_where.append("location_key = %s")
                        ob_params.append(location_key)
                    cur.execute(
                        f"""
                        SELECT location_key, station_id,
                               observed_at_utc::date::text AS valid_date,
                               observed_at_utc::text AS observed_at_utc,
                               variable, value, unit, quality_flag, temporal_class,
                               reporting_interval, maturity_status
                        FROM weather_observations
                        WHERE {' AND '.join(ob_where)}
                        ORDER BY observed_at_utc DESC
                        LIMIT 2000
                        """,
                        tuple(ob_params),
                    )
                    obs_rows = [dict(r) for r in cur.fetchall()]
        except Exception:
            pass

    if is_instant:
        lead_arg = None if lead_hours < 0 else lead_hours
        gfs_res = match_instant_synop_records(
            fcst_rows, obs_rows, model_id="noaa-gfs-0p25", variable=variable, lead_hours=lead_arg, primary_cycle="00z"
        )
        ifs_res = match_instant_synop_records(
            fcst_rows, obs_rows, model_id="ecmwf-ifs-0p25", variable=variable, lead_hours=lead_arg, primary_cycle="12z"
        )
    else:
        gfs_res = match_forecast_and_observation_records(
            fcst_rows, obs_rows, model_id="noaa-gfs-0p25", variable=variable, lead_hours=lead_hours
        )
        ifs_res = match_forecast_and_observation_records(
            fcst_rows, obs_rows, model_id="ecmwf-ifs-0p25", variable=variable, lead_hours=lead_hours
        )
    return {"location_key": location_key, "variable": variable, "lead_hours": lead_hours, "models": [gfs_res, ifs_res]}


def register_phase8_routes(app: FastAPI) -> None:
    app.include_router(router)
