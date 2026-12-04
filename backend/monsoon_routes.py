"""FastAPI routes for Phase 3 Monsoon Intelligence & Extreme Event Intelligence.

Kept strictly isolated from backend/api.py and /simulate.
Registered in serve.py via register_monsoon_routes(app).
"""
from __future__ import annotations

from fastapi import APIRouter, FastAPI, Query

from backend.monsoon_service import get_monsoon_service

router = APIRouter(tags=["Monsoon & Extreme Event Intelligence"])


@router.get("/api/monsoon/overview")
def monsoon_overview(location_key: str = Query(default="mumbai")) -> dict:
    return get_monsoon_service().get_monsoon_overview(location_key=location_key)


@router.get("/api/monsoon/onset-withdrawal")
def monsoon_onset_withdrawal() -> dict:
    return get_monsoon_service().get_onset_and_withdrawal()


@router.get("/api/monsoon/rainfall-distribution")
def monsoon_rainfall_distribution(period_kind: str = Query(default="forecast_horizon")) -> dict:
    return get_monsoon_service().get_rainfall_distribution(period_kind=period_kind)


@router.get("/api/monsoon/anomalies")
def monsoon_rainfall_anomalies() -> dict:
    return get_monsoon_service().get_rainfall_anomalies()


@router.get("/api/monsoon/active-break")
def monsoon_active_break() -> dict:
    return get_monsoon_service().get_active_break_analysis()


@router.get("/api/monsoon/moisture-circulation")
def monsoon_moisture_circulation(location_key: str = Query(default="mumbai")) -> dict:
    return get_monsoon_service().get_moisture_and_circulation(location_key=location_key)


@router.get("/api/monsoon/evidence-package")
def monsoon_evidence_package(region_key: str = Query(default="west_coast")) -> dict:
    return get_monsoon_service().build_evidence_package(region_key=region_key)


@router.get("/api/hazards/summary")
def hazards_summary() -> dict:
    return get_monsoon_service().get_extreme_events_summary()


@router.get("/api/hazards/events")
def hazards_events() -> dict:
    summary = get_monsoon_service().get_extreme_events_summary()
    return {
        "events": summary["unified_events"],
        "official_warnings_status": summary["official_warnings_status"],
        "disclaimer": summary["disclaimer"],
    }


@router.get("/api/hazards/cyclones")
def hazards_cyclones() -> dict:
    summary = get_monsoon_service().get_extreme_events_summary()
    return summary["cyclones"]


def register_monsoon_routes(app: FastAPI) -> None:
    app.include_router(router)
