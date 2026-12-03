"""FastAPI routes for Phase 4 Hydrology, Soil Moisture & Agricultural Intelligence.

Kept strictly isolated from backend/api.py and /simulate.
Registered in serve.py via register_phase4_routes(app).
Private farm profiles enforce authenticated principal + PostgreSQL RLS.
"""
from __future__ import annotations

from fastapi import APIRouter, FastAPI, HTTPException, Query, Request

from backend.agriculture_service import get_agriculture_service
from backend.auth import resolve_principal
from backend.hydrology_service import get_hydrology_service
from backend.phase4_contracts import FarmProfileCreate
from backend.soil_moisture_service import get_soil_moisture_service

router = APIRouter(tags=["Hydrology, Soil Moisture & Agriculture"])


@router.get("/api/hydrology/overview")
def hydrology_overview() -> dict:
    return get_hydrology_service().get_overview()


@router.get("/api/soil-moisture/overview")
def soil_moisture_overview(location_key: str = Query(default="mumbai")) -> dict:
    return get_soil_moisture_service().get_overview(location_key=location_key)


@router.get("/api/agriculture/overview")
def agriculture_overview(
    location_key: str = Query(default="mumbai"),
    crop_id: str = Query(default="wheat_rabi"),
    sowing_date: str | None = Query(default=None),
) -> dict:
    return get_agriculture_service().get_overview(
        location_key=location_key,
        crop_id=crop_id,
        sowing_date=sowing_date,
    )


@router.get("/api/agriculture/farm-profiles")
def list_farm_profiles(request: Request) -> dict:
    principal = resolve_principal(request, require_auth=True)
    profiles = get_agriculture_service().list_farm_profiles(principal.user_id)
    return {"profiles": profiles, "owner_user_id": principal.user_id}


@router.post("/api/agriculture/farm-profiles")
def create_farm_profile(request: Request, payload: FarmProfileCreate) -> dict:
    principal = resolve_principal(request, require_auth=True)
    rec = get_agriculture_service().create_farm_profile(principal.user_id, payload)
    return {"profile": rec}


@router.delete("/api/agriculture/farm-profiles/{profile_id}")
def delete_farm_profile(request: Request, profile_id: str) -> dict:
    principal = resolve_principal(request, require_auth=True)
    ok = get_agriculture_service().delete_farm_profile(principal.user_id, profile_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Farm profile not found")
    return {"deleted": True, "profile_id": profile_id}


def register_phase4_routes(app: FastAPI) -> None:
    app.include_router(router)
