"""FastAPI routes for Phase 7 India Observation Intelligence & Forecast Verification.

Registered in serve.py via register_phase7_routes(app).
Strictly isolated from backend/api.py and /simulate.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter, FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from backend import db
from backend.backtest_engine import build_point_verification_summary, get_backtest_overview
from backend.observation_catalogue import list_observation_catalogue, sync_observation_catalogue_to_db
from backend.providers.ghcn_observation_adapter import (
    INDIA_GHCN_STATIONS,
    ingest_ghcn_station_observations,
)
from backend.providers.imd_observation_adapter import probe_imd_netcdf_portal

router = APIRouter(tags=["Phase 7 India Observation & Forecast Verification"])


class GhcnIngestRequest(BaseModel):
    location_key: str = Field(default="mumbai", min_length=1, max_length=64)
    start_date: date
    end_date: date


@router.get("/api/observations/catalogue")
def get_observations_catalogue() -> dict[str, Any]:
    sync_observation_catalogue_to_db()
    return {
        "catalogue": list_observation_catalogue(),
        "imd_portal_probe": probe_imd_netcdf_portal(timeout_s=5.0),
    }


@router.get("/api/observations/stations")
def list_observation_stations() -> dict[str, Any]:
    counts: dict[str, int] = {}
    if db.is_db_configured():
        try:
            with db._acquire_connection(apply_rls=False) as conn:
                raw = getattr(conn, "_conn", conn)
                with raw.cursor() as cur:
                    cur.execute(
                        "SELECT location_key, count(*) AS cnt FROM weather_observations GROUP BY location_key"
                    )
                    for r in cur.fetchall():
                        counts[r["location_key"]] = int(r["cnt"])
        except Exception:
            pass
    stations = [
        {"location_key": k, **v, "persisted_observations": counts.get(k, 0)}
        for k, v in INDIA_GHCN_STATIONS.items()
    ]
    return {"stations": stations, "count": len(stations)}


@router.post("/api/observations/ghcn/ingest")
def ingest_ghcn_observations(req: GhcnIngestRequest) -> dict[str, Any]:
    if req.end_date < req.start_date:
        raise HTTPException(status_code=400, detail="end_date must be >= start_date")
    if (req.end_date - req.start_date).days > 366:
        raise HTTPException(status_code=400, detail="Bounded ingestion range cannot exceed 366 days.")
    try:
        return ingest_ghcn_station_observations(
            location_key=req.location_key,
            start_date=req.start_date,
            end_date=req.end_date,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/api/observations/series")
def get_observation_series(
    location_key: str = Query(default="mumbai"),
    variable: str = Query(default="tp"),
    limit: int = Query(default=90, ge=1, le=366),
) -> dict[str, Any]:
    points: list[dict[str, Any]] = []
    if db.is_db_configured():
        try:
            with db._acquire_connection(apply_rls=False) as conn:
                raw = getattr(conn, "_conn", conn)
                with raw.cursor() as cur:
                    cur.execute(
                        """
                        SELECT station_id, observed_at_utc::date::text AS valid_date,
                               variable, value, unit, original_value, original_unit,
                               quality_flag, temporal_class
                        FROM weather_observations
                        WHERE location_key = %s AND variable = %s
                        ORDER BY observed_at_utc ASC
                        LIMIT %s
                        """,
                        (location_key, variable, limit),
                    )
                    points = [dict(r) for r in cur.fetchall()]
        except Exception:
            points = []
    return {
        "location_key": location_key,
        "variable": variable,
        "temporal_class": "observation",
        "points": points,
        "count": len(points),
    }


@router.get("/api/observations/gridded-artifacts")
def list_gridded_artifacts() -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    if db.is_db_configured():
        try:
            with db._acquire_connection(apply_rls=False) as conn:
                raw = getattr(conn, "_conn", conn)
                with raw.cursor() as cur:
                    cur.execute(
                        """
                        SELECT artifact_id, dataset_id, provider_id, year_label, object_uri,
                               sha256, grid_lon_count, grid_lat_count, time_steps,
                               missing_count, negative_count, extreme_count, qc_passed,
                               processing_version, created_at_utc
                        FROM observation_gridded_artifacts
                        ORDER BY created_at_utc DESC
                        LIMIT 20
                        """
                    )
                    items = [dict(r) for r in cur.fetchall()]
        except Exception:
            items = []
    return {"artifacts": items, "count": len(items)}


@router.get("/api/verification/summary")
def get_verification_summary(
    location_key: str = Query(default="mumbai"),
    variable: str = Query(default="tp"),
    lead_hours: int = Query(default=24, ge=0, le=384),
) -> dict[str, Any]:
    return build_point_verification_summary(
        location_key=location_key,
        variable=variable,
        lead_hours=lead_hours,
    )


@router.get("/api/verification/backtest")
def get_verification_backtest() -> dict[str, Any]:
    return get_backtest_overview()


def register_phase7_routes(app: FastAPI) -> None:
    app.include_router(router)
