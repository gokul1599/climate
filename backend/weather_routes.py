"""FastAPI router for Phase 2 Operational Weather Intelligence & Forecast Trust Center.

Kept strictly isolated from backend/api.py (/simulate) so R1 inference isolation checks
(`xarray` exclusion and static repo_scan) remain untouched. Mounted by serve.py or app builders.
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, FastAPI, HTTPException, Query, Request, Response

from backend.auth import require_permission, resolve_principal
from backend.rate_limit import enforce_rate_limit
from backend.weather_locations_catalog import list_core_locations, resolve_location
from backend.weather_service import get_weather_service

router = APIRouter(prefix="/api/weather", tags=["Operational Weather & Trust Center"])


@router.get("/locations")
def weather_locations(
    request: Request = None,  # type: ignore[assignment]
    response: Response = None,  # type: ignore[assignment]
) -> dict[str, Any]:
    if request is not None:
        principal = resolve_principal(request, require_auth=False)
        enforce_rate_limit(request, response, tier="read", principal_id=principal.user_id)
    return {
        "locations": [loc.model_dump(mode="json") for loc in list_core_locations()],
    }


@router.get("/current")
def weather_current(
    location_key: str | None = Query(default=None),
    lat: float | None = Query(default=None, ge=-90.0, le=90.0),
    lon: float | None = Query(default=None, ge=-180.0, le=180.0),
    name: str | None = Query(default=None),
    provider_id: str | None = Query(default=None),
    request: Request = None,  # type: ignore[assignment]
    response: Response = None,  # type: ignore[assignment]
) -> dict[str, Any]:
    if request is not None:
        principal = resolve_principal(request, require_auth=False)
        enforce_rate_limit(request, response, tier="read", principal_id=principal.user_id)
    loc = resolve_location(location_key=location_key, lat=lat, lon=lon, name=name)
    return get_weather_service().get_current_weather(loc, provider_id=provider_id)


@router.get("/forecast")
def weather_forecast(
    location_key: str | None = Query(default=None),
    lat: float | None = Query(default=None, ge=-90.0, le=90.0),
    lon: float | None = Query(default=None, ge=-180.0, le=180.0),
    name: str | None = Query(default=None),
    provider_id: str | None = Query(default=None),
    model_id: str | None = Query(default=None),
    request: Request = None,  # type: ignore[assignment]
    response: Response = None,  # type: ignore[assignment]
) -> dict[str, Any]:
    if request is not None:
        principal = resolve_principal(request, require_auth=False)
        enforce_rate_limit(request, response, tier="read", principal_id=principal.user_id)
    loc = resolve_location(location_key=location_key, lat=lat, lon=lon, name=name)
    return get_weather_service().get_forecast_bundle(loc, provider_id=provider_id, model_id=model_id)


@router.get("/warnings")
def weather_warnings(
    location_key: str | None = Query(default=None),
    lat: float | None = Query(default=None, ge=-90.0, le=90.0),
    lon: float | None = Query(default=None, ge=-180.0, le=180.0),
    request: Request = None,  # type: ignore[assignment]
    response: Response = None,  # type: ignore[assignment]
) -> dict[str, Any]:
    if request is not None:
        principal = resolve_principal(request, require_auth=False)
        enforce_rate_limit(request, response, tier="read", principal_id=principal.user_id)
    loc = resolve_location(location_key=location_key, lat=lat, lon=lon)
    return get_weather_service().get_warnings(loc)


@router.get("/providers")
def weather_providers(
    request: Request = None,  # type: ignore[assignment]
    response: Response = None,  # type: ignore[assignment]
) -> dict[str, Any]:
    if request is not None:
        principal = resolve_principal(request, require_auth=False)
        enforce_rate_limit(request, response, tier="read", principal_id=principal.user_id)
    return {
        "providers": get_weather_service().get_provider_statuses(),
    }


@router.get("/runs")
def weather_runs(
    limit: int = Query(default=20, ge=1, le=100),
    request: Request = None,  # type: ignore[assignment]
    response: Response = None,  # type: ignore[assignment]
) -> dict[str, Any]:
    if request is not None:
        principal = resolve_principal(request, require_auth=False)
        enforce_rate_limit(request, response, tier="read", principal_id=principal.user_id)
    return {
        "runs": get_weather_service().get_runs_archive(limit=limit),
    }


@router.get("/trust/compare")
def trust_compare(
    location_key: str | None = Query(default=None),
    lat: float | None = Query(default=None, ge=-90.0, le=90.0),
    lon: float | None = Query(default=None, ge=-180.0, le=180.0),
    variable: str = Query(default="t2m"),
    request: Request = None,  # type: ignore[assignment]
    response: Response = None,  # type: ignore[assignment]
) -> dict[str, Any]:
    if request is not None:
        principal = resolve_principal(request, require_auth=False)
        enforce_rate_limit(request, response, tier="read", principal_id=principal.user_id)
    if variable not in ("t2m", "tp", "rh", "wind_speed", "msl", "tcc"):
        raise HTTPException(status_code=422, detail=f"Unsupported comparison variable: {variable!r}")
    loc = resolve_location(location_key=location_key, lat=lat, lon=lon)
    return get_weather_service().get_trust_comparison(loc, variable=variable)


@router.get("/trust/verification")
def trust_verification(
    location_key: str | None = Query(default=None),
    provider_id: str = Query(default="noaa-gfs"),
    model_id: str = Query(default="noaa-gfs-0p25"),
    variable: str = Query(default="t2m"),
    lead_hours: int | None = Query(default=24, ge=0, le=240),
    request: Request = None,  # type: ignore[assignment]
    response: Response = None,  # type: ignore[assignment]
) -> dict[str, Any]:
    if request is not None:
        principal = resolve_principal(request, require_auth=False)
        enforce_rate_limit(request, response, tier="read", principal_id=principal.user_id)
    loc = resolve_location(location_key=location_key)
    return get_weather_service().get_verification_report(
        loc,
        provider_id=provider_id,
        model_id=model_id,
        variable=variable,
        lead_hours=lead_hours,
    )


@router.post("/ingest")
def trigger_weather_ingest(
    location_key: str | None = Query(default="mumbai"),
    force_refresh: bool = Query(default=False),
    request: Request = None,  # type: ignore[assignment]
    response: Response = None,  # type: ignore[assignment]
) -> dict[str, Any]:
    if request is not None:
        principal = resolve_principal(request)
        require_permission(principal, "simulation:create")
        enforce_rate_limit(request, response, tier="write", principal_id=principal.user_id)
    loc = resolve_location(location_key=location_key)
    return get_weather_service().ensure_location_ingested(loc, force_refresh=force_refresh)


def register_weather_routes(app: FastAPI) -> FastAPI:
    app.include_router(router)
    return app
