"""FastAPI routes for Phase 5 Earth Twin, Ocean, Air Quality, Nowcasting & Exposure.

Kept strictly isolated from backend/api.py and /simulate.
Registered in serve.py via register_phase5_routes(app).
"""
from __future__ import annotations

from fastapi import APIRouter, FastAPI

from backend.earth_twin_service import get_earth_twin_service

router = APIRouter(tags=["Earth Twin, Ocean, Air Quality, Nowcasting & Exposure"])


@router.get("/api/earth-twin/layers")
def earth_twin_layers() -> dict:
    svc = get_earth_twin_service()
    return {"layers": svc.get_map_layers()}


@router.get("/api/earth-twin/live-cities.geojson")
def earth_twin_live_cities_geojson() -> dict:
    return get_earth_twin_service().get_live_city_geojson()


@router.get("/api/ocean/overview")
def ocean_overview() -> dict:
    return get_earth_twin_service().get_ocean_overview()


@router.get("/api/air-quality/overview")
def air_quality_overview() -> dict:
    return get_earth_twin_service().get_air_quality_overview()


@router.get("/api/nowcast/overview")
def nowcast_overview() -> dict:
    return get_earth_twin_service().get_nowcast_overview()


@router.get("/api/exposure/overview")
def exposure_overview() -> dict:
    return get_earth_twin_service().get_exposure_overview()


def register_phase5_routes(app: FastAPI) -> None:
    app.include_router(router)
