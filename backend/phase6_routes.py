"""FastAPI routes for Phase 6 Climate Data Foundation, Historical Ingestion & Forecast Verification.

Kept strictly isolated from backend/api.py and /simulate.
Registered in serve.py via register_phase6_routes(app).
"""
from __future__ import annotations

from fastapi import APIRouter, FastAPI, Query

from backend.contracts import TemporalClass
from backend.historical_ingestion import get_historical_service
from backend.phase6_contracts import HistoricalIngestRequest
from backend.provider_registry import build_central_provider_registry
from backend.verification_engine import evaluate_forecast_pairs

router = APIRouter(tags=["Phase 6 Data Foundation, Historical Ingestion & Verification"])


@router.get("/api/data-foundation/providers")
def list_central_providers() -> dict:
    providers = [p.model_dump(mode="json") for p in build_central_provider_registry()]
    return {"providers": providers, "count": len(providers)}


@router.get("/api/historical/jobs")
def list_historical_jobs(limit: int = Query(default=20, ge=1, le=100)) -> dict:
    jobs = get_historical_service().list_jobs(limit=limit)
    return {"jobs": jobs, "count": len(jobs)}


@router.post("/api/historical/ingest")
def trigger_historical_ingest(req: HistoricalIngestRequest) -> dict:
    return get_historical_service().ingest_historical(req)


@router.get("/api/historical/series")
def get_historical_series(
    location_key: str = Query(default="mumbai", min_length=1, max_length=64),
    variable: str = Query(default="t2m", min_length=1, max_length=32),
    aggregation: str = Query(default="daily", pattern="^(daily|monthly)$"),
) -> dict:
    return get_historical_service().query_series(
        location_key=location_key,
        variable=variable,
        aggregation=aggregation,
    )


@router.get("/api/verification/evaluate")
def evaluate_verification(
    provider_id: str = Query(default="open-meteo"),
    model_id: str = Query(default="ifs-hres"),
    location_key: str = Query(default="mumbai"),
    variable: str = Query(default="t2m"),
    lead_hours: int = Query(default=24, ge=0, le=384),
    threshold_mm: float = Query(default=15.6, gt=0.0),
) -> dict:
    summary = evaluate_forecast_pairs(
        [],
        provider_id=provider_id,
        model_id=model_id,
        observation_source="imd-aws-or-noaa-isd",
        observation_temporal_class=TemporalClass.OBSERVATION,
        location_key=location_key,
        variable=variable,
        lead_hours=lead_hours,
        threshold_mm=threshold_mm,
        min_required_samples=20,
        max_distance_km=50.0,
    )
    return summary.model_dump(mode="json")


def register_phase6_routes(app: FastAPI) -> None:
    app.include_router(router)
