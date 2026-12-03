"""Stage 2.1 Forecast Intelligence FastAPI Routes."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, FastAPI, Query

from backend.ensemble_engine import (
    EVENT_THRESHOLDS,
    fetch_ecmwf_ifs_ensemble_slice,
    get_persisted_ensemble_members,
    get_persisted_ensemble_summaries,
    get_probabilistic_verification_report,
    list_persisted_ensemble_cycles,
)
from backend.forecast_intelligence import (
    compare_models_at_valid_times,
    compute_extended_verification_summary,
    get_research_readiness_metadata,
)
from backend.worker_scheduler import get_six_population_verification_readiness

router = APIRouter(tags=["Stage 2.1 Forecast Intelligence"])


@router.get("/api/forecast-intelligence/comparison")
def forecast_intelligence_comparison(
    location_key: str = Query(default="bengaluru"),
    variable: str = Query(default="t2m"),
    limit: int = Query(default=40, ge=1, le=200),
) -> dict[str, Any]:
    return compare_models_at_valid_times(location_key=location_key, variable=variable, limit=limit)


@router.get("/api/forecast-intelligence/verification")
def forecast_intelligence_verification(
    location_key: str = Query(default="all"),
    variable: str = Query(default="t2m"),
) -> dict[str, Any]:
    return compute_extended_verification_summary(location_key=location_key, variable=variable)


@router.get("/api/forecast-intelligence/ensemble/thresholds")
def forecast_intelligence_thresholds() -> dict[str, Any]:
    return {"thresholds": EVENT_THRESHOLDS}


@router.get("/api/forecast-intelligence/ensemble/live-slice")
def forecast_intelligence_ensemble_live_slice(
    step_hours: int = Query(default=24, ge=6, le=144),
    archive_to_store: bool = Query(default=False),
) -> dict[str, Any]:
    return fetch_ecmwf_ifs_ensemble_slice(step_hours=step_hours, params=("2t", "tp"), archive_to_store=archive_to_store)


@router.get("/api/forecast-intelligence/ensemble/cycles")
def forecast_intelligence_ensemble_cycles(
    model_id: str = Query(default="ecmwf-ifs-ens-0p25"),
    limit: int = Query(default=30, ge=1, le=100),
) -> dict[str, Any]:
    cycles = list_persisted_ensemble_cycles(model_id=model_id, limit=limit)
    return {"model_id": model_id, "cycles": cycles, "count": len(cycles)}


@router.get("/api/forecast-intelligence/ensemble/members")
def forecast_intelligence_ensemble_members(
    model_id: str = Query(default="ecmwf-ifs-ens-0p25"),
    location_key: str = Query(default="bengaluru"),
    variable: str = Query(default="t2m"),
    init_time_utc: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> dict[str, Any]:
    return get_persisted_ensemble_members(
        model_id=model_id, location_key=location_key, variable=variable, init_time_utc=init_time_utc, limit=limit
    )


@router.get("/api/forecast-intelligence/ensemble/summaries")
def forecast_intelligence_ensemble_summaries(
    model_id: str = Query(default="ecmwf-ifs-ens-0p25"),
    location_key: str = Query(default="all"),
    variable: str = Query(default="t2m"),
    limit: int = Query(default=100, ge=1, le=500),
) -> dict[str, Any]:
    return get_persisted_ensemble_summaries(
        model_id=model_id, location_key=location_key, variable=variable, limit=limit
    )


@router.get("/api/forecast-intelligence/ensemble/verification")
def forecast_intelligence_ensemble_verification(
    model_id: str = Query(default="ecmwf-ifs-ens-0p25"),
    variable: str = Query(default="t2m"),
    location_key: str = Query(default="all"),
) -> dict[str, Any]:
    return get_probabilistic_verification_report(
        model_id=model_id, variable=variable, location_key=location_key
    )


@router.get("/api/forecast-intelligence/research-readiness")
def forecast_intelligence_research_readiness() -> dict[str, Any]:
    return get_research_readiness_metadata()


@router.get("/api/forecast-intelligence/verification-readiness")
def forecast_intelligence_verification_readiness() -> dict[str, Any]:
    return get_six_population_verification_readiness()


def register_forecast_intelligence_routes(app: FastAPI) -> None:
    app.include_router(router)
