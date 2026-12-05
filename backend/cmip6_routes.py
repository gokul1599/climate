"""Stage 2.3 / S2-06 CMIP6 SSP Scenarios & Future Projections FastAPI Routes."""
from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, FastAPI, Query
from fastapi.responses import Response

from backend.cmip6_engine import (
    CMIP6_SSP_CATALOG,
    CMIP6_VARIABLES,
    compute_cmip6_multimodel_projections,
    discover_esgf_cmip6_datasets,
    plan_cmip6_acquisition,
)

router = APIRouter(tags=["Stage 2.3 CMIP6 Future Climate"])


@router.get("/api/cmip6/scenarios")
def list_cmip6_scenarios() -> dict[str, Any]:
    return {
        "scenarios": CMIP6_SSP_CATALOG,
        "variables": CMIP6_VARIABLES,
        "scientific_rule": "CMIP6 future climate projections must never be presented as specific-day weather forecasts.",
    }


@router.get("/api/cmip6/discover")
def discover_cmip6(
    experiments: str = Query(default="historical,ssp126,ssp245,ssp370,ssp585"),
    variables: str = Query(default="tas,pr"),
    limit: int = Query(default=12, ge=1, le=50),
) -> dict[str, Any]:
    return discover_esgf_cmip6_datasets(
        experiments=[e.strip() for e in experiments.split(",") if e.strip()],
        variables=[v.strip() for v in variables.split(",") if v.strip()],
        limit=limit,
    )


@router.get("/api/cmip6/plan")
def plan_cmip6(
    experiments: str = Query(default="historical,ssp126,ssp245,ssp370,ssp585"),
    variables: str = Query(default="tas,tasmax,pr"),
    start_year: int = Query(default=1991, ge=1850, le=2100),
    end_year: int = Query(default=2100, ge=1850, le=2100),
) -> dict[str, Any]:
    return plan_cmip6_acquisition(
        experiments=[e.strip() for e in experiments.split(",") if e.strip()],
        variables=[v.strip() for v in variables.split(",") if v.strip()],
        start_year=start_year,
        end_year=end_year,
    )


@router.get("/api/cmip6/projections")
def get_cmip6_projections(
    variable_id: str = Query(default="tas"),
    baseline_start: int = Query(default=1995, ge=1850, le=2100),
    baseline_end: int = Query(default=2014, ge=1850, le=2100),
    horizon_start: int = Query(default=2041, ge=1850, le=2100),
    horizon_end: int = Query(default=2060, ge=1850, le=2100),
) -> dict[str, Any]:
    return compute_cmip6_multimodel_projections(
        [],
        variable_id=variable_id,
        baseline_start=baseline_start,
        baseline_end=baseline_end,
        horizon_start=horizon_start,
        horizon_end=horizon_end,
    )


@router.get("/api/cmip6/export")
def export_cmip6_plan(
    fmt: str = Query(default="json", pattern="^(json|csv)$"),
) -> Response:
    plan = plan_cmip6_acquisition()
    if fmt == "json":
        return Response(
            content=json.dumps(plan, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="cmip6_acquisition_plan.json"'},
        )
    lines = ["models,experiments,variables,years,series_count,estimated_regional_subset_mb"]
    lines.append(
        f"\"{';'.join(plan['models'])}\",\"{';'.join(plan['experiments'])}\",\"{';'.join(plan['variables'])}\",{plan['years']},{plan['series_count']},{plan['estimated_regional_subset_mb']}"
    )
    return Response(
        content="\n".join(lines),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="cmip6_acquisition_plan.csv"'},
    )


def register_cmip6_routes(app: FastAPI) -> None:
    app.include_router(router)
